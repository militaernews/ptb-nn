"""Shared setup for the ptb-nn tests.

The bot's modules read their settings at import time and bot.data.db opens a
connection pool on import, so the environment is filled in before the test
modules load and the pool is replaced with a no-op. Tests that need data patch
the data functions instead of touching a database.
"""

import os

os.environ.setdefault('TELEGRAM', '123:TEST')
os.environ.setdefault('DATABASE_URL', 'postgresql://test:test@localhost:5432/test')
os.environ.setdefault('ADMINS', '[1]')
os.environ.setdefault('UG_ADMINS', '[1]')

import psycopg2.pool

psycopg2.pool.SimpleConnectionPool = lambda *args, **kwargs: None

# A script with import-time side effects, not a test module.
collect_ignore = ['test_crawl_api.py']
