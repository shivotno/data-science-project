#!/usr/bin/env python3
"""Schreibt das trainierte Box-Netz für die App: app/assets/web/boxnetz.bin (float32) + boxnetz.json (Aufbau).

    .venv/bin/python export.py [netz.pt] [zielordner]
BatchNorm wird in die Faltungen eingerechnet. Zur Kontrolle liegt ein Prüfbild mit erwarteter Ausgabe bei
(pruef.json), gegen das test/boxnetz_pruefen.js die JavaScript-Rechnung vergleicht.
"""
import json
import sys
from pathlib import Path

import numpy as np
import torch

from training import BINS, G, Netz, kanten_aus

HIER = Path(__file__).resolve().parent
ZIEL = HIER.parents[1] / "app/assets/web"


def main():
    stand = torch.load(HIER / (sys.argv[1] if len(sys.argv) > 1 else "netz.pt"), map_location="cpu")
    if "zustand" in stand:
        netz = Netz(tuple(int(v) for v in stand["breite"].split(",")), stand["versteckt"])
        netz.load_state_dict(stand["zustand"])
    else:
        netz = Netz()
        netz.load_state_dict(stand)
    netz.eval()
    ziel = Path(sys.argv[2]) if len(sys.argv) > 2 else ZIEL
    ziel.mkdir(parents=True, exist_ok=True)
    teile, schichten, stelle = [], [], 0

    def lege(t):
        nonlocal stelle
        a = t.detach().numpy().astype("<f4").ravel()
        teile.append(a)
        stelle += a.size
        return stelle - a.size

    f = list(netz.falten)
    for i in range(0, len(f), 3):
        conv, bn = f[i], f[i + 1]
        faktor = bn.weight / torch.sqrt(bn.running_var + bn.eps)
        schichten.append({"art": "faltung", "ein": conv.in_channels, "aus": conv.out_channels,
                          "gewicht": lege(conv.weight * faktor[:, None, None, None]), "bias": lege(bn.bias - bn.running_mean * faktor)})
    for lin in (netz.kopf[1], netz.kopf[3]):
        schichten.append({"art": "voll", "ein": lin.in_features, "aus": lin.out_features, "gewicht": lege(lin.weight), "bias": lege(lin.bias)})
    np.concatenate(teile).tofile(ziel / "boxnetz.bin")
    (ziel / "boxnetz.json").write_text(json.dumps({"groesse": G, "stellen": BINS, "schichten": schichten}))

    torch.manual_seed(0)
    x = torch.rand(1, 3, G, G)
    with torch.no_grad():
        box = kanten_aus(netz(x))[0]
    (HIER / "pruef.json").write_text(json.dumps({"eingabe": [round(v, 6) for v in x.flatten().tolist()], "box": box.tolist()}))
    print(f"{stelle} Gewichte → {ziel / 'boxnetz.bin'} ({stelle * 4 / 1e6:.2f} MB); Prüfbox {[round(v, 4) for v in box.tolist()]}")


if __name__ == "__main__":
    main()
