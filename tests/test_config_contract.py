"""Keep released environment files usable without inheriting developer secrets."""

import os
import re
from pathlib import Path
from unittest.mock import patch

import pytest

from bot.config import BotConfig

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "tests/fixtures/v1_0_0.env.example"
REQUIRED = {
    "TELEGRAM_BOT_TOKEN": "your-telegram-bot-token",
    "LUBELOGGER_URL": "http://lubelogger:8080",
    "ALLOWED_USER_IDS": "123456789,987654321",
}


@pytest.mark.parametrize("source", [None, LEGACY, ROOT / ".env.example"])
def test_released_defaults(source: Path | None) -> None:
    with patch.dict(os.environ, REQUIRED if source is None else {}, clear=True):
        config = BotConfig(_env_file=source)

    assert config.telegram_bot_token.get_secret_value() == REQUIRED["TELEGRAM_BOT_TOKEN"]
    assert config.lubelogger_api_key.get_secret_value() == ""
    assert config.lubelogger_password.get_secret_value() == ""
    secrets = {"telegram_bot_token", "lubelogger_api_key", "lubelogger_password"}
    assert config.model_dump(exclude=secrets) == {
        "lubelogger_url": REQUIRED["LUBELOGGER_URL"],
        "allowed_user_ids": [123456789, 987654321],
        "lubelogger_username": "",
        "group_mode": "mention_only",
        "allowed_chat_ids": [],
        "family_groups": {},
        "vehicle_access": {},
        "tz": "Europe/Riga",
        "sent_retention_days": 30,
        "queue_retry_interval": 300,
        "http_timeout": 60,
        "max_retry_attempts": 3,
        "db_path": "/data/bot.db",
        "distance_unit": "km",
        "volume_unit": "L",
        "currency_symbol": "€",
    }


def test_environment_overrides_legacy_file() -> None:
    overrides = {
        "ALLOWED_USER_IDS": "42, 43",
        "ALLOWED_CHAT_IDS": "-1001,-1002",
        "LUBELOGGER_API_KEY": "example",
        "SENT_RETENTION_DAYS": "0",
    }
    with patch.dict(os.environ, overrides, clear=True):
        config = BotConfig(_env_file=LEGACY)
    assert config.allowed_user_ids == [42, 43]
    assert config.allowed_chat_ids == [-1001, -1002]
    assert config.lubelogger_api_key.get_secret_value() == "example"
    assert config.sent_retention_days == 0


def test_basic_auth_from_file(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    path.write_text(
        LEGACY.read_text() + "\nLUBELOGGER_USERNAME=test\nLUBELOGGER_PASSWORD=example\n"
    )
    with patch.dict(os.environ, {}, clear=True):
        config = BotConfig(_env_file=path)
    assert config.lubelogger_username == "test"
    assert config.lubelogger_password.get_secret_value() == "example"
    assert not config.lubelogger_api_key.get_secret_value()


def test_public_settings_are_documented() -> None:
    fields = BotConfig.model_fields
    assert {
        name.upper() for name, field in fields.items() if field.is_required()
    } == REQUIRED.keys()
    expected = {name.upper() for name in fields}
    example = (ROOT / ".env.example").read_text()
    assert set(re.findall(r"^(?:# )?([A-Z_]+)=", example, re.M)) == expected
    assert "(docs/configuration.md#environment-variables)" in (ROOT / "README.md").read_text()
    table = (
        (ROOT / "docs/configuration.md")
        .read_text()
        .split("## Environment variables\n")[1]
        .split("### Units")[0]
    )
    assert set(re.findall(r"^\| `([A-Z_]+)` \|", table, re.M)) == expected


def test_documented_defaults_match_configuration() -> None:
    text = (
        (ROOT / "docs/configuration.md")
        .read_text()
        .split("## Environment variables\n")[1]
        .split("### Units")[0]
    )
    rows = re.findall(r"^\| `([A-Z_]+)` \| (Yes|No) \| ([^|]+?) \|", text, re.M)
    assert len(rows) == len(BotConfig.model_fields)
    for name, required, default in rows:
        field = BotConfig.model_fields[name.lower()]
        assert (required == "Yes") == field.is_required(), name
        value = field.get_default(call_default_factory=True)
        expected = (
            "—" if field.is_required() or not str(value) else "empty" if value == [] else str(value)
        )
        assert default.strip("`") == expected, name
