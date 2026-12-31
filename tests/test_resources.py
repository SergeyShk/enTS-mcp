import re
from math import inf, nextafter

import pytest
from ents import ReadabilityStats, StyleStats, SyntaxStats
from ents.constants import LEVEL_NORMS

from ents_mcp.data import download_hint
from ents_mcp.groups.readability import NORMS_GENRES
from ents_mcp.resources import data_status, readability_scales, scale_table, style_norms
from ents_mcp.settings import DEFAULT_DATA_DIR


def test_readability_scales():
    text = readability_scales()
    levels = ReadabilityStats.grade_age_levels
    _, last, stage, age = levels[0]
    assert f"| up to {last} | {stage} | {age} |" in text
    for first, last, stage, age in levels[1:]:
        assert f"| {first}-{last} | {stage} | {age} |" in text
    assert "rounded half up (6.5 - to 7)" in text
    assert "| over 16 | graduate school | over 22 years |" in text
    for scale in ReadabilityStats.level_scales.values():
        for _, label in scale:
            assert f" | {label} |" in text
    assert "| [90, ∞) | 5th grade |" in text
    assert "| (-∞, 10) | professional |" in text
    assert "| [60, 70) | 8.5 |" in text
    assert "| (-∞, 30) | 13 |" in text
    assert "| [9, 10) | grades 13-15, college |" in text
    assert "| [7.2, ∞) | college and above |" in text


def test_level_norms():
    """The norms of a genre are in its section, a row for every stage with norms"""
    text = readability_scales()
    _, *sections = re.split(r"^### ", text, flags=re.MULTILINE)
    assert [section.splitlines()[0] for section in sections] == [
        f"{genre}: {title}" for genre, title in NORMS_GENRES.items()
    ]
    for genre, section in zip(NORMS_GENRES, sections, strict=True):
        rows = [line for line in section.splitlines() if line.startswith("| ")]
        assert len(rows) == 1 + len(LEVEL_NORMS[genre])
    assert "Letters per word (level_letters_per_word)" in text
    assert (
        "| middle school, grades 6-8 | 16.9-19.8 | 4.28-4.91 | 0.089-0.153 | 57-94 | 8.8-11.5 |"
        in sections[1]
    )


def test_style_norms():
    """The bands «more than X» are read without X"""
    text = style_norms()
    for group, stats in (("style", StyleStats), ("syntax", SyntaxStats)):
        for name in stats.level_scales:
            assert f"## {name} (group {group}): {stats.stats_desc[name]}\n" in text
    assert text.count("| (-∞, 20] | plain English |") == 1
    assert "| (20, ∞) | longer than plain English advises |" in text
    assert "| (0.2, ∞) | more than plain English advises |" in text
    assert "| (-∞, 0.2] | plain English |" in text


def test_scale_table():
    """A bound of a band is included in the band that starts at it, the number next to it - in the one below"""
    bands = [(nextafter(30, inf), "high"), (15, "over"), (nextafter(5, inf), "norm"), (0, "low")]
    assert scale_table("Norm", bands).splitlines()[2:] == [
        "| (30, ∞) | high |",
        "| [15, 30] | over |",
        "| (5, 15) | norm |",
        "| (-∞, 5] | low |",
    ]


def test_data_status(data_dir):
    text = data_status()
    assert f"Data directory: {data_dir}" in text
    assert "| lexical, keyness | not downloaded |" in text
    assert "The command ents-mcp download (uvx ents-mcp download when" in text
    assert "ents://datasets" in text


def test_download_hint(data_dir, monkeypatch):
    """A data directory of the variable ENTS_DATA_DIR is named with the variable: a terminal without it downloads elsewhere"""
    assert download_hint("it", "one_stop_english") == (
        "The command ents-mcp download one_stop_english (uvx ents-mcp download one_stop_english "
        f"when the server runs through uvx) downloads it to the directory {data_dir}; run it with "
        f"the variable ENTS_DATA_DIR={data_dir}, as the server runs, otherwise it downloads to "
        f"{DEFAULT_DATA_DIR}"
    )
    monkeypatch.delenv("ENTS_DATA_DIR")
    assert download_hint("the dictionaries") == (
        "The command ents-mcp download (uvx ents-mcp download when the server runs through uvx) "
        f"downloads the dictionaries to the directory {DEFAULT_DATA_DIR}"
    )


def test_data_status_downloaded(dicts):
    assert "| lexical, keyness | downloaded |" in data_status()
    assert "ents-mcp download" not in data_status()


def test_data_status_damaged(damaged_dict, data_dir):
    text = data_status()
    assert "| lexical, keyness | damaged |" in text
    assert "The command ents-mcp download --force (uvx ents-mcp download --force when" in text
    assert f"ENTS_DATA_DIR={data_dir}" in text


@pytest.mark.parametrize("resource", [readability_scales, style_norms, data_status])
def test_markdown(resource):
    assert resource().startswith("# ")
    assert resource().endswith("\n")
