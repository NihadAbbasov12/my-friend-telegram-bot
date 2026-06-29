"""Application configuration.

All runtime configuration is loaded from environment variables (and an optional
`.env` file) via pydantic-settings, so the app behaves identically whether it is
run locally, in Docker, or under systemd on a VPS.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _to_int_set(value: object) -> set[int]:
    """Parse a comma-separated string (or iterable) into a set of ints."""
    if value is None or value == "":
        return set()
    if isinstance(value, (set, list, tuple)):
        return {int(v) for v in value}
    if isinstance(value, int):
        return {value}
    return {int(part.strip()) for part in str(value).split(",") if part.strip()}


def _to_str_list(value: object) -> list[str]:
    """Parse a comma-separated string (or iterable) into a list of strings."""
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(v).strip() for v in value if str(v).strip()]
    return [part.strip() for part in str(value).split(",") if part.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ----- Telegram -----
    bot_token: str = Field(..., alias="BOT_TOKEN")
    # Optional: the bot's @username without the @. If omitted it is resolved at
    # startup via get_me(); only used as a convenience/override.
    bot_username: str | None = Field(default=None, alias="BOT_USERNAME")
    owner_id: int | None = Field(default=None, alias="OWNER_ID")

    # Chats the bot is allowed to operate in. Empty = every chat it is added to.
    allowed_chat_ids: Annotated[set[int], NoDecode] = Field(
        default_factory=set, alias="ALLOWED_CHAT_IDS"
    )
    # Forum topic thread-ids the bot may speak freely in (without a mention).
    allowed_topic_ids: Annotated[set[int], NoDecode] = Field(
        default_factory=set, alias="ALLOWED_TOPIC_IDS"
    )
    # Leading words that trigger a reply in a group, e.g. "friend, what do I do?"
    trigger_words: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["friend"], alias="TRIGGER_WORDS"
    )
    respond_to_replies: bool = Field(default=True, alias="RESPOND_TO_REPLIES")

    # ----- LLM -----
    llm_provider: Literal["openai", "anthropic", "openrouter", "gemini"] = Field(
        default="openai", alias="LLM_PROVIDER"
    )
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    llm_temperature: float = Field(default=0.7, alias="LLM_TEMPERATURE")
    llm_max_tokens: int = Field(default=800, alias="LLM_MAX_TOKENS")
    llm_timeout: float = Field(default=60.0, alias="LLM_TIMEOUT")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_base_url: str | None = Field(default=None, alias="OPENAI_BASE_URL")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    openrouter_api_key: str | None = Field(default=None, alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1", alias="OPENROUTER_BASE_URL"
    )
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")

    # ----- Memory -----
    db_path: str = Field(default="data/friendbot.sqlite3", alias="DB_PATH")
    history_limit: int = Field(default=12, alias="HISTORY_LIMIT")

    # ----- Safety / rate limiting -----
    rate_limit_per_minute: int = Field(default=8, alias="RATE_LIMIT_PER_MINUTE")
    min_seconds_between_replies: float = Field(
        default=2.0, alias="MIN_SECONDS_BETWEEN_REPLIES"
    )
    max_reply_chars: int = Field(default=3500, alias="MAX_REPLY_CHARS")

    # ----- Misc -----
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    timezone: str = Field(default="UTC", alias="TZ")

    @field_validator("allowed_chat_ids", "allowed_topic_ids", mode="before")
    @classmethod
    def _validate_int_set(cls, v: object) -> set[int]:
        return _to_int_set(v)

    @field_validator("trigger_words", mode="before")
    @classmethod
    def _validate_words(cls, v: object) -> list[str]:
        return _to_str_list(v)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance (read once per process)."""
    return Settings()  # type: ignore[call-arg]
