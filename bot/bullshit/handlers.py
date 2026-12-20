"""The bullshitpost of the month, ported from ptb-bs into ptb-nn.

Users forward a message to the bot in private and confirm the submission.
Every jury member gets it with vote buttons, admins start the monthly poll
with /poll and publish the winners with /win in NX_MEME.
"""

import html
import logging
import re
import tempfile
import time

from telegram import (InlineKeyboardButton, InlineKeyboardMarkup, MessageOriginHiddenUser,
                      MessageOriginUser, ReplyKeyboardMarkup, ReplyKeyboardRemove, Update)
from telegram.error import TelegramError
from telegram.ext import (Application, CallbackContext, CallbackQueryHandler, CommandHandler,
                          MessageHandler, filters)

from bot.bullshit import data
from bot.bullshit.card import create_svg, month_text
from bot.settings.config import (ADMINS, BULLSHIT_CANDIDATES, BULLSHIT_JURY, BULLSHIT_PERIOD,
                                 NX_MEME)
from bot.util.helper import export_svg

SUBMIT = 'Einsenden ✅'
DISCARD = 'Verwerfen ❌'

INTRO = (
    'Hier sammeln wir den größten Unsinn des Monats 💩\n\n'
    'Leite mir einfach eine fragwürdige Nachricht weiter oder schicke einen Screenshot davon. '
    'Ich frage danach, ob ich sie einsenden soll. Die Jury bewertet die Einsendungen, '
    'und am Ende des Monats küren wir den Bullshitpost des Monats.\n\n'
    'Mit /settings kannst du einstellen, ob du anonym bleibst.'
)

MEDALS = {1: '🏆', 2: '🥈', 3: '🥉'}


class ForwardedFromUser(filters.MessageFilter):
    """Forwarded messages whose origin is a (possibly hidden) user."""

    def filter(self, message):
        return isinstance(message.forward_origin, (MessageOriginUser, MessageOriginHiddenUser))


def submission_values(update: Update) -> dict | None:
    """The submission fields for a forwarded message, or None if it's no user forward."""
    origin = update.message.forward_origin
    if isinstance(origin, MessageOriginUser):
        author_id, name = origin.sender_user.id, origin.sender_user.first_name
    elif isinstance(origin, MessageOriginHiddenUser):
        author_id, name = None, origin.sender_user_name
    else:
        return None
    return {
        'user_id': update.message.from_user.id,
        'author_name': name,
        'author_id': author_id,
        'quote': update.message.text,
        'created_at': round(time.time()),
    }


async def start(update: Update, _: CallbackContext):
    await update.message.reply_text(INTRO)


async def submission(update: Update, context: CallbackContext):
    values = submission_values(update)
    if values is None:
        return
    if values['author_id'] == values['user_id'] or (
            values['author_id'] is None and values['author_name'] == update.message.from_user.first_name):
        await update.message.reply_text(
            'Deine eigenen Beiträge kannst du nicht einreichen, das nimmt ja den ganzen Spaß dabei 😉')
        return
    context.user_data['submission'] = values
    await update.message.reply_text(
        'Möchtest du diese Nachricht wirklich einsenden?',
        reply_markup=ReplyKeyboardMarkup([[SUBMIT, DISCARD]], one_time_keyboard=True, resize_keyboard=True))


async def save_submission(update: Update, context: CallbackContext):
    values = context.user_data.get('submission')
    if not values:
        await update.message.reply_text('Du musst mir erst eine Nachricht weiterleiten 😉')
        return
    context.user_data['submission'] = None
    submission_id = data.create_submission(data.Submission(**values))
    if submission_id is None:
        await update.message.reply_text('Speichern hat nicht geklappt, bitte versuch es noch einmal.')
        return

    for jury_user_id in BULLSHIT_JURY:
        if jury_user_id == update.effective_user.id:
            continue
        try:
            await context.bot.send_message(
                jury_user_id,
                f'<b>Ist der folgende Post für dich Bullshit?</b>\n\n<i>{html.escape(values["quote"])}</i>',
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton('Bullshit! 💩', callback_data=f'bs_yes_{submission_id}')],
                    [InlineKeyboardButton('Langweilig 🥱', callback_data=f'bs_no_{submission_id}')]]))
        except TelegramError as e:
            logging.warning(f'bullshit: could not message jury member {jury_user_id}: {e}')

    await update.message.reply_text(
        'Danke! Deine Einsendung wurde gespeichert.\n\nDie Jury wird nun darüber abstimmen.',
        reply_markup=ReplyKeyboardRemove())


async def cancel_submission(update: Update, context: CallbackContext):
    context.user_data['submission'] = None
    await update.message.reply_text(
        'Deine Einsendung wird nicht gespeichert. Wenn du Bullshit hast, dann lass es mich wissen 😉',
        reply_markup=ReplyKeyboardRemove())


async def vote(update: Update, context: CallbackContext, up: bool):
    query = update.callback_query
    submission_id = int(query.data.rsplit('_', 1)[1])
    if up:
        data.upvote(submission_id)
        result = 'Für dich ist dieser Post Bullshit! 💩'
    else:
        data.downvote(submission_id)
        result = 'Du fandest diesen Post langweilig 🥱'

    text = (query.message.text_html_urled or '').replace(
        '<b>Ist der folgende Post für dich Bullshit?</b>\n\n', '')
    await query.edit_message_text(f'{text}\n\n<b>{result}</b>')
    await query.answer()


async def vote_up(update: Update, context: CallbackContext):
    await vote(update, context, True)


async def vote_down(update: Update, context: CallbackContext):
    await vote(update, context, False)


def poll_option(candidate) -> str:
    """A poll option for a candidate, at most Telegram's 100 characters."""
    return f'#{candidate.submission_id} – {" ".join(candidate.quote.split()[:5])}...'[:100]


async def poll_cmd(update: Update, context: CallbackContext):
    if data.latest_open_poll() is not None:
        await update.message.reply_text('Es läuft schon eine Umfrage. Schließe sie erst mit /win.')
        return

    candidates = data.get_candidates(round(time.time()), BULLSHIT_PERIOD, BULLSHIT_CANDIDATES)
    if len(candidates) == 0:
        await update.message.reply_text(
            'Es gibt keine Einträge mehr in der Datenbank, die noch nicht gewonnen haben.')
        return
    if len(candidates) < 3:
        await update.message.reply_text('Für die Auswahl des Siegers sollte es mindestens 3 Kandidaten geben.')
        return

    ids = [candidate.submission_id for candidate in candidates]
    data.set_won(ids)

    for i, candidate in enumerate(candidates):
        await context.bot.send_message(
            NX_MEME,
            f'<b>{i + 1}. Kandidat: Einreichung #{candidate.submission_id}</b>\n\n'
            f'<i>{html.escape(candidate.quote)}</i>\n\n'
            f'Bullshit einsenden 👉🏼 @{context.bot.username} 💩')

    message = await context.bot.send_poll(
        NX_MEME,
        question='Welcher Kandidat hat komplett ein Rad ab? 😁',
        options=[poll_option(candidate) for candidate in candidates],
        allows_multiple_answers=True)
    data.save_poll(message.id, ids)
    await update.message.reply_text(f'Umfrage mit {len(candidates)} Kandidaten gestartet.')


def winner_caption(winner, position: int, poll_votes: int, bot_username: str) -> str:
    medal = MEDALS.get(position, '')
    if position == 1:
        return (f'🏆 <b>Herzlichen Glückwunsch, Kandidat #{winner.submission_id}!</b>\n\n'
                f'{poll_votes} Nutzer und {winner.votes} Jury-Mitglieder fanden, dass dein Beitrag '
                f'absoluter Bullshit ist!\n\n'
                f'Bullshit einsenden 👉🏼 @{bot_username} 💩')
    return (f'{medal} <b>Platz {position} mit {winner.votes} Jury-Stimmen: '
            f'Kandidat #{winner.submission_id}</b>\n\n<i>{html.escape(winner.quote)}</i>')


async def win_cmd(update: Update, context: CallbackContext):
    poll_row = data.latest_open_poll()
    if poll_row is None:
        await update.message.reply_text('Es gibt keine offene Umfrage. Starte eine mit /poll.')
        return
    try:
        poll = await context.bot.stop_poll(NX_MEME, poll_row.poll_id)
    except TelegramError as e:
        logging.error(f'bullshit: closing poll: {e}')
        await update.message.reply_text(
            'Die Umfrage konnte nicht geschlossen werden. Mit /poll kannst du eine neue starten.')
        return
    data.close_poll(poll_row.poll_id)

    candidate_ids = list(poll_row.candidate_ids)
    best = max((answer.voter_count for answer in poll.options), default=0)
    winner_ids = [candidate_ids[i] for i, answer in enumerate(poll.options) if answer.voter_count == best]
    winners = data.get_submissions(winner_ids)[:3]
    if not winners:
        await update.message.reply_text('Zu den Gewinnern der Umfrage gibt es keine Einsendungen mehr.')
        return

    await context.bot.send_message(NX_MEME, 'Ihr habt abgestimmt! Wer hat gewonnen?')

    when = month_text(poll_row.created_at)
    for position, winner in enumerate(winners, start=1):
        with tempfile.TemporaryDirectory() as directory:
            path = f'{directory}/{winner.submission_id}'
            export_svg(create_svg(winner.quote, winner.author_name, when, winner.votes,
                                  position, winner.submission_id), path)
            with open(f'{path}.png', 'rb') as photo:
                await context.bot.send_photo(
                    NX_MEME, photo,
                    caption=winner_caption(winner, position, best, context.bot.username))

    summary = '\n'.join(f'{MEDALS.get(position, position)} #{winner.submission_id}: {winner.votes} '
                        f'Jury-Stimmen' for position, winner in enumerate(winners, start=1))
    await update.message.reply_text(f'Veröffentlicht: {best} Nutzer-Stimmen.\n{summary}')


def preferences_keyboard(preferences: data.Preferences) -> InlineKeyboardMarkup:
    values = {'anonymous': preferences.stay_anonymous}
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            f'{label} {"✅" if values[key] else "❌"}',
            callback_data=f'bs_pref_{key}_{values[key]}')]
        for key, (_, label) in data.PREFERENCES.items()])


async def select_preferences(update: Update, context: CallbackContext):
    user_id = update.message.from_user.id
    preferences = data.get_preferences(user_id) or data.create_preferences(user_id)
    if preferences is None:
        await update.message.reply_text('Konnte die Einstellungen nicht laden.')
        return
    await update.message.reply_text('Einstellungen', reply_markup=preferences_keyboard(preferences))


async def toggle_preferences(update: Update, context: CallbackContext):
    query = update.callback_query
    key, state = query.data.removeprefix('bs_pref_').rsplit('_', 1)
    preferences = data.set_preferences(query.from_user.id, key, state != 'True')
    if preferences is None:
        await query.answer('Unbekannte Einstellung', show_alert=True)
        return
    await query.edit_message_reply_markup(preferences_keyboard(preferences))
    await query.answer()


def register_bullshit(app: Application):
    data.ensure_schema()

    app.add_handler(CommandHandler('bullshit', start, filters.ChatType.PRIVATE))
    app.add_handler(MessageHandler(
        filters.FORWARDED & filters.TEXT & filters.ChatType.PRIVATE & ForwardedFromUser(), submission))
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.Regex(f'^{re.escape(SUBMIT)}$'), save_submission))
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.Regex(f'^{re.escape(DISCARD)}$'), cancel_submission))

    app.add_handler(CallbackQueryHandler(vote_up, r'^bs_yes_\d+$'))
    app.add_handler(CallbackQueryHandler(vote_down, r'^bs_no_\d+$'))
    app.add_handler(CallbackQueryHandler(toggle_preferences, r'^bs_pref_'))

    app.add_handler(CommandHandler('poll', poll_cmd, filters.User(ADMINS)))
    app.add_handler(CommandHandler('win', win_cmd, filters.User(ADMINS)))
    app.add_handler(CommandHandler('settings', select_preferences, filters.ChatType.PRIVATE))
