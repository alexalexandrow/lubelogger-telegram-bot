"""Keep installation examples in sync with the release being built."""

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
IMAGE = "ghcr.io/alexalexandrow/lubelogger-telegram-bot:"
EXAMPLES = re.compile(
    rf"(?:{re.escape(IMAGE)}|lubelogger-telegram-bot/releases/tag/|lubelogger-telegram-bot-)"
    r"(v\d+(?:\.\d+){2,3})"
)


@pytest.mark.parametrize("file", sorted(ROOT.glob("docker-compose*.yml")), ids=lambda p: p.name)
def test_compose_image(file: Path) -> None:
    assert [line.strip() for line in file.read_text().splitlines() if IMAGE in line] == [
        f"image: {IMAGE}v{VERSION}"
    ]


def test_installation_examples() -> None:
    for path in [ROOT / "README.md", *(ROOT / "docs/installation").glob("*.md")]:
        examples = EXAMPLES.findall(path.read_text())
        if path.name == "README.md":
            assert examples
        assert set(examples) <= {f"v{VERSION}"}, path


def test_detect_stale_example() -> None:
    assert EXAMPLES.findall("lubelogger-telegram-bot-v1.1.9.1-linux-arm64.tar.gz") == ["v1.1.9.1"]
