import logging

from telegram import Update
from telegram.ext import CallbackContext

from bot.group.bingo import handle_bingo
from bot.group.putin_terms import corrections


async def handle_putin_dict(update: Update, _: CallbackContext):
    matches = corrections(update.message.text)

    if matches:
        logging.info(f"{update.message.text} -------{matches}")
        text = "☝🏼 Laut der neuen putin'schen Rechtschreibung hast du hier ein paar Fehler gemacht:"
        for k, v in matches:
            text += f"\n\n❗️ „{k}” muss „{v}” lauten!"
        await update.message.reply_text(text)


async def handle_other_chats(update: Update, context: CallbackContext):
    await handle_bingo(update, context)
    await handle_putin_dict(update, context)
