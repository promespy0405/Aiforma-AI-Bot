# NEXUS AI Telegram Bot

Independent public Telegram AI assistant. This repository is separate from FORMA STUDIO.

## Features

- Private-chat AI assistant powered by the Gemini API.
- Per-Telegram-user conversation history stored in Supabase.
- `/start`, `/help`, and `/clear` commands.
- Daily per-user request cap (default: 25).
- Telegram webhook secret validation.
- No paid libraries or third-party Python packages.

## Architecture

- Telegram Bot API sends updates to the Vercel Python function at `/api/webhook`.
- Gemini generates assistant responses.
- Supabase stores the last six user/assistant message pairs and daily usage count.

Free tiers and provider model availability can change. They may have quotas, rate limits, inactivity pauses, or eligibility requirements. This project does not guarantee uninterrupted or unlimited free operation.

## Required services and secrets

Create/configure accounts and projects only where the provider's age and account rules allow. Do not share secrets in chat or commit them to GitHub.

Set these environment variables in Vercel:

| Variable | Description |
| --- | --- |
| `TELEGRAM_BOT_TOKEN` | Token from BotFather. If a token was ever posted publicly or in an exposed chat, revoke it and use a new one. |
| `TELEGRAM_WEBHOOK_SECRET` | Random secret of 32–64 characters, letters/numbers/underscore/hyphen. |
| `GEMINI_API_KEY` | Gemini API key. |
| `GEMINI_MODEL` | Model ID supported by the selected API account; default is `gemini-2.5-flash`. |
| `SUPABASE_URL` | Supabase project URL. |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service-role key. Keep it server-side only. |
| `DAILY_USER_LIMIT` | Optional per-user daily cap; default 25. |

## Database

1. Create a Supabase project if eligible under its terms.
2. Open the SQL Editor.
3. Run the contents of `supabase/schema.sql`.
4. Copy the project URL and service-role key into Vercel environment variables. Never put the service-role key in frontend code.

## Deploy on Vercel

1. Import this GitHub repository into a Vercel project.
2. Add all required environment variables for Production.
3. Deploy.
4. Copy the deployment URL, for example `https://your-project.vercel.app`.

## Register the Telegram webhook

After deployment and after setting the environment variables, register the webhook from a trusted terminal. Replace the placeholders locally; do not paste the bot token into public chats or commit it to Git.

```bash
curl -X POST "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://<YOUR-VERCEL-DOMAIN>/api/webhook","secret_token":"<TELEGRAM_WEBHOOK_SECRET>","allowed_updates":["message"]}'
```

Check webhook status:

```bash
curl "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getWebhookInfo"
```

## Privacy and limitations

- The bot is intended for private Telegram chats in this first version; group messages are ignored.
- Conversation history is retained until the user sends `/clear` or the database record is otherwise deleted.
- Only a short recent window of conversation is sent to the AI provider.
- The daily counter is a basic per-user cap, not a billing guarantee or abuse-proof global rate limiter.
- Do not send passwords, payment details, private documents, or other sensitive information to the bot.
- The first version does not support voice messages, images, or file uploads.
