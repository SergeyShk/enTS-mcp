"""The ents skill: the metadata, the coverage of the server and the names in the skill"""

import json
import re
from pathlib import Path

import pytest
import yaml
from fastmcp import Client

from ents_mcp.groups import GROUPS
from ents_mcp.prompts import compare_review
from ents_mcp.server import mcp

ROOT = Path(__file__).parents[1]
PLUGIN = ROOT / "plugins" / "ents"
SKILL = PLUGIN / "skills" / "ents" / "SKILL.md"
TEXT = SKILL.read_text(encoding="utf-8")
# The plugin, a command of Claude Code, the fields of a configuration and of a response, a variable
OTHER_NAMES = {
    "ents",
    "mcp",
    "mcpServers",
    "ENTS_DATA_DIR",
    "null",
    "value",
    "share",
    "interpretation",
    "description",
    "found",
    "p_holm",
    "warnings",
    "query",
}

pytestmark = pytest.mark.anyio


def commands(names: set[str]) -> set[str]:
    """Names in Claude Code of the tools or prompts of the server connected by hand and from the plugin"""
    plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text("utf-8"))
    (server,) = json.loads((PLUGIN / ".mcp.json").read_text("utf-8"))["mcpServers"]
    prefixes = (f"mcp__{server}__", f"mcp__plugin_{plugin['name']}_{server}__")
    return {prefix + name for prefix in prefixes for name in names}


def test_frontmatter():
    empty, header, _ = TEXT.split("---\n", 2)
    meta = yaml.safe_load(header)
    assert not empty
    assert meta["name"] == SKILL.parent.name
    assert 0 < len(meta["description"]) <= 1024


async def test_server_coverage():
    """The skill names every tool, group, resource and prompt of the server"""
    async with Client(mcp) as client:
        names = [tool.name for tool in await client.list_tools()]
        names += [str(resource.uri) for resource in await client.list_resources()]
        names += [prompt.name for prompt in await client.list_prompts()]
    names += list(GROUPS)
    assert [name for name in names if f"`{name}`" not in TEXT] == []


async def test_names():
    """The skill names only what the server has: tools, groups, prompts, parameters and their values"""
    async with Client(mcp) as client:
        tools = await client.list_tools()
        names = {item.name for item in [*tools, *await client.list_prompts()]}
    parameters = {
        name: schema for tool in tools for name, schema in tool.input_schema["properties"].items()
    }
    known = names | commands(names) | set(GROUPS) | set(parameters) | OTHER_NAMES
    assert set(re.findall(r"`/?(\w+)`", TEXT)) <= known
    pairs = re.findall(r"`(\w+): (\w+)`", TEXT)
    assert pairs
    for name, value in pairs:
        schema = parameters[name].get("anyOf", [parameters[name]])[0]
        if schema["type"] == "integer":
            assert value.isdigit()
        else:
            assert value in (["true", "false"] if schema["type"] == "boolean" else schema["enum"])


def test_install_commands():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for command in ("claude mcp add ents -- uvx ents-mcp", "uvx ents-mcp download"):
        assert command in TEXT
        assert command in readme


async def test_compare_step():
    """The passage of a longer text and the last step of the comparison are the same in the skill and the prompt"""
    (step,) = re.findall(r"^4\. .*`p_holm`.*$", TEXT, re.MULTILINE)
    (passage,) = re.findall(r"If one text is at least twice.*?\.(?= )", TEXT)
    for part in (passage, step):
        assert part.replace("`", "") in compare_review()
