import datetime
import logging
from itertools import islice
from statistics import median
from typing import Dict, List, Optional

import httpx
from telegram import Update
from telegram.ext import ContextTypes

from bot.settings.config import CHANNEL_UA_RU
from bot.util.helper import export_svg

# Daily Russian equipment/personnel losses compiled from official Ukrainian
# Ministry of Defence reports (mod.gov.ua) - each entry's "sourceUri" links
# straight to the day's mod.gov.ua announcement. Replaces
# russian-casualties.in.ua, which started 403'ing every request from this
# host (Cloudflare bot-challenge on our IP, not something fixable in code).
DATA_SOURCE = 'https://raw.githubusercontent.com/lod-db/orc-losses/main/russian-losses.json'

# Our category keys -> field names in the orc-losses JSON.
FIELD_MAP = {
    'personnel': 'personnel',
    'tanks': 'tanks',
    'apv': 'afvs',
    'artillery': 'artillery',
    'mlrs': 'rocketSystems',
    'aaws': 'airDefense',
    'aircraft': 'fixedWingAircraft',
    'helicopters': 'rotaryWingAircraft',
    'uav': 'uavs',
    'vehicles': 'unarmoredVehicles',
    'se': 'specialEquipment',
    'missiles': 'missiles',
}
# 'boats' isn't in FIELD_MAP: it's ships+submarines summed, handled in _extract.

LOSS_DESCRIPTIONS = {
    'tanks': "Panzer",
    'apv': "Gepanzerte Fahrzeuge",
    'artillery': "Artillerie",
    'mlrs': "Mehrfachraketenwerfer",
    'aaws': "Flugabwehr",
    'aircraft': "Flugzeuge",
    'helicopters': "Hubschrauber",
    'uav': "Drohnen",
    'vehicles': "Lastkraftwagen",
    'boats': "Marine",
    'se': "Spezialausrüstung",
    'missiles': "Marschflugkörper",
    'personnel': "Personal (Tot/Verwundet)",
    'presidents': "Präsidenten",
}

LOSS_STOCKPILE = {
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

# Estimated annual new-build + refurbishment output being fed back into the
# force, for netting against the daily loss rate in the "Lagerbestand"
# days-remaining estimate - a plain (stockpile - losses) / daily-loss-rate
# ignores that Russia keeps replacing losses out of current production.
# 2025/2026 open-source estimates: tanks - up to 250 new T-90M + 150
# refurbished T-80BVM/year (Defense Express); apv - ~400 new BMP-3 + ~500
# new/refurbished BTR-82/year (Euromaidan Press); artillery - ~365 systems/
# year, mostly refurbishment (Ukrainian military intelligence, via Defence
# Blog); mlrs - ~12-13 units/month, ~80% refurbished, i.e. ~150/year
# (Defense Express). No comparably-sourced production figure for the other
# equipment categories, so they're left out rather than guessed.
LOSS_PRODUCTION_ANNUAL = {
    'tanks': 400,
    'apv': 900,
    'artillery': 365,
    'mlrs': 150,
}

# Same idea as LOSS_PRODUCTION_ANNUAL but for personnel: contract-soldier
# recruitment replenishing the force, netted against the daily casualty rate
# before projecting how long the original 1,500,000-strong force in
# LOSS_STOCKPILE lasts. ~1,090 recruits/day in mid-2026 per Ukraine's Foreign
# Intelligence Service (SZRU), down from ~1,200/day in 2024 - i.e. roughly
# 33,000/month.
LOSS_RECRUITMENT_MONTHLY = {
    'personnel': 33000,
}


def get_time() -> str:
    return (datetime.datetime.now() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")


def divide(number: int, by: int) -> float:
    return round(number / by, 2)


def chunks(data, size):
    it = iter(data)
    for _ in range(0, len(data), size):
        yield {k: data[k] for k in islice(it, size)}


def format_number(number: int):
    return f"{number:,}".replace(",", "║").replace(".", ",").replace("║", ".")


def _extract(entry: dict) -> Dict[str, int]:
    """Map one orc-losses day entry to our category keys."""
    result = {cat: entry.get(field) or 0 for cat, field in FIELD_MAP.items()}
    result['boats'] = (entry.get('ships') or 0) + (entry.get('submarines') or 0)
    # Running joke category: mod.gov.ua obviously doesn't report this, always 0.
    result['presidents'] = 0
    return result


SAND = '#e8e1bc'
PAPER = '#ffffff'
INK = '#111111'
MUSTARD = '#ddb93c'
YELLOW = '#f5c83a'
RED = '#e5484d'
BLUE = '#4fa8d8'
FONT = 'Baloo 2'

# Irregular, hand-cut corner radii - the ww3-sv sticker look never uses equal corners.
RADII = ((16, 9, 15, 8), (10, 17, 8, 14), (14, 8, 17, 10), (9, 15, 10, 16))


def _sticker_path(x: float, y: float, width: float, height: float, radii) -> str:
    tl, tr, br, bl = radii
    return (f'M{x + tl},{y} H{x + width - tr} A{tr},{tr} 0 0 1 {x + width},{y + tr} '
            f'V{y + height - br} A{br},{br} 0 0 1 {x + width - br},{y + height} '
            f'H{x + bl} A{bl},{bl} 0 0 1 {x},{y + height - bl} '
            f'V{y + tl} A{tl},{tl} 0 0 1 {x + tl},{y} Z')


def _sticker(x: float, y: float, width: float, height: float, fill: str,
             radii=(16, 9, 15, 8), shadow: int = 5, tilt: float = 0) -> str:
    """A paper card with an ink outline, a hard offset shadow and an optional tilt."""
    path = _sticker_path(x, y, width, height, radii)
    shadow_path = _sticker_path(x + shadow, y + shadow, width, height, radii)
    transform = ''
    if tilt:
        transform = f' transform="rotate({tilt} {x + width / 2:g} {y + height / 2:g})"'
    return (f'<g{transform}><path d="{shadow_path}" fill="{INK}"/>'
            f'<path d="{path}" fill="{fill}" stroke="{INK}" stroke-width="3"/></g>')


def create_svg(total_losses: Dict[str, int], new_losses: Dict[str, int], day: str):
    field_size = 2
    all_width = 1400
    margin = 24
    heading_space = 162

    items = list(chunks(total_losses, field_size))
    row_count = len(items)
    width_cell = (all_width - (field_size + 1) * margin) / field_size
    height_cell = 160
    all_height = row_count * (margin + height_cell) + heading_space

    svg = f"""<?xml version='1.0' encoding='UTF-8' standalone='no'?>
<svg
       width='{all_width}'
       height='{all_height}'
       viewBox='0 0 {all_width} {all_height}'
       version='1.1'
       xmlns='http://www.w3.org/2000/svg'>

<defs>
    <pattern id="hazard" width="22" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(25)">
        <rect width="11" height="9" fill="{MUSTARD}"/>
        <rect x="11" width="11" height="9" fill="{INK}"/>
    </pattern>
    <pattern id="grain" width="18" height="18" patternUnits="userSpaceOnUse">
        <circle cx="1" cy="1" r="1" fill="{INK}" fill-opacity="0.05"/>
    </pattern>
</defs>

<rect width="100%" height="100%" fill='{SAND}'/>
<rect width="100%" height="100%" fill="url(#grain)"/>
<rect x="0" y="0" width="100%" height="14" fill="url(#hazard)"/>
<rect x="0" y="14" width="100%" height="3" fill="{INK}"/>

{_sticker(margin, 34, 620, 76, PAPER, radii=(14, 8, 16, 10), tilt=-1.2)}
<text x="{margin + 24}" y="84" font-family="{FONT}" font-weight="bold" font-size="44px" fill="{INK}">RUSSLAND · VERLUSTE</text>

{_sticker(all_width - margin - 216, 42, 216, 56, MUSTARD, radii=(9, 14, 8, 12), shadow=4, tilt=1.4)}
<text x="{all_width - margin - 108}" y="80" text-anchor="middle" font-family="{FONT}" font-weight="bold" font-size="28px" fill="{INK}">{day}</text>

<text x="{margin + 6}" y="140" font-family="{FONT}" font-size="22px" fill="{INK}" fill-opacity="0.7">laut Verteidigungsministerium der Ukraine</text>
    """

    for y, item in enumerate(items):
        for x, (k, v) in enumerate(item.items()):
            left = x * width_cell + (x + 1) * margin
            top = y * (height_cell + margin) + heading_space
            tilt = 0.7 if (x + y) % 2 else -0.7

            if new_losses[k] > 0:
                delta = f'<tspan dx="10" font-size="28px" fill="{RED}">+{format_number(new_losses[k])}</tspan>'
            elif new_losses[k] < 0:  # correcting a too high value
                delta = f'<tspan dx="10" font-size="28px" fill="{BLUE}">{format_number(new_losses[k])}</tspan>'
            else:
                delta = ''

            svg += _sticker(left, top, width_cell, height_cell, PAPER,
                            radii=RADII[(x + y) % len(RADII)], tilt=tilt)

            svg += f"""
        <text x="{left + 28}" y="{top + 68}" font-family="{FONT}" font-weight="bold" font-size="56px" fill="{INK}">{format_number(v)}{delta}</text>
        <text x="{left + 28}" y="{top + 114}" font-family="{FONT}" font-size="26px" fill="{INK}" fill-opacity="0.65">{LOSS_DESCRIPTIONS[k]}</text>"""

            if k in LOSS_STOCKPILE and LOSS_STOCKPILE[k] != 0:
                percentage = f"{v * 100 / LOSS_STOCKPILE[k]:.2f}".replace(".", ",")
                pod_x = left + width_cell - 132
                svg += f"""
        <g transform="rotate(-1.5 {pod_x + 52:g} {top + 36})">
            <rect x="{pod_x + 3}" y="{top + 19}" width="104" height="38" rx="9" fill="{INK}"/>
            <rect x="{pod_x}" y="{top + 16}" width="104" height="38" rx="9" fill="{YELLOW}" stroke="{INK}" stroke-width="2"/>
            <text x="{pod_x + 52}" y="{top + 43}" text-anchor="middle" font-family="{FONT}" font-weight="bold" font-size="24px" fill="{INK}">{percentage}%</text>
        </g>"""

    svg += """

</svg>"""

    export_svg(svg, "uamod_loss")


async def get_uamod_losses(context: ContextTypes.DEFAULT_TYPE):
    logging.info("get api")
    key = context.bot_data.get("last_loss", "")
    now = get_time()

    logging.info(f">>>> waiting... {datetime.datetime.now().strftime('%d.%m.%Y, %H:%M:%S')} :: {key} :: {now}")

    if key == now:
        return

    logging.info("---- requesting ---- ")

    try:
        res = httpx.get(DATA_SOURCE, timeout=30.0)
        res.raise_for_status()
        entries: List[dict] = res.json()
        if not isinstance(entries, list) or not entries:
            logging.error(f"Unexpected orc-losses response shape: {res.text[:200]}")
            return
    except (httpx.HTTPError, ValueError) as e:
        logging.error(f"Failed to fetch or parse orc-losses data: {repr(e)}")
        return

    # Entries are newest-first; find today's and the one right before it.
    today_index: Optional[int] = next((i for i, e in enumerate(entries) if e.get('date') == now), None)
    if today_index is None:
        logging.warning(f"Entry for {now} not yet available in orc-losses data.")
        return

    total_losses = _extract(entries[today_index])
    prev_entry = entries[today_index + 1] if today_index + 1 < len(entries) else None
    prev_totals = _extract(prev_entry) if prev_entry else {cat: 0 for cat in total_losses}
    new_losses = {cat: total_losses[cat] - prev_totals[cat] for cat in total_losses}

    # Day-over-day deltas across the whole history, for the "Median" stat.
    median_losses: Dict[str, list] = {cat: [] for cat in total_losses}
    for i in range(len(entries) - 1):
        cur = _extract(entries[i])
        prev = _extract(entries[i + 1])
        for cat in total_losses:
            median_losses[cat].append(cur[cat] - prev[cat])

    print("---- found ---- ", datetime.datetime.now().strftime("%d.%m.%Y, %H:%M:%S"))

    days = (datetime.datetime.now().date() - datetime.date(2022, 2, 25)).days
    display_date = (datetime.datetime.now()).strftime("%d.%m.%Y")

    create_svg(total_losses, new_losses, display_date)

    text = f"🔥 <b>Russische Verluste bis {display_date} (Tag {days})</b>"
    for k, v in total_losses.items():
        if new_losses[k] != 0:
            daily = round(v / days, 1)
            text += f"\n\n<b>{LOSS_DESCRIPTIONS[k]} +{format_number(new_losses[k])}</b>\n• {format_number(daily)} pro Tag, Median {int(median(median_losses[k])) if median_losses[k] else 0}"
            if k in LOSS_STOCKPILE:
                storage = "Uniformiert" if k == "personnel" else "Lagerbestand"
                # Net out estimated production/refurbishment (or, for personnel,
                # recruitment) from the daily loss rate where we have a sourced
                # figure for it - if replenishment keeps pace with losses, the
                # stockpile isn't shrinking and no days-remaining figure is shown.
                net_daily = daily - LOSS_PRODUCTION_ANNUAL.get(k, 0) / 365 - LOSS_RECRUITMENT_MONTHLY.get(k, 0) / 30
                if net_daily > 0:
                    text += f"\n• {storage} noch {format_number(round((LOSS_STOCKPILE[k] - v) / net_daily))} Tage"

    last_id = context.bot_data.get("last_loss_id", 1)

    text += f"\n\nMit /loss gibt es in den Kommentaren weitere Statistiken." \
            f"\n\nℹ️ <a href='https://telegra.ph/russland-ukraine-statistik-methodik-quellen-02-18'>Datengrundlage und Methodik</a>" \
            f"\n\n📊 <a href='https://t.me/Ukraine_Russland_Krieg_2022/{last_id}'>vorige Statistik</a>"

    logging.info(text)

    with open("uamod_loss.png", "rb") as f:
        msg = await context.bot.send_photo(CHANNEL_UA_RU, photo=f, caption=text)

    context.bot_data["last_loss"] = now
    context.bot_data["last_loss_id"] = msg.id


async def setup_uamod_crawl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logging.info("setup crawl")
    #  context.bot_data.pop("last_loss", "")
    #    context.bot_data.pop("last_loss_id", 18147)
    await get_uamod_losses(context)
    logging.info("help?")
    context.job_queue.run_repeating(get_uamod_losses, datetime.timedelta(hours=1.5))
    await update.message.reply_text("Scheduled Api Crawler.")
