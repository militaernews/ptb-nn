# TODO

## Still open

- **Periodic NX_MEME backfill** - the live ingest keeps dropping updates for the
  memes channel (`gap on update`), so the viz index falls behind again. A
  scheduled backfill run would be the durable cure.
- **Bot avatar** - the Bot API cannot set a bot's profile photo. Upload
  `bot/res/img/avatar.png` in BotFather (`/setuserpic`). The description and
  short description are already set.
- **ptb-bs data migration** - blocked until a dump of the old database turns up
  (no `bullshit` database exists on the server). Then run
  `tools/migrate_bullshit.py`.
