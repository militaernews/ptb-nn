import logging

import requests
from telegram import Update, ReplyKeyboardMarkup, WebAppInfo, KeyboardButton, \
    InlineQueryResultArticle, InputTextMessageContent, LinkPreviewOptions
from telegram.ext import CallbackContext, Application, CommandHandler, filters
from telegram.helpers import mention_html

from bot.channel.meme_repost import message_url, posted_text
from bot.channel.meme_search import meme_search, search as search_memes
from bot.group.paywall import inline_articles
from bot.group.putin_terms import corrections
from bot.settings.commands import overview
from bot.settings.config import ADMINS, ADMIN_GROUP, ADMIN_GROUPS, RES_PATH
from bot.util.helper import reply_photo, reply_html


async def maps(update: Update, context: CallbackContext):
    await reply_html(update, context, "maps")


async def loss(update: Update, context: CallbackContext):
    await reply_html(update, context, "loss")


async def stats(update: Update, context: CallbackContext):
    await reply_html(update, context, "stats")


async def cmd(update: Update, context: CallbackContext):
    """The command overview - the same list the /setup menu is built from."""
    await update.message.reply_text(overview(include_admin=update.message.from_user.id in ADMINS))


async def duden(update: Update, context: CallbackContext):
    await reply_photo(update, context, "duden.jpg")


async def argu(update: Update, context: CallbackContext):
    await reply_photo(update, context, "argu.jpg")


async def disso(update: Update, context: CallbackContext):
    await reply_photo(update, context, "disso.jpg")


async def wissen(update: Update, context: CallbackContext):
    await reply_photo(update, context, "wissen.jpg")


async def hominem(update: Update, context: CallbackContext):
    await reply_photo(update, context, "hominem.jpg")


async def deutsch(update: Update, context: CallbackContext):
    await reply_photo(update, context, "deutsch.png")


async def vs(update: Update, context: CallbackContext):
    await reply_photo(update, context, "vs.jpg")


async def front(update: Update, context: CallbackContext):
    await reply_photo(update, context, "front.png")


async def short(update: Update, context: CallbackContext):
    await reply_html(update, context, "short")

    await update.message.reply_text("Viel Spaß mit der crappy Website xddd", reply_markup=ReplyKeyboardMarkup([
        [KeyboardButton("Öffne mich hart!", web_app=WebAppInfo("https://4142-91-33-115-20.ngrok-free.app"))]
    ], resize_keyboard=True, one_time_keyboard=True))


async def inline_query(update: Update, _: CallbackContext):
    """Inline results: paywall mirrors for a URL, Putin-dictionary corrections and the meme archive."""
    query = update.inline_query.query.strip()
    # A URL is unambiguous - offer the paywall mirrors and nothing else.
    results = inline_articles(query)

    if query and not results:
        for term, value in corrections(query)[:3]:
            results.append(InlineQueryResultArticle(
                id=f"dict-{term}",
                title=f'„{term}“ → {value}',
                description="Putin'sche Rechtschreibung",
                input_message_content=InputTextMessageContent(f'„{term}“ muss „{value}“ lauten!'),
            ))

        for hit in await search_memes(query):
            origin = hit.get('origin') or {}
            url = message_url(origin) if origin.get('message_id') else None
            when = posted_text(origin) if origin.get('posted_at') else 'Meme'
            results.append(InlineQueryResultArticle(
                id=f"meme-{hit.get('item_id')}",
                title=f'Meme vom {when}',
                description=url or '',
                thumbnail_url=hit.get('thumb_url'),
                input_message_content=InputTextMessageContent(
                    url or 'Meme',
                    link_preview_options=LinkPreviewOptions(is_enabled=True)),
                url=url,
            ))

    # Answer even when empty, otherwise the client keeps spinning.
    await update.inline_query.answer(results, cache_time=30, is_personal=False)


async def donbass(update: Update, context: CallbackContext):
    await reply_html(update, context, "donbass")


async def channels(update: Update, context: CallbackContext):
    await reply_html(update, context, "channels")


async def genozid(update: Update, context: CallbackContext):
    await reply_html(update, context, "genozid")


async def peace(update: Update, context: CallbackContext):
    await reply_html(update, context, "peace")


async def support(update: Update, context: CallbackContext):
    await reply_photo(update, context, "support_ua.jpg", "support")


async def admin(update: Update, context: CallbackContext):
    logging.info(f"admin msg: {update.message}")

    try:
        await update.message.delete()
    except Exception:
        logging.error(f"Could not delete message {update.message}")

    if update.message.reply_to_message is not None:
        if update.message.reply_to_message.is_automatic_forward:
            text = f"💬  <a href='{update.message.reply_to_message.link}'>Kanalpost</a>"
            response = "Danke für deine Meldung, wir Admins prüfen das 😊"
        else:
            text = f"‼️ <a href='{update.message.reply_to_message.link}'>Nachricht</a> des Nutzers {update.message.reply_to_message.from_user.mention_html()}"
            response = "Ein Nutzer hat deine Nachricht gemeldet. Wir Admins prüfen das."

        text += f" gemeldet von {update.message.from_user.mention_html()}:\n\n"

        if update.message.reply_to_message.caption is not None:
            text += update.message.reply_to_message.caption_html_urled
        else:
            text += update.message.reply_to_message.text_html_urled

        target_group = ADMIN_GROUPS[update.message.chat_id]
        thread_id = None
        if target_group == ADMIN_GROUP:
            thread_id = 206
            response += "\n\nBitte beachte, dass diese Gruppe eigentlich nicht zu chatten gedacht ist."

        await context.bot.send_message(target_group, text, message_thread_id=thread_id)

        await update.message.reply_to_message.reply_text(response)


async def sofa(update: Update, context: CallbackContext):
    await reply_photo(update, context, "sofa.jpg")


async def bot(update: Update, context: CallbackContext):
    await reply_photo(update, context, "bot.jpg")


async def mimimi(update: Update, context: CallbackContext):
    await reply_photo(update, context, "mimimi.jpg")


async def cia(update: Update, context: CallbackContext):
    await reply_photo(update, context, "cia.jpg")


async def start(update: Update, context: CallbackContext):
    await reply_html(update, context, "start")

    # The brand banner - the avatar itself can only be set in BotFather.
    try:
        with open(f"{RES_PATH}/img/brand.png", "rb") as photo:
            await context.bot.send_photo(update.effective_chat.id, photo, caption="Nyx News 📰")
    except FileNotFoundError:
        pass

    # Add Web App button
    await update.message.reply_text(
        "Öffne die NewsMix Sources Web App direkt hier in Telegram:",
        reply_markup=ReplyKeyboardMarkup([
            [KeyboardButton("🚀 Web App öffnen", web_app=WebAppInfo("https://mix-sv.vercel.app"))]
        ], resize_keyboard=True)
    )


async def report_user(update: Update, _: CallbackContext):
    await update.message.delete()

    if update.message.from_user.id in ADMINS and update.message.reply_to_message is not None and update.message.reply_to_message.from_user.id not in ADMINS:
        logging.info(f"reporting {update.message.reply_to_message.from_user.id} !!")
        r = requests.post(url="http://localhost:8080/reports",
                          json={
                              "user_id": update.message.reply_to_message.from_user.id,
                              "message": update.message.reply_to_message.text_html_urled,
                              "account_id": 1
                          })
        logging.info(r)
        await update.message.reply_to_message.reply_text(
            f"Hey {mention_html(update.message.reply_to_message.from_user.id, update.message.reply_to_message.from_user.first_name)}!\n\nEin Admin dieser Gruppe hat deinen Account unserem Antispam-System gemeldet. Moderatoren überprüfen diesen Fall nun.\n\nFalls dein Account Betrug oder Spam begangen hat, dann wirst du in allen Gruppen gebannt, wenn unser Antispam-System dort aktiv ist.")


def register_commands(app: Application):
    app.add_handler(CommandHandler("cmd", cmd))
    app.add_handler(CommandHandler("maps", maps))
    app.add_handler(CommandHandler("donbass", donbass))
    app.add_handler(CommandHandler("loss", loss))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("short", short))
    app.add_handler(CommandHandler("peace", peace))
    app.add_handler(CommandHandler("channels", channels))
    app.add_handler(CommandHandler("support", support))
    app.add_handler(CommandHandler("genozid", genozid))

    app.add_handler(CommandHandler("sofa", sofa))
    app.add_handler(CommandHandler("bot", bot))
    app.add_handler(CommandHandler("mimimi", mimimi))
    app.add_handler(CommandHandler("cia", cia))
    app.add_handler(CommandHandler("duden", duden))
    app.add_handler(CommandHandler("argu", argu))
    app.add_handler(CommandHandler("disso", disso))
    app.add_handler(CommandHandler("wissen", wissen))
    app.add_handler(CommandHandler("hominem", hominem))
    app.add_handler(CommandHandler("deutsch", deutsch))
    app.add_handler(CommandHandler("vs", vs))
    app.add_handler(CommandHandler("front", front))
    app.add_handler(CommandHandler("meme", meme_search))

    app.add_handler(CommandHandler("start", start, filters.ChatType.PRIVATE))
