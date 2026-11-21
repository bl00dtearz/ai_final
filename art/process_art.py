"""One-off tool: turn the raw AI-generated images into game assets.

Usage: python art/process_art.py <folder with raw images> frontend/public/assets
Needs Pillow (pip install pillow). Not needed to run the game; the raw images are not kept
in the repository, only the processed assets are. What it does:
- cuts each 2x2 emotion sheet into 4 sprites and bakes a soft fade into the edges (WebP),
- resizes the location paintings, the title screen and the evidence photos (JPG),
- draws the chalk outline and the fallen gold record into the crime-scene painting.
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

SRC = sys.argv[1]
OUT = sys.argv[2]  # frontend/public/assets
P = lambda name: os.path.join(SRC, name)


def save_jpg(img, path, size=None, q=84):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img = img.convert('RGB')
    if size:
        img = img.resize(size, Image.LANCZOS)
    img.save(path, 'JPEG', quality=q, optimize=True, progressive=True)


def feather(img, side=0.13, top=0.06, bottom=0.2):
    """Bake a soft fade into the alpha so the painted backdrop melts into the scene."""
    img = img.convert('RGBA')
    w, h = img.size
    mask = Image.new('L', (w, h), 0)
    px = mask.load()
    sw, th, bh = side * w, top * h, bottom * h
    for y in range(h):
        fy = min(1.0, y / th if th else 1, (h - 1 - y) / bh if bh else 1)
        for x in range(w):
            fx = min(1.0, x / sw, (w - 1 - x) / sw)
            v = max(0.0, min(fx, fy))
            px[x, y] = int(255 * (v * v * (3 - 2 * v)))  # smoothstep
    a = ImageChops.multiply(img.getchannel('A'), mask)
    img.putalpha(a)
    return img


def save_sprite(img, path, height=760):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    w, h = img.size
    img = img.resize((round(w * height / h), height), Image.LANCZOS)
    img = feather(img)
    img.save(path.replace('.png', '.webp'), 'WEBP', quality=86, method=6)


EMO = ['calm', 'nervous', 'angry', 'broken']

# ---------- characters ----------
def grid(name, boxes, cid):
    sheet = Image.open(P(name)).convert('RGBA')
    for emo, box in zip(EMO, boxes):
        save_sprite(sheet.crop(box), os.path.join(OUT, 'characters', cid, f'{emo}.png'))

# Juno: 1536x1024, landscape cells 768x512 -> square crops around the figure
grid('Эмоции панк-рокерши_ четыре состояния.png',
     [(196, 4, 704, 512), (900, 4, 1408, 512), (150, 516, 658, 1024), (920, 516, 1428, 1024)], 'juno')
# Silas: 1199x1312, cells ~600x656
grid('Лист эмоций_ четыре грани Сайласа Крейна.png',
     [(6, 6, 594, 650), (606, 6, 1194, 650), (6, 662, 594, 1306), (606, 662, 1194, 1306)], 'silas')
# Ivy and Otto: 1254x1254, cells 627
q = [(6, 6, 621, 621), (633, 6, 1248, 621), (6, 633, 621, 1248), (633, 633, 1248, 1248)]
grid('Неоновые эмоции одной героини.png', q, 'ivy')
grid('Выражения ночного охранника.png', q, 'otto')

# Victim portrait (already cut out)
vale = Image.open(P('Седой криминальный босс с сигарой.png')).convert('RGBA')
vale = vale.resize((round(vale.width * 640 / vale.height), 640), Image.LANCZOS)
os.makedirs(os.path.join(OUT, 'characters', 'vale'), exist_ok=True)
vale.save(os.path.join(OUT, 'characters', 'vale', 'portrait.webp'), 'WEBP', quality=86, method=6)

# ---------- places ----------
LOC = {
    'interrogation': 'Нуарная комната допроса с уликами.png',
    'vale_office': 'Нуарный кабинет медиамагната под дождём.png',
    'tape_archive': 'Ночной архив аудиокассет.png',
}
for lid, name in LOC.items():
    save_jpg(Image.open(P(name)), os.path.join(OUT, 'locations', f'{lid}.jpg'), (1600, 900))

# Control room: the scene of the crime needs the chalk outline and the fallen gold record.
cr = Image.open(P('Ночной пульт звукозаписи под дождём.png')).convert('RGBA')
W, H = cr.size  # 1672x941
# the gold record from the wall, knocked down to the floor, tilted and darker
disc = cr.crop((1068, 140, 1170, 330)).convert('RGB').resize((92, 171))
disc = Image.eval(disc, lambda v: int(v * 0.8))
dmask = Image.new('L', disc.size, 255)
# perspective: squash vertically (lying on the floor), then tilt
disc = disc.resize((92, 110)).rotate(-68, expand=True, resample=Image.BICUBIC)
dmask = dmask.resize((92, 110)).rotate(-68, expand=True, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(1))
# chalk outline
chalk = Image.new('RGBA', (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(chalk)
ox, oy = 1035, 868
fig = [(6,28),(22,32),(48,8),(57,15),(30,46),(25,92),(40,140),(53,190),(40,195),(24,150),(3,110),
       (-9,150),(-20,197),(-34,192),(-22,140),(-24,92),(-27,62),(-50,93),(-58,86),(-30,40),(-22,32),(-6,28)]
head = [(14*__import__('math').cos(a/12*6.283), 14+14*__import__('math').sin(a/12*6.283)) for a in range(13)]
def tf(x, y):  # lie down, head to the right, floor perspective
    return (ox + (200 - y) * 1.9, oy + x * 0.95)
body = None
pts = [tf(x, y) for x, y in fig]
hpts = [tf(x, y) for x, y in head]
for wdt, alpha in ((7, 60), (3, 200)):
    d.line(pts, fill=(236, 230, 214, alpha), width=wdt, joint='curve')
    d.line(hpts, fill=(236, 230, 214, alpha), width=wdt, joint='curve')
chalk = chalk.filter(ImageFilter.GaussianBlur(0.8))
cr.alpha_composite(chalk)
cr.paste(disc, (1430, 815), dmask)
# a faint tape line across the doorway feel: police tape corner, bottom right
save_jpg(cr, os.path.join(OUT, 'locations', 'control_room.jpg'), (1600, 900))

# ---------- screens ----------
save_jpg(Image.open(P('Ночной холл полицейского участка.png')), os.path.join(OUT, 'ui', 'title.jpg'), (1600, 900))

# ---------- evidence ----------
EV = {
    'E1': 'Нуарный журнал ночных записей-4.png',
    'E2': 'Катушка под пломбой_ вещественное доказательство.png',
    'E3': 'Кассета «Полуночный статический шум».png',
    'E4': 'Винтажный реестр роялти.png',
    'E5': 'Винтажный журнал наблюдений на столе.png',
}
for eid, name in EV.items():
    img = Image.open(P(name)).convert('RGB')
    save_jpg(img, os.path.join(OUT, 'evidence', f'{eid}.jpg'), (600, 600), q=86)

print('done')
