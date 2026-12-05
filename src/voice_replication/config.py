"""Configuration management for the Personal Voice Replication & TTS Manager.

Loads settings from `.env`, user-level fallback configuration files
(`~/.config/voice-replication/.env`, `~/.gemini/.env`), or environment
variables using `pydantic-settings`, providing typed defaults for your Google
Cloud project, regional Coldline GCS backup bucket, and Gemini 3.8 TTS models.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings backed by environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("*", mode="before")
    @classmethod
    def _strip_surrounding_quotes(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            if len(stripped) >= 2 and stripped[0] == stripped[-1] and stripped[0] in {'"', "'"}:
                return stripped[1:-1]
        return value

    @field_validator("voice_rep_catalogue_path", mode="before")
    @classmethod
    def _normalise_optional_path(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    gemini_api_key: str = Field(
        default="",
        description="Gemini Developer API key created in your target GCP project.",
    )
    voice_rep_gemini_api_key: str = Field(
        default="",
        description=(
            "Dedicated Gemini API key for voice replication "
            "(takes precedence over GEMINI_API_KEY)."
        ),
    )
    gcp_project_id: str = Field(
        default="my-gcp-project",
        description="Google Cloud project ID for GCS storage and security checks.",
    )
    gcs_bucket_name: str = Field(
        default="my-voice-replication",
        description="Regional GCS bucket name for voice audio and registry backups.",
    )
    gcs_location: str = Field(
        default="europe-west2",
        description="GCS bucket region (default London europe-west2).",
    )
    gcs_default_storage_class: str = Field(
        default="COLDLINE",
        description="Default GCS storage class for rare-read master WAV files.",
    )
    default_tts_model: str = Field(
        default="gemini-3.8-flash-tts",
        description="Primary expressive Gemini TTS model.",
    )
    fast_tts_model: str = Field(
        default="gemini-3.8-flash-lite-tts",
        description="High-throughput lightweight Gemini TTS model.",
    )
    transcribe_model: str = Field(
        default="gemini-3.5-transcribe",
        description="Speech-to-text model used for consent phrase pre-flight verification.",
    )
    default_voice_alias: str = Field(
        default="primary",
        description="Default local alias for personal voice replication.",
    )
    voice_rep_default_voice: str = Field(
        default="",
        description="Fallback default voice alias when DEFAULT_VOICE_ALIAS is not set.",
    )
    voice_rep_catalogue_path: Path | None = Field(
        default=None,
        description="Fallback or explicit path to voices.json when invoked outside a repository.",
    )
    data_dir: Path = Field(
        default=Path("data"),
        description="Local git-ignored directory for voices.json and normalised WAV files.",
    )
    output_dir: Path = Field(
        default=Path("output"),
        description="Default directory for synthesised speech outputs.",
    )

    @model_validator(mode="after")
    def _apply_dedicated_overrides(self) -> Settings:
        """Apply dedicated `VOICE_REP_*` overrides and fallback defaults."""
        if self.voice_rep_gemini_api_key:
            self.gemini_api_key = self.voice_rep_gemini_api_key
        if self.voice_rep_default_voice and "default_voice_alias" not in self.model_fields_set:
            self.default_voice_alias = self.voice_rep_default_voice
        return self

    @property
    def catalogue_path(self) -> Path:
        """Return the local or fallback filesystem path for the `voices.json` registry."""
        local_path = self.data_dir / "voices.json"
        if self.voice_rep_catalogue_path is not None and not local_path.exists():
            return self.voice_rep_catalogue_path.expanduser()
        return local_path

    def audio_dir_for_alias(self, alias: str) -> Path:
        """Return the local directory storing `source.wav` and `consent.wav` for `alias`."""
        return self.data_dir / "audio" / alias


def get_settings(*, home_dir: Path | None = None, cwd: Path | None = None) -> Settings:
    """Instantiate and return the active `Settings` object with global fallback resolution."""
    home = home_dir or Path.home()
    workdir = cwd or Path.cwd()

    explicit_env = os.environ.get("VOICE_REP_ENV_FILE")
    if explicit_env:
        env_files = [Path(explicit_env).expanduser()]
    else:
        candidates = (
            home / ".config" / "voice-replication" / ".env",
            home / ".gemini" / ".env",
            workdir / ".env",
        )
        env_files = [path for path in candidates if path.is_file()]

    settings = Settings(
        _env_file=tuple(env_files) if env_files else None,  # type: ignore[call-arg]
    )

    local_catalogue = (
        settings.data_dir / "voices.json"
        if settings.data_dir.is_absolute()
        else workdir / settings.data_dir / "voices.json"
    )
    if settings.voice_rep_catalogue_path is None and not local_catalogue.exists():
        xdg_catalogue = home / ".config" / "voice-replication" / "voices.json"
        if xdg_catalogue.is_file():
            settings.voice_rep_catalogue_path = xdg_catalogue

    return settings
