from unittest.mock import Mock

import pytest

from scripts.promote import alias_updates, promote
from scripts.registry import Image


def image(version: str | None, index: str = "old") -> Image:
    return Image(index, {"amd64": "a", "arm64": "b"}, "sha", version)


@pytest.mark.parametrize(
    ("major", "latest", "updates"),
    [
        (None, None, ["v1", "latest"]),
        (image("v1.2.9"), image("v1.2.9"), ["v1", "latest"]),
        (image("v1.2.11"), image("v1.2.11"), []),
        (image("v1.2.9"), image("v2.0.0"), ["v1"]),
        (image("v1.2.10", "new"), image("v1.2.9"), ["latest"]),
        (image("v1.2.10", "new"), image("v1.2.10", "new"), []),
    ],
)
def test_independent_aliases(major: Image | None, latest: Image | None, updates: list[str]) -> None:
    registry = Mock()
    registry.resolve.side_effect = [major, latest]
    assert alias_updates(registry, image("v1.2.10", "new")) == updates


@pytest.mark.parametrize("version", [None, "v2.0.0", "v1.2.10", "bad"])
def test_stop_on_ambiguous_alias(version: str | None) -> None:
    registry = Mock()
    registry.resolve.return_value = image(version)
    with pytest.raises(ValueError):
        alias_updates(registry, image("v1.2.10", "new"))


def test_recheck_published_platforms(monkeypatch: pytest.MonkeyPatch) -> None:
    registry = Mock()
    registry.resolve.return_value = image("v1.2.10")
    monkeypatch.setattr("scripts.promote.Registry", lambda repo: registry)
    with pytest.raises(ValueError, match="scanned candidate"):
        promote("repo", "v1.2.10", "sha", {"amd64": "a", "arm64": "other"})


def test_resume_after_first_alias(monkeypatch: pytest.MonkeyPatch) -> None:
    target = image("v1.2.11", "new")
    state = {"v1.2.11": target, "latest": image("v1.2.10"), "v1": image("v1.2.10")}
    registry = Mock()
    registry.resolve.side_effect = state.get
    monkeypatch.setattr("scripts.promote.Registry", lambda repo: registry)
    writes = []

    def publish(command: list[str], check: bool) -> None:
        assert check and command[-1] == "ghcr.io/repo@new"
        alias = command[-2].split(":")[-1]
        assert alias in ("v1", "latest")
        if writes == ["v1"]:
            writes.append("interrupted")
            raise TimeoutError
        state[alias] = target
        writes.append(alias)

    monkeypatch.setattr("scripts.promote.subprocess.run", publish)
    with pytest.raises(TimeoutError):
        promote("repo", "v1.2.11", "sha", target.platforms)
    assert state["v1"] == target and state["latest"] != target
    promote("repo", "v1.2.11", "sha", target.platforms)
    promote("repo", "v1.2.11", "sha", target.platforms)
    assert writes == ["v1", "interrupted", "latest"]
    assert state["latest"] == target
