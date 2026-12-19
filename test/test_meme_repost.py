"""Checks for the repost comment's decision logic (bot/channel/meme_repost.py).

Run with `python test/test_meme_repost.py` - no bot token or network needed.
"""

from types import SimpleNamespace
from datetime import datetime, timezone

from bot.channel import meme_repost
from bot.channel.meme_repost import earliest_sighting, first_of_media_group, is_repost, searchable

OLD = '2023-07-09T12:37:01Z'
FRESH = '2026-12-19T22:00:00Z'


def hit(score=0.99, origin=OLD, backup=None):
    link = lambda posted: None if posted is None else {'channel_id': -1001, 'message_id': 1, 'posted_at': posted}
    return {'item_id': 1, 'thumb_url': '', 'score': score, 'origin': link(origin), 'backup': link(backup)}


def test_earliest_sighting():
    assert earliest_sighting([]) is None
    assert earliest_sighting([hit(origin=None, backup=None)]) is None
    # A CLIP-only hit (below the hash threshold) is no evidence of a repost.
    assert earliest_sighting([hit(score=0.8)]) is None
    assert earliest_sighting([hit(origin='2024-01-01T00:00:00Z', backup=OLD)]).year == 2023


def test_is_repost():
    seen_at = 1766_000_000.0  # 2025-12-17
    stamp = lambda ago: datetime.fromtimestamp(seen_at - ago, timezone.utc).isoformat()
    assert not is_repost([], seen_at)
    assert is_repost([hit()], seen_at)
    # A hit from the post itself (or a near-simultaneous one) is no repost.
    assert not is_repost([hit(origin=FRESH)], seen_at)
    assert not is_repost([hit(origin=stamp(300))], seen_at)  # within the grace
    assert is_repost([hit(origin=stamp(3600))], seen_at)  # an hour older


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
