import importlib
import importlib.metadata
import json
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport

import ents_mcp
from ents_mcp.settings import Settings

ROOT = Path(__file__).parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def test_version():
    assert re.fullmatch(r"\d+\.\d+\.\d+(\.dev\d+)?", ents_mcp.__version__)
    assert ents_mcp.__version__ != "0.0.0"


@pytest.mark.parametrize("page", ["README.md", "docs/index.md"])
def test_release_state(page):
    """A released version does not call itself a version in development"""
    text = (ROOT / page).read_text(encoding="utf-8")
    assert ".dev" in PROJECT["version"] or "in development" not in text.lower()


def test_metadata():
    assert "English texts" in ents_mcp.__description__
    assert "__version__" in ents_mcp.__all__
    assert ents_mcp.__all__ == sorted(ents_mcp.__all__)


def test_version_fallback(monkeypatch):
    def missing(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", missing)
    try:
        assert importlib.reload(ents_mcp).__version__ == "0.0.0"
    finally:
        monkeypatch.undo()
        importlib.reload(ents_mcp)
    assert ents_mcp.__version__ != "0.0.0"


def test_package_data():
    assert (Path(ents_mcp.__file__).parent / "py.typed").is_file()


@pytest.mark.skipif(shutil.which("uv") is None, reason="the wheel is built by uv")
def test_wheel_contents(tmp_path):
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(tmp_path), str(ROOT)],
        capture_output=True,
        check=True,
    )
    (wheel,) = tmp_path.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
    assert "ents_mcp/py.typed" in names
    assert all(name.startswith(("ents_mcp/", "ents_mcp-")) for name in names)


def test_dockerfile():
    """The image is built by the uv of the lock file, from files its context has, and looks for the dictionary where it is downloaded"""
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    hooks = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    (version,) = re.findall(r"uv-pre-commit\n\s+rev: (\S+)", hooks)
    assert f"uv=={version}\n" in dockerfile
    context = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    copied = " ".join(re.findall(r"^COPY (?!--from)(.+) \S+$", dockerfile, re.MULTILINE)).split()
    assert sorted(f"!{name}" for name in copied) == sorted(
        line for line in context if line.startswith("!")
    )
    assert all((ROOT / name).exists() for name in copied)
    assert re.findall(r"ENTS_DATA_DIR=(\S+)", dockerfile) == ["/opt/ents-mcp/data"] * 2
    assert "COPY --from=build /opt/ents-mcp/data /opt/ents-mcp/data\n" in dockerfile


def test_image():
    """The image carries the name of the server in the MCP registry and listens on the port server.json publishes"""
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert f'io.modelcontextprotocol.server.name="{server["name"]}"' in dockerfile
    (image,) = [item for item in server["packages"] if item["registryType"] == "oci"]
    (port,) = re.findall(r'"--port", "(\d+)"', dockerfile)
    assert image["runtimeArguments"][0]["value"] == f"127.0.0.1:{port}:{port}"
    assert image["transport"] == {
        "type": "streamable-http",
        "url": f"http://localhost:{port}/mcp",
    }


def test_registry_server():
    """server.json of the MCP registry agrees with pyproject.toml and the README PyPI shows"""
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    package, image, bundle = server["packages"]
    readme = (ROOT / PROJECT["readme"]).read_text(encoding="utf-8")
    assert f"<!-- mcp-name: {server['name']} -->" in readme
    assert server["description"] == PROJECT["description"]
    assert server["repository"]["url"] == PROJECT["urls"]["Repository"]
    assert server["websiteUrl"] == PROJECT["urls"]["Documentation"]
    assert package["identifier"] == PROJECT["name"]
    assert package["version"] == server["version"]
    assert image["identifier"] == f"ghcr.io/sergeyshk/ents-mcp:{server['version']}"
    version = server["version"]
    assert bundle["identifier"] == (
        f"https://github.com/SergeyShk/enTS-mcp/releases/download/{version}/ents-mcp-{version}.mcpb"
    )
    assert bundle["transport"] == {"type": "stdio"}


def test_bundle():
    """The MCPB bundle runs the released server, as the plugin does, and describes the package"""
    bundle = ROOT / "mcpb"
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    project = tomllib.loads((bundle / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    (plugin_server,) = json.loads(
        (ROOT / "plugins" / "ents" / ".mcp.json").read_text(encoding="utf-8")
    )["mcpServers"].values()
    assert manifest["description"] == PROJECT["description"]
    assert manifest["license"] == PROJECT["license"]
    assert manifest["homepage"] == PROJECT["urls"]["Documentation"]
    assert manifest["repository"]["url"] == PROJECT["urls"]["Repository"]
    assert manifest["version"] == project["version"]
    assert project["dependencies"] == [plugin_server["args"][0]]
    assert project["requires-python"] == PROJECT["requires-python"]
    entry_point = manifest["server"]["entry_point"]
    assert manifest["server"]["mcp_config"] == {
        "command": "uv",
        "args": ["run", "--directory", "${__dirname}", entry_point],
        "env": {"ENTS_MCP_MAX_TEXT_LENGTH": "${user_config.max_text_length}"},
    }
    assert manifest["user_config"]["max_text_length"]["default"] == Settings().max_text_length


@pytest.mark.anyio
async def test_bundle_tools():
    """The entry point of the bundle starts the server over stdio, the manifest lists its tools"""
    manifest = json.loads((ROOT / "mcpb" / "manifest.json").read_text(encoding="utf-8"))
    entry_point = ROOT / "mcpb" / manifest["server"]["entry_point"]
    transport = PythonStdioTransport(entry_point, python_cmd=sys.executable, keep_alive=False)
    async with Client(transport) as client:
        names = [tool.name for tool in await client.list_tools()]
    assert [tool["name"] for tool in manifest["tools"]] == names


def test_glama():
    assert json.loads((ROOT / "glama.json").read_text(encoding="utf-8"))["maintainers"] == [
        "SergeyShk"
    ]
