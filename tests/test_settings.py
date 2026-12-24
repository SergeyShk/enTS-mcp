from pathlib import Path

import pytest
from platformdirs import user_data_dir

from ents_mcp.settings import DEFAULT_DATA_DIR, Settings


def test_defaults():
    assert Settings.from_env({}) == Settings()
    assert Settings().max_text_length == 500_000
    assert Settings().data_dir == Path(user_data_dir("ents-mcp", appauthor=False))


@pytest.mark.parametrize(
    ("value", "expected"),
    [("~/ents_data", Path.home().resolve() / "ents_data"), ("", DEFAULT_DATA_DIR)],
)
def test_data_dir(value, expected):
    """The data directory is set by the enTS variable ENTS_DATA_DIR, an empty one sets nothing"""
    assert Settings.from_env({"ENTS_DATA_DIR": value}).data_dir == expected


def test_from_os_environ(monkeypatch):
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "1000")
    assert Settings.from_env().max_text_length == 1000


@pytest.mark.parametrize("value", ["", "abc", "1.5", "0", "-3"])
def test_invalid(value):
    with pytest.raises(ValueError, match=r"^ENTS_MCP_MAX_TEXT_LENGTH must be a positive integer"):
        Settings.from_env({"ENTS_MCP_MAX_TEXT_LENGTH": value})


@pytest.mark.parametrize("variable", ["ENTS_DATA_DIR", "ENTS_MCP_FILES_DIR"])
@pytest.mark.parametrize("value", ["ents_data", "./data", "../data"])
def test_relative_dir(variable, value):
    """A relative path would point to the working directory of the client that started the server"""
    with pytest.raises(ValueError, match=rf"^{variable} must be an absolute path"):
        Settings.from_env({variable: value})


def test_files_dir():
    assert Settings().files_dir is None
    assert Settings.from_env({"ENTS_MCP_FILES_DIR": "~/texts"}).files_dir == (
        Path.home().resolve() / "texts"
    )
