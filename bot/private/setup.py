import contextlib

from telegram import BotCommand, Update, BotCommandScopeChatAdministrators, BotCommandScopeChat
from telegram.error import BadRequest
from telegram.ext import CallbackContext

from bot.settings.commands import GENERAL_COMMANDS, GROUP_ADMIN_COMMANDS, UG_ADMIN_COMMANDS, PRIVATE_ADMIN_COMMANDS
from bot.settings.config import UG_ADMINS, ADMINS, GROUP_UA_RU, RES_PATH

# Bot texts, per language. The German text is the default (no language_code),
# English is set for English clients on top.
SHORT_DESCRIPTIONS = {
    None: 'Nyx News – Ressourcen und Quellen-Check zum Ukrainekrieg. 📰',
    'en': 'Nyx News – resources and source checks on the war in Ukraine. 📰',
}

DESCRIPTIONS = {
    None: 'Nyx News sammelt Ressourcen zum Krieg in der Ukraine: Karten, Verluste, Statistiken, '
          'Abkürzungen und Einordnungen umstrittener Behauptungen.\n\n'
          'Leite mir den Post eines Kanals weiter und ich gebe dir Informationen zur Quelle. '
          'In Gruppen korrigiere ich außerdem gerne die neueste russische Rechtschreibung. 📰\n\n'
          'Kanäle: @nyx_news',
    'en': 'Nyx News collects resources about the war in Ukraine: maps, losses, statistics, '
          'abbreviations and background on contested claims.\n\n'
          'Forward me a channel post and I will tell you about the source. '
          'In groups I also correct the latest Russian spelling. 📰\n\n'
          'Channels: @nyx_news',
}


def bot_commands(pairs) -> list[BotCommand]:
    return [BotCommand(name, description) for name, description in pairs]


async def set_texts(bot):
    """Sets the bot's description and short description shown in its profile."""
    for language, text in SHORT_DESCRIPTIONS.items():
        with contextlib.suppress(BadRequest):
            await bot.set_my_short_description(text, language_code=language)
    for language, text in DESCRIPTIONS.items():
        with contextlib.suppress(BadRequest):
            await bot.set_my_description(text, language_code=language)


async def apply_setup(bot):
    """Sets the command menus and bot texts - everything /setup changes via the Bot API."""
    # Clear every scope first: a deleted command would otherwise stay in the menu.
    scopes = [None, BotCommandScopeChatAdministrators(GROUP_UA_RU)]
    scopes += [BotCommandScopeChat(chat_id=chat_id) for chat_id in (*ADMINS, *UG_ADMINS)]
    for scope in scopes:
        with contextlib.suppress(BadRequest):
            await bot.delete_my_commands(scope=scope)

    general = bot_commands(GENERAL_COMMANDS)
    await bot.set_my_commands(general)

    await bot.set_my_commands(
        general + bot_commands(GROUP_ADMIN_COMMANDS),
        scope=BotCommandScopeChatAdministrators(GROUP_UA_RU))

    for chat_id in UG_ADMINS:
        with contextlib.suppress(BadRequest):
            await bot.set_my_commands(
                general + bot_commands(UG_ADMIN_COMMANDS),
                scope=BotCommandScopeChat(chat_id=chat_id))

    for chat_id in ADMINS:
        with contextlib.suppress(BadRequest):
            await bot.set_my_commands(
                general + bot_commands(PRIVATE_ADMIN_COMMANDS),
                scope=BotCommandScopeChat(chat_id=chat_id))

    await set_texts(bot)


async def set_cmd(update: Update, context: CallbackContext):
    await apply_setup(context.bot)

    # The Bot API cannot change a bot's profile photo - BotFather has to. Send
    # the generated avatar so an admin can upload it there.
    avatar = f"{RES_PATH}/img/avatar.png"
    try:
        with open(avatar, 'rb') as photo:
            await update.message.reply_photo(
                photo,
                caption="Bot-Avatar für BotFather (/setuserpic). Beschreibung und Kurzbeschreibung "
                        "wurden bereits gesetzt.")
    except FileNotFoundError:
        pass

    await update.message.reply_text("Commands and bot texts updated!")
