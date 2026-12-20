"""Downloads YouTube videos linked in chats and posts them as Telegram videos."""

import asyncio
import html
import logging
import re
import tempfile
from pathlib import Path

import imageio_ffmpeg
import yt_dlp
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import CallbackContext

# Group 1 is the video id, e.g. https://youtu.be/dQw4w9WgXcQ -> dQw4w9WgXcQ.
YT_PATTERN = re.compile(
    r'(?:https?://)?(?:[\w-]+\.)?(?:youtube\.com|youtu\.be)/'
    r'(?:watch\?(?:[^\s#&]*&)*v=|embed/|shorts/|live/|v/)?([\w-]{11})')

# Telegram bots can upload 50 MB, so stay below that.
MAX_FILESIZE = 48 * 1024 * 1024


def video_url(text: str) -> str | None:
    """The canonical YouTube URL for the first video linked in text."""
    match = YT_PATTERN.search(text or '')
    if match is None:
        return None
    return f'https://www.youtube.com/watch?v={match.group(1)}'


def download(url: str, directory: str) -> tuple[Path, dict]:
    """Downloads the video into directory and returns its file and yt-dlp info."""
    options = {
        'outtmpl': f'{directory}/%(id)s.%(ext)s',
        'noplaylist': True,
        'quiet': True,
        'no_warnings': True,
        'noprogress': True,
        # imageio-ffmpeg bundles the binary, so separate streams can be merged
        # even though the container has no system ffmpeg.
        'ffmpeg_location': imageio_ffmpeg.get_ffmpeg_exe(),
        'merge_output_format': 'mp4',
        'format': ('bv*[ext=mp4][filesize<48M]+ba[ext=m4a]/bv*[filesize<48M]+ba/'
                   'b[filesize<48M]/bv*+ba/b'),
        'max_filesize': MAX_FILESIZE,
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
    path = Path(info['requested_downloads'][0]['filepath'])
    if not path.exists():
        raise ValueError(f'Downloaded file missing: {path}')
    if path.stat().st_size > MAX_FILESIZE:
        raise ValueError(f'Video is too large for Telegram: {path.stat().st_size} bytes')
    return path, info


async def get_youtube_video(update: Update, context: CallbackContext):
    message = update.message
    if message is None:
        return
    url = video_url(message.text or message.caption or '')
    if url is None:
        return
    status = await message.reply_text('Downloading video... please wait.')
    await context.bot.send_chat_action(message.chat_id, ChatAction.UPLOAD_VIDEO)
    with tempfile.TemporaryDirectory() as directory:
        try:
            path, info = await asyncio.to_thread(download, url, directory)
        except Exception as e:
            logging.error(f'youtube download: {e}')
            await status.edit_text('Could not download that video.')
            return
        title = html.escape(info.get('title') or 'Video')
        uploader = html.escape(info.get('uploader') or '')
        caption = f'<b>{title}{f" - {uploader}" if uploader else ""}</b>\n\n{url}'[:1024]
        with open(path, 'rb') as video:
            await message.reply_video(video, caption=caption, supports_streaming=True)
    await status.delete()
