"""Keep installation examples in sync with the release being built."""

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
IMAGE = "ghcr.io/alexalexandrow/odobot:"
EXAMPLES = re.compile(
    rf"(?:{re.escape(IMAGE)}|odobot/releases/tag/|odobot-)"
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
    assert EXAMPLES.findall("odobot-v1.1.9.1-linux-arm64.tar.gz") == ["v1.1.9.1"]


def test_odobot_identity() -> None:
    from bot.i18n import get_text

    for lang in ("en", "it"):
        for key in ("welcome", "start_no_vehicle", "help_title"):
            assert "OdoBot" in get_text(key, lang)
    assert 'org.opencontainers.image.title="OdoBot"' in (ROOT / "Dockerfile").read_text()
    catalog = ROOT / "catalog/ix-dev/community/odobot"
    assert "title: OdoBot" in (catalog / "app.yaml").read_text()
    assert IMAGE.rstrip(":") in (catalog / "ix_values.yaml").read_text()


def test_distribution_terms() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["license"] == "AGPL-3.0-only"
    assert 'org.opencontainers.image.licenses="AGPL-3.0-only"' in (ROOT / "Dockerfile").read_text()
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in (ROOT / "LICENSE").read_text()
    assert "Copyright (c) 2026 Eddie Barzi" in (ROOT / "LICENSES/MIT.txt").read_text()
    assert "AGPL-3.0-only" in (ROOT / "README.md").read_text()
