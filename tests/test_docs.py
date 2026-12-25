"""Documentation pages: the navigation, signatures and parameters by the tool schemas, examples"""

import asyncio
import json
import re
from pathlib import Path
from textwrap import dedent
from typing import Any

import pytest
from fastmcp import Client

from ents_mcp.datasets import DATASETS, find_texts
from ents_mcp.groups import GROUPS
from ents_mcp.server import mcp
from ents_mcp.tools import analyze_text

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"
PAGES = sorted(DOCS.rglob("*.md"))
# A signature block: ``` {.python .signature} with one call on one line
SIGNATURE = re.compile(r"^``` \{\.python \.signature\}\n(\w+)\((.*)\)\n```$", re.MULTILINE)
# An example: a call tab with the JSON of tools/call and a result tab with the response
EXAMPLE = re.compile(
    r'^=== "Call"\n\n    ``` json\n(.*?)\n    ```\n\n=== "Result"\n\n    ``` json\n(.*?)\n    ```$',
    re.MULTILINE | re.DOTALL,
)
FIELD = re.compile(r"`(\w+)`")
PARAMETER = re.compile(r"^\| `(\w+)` \| `([\w\[\]]+)` \| (`[^|]+`|-) \| (.+) \|$", re.MULTILINE)
# A page of the navigation of mkdocs.yml
NAV_PAGE = re.compile(r"^ +- .+?: ([\w/]+\.md)$", re.MULTILINE)


def page_id(page: Path) -> str:
    return page.relative_to(DOCS).as_posix()


all_pages = pytest.mark.parametrize("page", PAGES, ids=list(map(page_id, PAGES)))


@pytest.fixture(scope="module")
def schemas() -> dict[str, dict[str, Any]]:
    """Schemas of the parameters of the tools of the server"""

    async def listing() -> dict[str, dict[str, Any]]:
        async with Client(mcp) as client:
            return {tool.name: tool.input_schema for tool in await client.list_tools()}

    return asyncio.run(listing())


def value_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Schema of a parameter without null"""
    (option,) = [item for item in schema.get("anyOf", [schema]) if item.get("type") != "null"]
    return dict(option)


def type_label(schema: dict[str, Any]) -> str:
    """Type of a parameter as the table writes it, an array with its item type"""
    option = value_schema(schema)
    if option["type"] == "array":
        return f"array[{option['items']['type']}]"
    return str(option["type"])


def default_text(schema: dict[str, Any]) -> str | None:
    """Default value in JSON; None - the parameter is required"""
    return json.dumps(schema["default"], ensure_ascii=False) if "default" in schema else None


def section(text: str, title: str) -> str:
    """Section of a page under a heading of the second level"""
    return next(part for part in text.split("\n## ") if part.startswith(f"{title}\n"))


def test_navigation():
    """The navigation names every page once"""
    config = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    nav = config.split("\nnav:\n")[1].split("\n\n")[0]
    assert sorted(NAV_PAGE.findall(nav)) == [page_id(page) for page in PAGES]


def test_tool_pages(schemas):
    """Every tool has its own page with a signature"""
    names = [name for page in PAGES for name, _ in SIGNATURE.findall(page.read_text("utf-8"))]
    assert sorted(names) == sorted(schemas)


@all_pages
def test_signatures_and_parameters(page, schemas):
    """The signature and the table of parameters of a tool page match the schema of the tool"""
    text = page.read_text(encoding="utf-8")
    for name, written in SIGNATURE.findall(text):
        properties = schemas[name]["properties"]
        assert written == ", ".join(
            param if default_text(schema) is None else f"{param}={default_text(schema)}"
            for param, schema in properties.items()
        )
        rows = PARAMETER.findall(section(text, "Parameters"))
        assert {param: (kind, default) for param, kind, default, _ in rows} == {
            param: (
                type_label(schema),
                f"`{default_text(schema)}`" if "default" in schema else "-",
            )
            for param, schema in properties.items()
        }
        for param, *_, description in rows:
            option = value_schema(properties[param])
            limits = {str(option[key]) for key in ("maximum", "maxItems") if key in option}
            assert limits <= set(re.findall(r"\d+", description.replace(",", ""))), param
            values = option.get("enum", option.get("items", {}).get("enum", []))
            named = set(FIELD.findall(description))
            if param == "groups":
                named = set(re.findall(r"^\| \[`(\w+)`\]", section(text, "Groups"), re.MULTILINE))
            assert set(values) <= named, param
            if bounds := re.search(r"from ([\d,]+) to ([\d,]+)", description):
                low, high = (int(number.replace(",", "")) for number in bounds.groups())
                assert (low, high) == (option["minimum"], option["maximum"]), param


@all_pages
def test_examples(page):
    """The result of an example is the server response to its call, the result tables its fields"""
    text = page.read_text(encoding="utf-8")
    examples = EXAMPLE.findall(text)
    assert len(examples) == text.count('=== "Call"'), "an example tab is not parsed"

    async def responses() -> list[Any]:
        async with Client(mcp) as client:
            return [
                (await client.call_tool(**json.loads(dedent(call)))).structured_content
                for call, _ in examples
            ]

    if not examples:
        return
    expected = [json.loads(dedent(result)) for _, result in examples]
    assert asyncio.run(responses()) == expected
    if "\n## Result\n" in text and page.stem != "analyze_text":
        check_result_tables(section(text, "Result"), expected[0])


def test_statistic_fields(seeds):
    """The table of the fields of a statistic names the fields the groups give, and only them"""
    text = (DOCS / "tools" / "analyze_text.md").read_text(encoding="utf-8")
    response = analyze_text(seeds, groups=tuple(GROUPS), reader_grade=4)
    fields = {key for group in GROUPS for stat in response[group].values() for key in stat}
    table = section(text, "Result").split("\n\n")[2]
    assert set(re.findall(r"^\| `(\w+)`", table, re.MULTILINE)) == fields


def test_find_texts_result(literature, poetry, articles):
    """The result tables of find_texts name the fields of the response and of the records"""
    text = (DOCS / "tools" / "find_texts.md").read_text(encoding="utf-8")
    fields, records = [
        block for block in section(text, "Result").split("\n\n") if block.startswith("| ")
    ]
    response = find_texts("one_stop_english")
    assert set(re.findall(r"^\| `(\w+)`", fields, re.MULTILINE)) == set(response)
    described = dict(re.findall(r"^\| `(\w+)` \| (.+) \|$", records, re.MULTILINE))
    assert set(described) == set(DATASETS)
    for dataset, names in described.items():
        record = find_texts(dataset)["texts"][0]
        assert set(FIELD.findall(names)) == set(record) - {"path", "n_chars"}


def check_result_tables(section: str, response: dict[str, Any]) -> None:
    """
    The tables of the result section describe the fields of the response of the example

    Description:
        The first table is the fields of the response, the others are the fields of
        the items of its lists; every field of an item is named in the section
    """
    tables = [
        [row.split(" | ")[0] for row in block.splitlines()[2:]]
        for block in section.split("\n\n")
        if block.startswith("| ")
    ]
    names = [set(FIELD.findall(" ".join(cells))) for cells in tables]
    assert names[0] == set(response)
    keys = {
        key
        for value in response.values()
        if isinstance(value, list)
        for item in value[:1]
        if isinstance(item, dict)
        for key in item
    }
    assert all(extra <= keys for extra in names[1:])
    assert all(f"`{key}`" in section for key in keys)
