"""Generates the bot's brand assets (logo, avatar, banner) with ptb-kit.

    python tools/make_brand.py

The SVGs and brand.json stay in brand/ptb-nn/; the PNGs the bot sends go to
bot/res/img/ (avatar.png for BotFather, brand.png as the onboarding banner).
"""

import sys
from pathlib import Path

from ptbkit.brand import Brand, write_brand
from resvg_py import svg_to_bytes

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'brand' / 'ptb-nn'
IMG = ROOT / 'bot' / 'res' / 'img'

BRAND = Brand(
    name='NX',
    icon='bot',
    tagline=('Nyx News', 'Ressourcen zum Ukrainekrieg'),
    tags='MAPS · LOSSES · QUELLEN',
    accent='#2ec5ff',
    background='#0b1e3a',
)


def render(svg_path: Path, png_path: Path, width: int | None = None):
    png = svg_to_bytes(
        svg_string=svg_path.read_text(encoding='utf-8'),
        width=width,
        font_dirs=[str(ROOT / 'bot' / 'res' / 'fonts')],
    )
    png_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.write_bytes(png)
    print(f'{png_path.relative_to(ROOT)} ({len(png)} bytes)')


def main() -> int:
    write_brand(BRAND, OUT)
    render(OUT / 'logo.svg', IMG / 'avatar.png', width=512)
    render(OUT / 'social.svg', IMG / 'brand.png')
    return 0


if __name__ == '__main__':
    sys.exit(main())
