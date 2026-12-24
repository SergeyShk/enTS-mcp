from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def seeds():
    """A short story in English written for the tests: 266 words, 34 sentences, three paragraphs"""
    return (Path(__file__).parent / "data" / "seeds.txt").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    """Data directory of the test instead of the user one: it holds no data until it is written"""
    path = tmp_path / "data"
    monkeypatch.setenv("ENTS_DATA_DIR", str(path))
    return path
