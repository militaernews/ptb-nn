"""Checks for the YouTube link parsing (bot/group/youtubedownload.py).

Run with `python test/test_youtubedownload.py` - no bot token or network needed.
"""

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


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print(f'{name}: ok')
