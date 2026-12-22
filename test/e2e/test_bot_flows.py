"""End-to-end flows: an Update goes through the real handler wiring.

Only the Bot API (FakeBot) and the database calls are replaced; the filters,
handler order and response building are the production ones.
"""

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from bot.settings.config import ADMIN_GROUP, BULLSHIT_JURY, CHANNEL_UA_RU, NX_MEME

PRIVATE = 1
ADMIN = 1
GROUP = -100123
SUBMITTER = BULLSHIT_JURY[0]
WHEN = datetime(2026, 12, 12, 11, 59, tzinfo=timezone.utc)


def message(text=None, chat_id=PRIVATE, chat_type='private', user_id=ADMIN, message_id=1, **extra):
    data = {
        'message_id': message_id, 'date': 0,
        'chat': {'id': chat_id, 'type': chat_type},
        'from': {'id': user_id, 'is_bot': False, 'first_name': f'User{user_id}'},
    }
    if text is not None:
        data['text'] = text
    data.update(extra)
    return data


def command(text, **kwargs):
    return message(text, entities=[{'type': 'bot_command', 'offset': 0,
                                    'length': len(text.split()[0])}], **kwargs)


def channel_post(text, chat_id, message_id=1):
    return {'message_id': message_id, 'date': 0,
            'chat': {'id': chat_id, 'type': 'channel', 'title': 'Kanal'}, 'text': text}


def callback(bot, data, text='Zitat', user_id=SUBMITTER):
    return bot.make_update(callback_query={
        'id': '1', 'chat_instance': 'x', 'data': data,
        'from': {'id': user_id, 'is_bot': False, 'first_name': 'Jury'},
        'message': message(text, chat_id=user_id, message_id=9),
    })


def buttons(markup):
    rows = getattr(markup, 'inline_keyboard', None) or getattr(markup, 'keyboard')
    return [[getattr(button, 'callback_data', None) or button.text for button in row] for row in rows]


def test_private_submission_flow(app, bot, process_updates, monkeypatch):
    from bot.bullshit import data

    created = []
    monkeypatch.setattr(data, 'create_submission', lambda submission: created.append(submission) or 7)

    origin = {'type': 'user', 'date': 0,
              'sender_user': {'id': 2, 'is_bot': False, 'first_name': 'Zitierter'}}
    process_updates(app, bot.make_update(
        message=message('Der Mond ist eine Untertasse.', chat_id=SUBMITTER, user_id=SUBMITTER,
                        forward_origin=origin)))

    asks = bot.sent('sendMessage')
    assert len(asks) == 1 and 'wirklich einsenden' in asks[0]['text']
    assert buttons(asks[0]['reply_markup']) == [['Einsenden ✅', 'Verwerfen ❌']]

    process_updates(app, bot.make_update(
        message=message('Einsenden ✅', chat_id=SUBMITTER, user_id=SUBMITTER)))

    assert len(created) == 1 and created[0].quote == 'Der Mond ist eine Untertasse.'
    assert created[0].author_name == 'Zitierter'
    replies = bot.sent('sendMessage')[1:]
    jury_dms = [m for m in replies if 'Ist der folgende Post' in m['text']]
    assert {m['chat_id'] for m in jury_dms} == set(BULLSHIT_JURY) - {SUBMITTER}
    assert all(buttons(m['reply_markup'])[0][0] == 'bs_yes_7' for m in jury_dms)
    assert any(m['chat_id'] == SUBMITTER and 'Danke!' in m['text'] for m in replies)
    # The generic feedback handler must not swallow the submission.
    assert not [m for m in bot.sent('sendMessage') if m['chat_id'] == ADMIN_GROUP]


def test_jury_vote_callback(app, bot, process_updates, monkeypatch):
    from bot.bullshit import data

    upvoted = []
    monkeypatch.setattr(data, 'upvote', upvoted.append)
    process_updates(app, callback(bot, 'bs_yes_7'))

    assert upvoted == [7]
    edited = bot.sent('editMessageText')[0]
    assert edited['text'].endswith('<b>Für dich ist dieser Post Bullshit! 💩</b>')
    assert bot.sent('answerCallbackQuery')


def test_poll_command(app, bot, process_updates, monkeypatch):
    from bot.bullshit import data

    candidates = [SimpleNamespace(submission_id=i, quote=f'Zitat {i} <b>') for i in (11, 12, 13)]
    won, saved = [], []
    monkeypatch.setattr(data, 'latest_open_poll', lambda: None)
    monkeypatch.setattr(data, 'get_candidates', lambda timestamp, period, limit: candidates)
    monkeypatch.setattr(data, 'set_won', won.extend)
    monkeypatch.setattr(data, 'save_poll', lambda poll_id, ids: saved.append((poll_id, ids)))

    process_updates(app, bot.make_update(message=command('/poll')))

    posts = [m for m in bot.sent('sendMessage') if m['chat_id'] == NX_MEME]
    assert len(posts) == 3
    assert all('Kandidat' in m['text'] and '&lt;b&gt;' in m['text'] for m in posts)
    poll = bot.sent('sendPoll')[0]
    assert poll['chat_id'] == NX_MEME
    assert len(poll['options']) == 3 and poll['allows_multiple_answers'] is True
    assert won == [11, 12, 13]
    assert saved == [(1, [11, 12, 13])]


def test_win_command(app, bot, process_updates, monkeypatch):
    from bot.bullshit import data

    bot.responses['stopPoll'] = {
        'id': 555, 'question': 'q', 'is_closed': True, 'is_anonymous': True,
        'type': 'REGULAR', 'allows_multiple_answers': True, 'allows_revoting': False,
        'members_only': False, 'total_voter_count': 6,
        'options': [{'text': '#1 – a...', 'voter_count': 3, 'persistent_id': '1'},
                    {'text': '#2 – b...', 'voter_count': 0, 'persistent_id': '2'},
                    {'text': '#3 – c...', 'voter_count': 3, 'persistent_id': '3'}],
    }
    closed = []
    winners = [SimpleNamespace(submission_id=1, quote='Erster <Spruch>', author_name='Nyx', votes=4),
               SimpleNamespace(submission_id=3, quote='Dritter', author_name='Nartam', votes=2)]
    monkeypatch.setattr(data, 'latest_open_poll', lambda: SimpleNamespace(
        poll_id=555, candidate_ids=[1, 2, 3], created_at=WHEN.timestamp()))
    monkeypatch.setattr(data, 'close_poll', closed.append)
    monkeypatch.setattr(data, 'get_submissions', lambda ids: winners)

    process_updates(app, bot.make_update(message=command('/win')))

    assert closed == [555]
    assert bot.sent('sendMessage')[0]['text'] == 'Ihr habt abgestimmt! Wer hat gewonnen?'
    photos = bot.sent('sendPhoto')
    assert len(photos) == 2
    assert 'Herzlichen Glückwunsch' in photos[0]['caption']
    assert 'Platz 2' in photos[1]['caption']
    assert 'Veröffentlicht' in bot.sent('sendMessage')[-1]['text']


def test_settings_toggle(app, bot, process_updates, monkeypatch):
    from bot.bullshit import data

    monkeypatch.setattr(data, 'get_preferences', lambda user_id: data.Preferences(user_id, True))
    monkeypatch.setattr(data, 'set_preferences', lambda user_id, key, value: data.Preferences(user_id, value))

    process_updates(app, bot.make_update(message=command('/settings')))
    keyboard = bot.sent('sendMessage')[0]['reply_markup']
    assert buttons(keyboard) == [['bs_pref_anonymous_True']]

    process_updates(app, callback(bot, 'bs_pref_anonymous_True', user_id=ADMIN))
    assert bot.sent('editMessageReplyMarkup')
    assert bot.sent('answerCallbackQuery')


def test_youtube_link(app, bot, process_updates, monkeypatch):
    from bot.group import youtubedownload

    def fake_download(url, directory):
        path = Path(directory) / 'video.mp4'
        path.write_bytes(b'fake video')
        return path, {'title': 'Titel <b>', 'uploader': 'Uploader & Co'}

    monkeypatch.setattr(youtubedownload, 'download', fake_download)
    process_updates(app, bot.make_update(
        message=message('Schaut mal https://youtu.be/dQw4w9WgXcQ', chat_id=GROUP,
                        chat_type='supergroup', user_id=2)))

    video = bot.sent('sendVideo')[0]
    assert video['chat_id'] == GROUP
    assert 'Titel &lt;b&gt; - Uploader &amp; Co' in video['caption']
    assert video['caption'].endswith('https://www.youtube.com/watch?v=dQw4w9WgXcQ')
    assert bot.sent('sendChatAction')


def test_twitter_channel_post(app, bot, process_updates, monkeypatch):
    from bot.channel import crawl_tweet

    async def fake_fetch(status_id):
        assert status_id == '20'
        return {'text': 'just setting up my twttr',
                'author': {'name': 'jack', 'screen_name': 'jack'},
                'created_timestamp': 1142974214, 'url': 'https://x.com/jack/status/20'}

    monkeypatch.setattr(crawl_tweet, 'fetch_tweet', fake_fetch)
    process_updates(app, bot.make_update(
        channel_post=channel_post('Schau: https://x.com/jack/status/20', CHANNEL_UA_RU, message_id=77)))

    photo = bot.sent('sendPhoto')[0]
    assert photo['chat_id'] == CHANNEL_UA_RU
    assert 'x.com/jack/status/20' in photo['caption']
    assert 77 in [d['message_id'] for d in bot.sent('deleteMessage')]


def test_cmd_lists_only_real_commands(app, bot, process_updates):
    process_updates(app, bot.make_update(
        message=command('/cmd', chat_id=GROUP, chat_type='supergroup')))

    text = bot.sent('sendMessage')[-1]['text']
    assert '/meme' in text and '/warns' in text and '/duden' in text
    # Entries without a handler were removed from the menu.
    assert '/bias' not in text and '/rules' not in text


def test_warns_shows_own_warnings(app, bot, process_updates, monkeypatch):
    from bot.data import warnings as data

    monkeypatch.setattr(data, 'list_for', lambda user_id: [])
    process_updates(app, bot.make_update(
        message=command('/warns', chat_id=GROUP, chat_type='supergroup')))
    assert 'keine Verwarnungen' in bot.sent('sendMessage')[-1]['text']


def test_warns_lists_reasons(app, bot, process_updates, monkeypatch):
    from datetime import datetime, timezone
    from bot.data import warnings as data

    warning = data.Warning(1, ADMIN, GROUP, ADMIN, 'Spam <b>', datetime(2026, 12, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(data, 'list_for', lambda user_id: [warning])
    process_updates(app, bot.make_update(
        message=command('/warns', chat_id=GROUP, chat_type='supergroup')))

    text = bot.sent('sendMessage')[-1]['text']
    assert '01.12.2026' in text and 'Spam &lt;b&gt;' in text and '1/3' in text


def test_warn_flow_records_the_reason(app, bot, process_updates, monkeypatch):
    from datetime import datetime, timezone
    from bot.data import warnings as data

    added = []
    warning = data.Warning(1, 2, GROUP, ADMIN, 'Spam', datetime(2026, 12, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(data, 'add',
                        lambda user_id, chat_id, admin_id, reason: added.append(
                            (user_id, chat_id, admin_id, reason)) or [warning])

    process_updates(app, bot.make_update(message=command(
        '/warn Spam', chat_id=GROUP, chat_type='supergroup', message_id=50,
        reply_to_message=message('Müll', chat_id=GROUP, chat_type='supergroup',
                                 user_id=2, message_id=49))))

    assert added == [(2, GROUP, ADMIN, 'Spam')]
    text = bot.sent('sendMessage')[-1]['text']
    assert 'Warnung 1 von 3' in text and 'Grund: Spam' in text


def test_warn_bans_after_the_limit(app, bot, process_updates, monkeypatch):
    from datetime import datetime, timezone
    from bot.data import warnings as data

    rows = [data.Warning(i, 2, GROUP, ADMIN, None, datetime(2026, 12, i, tzinfo=timezone.utc))
            for i in (1, 2, 3, 4)]
    monkeypatch.setattr(data, 'add', lambda *args: rows)

    process_updates(app, bot.make_update(message=command(
        '/warn', chat_id=GROUP, chat_type='supergroup', message_id=50,
        reply_to_message=message('Müll', chat_id=GROUP, chat_type='supergroup',
                                 user_id=2, message_id=49))))

    assert bot.sent('banChatMember')[0]['user_id'] == 2
    assert 'gebannt' in bot.sent('sendMessage')[-1]['text']


def test_meme_search_flow(app, bot, process_updates, monkeypatch):
    from bot.channel import meme_search

    monkeypatch.setattr(meme_search, 'configured', lambda: True)

    async def fake_search(query, limit=5):
        assert query == 'katze'
        return [{'item_id': 5, 'thumb_url': 'https://viz.example/5.jpg',
                 'origin': {'channel_id': NX_MEME, 'channel_username': 'nyx_memes',
                            'message_id': 42, 'posted_at': '2026-12-12T11:59:00Z'}}]

    monkeypatch.setattr(meme_search, 'search', fake_search)
    process_updates(app, bot.make_update(
        message=command('/meme katze', chat_id=GROUP, chat_type='supergroup')))

    photo = bot.sent('sendPhoto')[-1]
    assert photo['photo'] == 'https://viz.example/5.jpg'
    assert 't.me/nyx_memes/42' in photo['caption']


def test_inline_query_corrects_putin_speech(app, bot, process_updates):
    process_updates(app, bot.make_update(inline_query={
        'id': '1', 'query': 'Krieg', 'offset': '',
        'from': {'id': ADMIN, 'is_bot': False, 'first_name': 'Admin'},
    }))

    answer = bot.sent('answerInlineQuery')[-1]
    titles = [result.title for result in answer['results']]
    assert any('Spezialoperation' in title for title in titles)


def test_setup_sets_menu_texts_and_avatar(app, bot, process_updates):
    process_updates(app, bot.make_update(
        message=command('/setup', chat_id=PRIVATE, chat_type='private')))

    menus = bot.sent('setMyCommands')
    names = [cmd['command'] for cmd in menus[0]['commands']]
    assert 'meme' in names and 'cmd' in names
    assert bot.sent('setMyDescription') and bot.sent('setMyShortDescription')
    assert bot.sent('sendPhoto')


def test_paywall_links(app, bot, process_updates):
    process_updates(app, bot.make_update(message=command(
        '/paywall https://example.com/artikel', chat_id=GROUP, chat_type='supergroup')))

    sent = bot.sent('sendMessage')[-1]
    assert 'archive.ph/newest/https://example.com/artikel' in sent['text']
    urls = [button.url for row in sent['reply_markup'].inline_keyboard for button in row]
    assert 'https://web.archive.org/web/https://example.com/artikel' in urls


def test_paywall_usage_without_url(app, bot, process_updates):
    process_updates(app, bot.make_update(
        message=command('/paywall', chat_id=GROUP, chat_type='supergroup')))
    assert 'Benutzung: /paywall' in bot.sent('sendMessage')[-1]['text']


def test_inline_query_paywall_for_a_url(app, bot, process_updates):
    process_updates(app, bot.make_update(inline_query={
        'id': '1', 'query': 'https://example.com/artikel', 'offset': '',
        'from': {'id': ADMIN, 'is_bot': False, 'first_name': 'Admin'},
    }))

    answer = bot.sent('answerInlineQuery')[-1]
    titles = [result.title for result in answer['results']]
    assert 'archive.today' in titles and 'smry.ai' in titles
    # A URL only offers the paywall mirrors, no dictionary or meme noise.
    assert all(result.id.startswith('paywall-') for result in answer['results'])
