"""Checks for the YouTube download helpers (bot/group/youtubedownload.py).

Run with `python test/test_youtubedownload.py` - no bot token or network needed.
"""

import inspect

from bot.group import youtubedownload
from bot.group.youtubedownload import video_url

VIDEO = 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'


def test_video_url():
    assert video_url(f'look at this {VIDEO} !') == VIDEO
    assert video_url('https://youtu.be/dQw4w9WgXcQ?t=10') == VIDEO
    assert video_url('https://youtube.com/shorts/dQw4w9WgXcQ') == VIDEO
    assert video_url('https://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ') == VIDEO
    assert video_url('https://www.youtube.com/live/dQw4w9WgXcQ') == VIDEO
    assert video_url('no video here') is None
    assert video_url('') is None


def test_download_options_use_pot_provider_and_cookies(tmp_path, monkeypatch):
    cookies = tmp_path / 'cookies.txt'
    cookies.write_text('# Netscape HTTP Cookie File\n')
    monkeypatch.setattr(youtubedownload, 'POT_PROVIDER_URL', 'http://pot.test:4416')
    monkeypatch.setattr(youtubedownload, 'COOKIES_FILE', str(cookies))

    options = youtubedownload.download_options(str(tmp_path))

    assert options['extractor_args'] == {
        'youtubepot-bgutilhttp': {'base_url': ['http://pot.test:4416']},
    }
    # The cookie file is copied, so yt-dlp can never rewrite the original.
    copy = tmp_path / '.cookies.txt'
    assert options['cookiefile'] == str(copy)
    assert copy.read_text() == '# Netscape HTTP Cookie File\n'


def test_download_options_skip_unset_helpers(tmp_path, monkeypatch):
    monkeypatch.setattr(youtubedownload, 'POT_PROVIDER_URL', '')
    monkeypatch.setattr(youtubedownload, 'COOKIES_FILE', str(tmp_path / 'missing.txt'))

    options = youtubedownload.download_options(str(tmp_path))

    assert 'extractor_args' not in options
    assert 'cookiefile' not in options


if __name__ == '__main__':
    # The pytest-style tests need fixtures, so only the plain ones run here.
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn) and not inspect.signature(fn).parameters:
            fn()
            print(f'{name}: ok')
