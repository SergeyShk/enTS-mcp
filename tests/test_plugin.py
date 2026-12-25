"""The ents plugin and the marketplace: the manifests, the pinned version of the server and the install commands"""

import json
import re
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]
PLUGIN = ROOT / "plugins" / "ents"
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:\.dev\d+)?")


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def test_marketplace():
    """The plugin is taken from the branch stable, which publish.yml moves on every release"""
    marketplace = load(ROOT / ".claude-plugin" / "marketplace.json")
    (entry,) = marketplace["plugins"]
    manifest = load(PLUGIN / ".claude-plugin" / "plugin.json")
    source = entry["source"]
    assert source["source"] == "git-subdir"
    assert source["url"] == PROJECT["urls"]["Repository"] + ".git"
    assert (ROOT / source["path"]).resolve() == PLUGIN
    assert source["ref"] == "stable"
    for field in ("name", "displayName", "description"):
        assert entry[field] == manifest[field]


def test_manifest():
    manifest = load(PLUGIN / ".claude-plugin" / "plugin.json")
    assert manifest["repository"] == PROJECT["urls"]["Repository"]
    assert manifest["homepage"] == PROJECT["urls"]["Documentation"]
    assert manifest["license"] == PROJECT["license"]
    assert (PLUGIN / manifest["icon"]).is_file()


def test_pinned_server():
    """The plugin runs a released server: the version of a release, or not later than the next one"""
    (server,) = load(PLUGIN / ".mcp.json")["mcpServers"].values()
    package, pinned = server["args"][0].split("==")
    assert server["command"] == "uvx"
    assert package == PROJECT["name"]
    assert load(PLUGIN / ".claude-plugin" / "plugin.json")["version"] == pinned
    assert VERSION.fullmatch(pinned) and ".dev" not in pinned
    if ".dev" in PROJECT["version"]:
        current = VERSION.fullmatch(PROJECT["version"])
        assert current
        assert tuple(map(int, pinned.split("."))) <= tuple(map(int, current.groups()))
    else:
        assert pinned == PROJECT["version"]


def test_install_commands():
    marketplace = load(ROOT / ".claude-plugin" / "marketplace.json")
    (entry,) = marketplace["plugins"]
    repository = PROJECT["urls"]["Repository"].removeprefix("https://github.com/")
    commands = (
        f"```\n/plugin marketplace add {repository}\n"
        f"/plugin install {entry['name']}@{marketplace['name']}\n```"
    )
    for page in (ROOT / "README.md", ROOT / "docs" / "installation.md", PLUGIN / "README.md"):
        assert commands in page.read_text(encoding="utf-8")
