#!/usr/bin/env python3
"""Macht aus einem Foto ein kurzes .y4m-Video, das Chromium im Test als Kamerabild abspielt."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

quelle, ziel = Path(sys.argv[1]), Path(sys.argv[2])
W, H = 1280, 960
foto = Image.open(quelle).convert("RGB").resize((H, H), Image.LANCZOS)
bild = Image.new("RGB", (W, H), (235, 235, 232))
bild.paste(foto, ((W - H) // 2, 0))
y, u, v = (np.asarray(k) for k in bild.convert("YCbCr").split())
frame = b"FRAME\n" + y.tobytes() + u[::2, ::2].tobytes() + v[::2, ::2].tobytes()
ziel.write_bytes(f"YUV4MPEG2 W{W} H{H} F10:1 Ip A1:1 C420jpeg\n".encode() + frame * 10)
