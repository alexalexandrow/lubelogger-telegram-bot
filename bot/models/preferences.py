"""Portable per-user choices. Authorization is configured separately."""

from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

from bot.languages import SUPPORTED_LANGUAGES
from bot.units import DisplayUnits


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    favorite_vehicle: int | None = Field(default=None, gt=0, le=2**63 - 1)
    distance: Literal["km", "mi"] | None = None
    volume: Literal["L", "gal", "imp gal", "kWh"] | None = None
    currency: Literal["€", "$", "£", "₽", "CHF", "PLN"] | None = None
    confirm: bool = True
    timezone: str | None = Field(default=None, max_length=96)
    shortcuts: tuple[Literal["fuel", "service", "odo"], ...] = Field(default=(), max_length=3)

    @field_validator("shortcuts")
    @classmethod
    def unique(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("Duplicate shortcut")
        return value

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
                raise ValueError("Unknown timezone") from exc
        return value

    def labels(self, defaults: DisplayUnits) -> DisplayUnits:
        return DisplayUnits(
            self.distance or defaults.distance,
            self.volume or defaults.volume,
            self.currency or defaults.currency,
        )

    def updated(self, **changes: object) -> "Preferences":
        return Preferences.model_validate({**self.model_dump(), **changes})


class PreferenceBackup(BaseModel):
    """Portable values only. Chat, user and vehicle authorizations never travel."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    version: Literal[1]
    language: str
    preferences: Preferences

    @field_validator("language")
    @classmethod
    def registered(cls, value: str) -> str:
        if value not in SUPPORTED_LANGUAGES:
            raise ValueError("Unsupported language")
        return value
