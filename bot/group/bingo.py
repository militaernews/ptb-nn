import datetime
import logging
import random
import re
from typing import List, Union, Dict

import numpy
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import CallbackContext
from telegram.helpers import mention_html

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
CELL = '#fffdf6'
INK = '#241f1a'
GRID = '#2b2620'
RED = '#c43227'


def _cell(x: int, y: int, width: int, height: int, entry: Dict[str, Union[str, bool]]) -> str:
    """One bingo cell at (x, y) as plain elements.

    A cell used to be a nested <svg> viewport, but resvg renders every nested
    viewport as its own full layer - the 26 viewports made the card over 5x
    slower. The percentages of the old viewport are resolved to absolute values
    here, and the cell is a square paper square with an ink grid line. A found
    entry gets a red dauber blot over it, like a marked paper card.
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

    dab = ''
    if entry["checked"]:
        dab = (f'<circle cx="{center:g}" cy="{height / 2:g}" r="86" fill="{RED}" fill-opacity="0.4"/>'
               f'<circle cx="{center:g}" cy="{height / 2:g}" r="86" fill="none" '
               f'stroke="{RED}" stroke-opacity="0.75" stroke-width="7"/>')

    return f"""
        <g transform="translate({x},{y})">
        <rect x="0" y="0" width="{width}" height="{height}" fill="{CELL}" stroke="{GRID}" stroke-width="2"/>
        <text font-size="48px" font-family="Arial" dominant-baseline="central" fill="{INK}" {y_attr}>{spans}</text>
        {dab}
        </g>"""


def create_svg(field: List[List[Dict[str, Union[str, bool]]]]):
    all_width = 2460
    all_height = 1460

    canvas_width = 2360
    canvas_height = 1200
    border_distance = int((all_width - canvas_width) / 2)

    line_width = 2
    line_half = line_width // 2
    height_treshold = int((canvas_height - (field_size * line_width)) / field_size + line_width)
    width_treshold = int((canvas_width - (
            field_size * line_width)) / field_size + line_width)

    # The field used to sit in a nested <svg width=2360 height=1200 x=49 y=170
    # viewBox='-1 -1 2361 1201'>. Reproduce that viewport's preserveAspectRatio
    # (xMidYMid meet) mapping as a plain transform so the geometry is unchanged.
    scale = min(canvas_width / (canvas_width + line_half), canvas_height / (canvas_height + line_half))
    field_x = border_distance - line_half + (canvas_width - (canvas_width + line_half) * scale) / 2 + line_half * scale
    field_y = 170 + (canvas_height - (canvas_height + line_half) * scale) / 2 + line_half * scale

    stamp = datetime.datetime.now().strftime("%d.%m.%Y, %H:%M")

    # A classic card has its BINGO letters spread over the columns.
    letters = ''.join(
        f'<text x="{field_x + (column + 0.5) * width_treshold * scale:.0f}" y="112" text-anchor="middle" '
        f'font-family="Impact" font-size="84px" fill="{RED}">{letter}</text>'
        for column, letter in enumerate('BINGO'))

    svg = f"""<?xml version='1.0' encoding='UTF-8' standalone='no'?>
    <svg
       width='{all_width}'
       height='{all_height}'
       viewBox='0 0 {all_width} {all_height}'
       version='1.1'
       xmlns='http://www.w3.org/2000/svg'>
    <rect width="100%" height="100%" fill="{PAPER}"/>
    <rect x="24" y="24" width="{all_width - 48}" height="{all_height - 48}" fill="none" stroke="{INK}" stroke-width="5"/>
    <rect x="36" y="36" width="{all_width - 72}" height="{all_height - 72}" fill="none" stroke="{INK}" stroke-width="1.5"/>
    {letters}
    <text x="{all_width / 2:g}" y="152" text-anchor="middle" font-family="Arial" font-size="22px" letter-spacing="6" fill="{INK}" fill-opacity="0.7">UKRAINE-BINGO</text>
    """

    svg_field = f"""
    <g transform="translate({field_x:.3f} {field_y:.3f}) scale({scale:.6f})">
    """

    for column in range(field_size):
        for row in range(field_size):
            svg_field += _cell(column * width_treshold, row * height_treshold,
                               width_treshold, height_treshold, field[column][row])

    svg_field += f'<rect x="0" y="0" width="{canvas_width}" height="{canvas_height}" fill="none" stroke="{GRID}" stroke-width="5"/>'
    svg_field += "</g>"

    svg += svg_field

    if check_win(field):
        svg += f"""
    <g transform="translate({all_width / 2:g}, {field_y + canvas_height * scale * 0.55:.0f}) rotate(-10)" opacity="0.8">
       <rect x="-330" y="-82" width="660" height="144" rx="10" fill="none" stroke="{RED}" stroke-width="6"/>
       <text x="0" y="0" text-anchor="middle" dominant-baseline="central" font-family="Impact" font-size="112px" letter-spacing="6" fill="{RED}">BINGO!</text>
    </g>"""

    svg += f"""
    <text x="{all_width / 2:g}" y="1410" text-anchor="middle" font-family="Arial" font-size="20px" letter-spacing="2" fill="{INK}" fill-opacity="0.55">ZULETZT AKTUALISIERT · {stamp}</text>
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
                                                           f"\n\n{mention_html(update.message.from_user.id, update.message.from_user.first_name)} hat den letzten Begriff beigetragen. Die erratenen Begriffe sind gelb eingefärbt."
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
