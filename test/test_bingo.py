"""Checks for the bingo board rendering (bot/group/bingo.py).

Run with `PYTHONPATH=. python test/test_bingo.py` - no bot token or network needed.
"""

import random
from unittest.mock import patch

from bot.group import bingo
from bot.group.bingo import INK, PAPER, RED, _cell, create_svg

FIELD = [[{'text': f'Begriff {x}-{y}', 'checked': (x + y) % 4 == 0}
          for y in range(bingo.field_size)] for x in range(bingo.field_size)]


def cell(entry):
    return _cell(0, 0, 472, 240, entry, random.Random(0))


def render(field):
    with patch.object(bingo, 'export_svg') as export:
        create_svg(field)
    return export.call_args[0][0]


def test_cell_single_word():
    svg = cell({'text': 'Schwurbler', 'checked': False})
    assert '<tspan x="236" text-anchor="middle">Schwurbler</tspan>' in svg
    assert 'y="120"' in svg
    assert f'fill="{INK}"' in svg
    assert '<circle' not in svg
    # Slight hand-marked rotation and offset around the text.
    assert 'rotate(' in svg and 'translate(' in svg


def test_cell_checked_is_daubed():
    svg = cell({'text': 'Nazi', 'checked': True})
    # An irregular red blot instead of a perfect circle, with splatters.
    assert svg.count(f'fill="{RED}"') >= 3
    assert f'stroke="{RED}"' in svg
    assert svg.count('<circle') > 4


def test_cell_word_layouts():
    two = cell({'text': 'böse NATO', 'checked': False})
    assert 'y="96"' in two
    assert two.index('>NATO<') < two.index('>böse<')  # second word sits below the first
    assert 'dy="1em"' in two and 'dy="-1em"' in two

    # Underscores are word separators only after the split on spaces.
    assert '>böse NATO<' in cell({'text': 'böse_NATO', 'checked': False})

    three = cell({'text': 'Man muss verhandeln', 'checked': False})
    assert three.index('>muss<') < three.index('>verhandeln<') < three.index('>Man<')
    assert 'dy="-2em"' in three

    too_long = cell({'text': 'a b c d', 'checked': False})
    assert 'TOO LONG' in too_long


def test_create_svg_is_flat():
    svg = render(FIELD)
    # One root <svg>; every cell is plain groups, not a nested viewport (which
    # resvg renders as a full layer and made the card 5x slower).
    assert svg.count('<svg') == 1
    assert svg.count('<g transform="translate(') == 1 + 2 * bingo.field_size ** 2
    assert 'scale(' in svg
    assert svg.strip().endswith('</svg>')
    assert "width='2460'" in svg and "height='1460'" in svg
    assert f'fill="{PAPER}"' in svg


def test_create_svg_hand_drawn():
    svg = render(FIELD)
    # The grid is made of wobbly hand-drawn paths, not rects.
    assert svg.count('<path d="M') > 20
    assert '<rect x="0" y="0" width="2360"' not in svg
    # Paper mottling: many faint specks.
    assert svg.count('fill="#8a7a55"') > 100


def test_create_svg_header_and_footer():
    svg = render(FIELD)
    for letter in 'BINGO':
        assert f'>{letter}</text>' in svg
    assert 'UKRAINE-BINGO' in svg
    # The timestamp is written letter by letter, so only single characters match.
    assert '>z</text>' in svg and '>·</text>' in svg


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
