"""One-off tool: upscale paintings x4 with Real-ESRGAN, then resize to the target width.

Usage: python art/upscale_places.py <realesrgan-x4plus.onnx> 2560 in.jpg out.jpg [in2 out2 ...]
Needs numpy, onnxruntime, Pillow. Runs on the CPU in tiles (about 4-5 minutes per picture).
Weights: the Real-ESRGAN x4plus model exported to ONNX (not kept in the repository).
"""
import sys, time
import numpy as np
import onnxruntime as ort
from PIL import Image

model, out_w = sys.argv[1], int(sys.argv[2])
pairs = sys.argv[3:]  # src dst src dst ...
so = ort.SessionOptions()
sess = ort.InferenceSession(model, so, providers=['CPUExecutionProvider'])
T, P = 192, 12  # tile and padding

for src, dst in zip(pairs[::2], pairs[1::2]):
    t0 = time.time()
    img = np.asarray(Image.open(src).convert('RGB'), dtype=np.float32) / 255.0
    h, w, _ = img.shape
    out = np.zeros((h * 4, w * 4, 3), dtype=np.float32)
    for y in range(0, h, T):
        for x in range(0, w, T):
            y0, x0 = max(0, y - P), max(0, x - P)
            y1, x1 = min(h, y + T + P), min(w, x + T + P)
            tile = img[y0:y1, x0:x1].transpose(2, 0, 1)[None]
            res = sess.run(None, {'input': tile})[0][0].transpose(1, 2, 0)
            ty, tx = (y - y0) * 4, (x - x0) * 4
            th, tw = min(T, h - y) * 4, min(T, w - x) * 4
            out[y * 4:y * 4 + th, x * 4:x * 4 + tw] = res[ty:ty + th, tx:tx + tw]
    big = Image.fromarray((np.clip(out, 0, 1) * 255).round().astype(np.uint8))
    big = big.resize((out_w, round(out_w * h / w)), Image.LANCZOS)
    big.save(dst, 'JPEG', quality=90, optimize=True, progressive=True)
    print(dst, big.size, f'{time.time() - t0:.0f}s', flush=True)
