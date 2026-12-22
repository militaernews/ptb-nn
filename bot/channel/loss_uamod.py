import datetime
import logging
import math
import random
from itertools import islice
from statistics import median
from typing import Dict, List, Optional

import httpx
from telegram import Update
from telegram.ext import ContextTypes

from bot.settings.config import CHANNEL_UA_RU
from bot.util.helper import export_svg, handwrite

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


NIGHT = '#0e1628'
PAPER = '#1b2b4b'
INK = '#f2ecda'
SHADOW = '#060b17'
MUSTARD = '#ddb93c'
RED = '#ee6a70'
BLUE = '#4fa8d8'
FONT = 'Baloo 2'

# Irregular, hand-cut corner radii - the ww3-sv sticker look never uses equal corners.
RADII = ((16, 9, 15, 8), (10, 17, 8, 14), (14, 8, 17, 10), (9, 15, 10, 16))

# Small pictogram per category, drawn on a 24x24 grid.
ICONS = {
    'personnel': '<circle cx="12" cy="6.6" r="3.3"/><path d="M4.6 21c0-4.6 3.3-7.2 7.4-7.2s7.4 2.6 7.4 7.2z"/>',
    'tanks': '<path d="M2.5 17.5h19v3h-19z"/><path d="M4.5 17.5l1.5-4h12l1.5 4z"/><path d="M8.5 13.5v-2h6v2z"/><path d="M14.5 11.8h7.5v1.4h-7.5z"/>',
    'apv': '<path d="M3 14.5h18v4H3z"/><path d="M4.5 14.5l3.5-5h8l3.5 5z"/><circle cx="7.5" cy="19.3" r="1.8"/><circle cx="16.5" cy="19.3" r="1.8"/>',
    'artillery': '<circle cx="7" cy="16.5" r="3.8"/><path d="M9.5 14.5L20 4.5l2 2L11.5 17z"/><path d="M6 20.5l-3.5 1.2v-2l3.5-1.8z"/>',
    'mlrs': '<path d="M3 19.5h18"/><path d="M4 19.5v-4.5h6.5v4.5"/><circle cx="6.5" cy="20" r="1.6"/><circle cx="14" cy="20" r="1.6"/><g transform="rotate(-18 15 13)"><rect x="10.5" y="9" width="8.5" height="6" rx="1"/><rect x="18.5" y="9.8" width="2.8" height="1.2"/><rect x="18.5" y="11.6" width="2.8" height="1.2"/><rect x="18.5" y="13.4" width="2.8" height="1.2"/></g>',
    'aaws': '<path d="M3.5 20h17"/><path d="M6.5 20v-4h11v4z"/><path d="M10.8 16V6h2.4v10z"/><path d="M12 3l2.8 4h-5.6z"/><path d="M8 16l4-4.5 4 4.5z"/>',
    'aircraft': '<path d="M12 2.5c.9 0 1.5 1.2 1.5 3.4v4.3l7 4.2v2.4l-7-2.1v3.9l2.4 1.9v1.6L12 21.2l-3.9.9v-1.6l2.4-1.9v-3.9l-7 2.1v-2.4l7-4.2V5.9c0-2.2.6-3.4 1.5-3.4z"/>',
    'helicopters': '<path d="M2.5 6h19"/><path d="M12 6v3"/><path d="M6.5 9h9.5c2.2 0 4 1.7 4 3.8s-1.8 3.7-4 3.7H9c-1.9 0-3.5-1.6-3.5-3.5z"/><path d="M18.5 12.5H23"/><path d="M21 10.5v4"/><path d="M8 16.5v3M15 16.5v3"/><path d="M6 19.5h11"/>',
    'uav': '<circle cx="12" cy="12" r="3"/><path d="M9.8 9.8L5 5M14.2 9.8L19 5M9.8 14.2L5 19M14.2 14.2L19 19"/><circle cx="4.2" cy="4.2" r="2.2"/><circle cx="19.8" cy="4.2" r="2.2"/><circle cx="4.2" cy="19.8" r="2.2"/><circle cx="19.8" cy="19.8" r="2.2"/>',
    'vehicles': '<path d="M2.5 18.5h19"/><path d="M4 18.5V9h9v9.5"/><path d="M13 12.5h3.5l3.5 3.5v2.5"/><circle cx="7.5" cy="19.5" r="1.8"/><circle cx="17" cy="19.5" r="1.8"/>',
    'boats': '<path d="M2.5 14.5h19l-2.5 5h-14z"/><path d="M7 14.5v-4h6v4z"/><path d="M10 10.5V5"/><path d="M10.5 5.5h5l-5 3z"/>',
    'se': '<rect x="3.5" y="9.5" width="17" height="10" rx="2"/><path d="M9 9.5V7h6v2.5"/><path d="M3.5 14h17"/>',
    'missiles': '<path d="M12 2.5l2.5 4.5v6h-5v-6z"/><path d="M9.5 13l-1.5 4 2.5-1.5z"/><path d="M14.5 13l1.5 4-2.5-1.5z"/><path d="M11 18.5l-1.5 3M13 18.5l1.5 3" fill="none"/>',
    'presidents': '<circle cx="12" cy="12" r="9.6" fill="none"/><ellipse cx="12" cy="8.4" rx="3.2" ry="4"/><path d="M10.7 12.4h2.6v2h-2.6z"/><path d="M4.6 20.8c.3-3 2.3-4.8 5.1-5.4l2.3 1.3 2.3-1.3c2.8.6 4.8 2.4 5.1 5.4z"/><path d="M10.2 16.4l1.8 1.9 1.8-1.9" fill="none"/><path d="M11.4 18.3l.6 2-.6 1-.6-1z"/>',
}


def _icon(key: str, x: float, y: float, size: float = 24) -> str:
    paths = ICONS.get(key)
    if not paths:
        return ''
    scale = size / 24
    return (f'<g transform="translate({x:g},{y:g}) scale({scale:.3f})" fill="{INK}" fill-opacity="0.5" '
            f'stroke="{INK}" stroke-opacity="0.5" stroke-width="1.4" stroke-linecap="round" '
            f'stroke-linejoin="round">{paths}</g>')


TEXTURE_SEED = 1337


def _wobble(x1: float, y1: float, x2: float, y2: float, rng: random.Random,
            step: float = 200, jitter: float = 1.0) -> str:
    """A hand-ruled line: a polyline whose points stray a little off the straight one."""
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
    return 'M' + ' L'.join(points)


def _paper(rng: random.Random, width: float, height: float) -> str:
    """The dark ground warmed up with specks, fibres, stains and a cup ring."""
    parts = []
    for _ in range(110):
        parts.append(f'<circle cx="{rng.uniform(0, width):.0f}" cy="{rng.uniform(0, height):.0f}" '
                     f'r="{rng.uniform(0.6, 2.2):.1f}" fill="{INK}" fill-opacity="{rng.uniform(0.015, 0.04):.3f}"/>')
    for _ in range(30):
        x, y = rng.uniform(0, width), rng.uniform(0, height)
        parts.append(f'<path d="M{x:.0f} {y:.0f} l{rng.uniform(-16, 16):.0f} {rng.uniform(-16, 16):.0f}" '
                     f'stroke="{INK}" stroke-opacity="0.04" stroke-width="0.8"/>')
    for _ in range(3):
        parts.append(f'<ellipse cx="{rng.uniform(0, width):.0f}" cy="{rng.uniform(0, height):.0f}" '
                     f'rx="{rng.uniform(60, 200):.0f}" ry="{rng.uniform(40, 140):.0f}" '
                     f'fill="{INK}" fill-opacity="0.015"/>')
    ring_x, ring_y, ring_r = width - 300, height - 270, rng.uniform(100, 120)
    parts.append(f'<circle cx="{ring_x}" cy="{ring_y}" r="{ring_r:.0f}" fill="none" '
                 f'stroke="#c9a06a" stroke-opacity="0.05" stroke-width="{rng.uniform(9, 14):.0f}"/>')
    return ''.join(parts)


def _stamp(text: str, x: float, y: float, size: float, fill: str, rng: random.Random,
           anchor: str = 'start') -> str:
    """A stamped line: slightly rotated, with a faint double print behind it."""
    angle = rng.uniform(-0.8, 0.8)
    weight = 'bold' if size >= 30 else 'normal'
    return (f'<g transform="rotate({angle:.2f} {x:g} {y:g})">'
            f'<text x="{x + 2.5:.1f}" y="{y + 2:.1f}" text-anchor="{anchor}" opacity="0.18" '
            f'font-family="{FONT}" font-weight="{weight}" font-size="{size:g}px" fill="{fill}">{text}</text>'
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" opacity="{rng.uniform(0.88, 1):.2f}" '
            f'font-family="{FONT}" font-weight="{weight}" font-size="{size:g}px" fill="{fill}">{text}</text></g>')


def _sticker_path(x: float, y: float, width: float, height: float, radii) -> str:
    tl, tr, br, bl = radii
    return (f'M{x + tl},{y} H{x + width - tr} A{tr},{tr} 0 0 1 {x + width},{y + tr} '
            f'V{y + height - br} A{br},{br} 0 0 1 {x + width - br},{y + height} '
            f'H{x + bl} A{bl},{bl} 0 0 1 {x},{y + height - bl} '
            f'V{y + tl} A{tl},{tl} 0 0 1 {x + tl},{y} Z')


def _sticker(x: float, y: float, width: float, height: float, fill: str,
             radii=(16, 9, 15, 8), shadow: int = 5, tilt: float = 0,
             stroke_opacity: float = 1) -> str:
    """A card with an ink outline, a hard offset shadow and an optional tilt."""
    path = _sticker_path(x, y, width, height, radii)
    shadow_path = _sticker_path(x + shadow, y + shadow, width, height, radii)
    transform = ''
    if tilt:
        transform = f' transform="rotate({tilt} {x + width / 2:g} {y + height / 2:g})"'
    return (f'<g{transform}><path d="{shadow_path}" fill="{SHADOW}"/>'
            f'<path d="{path}" fill="{fill}" stroke="{INK}" stroke-opacity="{stroke_opacity}" stroke-width="3"/></g>')


def create_svg(total_losses: Dict[str, int], new_losses: Dict[str, int], day: str):
    field_size = 2
    all_width = 1400
    margin = 24
    heading_space = 140

    items = list(chunks(total_losses, field_size))
    row_count = len(items)
    width_cell = (all_width - (field_size + 1) * margin) / field_size
    height_cell = 160
    all_height = row_count * (margin + height_cell) + heading_space

    rng = random.Random(TEXTURE_SEED)

    svg = f"""<?xml version='1.0' encoding='UTF-8' standalone='no'?>
<svg
       width='{all_width}'
       height='{all_height}'
       viewBox='0 0 {all_width} {all_height}'
       version='1.1'
       xmlns='http://www.w3.org/2000/svg'>

<rect width="100%" height="100%" fill='{NIGHT}'/>
{_paper(rng, all_width, all_height)}

{_stamp('RUSSLAND · VERLUSTE', margin + 6, 64, 40, INK, rng)}
{handwrite(day, all_width - margin - 6, 64, 26, MUSTARD, 0.9, rng, anchor='end')}
<path d="{_wobble(margin + 6, 84, all_width - margin - 6, 84, rng)}" fill="none" stroke="{INK}" stroke-opacity="0.18" stroke-width="1.5"/>
<text x="{margin + 6}" y="110" font-family="{FONT}" font-size="20px" fill="{INK}" fill-opacity="0.5">laut Verteidigungsministerium der Ukraine</text>
    """

    for y, item in enumerate(items):
        for x, (k, v) in enumerate(item.items()):
            left = x * width_cell + (x + 1) * margin
            top = y * (height_cell + margin) + heading_space
            tilt = 0.35 if (x + y) % 2 else -0.35

            if new_losses[k] > 0:
                delta = f'<tspan dx="10" font-size="28px" fill="{RED}">+{format_number(new_losses[k])}</tspan>'
            elif new_losses[k] < 0:  # correcting a too high value
                delta = f'<tspan dx="10" font-size="28px" fill="{BLUE}">{format_number(new_losses[k])}</tspan>'
            else:
                delta = ''

            svg += _sticker(left, top, width_cell, height_cell, PAPER,
                            radii=RADII[(x + y) % len(RADII)], tilt=tilt, stroke_opacity=0.55)

            svg += f"""
        <text x="{left + 28}" y="{top + 68}" font-family="{FONT}" font-weight="bold" font-size="56px" fill="{INK}">{format_number(v)}{delta}</text>
        {_icon(k, left + 28, top + 89)}
        <text x="{left + 62}" y="{top + 113}" font-family="{FONT}" font-size="26px" fill="{INK}" fill-opacity="0.6">{LOSS_DESCRIPTIONS[k]}</text>"""

            if k in LOSS_STOCKPILE and LOSS_STOCKPILE[k] != 0:
                percentage = f"{v * 100 / LOSS_STOCKPILE[k]:.2f}".replace(".", ",")
                pod_x = left + width_cell - 132
                svg += f"""
        <rect x="{pod_x}" y="{top + 16}" width="104" height="38" rx="10" fill="none" stroke="{INK}" stroke-opacity="0.3" stroke-width="2"/>
        <text x="{pod_x + 52}" y="{top + 43}" text-anchor="middle" font-family="{FONT}" font-weight="bold" font-size="24px" fill="{MUSTARD}">{percentage}%</text>"""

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
