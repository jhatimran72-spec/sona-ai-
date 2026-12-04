from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, HTTPException, Request, status

from .config import Settings
from .prompts import build_system_prompt
from .providers import LLMProvider, ProviderError, ProviderTimeout, build_provider
from .schemas import MAX_TOTAL_CHARS, ChatRequest, ChatResponse
from .security import RateLimiter, extract_bearer, match_token

log = logging.getLogger("sona")


def normalize_messages(messages: list[dict]) -> list[dict]:
    """Providers need a conversation that starts with the user and alternates roles.

    Leading assistant turns are dropped and consecutive turns by the same role are merged.
    """
    merged: list[dict] = []
    for m in messages:
        if not merged and m["role"] != "user":
            continue
        if merged and merged[-1]["role"] == m["role"]:
            merged[-1] = {"role": m["role"], "content": merged[-1]["content"] + "\n" + m["content"]}
        else:
            merged.append({"role": m["role"], "content": m["content"]})
    return merged


def create_app(settings: Settings | None = None, provider: LLMProvider | None = None, clock=None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.validate()
    provider = provider or build_provider(settings)
    limiter = RateLimiter(settings.rate_limit_per_minute, **({"clock": clock} if clock else {}))

    app = FastAPI(
    title="SONA AI Backend",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

    def authenticate(request: Request) -> str:
        token = match_token(extract_bearer(request), settings.app_tokens)
        if token is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing token",
                                headers={"WWW-Authenticate": "Bearer"})
        limiter.check(token)
        return token

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.get("/v1/ping")
    async def ping(_: str = Depends(authenticate)) -> dict:
        return {"ok": True}

    @app.post("/v1/chat", response_model=ChatResponse)
    async def chat(body: ChatRequest, _: str = Depends(authenticate)) -> ChatResponse:
        raw = [m.model_dump() for m in body.messages]
        if sum(len(m["content"]) for m in raw) > MAX_TOTAL_CHARS:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Conversation too long")
        messages = normalize_messages(raw)
        if not messages or messages[-1]["role"] != "user":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The last message must be from the user")

        system = build_system_prompt(body.mode, body.owner_name, body.language)
        max_tokens = settings.max_tokens_voice if body.mode == "voice" else settings.max_tokens_chat
        try:
            reply = await provider.complete(system, messages, max_tokens)
        except ProviderTimeout:
            log.warning("provider timeout")
            raise HTTPException(status.HTTP_504_GATEWAY_TIMEOUT, "The AI took too long")
        except ProviderError as exc:
            # Log the reason for the operator. Never send provider details or message text to the phone.
            log.warning("provider error: %s", exc)
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The AI provider failed")
        return ChatResponse(reply=reply, model=provider.model)

    return app


def app_from_env() -> FastAPI:
    """Entry point for uvicorn: `uvicorn app.main:app_from_env --factory`."""
    return create_app()
