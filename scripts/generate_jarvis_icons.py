"""Render the shared JARVIS reactor mark for Windows and Android."""

from math import cos, radians, sin
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'workspace' / 'assets'
ANDROID = ROOT / 'android_companion' / 'app' / 'src' / 'main' / 'res'
SIZE = 1024
CENTER = SIZE // 2
NAVY = '#081725'
CYAN = '#22d3ee'
ICE = '#b6f4ff'


def render(shape):
    icon = Image.new('RGBA', (SIZE, SIZE))
    draw = ImageDraw.Draw(icon)

    def circle(radius):
        return (CENTER - radius, CENTER - radius, CENTER + radius, CENTER + radius)

    if shape == 'round':
        draw.ellipse(circle(480), fill=NAVY)
    elif shape == 'square':
        draw.rounded_rectangle((26, 26, 998, 998), radius=204, fill=NAVY)

    draw.ellipse(circle(404), outline='#17445c', width=17)
    for angle in range(0, 360, 60):
        draw.arc(circle(347), angle + 8, angle + 51, fill=CYAN, width=60)
    draw.ellipse(circle(244), fill='#0c2639', outline='#218aa9', width=19)
    vertices = [(CENTER + 174 * cos(radians(angle)), CENTER + 174 * sin(radians(angle)))
                for angle in (-90, 30, 150)]
    draw.line([*vertices, vertices[0]], fill=ICE, width=36, joint='curve')
    draw.ellipse(circle(64), fill=CYAN)
    draw.ellipse(circle(28), fill='#e8fcff')
    return icon


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    square = render('square')
    round_icon = render('round')
    square.save(ASSETS / 'jarvis.ico', sizes=[(16, 16), (20, 20), (24, 24), (32, 32),
                                               (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])
    square.save(ANDROID / 'drawable-nodpi' / 'jarvis_launcher_source.png', optimize=True)
    foreground = Image.new('RGBA', (512, 512))
    reactor = render('transparent').resize((352, 352), Image.Resampling.LANCZOS)
    foreground.alpha_composite(reactor, (80, 80))
    foreground.save(ANDROID / 'drawable-nodpi' / 'jarvis_reactor_foreground.png', optimize=True)
    for density, size in zip(('mdpi', 'hdpi', 'xhdpi', 'xxhdpi', 'xxxhdpi'), (48, 72, 96, 144, 192)):
        for icon, name in ((square, 'ic_launcher'), (round_icon, 'ic_launcher_round')):
            icon.resize((size, size), Image.Resampling.LANCZOS).save(
                ANDROID / f'mipmap-{density}' / f'{name}.png', optimize=True)


if __name__ == '__main__':
    main()
