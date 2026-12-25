import importlib
import importlib.metadata
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

import ents_mcp

ROOT = Path(__file__).parents[1]


def test_version():
    assert re.fullmatch(r"\d+\.\d+\.\d+(\.dev\d+)?", ents_mcp.__version__)
    assert ents_mcp.__version__ != "0.0.0"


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
