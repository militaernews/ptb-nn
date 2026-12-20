"""Moderation: /warn, /unwarn, /warns and /ban.

Warnings live permanently in the database (see bot.data.warnings), so they
survive restarts; only /unwarn removes one.
"""

import logging
from html import escape

from telegram import Update
from telegram.ext import Application, CallbackContext, CommandHandler
from telegram.helpers import mention_html

from bot.data import warnings as data
from bot.settings.config import ADMINS


def is_admin(update: Update) -> bool:
    return update.message is not None and update.message.from_user.id in ADMINS


def target_user(update: Update):
    """The user a moderation command is aimed at, or None."""
    message = update.message
    if message is None or message.reply_to_message is None:
        return None
    return message.reply_to_message.from_user


def user_link(user) -> str:
    return mention_html(user.id, user.first_name)


async def warn_user(update: Update, context: CallbackContext):
    await update.message.delete()
    user = target_user(update)
    if not is_admin(update) or user is None or user.id in ADMINS:
        return

    reason = ' '.join(context.args) or None
    warnings = data.add(user.id, update.message.chat_id, update.message.from_user.id, reason)
    if warnings is None:
        await update.message.reply_to_message.reply_text(
            "⚠️ Die Verwarnung konnte nicht gespeichert werden. Bitte später erneut versuchen.")
        return

    if len(warnings) > data.WARN_LIMIT:
        logging.info(f"banning {user.id} after {len(warnings)} warnings")
        await context.bot.ban_chat_member(update.message.chat_id, user.id)
        await update.message.reply_to_message.reply_text(
            f"Aufgrund wiederholter Verstöße habe ich {user_link(user)} gebannt.")
        return

    text = (f"Der Nutzer {user_link(user)} hat die Warnung {len(warnings)} von "
            f"{data.WARN_LIMIT} erhalten.")
    if reason:
        text += f"\n\nGrund: {reason}"
    else:
        text = "Hey! Das musste jetzt echt nicht sein. Bitte verhalte dich besser!\n\n" + text
    await update.message.reply_to_message.reply_text(text)


async def unwarn_user(update: Update, context: CallbackContext):
    await update.message.delete()
    user = target_user(update)
    if not is_admin(update) or user is None or user.id in ADMINS:
        return

    if not data.remove_last(user.id):
        await update.message.reply_to_message.reply_text(
            f"{user_link(user)} hat keine Verwarnung.")
        return
    remaining = len(data.list_for(user.id))
    await update.message.reply_to_message.reply_text(
        f"Dem Nutzer {user_link(user)} wurde eine Warnung erlassen, womit er nur noch "
        f"{remaining} von {data.WARN_LIMIT} hat.")


async def warns(update: Update, context: CallbackContext):
    """Shows the warnings: your own, or (as an admin) those of the replied-to user."""
    message = update.message
    sender = message.from_user
    user = target_user(update) or sender
    if user.id != sender.id and sender.id not in ADMINS:
        await message.reply_text("Nur Admins können die Verwarnungen anderer Nutzer einsehen.")
        return

    warnings = data.list_for(user.id)
    if not warnings:
        await message.reply_text(f"{user_link(user)} hat keine Verwarnungen. ✅")
        return

    lines = [f"⚠️ <b>Verwarnungen von {user_link(user)}</b> "
             f"({len(warnings)}/{data.WARN_LIMIT}): {'🟠' * min(len(warnings), data.WARN_LIMIT)}"
             f"{'⚪' * max(data.WARN_LIMIT - len(warnings), 0)}"]
    for index, warning in enumerate(warnings, 1):
        reason = f" - {escape(warning.reason)}" if warning.reason else ""
        lines.append(f"{index}. {warning.created_at:%d.%m.%Y}{reason}")
    if len(warnings) > data.WARN_LIMIT:
        lines.append("\n🚫 Der Nutzer ist gebannt.")
    else:
        lines.append("\nVerwarnungen verfallen nicht. Nach drei Verwarnungen führt der "
                     "nächste Verstoß zum Bann.")
    await message.reply_text("\n".join(lines))


async def ban_user(update: Update, context: CallbackContext):
    await update.message.delete()
    user = target_user(update)
    if not is_admin(update) or user is None or user.id in ADMINS:
        return
    await context.bot.ban_chat_member(update.message.chat_id, user.id)
    await update.message.reply_to_message.reply_text(f"{user_link(user)} wurde gebannt. 🚫")


def register_warnings(app: Application):
    data.ensure_schema()
    app.add_handler(CommandHandler("warn", warn_user))
    app.add_handler(CommandHandler("unwarn", unwarn_user))
    app.add_handler(CommandHandler("warns", warns))
    app.add_handler(CommandHandler("ban", ban_user))
