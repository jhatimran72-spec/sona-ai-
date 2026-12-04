"""Settings come only from environment variables, so secrets never live in code or in the APK."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


class ConfigError(RuntimeError):
    pass


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw else default


@dataclass(frozen=True)
class Settings:
    app_tokens: tuple[str, ...]
    provider: str = "anthropic"
    anthropic_api_key: str = ""
    model: str = "claude-sonnet-5-5"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = ""
    rate_limit_per_minute: int = 30
    max_tokens_chat: int = 700
    max_tokens_voice: int = 300
    request_timeout_seconds: float = 45.0
    allowed_roles: tuple[str, ...] = field(default=("user", "assistant"))

    @staticmethod
    def from_env() -> "Settings":
        tokens = tuple(t.strip() for t in os.environ.get("SONA_APP_TOKENS", "").split(",") if t.strip())
        return Settings(
            app_tokens=tokens,
            provider=os.environ.get("SONA_PROVIDER", "anthropic").strip().lower(),
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
            model=os.environ.get("SONA_MODEL", "claude-sonnet-5-5").strip(),
            openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
            openai_base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
            openai_model=os.environ.get("OPENAI_MODEL", "").strip(),
            rate_limit_per_minute=_int("SONA_RATE_LIMIT_PER_MINUTE", 30),
            max_tokens_chat=_int("SONA_MAX_TOKENS_CHAT", 700),
            max_tokens_voice=_int("SONA_MAX_TOKENS_VOICE", 300),
        )

    def validate(self) -> None:
        """Refuse to start in an unsafe state. Default is DENY: no tokens means no access."""
        if not self.app_tokens:
            raise ConfigError("SONA_APP_TOKENS is empty. Set at least one access token.")
        weak = [t for t in self.app_tokens if len(t) < 24]
        if weak:
            raise ConfigError("Every access token must be at least 24 characters long.")
        if self.provider == "anthropic" and not self.anthropic_api_key:
            raise ConfigError("ANTHROPIC_API_KEY is not set.")
        if self.provider == "openai" and not (self.openai_api_key and self.openai_model):
            raise ConfigError("OPENAI_API_KEY and OPENAI_MODEL must be set for the openai provider.")
        if self.provider not in ("anthropic", "openai"):
            raise ConfigError("SONA_PROVIDER must be 'anthropic' or 'openai'.")
