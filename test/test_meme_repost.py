"""Checks for the repost comment's decision logic (bot/channel/meme_repost.py).

Run with `python test/test_meme_repost.py` - no bot token or network needed.
"""

from datetime import datetime, timezone
from types import SimpleNamespace

from bot.channel import meme_repost
from bot.channel.meme_repost import (
    channel_post,
    earliest_link,
    first_of_media_group,
    message_url,
    posted_text,
    repost_reply,
    searchable
)

OLD = '2023-07-09T12:37:01Z'
FRESH = '2026-12-19T22:00:00Z'
# The post every hit() link points at.
POST = (-1001482614635, 17115)


def hit(score=1.0, origin=OLD, backup=None, username='nyx_memes', message_id=17115):
    link = lambda posted: None if posted is None else {
        'channel_id': -1001482614635, 'channel_username': username,
        'message_id': message_id, 'posted_at': posted
    }
    return {'item_id': 1, 'thumb_url': '', 'score': score, 'origin': link(origin), 'backup': link(backup)}


def test_hash_match():
    from bot.channel.meme_repost import hash_match
    assert hash_match(1.0)  # exact hash
    assert hash_match(1 - 2 / 64)  # a near duplicate (re-encoded)
    assert not hash_match(1 - 3 / 64)  # unrelated memes matched at 3 bits
    assert not hash_match(1 - 6 / 64)  # too far apart
    assert not hash_match(0.96)  # a CLIP cosine, not on the hash grid


def test_earliest_link():
    assert earliest_link([]) is None
    assert earliest_link([hit(origin=None, backup=None)]) is None
    # A CLIP-only hit (below the hash threshold) is no evidence of a repost.
    assert earliest_link([hit(score=0.8)]) is None
    assert earliest_link([hit(origin='2024-01-01T00:00:00Z', backup=OLD)])['posted_at'] == OLD
    # The post's own sighting is filtered out.
    assert earliest_link([hit()], exclude=POST) is None
    assert earliest_link([hit(), hit(origin='2024-01-01T00:00:00Z', message_id=99)],
                         exclude=POST)['posted_at'] == '2024-01-01T00:00:00Z'


def test_other_channels_do_not_count_as_reposts():
    """Source and backup channels hold the same media with earlier timestamps."""
    source = hit(origin='2024-01-01T00:00:00Z')
    source['origin'].update(channel_id=-1001175848329, message_id=31706, channel_username='source')

    assert earliest_link([source], channel_id=-1001482614635) is None
    # The bot no longer calls a new post a repost because of the source copy.
    assert reply([source], 1766_000_000.0, post=(-1001482614635, 1)) is None
    # A sighting in the memes channel itself still counts.
    own = hit(origin='2025-01-01T00:00:00Z', message_id=40053)
    assert reply([source, own], 1766_000_000.0, post=(-1001482614635, 1)) == (
        '<b>Repost</b> · 01 JAN 2025, 00:00', 'https://t.me/nyx_memes/40053')


def test_posted_text():
    assert posted_text({'posted_at': '2026-12-12T11:59:00Z'}) == '12 DEC 2026, 11:59'
    assert posted_text({'posted_at': OLD}) == '09 JUL 2023, 12:37'
    # Other offsets are shown in UTC, e.g. 12:59+01:00 is 11:59Z.
    assert posted_text({'posted_at': '2026-12-12T12:59:00+01:00'}) == '12 DEC 2026, 11:59'


def reply(hits, seen_at, post=None):
    """repost_reply is async (it checks thumbnails); run it to completion."""
    import asyncio

    async def run():
        return await meme_repost.repost_reply(hits, seen_at, post=post)

    return asyncio.run(run())


def test_repost_reply():
    seen_at = 1766_000_000.0  # 2025-12-17
    stamp = lambda ago: datetime.fromtimestamp(seen_at - ago, timezone.utc).isoformat()
    assert reply([], seen_at) is None
    # An old sighting is a repost: the reply says so and carries the date and link.
    assert reply([hit()], seen_at) == (
        '<b>Repost</b> · 09 JUL 2023, 12:37', 'https://t.me/nyx_memes/17115')
    # Without the post's id, a near-simultaneous sighting may be the post itself.
    assert reply([hit(origin=FRESH)], seen_at) is None
    assert reply([hit(origin=stamp(300))], seen_at) is None  # within the grace
    assert reply([hit(origin=stamp(3600))], seen_at) is not None  # an hour older
    # With it, the post's own sighting is excluded instead: a duplicate posted
    # seconds earlier is a repost...
    assert reply([hit(origin=stamp(5))], seen_at, post=(-1001482614635, 1)) is not None
    # ...but the post itself is not.
    assert reply([hit(origin=stamp(5))], seen_at, post=POST) is None


def test_blank_frame_is_no_repost(monkeypatch):
    """A blank 2022 video frame hashes like any other blank frame - skip it."""
    async def fake_usable(hit):
        return hit.get('thumb_url') != 'blank'

    monkeypatch.setattr(meme_repost, 'usable_thumb', fake_usable)
    blank = hit(origin='2022-11-08T11:30:40Z', message_id=34)
    blank['thumb_url'] = 'blank'

    assert reply([blank], 1766_000_000.0, post=(-1001482614635, 40067)) is None
    # A later, real sighting is still used.
    real = hit(origin='2025-01-01T00:00:00Z', message_id=40053)
    assert reply([blank, real], 1766_000_000.0, post=(-1001482614635, 40067)) == (
        '<b>Repost</b> · 01 JAN 2025, 00:00', 'https://t.me/nyx_memes/40053')


def test_blank_image():
    """A black frame is blank; a normal picture is not."""
    import io
    from PIL import Image
    from bot.channel.meme_repost import blank_image

    def png(pixels):
        image = Image.new('RGB', (40, 30))
        image.putdata(pixels)
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        return buffer.getvalue()

    assert blank_image(png([(0, 0, 0)] * 1200)) is True
    noise = [(x * 6 % 256, y * 8 % 256, (x * y) % 256) for y in range(30) for x in range(40)]
    assert blank_image(png(noise)) is False


def test_thumb_url(monkeypatch):
    monkeypatch.setattr(meme_repost, 'VIZ_API_URL', 'http://viz:8080')
    assert meme_repost.thumb_url(
        {'thumb_url': 'https://public.example/thumbs/abc.webp'}) == 'http://viz:8080/thumbs/abc.webp'
    assert meme_repost.thumb_url({}) == ''


def test_channel_post():
    from telegram import Chat, MessageOriginChannel
    origin = MessageOriginChannel(datetime(2026, 12, 12, tzinfo=timezone.utc),
                                  Chat(id=-1001482614635, type='channel', title='NX'), message_id=40050)
    assert channel_post(SimpleNamespace(forward_origin=origin)) == (-1001482614635, 40050)
    assert channel_post(SimpleNamespace(forward_origin=None)) is None


def test_retry_repost(monkeypatch):
    """A retry re-searches and replies once viz has indexed the earlier copy."""
    import asyncio
    from types import SimpleNamespace

    async def fake_search(context, route, file_id):
        return [hit(origin=OLD)]

    sent = []

    class FakeMessage:
        message_id = 5

        async def reply_text(self, text, **kwargs):
            sent.append((text, kwargs))

    async def run():
        monkeypatch.setattr(meme_repost, 'viz_search', fake_search)
        context = SimpleNamespace(job=SimpleNamespace(data={
            'message': FakeMessage(), 'route': 'image', 'file_id': 'f',
            'post': (-1001482614635, 1), 'attempt': 0}))
        await meme_repost.retry_repost(context)

    asyncio.run(run())
    assert sent[0][0] == '<b>Repost</b> · 09 JUL 2023, 12:37'
    assert sent[0][1]['reply_markup'].inline_keyboard[0][0].url == 'https://t.me/nyx_memes/17115'


def test_message_url():
    assert message_url({'channel_username': 'nyx_memes', 'channel_id': -1001482614635, 'message_id': 7}) == (
        'https://t.me/nyx_memes/7')
    assert message_url({'channel_username': None, 'channel_id': -1001861018052, 'message_id': 7}) == (
        'https://t.me/c/1861018052/7')


def test_first_of_media_group():
    meme_repost._media_groups.clear()
    assert first_of_media_group(None, now=1000)
    assert first_of_media_group('abc', now=1000)
    assert not first_of_media_group('abc', now=1001)
    assert first_of_media_group('def', now=1002)
    # Expired entries are pruned, so a reused id counts as new.
    assert first_of_media_group('abc', now=1100)


def test_searchable():
    empty = SimpleNamespace(photo=None, video=None, animation=None, document=None)
    assert searchable(empty) is None
    photo = SimpleNamespace(photo=[SimpleNamespace(file_id='small'), SimpleNamespace(file_id='large')],
                            video=None, animation=None, document=None)
    assert searchable(photo) == ('image', 'large')
    video_doc = SimpleNamespace(photo=None, video=None, animation=None,
                                document=SimpleNamespace(file_id='v', mime_type='video/mp4'))
    assert searchable(video_doc) == ('video', 'v')
    pdf = SimpleNamespace(photo=None, video=None, animation=None,
                          document=SimpleNamespace(file_id='p', mime_type='application/pdf'))
    assert searchable(pdf) is None


if __name__ == '__main__':
    import inspect

    for name, fn in sorted(globals().items()):
        # Tests with fixtures (e.g. monkeypatch) only run under pytest.
        if name.startswith('test_') and callable(fn) and not inspect.signature(fn).parameters:
            fn()
            print(f'{name}: ok')
