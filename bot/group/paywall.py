""" /paywall <url> - alternative links for a paywalled article.

The services are plain link templates, so the command never fetches the
article itself: the user picks whichever mirror has it.
"""

import re
from html import escape
from urllib.parse import quote, urlparse

from telegram import (InlineKeyboardButton, InlineKeyboardMarkup, InlineQueryResultArticle,
                      InputTextMessageContent, Update)
from telegram.ext import Application, CallbackContext, CommandHandler

# 12ft.io and 1ft.io were dropped - both were offline when this was written;
# add them back as 'https://12ft.io/{url}' once they respond again.
SERVICES = (
    ('archive.today', 'https://archive.ph/newest/{url}'),
    ('Wayback Machine', 'https://web.archive.org/web/{url}'),
    ('removepaywall', 'https://www.removepaywall.com/search?src={query}'),
    ('smry.ai', 'https://smry.ai/{url}'),
    ('Jina Reader', 'https://r.jina.ai/{url}'),
)

_URL = re.compile(r'^https?://', re.IGNORECASE)


def normalize_url(raw: str) -> str | None:
    """A full http(s) URL from the command arguments, or None."""
    url = (raw or '').strip().strip('<>')
    if not url:
        return None
    if not _URL.match(url):
        url = f'https://{url}'
    parsed = urlparse(url)
    if parsed.scheme not in ('http', 'https') or not parsed.netloc or '.' not in parsed.netloc:
        return None
    return url


def paywall_links(url: str) -> list[tuple[str, str]]:
    """(label, link) for every mirror service."""
    return [(label, template.format(url=url, query=quote(url, safe='')))
            for label, template in SERVICES]


def inline_articles(query: str) -> list[InlineQueryResultArticle]:
    """One inline result per mirror when the query is a URL, otherwise []."""
    url = normalize_url(query)
    if url is None:
        return []
    return [InlineQueryResultArticle(
        id=f'paywall-{index}',
        title=label,
        description=link,
        input_message_content=InputTextMessageContent(link),
        url=link,
    ) for index, (label, link) in enumerate(paywall_links(url))]


async def paywall(update: Update, context: CallbackContext):
    url = normalize_url(' '.join(context.args))
    if url is None:
        await update.message.reply_text('Benutzung: /paywall <url>\n\nBeispiel: /paywall spiegel.de/artikel')
        return

    links = paywall_links(url)
    text = (f'🔓 <b>Paywall-Links für</b> {escape(url)}\n\n' +
            '\n'.join(f'• <a href="{link}">{label}</a>' for label, link in links))
    await update.message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton(label, url=link)] for label, link in links]))


def register_paywall(app: Application):
    app.add_handler(CommandHandler('paywall', paywall))
