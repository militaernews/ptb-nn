"""Data access for the bullshitpost tables, ported from ptb-bs.

The tables live next to the bot's own ones in the ptb-nn database and keep
the bs_ prefix so they stay recognizable. ensure_schema() creates them on
startup, so no manual SQL is needed.
"""

import logging
import time
from dataclasses import dataclass
from typing import Optional

from bot.data.db import execute_db_operation

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS bs_submissions (
        submission_id serial PRIMARY KEY,
        user_id bigint NOT NULL,
        author_name varchar(64) NOT NULL,
        author_id bigint,
        quote text NOT NULL,
        votes int NOT NULL DEFAULT 0,
        created_at bigint NOT NULL,
        has_won boolean NOT NULL DEFAULT false
    )""",
    """CREATE TABLE IF NOT EXISTS bs_preferences (
        user_id bigint PRIMARY KEY,
        stay_anonymous boolean NOT NULL DEFAULT true
    )""",
    """CREATE TABLE IF NOT EXISTS bs_polls (
        poll_id bigint PRIMARY KEY,
        candidate_ids int[] NOT NULL,
        created_at bigint NOT NULL,
        closed_at bigint
    )""",
)

# The only preference column that exists, with the label shown in /settings.
PREFERENCES = {'anonymous': ('stay_anonymous', 'Anonym einreichen')}


@dataclass
class Submission:
    user_id: int
    author_name: str
    quote: str
    created_at: int
    has_won: bool = False
    author_id: Optional[int] = None
    submission_id: Optional[int] = None
    votes: int = 0


@dataclass
class Preferences:
    user_id: int
    stay_anonymous: bool


def ensure_schema():
    """Creates the bs_ tables if they don't exist yet."""
    for statement in SCHEMA:
        execute_db_operation(statement)


def create_submission(submission: Submission) -> int | None:
    res = execute_db_operation(
        "INSERT INTO bs_submissions(user_id, author_name, author_id, quote, created_at) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING submission_id",
        (submission.user_id, submission.author_name, submission.author_id,
         submission.quote, submission.created_at),
        fetch="one")
    return res.submission_id if res else None


def upvote(submission_id: int):
    execute_db_operation("UPDATE bs_submissions SET votes = votes + 1 WHERE submission_id = %s",
                         (submission_id,))


def downvote(submission_id: int):
    execute_db_operation("UPDATE bs_submissions SET votes = votes - 1 WHERE submission_id = %s",
                         (submission_id,))


def get_candidates(timestamp: int, period: int, limit: int) -> list:
    """The best submissions of the last period, filled up with older ones.

    Submissions that already won are skipped. Like in ptb-bs the fill-up keeps
    a poll possible when a month had fewer than `limit` submissions.
    """
    rows = execute_db_operation(
        "SELECT * FROM bs_submissions WHERE created_at BETWEEN %s AND %s AND NOT has_won "
        "ORDER BY votes DESC LIMIT %s",
        (timestamp - period, timestamp, limit), fetch="all") or []
    if len(rows) < limit:
        rows += execute_db_operation(
            "SELECT * FROM bs_submissions WHERE created_at NOT BETWEEN %s AND %s AND NOT has_won "
            "ORDER BY votes DESC LIMIT %s",
            (timestamp - period, timestamp, limit - len(rows)), fetch="all") or []
    return rows


def set_won(ids: list[int]):
    execute_db_operation("UPDATE bs_submissions SET has_won = true WHERE submission_id = ANY(%s)",
                         (ids,))


def get_submissions(ids: list[int]) -> list:
    """The submissions with the given ids, best jury score first."""
    rows = execute_db_operation(
        "SELECT * FROM bs_submissions WHERE submission_id = ANY(%s) ORDER BY votes DESC",
        (ids,), fetch="all")
    return rows or []


def save_poll(poll_id: int, candidate_ids: list[int]):
    execute_db_operation(
        "INSERT INTO bs_polls(poll_id, candidate_ids, created_at) VALUES (%s, %s, %s)",
        (poll_id, candidate_ids, round(time.time())))


def latest_open_poll():
    return execute_db_operation(
        "SELECT * FROM bs_polls WHERE closed_at IS NULL ORDER BY created_at DESC LIMIT 1",
        fetch="one")


def close_poll(poll_id: int):
    execute_db_operation("UPDATE bs_polls SET closed_at = %s WHERE poll_id = %s",
                         (round(time.time()), poll_id))


def get_preferences(user_id: int) -> Preferences | None:
    row = execute_db_operation("SELECT * FROM bs_preferences WHERE user_id = %s",
                               (user_id,), fetch="one")
    return Preferences(row.user_id, row.stay_anonymous) if row else None


def create_preferences(user_id: int) -> Preferences | None:
    execute_db_operation(
        "INSERT INTO bs_preferences(user_id) VALUES (%s) ON CONFLICT (user_id) DO NOTHING",
        (user_id,))
    return get_preferences(user_id)


def set_preferences(user_id: int, key: str, value: bool) -> Preferences | None:
    if key not in PREFERENCES:
        logging.warning(f"unknown preference: {key}")
        return None
    column = PREFERENCES[key][0]
    row = execute_db_operation(
        f"UPDATE bs_preferences SET {column} = %s WHERE user_id = %s RETURNING *",
        (value, user_id), fetch="one")
    return Preferences(row.user_id, row.stay_anonymous) if row else None
