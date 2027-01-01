import logging
from datetime import datetime, timedelta
from os import path, makedirs
from typing import Final
from warnings import filterwarnings

from telegram import LinkPreviewOptions
from telegram.constants import ParseMode
from telegram.ext import MessageHandler, Defaults, ApplicationBuilder, Application, filters, CommandHandler, \
    ChatJoinRequestHandler, InlineQueryHandler, CallbackQueryHandler, ContextTypes
from telegram.warnings import PTBUserWarning

from bot.bullshit.handlers import register_bullshit
from bot.channel.crawl_tweet import PATTERN_TWITTER, handle_twitter
from bot.channel.loss_osint import get_osint_losses, setup_osint_crawl
from bot.channel.loss_uamod import get_uamod_losses, setup_uamod_crawl
from bot.channel.meme import register_meme
from bot.channel.meme_repost import register_meme_repost
from bot.data.db import get_destination_ids, get_accounts
from bot.group.bingo import bingo_field, reset_bingo
from bot.group.command import admin, inline_query, report_user, register_commands
from bot.group.dictionary import handle_other_chats
from bot.group.permissions import register_permissions
from bot.group.paywall import register_paywall
from bot.group.warnings import register_warnings
from bot.group.youtubedownload import YT_PATTERN, get_youtube_video
from bot.private.advertisement import register_advertisement
from bot.private.feedback import fwd, respond_feedback
from bot.private.join_request import join_request_buttons, join_request_ug, accept_rules_ug, decline_request_ug, \
    accept_request_ug
from bot.private.pattern import add_pattern_handler
from bot.private.setup import set_cmd
from bot.settings.config import TELEGRAM, ADMINS, ADMIN_GROUP, CONTAINER, UG_LZ, ADMIN_GROUPS, CHANNEL_UA_RU
from bot.util.error_logger import get_error_logger
from bot.source.add import add_source_handler, handle_join
from bot.source.edit import edit_source_handler
from bot.source.lookup import lookup
from bot.source.sync_mixsv import sync_mixsv_handler, sync_mixsv_apply_handler, sync_mixsv_cancel_handler

HANDLED_UPDATE_TYPES = [
    "message",
    "channel_post",
    "callback_query",
    "inline_query",
    "chat_join_request",
    "my_chat_member",
]


def add_logging():
    filterwarnings(action="ignore", message=r".*CallbackQueryHandler", category=PTBUserWarning)

    if CONTAINER:
        logging.basicConfig(
            format="%(asctime)s %(levelname)-5s %(funcName)-20s [%(filename)s:%(lineno)d]: %(message)s",
            encoding="utf-8",

            level=logging.INFO,
            datefmt='%Y-%m-%d %H:%M:%S',
            handlers=[
                logging.StreamHandler(),
                #     logging.FileHandler('logs/log')
            ]
        )

    else:
        log_filename: Final[str] = rf"../logs/{datetime.now().strftime('%Y-%m-%d/%H-%M-%S')}.log"
        makedirs(path.dirname(log_filename), exist_ok=True)
        logging.basicConfig(
            format="%(asctime)s %(levelname)-5s %(funcName)-20s [%(filename)s:%(lineno)d]: %(message)s",
            encoding="utf-8",
            filename=log_filename,
            level=logging.INFO,
            datefmt='%Y-%m-%d %H:%M:%S',
        )

    logging.getLogger("httpx").setLevel(logging.WARNING)


def register_handlers(app: Application):
    """Adds every handler to app - shared by main() and the e2e tests."""
    app.add_handler(CommandHandler("setup", set_cmd, filters.Chat(ADMINS)))

    app.add_handler(
        ChatJoinRequestHandler(callback=join_request_buttons, chat_id=get_destination_ids(), block=False))
    app.add_handler(ChatJoinRequestHandler(callback=join_request_ug, chat_id=UG_LZ, block=False))
    app.add_handler(CallbackQueryHandler(accept_rules_ug, r"ugreq_\d+"))
    app.add_handler(CallbackQueryHandler(accept_request_ug, r"ugyes_\d+_\d+"))
    app.add_handler(CallbackQueryHandler(decline_request_ug, r"ugno_\d+_\d+"))

    register_meme(app)
    register_meme_repost(app)
    register_bullshit(app)
    app.add_handler(MessageHandler(
        filters.UpdateType.CHANNEL_POST & filters.Chat(CHANNEL_UA_RU) & filters.TEXT & filters.Regex(PATTERN_TWITTER),
        handle_twitter))
    register_advertisement(app)
    register_commands(app)
    register_paywall(app)
    register_warnings(app)
    register_permissions(app)

    app.add_handler(InlineQueryHandler(inline_query))

    app.add_handler(add_source_handler)
    app.add_handler(edit_source_handler)
    app.add_handler(add_pattern_handler)
    app.add_handler(sync_mixsv_handler)
    app.add_handler(sync_mixsv_apply_handler)
    app.add_handler(sync_mixsv_cancel_handler)

    for account in get_accounts().values():
        app.add_handler(CommandHandler("join", handle_join, filters.Chat(account.user_id), has_args=True))

    app.add_handler(MessageHandler(filters.FORWARDED & filters.ChatType.PRIVATE, lookup))

    app.add_handler(MessageHandler(filters.Chat(chat_id=ADMIN_GROUPS.keys()) & filters.Regex("^@admin"), admin))

    app.add_handler(MessageHandler(
        (filters.Regex(YT_PATTERN) | filters.CaptionRegex(YT_PATTERN)) & ~filters.ChatType.CHANNEL,
        get_youtube_video))

    app.add_handler(CommandHandler("bingo", bingo_field, filters.User(ADMINS)))
    app.add_handler(CommandHandler("reset_bingo", reset_bingo, filters.Chat(ADMINS)))
    app.add_handler(
        MessageHandler(filters.TEXT & filters.ChatType.GROUPS & ~filters.User(
            ADMINS) & ~filters.IS_AUTOMATIC_FORWARD & filters.UpdateType.MESSAGE,
                       handle_other_chats))
    app.add_handler(CommandHandler("tartaros", report_user))
    app.add_handler(CommandHandler("report", report_user))

    app.add_handler(CommandHandler("crawl_uamod", setup_uamod_crawl))
    app.add_handler(CommandHandler("crawl_osint", setup_osint_crawl))

    # feedback
    app.add_handler(MessageHandler(
        (filters.TEXT | filters.VIDEO | filters.ANIMATION | filters.PHOTO) & filters.ChatType.PRIVATE & ~filters.User(
            ADMINS), fwd))
    app.add_handler(MessageHandler(filters.REPLY & filters.Chat(ADMIN_GROUP),
                                   respond_feedback))

    # Error handler - logs to both console and Telegram group
    async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        logging.error("Exception while handling an update:", exc_info=context.error)
        # Also log to Telegram group
        error_logger = get_error_logger()
        await error_logger.log_error(context.error, "Error in update handler")

    app.add_error_handler(error_handler)


def main():
    defaults = Defaults(parse_mode=ParseMode.HTML, link_preview_options=LinkPreviewOptions(is_disabled=True))
    app = (ApplicationBuilder()
           .token(TELEGRAM)
           .defaults(defaults)
           .read_timeout(15)
           .get_updates_read_timeout(50)
           .build())

    #  .persistence(PicklePersistence(filepath="persistence")) \
    register_handlers(app)

    app.job_queue.run_repeating(get_uamod_losses, timedelta(hours=0.5))
    app.job_queue.run_repeating(get_osint_losses, timedelta(days=7))

    print("### Run Local ###")
    app.run_polling(poll_interval=1, allowed_updates=HANDLED_UPDATE_TYPES)


if __name__ == "__main__":
    add_logging()
    main()
