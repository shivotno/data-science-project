#!/usr/bin/env python3
"""Trainiert das Box-Netz: findet auf einem Foto den einen Stein (ohne seinen Schatten) und liefert seine Box.

    .venv-gpu/bin/python training.py [--epochen 30] [--alles] [--breite 16,32,48,64,64]     → netz.pt, danach export.py
(.venv-gpu = PyTorch für die Radeon, siehe README; mit .venv läuft es auf der CPU, rund 1 Minute je Epoche)

Daten: Renders v2 + v4 (exakte Boxen) + echte Fotos (geprüfte Boxen; alte IMG_-Fotos haben ca. 1,2 % Rand → wird
abgezogen, App-Fotos LL_ sind eng). --amp rechnet in bfloat16 (schneller auf der Radeon).
Die echten Fotos werden nach Stein in zwei Hälften geteilt: eine trainiert mit, die andere misst.
--alles nimmt am Ende beide Hälften ins Training (für das Netz, das in die App geht).
Ausgabe des Netzes: je Boxkante eine Verteilung über 64 Stellen (genauer als vier Zahlen direkt zu schätzen).
"""
import argparse
import math
import time
import zlib
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HIER = Path(__file__).resolve().parent
G, BINS, RAND_ECHT = 128, 64, 0.012


class Netz(nn.Module):
    def __init__(self, breite=(16, 32, 48, 64, 64), versteckt=160):
        super().__init__()
        schichten, ein = [], 3
        for aus in breite:
            schichten += [nn.Conv2d(ein, aus, 3, 2, 1, bias=False), nn.BatchNorm2d(aus), nn.ReLU(inplace=True)]
            ein = aus
        self.falten = nn.Sequential(*schichten)
        self.kopf = nn.Sequential(nn.Flatten(), nn.Linear(ein * (G // 2 ** len(breite)) ** 2, versteckt), nn.ReLU(inplace=True),
                                  nn.Linear(versteckt, 4 * BINS))

    def forward(self, x):
        return self.kopf(self.falten(x)).view(-1, 4, BINS)


def kanten_aus(logits):
    """Erwartungswert der Verteilung → Kante in 0..1."""
    stellen = (torch.arange(BINS, device=logits.device) + 0.5) / BINS
    return (logits.softmax(-1) * stellen).sum(-1)


def verlust(logits, ziel):
    stellen = torch.arange(BINS, device=logits.device) + 0.5
    weich = torch.exp(-0.5 * ((stellen[None, None] - ziel[..., None] * BINS) / 1.0) ** 2)
    weich = weich / weich.sum(-1, keepdim=True).clamp_min(1e-8)
    ce = -(weich * logits.log_softmax(-1)).sum(-1).mean()
    return ce + 4.0 * (kanten_aus(logits) - ziel).abs().mean()


def verwandle(x, y, trainieren=True):
    """Zufälliger Ausschnitt (der Stein bleibt drin), Spiegeln/Drehen, Farbe, Rauschen. x: uint8 NHWC, y: Boxen 0..1."""
    n, dev = len(x), x.device
    zufall = lambda *form: torch.rand(*form, device=dev)
    bild = x.permute(0, 3, 1, 2).float() / 255
    if not trainieren:
        return F.interpolate(bild, size=(G, G), mode="bilinear", antialias=True, align_corners=False), y
    bw, bh = y[:, 2] - y[:, 0], y[:, 3] - y[:, 1]
    gross = torch.maximum(bw, bh)
    # Ausschnittgröße: der Stein füllt danach 8 % bis 60 % des Bildes
    s = (gross / (0.08 + 0.52 * zufall(n))).clamp(max=1.0)
    s = torch.maximum(s, gross * 1.25).clamp(max=1.0)
    luft_x, luft_y = (s - bw).clamp_min(0), (s - bh).clamp_min(0)
    x0 = (y[:, 0] - zufall(n) * luft_x).clamp(min=0)
    y0 = (y[:, 1] - zufall(n) * luft_y).clamp(min=0)
    x0, y0 = torch.minimum(x0, 1 - s), torch.minimum(y0, 1 - s)
    # Abbildung Ausgabe (-1..1) → Eingabe (-1..1), dazu zufällig spiegeln und Achsen tauschen
    fx = torch.where(zufall(n) < 0.5, -1.0, 1.0)
    fy = torch.where(zufall(n) < 0.5, -1.0, 1.0)
    tausch = zufall(n) < 0.5
    cx, cy = (x0 + s / 2) * 2 - 1, (y0 + s / 2) * 2 - 1
    theta = torch.zeros(n, 2, 3, device=dev)
    theta[:, 0, 2], theta[:, 1, 2] = cx, cy
    theta[~tausch, 0, 0], theta[~tausch, 1, 1] = (s * fx)[~tausch], (s * fy)[~tausch]
    theta[tausch, 0, 1], theta[tausch, 1, 0] = (s * fx)[tausch], (s * fy)[tausch]
    bild = F.grid_sample(bild, F.affine_grid(theta, (n, 3, G, G), align_corners=False), mode="bilinear", padding_mode="border", align_corners=False)
    # Box mitnehmen: Eingabe → Ausgabe ist die Umkehrung
    ex, ey = y[:, [0, 2]] * 2 - 1 - cx[:, None], y[:, [1, 3]] * 2 - 1 - cy[:, None]
    ax = torch.where(tausch[:, None], ey / (s * fy)[:, None], ex / (s * fx)[:, None])
    ay = torch.where(tausch[:, None], ex / (s * fx)[:, None], ey / (s * fy)[:, None])
    ziel = torch.stack([ax.min(1).values, ay.min(1).values, ax.max(1).values, ay.max(1).values], 1) / 2 + 0.5
    # Farbe und Licht
    r = lambda a, b, form=(n, 1, 1, 1): a + (b - a) * zufall(form)
    bild = bild * r(0.55, 1.2) * r(0.9, 1.1, (n, 3, 1, 1))
    mittel = bild.mean((1, 2, 3), keepdim=True)
    bild = ((bild - mittel) * r(0.75, 1.3) + mittel).clamp(0, 1) ** r(0.8, 1.25)
    bild = bild + torch.randn(bild.shape, device=dev) * r(0.0, 0.05) * (zufall(n, 1, 1, 1) < 0.6)
    weich = zufall(n) < 0.25
    if weich.any():
        bild[weich] = F.avg_pool2d(bild[weich], 3, 1, 1)
    return bild.clamp(0, 1), ziel.clamp(0, 1)


def iou(a, b):
    ix = (torch.minimum(a[:, 2], b[:, 2]) - torch.maximum(a[:, 0], b[:, 0])).clamp_min(0)
    iy = (torch.minimum(a[:, 3], b[:, 3]) - torch.maximum(a[:, 1], b[:, 1])).clamp_min(0)
    s = ix * iy
    return s / ((a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1]) + (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]) - s)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--epochen", type=int, default=30)
    p.add_argument("--alles", action="store_true")
    p.add_argument("--aus", default="netz.pt")
    p.add_argument("--breite", default="16,32,48,64,64", help="Kanäle der fünf Faltungen")
    p.add_argument("--versteckt", type=int, default=160)
    p.add_argument("--lr", type=float, default=3e-3)
    p.add_argument("--amp", action="store_true", help="bfloat16-Autocast")
    a = p.parse_args()
    torch.manual_seed(1)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("Gerät:", torch.cuda.get_device_name(0) if dev.type == "cuda" else "CPU")

    teile = [np.load(HIER / f"daten/{n}.npz") for n in ("renders", "renders_v4") if (HIER / f"daten/{n}.npz").exists()]
    rx = torch.empty((sum(len(t["y"]) for t in teile), *teile[0]["x"].shape[1:]), dtype=torch.uint8, device=dev)
    ry = torch.empty((len(rx), 4), device=dev)
    k = 0
    for t in teile:
        n = len(t["y"])
        rx[k:k + n] = torch.from_numpy(t["x"]).to(dev)
        ry[k:k + n] = torch.from_numpy(t["y"]).to(dev)
        k += n
    del teile
    e = np.load(HIER / "daten/echt.npz")
    ex = torch.from_numpy(e["x"]).to(dev)
    ey_roh = torch.from_numpy(e["y"]).to(dev)
    r_foto = torch.from_numpy(e["rand"]).to(dev) if "rand" in e else torch.full((len(ex),), RAND_ECHT, device=dev)
    rand = r_foto[:, None] * torch.tensor([1.0, 1.0, -1.0, -1.0], device=dev)
    ey = ey_roh + rand   # geprüfte Boxen haben Rand, das Netz lernt „eng“
    haelfte = torch.tensor([zlib.crc32(s.encode()) % 2 == 0 for s in e["stein"]], device=dev)
    lern = torch.ones(len(ex), dtype=torch.bool, device=dev) if a.alles else haelfte
    test = ~haelfte
    print(f"Renders {len(rx)}, echte Fotos: {int(lern.sum())} lernen, {int(test.sum())} messen")

    netz = Netz(tuple(int(v) for v in a.breite.split(",")), a.versteckt).to(dev)
    print("Gewichte:", sum(p.numel() for p in netz.parameters()))
    schritte = a.epochen * math.ceil((len(rx) + int(lern.sum()) * 12) / 256)
    opt = torch.optim.AdamW(netz.parameters(), lr=a.lr, weight_decay=1e-4)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=a.lr, total_steps=schritte, pct_start=0.1)
    lx, ly = ex[lern], ey[lern]

    def messen():
        netz.eval()
        with torch.no_grad():
            bild, _ = verwandle(ex[test], ey[test], False)
            box = kanten_aus(netz(bild))
            box = box - rand[test]
            w = iou(box, ey_roh[test])
        netz.train()
        return w

    start = time.time()
    for epoche in range(a.epochen):
        # echte Fotos zwölffach, damit sie neben 24.600 Renders Gewicht haben
        ix = torch.cat([torch.randperm(len(rx), device=dev), len(rx) + torch.randint(len(lx), (len(lx) * 12,), device=dev)])
        ix = ix[torch.randperm(len(ix), device=dev)]
        summe = 0.0
        for k in range(0, len(ix), 256):
            b = ix[k:k + 256]
            ren, echt = b[b < len(rx)], b[b >= len(rx)] - len(rx)
            bild, ziel = verwandle(torch.cat([rx[ren], lx[echt]]), torch.cat([ry[ren], ly[echt]]))
            with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=a.amp):
                aus = netz(bild)
            v = verlust(aus.float(), ziel)
            opt.zero_grad(set_to_none=True)
            v.backward()
            opt.step()
            plan.step()
            summe += v.item() * len(b)
        w = messen()
        print(f"Epoche {epoche + 1:2}/{a.epochen}  Verlust {summe / len(ix):.3f}  echte Fotos: IoU Mittel {w.mean():.3f} Median {w.median():.3f} "
              f">=0.85: {(w >= 0.85).float().mean():.0%} <0.6: {int((w < 0.6).sum())}  ({time.time() - start:.0f} s)", flush=True)
    torch.save({"zustand": {k: v.cpu() for k, v in netz.state_dict().items()}, "breite": a.breite, "versteckt": a.versteckt}, HIER / a.aus)
    w = messen()
    farben, w = e["farbe"][test.cpu().numpy()], w.cpu()
    print({str(f): f"{w[torch.from_numpy(farben == f)].mean():.2f}" for f in sorted(set(farben))})
    if "kamera" in e:
        kam, ll = e["kamera"][test.cpu().numpy()], np.char.find(e["datei"][test.cpu().numpy()], "LL_") >= 0
        for name, m in [("senkrecht", kam == "senkrecht"), ("schraeg", kam == "schraeg"), ("App-Fotos LL_", ll), ("alte IMG_", ~ll)]:
            v = w[torch.from_numpy(m)]
            if len(v):
                print(f"  {name:14} n={len(v):3}  IoU {v.mean():.3f}  >=0.8: {(v >= 0.8).float().mean():.0%}  <0.6: {int((v < 0.6).sum())}")


if __name__ == "__main__":
    main()
