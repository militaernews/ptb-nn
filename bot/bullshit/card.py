"""The winner card for the bullshitpost of the month.

The card is a dark poster: rank label, headline, month, the quote and a footer
with the submission id, the jury votes and the author. It is rendered to PNG
through the same resvg pipeline as the other channel images.
"""

from __future__ import annotations

import html
from datetime import datetime, timezone

from bot.settings.config import RES_PATH

WIDTH = 1080
MARGIN = 80
QUOTE_SIZE = 54
QUOTE_LINE = 72
MAX_LINES = 11

MONTHS = ('JANUAR', 'FEBRUAR', 'MÄRZ', 'APRIL', 'MAI', 'JUNI',
          'JULI', 'AUGUST', 'SEPTEMBER', 'OKTOBER', 'NOVEMBER', 'DEZEMBER')

# (label, accent color) per rank - gold, silver, bronze.
RANKS = {
    1: ('GEWINNER', '#f2b134'),
    2: ('2. PLATZ', '#c7ccd4'),
    3: ('3. PLATZ', '#c98a5b'),
}

BACKGROUND = '#15100a'
BACKGROUND_END = '#0b0b0d'
TEXT = '#f4efe6'
SECONDARY = '#a59a8c'

_quote_font = None
_footer_font = None


def _get_quote_font():
    global _quote_font
    if _quote_font is None:
        from PIL import ImageFont
        _quote_font = ImageFont.truetype(f'{RES_PATH}/fonts/arial.ttf', QUOTE_SIZE)
    return _quote_font


def _get_footer_font():
    global _footer_font
    if _footer_font is None:
        from PIL import ImageFont
        _footer_font = ImageFont.truetype(f'{RES_PATH}/fonts/arial.ttf', 28)
    return _footer_font


def month_text(timestamp: float) -> str:
    """The month of a timestamp in UTC, e.g. 12 DEC 2026 -> DEZEMBER 2026."""
    stamp = datetime.fromtimestamp(timestamp, timezone.utc)
    return f'{MONTHS[stamp.month - 1]} {stamp.year}'


def truncate(text: str, font, max_width: int) -> str:
    if font.getlength(text) <= max_width:
        return text
    while text and font.getlength(f'{text}...') > max_width:
        text = text[:-1]
    return f'{text}...'


def wrap_text(text: str, max_width: int = WIDTH - 2 * MARGIN - 36) -> list[str]:
    """Wraps the quote to the card width, measuring with the quote font."""
    quote_font = _get_quote_font()
    lines = []
    for paragraph in text.split('\n'):
        line = ''
        for word in paragraph.split():
            candidate = f'{line} {word}'.strip()
            if line and quote_font.getlength(candidate) > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES]
        lines[-1] = f'{lines[-1]}...'
    return lines


def votes_text(votes: int) -> str:
    return f'{votes} Jury-Stimme' if votes == 1 else f'{votes} Jury-Stimmen'


def create_svg(quote: str, author: str | None, when: str, votes: int, rank: int = 1,
               submission_id: int | None = None) -> str:
    """The winner card as SVG."""
    label, accent = RANKS.get(rank, RANKS[3])

    lines = wrap_text(quote)
    first = 420
    last = first + (len(lines) - 1) * QUOTE_LINE
    separator = last + 56
    height = separator + 92

    quote_text = ''.join(
        f'<text x="{MARGIN + 36}" y="{first + i * QUOTE_LINE}">{html.escape(line)}</text>'
        for i, line in enumerate(lines))

    footer_left = f'#{submission_id} · {votes_text(votes)}' if submission_id else votes_text(votes)
    footer_right = f'von {truncate(author, _get_footer_font(), 420)}' if author else 'anonym eingereicht'

    return f"""<svg width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}"
     xmlns="http://www.w3.org/2000/svg">
<defs>
    <linearGradient id="background" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="{BACKGROUND}"/>
        <stop offset="1" stop-color="{BACKGROUND_END}"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.85" cy="0.08" r="0.7">
        <stop offset="0" stop-color="{accent}" stop-opacity="0.22"/>
        <stop offset="1" stop-color="{accent}" stop-opacity="0"/>
    </radialGradient>
</defs>
<style>
    text {{ font-family: Arial, sans-serif; fill: {TEXT}; font-size: {QUOTE_SIZE}px; }}
</style>
<rect width="100%" height="100%" fill="url(#background)"/>
<rect width="100%" height="100%" fill="url(#glow)"/>
<image x="{WIDTH - 460}" y="{height - 500}" width="560" height="560" opacity="0.05"
       transform="rotate(-15 {WIDTH - 180} {height - 220})" href="{RES_PATH}/img/bullshit.png"/>
<rect width="100%" height="16" fill="{accent}"/>

<text x="{MARGIN}" y="104" style="font-size:26px;letter-spacing:6px;fill:{accent};">{label}</text>
<image x="{WIDTH - MARGIN - 120}" y="52" width="120" height="120" href="{RES_PATH}/img/bullshit.png"/>
<text x="{MARGIN}" y="196" style="font-family: Impact, sans-serif; font-size:92px;">BULLSHITPOST</text>
<text x="{MARGIN}" y="292" style="font-family: Impact, sans-serif; font-size:92px;fill:{accent};">DES MONATS</text>
<text x="{MARGIN}" y="340" style="font-size:30px;fill:{SECONDARY};">{html.escape(when)}</text>

<rect x="{MARGIN}" y="{first - 52}" width="10" height="{(len(lines) - 1) * QUOTE_LINE + 62}"
      fill="{accent}" rx="5"/>
{quote_text}

<rect x="{MARGIN}" y="{separator}" width="{WIDTH - 2 * MARGIN}" height="2" fill="#3a3229"/>
<text x="{MARGIN}" y="{separator + 50}" style="font-size:28px;fill:{SECONDARY};">{html.escape(footer_left)}</text>
<text x="{WIDTH - MARGIN}" y="{separator + 50}" text-anchor="end"
      style="font-size:28px;fill:{SECONDARY};">{html.escape(footer_right)}</text>
</svg>"""
