"""Comments under reposts in the memes channel.

Every post in NX_MEME is auto-forwarded to the channel's discussion group, so
replying to the forwarded copy is a comment under the post. When the media of a
new post already exists in viz's "memes" collection, the bot replies there.

The earliest sighting of a hit tells whether the media was already posted: the
auto-forward carries the channel post's id, so a hit on that very post is the
post itself (viz indexed it in the meantime) and is ignored - any other, older
sighting is a repost. Only sightings in the memes channel itself count: source
and backup channels hold the same media with earlier timestamps, and matching
them would call every curated meme a repost. Only without that id a sighting
has to predate the post by REPOST_GRACE to count.
"""

import logging
import time
from datetime import datetime, timezone
from io import BytesIO

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Message, MessageOriginChannel, Update
from telegram.ext import Application, CallbackContext, MessageHandler, filters

from bot.settings.config import NX_MEME, NX_MEME_GROUP, VIZ_API_KEY, VIZ_API_URL

# viz collection the memes channel is ingested into.
COLLECTION = 'memes'
# A sighting younger than this may be the post itself, not an earlier repost.
REPOST_GRACE = 600
# viz scores a hash match as 1 - hamming_distance/64 and a CLIP neighbour as
# cosine similarity. Only scores on that grid are a real media match - a meme
# that merely looks similar must not count as a repost. Real reposts (a
# re-upload, so re-encoded) sit within 2 bits; 3 bits already matched two
# unrelated memes, so the radius stays tight.
HASH_BITS = 64
MAX_HASH_DISTANCE = 2
# A thumbnail flatter than this is a blank frame, not a meme (grayscale stddev).
MIN_THUMB_STDDEV = 8
# A duplicate posted seconds after its original may not be indexed yet when the
# first search runs, so the search is repeated after these delays (in seconds).
RETRY_DELAYS = (60, 300)
LABEL = 'Repost'
ORIGINAL = 'Original'
# English month names so the text reads the same whatever the server locale.
MONTHS = ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN',
          'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')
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


def channel_post(message: Message) -> tuple[int, int] | None:
    """The (channel id, message id) of the post an auto-forward came from."""
    origin = message.forward_origin
    if isinstance(origin, MessageOriginChannel):
        return origin.chat.id, origin.message_id
    return None


def hash_match(score: float) -> bool:
    """True when the score is a perceptual-hash match, not a CLIP neighbour."""
    steps = round(score * HASH_BITS)
    return (HASH_BITS - steps) <= MAX_HASH_DISTANCE and abs(score - steps / HASH_BITS) < 1e-6


def thumb_url(hit: dict) -> str:
    """The hit's thumbnail through the configured viz API (its stored URL may be
    a public host the container cannot reach)."""
    key = (hit.get('thumb_url') or '').rsplit('/', 1)[-1]
    return f'{VIZ_API_URL}/thumbs/{key}' if key and VIZ_API_URL else ''


def blank_image(data: bytes) -> bool:
    """True for a near-uniform image (a black/fade frame), not a meme."""
    from PIL import Image, ImageStat

    image = Image.open(BytesIO(data)).convert('L')
    return max(ImageStat.Stat(image).stddev) < MIN_THUMB_STDDEV


async def usable_thumb(hit: dict) -> bool:
    """False for blank thumbnails.

    Fade and black frames from videos are indexed like any other image, and
    their hash matches every other blank frame - a 2022 album frame matched a
    2026 post this way. A near-uniform thumbnail is no evidence of a repost.
    """
    url = thumb_url(hit)
    if not url:
        return True
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(url)
            response.raise_for_status()
        return not blank_image(response.content)
    except Exception as e:
        # Don't lose real reposts just because the thumbnail is unreachable.
        logging.warning(f'meme repost: could not check thumbnail {url}: {e}')
        return True


def candidate_links(hits: list[dict], exclude: tuple[int, int] | None = None,
                    channel_id: int | None = None) -> list[tuple[dict, dict]]:
    """(link, hit) pairs that could prove a repost, oldest sighting first.

    With channel_id, only sightings of that channel count: the memes collection
    also holds source and backup channels, and their copy of the same media
    predates the post - matching them would call every curated meme a repost.
    """
    pairs = [
        (link, hit)
        for hit in hits
        for link in (hit.get('origin'), hit.get('backup'))
        if link and link.get('posted_at') and hash_match(hit.get('score', 1))
        and (channel_id is None or link.get('channel_id') == channel_id)
        and (exclude is None
             or (link.get('channel_id'), link.get('message_id')) != exclude)
    ]
    return sorted(pairs, key=lambda pair: posted_at(pair[0]))


def earliest_link(hits: list[dict], exclude: tuple[int, int] | None = None,
                  channel_id: int | None = None) -> dict | None:
    """The oldest post among every hit's origin and backup links, minus exclude."""
    pairs = candidate_links(hits, exclude=exclude, channel_id=channel_id)
    return pairs[0][0] if pairs else None


def message_url(link: dict) -> str:
    """A t.me link to the post; private channels take the id without its -100 prefix."""
    if link.get('channel_username'):
        return f"https://t.me/{link['channel_username']}/{link['message_id']}"
    internal_id = str(link['channel_id']).removeprefix('-100')
    return f'https://t.me/c/{internal_id}/{link["message_id"]}'


def posted_text(link: dict) -> str:
    """The post's date and time in UTC as text, e.g. 12 DEC 2026, 11:59."""
    stamp = posted_at(link).astimezone(timezone.utc)
    return (f'{stamp.day:02d} {MONTHS[stamp.month - 1]} {stamp.year}, '
            f'{stamp.hour:02d}:{stamp.minute:02d}')


async def repost_reply(hits: list[dict], seen_at: float,
                       post: tuple[int, int] | None = None) -> tuple[str, str] | None:
    """The text and original post URL for a repost reply, or None.

    Candidates are checked oldest first; a blank frame is skipped since its hash
    matches any other blank frame. With the post's own id known, its sighting is
    filtered out and any older sighting proves the media was already there -
    even seconds earlier, which is exactly a duplicate. Without it, a sighting
    younger than REPOST_GRACE may be the post itself (viz indexed it in the
    meantime).
    """
    for link, hit in candidate_links(hits, exclude=post, channel_id=NX_MEME):
        if post is None and seen_at - posted_at(link).timestamp() <= REPOST_GRACE:
            return None
        if not await usable_thumb(hit):
            continue
        return f'<b>{LABEL}</b> · {posted_text(link)}', message_url(link)
    return None


async def viz_search(context: CallbackContext, route: str, file_id: str) -> list[dict]:
    media = await context.bot.get_file(file_id)
    data = bytes(await media.download_as_bytearray())
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.post(
            f'{VIZ_API_URL}/api/search/{route}',
            params={'collection': COLLECTION},
            headers={'x-api-key': VIZ_API_KEY},
            files={'file': (f'media.{route}', data)},
        )
        response.raise_for_status()
        return response.json()


async def send_repost_reply(message: Message, reply: tuple[str, str]):
    text, url = reply
    # Quoting the auto-forwarded post keeps the reply attached to it as a comment.
    await message.reply_text(
        text,
        do_quote=True,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(ORIGINAL, url=url)]]),
    )


def log_decision(prefix: str, hits: list[dict], message_id: int, post: tuple[int, int] | None,
                 reply: tuple[str, str] | None):
    best = max((hit.get('score') or 0 for hit in hits), default=0)
    earliest = earliest_link(hits, channel_id=NX_MEME)
    logging.info(
        f'meme repost{prefix}: {len(hits)} hits (best {best:.3f}), post {message_id}, '
        f'origin {post}, earliest '
        f'{earliest and (earliest.get("channel_id"), earliest.get("message_id"), earliest.get("posted_at"))}, '
        f'reply {reply is not None}')


def schedule_retry(context: CallbackContext, message: Message, route: str, file_id: str,
                   post: tuple[int, int] | None, attempt: int = 0):
    """Searches again later - viz may not have indexed the earlier copy yet."""
    if context.job_queue is None or attempt >= len(RETRY_DELAYS):
        return
    context.job_queue.run_once(
        retry_repost, RETRY_DELAYS[attempt],
        data={'message': message, 'route': route, 'file_id': file_id,
              'post': post, 'attempt': attempt},
        name=f'repost_{message.message_id}_{attempt}')


async def retry_repost(context: CallbackContext):
    job = context.job.data
    try:
        hits = await viz_search(context, job['route'], job['file_id'])
    except Exception as e:
        logging.error(f'meme repost retry: viz search failed: {e}')
        return
    reply = await repost_reply(hits, time.time(), post=job["post"])
    log_decision(f' retry {job["attempt"]}', hits, job['message'].message_id, job['post'], reply)
    if reply:
        await send_repost_reply(job['message'], reply)
    else:
        schedule_retry(context, job['message'], job['route'], job['file_id'],
                       job['post'], job['attempt'] + 1)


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
    try:
        hits = await viz_search(context, route, file_id)
    except Exception as e:
        logging.error(f'meme repost: viz search failed: {e}')
        return
    post = channel_post(message)
    reply = await repost_reply(hits, time.time(), post=post)
    log_decision('', hits, message.message_id, post, reply)
    if reply:
        await send_repost_reply(message, reply)
    elif post is not None:
        schedule_retry(context, message, route, file_id, post)


def register_meme_repost(app: Application):
    app.add_handler(
        MessageHandler(
            filters.Chat(chat_id=NX_MEME_GROUP) & filters.IS_AUTOMATIC_FORWARD & (
                filters.PHOTO | filters.VIDEO | filters.ANIMATION | filters.Document.VIDEO),
            comment_repost,
        ))
