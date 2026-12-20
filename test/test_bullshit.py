"""Checks for the bullshitpost card and handler helpers (bot/bullshit/).

Run with `python test/test_bullshit.py` - no bot token or network needed.
"""

from datetime import datetime, timezone
from types import SimpleNamespace

# The data layer opens a connection pool on import; these tests never touch the database.
import psycopg2.pool

psycopg2.pool.SimpleConnectionPool = lambda *args, **kwargs: None

from telegram import Chat, MessageOriginChannel, MessageOriginHiddenUser, MessageOriginUser, User

from bot.bullshit.card import MAX_LINES, create_svg, month_text, votes_text, wrap_text
from bot.bullshit.handlers import poll_option, submission_values

SUBMITTER = User(id=1, first_name='Einreicher', is_bot=False)


def fake_update(origin, text='Der Mond ist eine Untertasse.'):
    return SimpleNamespace(
        message=SimpleNamespace(forward_origin=origin, from_user=SUBMITTER, text=text))


def test_month_text():
    stamp = datetime(2026, 12, 12, 11, 59, tzinfo=timezone.utc).timestamp()
    assert month_text(stamp) == 'DEZEMBER 2026'


def test_votes_text():
    assert votes_text(1) == '1 Jury-Stimme'
    assert votes_text(7) == '7 Jury-Stimmen'


def test_wrap_text():
    assert wrap_text('hello world') == ['hello world']
    assert wrap_text('one\ntwo') == ['one', 'two']
    lines = wrap_text('word ' * 200)
    assert len(lines) == MAX_LINES
    assert lines[-1].endswith('...')


def test_create_svg():
    svg = create_svg('A & B <3', 'Nyx', 'DEZEMBER 2026', 7, 1, 12)
    assert svg.startswith('<svg') and svg.endswith('</svg>')
    assert 'A &amp; B &lt;3' in svg
    assert 'GEWINNER' in svg
    assert 'DEZEMBER 2026' in svg
    assert '#12 · 7 Jury-Stimmen' in svg
    assert 'von Nyx' in svg
    # Rank 2 gets its own label, and no author falls back to "anonym".
    second = create_svg('quote', None, 'JANUAR 2027', 2, 2)
    assert '2. PLATZ' in second and 'anonym eingereicht' in second


def test_poll_option():
    option = poll_option(SimpleNamespace(submission_id=7, quote='viel ' * 100))
    assert option.startswith('#7 – ')
    assert len(option) <= 100


def test_submission_values():
    when = datetime(2026, 12, 12, tzinfo=timezone.utc)
    user = fake_update(MessageOriginUser(when, User(id=2, first_name='Zitierter', is_bot=False)))
    values = submission_values(user)
    assert values['user_id'] == 1
    assert values['author_name'] == 'Zitierter' and values['author_id'] == 2
    assert values['quote'] == 'Der Mond ist eine Untertasse.'

    hidden = submission_values(fake_update(MessageOriginHiddenUser(when, 'Geheim')))
    assert hidden['author_name'] == 'Geheim' and hidden['author_id'] is None

    channel = MessageOriginChannel(
        when, Chat(id=-1001482614635, type='channel', title='Channel'), message_id=1)
    assert submission_values(fake_update(channel)) is None


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print(f'{name}: ok')
