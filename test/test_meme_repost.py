"""Checks for the repost comment's decision logic (bot/channel/meme_repost.py).

Run with `python test/test_meme_repost.py` - no bot token or network needed.
"""

from datetime import datetime, timezone
from types import SimpleNamespace

from bot.channel import meme_repost
from bot.channel.meme_repost import (
    earliest_link,
    first_of_media_group,
    message_url,
    repost_comment,
    searchable
)

OLD = '2023-07-09T12:37:01Z'
FRESH = '2026-12-19T22:00:00Z'


def hit(score=0.99, origin=OLD, backup=None, username='nyx_memes'):
    link = lambda posted: None if posted is None else {
        'channel_id': -1001482614635, 'channel_username': username,
        'message_id': 17115, 'posted_at': posted
    }
    return {'item_id': 1, 'thumb_url': '', 'score': score, 'origin': link(origin), 'backup': link(backup)}


def test_earliest_link():
    assert earliest_link([]) is None
    assert earliest_link([hit(origin=None, backup=None)]) is None
    # A CLIP-only hit (below the hash threshold) is no evidence of a repost.
    assert earliest_link([hit(score=0.8)]) is None
    assert earliest_link([hit(origin='2024-01-01T00:00:00Z', backup=OLD)])['posted_at'] == OLD


def test_repost_comment():
    seen_at = 1766_000_000.0  # 2025-12-17
    stamp = lambda ago: datetime.fromtimestamp(seen_at - ago, timezone.utc).isoformat()
    assert repost_comment([], seen_at) is None
    # An old sighting is a repost: the comment carries its link.
    assert repost_comment([hit()], seen_at) == (
        'Repost - already in the memes collection\nhttps://t.me/nyx_memes/17115')
    # A hit from the post itself (or a near-simultaneous one) is no repost.
    assert repost_comment([hit(origin=FRESH)], seen_at) is None
    assert repost_comment([hit(origin=stamp(300))], seen_at) is None  # within the grace
    assert repost_comment([hit(origin=stamp(3600))], seen_at) is not None  # an hour older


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
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print(f'{name}: ok')
