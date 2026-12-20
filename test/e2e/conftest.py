"""A fake Telegram bot and an Application with the real handler wiring.

Updates are fed through Application.process_update exactly like Telegram
would deliver them; only the Bot API calls are recorded instead of sent.
"""

import asyncio

import pytest
from telegram import Bot, Update, User
from telegram.ext import ApplicationBuilder

MESSAGE = {'message_id': 1, 'date': 0, 'chat': {'id': 1, 'type': 'private'}, 'text': 'ok'}
TRUE_ENDPOINTS = ('answerCallbackQuery', 'deleteMessage', 'sendChatAction')

_update_ids = iter(range(1, 10_000))


class FakeBot(Bot):
    """A Bot that records every API call instead of doing HTTP."""

    def __init__(self):
        super().__init__(token='123:TEST')
        object.__setattr__(self, 'calls', [])
        object.__setattr__(self, 'responses', {})

    async def initialize(self):
        self._bot_user = User(id=123, is_bot=True, first_name='Test', username='test_bot')
        self._bot_initialized = True
        self._requests_initialized = True

    async def shutdown(self):
        pass

    async def _do_post(self, endpoint, data, **kwargs):
        self.calls.append((endpoint, data))
        if endpoint in self.responses:
            return self.responses[endpoint]
        if endpoint in TRUE_ENDPOINTS:
            return True
        return dict(MESSAGE, chat={'id': data.get('chat_id', 1), 'type': 'private'})

    async def _do_get(self, endpoint, data=None, **kwargs):
        self.calls.append((endpoint, data))
        return self.responses.get(
            endpoint, {'id': 123, 'is_bot': True, 'first_name': 'Test', 'username': 'test_bot'})

    def sent(self, endpoint):
        """The request data of every call to an endpoint."""
        return [data for name, data in self.calls if name == endpoint]

    def make_update(self, **fields) -> Update:
        return Update.de_json({'update_id': next(_update_ids), **fields}, self)


@pytest.fixture
def bot():
    return FakeBot()


@pytest.fixture
def app(bot, monkeypatch):
    from bot import main
    from bot.bullshit import data
    from bot.data import warnings

    # Registration only - no database in tests.
    monkeypatch.setattr(data, 'ensure_schema', lambda: None)
    monkeypatch.setattr(warnings, 'ensure_schema', lambda: None)
    monkeypatch.setattr(main, 'get_accounts', lambda: {})
    monkeypatch.setattr(main, 'get_destination_ids', lambda: [])

    # Defaults live on ExtBot, which FakeBot is not - the flows assert on the
    # request data, which the handlers build themselves.
    application = ApplicationBuilder().bot(bot).build()
    main.register_handlers(application)
    return application


def process(app, *updates):
    """Runs updates through the dispatcher, like the polling loop does."""

    async def run():
        await app.initialize()
        try:
            for update in updates:
                await app.process_update(update)
        finally:
            await app.shutdown()

    asyncio.run(run())


@pytest.fixture
def process_updates():
    return process
