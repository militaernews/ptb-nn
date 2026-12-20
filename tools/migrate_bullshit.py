"""Copies the ptb-bs data into ptb-nn's bullshitpost tables.

The old bot kept its submissions in its own Postgres (tables `submissions` and
`preferences`). This script creates the bs_ tables in ptb-nn's database and
copies everything over, keeping the submission ids. It is idempotent, so it
can be re-run after a partial copy.

Usage:
    PTB_BS_DATABASE_URL=postgresql://user:pass@host:5432/bullshit \
    DATABASE_URL=postgresql://nn_user:pass@host:5432/nn \
    python tools/migrate_bullshit.py
"""

import os
import sys

import psycopg2
from psycopg2.extras import NamedTupleCursor

from bot.bullshit.data import ensure_schema

SUBMISSION_COLUMNS = ('submission_id', 'user_id', 'author_name', 'author_id',
                      'quote', 'votes', 'created_at', 'has_won')


def migrate(source_url: str, target_url: str):
    ensure_schema()
    source = psycopg2.connect(source_url, cursor_factory=NamedTupleCursor)
    target = psycopg2.connect(target_url)

    copied = {'submissions': 0, 'preferences': 0}
    with source.cursor() as s, target.cursor() as t:
        s.execute(f"SELECT {', '.join(SUBMISSION_COLUMNS)} FROM submissions")
        for row in s.fetchall():
            t.execute(
                f"INSERT INTO bs_submissions({', '.join(SUBMISSION_COLUMNS)}) "
                f"VALUES ({', '.join(['%s'] * len(SUBMISSION_COLUMNS))}) "
                f"ON CONFLICT (submission_id) DO NOTHING",
                tuple(getattr(row, column) for column in SUBMISSION_COLUMNS))
            copied['submissions'] += t.rowcount

        s.execute("SELECT user_id, stayanonymous FROM preferences")
        for row in s.fetchall():
            t.execute(
                "INSERT INTO bs_preferences(user_id, stay_anonymous) VALUES (%s, %s) "
                "ON CONFLICT (user_id) DO NOTHING",
                (row.user_id, row.stayanonymous))
            copied['preferences'] += t.rowcount

        # The copies keep their ids, so the serial has to continue after them.
        t.execute("SELECT setval(pg_get_serial_sequence('bs_submissions', 'submission_id'), "
                  "COALESCE((SELECT max(submission_id) FROM bs_submissions), 1))")

    target.commit()
    source.close()
    target.close()
    return copied


def main():
    source_url = os.getenv('PTB_BS_DATABASE_URL')
    target_url = os.getenv('DATABASE_URL')
    if not source_url or not target_url:
        sys.exit('PTB_BS_DATABASE_URL (ptb-bs) and DATABASE_URL (ptb-nn) must be set.')
    copied = migrate(source_url, target_url)
    print(f"Copied {copied['submissions']} submissions and {copied['preferences']} preferences.")


if __name__ == '__main__':
    main()
