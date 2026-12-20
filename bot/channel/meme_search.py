"""Text search over the memes collection of the viz media index.

Used by the /meme command and by inline mode, so a meme can be found again
from its caption or the text in it. viz must be configured (VIZ_API_URL and
VIZ_API_KEY) - without it the search is simply unavailable.
"""

import html
import logging

import httpx
from telegram import Update
from telegram.ext import CallbackContext

from bot.channel.meme_repost import COLLECTION, TIMEOUT, message_url, posted_text
from bot.settings.config import VIZ_API_KEY, VIZ_API_URL

MAX_RESULTS = 5


def configured() -> bool:
    return bool(VIZ_API_URL and VIZ_API_KEY)


async def search(query: str, limit: int = MAX_RESULTS) -> list[dict]:
    """Search hits for a text query, best first - [] when unconfigured or on error."""
    query = query.strip()
    if not configured() or not query:
        return []
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.post(
                f'{VIZ_API_URL}/api/search/text',
                params={'collection': COLLECTION},
                headers={'x-api-key': VIZ_API_KEY},
                json={'q': query},
            )
            response.raise_for_status()
            return response.json()[:limit]
    except Exception as e:
        logging.error(f'meme search: viz search failed: {e}')
        return []


def hit_line(hit: dict, index: int) -> str:
    origin = hit.get('origin') or {}
    when = posted_text(origin) if origin.get('posted_at') else 'unbekannt'
    if origin.get('message_id'):
        return f'{index}. <a href="{message_url(origin)}">{when}</a>'
    return f'{index}. {when}'


async def meme_search(update: Update, context: CallbackContext):
    """ /meme <query> - the matching posts of the memes archive. """
    if not configured():
        await update.message.reply_text('Die Meme-Suche ist nicht eingerichtet.')
        return
    query = ' '.join(context.args)
    if not query:
        await update.message.reply_text('Benutzung: /meme <Suchbegriff>')
        return

    hits = await search(query)
    if not hits:
        await update.message.reply_text(f'Keine Memes zu „{html.escape(query)}“ gefunden.')
        return

    caption = '\n'.join(
        [f'🔎 <b>Meme zu „{html.escape(query)}“</b>'] +
        [hit_line(hit, index) for index, hit in enumerate(hits, 1)])
    thumb = hits[0].get('thumb_url')
    if thumb:
        try:
            await context.bot.send_photo(update.effective_chat.id, photo=thumb, caption=caption)
            return
        except Exception as e:
            logging.warning(f'meme search: could not send thumbnail: {e}')
    await context.bot.send_message(update.effective_chat.id, caption)
