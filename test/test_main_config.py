"""Runtime configuration checks for ptb-nn."""

from bot import main


def test_handled_update_types_match_registered_handlers():
    assert main.HANDLED_UPDATE_TYPES == [
        "message",
        "channel_post",
        "callback_query",
        "inline_query",
        "chat_join_request",
        "my_chat_member",
    ]
