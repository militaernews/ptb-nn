import csv
import datetime
import io
import logging
import re
import urllib.request
from typing import Dict

from telegram import Update
from telegram.ext import ContextTypes

from bot.settings.config import CHANNEL_UA_RU
from bot.util.helper import export_svg

DATA_SOURCE = r'https://docs.google.com/spreadsheets/d/1bngHbR0YPS7XH1oSA1VxoL4R34z60SJcR3NxguZM9GI/gviz/tq?tqx=out:csv&sheet=Totals'

CATEGORIES = {
    "TANK": "Kampfpanzer",
    "IFV": "Schützenpanzer",
    "APC": "Transportpanzer",
    "AFV": "Geschützte Fahrzeuge",
    "Artillery": "Rohrartillerie",
    "MLRS": "Raketenartillerie",
    "CSS": "Logistik- &amp; Zugfahrzeuge",
    "ARV": "Pionierfahrzeuge",
    "C2": "Kommandoposten",
    "Radar": "Radare",
    "EW": "EloKa",
    "FLAK": "Flugabwehrkanonen",
    "SAM": "Boden-Luft-Startgeräte",
    "Plane": "Flugzeuge",
    "Helicopter": "Hubschrauber",
    "UAV": "Kampfdrohnen",
    "Marine": "Schiffe, Boote &amp; U-Boote",
}

COLUMNS = {
    'Aircraft': 'Plane',
    'Anti-Aircraft_Guns': "FLAK",
    'Artillery_Support_Vehicles_And_Equipment': "CSS",
    'Command_Posts_And_Communications_Stations': "C2",
    'Helicopters': "Helicopter",
    'Multiple_Rocket_Launchers': "MLRS",
    'Naval_Ships': "Marine",
    'Naval_Ships_and_Submarines': "Marine",
    'Rocket_and_Missile_Artillery': "MLRS",
    'Self-Propelled_Anti-Aircraft_Guns': "FLAK",
    'Self-Propelled_Artillery': "Artillery",
    'Surface-To-Air_Missile_Systems': "SAM",
    'Tanks': 'TANK',
    'Towed_Artillery': "Artillery",
    'Trucks,_Vehicles_and_Jeeps': "CSS",
    'Unmanned_Combat_Aerial_Vehicles': "UAV",
    "Radars_And_Communications_Equipment": "Radar",
    'Radars': "Radar",
    'Self-Propelled_Anti-Tank_Missile_Systems': "APC",
    'Engineering_Vehicles_And_Equipment': "ARV",
    'Armoured_Fighting_Vehicles': "IFV",
    'Infantry_Fighting_Vehicles': "IFV",
    'Armoured_Personnel_Carriers': "APC",
    'Infantry_Mobility_Vehicles': "APC",
    'Jammers_And_Deception_Systems': "EW",
    'Mine-Resistant_Ambush_Protected': "AFV",
}

STOCKPILE_RU = {
    'tanks': 8168,
    'apv': 26993,
    'artillery': 18007,
    'mlrs': 4300,
    'aaws': 3422,
    'aircraft': 1551,
    'helicopters': 1098,
    'uav': 5028,
    'vehicles': 98567,
    'boats': 773,
    'se': 1400,
    'personnel': 1500000,
}


def get_time(delta: int = 1) -> datetime.date:
    return (datetime.datetime.now() - datetime.timedelta(days=delta)).date()


def divide(number: int, by: int) -> float:
    return round(number / by, 2)


def format_number(number):
    return f"{number:,}".replace(",", " ").replace(".", ",").replace(" ", ".")


BACKGROUND = '#0a0c10'
TEXT = '#e9edf3'
MUTED = '#68727f'
ACCENT = '#2ec5ff'
INCREASE = '#f2b134'
CORRECTION = '#4fb8e8'


def create_entry(x: int, y: int, total: int, new: int, description: str) -> str:
    if new == 0:
        new_loss = ""
    elif new > 0:
        new_loss = f'<tspan dx="6" font-size="22px" style="fill:{INCREASE};">+{format_number(new)}</tspan>'
    else:  # correcting a too high value
        new_loss = f'<tspan dx="6" font-size="22px" style="fill:{CORRECTION};">{format_number(new)}</tspan>'

    return f"""
    <text style="font-size:38px;font-family:Arial;fill:{TEXT};" x="{x}" y="{y}">
{format_number(total)}{new_loss}<tspan dy="22px" x="{x}" style="font-size:18px;font-family:Arial;fill:{MUTED};" >{description}</tspan></text>  """


def create_svg(total_losses: Dict[str, Dict[str, int]], new_losses: Dict[str, Dict[str, int]], day: str):
    all_width = 1280
    margin = 48
    columns = 4
    width_cell = (all_width - (columns + 1) * margin) / columns

    heading_end = 160
    row_height = 96
    rows = (len(CATEGORIES) + 1) // 2
    all_height = heading_end + rows * row_height + margin

    days = (datetime.datetime.now().date() - datetime.date(2022, 2, 25)).days

    svg = f"""<?xml version='1.0' encoding='UTF-8' standalone='no'?>
    <svg
       width='{all_width}'
       height='{all_height}'
       viewBox='0 0 {all_width} {all_height}'
       version='1.1'
       xmlns='http://www.w3.org/2000/svg'
>
<rect fill="{BACKGROUND}" height="100%" width="100%" />

<text x="{margin}" y="64" font-family="Arial" font-size="44px" fill="{TEXT}">MATERIALVERLUSTE</text>
<text x="{margin}" y="96" font-family="Arial" font-size="24px" fill="{MUTED}">Wöchentlich geolokalisiert · Russland &amp; Ukraine</text>
<text x="{all_width - margin}" y="64" text-anchor="end" font-family="Arial" font-size="30px" fill="{MUTED}">{day}</text>
<text x="{all_width - margin}" y="96" text-anchor="end" font-family="Arial" font-size="30px" fill="{ACCENT}">Tag {days}</text>

<text x="{margin}" y="{heading_end - 16}" font-family="Arial" font-size="24px" letter-spacing="6" fill="{MUTED}">RUSSLAND</text>
<text x="{margin + 2 * width_cell + 2 * margin}" y="{heading_end - 16}" font-family="Arial" font-size="24px" letter-spacing="6" fill="{MUTED}">UKRAINE</text>
    """

    for side, country in enumerate(("RU", "UA")):
        for column in range(2):
            for row, loss in enumerate(list(CATEGORIES)[column * rows:(column + 1) * rows]):
                # the second column is one entry shorter; start it one row lower to center it
                offset = 1 if column == 1 and len(CATEGORIES) % 2 else 0
                svg += create_entry(
                    int(margin + (side * 2 + column) * (width_cell + margin)),
                    int(heading_end + (row + offset) * row_height + 34),
                    total_losses[loss][country],
                    new_losses[loss][country],
                    CATEGORIES[loss]
                )

    svg += "</svg>"

    export_svg(svg, "osint_loss")


def loss_text(display_date: str, days: int, total_losses: dict, new_losses: dict, median_losses: dict,
              last_id: int) -> str:
    text = f"🔥 <b>Wöchentliche geolokalisierte Materialverluste beider Seiten bis {display_date} (Tag {days})</b>"

    text += f"\n\nMit /loss gibt es in den Kommentaren weitere Statistiken." \
            f"\n\nℹ️ <a href='https://telegra.ph/russland-ukraine-statistik-methodik-quellen-02-18'>Datengrundlage und Methodik</a>" \
            f"\n\n📊 <a href='https://t.me/Ukraine_Russland_Krieg_2022/{last_id}'>vorige Statistik</a>"

    return text


from typing import Dict


def _parse_date(value: str):
    text = (value or "").strip().split(" ")[0]
    for fmt in ("%Y-%m-%d", "%Y.%m.%d", "%d.%m.%Y"):
        try:
            return datetime.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def extract_losses(target_date: datetime.date) -> Dict[str, Dict[str, int]]:
    logging.info("---- requesting ---- ")
    with urllib.request.urlopen(DATA_SOURCE, timeout=30) as response:
        rows = list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig"))))
    matching = [row for row in rows
                if _parse_date(row.get("Date", "")) == target_date]

    if not matching:
        logging.warning(f"No OSINT loss data found for {target_date}")
        return {}

    san = {"RU": {}, "UA": {}}
    for col, value in matching[0].items():
        if col is None or col.startswith(("Date", "Unnamed", "Change", "Ratio", "UNHCR")) or col.endswith(
                ("Total", "Heavy_Mortars", "Anti-Tank_Guided_Missiles", "Logistics_Trains", "Unmanned_Aerial_Vehicles",
                 "Man-Portable_Air_Defence_Systems")):
            continue
        if not value:
            continue
        amount = int(float(value))
        if col.startswith("Russia"):
            san["RU"][re.sub("Russia_", "", col)] = amount
        elif col.startswith("Ukraine"):
            san["UA"][re.sub("Ukraine_", "", col)] = amount

    res = {}
    for k, stats in san.items():
        for cat, v in stats.items():
            if cat not in COLUMNS:
                continue
            if COLUMNS[cat] in res and k in res[COLUMNS[cat]]:
                res[COLUMNS[cat]][k] += v
            elif COLUMNS[cat] in res and k not in res[COLUMNS[cat]]:
                res[COLUMNS[cat]][k] = v


            else:
                res[COLUMNS[cat]] = {k: v}

    return res


def diff_dicts(dict1: Dict[str, Dict[str, int]], dict2: Dict[str, Dict[str, int]]) -> Dict[str, Dict[str, int]]:
    result = {}
    for outer_key in dict1.keys() & dict2.keys():
        result[outer_key] = {}
        for inner_key in dict1[outer_key].keys() & dict2[outer_key].keys():
            result[outer_key][inner_key] = dict2[outer_key][inner_key] - dict1[outer_key][inner_key]
    return result


async def get_osint_losses(context: ContextTypes.DEFAULT_TYPE):
    logging.info("get api")
    now = get_time()

    totals_today = extract_losses(now)

    if not totals_today:
        logging.warning(f"Skipping OSINT loss post: no data available for {now}")
        return

    #  print(dumps(totals_today, ensure_ascii=False, sort_keys=True, indent=2, default=str))

    diff_loss = diff_dicts(extract_losses(get_time(8)), totals_today)

    # print(dumps(diff_loss, ensure_ascii=False, sort_keys=True, indent=2, default=str))

    print("---- found ---- ", datetime.datetime.now().strftime("%d.%m.%Y, %H:%M:%S"))

    days = (datetime.datetime.now().date() - datetime.date(2022, 2, 25)).days
    display_date = datetime.datetime.now().strftime("%d.%m.%Y")

    create_svg(totals_today, diff_loss, display_date)

    last_id = context.bot_data.get("last_loss_id_2", 71462)
    text = loss_text(display_date, days, totals_today, diff_loss, {}, last_id)

    with open("osint_loss.png", "rb") as f:
        msg = await context.bot.send_photo(CHANNEL_UA_RU, photo=f, caption=text)

    context.bot_data["last_loss_2"] = now
    context.bot_data["last_loss_id_2"] = msg.id


async def setup_osint_crawl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logging.info("setup osint")
    #  context.bot_data.pop("last_loss", "")
    #    context.bot_data.pop("last_loss_id_2", 18147)
    await get_osint_losses(context)
    context.job_queue.run_repeating(get_osint_losses, datetime.timedelta(days=7))
    await update.message.reply_text("Scheduled Osint.")
