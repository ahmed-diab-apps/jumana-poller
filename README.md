# jumana-poller

Long-poll runner for the Telegram bot. The bot code lives in a private repo and is fetched at run time with a token from Secrets; nothing secret is stored here. Runs every 5 minutes and polls for ~4 minutes, so updates are handled without a webhook.
