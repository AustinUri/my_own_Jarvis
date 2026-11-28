"""Draw reusable botanical and landscape plates for the Image Factory."""
from __future__ import annotations

from math import cos, pi, sin
import random

from PIL import Image, ImageDraw, ImageFilter


def _sky(top, bottom):
    image = Image.new('RGB', (1000, 680))
    draw = ImageDraw.Draw(image)
    for y in range(680):
        ratio = y / 679
        draw.line((0, y, 1000, y), tuple(round(a + (b-a)*ratio) for a, b in zip(top, bottom)))
    return image


def landscape(subject, seed):
    rng = random.Random(seed)
    dawn = any(word in subject for word in ('sunrise', 'last light', 'dawn'))
    image = _sky((29, 38, 70) if dawn else (8, 17, 37), (227, 128, 101) if dawn else (49, 84, 115))
    glow = Image.new('RGBA', image.size)
    light = ImageDraw.Draw(glow)
    x, y = rng.randint(400, 640), 280 if dawn else rng.randint(100, 192)
    accent = (255, 174, 121) if dawn else (153, 218, 232)
    light.ellipse((x-62, y-62, x+62, y+62), fill=(*accent, 135))
    image = Image.alpha_composite(image.convert('RGBA'), glow.filter(ImageFilter.GaussianBlur(34)))
    pen = ImageDraw.Draw(image)
    if not dawn:
        for _ in range(100):
            sx, sy = rng.randrange(1000), rng.randrange(5, 335)
            shine = rng.randint(125, 204)
            pen.point((sx, sy), fill=(shine, shine, min(255, shine+31)))
    pen.ellipse((x-35, y-35, x+35, y+35), fill=(*accent, 255))
    layers = ((363, (66, 95, 122)), (410, (42, 73, 95)), (471, (25, 54, 70)), (520, (13, 32, 48)))
    for layer, (height, color) in enumerate(layers):
        phase = rng.random() * 6
        ridge = [(sx, height + sin(sx/(69+layer*17)+phase)*35 + cos(sx/37+phase)*15
                  + rng.randint(-8, 8)) for sx in range(0, 1001, 12)]
        ridge.append((1000, ridge[-1][1]))
        pen.polygon(ridge + [(1000,680),(0,680)], fill=color)
        if layer >= 2:
            for sx in range(0, 1000, rng.randint(18, 25)):
                tree_x = sx + rng.randint(-6, 6)
                tree_y = ridge[min(len(ridge)-1, sx//12)][1] + 10
                size = rng.randint(13, 34) * (layer-1)
                for level in range(3):
                    span = size * (.16 + .1*level)
                    tip = tree_y - size + level*size*.19
                    pen.polygon([(tree_x, tip), (tree_x-span, tip+size*.42),
                                 (tree_x+span, tip+size*.42)], fill=color)
    for _ in range(70):
        sx, sy = rng.randrange(140, 890), rng.randrange(485, 670)
        if rng.random() < .60:
            pen.point((sx, sy), fill=(196, 161, 102))
    return image.convert('RGB')


def botanical(subject, seed):
    rng = random.Random(seed)
    image = _sky((29, 60, 52), (88, 106, 71))
    paint = ImageDraw.Draw(image)
    paint.rectangle((0, 476, 1000, 680), fill='#655843')
    for y in range(478, 680, 33):
        paint.line((0,y,1000,y), fill='#897255', width=2)
    for x in (184, 817):
        paint.line((x,0,x,470), fill='#89a287', width=14)
    paint.rectangle((150,0,848,469), outline='#a9ac81', width=3)
    paint.ellipse((309, 500, 692, 580), fill='#493d2e')
    close = 'soil' in subject or 'water' in subject
    center = 490 + rng.randint(-34, 34)
    factor = 1.16 if close else 1
    w = 125*factor
    paint.polygon([(center-w,422),(center+w,422),(center+w*.73,565),(center-w*.73,565)], fill='#aa5b43')
    paint.ellipse((center-w*.73,542,center+w*.73,578), fill='#aa5b43')
    paint.ellipse((center-w,405,center+w,453), fill='#cf825f')
    paint.ellipse((center-w+9,410,center+w-9,449), fill='#504331')

    for i in range(10):
        x = center + rng.randint(-140, 140)
        tip = rng.randint(127, 305)
        paint.line((center + rng.randint(-17,17), 432, x, tip), fill='#8ba866', width=4)
        for k in range(3):
            y = tip+15+k*38
            for direction in (-1, 1):
                length = rng.randint(32, 82)
                angle = -.28 - rng.random()*.56
                dx, dy = direction*cos(angle), sin(angle)
                px, py = -dy*direction, dx*direction
                points = [(x+dx*length*t+px*15*sin(pi*t)*sign,
                           y+dy*length*t+py*15*sin(pi*t)*sign)
                          for sign, seq in ((1, range(11)), (-1, range(10,-1,-1)))
                          for index in seq for t in (index/10,)]
                paint.polygon(points, fill=rng.choice(('#497b4a','#639854','#79af60','#3c6e42')))
                paint.line((x,y,x+dx*length*.91,y+dy*length*.91), fill='#a8c47c', width=1)
    return image
