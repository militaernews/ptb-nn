"""Replaces X/Twitter links in channel posts with a rendered tweet card.

Watches the UA-RU channel: a text post linking to a tweet is deleted and the
tweet - fetched from the public FXTwitter API - is posted as an image card
instead. No browser is involved, so it runs in the slim container.
"""

import asyncio
import html
import logging
import re
import tempfile
from datetime import datetime, timezone

import httpx
from telegram import Update
from telegram.ext import ContextTypes

from bot.settings.config import CHANNEL_UA_RU, RES_PATH
from bot.util.helper import export_svg

# Group 1 is the status id, e.g. https://x.com/jack/status/20 -> 20.
PATTERN_TWITTER = re.compile(r"https?://(?:twitter|x)\.com/\S+/status/(\d+)")
API_URL = 'https://api.fxtwitter.com/status/{status_id}'
TIMEOUT = httpx.Timeout(30)

CARD_WIDTH = 1080
PADDING = 64
TEXT_SIZE = 40
LINE_HEIGHT = 54
MAX_LINES = 16
MONTHS = ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN',
          'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')

_font = None


def _get_font():
    global _font
    if _font is None:
        from PIL import ImageFont
        _font = ImageFont.truetype(f'{RES_PATH}/fonts/arial.ttf', TEXT_SIZE)
    return _font

# The card fonts have no emoji glyphs, so drop them instead of rendering boxes.
_NO_GLYPHS = re.compile(
    '[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]')


def wrap_text(text: str, max_width: int = CARD_WIDTH - 2 * PADDING) -> list[str]:
    """Wraps the tweet text to the card width, measuring with the card font."""
    font = _get_font()
    lines = []
    for paragraph in text.split('\n'):
        line = ''
        for word in paragraph.split():
            candidate = f'{line} {word}'.strip()
            if line and font.getlength(candidate) > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES]
        lines[-1] = f'{lines[-1]}...'
    return lines


def date_text(timestamp: int) -> str:
    """The tweet's date and time in UTC, e.g. 12 DEC 2026, 11:59."""
    stamp = datetime.fromtimestamp(timestamp, timezone.utc)
    return (f'{stamp.day:02d} {MONTHS[stamp.month - 1]} {stamp.year}, '
            f'{stamp.hour:02d}:{stamp.minute:02d}')


def tweet_svg(tweet: dict) -> str:
    """An SVG card with the author, the tweet text and its date."""
    author = tweet.get('author') or {}
    name = author.get('name') or author.get('screen_name') or 'X'
    handle = f"@{author['screen_name']}" if author.get('screen_name') else ''

    text = _NO_GLYPHS.sub('', tweet.get('text') or '').strip()
    lines = wrap_text(text)
    header = 240
    height = header + len(lines) * LINE_HEIGHT + 150

    body = ''.join(
        f'<text x="{PADDING}" y="{header + i * LINE_HEIGHT}">{html.escape(line)}</text>'
        for i, line in enumerate(lines))
    date = ''
    if tweet.get('created_timestamp'):
        date = (f'<text x="{PADDING}" y="{height - 64}" style="font-size:30px;fill:#8899a6;">'
                f'{html.escape(date_text(tweet["created_timestamp"]))}</text>')

    return f"""<svg width="{CARD_WIDTH}" height="{height}" viewBox="0 0 {CARD_WIDTH} {height}"
     xmlns="http://www.w3.org/2000/svg">
<style>
    text {{ font-family: Arial, sans-serif; font-size: {TEXT_SIZE}px; fill: #ffffff; }}
</style>
<rect width="100%" height="100%" fill="#15202b"/>
<rect width="100%" height="8" fill="#1d9bf0"/>
<text x="{PADDING}" y="110" style="font-size:46px;font-weight:bold;">{html.escape(name)}</text>
<text x="{PADDING}" y="164" style="font-size:32px;fill:#8899a6;">{html.escape(handle)}</text>
<rect x="{PADDING}" y="200" width="{CARD_WIDTH - 2 * PADDING}" height="2" fill="#38444d"/>
{body}
{date}
</svg>"""


async def fetch_tweet(status_id: str) -> dict | None:
    """The tweet's JSON from FXTwitter, or None if it cannot be read."""
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.get(API_URL.format(status_id=status_id))
        response.raise_for_status()
        data = response.json()
    if data.get('code') != 200:
        logging.warning(f'crawl tweet: {status_id} returned {data.get("message")}')
        return None
    return data.get('tweet')


def render_card(tweet: dict, path: str) -> str:
    """Writes the tweet card next to path and returns the PNG's path."""
    export_svg(tweet_svg(tweet), path)
    return f'{path}.png'


async def handle_twitter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    post = update.channel_post
    match = PATTERN_TWITTER.search((post.text or '') if post else '')
    if match is None:
        return
    try:
        tweet = await fetch_tweet(match.group(1))
    except Exception as e:
        logging.error(f'crawl tweet: could not fetch tweet: {e}')
        return
    if tweet is None:
        return
    with tempfile.TemporaryDirectory() as directory:
        try:
            png = await asyncio.to_thread(render_card, tweet, f'{directory}/tweet')
        except Exception as e:
            logging.error(f'crawl tweet: could not render card: {e}')
            return
        caption = post.text_html_urled or ''
        if len(caption) > 1024:  # Telegram's caption limit; keep it plain then.
            caption = f'{html.escape(post.text[:1000])}...'
        with open(png, 'rb') as photo:
            await context.bot.send_photo(CHANNEL_UA_RU, photo=photo, caption=caption)
        try:
            await post.delete()
        except Exception as e:
            logging.error(f'Requires admin to delete message: {e}')
