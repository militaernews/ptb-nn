"""Checks for the bingo board rendering (bot/group/bingo.py).

Run with `PYTHONPATH=. python test/test_bingo.py` - no bot token or network needed.
"""

from unittest.mock import patch

from bot.group import bingo
from bot.group.bingo import _cell, create_svg

FIELD = [[{'text': f'Begriff {x}-{y}', 'checked': (x + y) % 4 == 0}
          for y in range(bingo.field_size)] for x in range(bingo.field_size)]


def test_cell_single_word():
    cell = _cell(0, 0, 472, 240, {'text': 'Schwurbler', 'checked': False})
    assert '<tspan x="236" text-anchor="middle">Schwurbler</tspan>' in cell
    assert 'y="120"' in cell
    assert 'fill="white"' in cell
    # The border is two rects: the stroke color, then the fill inset by the
    # clipped half of the old 6px stroke.
    assert '<rect x="0" y="0" width="472" height="240" fill="#880808"/>' in cell
    assert '<rect x="3" y="3" width="466" height="234" fill="#090117"/>' in cell


def test_cell_checked_is_yellow():
    cell = _cell(0, 0, 472, 240, {'text': 'Nazi', 'checked': True})
    assert 'fill="#e8cc00"' in cell


def test_cell_word_layouts():
    two = _cell(0, 0, 472, 240, {'text': 'böse NATO', 'checked': False})
    assert 'y="96"' in two
    assert two.index('>NATO<') < two.index('>böse<')  # second word sits below the first
    assert 'dy="1em"' in two and 'dy="-1em"' in two

    # Underscores are word separators only after the split on spaces.
    assert '>böse NATO<' in _cell(0, 0, 472, 240, {'text': 'böse_NATO', 'checked': False})

    three = _cell(0, 0, 472, 240, {'text': 'Man muss verhandeln', 'checked': False})
    assert three.index('>muss<') < three.index('>verhandeln<') < three.index('>Man<')
    assert 'dy="-2em"' in three

    too_long = _cell(0, 0, 472, 240, {'text': 'a b c d', 'checked': False})
    assert 'TOO LONG' in too_long


def test_create_svg_is_flat():
    with patch.object(bingo, 'export_svg') as export:
        create_svg(FIELD)
    svg, filename = export.call_args[0]
    assert filename == 'field'
    # One root <svg>; every cell is a plain <g>, not a nested viewport (which
    # resvg renders as a full layer and made the card 6x slower).
    assert svg.count('<svg') == 1
    assert svg.count('<g transform="translate(') == 1 + bingo.field_size ** 2
    assert 'scale(' in svg
    assert svg.count('fill="#880808"') == bingo.field_size ** 2
    assert svg.strip().endswith('</svg>')
    assert "width='2460'" in svg and "height='1460'" in svg


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print(f'{name}: ok')
