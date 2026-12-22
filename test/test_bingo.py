"""Checks for the bingo board rendering (bot/group/bingo.py).

Run with `PYTHONPATH=. python test/test_bingo.py` - no bot token or network needed.
"""

from unittest.mock import patch

from bot.group import bingo
from bot.group.bingo import CELL, GRID, INK, PAPER, RED, _cell, create_svg

FIELD = [[{'text': f'Begriff {x}-{y}', 'checked': (x + y) % 4 == 0}
          for y in range(bingo.field_size)] for x in range(bingo.field_size)]


def render(field):
    with patch.object(bingo, 'export_svg') as export:
        create_svg(field)
    return export.call_args[0][0]


def test_cell_single_word():
    cell = _cell(0, 0, 472, 240, {'text': 'Schwurbler', 'checked': False})
    assert '<tspan x="236" text-anchor="middle">Schwurbler</tspan>' in cell
    assert 'y="120"' in cell
    assert f'fill="{INK}"' in cell
    assert f'<rect x="0" y="0" width="472" height="240" fill="{CELL}" stroke="{GRID}"' in cell
    assert '<circle' not in cell


def test_cell_checked_is_daubed():
    cell = _cell(0, 0, 472, 240, {'text': 'Nazi', 'checked': True})
    # A translucent red dauber blot over the still readable word.
    assert f'<circle cx="236" cy="120" r="86" fill="{RED}" fill-opacity="0.4"/>' in cell
    assert f'stroke="{RED}"' in cell
    assert f'fill="{INK}"' in cell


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
    svg = render(FIELD)
    # One root <svg>; every cell is a plain <g>, not a nested viewport (which
    # resvg renders as a full layer and made the card 5x slower).
    assert svg.count('<svg') == 1
    assert svg.count('<g transform="translate(') == 1 + bingo.field_size ** 2
    assert 'scale(' in svg
    assert svg.strip().endswith('</svg>')
    assert "width='2460'" in svg and "height='1460'" in svg
    assert f'fill="{PAPER}"' in svg


def test_create_svg_header_and_footer():
    svg = render(FIELD)
    for letter in 'BINGO':
        assert f'>{letter}</text>' in svg
    assert 'UKRAINE-BINGO' in svg
    assert 'ZULETZT AKTUALISIERT ·' in svg


def test_create_svg_stamps_a_win():
    assert 'BINGO!' not in render(FIELD)
    won = [[dict(cell) for cell in row] for row in FIELD]
    for cell in won[0]:
        cell['checked'] = True
    assert 'BINGO!' in render(won)


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print(f'{name}: ok')
