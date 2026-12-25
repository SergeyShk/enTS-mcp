import os
import socket
import subprocess
import sys
import urllib.error
import urllib.request

import anyio
import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

import ents_mcp
from ents_mcp.datasets import datasets_status
from ents_mcp.prompts import verse_review
from ents_mcp.resources import data_status, readability_scales, style_norms
from ents_mcp.server import INSTRUCTIONS, mcp
from ents_mcp.tools import analyze_text

TEXT = "The dog eats meat. The girl plays in the park."
TEXT_ARGUMENT = (
    "Text in English; not given - the text from the previous messages of the conversation"
)

pytestmark = pytest.mark.anyio


async def test_server_info():
    async with Client(mcp) as client:
        assert client.server_info.name == "enTS-mcp"
        assert client.server_info.version == ents_mcp.__version__
        assert client.instructions == INSTRUCTIONS
        # Claude Code cuts longer instructions
        assert len(INSTRUCTIONS) <= 4096


async def test_tools():
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
    assert {name: tool.title for name, tool in tools.items()} == {
        "analyze_text": "Analysis of an English text",
        "kwic": "Concordance",
        "collocations": "Collocations",
        "dispersion": "Dispersion of words",
        "keyness": "Keywords",
        "compare_texts": "Comparison of corpora",
        "visualize": "Charts of a text",
        "find_texts": "Texts of the datasets",
    }
    for tool in tools.values():
        assert tool.annotations.read_only_hint
        assert tool.annotations.idempotent_hint
        assert not tool.annotations.open_world_hint
        # Claude Code cuts a longer description of a tool loaded upfront
        assert len(tool.description) <= 4096
    assert tools["kwic"].input_schema["required"] == ["keyword"]
    assert tools["find_texts"].input_schema["required"] == ["dataset"]
    assert tools["visualize"].input_schema["required"] == ["chart"]
    assert tools["visualize"].output_schema is None
    for name in ("analyze_text", "collocations", "dispersion", "keyness", "compare_texts"):
        assert "required" not in tools[name].input_schema
    measure = tools["collocations"].input_schema["properties"]["measure"]
    assert measure["enum"][0] == measure["default"] == "logdice"
    tool = tools["analyze_text"]
    assert tool.description.startswith("Measure an English text")
    groups = tool.input_schema["properties"]["groups"]
    assert groups["items"]["enum"] == [
        "basic",
        "readability",
        "diversity",
        "morph",
        "phon",
        "cohesion",
        "style",
        "lexical",
        "verse",
        "syntax",
        "unadapted_readability",
    ]
    assert groups["default"] == ["basic", "readability"]
    genre = tool.input_schema["properties"]["norms_genre"]
    assert genre["anyOf"][0]["enum"] == ["fiction", "informational"]
    assert genre["default"] is None


async def test_call():
    async with Client(mcp) as client:
        result = await client.call_tool("analyze_text", {"text": TEXT, "distributions": True})
    assert result.structured_content == analyze_text(TEXT, distributions=True)


async def test_resources(literature):
    """Every resource is a page of Markdown, and the instructions name them all"""
    pages = {
        "ents://scales/readability": ("Readability scales", readability_scales),
        "ents://scales/style": ("Norms of plain English", style_norms),
        "ents://data": ("Data of the server", data_status),
        "ents://datasets": ("Datasets", datasets_status),
    }
    async with Client(mcp) as client:
        resources = {str(item.uri): item for item in await client.list_resources()}
        contents = {uri: await client.read_resource(uri) for uri in pages}
    assert {uri: item.title for uri, item in resources.items()} == {
        uri: title for uri, (title, _) in pages.items()
    }
    assert all(item.mime_type == "text/markdown" for item in resources.values())
    for uri, (_, page) in pages.items():
        assert [content.text for content in contents[uri]] == [page()]
        assert uri in INSTRUCTIONS


async def test_prompts():
    async with Client(mcp) as client:
        prompts = {item.name: item for item in await client.list_prompts()}
        result = await client.get_prompt("verse_review", {"text": TEXT})
    assert {name: item.title for name, item in prompts.items()} == {
        "readability_review": "Readability of a text",
        "officialese_review": "Officialese",
        "verse_review": "Review of a poem",
        "compare_review": "Comparison of two texts",
    }
    assert {
        name: [(argument.name, argument.description) for argument in item.arguments]
        for name, item in prompts.items()
    } == {
        "readability_review": [("text", TEXT_ARGUMENT)],
        "officialese_review": [("text", TEXT_ARGUMENT)],
        "verse_review": [("text", TEXT_ARGUMENT)],
        "compare_review": [
            (
                "text_a",
                "First text (A); not given - the text from the previous messages of the "
                "conversation",
            ),
            (
                "text_b",
                "Second text (B); not given - the text from the previous messages of the "
                "conversation",
            ),
        ],
    }
    assert not any(argument.required for item in prompts.values() for argument in item.arguments)
    assert ":param" not in prompts["compare_review"].description
    (message,) = result.messages
    assert message.role == "user"
    assert message.content.text == verse_review(TEXT)


async def test_visualize_call():
    """The image comes to the client as a PNG with the summary as text"""
    async with Client(mcp) as client:
        result = await client.call_tool("visualize", {"chart": "heaps", "text": TEXT * 3})
    image, summary = result.content
    assert image.mime_type == "image/png"
    assert summary.text.startswith("heaps_beta: ")


async def test_per_text_without_groups(literature):
    """With per_text the groups are not needed: an empty list passes the schema"""
    arguments = {
        "path": "ents://datasets/english_literature?genre=prose",
        "groups": [],
        "per_text": ["basic.n_words"],
    }
    async with Client(mcp) as client:
        result = await client.call_tool("analyze_text", arguments)
    assert len(result.structured_content["per_text"]["rows"]) == 4


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"text": ""}, "Text is not given: pass a text or a path to a file"),
        ({}, "Text is not given: pass a text or a path to a file"),
        ({"text": "..."}, "The data source has no words"),
        ({"text": TEXT, "groups": []}, "No statistic groups are given; the groups: basic, "),
        (
            {"text": TEXT, "groups": ["unknown"]},
            "Input should be 'basic', 'readability', 'diversity', 'morph', 'phon', 'cohesion', "
            "'style', 'lexical', 'verse', 'syntax' or 'unadapted_readability'",
        ),
    ],
)
async def test_call_errors(arguments, message):
    async with Client(mcp) as client:
        result = await client.call_tool("analyze_text", arguments, raise_on_error=False)
    assert result.is_error
    assert message in result.content[0].text


async def test_dispersion_words_limit():
    async with Client(mcp) as client:
        result = await client.call_tool(
            "dispersion", {"text": TEXT, "words": ["dog"] * 201}, raise_on_error=False
        )
    assert result.is_error
    assert "at most 200 items" in result.content[0].text


def test_lazy_ents():
    """The server starts and lists its tools without importing enTS"""
    code = (
        "import asyncio, sys\n"
        "from fastmcp import Client\n"
        "from ents_mcp.server import mcp\n"
        "async def main():\n"
        "    async with Client(mcp) as client:\n"
        "        await client.list_tools()\n"
        "asyncio.run(main())\n"
        "print(sorted(name for name in ('ents', 'anyts', 'enmorph', 'ensyntax', 'matplotlib') "
        "if name in sys.modules))\n"
    )
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert run.stdout.strip() == "[]"


async def test_stdio():
    """A client of the old protocol, like most clients, starts the server by its command"""
    transport = StdioTransport(sys.executable, ["-m", "ents_mcp"])
    async with Client(transport, mode="legacy") as client:
        assert client.initialize_result.server_info.name == "enTS-mcp"
        result = await client.call_tool("analyze_text", {"text": TEXT})
    assert result.structured_content["basic"]["n_words"]["value"] == 10


async def test_http(tmp_path):
    """Over HTTP the same tools and text limit, no files without ENTS_MCP_FILES_DIR, a foreign Host is rejected"""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    environ = {k: v for k, v in os.environ.items() if k != "ENTS_MCP_FILES_DIR"}
    command = [sys.executable, "-m", "ents_mcp", "--transport", "http", "--port", str(port)]
    server = subprocess.Popen(
        command, env=environ | {"ENTS_MCP_MAX_TEXT_LENGTH": "100"}, stderr=subprocess.DEVNULL
    )
    path = tmp_path / "text.txt"
    path.write_text(TEXT, encoding="utf-8")
    client = Client(f"http://127.0.0.1:{port}/mcp")
    try:
        for _ in range(200):
            try:
                async with client:
                    break
            except Exception:
                await anyio.sleep(0.1)
        async with client:
            assert len(await client.list_tools()) == 8
            result = await client.call_tool("analyze_text", {"text": TEXT})
            assert result.structured_content["basic"]["n_words"]["value"] == 10
            long = await client.call_tool(
                "analyze_text", {"text": "a " * 100}, raise_on_error=False
            )
            assert "longer than the server limit" in long.content[0].text
            denied = await client.call_tool(
                "analyze_text", {"path": str(path)}, raise_on_error=False
            )
            assert "the server runs over HTTP" in denied.content[0].text
        # A page of a foreign site that DNS rebinding gave the address 127.0.0.1 is refused
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/mcp",
            data=b'{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}',
            headers={"Host": "attacker.example", "Origin": "http://attacker.example"},
        )
        with pytest.raises(urllib.error.HTTPError) as info:
            urllib.request.urlopen(request, timeout=10)
        assert info.value.code == 421
    finally:
        server.terminate()
        server.wait(10)
