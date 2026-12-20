"""Warnings, stored permanently in the bot database.

Warnings never expire: three warnings lead to a ban on the next one, and only
an admin can take one back with /unwarn.
"""

from datetime import datetime
from typing import NamedTuple, Optional

from bot.data.db import execute_db_operation

WARN_LIMIT = 3

SCHEMA = """CREATE TABLE IF NOT EXISTS warnings (
    warn_id serial PRIMARY KEY,
    user_id bigint NOT NULL,
    chat_id bigint,
    admin_id bigint,
    reason text,
    created_at timestamptz NOT NULL DEFAULT now()
)"""


class Warning(NamedTuple):
    warn_id: int
    user_id: int
    chat_id: Optional[int]
    admin_id: Optional[int]
    reason: Optional[str]
    created_at: datetime


def ensure_schema():
    execute_db_operation(SCHEMA)


def list_for(user_id: int) -> list[Warning]:
    """All warnings of a user, oldest first."""
    res = execute_db_operation(
        "SELECT warn_id, user_id, chat_id, admin_id, reason, created_at FROM warnings "
        "WHERE user_id = %s ORDER BY created_at",
        (user_id,), fetch="all")
    return [Warning(*row) for row in (res or [])]


def add(user_id: int, chat_id: int, admin_id: int, reason: Optional[str]) -> Optional[list[Warning]]:
    """Records a warning and returns all of the user's warnings - None when the insert failed."""
    res = execute_db_operation(
        "INSERT INTO warnings(user_id, chat_id, admin_id, reason) VALUES (%s, %s, %s, %s) "
        "RETURNING warn_id",
        (user_id, chat_id, admin_id, reason), fetch="one")
    return list_for(user_id) if res else None


def remove_last(user_id: int) -> bool:
    """Deletes the newest warning; False when there was none."""
    res = execute_db_operation(
        "DELETE FROM warnings WHERE warn_id = ("
        "SELECT warn_id FROM warnings WHERE user_id = %s "
        "ORDER BY created_at DESC LIMIT 1) RETURNING warn_id",
        (user_id,), fetch="one")
    return res is not None
