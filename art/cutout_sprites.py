"""One-off tool: cut the characters out of their painted backgrounds.

Usage: python art/cutout_sprites.py frontend/public/assets/characters
Needs rembg (with onnxruntime) and Pillow. The isnet-anime model is made for illustrated
characters and keeps hair and dark clothes better than general models. The model file is
downloaded by rembg on first use (not kept in the repository).
For each <id>/<emotion>.webp: segment, clean the mask edge, fade the last 6% at the bottom and
5% at the sides (where the frame crops the shoulders), save as WebP with alpha.
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops
from rembg import new_session, remove

root = Path(sys.argv[1])
session = new_session("isnet-anime")

for path in sorted(root.glob("*/*.webp")):
    if path.parent.name == "vale":
        continue  # the victim's portrait came already cut out
    im = Image.open(path)
    rgb = Image.merge("RGB", im.split()[:3])
    alpha = remove(rgb, session=session).getchannel("A")
    alpha = alpha.point(lambda v: 0 if v < 40 else min(255, int((v - 40) * 1.2)))  # trim the halo
    w, h = alpha.size
    bottom = Image.linear_gradient("L").resize((w, h)).point(
        lambda v: 255 if v < int(255 * 0.94) else int(255 * (255 - v) / (255 * 0.06)))
    sides = Image.new("L", (w, 1))
    sw = int(w * 0.05)
    sides.putdata([min(255, int(255 * min(x, w - 1 - x) / sw)) for x in range(w)])
    alpha = ImageChops.multiply(ImageChops.multiply(alpha, bottom), sides.resize((w, h)))
    Image.merge("RGBA", (*rgb.split(), alpha)).save(path, "WEBP", quality=88, method=6)
    print(path)
