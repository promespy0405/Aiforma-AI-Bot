import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

TELEGRAM_API = "https://api.telegram.org"
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta"
MAX_HISTORY_MESSAGES = 12
DAILY_LIMIT = int(os.getenv("DAILY_USER_LIMIT", "25"))
SYSTEM_PROMPT = (
    "You are a helpful, universal AI assistant. Reply in the user's language. "
    "Be clear, friendly, accurate, and concise. If you are unsure, say so. "
    "Do not claim to have performed actions you cannot perform."
)


def _json_response(status, payload):
    from http.server import BaseHTTPRequestHandler
    body = json.dumps(payload).encode("utf-8")
    return status, body


def _request(url, method="GET", headers=None, data=None, timeout=20):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read()
        return json.loads(raw.decode("utf-8")) if raw else {}


def _telegram(method, payload):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    return _request(
        f"{TELEGRAM_API}/bot{token}/{method}",
        method="POST",
        headers={"Content-Type": "application/json"},
        data=json.dumps(payload).encode("utf-8"),
    )


def _send(chat_id, text):
    # Telegram message limit is 4096 characters; leave a little headroom.
    text = (text or "Не удалось сформировать ответ.")[:4000]
    _telegram("sendMessage", {"chat_id": chat_id, "text": text})


def _db_headers():
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def _db_url(query=""):
    base = os.environ["SUPABASE_URL"].rstrip("/")
    return f"{base}/rest/v1/bot_conversations{query}"


def _load_user(user_id):
    query = urllib.parse.urlencode({
        "telegram_user_id": f"eq.{user_id}",
        "select": "messages,requests_today,usage_date",
        "limit": "1",
    })
    result = _request(_db_url("?" + query), headers=_db_headers())
    return result[0] if result else None


def _save_user(user_id, messages, count, usage_date):
    payload = {
        "telegram_user_id": user_id,
        "messages": messages,
        "requests_today": count,
        "usage_date": usage_date,
    }
    headers = _db_headers()
    headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
    _request(
        _db_url(),
        method="POST",
        headers=headers,
        data=json.dumps(payload).encode("utf-8"),
    )


def _clear_user(user_id):
    query = urllib.parse.urlencode({"telegram_user_id": f"eq.{user_id}"})
    _request(_db_url("?" + query), method="DELETE", headers=_db_headers())


def _ask_gemini(messages):
    api_key = os.environ["GEMINI_API_KEY"]
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    contents = []
    for item in messages:
        contents.append({
            "role": "user" if item["role"] == "user" else "model",
            "parts": [{"text": item["content"]}],
        })
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1200},
    }
    url = f"{GEMINI_API}/models/{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    result = _request(
        url,
        method="POST",
        headers={"Content-Type": "application/json"},
        data=json.dumps(body).encode("utf-8"),
        timeout=45,
    )
    candidates = result.get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts") or []
    answer = "\n".join(part.get("text", "") for part in parts).strip()
    if not answer:
        raise RuntimeError("The AI provider returned an empty response")
    return answer


def _handle_update(update):
    message = update.get("message") or update.get("edited_message")
    if not message:
        return
    chat = message.get("chat") or {}
    # Only private chats are supported in the first release.
    if chat.get("type") != "private":
        return
    chat_id = chat.get("id")
    user_id = (message.get("from") or {}).get("id")
    text = (message.get("text") or "").strip()
    if not chat_id or not user_id or not text:
        return

    if text.startswith("/start"):
        _send(
            chat_id,
            "Привет! Я NEXUS AI — универсальный AI-ассистент.\n\n"
            "Напиши вопрос обычным сообщением, и я постараюсь помочь.\n\n"
            "Команды:\n/help — помощь\n/clear — очистить историю диалога\n\n"
            "Для работы я сохраняю последние сообщения этого чата. "
            "Историю можно очистить командой /clear.",
        )
        return
    if text.startswith("/help"):
        _send(
            chat_id,
            "Я могу отвечать на вопросы, объяснять сложные темы, помогать с текстами, "
            "идеями, планированием и обучением.\n\n"
            "/start — начать\n/help — эта справка\n/clear — удалить сохранённый контекст\n\n"
            f"Бесплатный режим ограничен: сейчас до {DAILY_LIMIT} запросов в сутки на пользователя."
        )
        return
    if text.startswith("/clear"):
        _clear_user(user_id)
        _send(chat_id, "История диалога очищена. Начнём с чистого листа!")
        return

    if text.startswith("/"):
        _send(chat_id, "Неизвестная команда. Напиши /help, чтобы увидеть список команд.")
        return
    if len(text) > 4000:
        _send(chat_id, "Сообщение слишком длинное. Отправь текст короче 4000 символов.")
        return

    today = datetime.now(timezone.utc).date().isoformat()
    record = _load_user(user_id) or {}
    history = record.get("messages") or []
    count = record.get("requests_today", 0) if record.get("usage_date") == today else 0
    if count >= DAILY_LIMIT:
        _send(chat_id, f"На сегодня бесплатный лимит исчерпан ({DAILY_LIMIT} запросов). Попробуй завтра.")
        return

    history.append({"role": "user", "content": text})
    history = history[-MAX_HISTORY_MESSAGES:]
    answer = _ask_gemini(history)
    history.append({"role": "assistant", "content": answer})
    history = history[-MAX_HISTORY_MESSAGES:]
    _save_user(user_id, history, count + 1, today)
    _send(chat_id, answer)


def handler(request):
    if request.method != "POST":
        return _json_response(405, {"ok": False, "error": "method_not_allowed"})

    expected = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    supplied = request.headers.get("x-telegram-bot-api-secret-token", "")
    if not expected or supplied != expected:
        return _json_response(403, {"ok": False, "error": "forbidden"})

    try:
        update = json.loads(request.body or b"{}")
        _handle_update(update)
        return _json_response(200, {"ok": True})
    except urllib.error.HTTPError as exc:
        # Do not log request URLs: they may contain provider API keys.
        print(f"Upstream HTTP error: {exc.code}")
        return _json_response(200, {"ok": True})
    except Exception as exc:
        print(f"Webhook processing error: {type(exc).__name__}")
        return _json_response(200, {"ok": True})
