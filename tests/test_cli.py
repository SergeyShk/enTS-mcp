import importlib
import json
import runpy
import signal
import subprocess
import sys
from importlib.metadata import version

import pytest
from ents.datasets import FreqDict
from ents.exceptions import DownloadError

import ents_mcp
from ents_mcp import inputs
from ents_mcp.cli import main
from ents_mcp.server import mcp


@pytest.fixture(autouse=True)
def interrupt_handler():
    """The server over stdio replaces the handler of Ctrl+C of the whole process"""
    handler = signal.getsignal(signal.SIGINT)
    yield
    signal.signal(signal.SIGINT, handler)


@pytest.fixture
def runs(monkeypatch):
    calls = []
    monkeypatch.setattr(mcp, "run", lambda **kwargs: calls.append(kwargs))
    return calls


def test_version(capsys):
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0
    expected = f"ents-mcp {ents_mcp.__version__}, ents {version('pyents')}\n"
    assert capsys.readouterr().out == expected


def test_run(runs):
    main([])
    assert runs == [{"show_banner": False}]


def test_run_http(runs, monkeypatch):
    """Over HTTP the server listens at the given address and reads files only from ENTS_MCP_FILES_DIR"""
    monkeypatch.setattr(inputs, "_files_restricted", False)
    main(["--transport", "http", "--port", "9000"])
    assert runs == [
        {
            "transport": "http",
            "host": "127.0.0.1",
            "port": 9000,
            "show_banner": False,
            "host_origin_protection": "auto",
        }
    ]
    assert inputs._files_restricted


def test_invalid_settings(monkeypatch, runs, capsys):
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "many")
    with pytest.raises(SystemExit) as info:
        main([])
    assert info.value.code == 2
    assert (
        "ENTS_MCP_MAX_TEXT_LENGTH must be a positive integer, got 'many'"
        in capsys.readouterr().err
    )
    assert runs == []


@pytest.mark.parametrize("port", ["0", "99999"])
def test_invalid_port(runs, capsys, port):
    with pytest.raises(SystemExit) as info:
        main(["--port", port])
    assert info.value.code == 2
    assert f"argument --port: port {port} out of range 1-65535" in capsys.readouterr().err
    assert runs == []


def test_module(monkeypatch, runs):
    monkeypatch.setattr(sys, "argv", ["ents_mcp"])
    monkeypatch.delitem(sys.modules, "ents_mcp.__main__", raising=False)
    runpy.run_module("ents_mcp", run_name="__main__")
    assert runs == [{"show_banner": False}]


def test_module_import(runs):
    importlib.import_module("ents_mcp.__main__")
    assert runs == []


@pytest.mark.parametrize("argv", [[], ["download"]])
def test_interrupted(monkeypatch, capsys, argv):
    """Ctrl+C ends the server and the download with the code 130 without a traceback"""

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(mcp, "run", interrupt)
    monkeypatch.setattr(FreqDict, "download", interrupt)
    with pytest.raises(SystemExit) as info:
        main(argv)
    assert info.value.code == 130
    assert capsys.readouterr().err == ""


@pytest.mark.skipif(sys.platform == "win32", reason="SIGINT is not sent to a child on Windows")
def test_interrupt_stdio():
    """Ctrl+C ends the server that waits for the next request"""
    server = subprocess.Popen(
        [sys.executable, "-m", "ents_mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    params = {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    }
    request = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params}
    try:
        server.stdin.write(json.dumps(request).encode() + b"\n")
        server.stdin.flush()
        assert json.loads(server.stdout.readline())["id"] == 1
        server.send_signal(signal.SIGINT)
        assert server.wait(10) == -signal.SIGINT
    finally:
        server.kill()
        server.communicate()


@pytest.fixture
def downloads(monkeypatch):
    """A download without the network: writes an empty file and remembers force"""
    calls = []

    def download(self, force=False):
        calls.append(force)
        self._filepath.parent.mkdir(parents=True, exist_ok=True)
        self._filepath.touch()

    monkeypatch.setattr(FreqDict, "download", download)
    return calls


def test_download(downloads, runs, capsys, data_dir):
    main(["download"])
    assert capsys.readouterr().out.splitlines() == [
        f"Data directory: {data_dir}",
        "The frequency dictionary of Google Books Ngram: downloading...",
        "The frequency dictionary of Google Books Ngram: downloaded",
    ]
    main(["download", "freq_dict"])
    assert capsys.readouterr().out.splitlines()[1:] == [
        "The frequency dictionary of Google Books Ngram: already downloaded"
    ]
    main(["download", "--force"])
    assert downloads == [False, True]
    assert runs == []


def test_download_names(downloads, capsys, monkeypatch, literature):
    """Names download their dictionaries and datasets"""
    fetched = []
    monkeypatch.setattr(
        "ents.datasets.OneStopEnglish.download", lambda self, force=False: fetched.append(force)
    )
    main(["download", "freq_dict", "one_stop_english", "english_literature"])
    assert capsys.readouterr().out.splitlines()[1:] == [
        "The frequency dictionary of Google Books Ngram: downloading...",
        "The frequency dictionary of Google Books Ngram: downloaded",
        "The dataset one_stop_english: downloading...",
        "The dataset one_stop_english: downloaded",
        "The dataset english_literature: already downloaded",
    ]
    assert downloads == [False]
    assert fetched == [False]


def test_download_unknown(capsys, downloads):
    with pytest.raises(SystemExit) as info:
        main(["download", "freq_dict", "sonnets"])
    assert info.value.code == 2
    assert capsys.readouterr().err.splitlines()[-1] == (
        "ents-mcp download: error: argument DATA: invalid choice: 'sonnets' (choose from "
        "freq_dict, english_literature, eighteenth_century_poetry, one_stop_english)"
    )
    assert downloads == []


@pytest.mark.parametrize(
    ("error", "cause", "message"),
    [
        (
            DownloadError("Cannot download the file freq_dict_v1.tar.xz"),
            OSError("connection refused"),
            "Cannot download the file freq_dict_v1.tar.xz (connection refused)",
        ),
        (
            DownloadError("Cannot download the file: connection refused"),
            OSError("connection refused"),
            "Cannot download the file: connection refused",
        ),
        (PermissionError(13, "Permission denied"), None, "[Errno 13] Permission denied"),
    ],
    ids=["cause", "cause-once", "os-error"],
)
def test_download_error(monkeypatch, capsys, error, cause, message):
    """A failed download prints its cause once and ends with the code 1"""

    def fail(self, force=False):
        raise error from cause

    monkeypatch.setattr(FreqDict, "download", fail)
    with pytest.raises(SystemExit) as info:
        main(["download"])
    assert info.value.code == 1
    assert capsys.readouterr().err == (
        f"The frequency dictionary of Google Books Ngram: cannot download - {message}\n"
    )
