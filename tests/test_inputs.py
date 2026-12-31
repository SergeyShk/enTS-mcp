import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastmcp.exceptions import ToolError

from ents_mcp import inputs
from ents_mcp.inputs import (
    check_length,
    load_ents,
    normalize,
    prepare_text,
    read_file,
    read_source,
    read_sources,
)

TEXT = "The dog eats meat"


def test_load_ents_concurrent(monkeypatch):
    monkeypatch.setattr(inputs, "_imported", set())
    calls = []
    monkeypatch.setattr(inputs, "importlib", SimpleNamespace(import_module=calls.append))
    threads = [threading.Thread(target=load_ents) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert calls == list(inputs.ENTS_MODULES)
    load_ents()
    assert len(calls) == len(inputs.ENTS_MODULES)


def test_load_ents_modules(dicts):
    """After load_ents, load_corpus and load_visualizers the tools import no modules of enTS, anyTS and matplotlib outside the lock, and kwic, collocations and dispersion load no pandas and scipy.stats"""
    code = (
        "import sys\n"
        "from ents_mcp.compare import compare_texts, keyness\n"
        "from ents_mcp.corpus import collocations, dispersion, kwic\n"
        "from ents_mcp.groups import GROUPS\n"
        "from ents_mcp.inputs import load_corpus, load_ents, load_visualizers\n"
        "from ents_mcp.tools import analyze_text\n"
        "from ents_mcp.visualize import PLOTS, visualize\n"
        "def new(before, prefixes=('ents.', 'anyts.')):\n"
        "    return sorted(name for name in set(sys.modules) - before if name.startswith(prefixes))\n"
        "load_ents()\n"
        "before = set(sys.modules)\n"
        "text = open(sys.argv[1], encoding='utf-8').read()\n"
        "analyze_text(text, groups=tuple(GROUPS))\n"
        "print(new(before, 'ents.corpus'))\n"
        "calls = [\n"
        "    ('kwic', lambda: kwic('seed', text, by_lemma=True)),\n"
        "    ('collocations', lambda: collocations(text, node='seed')),\n"
        "    ('dispersion', lambda: dispersion(text, words=['seed'])),\n"
        "    ('keyness', lambda: (keyness(text), keyness(text, reference=text[:500], n=2))),\n"
        "    ('compare', lambda: compare_texts([text] * 2, [text] * 2, window=100)),\n"
        "]\n"
        "for module, call in calls:\n"
        "    load_corpus(module)\n"
        "    before = set(sys.modules)\n"
        "    call()\n"
        "    print(new(before))\n"
        "    if module == 'dispersion':\n"
        "        print(sorted({'pandas', 'scipy.stats'} & set(sys.modules)))\n"
        "load_visualizers()\n"
        "before = set(sys.modules)\n"
        "for chart in PLOTS:\n"
        "    visualize(chart, text, words=['seed'])\n"
        "print(new(before, ('ents.', 'anyts.', 'matplotlib', 'mpl_toolkits')))\n"
    )
    seeds = Path(__file__).parent / "data" / "seeds.txt"
    run = subprocess.run(
        [sys.executable, "-c", code, str(seeds)], capture_output=True, text=True, check=True
    )
    assert run.stdout.split() == ["[]"] * 8


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Yes\r\nno\ryes", "Yes\nno\nyes"), (TEXT, TEXT)],
    ids=["newlines", "plain"],
)
def test_normalize(text, expected):
    assert normalize(text) == expected


def test_check_length(monkeypatch):
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "1000")
    check_length(1000, "Corpus A")
    with pytest.raises(
        ToolError,
        match=r"^Corpus A is longer than the server limit \(characters: 1001, limit: 1000\)",
    ):
        check_length(1001, "Corpus A")


def test_prepare_text(monkeypatch):
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "10")
    assert prepare_text("Café\r\n") == "Café\n"
    with pytest.raises(ToolError, match=r"^Reference is longer than the server limit"):
        prepare_text("a" * 11, "Reference")
    assert prepare_text("a" * 11, check=False) == "a" * 11


@pytest.mark.parametrize(
    ("label", "parameter"),
    [("Text", "path"), ("Reference", "reference_path"), ("Corpus B", "b_paths")],
)
def test_prepare_text_link(label, parameter):
    """A link to a dataset in a text argument is an error: analysed as a text it would give a few words"""
    for link in (
        "ents://datasets/one_stop_english/12",
        "ents://datasets/english_literature?author=Jane Austen",
    ):
        with pytest.raises(ToolError) as info:
            prepare_text(f" {link}\n", label)
        assert (
            str(info.value)
            == f"{label}: {link} is a link to a dataset, not a text: pass it in {parameter}"
        )
        assert prepare_text(f"See {link}") == f"See {link}"


def test_prepare_text_surrogate():
    with pytest.raises(ToolError, match=r"^Text is damaged: it has lone UTF-16 surrogate"):
        prepare_text("Hello \ud800 world")


def test_read_file(tmp_path, monkeypatch):
    path = tmp_path / "text.txt"
    path.write_text(TEXT, encoding="utf-8")
    assert read_file(str(path)) == TEXT
    for variable in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(variable, str(tmp_path))
    assert read_file("~/text.txt") == TEXT
    assert read_file(path.as_uri()) == TEXT


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("missing.txt", None, r"^Text: cannot read the file .*missing\.txt - "),
        (
            "latin1.txt",
            "Café".encode("latin-1"),
            r"^Text: the file .*latin1\.txt is not a UTF-8 text file \(a Word or PDF document, "
            r"or another encoding such as Windows-1252\): save it as plain text in UTF-8 or pass "
            r"the text as an argument$",
        ),
        (
            "big.txt",
            b"a" * 41,
            r"^Text: the file .*big\.txt is larger than the server limit \(41 bytes with a "
            r"limit of 10",
        ),
    ],
    ids=["missing", "not-utf8", "too-big"],
)
def test_read_file_errors(tmp_path, monkeypatch, name, content, message):
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "10")
    path = tmp_path / name
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(ToolError, match=message):
        read_file(str(path))


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (r"{\rtf1\ansi The dog eats meat.}", r"is an RTF document, and its markup would be"),
        ("<!DOCTYPE html>\n<p>The dog</p>", r"is an HTML document, and its markup would be"),
        ('<?xml version="1.0"?>\n<html><p>The dog</p></html>', r"is an HTML document"),
        ('<?xml version="1.0"?>\n<FictionBook><p>The</p></FictionBook>', r"is an FB2 document"),
        (" \n", r"text\.txt is empty$"),
    ],
    ids=["rtf", "html", "xhtml", "fb2", "empty"],
)
def test_read_file_content(tmp_path, content, message):
    """A file of a text with markup is not counted as words, an empty one is named"""
    path = tmp_path / "text.txt"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ToolError, match=message):
        read_file(str(path))


def test_read_file_bom(tmp_path):
    """The mark of UTF-8 is not a character of the text"""
    path = tmp_path / "text.txt"
    path.write_text(TEXT, encoding="utf-8-sig")
    assert read_file(str(path)) == TEXT


def test_page_address():
    with pytest.raises(ToolError, match=r"^Text: https://example\.org/a is an address of a page"):
        read_file("https://example.org/a")


def test_empty_path(tmp_path):
    """An empty path is a path not given"""
    assert read_source(TEXT, "") == TEXT
    assert [item.text for item in read_sources(TEXT, "")] == [TEXT]
    with pytest.raises(ToolError, match=r"^Text is not given"):
        read_source("", "")


@pytest.mark.parametrize(
    ("label", "parameter"),
    [("Text", "path"), ("Reference", "reference_path"), ("Corpus A", "a_paths")],
)
@pytest.mark.parametrize(
    "path",
    [
        "/data/my letter.txt",
        "~/letter.md",
        "file:///data/a.txt",
        r"C:\texts\a.txt",
        "C:/texts/my letter.txt",
    ],
)
def test_prepare_text_path(path, label, parameter):
    """A path passed as a text is not read as a text of a few words"""
    with pytest.raises(ToolError, match=rf"a path to a file, not a text: pass it in {parameter}$"):
        prepare_text(f"{path}\n", label)
    for text in (f"See {path}", f"{path} is a file.", f"{path}\n{path}"):
        assert prepare_text(text) == text


def test_read_file_files_dir(tmp_path, monkeypatch):
    """With ENTS_MCP_FILES_DIR a file is read only from the directory, and a link does not lead out of it"""
    root, outside = tmp_path / "texts", tmp_path / "secret.txt"
    root.mkdir()
    (root / "text.txt").write_text(TEXT, encoding="utf-8")
    outside.write_text("password", encoding="utf-8")
    monkeypatch.setenv("ENTS_MCP_FILES_DIR", str(root))
    assert read_file(str(root / "text.txt")) == TEXT
    outer = r"^Text: the file .* is outside the directory .*ENTS_MCP_FILES_DIR"
    for path in (outside, root / ".." / "secret.txt"):
        with pytest.raises(ToolError, match=outer):
            read_file(str(path))
    try:
        (root / "link.txt").symlink_to(outside)
    except OSError:
        pytest.skip("symbolic links are created only by a Windows administrator")
    with pytest.raises(ToolError, match=outer):
        read_file(str(root / "link.txt"))


def test_read_file_restricted(tmp_path, monkeypatch):
    """Over HTTP without ENTS_MCP_FILES_DIR no files are read, with it - only from the directory"""
    monkeypatch.setattr(inputs, "_files_restricted", False)
    inputs.restrict_files()
    path = tmp_path / "text.txt"
    path.write_text(TEXT, encoding="utf-8")
    with pytest.raises(ToolError, match=r"^Reference: the server runs over HTTP .* not set"):
        read_file(str(path), "Reference")
    monkeypatch.setenv("ENTS_MCP_FILES_DIR", str(tmp_path))
    assert read_file(str(path)) == TEXT


def test_read_file_relative():
    with pytest.raises(ToolError, match=r"^Reference: the path text\.txt is relative"):
        read_file("text.txt", "Reference")


def test_read_source(tmp_path):
    path = tmp_path / "text.txt"
    path.write_bytes("Café\r\n".encode())
    assert read_source("", str(path)) == "Café\n"
    assert read_source(TEXT, None) == TEXT


@pytest.mark.parametrize(
    ("text", "path", "message"),
    [
        (TEXT, "/tmp/text.txt", r"^Text: give either the text or the path to a file, not both$"),
        ("", None, r"^Text is not given: pass a text or a path to a file$"),
    ],
    ids=["both", "none"],
)
def test_read_source_errors(text, path, message):
    with pytest.raises(ToolError, match=message):
        read_source(text, path)
