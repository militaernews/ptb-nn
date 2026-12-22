import datetime
import logging
import math
import random
import re
from typing import List, Union, Dict

import numpy
from dotenv import load_dotenv
from PIL import ImageFont
from telegram import Update
from telegram.ext import CallbackContext
from telegram.helpers import mention_html

from bot.settings.config import RES_PATH
from bot.settings.constant import FOOTER
from bot.util.helper import export_svg

load_dotenv()

ENTRIES = {
    "Israel": None,
    "Baerbock verurteilt": None,
    "Lauterbach warnt": None,
    "China": None,
    "wirkungsvoll": None,
    "Biden": None,
    "Schwurbler": None,
    "Schneelensky": None,
    "Booster": None,
    "Zwang": None,
    # "Genozid",
    # "Völkermord",
    "Dampfplauderer": None,
    "Drogen": None,
    "geimpft": None,
    "böse_NATO": None,
    "Wunderwaffe": None,
    "Offensive": None,
    "Lindner verspricht": None,
    "SDF/YPG": None,
    "Hartz_IV": None,
    "Atomkrieg": None,
    "kampferprobt": None,
    "Spinner": None,
    "Weltmacht": None,
    "Kokain": None,
    "Entnazifizierung": r"Entnazifizieren|Entnazifizierung",
    "HIMARS": None,
    "Krim": None,
    "Russland_droht": None,
    "Biolabor": None,
    "Schlangeninsel": None,
    "Faschist": None,
    "Nazi": None,
    "Britischer Geheimdienst": r"Britische(r*) Geheimdienst",
    "Asow": r"A(s|z)o(w|v)",
    "Alina Lipp": r"Alina|Lipp",
    "Erdogan": None,
    "Korruption": None,
    "Konvention": None,
    "Lufthoheit": None,
    "Taiwan": None,
    "Frontverlauf": None,
    "Kinzhal": None,
    "Meinung": None,
    "Lukashenko": r"Lukas(c*)henko",
    "Impfung": r"Impfung|impfen|geimpft",
    "Reichsbürger": None,
    "Trump": None,
    "Schwarzmarkt": None,
    "Troll": None,
    "WEF": None,
    "Klaus Schwab": None,
    "Bill Gates": None,
    "Dimension": None,
    "Reptiloid": None,
    "Gerücht": None,
    "System": None,
    "einsatzbereit": None,
    "Putin_macht bald_ernst": None,
    "Militärexperte": None,
    "Zweiter Weltkrieg": r"Zweite(r|n) Weltkrieg|WW2|WK",
    "Palästina": None,
    "Verluste": None,
    "Logistik": None,
    "Stalingrad": None,
    "Barbarossa": None,
    "Wehrmacht": None,
    "Unfall": None,
    "Raucher": None,
    "Ivan": None,
    "Osterweiterung": None,
    "Vorstoß": None,
    "T-14 Armata": r"T(-*)14|Armata",
    "Kämpf_doch selbst": None,
    "Propaganda": None,
    "Taliban": None,
    "Wahrheit": None,
    "Aber_die_USA": None,
    "Ukraine beschießt Zivilisten": None,
    "Munitionsdepot": None,
    "Selenski fordert": None,
    "Man_muss verhandeln": None,
    "Gas": None,
    "Bayraktar TB2": r"Bayraktar|Baykar|TB2|TB-2",
    "Quelle?": None,
    "Hostomel": None,
    "Elite": None,
    "8_Jahre": None,
    "seit_2014": None,
    "Hohol": None,
    "Irpin": None,
    "Butscha": r"But(s*)cha",
    "Massengrab": None,
    "Isjum": None,
    "Goyda": None,
    "Klitschko": None,
    "Chornobayivka": None,
    "Ork": r"Or(k|c)",
    "Belgorod": None,
    "kapitulieren": None,
    "aufgeben": None,
    "Vakuumbombe": None,
    "thermobarisch": None,
    "Sanktion": None,
    "Deflation": None,
    "Wagner": None,
    "Volksrepublik": None,
    "Referendum": None,
    "russophob": None,
    "Eskalation": None,
    "AKW": r"AKW|Atomkraftwerk",
    "Gaspreis": None,
    "reagiert": None,
    "Globohomo": None,
    "Doppelmoral": None,
    "Euromaidan": None,
    "Clown": None,
    "9/11": None,
    "Rothschild": None,
    "Ukronazi": None,
    "Beischlafbettler": None
}

field_size = 5


def generate_bingo_field():
    key_list = random.sample(list(ENTRIES), len(ENTRIES))
    return [[{"text": key, "checked": False, "regex": ENTRIES[key] or key} for key in key_list[x:x + field_size]] for x
            in range(0, field_size * field_size, field_size)]


def check_win(fields):
    return any(all(item["checked"] for item in row) for row in fields) or any(
        all(row[i]["checked"] for row in fields) for i in range(field_size))


def set_checked(text, fields):
    found = []
    for item in numpy.array(fields).flat:
        if not item["checked"] and re.search(item["regex"], text.replace(" ", ""), re.IGNORECASE):
            item["checked"] = True
            found.append(item["text"])
            logging.info(f"{text} is a valid bingo entry")
    return found


PAPER = '#f4eddc'
DESK = '#cfc29b'
INK = '#241f1a'
GRID = '#2b2620'
RED = '#c43227'
FLAG_BLUE = '#2f6fb0'
FLAG_YELLOW = '#e8c33a'
MOTTLE = '#8a7a55'
TAPE = '#ddb93c'
HAND = 'Baloo 2'

# Fixed seed: the sheet's imperfections are stable between renders instead of
# flickering on every /bingo.
TEXTURE_SEED = 1337

_HAND_FONT = ImageFont.truetype(f'{RES_PATH}/fonts/baloo2-400.ttf', 22)


def _wobble_points(x1: float, y1: float, x2: float, y2: float, rng: random.Random,
                   step: float = 220, jitter: float = 1.1) -> list:
    """Points along a hand-drawn line that stray a little off the straight one."""
    length = math.hypot(x2 - x1, y2 - y1)
    count = max(2, int(length / step) + 1)
    points = []
    for i in range(count + 1):
        t = i / count
        x = x1 + (x2 - x1) * t
        y = y1 + (y2 - y1) * t
        if 0 < i < count:
            x += rng.uniform(-jitter, jitter)
            y += rng.uniform(-jitter, jitter)
        points.append(f'{x:.1f} {y:.1f}')
    return points


def _wobble(x1: float, y1: float, x2: float, y2: float, rng: random.Random) -> str:
    return 'M' + ' L'.join(_wobble_points(x1, y1, x2, y2, rng))


def _wobbly_rect(x: float, y: float, width: float, height: float, rng: random.Random) -> str:
    points = []
    for x1, y1, x2, y2 in ((x, y, x + width, y), (x + width, y, x + width, y + height),
                          (x + width, y + height, x, y + height), (x, y + height, x, y)):
        segment = _wobble_points(x1, y1, x2, y2, rng)
        points += segment if not points else segment[1:]
    return 'M' + ' L'.join(points)


def _torn_path(x: float, y: float, width: float, height: float, rng: random.Random,
               step: float = 34, nick: float = 4.5) -> str:
    """A closed path with a torn-paper edge: small jitter and the odd deeper rip."""
    points = []

    def edge(x1, y1, x2, y2):
        length = math.hypot(x2 - x1, y2 - y1)
        count = max(2, int(length / step))
        nx, ny = -(y2 - y1) / length, (x2 - x1) / length
        for i in range(count):
            t = i / count
            offset = rng.uniform(-nick, nick)
            if rng.random() < 0.07:
                offset -= rng.uniform(4, 9)
            points.append(f'{x1 + (x2 - x1) * t + nx * offset:.1f} {y1 + (y2 - y1) * t + ny * offset:.1f}')

    edge(x, y, x + width, y)
    edge(x + width, y, x + width, y + height)
    edge(x + width, y + height, x, y + height)
    edge(x, y + height, x, y)
    return 'M' + ' L'.join(points) + ' Z'


def _paper(rng: random.Random, left: float, top: float, width: float, height: float) -> str:
    """Paper mottling inside the sheet: specks, fibres and stains."""
    parts = []
    for _ in range(160):
        parts.append(f'<circle cx="{rng.uniform(left, left + width):.0f}" '
                     f'cy="{rng.uniform(top, top + height):.0f}" '
                     f'r="{rng.uniform(0.6, 2.2):.1f}" fill="{MOTTLE}" fill-opacity="{rng.uniform(0.04, 0.1):.2f}"/>')
    for _ in range(36):
        x, y = rng.uniform(left, left + width), rng.uniform(top, top + height)
        parts.append(f'<path d="M{x:.0f} {y:.0f} l{rng.uniform(-16, 16):.0f} {rng.uniform(-16, 16):.0f}" '
                     f'stroke="{MOTTLE}" stroke-opacity="0.08" stroke-width="0.8"/>')
    for _ in range(3):
        parts.append(f'<ellipse cx="{rng.uniform(left, left + width):.0f}" '
                     f'cy="{rng.uniform(top, top + height):.0f}" '
                     f'rx="{rng.uniform(60, 200):.0f}" ry="{rng.uniform(40, 140):.0f}" '
                     f'fill="{MOTTLE}" fill-opacity="0.025"/>')
    return ''.join(parts)


def _coffee_ring(cx: float, cy: float, rng: random.Random) -> str:
    """The faded ring a cup leaves on a sheet that has been lying around."""
    radius = rng.uniform(100, 120)
    return (f'<circle cx="{cx}" cy="{cy}" r="{radius:.0f}" fill="none" '
            f'stroke="#8a6b3f" stroke-opacity="0.05" stroke-width="{rng.uniform(9, 14):.0f}"/>'
            f'<path d="M{cx - radius} {cy} A{radius} {radius} 0 0 1 {cx + radius * 0.6:.0f} {cy - radius * 0.8:.0f}" '
            f'fill="none" stroke="#8a6b3f" stroke-opacity="0.04" stroke-width="4"/>')


def _tape(x: float, y: float, width: float, height: float, rng: random.Random, angle: float) -> str:
    """A strip of masking tape with torn ends, holding the sheet down."""
    points = []
    for i in range(6):
        points.append((x + width * i / 5, y + rng.uniform(-1.2, 1.2)))
    for i in range(1, 4):
        points.append((x + width + rng.uniform(-4, 4), y + height * i / 3))
    for i in range(5, -1, -1):
        points.append((x + width * i / 5, y + height + rng.uniform(-1.2, 1.2)))
    for i in range(2, 0, -1):
        points.append((x + rng.uniform(-4, 4), y + height * i / 3))
    path = 'M' + ' L'.join(f'{px:.1f} {py:.1f}' for px, py in points) + ' Z'
    return (f'<g transform="rotate({angle} {x + width / 2:g} {y + height / 2:g})">'
            f'<path d="{path}" fill="{TAPE}" fill-opacity="0.88"/>'
            f'<path d="{path}" fill="none" stroke="{INK}" stroke-opacity="0.14" stroke-width="1"/></g>')


def _handwrite(text: str, x: float, y: float, size: int, fill: str, opacity: float,
               rng: random.Random, anchor: str = 'start') -> str:
    """Letter-by-letter text with a wobble, as if written with a pen."""
    font = ImageFont.truetype(f'{RES_PATH}/fonts/baloo2-400.ttf', size)
    if anchor == 'middle':
        x -= font.getlength(text) / 2
    parts = []
    cursor = x
    for char in text:
        parts.append(f'<text x="{cursor:.1f}" y="{y + rng.uniform(-1.3, 1.3):.1f}" '
                     f'transform="rotate({rng.uniform(-5, 5):.1f} {cursor:.1f} {y:g})" '
                     f'font-family="{HAND}" font-size="{size}px" fill="{fill}" fill-opacity="{opacity}">{char}</text>')
        cursor += font.getlength(char) * rng.uniform(0.97, 1.03)
    return ''.join(parts)


def _daub(center_x: float, center_y: float, rng: random.Random) -> str:
    """A red dauber blot: overlapping blobs, a soft rim and a few splatters."""
    parts = [f'<circle cx="{center_x + dx:g}" cy="{center_y + dy:g}" r="{r}" fill="{RED}" fill-opacity="{opacity}"/>'
             for dx, dy, r, opacity in ((-6, 4, 82, 0.24), (8, -5, 72, 0.24), (2, 8, 60, 0.22))]
    parts.append(f'<circle cx="{center_x:g}" cy="{center_y:g}" r="86" fill="none" '
                 f'stroke="{RED}" stroke-opacity="0.5" stroke-width="5"/>')
    for _ in range(6):
        angle = rng.uniform(0, 2 * math.pi)
        distance = rng.uniform(88, 112)
        parts.append(f'<circle cx="{center_x + math.cos(angle) * distance:.0f}" '
                     f'cy="{center_y + math.sin(angle) * distance * 0.7:.0f}" '
                     f'r="{rng.uniform(1.5, 5):.1f}" fill="{RED}" fill-opacity="{rng.uniform(0.2, 0.45):.2f}"/>')
    return ''.join(parts)


def _cell(x: float, y: float, width: float, height: float,
          entry: Dict[str, Union[str, bool]], rng: random.Random) -> str:
    """One bingo cell at (x, y) as plain elements.

    A cell used to be a nested <svg> viewport, but resvg renders every nested
    viewport as its own full layer - the 26 viewports made the card over 5x
    slower. The percentages of the old viewport are resolved to absolute values
    here. Text and dauber get a tiny rotation and offset so the card reads as
    hand-marked paper instead of a plotter output.
    """
    words = [word.replace("_", " ") for word in entry["text"].split(" ")]
    center = width / 2

    if len(words) == 1:
        y_attr = f'y="{height / 2:g}"'
        spans = f'<tspan x="{center:g}" text-anchor="middle">{words[0]}</tspan>'
    elif len(words) == 2:
        y_attr = f'y="{height * 0.4:g}"'
        spans = (f'<tspan x="{center:g}" text-anchor="middle" dy="1em">{words[1]}</tspan>'
                 f'<tspan x="{center:g}" text-anchor="middle" dy="-1em">{words[0]}</tspan>')
    elif len(words) == 3:
        y_attr = f'y="{height / 2:g}"'
        spans = (f'<tspan x="{center:g}" text-anchor="middle">{words[1]}</tspan>'
                 f'<tspan x="{center:g}" text-anchor="middle" dy="1em">{words[2]}</tspan>'
                 f'<tspan x="{center:g}" text-anchor="middle" dy="-2em">{words[0]}</tspan>')
    else:
        y_attr = f'y="{height / 2:g}"'
        spans = f'<tspan x="{center:g}" text-anchor="middle">TOO LONG</tspan>'

    dab = _daub(center, height / 2, rng) if entry["checked"] else ''

    return f"""
        <g transform="translate({x},{y})">
        <g transform="rotate({rng.uniform(-0.5, 0.5):.2f} {center:g} {height / 2:g})">
        <g transform="translate({rng.uniform(-2.5, 2.5):.1f} {rng.uniform(-2, 2):.1f})">
        <text font-size="{rng.uniform(45, 48):.0f}px" font-family="{HAND}" dominant-baseline="central" fill="{INK}" fill-opacity="{rng.uniform(0.86, 1):.2f}" {y_attr}>{spans}</text>
        </g>
        {dab}
        </g>
        </g>"""


def create_svg(field: List[List[Dict[str, Union[str, bool]]]]):
    all_width = 2460
    all_height = 1460

    canvas_width = 2360
    canvas_height = 1200
    border_distance = int((all_width - canvas_width) / 2)

    line_width = 2
    line_half = line_width // 2
    width_treshold = int((canvas_width - (field_size * line_width)) / field_size + line_width)
    height_treshold = int((canvas_height - (field_size * line_width)) / field_size + line_width)

    # The field used to sit in a nested <svg width=2360 height=1200 x=49 y=170
    # viewBox='-1 -1 2361 1201'>. Reproduce that viewport's preserveAspectRatio
    # (xMidYMid meet) mapping as a plain transform so the geometry is unchanged.
    scale = min(canvas_width / (canvas_width + line_half), canvas_height / (canvas_height + line_half))
    field_x = border_distance - line_half + (canvas_width - (canvas_width + line_half) * scale) / 2 + line_half * scale
    field_y = 170 + (canvas_height - (canvas_height + line_half) * scale) / 2 + line_half * scale

    rng = random.Random(TEXTURE_SEED)
    stamp = datetime.datetime.now().strftime("%d.%m.%Y, %H:%M")

    # The grid is printed by hand: each column and row boundary strays a couple
    # of pixels from its ideal position, and the lines between them wobble.
    xs = [0.0] + [column * width_treshold + rng.uniform(-2.5, 2.5) for column in range(1, field_size)] + [canvas_width]
    ys = [0.0] + [row * height_treshold + rng.uniform(-2.5, 2.5) for row in range(1, field_size)] + [canvas_height]

    # A classic card has its BINGO letters spread over the columns, each one
    # stamped in the Ukrainian blue - with a mustard ghost print, as if the
    # press slipped.
    letters = ''
    for column, letter in enumerate('BINGO'):
        x = field_x + (xs[column] + xs[column + 1]) / 2 * scale
        angle = rng.uniform(-3, 3)
        y = 106 + rng.uniform(-4, 4)
        size = rng.uniform(80, 88)
        letters += (f'<g transform="rotate({angle:.1f} {x:.0f} 106)">'
                    f'<text x="{x + rng.uniform(1.5, 3):.0f}" y="{y + rng.uniform(1.5, 3):.0f}" text-anchor="middle" opacity="0.3" '
                    f'font-family="Impact" font-size="{size:.0f}px" fill="{FLAG_YELLOW}">{letter}</text>'
                    f'<text x="{x:.0f}" y="{y:.0f}" text-anchor="middle" opacity="{rng.uniform(0.82, 1):.2f}" '
                    f'font-family="Impact" font-size="{size:.0f}px" fill="{FLAG_BLUE}">{letter}</text></g>')

    flag_x, flag_y = all_width - 130, 54
    flag = (f'<g transform="rotate(-7 {flag_x + 28:g} {flag_y + 19:g})">'
            f'<rect x="{flag_x + 3}" y="{flag_y + 3}" width="56" height="38" fill="{INK}" fill-opacity="0.18"/>'
            f'<rect x="{flag_x}" y="{flag_y}" width="56" height="19" fill="{FLAG_BLUE}"/>'
            f'<rect x="{flag_x}" y="{flag_y + 19}" width="56" height="19" fill="{FLAG_YELLOW}"/>'
            f'<rect x="{flag_x}" y="{flag_y}" width="56" height="38" fill="none" stroke="{INK}" stroke-width="2"/></g>')

    frame = ''
    for x, y, width, height, stroke in ((24, 24, all_width - 48, all_height - 48, 5),
                                       (36, 36, all_width - 72, all_height - 72, 1.6)):
        frame += (f'<path d="{_wobbly_rect(x, y, width, height, rng)}" fill="none" '
                  f'stroke="{INK}" stroke-width="{stroke}" stroke-opacity="0.9"/>')

    sheet_x, sheet_y = 12, 12
    sheet_width, sheet_height = all_width - 24, all_height - 24
    sheet = (f'<path d="{_torn_path(sheet_x, sheet_y, sheet_width, sheet_height, rng)}" fill="{PAPER}"/>'
             + _paper(rng, sheet_x + 20, sheet_y + 20, sheet_width - 40, sheet_height - 40)
             + _coffee_ring(all_width - 300, all_height - 260, rng))
    tape = (_tape(sheet_x + 40, sheet_y - 8, 190, 46, rng, -6)
            + _tape(sheet_x + sheet_width - 230, sheet_y + sheet_height - 38, 190, 46, rng, -4))

    svg = f"""<?xml version='1.0' encoding='UTF-8' standalone='no'?>
    <svg
       width='{all_width}'
       height='{all_height}'
       viewBox='0 0 {all_width} {all_height}'
       version='1.1'
       xmlns='http://www.w3.org/2000/svg'>
    <rect width="100%" height="100%" fill="{DESK}"/>
    <g transform="rotate(-0.3 {all_width / 2:g} {all_height / 2:g})">
    {sheet}
    {tape}
    {frame}
    {letters}
    {flag}
    <text x="{all_width / 2:g}" y="152" text-anchor="middle" font-family="{HAND}" font-size="24px" letter-spacing="6" fill="{INK}" fill-opacity="0.7">UKRAINE-BINGO</text>
    """

    svg_field = f"""
    <g transform="translate({field_x:.3f} {field_y:.3f}) scale({scale:.6f})">
    """

    for column in range(field_size):
        for row in range(field_size):
            svg_field += _cell(xs[column], ys[row], xs[column + 1] - xs[column],
                               ys[row + 1] - ys[row], field[column][row], rng)

    for x in xs:
        svg_field += (f'<path d="{_wobble(x, ys[0], x, ys[-1], rng)}" fill="none" stroke="{GRID}" '
                      f'stroke-width="{rng.uniform(2.1, 2.7):.1f}" stroke-opacity="{rng.uniform(0.75, 0.92):.2f}" stroke-linecap="round"/>')
    for y in ys:
        svg_field += (f'<path d="{_wobble(xs[0], y, xs[-1], y, rng)}" fill="none" stroke="{GRID}" '
                      f'stroke-width="{rng.uniform(2.1, 2.7):.1f}" stroke-opacity="{rng.uniform(0.75, 0.92):.2f}" stroke-linecap="round"/>')

    # The card's edge is a heavier rule than the inner grid.
    svg_field += (f'<path d="{_wobble(xs[0], ys[0], xs[-1], ys[0], rng)}" fill="none" stroke="{GRID}" stroke-width="5"/>'
                  f'<path d="{_wobble(xs[-1], ys[0], xs[-1], ys[-1], rng)}" fill="none" stroke="{GRID}" stroke-width="5"/>'
                  f'<path d="{_wobble(xs[-1], ys[-1], xs[0], ys[-1], rng)}" fill="none" stroke="{GRID}" stroke-width="5"/>'
                  f'<path d="{_wobble(xs[0], ys[-1], xs[0], ys[0], rng)}" fill="none" stroke="{GRID}" stroke-width="5"/>')
    svg_field += "</g>"

    svg += svg_field

    if check_win(field):
        svg += f"""
    <g transform="translate({all_width / 2:g}, {field_y + canvas_height * scale * 0.55:.0f}) rotate(-10)" opacity="0.8">
       <rect x="-330" y="-82" width="660" height="144" rx="10" fill="none" stroke="{FLAG_BLUE}" stroke-width="6"/>
       <text x="0" y="0" text-anchor="middle" dominant-baseline="central" font-family="Impact" font-size="112px" letter-spacing="6" fill="{FLAG_BLUE}">BINGO!</text>
    </g>"""

    svg += f"""
    {_handwrite(f'zuletzt aktualisiert · {stamp}', all_width / 2, 1408, 22, INK, 0.6, rng, anchor='middle')}
    </g>
    </svg>"""

    export_svg(svg, "field")


async def handle_bingo(update: Update, context: CallbackContext):
    logging.info(f"bingo check !! {update}")

    text = update.message.text.lower()

    # elif datetime.datetime.now().weekday() == 5 or datetime.datetime.now().weekday() == 6:
    logging.info("checking bingo...")
    if "bingo" not in context.bot_data:
        context.bot_data["bingo"] = generate_bingo_field()
        create_svg(context.bot_data["bingo"])

    found = set_checked(text, context.bot_data["bingo"])
    found_amount = len(found)

    if found_amount == 0:
        return

    if check_win(context.bot_data["bingo"]):
        create_svg(context.bot_data["bingo"])
        with open("field.png", "rb") as f:
            msg = await update.message.reply_photo(photo=f,
                                                   caption=f"<b>BINGO! 🥳</b>"
                                                           f"\n\n{mention_html(update.message.from_user.id, update.message.from_user.first_name)} hat den letzten Begriff beigetragen. Die erratenen Begriffe sind rot markiert."
                                                           f"\n\nEine neue Runde beginnt..."
                                                           f"\n{FOOTER}")
            await msg.pin()
        context.bot_data["bingo"] = generate_bingo_field()
    else:

        text = '<b>Treffer! 🥳</b>\n\n'

        for index, word in enumerate(found):
            text += f'\"{word}\"'

            if index == found_amount - 1:
                if found_amount == 1:
                    text += " ist ein gesuchter Begriff"
                else:
                    text += " sind gesuchte Begriffe"

                text += " im Ukraine-Bingo."

            elif index == found_amount - 2:
                text += " und "

            else:
                text += ", "

        await update.message.reply_text(text)


async def bingo_field(update: Update, context: CallbackContext):
    try:
        if "bingo" not in context.bot_data:
            context.bot_data["bingo"] = generate_bingo_field()
        create_svg(context.bot_data["bingo"])
        with open("field.png", "rb") as f:
            await update.message.reply_photo(photo=f,
                                             caption=f"<b>Ukraine-Bingo</b>\n\n"
                                                     f"Wenn eine in diesem Chat gesendete Nachricht auf dem Spielfeld vorkommendende Begriffe enthält, werden diese rausgestrichen.\n\n"
                                                     f"Ist eine gesamte Zeile oder Spalte durchgestrichen, dann heißt es <b>BINGO!</b> und eine neue Runde startet.\n"
                                                     f"{FOOTER}")
    except FileNotFoundError:
        logging.info("No field yet")


async def reset_bingo(update: Update, context: CallbackContext):
    context.bot_data["bingo"] = generate_bingo_field()
    await update.message.reply_text(f"Bingo was reset!\n\n{context.bot_data['bingo']}")
