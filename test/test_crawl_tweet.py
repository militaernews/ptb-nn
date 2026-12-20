"""Checks for the tweet card's pure logic (bot/channel/crawl_tweet.py).

Run with `python test/test_crawl_tweet.py` - no bot token or network needed.
"""

from datetime import datetime, timezone

from bot.channel.crawl_tweet import PATTERN_TWITTER, date_text, tweet_svg, wrap_text


def test_pattern():
    assert PATTERN_TWITTER.search('see https://x.com/jack/status/20?s=20').group(1) == '20'
    assert PATTERN_TWITTER.search('https://twitter.com/jack/status/123').group(1) == '123'
    assert PATTERN_TWITTER.search('https://x.com/jack') is None


def test_date_text():
    # The API's created_timestamp is UTC ("Tue Mar 21 20:50:14 +0000 2006").
    assert date_text(1142974214) == '21 MAR 2006, 20:50'


def test_wrap_text():
    assert wrap_text('hello world') == ['hello world']
    assert wrap_text('one\ntwo') == ['one', 'two']
    lines = wrap_text('word ' * 100)
    assert len(lines) > 1
    # Nothing is lost while wrapping.
    assert ' '.join(lines).replace('...', '') == ('word ' * 100).strip()


def test_tweet_svg():
    stamp = int(datetime(2026, 12, 12, 11, 59, tzinfo=timezone.utc).timestamp())
    svg = tweet_svg({
        'text': 'A & B 😀',
        'author': {'name': 'Nyx <3', 'screen_name': 'nyx'},
        'created_timestamp': stamp,
    })
    assert '<svg' in svg and svg.endswith('</svg>')
    assert 'A &amp; B' in svg
    assert '<3' not in svg.replace('&lt;3', '')
    assert '12 DEC 2026, 11:59' in svg
    assert '@nyx' in svg


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print(f'{name}: ok')
