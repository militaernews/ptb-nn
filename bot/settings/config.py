import os
from pathlib import Path
from typing import Final

from dotenv import load_dotenv
from ptbkit import admin_ids

load_dotenv()

TELEGRAM = os.getenv('TELEGRAM')
DATABASE_URL = os.getenv('DATABASE_URL')
ADMINS = admin_ids(os.getenv('ADMINS'))

# Base URL of the mix-sv frontend (Vercel deployment), used for the WebApp
# "Edit in mix-sv" / "Create in mix-sv" buttons in source/edit.py and
# source/add.py. Those buttons are hidden when this isn't set.
MIX_SV_URL = os.getenv('MIX_SV_URL', '').rstrip('/')

# mix-sv's own database (Neon) - a separate copy of sources/bloats that admins
# edit through the mix-sv web UI. Used by source/sync_mixsv.py to pull those
# edits into this bot's database. The /sync_mixsv command is hidden if unset.
MIX_SV_DATABASE_URL = os.getenv('MIX_SV_DATABASE_URL', '')

NX_MEME = -1001482614635
# Discussion group linked to NX_MEME: channel posts are auto-forwarded there, so the bot
# can reply to a post (i.e. comment under it) from this side.
NX_MEME_GROUP = -1001514161094
NX_MAIN = -1001839268196

# viz media search (used to spot reposts in the memes collection); off when unset.
VIZ_API_URL = os.getenv('VIZ_API_URL', '').rstrip('/')
VIZ_API_KEY = os.getenv('VIZ_API_KEY', '')

# Bullshitpost des Monats (ported from ptb-bs): users forward messages to the bot,
# the jury votes on them and the winner is published in NX_MEME.
BULLSHIT_JURY = (
    703453307,  # Nyx
    5520590319,  # Nartam
    1869587716,  # Observer
    298169115,  # Michael Kohl
    1812485978,  # Daniel
    5112902121,  # Error404
)
# Candidates in a monthly poll, and how far back submissions are eligible.
BULLSHIT_CANDIDATES = 7
BULLSHIT_PERIOD = 30 * 24 * 60 * 60

LOG_GROUP_ID = int(os.getenv('LOG_GROUP_ID', -1001338514957))
LOG_GROUP = LOG_GROUP_ID
THREAD_ID = int(os.getenv('THREAD_ID', 478))  # PTB-NN topic
ADMIN_GROUP = -1001723195485

UG_ADMINS = admin_ids(os.getenv('UG_ADMINS'))
UG_LZ = -1001263239083
UG_CHANNEL = -1001777893083
UG_ADMIN = -802186561

GROUP_SOURCE = -1001694922864

CHANNEL_UA_RU = -1001640548153
GROUP_UA_RU = -1001618190222

MSG_REMOVAL_PERIOD = 1200

ADMIN_GROUPS = {
    -1001845172955: ADMIN_GROUP,  # NN_UA
    -1001888944217: ADMIN_GROUP,  # NN_AFRIKA - still present?
    UG_LZ: UG_ADMIN,  # UKR_GER
    -1001618190222: -1001895565760,  # UA_Krieg
    -1002104916595: ADMIN_GROUP,  # Israel
}

CONTAINER: Final[bool] = bool(os.getenv('CONTAINER', False), )

# Absolute path to bot/res, resolved from this file's location rather than a
# "./res" relative path. The container runs "python -m bot.main" with
# WorkingDir=/, so a relative path resolved to the nonexistent /res instead
# of /bot/res - silently breaking every font/image/string lookup that goes
# through RES_PATH (e.g. crawl_osint's chart lost its coat-of-arms images
# and all text, since resvg had no fonts and no images to find).
RES_PATH: Final[str] = str(Path(__file__).resolve().parent.parent / "res")
