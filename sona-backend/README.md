# SONA AI backend (Phase 3)

A small FastAPI server. The phone talks to it; it talks to the AI provider. **The AI key lives only here.**

## Run it on your computer
```bash
cd sona-backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env     # then edit .env: set SONA_APP_TOKENS and ANTHROPIC_API_KEY
set -a; source .env; set +a                             # Windows: set the same variables by hand
uvicorn app.main:app_from_env --factory --host 0.0.0.0 --port 8000
```
Generate a token: `python -c "import secrets; print(secrets.token_urlsafe(32))"` (tokens must be 24+ characters).

The server refuses to start if no token or no AI key is set (default is DENY).

## Connect the phone
| Where the app runs | Server address to enter in Profile > AI connection |
|---|---|
| Android emulator | `http://10.0.2.2:8000` |
| Real phone, USB cable | run `adb reverse tcp:8000 tcp:8000`, then use `http://localhost:8000` |
| Real phone, anywhere | deploy the server behind **HTTPS** and use `https://your-domain` |

Plain `http://` is allowed by the app only for 10.0.2.2, localhost and 127.0.0.1. Everything else must be HTTPS.
Enter the same token you put in `SONA_APP_TOKENS`, then tap **Test connection**.

## API
- `GET /health` - no auth, for uptime checks.
- `GET /v1/ping` - checks the token.
- `POST /v1/chat` - `{ "messages": [{"role":"user|assistant","content":"..."}], "mode":"voice|chat", "owner_name":"..." }` returns `{ "reply": "...", "model": "..." }`.

## Security notes
- Bearer token per phone, compared in constant time; revoke by removing it from `SONA_APP_TOKENS` and restarting.
- Rate limit per token (default 30 requests a minute), message count and size limits.
- Message text is never logged. Provider errors are logged for you and replaced by a generic error for the phone.
- The model gets no tools in Phase 3: it can only answer in text.
- Use HTTPS in production (a reverse proxy such as Caddy or nginx, or your host's TLS).

## Tests
```bash
pytest
```
(These tests use a fake AI provider, so they need no key and make no network calls.)

## Choosing another AI model
Set `SONA_MODEL` for Anthropic, or `SONA_PROVIDER=openai` with `OPENAI_API_KEY`, `OPENAI_BASE_URL` and `OPENAI_MODEL` for any OpenAI-compatible service.
