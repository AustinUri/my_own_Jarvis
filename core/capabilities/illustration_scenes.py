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


def interior_study(seed):
    rng = random.Random(seed)
    image = _sky((224, 189, 154), (171, 113, 85))
    draw = ImageDraw.Draw(image)
    draw.polygon([(0, 496), (1000, 442), (1000, 680), (0, 680)], fill='#bd8969')
    draw.polygon([(493, 477), (687, 428), (998, 532), (803, 634)], fill='#dbaf83')
    x = rng.randint(630, 720)
    draw.rounded_rectangle((x, 88, x+192, 432), radius=95, fill='#52392e')
    draw.rounded_rectangle((x+9, 97, x+183, 420), radius=84, fill='#f7d69b')
    draw.rectangle((x+9, 251, x+183, 413), fill='#d8cba0')
    draw.polygon([(x+9, 349), (x+90, 294), (x+183, 353), (x+183, 413), (x+9, 413)], fill='#9fa783')
    draw.line((x+98, 102, x+98, 419), fill='#805844', width=5)
    draw.ellipse((83, 499, 606, 591), fill='#93634e')
    draw.rounded_rectangle((125, 304, 549, 525), radius=47, fill='#6c7254')
    draw.rounded_rectangle((141, 331, 530, 466), radius=42, fill='#888e6e')
    draw.rounded_rectangle((104, 400, 555, 518), radius=34, fill='#747959')
    draw.rounded_rectangle((176, 358, 261, 436), radius=18, fill='#cbae85')
    draw.rounded_rectangle((391, 352, 473, 432), radius=17, fill='#b16d51')
    draw.ellipse((444, 512, 708, 585), fill='#674538')
    draw.rectangle((518, 501, 531, 568), fill='#674538')
    draw.rectangle((645, 498, 658, 556), fill='#674538')
    draw.ellipse((441, 474, 708, 541), fill='#a15e40')
    draw.ellipse((565, 480, 662, 505), fill='#d8b28c')
    return image


def bicycle_study(seed):
    rng = random.Random(seed)
    image = _sky((181, 192, 162), (94, 114, 91))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 510, 1000, 679), fill='#465b4b')
    draw.line((0, 510, 1000, 510), fill='#ced0a7', width=4)
    draw.rectangle((65, 76, 935, 117), fill='#45594a')
    draw.rectangle((70, 117, 931, 125), fill='#6c7e65')
    for x in range(138, 888, 55):
        length = rng.choice((20, 33, 42))
        draw.line((x, 126, x, 126+length), fill='#324439', width=5)
        draw.ellipse((x-7, 120+length, x+7, 134+length), outline='#324439', width=3)
    draw.ellipse((146, 566, 895, 620), fill='#394b3d')
    for x in (270, 759):
        draw.ellipse((x-137, 306, x+137, 580), outline='#202c29', width=15)
        draw.ellipse((x-121, 322, x+121, 564), outline='#d9d4ad', width=3)
        for i in range(20):
            angle = i*pi/10
            draw.line((x, 443, x+120*cos(angle), 443+120*sin(angle)), fill='#6c7a65', width=2)
    nodes = [(270, 443), (434, 303), (504, 454), (270, 443)]
    draw.line(nodes + [(434, 303), (675, 299), (504, 454)], fill='#f0c265', width=14, joint='curve')
    draw.line((759, 443, 674, 270, 660, 234, 706, 226), fill='#e2b955', width=13, joint='curve')
    draw.line((439, 313, 420, 260, 378, 260), fill='#232c28', width=12)
    draw.line((504, 454, 537, 489, 569, 489), fill='#282e2a', width=9)
    draw.ellipse((479, 429, 529, 479), outline='#28332e', width=5)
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
