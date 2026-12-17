# jumana-poller

Long-poll runner for the جومانا Telegram bot, so it runs on GitHub Actions
instead of a webhook host. Code only — no secrets here; the bot token and the
GitHub token live in Actions secrets, and bot state lives in a private repo.

- `poll.py` — imports the bot code in this repo, loops `getUpdates` for
  `RUN_SECONDS` (240), routes each update through `tg.service.TgService`,
  saves state to `montage-bot` @ `tg-state`.
- `.github/workflows/poll.yml` — cron every 5 minutes, one run at a time
  (`concurrency: jumana-poll`), 6-minute job timeout.
