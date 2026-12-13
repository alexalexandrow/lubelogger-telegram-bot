"""Run inside the pinned TrueNAS validation image with an isolated work tree."""

import copy
import json
import re
from pathlib import Path

import generate_metadata as metadata
from apps_validation.validate_app_version import validate_catalog_item_version
from catalog_templating.render import render_templates

NAME = "lubelogger-telegram-bot"
ROOT = Path("ix-dev/community") / NAME
VALUES = metadata.read_yaml(ROOT / "ix_values.yaml")
SAMPLES = ROOT / "templates/test_values"


def render(data: dict) -> dict:
    outputs = render_templates(str(ROOT.absolute()), copy.deepcopy(data | VALUES))
    return json.loads(outputs["docker-compose.yaml"])


def check_metadata() -> str:
    app = metadata.load_app("community", ROOT)
    metadata.prepare_app_libs(ROOT)
    config = metadata.read_yaml(ROOT / "app.yaml")
    validate_catalog_item_version(
        str(ROOT.absolute()), NAME, config["version"], NAME, train_name="community"
    )
    metadata.validate_app_config(app, config)
    metadata.validate_images(app)
    metadata.validate_questions(app, {NAME})
    assert metadata.build_item(config) == metadata.read_yaml(ROOT / "item.yaml")
    assert metadata.get_app_version(app, config) == config["app_version"]
    for image in VALUES["images"].values():
        assert re.fullmatch(r"[^@]+@sha256:[0-9a-f]{64}", image["tag"])
    assert (
        config["lib_version_hash"]
        == metadata.read_yaml(Path("library/hashes.yaml"))[config["lib_version"]]
    )
    assert config["run_as_context"] == metadata.build_run_as_context({NAME: (568, 568)})
    questions = metadata.read_yaml(ROOT / "questions.yaml")["questions"]
    assert {q["variable"] for q in questions} == {"TZ", "bot", "storage", "run_as", "resources"}
    fields = metadata.find_question(questions, "bot")["schema"]["attrs"]
    for name in ("token", "api_key", "password"):
        field = metadata.find_question(fields, name)["schema"]
        assert field["private"] and field["required"] and not field["default"]
    print("TrueNAS metadata, library hash, questions and templates passed")
    return config["lib_version"]


def check_case(name: str, values: dict, ci: bool) -> None:
    data = copy.deepcopy(values)
    if not ci:
        del data["ci"]
    cfg = data["bot"]
    # Simulate the UI retaining inactive fields after changing auth mode.
    for field in ("api_key", "username", "password"):
        cfg.setdefault(field, "inactive")
    result = render(data)
    services = result["services"]
    bot = services[NAME]
    env = bot["environment"]
    assert not result.get("x-portals") and not bot.get("ports")
    assert bot["read_only"] and not bot["privileged"] and bot["cap_drop"] == ["ALL"]
    assert not bot.get("cap_add") and "no-new-privileges=true" in bot["security_opt"]
    assert bot["user"] == "{user}:{group}".format(**data["run_as"])
    assert bot["tmpfs"][0].startswith("/tmp:")
    assert env["TZ"] == data["TZ"] and env["DB_PATH"] == "/data/bot.db"
    assert env["TELEGRAM_BOT_TOKEN"] == cfg["token"]
    assert env["ALLOWED_USER_IDS"] == cfg["user_ids"] and env["ALLOWED_CHAT_IDS"] == cfg["chat_ids"]
    assert env["GROUP_MODE"] == cfg["group_mode"] and env["LUBELOGGER_URL"] == cfg["url"]
    credentials = {"api_key": ["api_key"], "basic": ["username", "password"], "none": []}
    for field in ("api_key", "username", "password"):
        expected = cfg[field] if field in credentials[cfg["auth"]] else None
        assert env.get("LUBELOGGER_" + field.upper()) == expected
    assert "inactive" not in json.dumps(result)
    for extra in cfg["additional_envs"]:
        assert env[extra["name"]] == extra["value"].replace("$", "$$")
    assert bot["image"] == "{repository}:{tag}".format(**VALUES["images"]["image"])
    if ci:
        assert bot["network_mode"] == "none" and env["BOT_HEALTHCHECK"] == "0"
        assert bot["command"] == ["python", "-m", "bot.selfcheck"]
        assert bot["healthcheck"]["test"] == ["CMD", "python", "-m", "bot.selfcheck", "--health"]
    else:
        assert not bot.get("network_mode") and env["BOT_HEALTHCHECK"] == "1"
        assert bot["command"] == ["python", "-m", "bot.main"]
        assert bot["healthcheck"]["test"] == ["CMD", "python", "-m", "bot.health"]
    (mount,) = bot["volumes"]
    assert mount["target"] == "/data" and not mount["read_only"]
    if data["storage"]["data"]["type"] == "ix_volume":
        assert mount["source"] == data["ix_volumes"]["data"]
        assert bot["depends_on"]["permissions"]["condition"] == "service_completed_successfully"
        assert services["permissions"]["network_mode"] == "none"
        (action,) = json.loads(result["configs"]["permissions_actions_data"]["content"])
        assert action["mode"] == "check" and not action["recursive"]
        assert action["uid"] == data["run_as"]["user"] and action["gid"] == data["run_as"]["group"]
    else:
        assert set(services) == {NAME} and not mount["bind"]["create_host_path"]
        assert mount["source"] == data["storage"]["data"]["host_path_config"]["path"]
    mode = "ci" if ci else "production"
    Path(f"outputs/{name}-{mode}.json").write_text(json.dumps(result))


def check_invalid(base: dict) -> int:
    cases = [
        {"token": ""},
        {"user_ids": "0"},
        {"user_ids": "-1"},
        {"chat_ids": "1"},
        {"url": "file:///data"},
        {"url": "http://user:pass@nas"},
        {"auth": "unknown"},
        {"api_key": ""},
        {"auth": "basic", "username": "demo", "password": ""},
        {"group_mode": "unknown"},
    ]
    for key in (
        "DB_PATH",
        "BOT_HEALTHCHECK",
        "TELEGRAM_BOT_TOKEN",
        "ALLOWED_USER_IDS",
        "LUBELOGGER_PASSWORD",
        "TZ",
        "group_mode",
    ):
        cases.append({"additional_envs": [{"name": key, "value": "override"}]})
    invalid = [{"bot": base["bot"] | change} for change in cases]
    invalid.extend(
        [
            {"run_as": {"user": 0, "group": 568}},
            {"run_as": {"user": 568, "group": 0}},
            {"storage": {"data": {"type": "host_path", "read_only": True}}},
            {"storage": {"data": {"type": "temporary"}}},
        ]
    )
    for change in invalid:
        data = base | change
        try:
            render(data)
        except Exception as exc:
            if not getattr(exc, "ix_render_error", False):
                raise
        else:
            raise AssertionError(f"Accepted invalid fields {list(change)}")
    print(f"Rejected {len(invalid)} invalid configurations")
    return len(invalid)


library = check_metadata()
basic = metadata.read_yaml(SAMPLES / "basic-values.yaml")
anonymous = copy.deepcopy(basic)
anonymous["bot"].update(auth="none", group_mode="disabled")
for name, data in {
    "api": basic,
    "basic": metadata.read_yaml(SAMPLES / "basic-auth-values.yaml"),
    "host": metadata.read_yaml(Path("fixtures/host-values.yaml")),
    "anonymous": anonymous,
}.items():
    for ci in (True, False):
        check_case(name, data, ci)
rejected = check_invalid(basic)
Path("evidence.json").write_text(json.dumps({"library": library, "rejected": rejected}))
