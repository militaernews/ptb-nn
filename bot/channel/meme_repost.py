"""Comments under reposts in the memes channel.

Every post in NX_MEME is auto-forwarded to the channel's discussion group, so
replying to the forwarded copy is a comment under the post. When the media of a
new post already exists in viz's "memes" collection, the bot replies there.

The earliest sighting of a hit tells whether the media is old: a hit that was
first posted just now is the post itself (viz indexed it in the meantime), so a
sighting has to predate the post by REPOST_GRACE to count as a repost.
"""

import logging
import time
from datetime import datetime

import httpx
from telegram import Message, Update
from telegram.ext import Application, CallbackContext, MessageHandler, filters

from bot.settings.config import NX_MEME_GROUP, VIZ_API_KEY, VIZ_API_URL

# viz collection the memes channel is ingested into.
COLLECTION = 'memes'
# A sighting younger than this may be the post itself, not an earlier repost.
REPOST_GRACE = 600
# Hash matches score 1 - distance/64 and the API falls back to CLIP similarity
# only without one, which lands around 0.8 for unrelated memes.
MIN_SCORE = 0.9
COMMENT = 'Repost - already in the memes collection'
TIMEOUT = httpx.Timeout(30)

# Media group ids seen lately, so an album gets one comment, not one per photo.
_media_groups: dict[str, float] = {}


def first_of_media_group(group: str | None, now: float | None = None) -> bool:
    """True for a message outside an album or the first one of it seen."""
    if group is None:
        return True
    now = time.time() if now is None else now
    for key, seen in list(_media_groups.items()):
        if now - seen > 60:
            del _media_groups[key]
    if group in _media_groups:
        return False
    _media_groups[group] = now
    return True


def searchable(message: Message) -> tuple[str, str] | None:
    """The viz search route and file id for a post's media, if viz can read it."""
    if message.photo:
        return 'image', message.photo[-1].file_id
    if message.video:
        return 'video', message.video.file_id
    if message.animation:
        return 'video', message.animation.file_id
    if message.document and (message.document.mime_type or '').startswith('video/'):
        return 'video', message.document.file_id
    return None


def posted_at(link: dict) -> datetime:
    return datetime.fromisoformat(link['posted_at'].replace('Z', '+00:00'))


def earliest_link(hits: list[dict]) -> dict | None:
    """The oldest post among every hit's origin and backup links."""
    links = [
        link
        for hit in hits
        for link in (hit.get('origin'), hit.get('backup'))
        if link and link.get('posted_at') and hit.get('score', 1) >= MIN_SCORE
    ]
    return min(links, key=posted_at, default=None)


def message_url(link: dict) -> str:
    """A t.me link to the post; private channels take the id without its -100 prefix."""
    if link.get('channel_username'):
        return f"https://t.me/{link['channel_username']}/{link['message_id']}"
    internal_id = str(link['channel_id']).removeprefix('-100')
    return f'https://t.me/c/{internal_id}/{link["message_id"]}'


def repost_comment(hits: list[dict], seen_at: float) -> str | None:
    """The comment for a repost - with a link to the earliest post - or None.

    A sighting younger than REPOST_GRACE may be the post itself (viz indexed it
    in the meantime), so only an older one proves the media was already there.
    """
    earliest = earliest_link(hits)
    if earliest is None or seen_at - posted_at(earliest).timestamp() <= REPOST_GRACE:
        return None
    return f'{COMMENT}\n{message_url(earliest)}'


async def comment_repost(update: Update, context: CallbackContext):
    message = update.message
    if message is None or not message.is_automatic_forward:
        return
    if not VIZ_API_URL or not VIZ_API_KEY:
        return
    found = searchable(message)
    if found is None or not first_of_media_group(message.media_group_id):
        return
    route, file_id = found
    seen_at = time.time()
    try:
        media = await context.bot.get_file(file_id)
        data = bytes(await media.download_as_bytearray())
    except Exception as e:
        logging.info(f'meme repost: could not download media: {e}')
        return
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.post(
                f'{VIZ_API_URL}/api/search/{route}',
                params={'collection': COLLECTION},
                headers={'x-api-key': VIZ_API_KEY},
                files={'file': (f'media.{route}', data)},
            )
            response.raise_for_status()
            hits = response.json()
    except Exception as e:
        logging.error(f'meme repost: viz search failed: {e}')
        return
    comment = repost_comment(hits, seen_at)
    if comment:
        await message.reply_text(comment, do_quote=False)


def register_meme_repost(app: Application):
    app.add_handler(
        MessageHandler(
            filters.Chat(chat_id=NX_MEME_GROUP) & filters.IS_AUTOMATIC_FORWARD & (
                filters.PHOTO | filters.VIDEO | filters.ANIMATION | filters.Document.VIDEO),
            comment_repost,
        ))
