import pytest

from scripts.release_notes import release_notes

ENTRY = "## [1.1.7] - 2026-12-12\n\n### Added\n\n- Release automation.\n"


def test_only_requested_section() -> None:
    log = "## [Unreleased]\n\nDraft\n" + ENTRY + "\n## [1.1.6.2] - 2026-12-12\nOlder"
    assert release_notes("v1.1.7", "1.1.7", log) == "### Added\n\n- Release automation."
    assert release_notes("v1.1.6.2", "1.1.6.2", log) == "Older"


@pytest.mark.parametrize("log", ["", ENTRY + ENTRY, "## [1.1.7] - 2026-12-12\n"])
def test_invalid_section(log: str) -> None:
    with pytest.raises(ValueError):
        release_notes("v1.1.7", "1.1.7", log)


def test_wrong_tag() -> None:
    with pytest.raises(ValueError):
        release_notes("v1.1.8", "1.1.7", ENTRY)
