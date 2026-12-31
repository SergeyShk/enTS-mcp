import re

import ents
import pytest
from fastmcp.exceptions import ToolError

from ents_mcp.analysis import NO_WORDS_WARNING, UNDEFINED_PREFIX, Analysis, Options
from ents_mcp.groups import GROUPS
from ents_mcp.tools import analyze_text

TEXT = "The dog eats meat. The girl plays in the park."
PROSE = "ents://datasets/english_literature?genre=prose"
POETRY = "ents://datasets/eighteenth_century_poetry"


def test_analyze_text():
    analysis = Analysis(TEXT)
    basic, _ = GROUPS["basic"](analysis)
    readability, readability_warnings = GROUPS["readability"](analysis)
    assert analyze_text(TEXT) == {
        "basic": basic,
        "readability": readability,
        "warnings": readability_warnings,
    }


def test_analyze_text_options():
    result = analyze_text(
        TEXT,
        groups=("diversity", "basic", "basic", "readability", "cohesion"),
        distributions=True,
        reader_grade=10,
        norms_genre="informational",
        blank_lines=True,
    )
    options = Options(
        distributions=True, reader_grade=10, norms_genre="informational", blank_lines=True
    )
    assert list(result) == ["diversity", "basic", "readability", "cohesion", "warnings"]
    for group in ("basic", "readability", "cohesion"):
        assert result[group] == GROUPS[group](Analysis(TEXT, options))[0]
    assert "level_consensus_grade" in result["readability"]


@pytest.fixture
def stats_sources(monkeypatch):
    """What the groups morph and style pass to the classes of enTS"""
    sources = []
    for name in ("MorphStats", "StyleStats"):
        stats = getattr(ents, name)
        monkeypatch.setattr(
            ents, name, lambda source, stats=stats: sources.append(source) or stats(source)
        )
    return sources


def test_analyze_text_parsed_once(seeds, stats_sources):
    """The groups morph and style read the parsed document only if another group needs the parse"""
    groups = ("morph", "style", "cohesion", "syntax")
    apart = {group: GROUPS[group](Analysis(seeds))[0] for group in groups}
    assert stats_sources == [seeds, seeds]
    stats_sources.clear()
    result = analyze_text(seeds, groups=groups)
    assert {group: result[group] for group in groups} == apart
    morph, style = stats_sources
    assert morph is style
    assert not isinstance(morph, str)
    stats_sources.clear()
    analyze_text(seeds, groups=("morph", "style"))
    assert stats_sources == [seeds, seeds]


def test_per_text_parsed_once(literature, stats_sources):
    names = ("morph.p_infinitive", "syntax.tree_depth")
    analyze_text(path=PROSE, per_text=names)
    assert stats_sources
    assert not any(isinstance(source, str) for source in stats_sources)


def test_analyze_text_warnings():
    warnings = analyze_text("123 456 7.89 2024", groups=("basic", "diversity"))["warnings"]
    assert warnings[0].startswith("The text has no letters")
    assert warnings[1].startswith("Words in the text: 4, fewer than 50")


def test_analyze_text_markup():
    text = f"{TEXT}\n\n```\nfor item in items:\n    print(item.name)\n```"
    (warning,) = analyze_text(text, groups=("basic",))["warnings"]
    assert warning.startswith("Code, HTML tags, links and rows of tables take ")


def test_analyze_text_repeated_warnings():
    """Two groups say once that the sentences have no end"""
    warnings = analyze_text("cat dog " * 101, groups=("style", "readability"))["warnings"]
    assert sum(item.startswith("The sentences have more than") for item in warnings) == 1


def test_analyze_text_errors(monkeypatch):
    with pytest.raises(ToolError, match=r"^The data source has no words$"):
        analyze_text("...")
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "10")
    with pytest.raises(ToolError, match="limit: 10"):
        analyze_text(TEXT)


def test_analyze_text_descriptions():
    groups = tuple(GROUPS)
    result = analyze_text(TEXT, groups=groups, descriptions=False)
    full = analyze_text(TEXT, groups=groups)
    for group in groups:
        assert all("description" not in item for item in result[group].values())
        assert {
            name: item | {"description": full[group][name]["description"]}
            for name, item in result[group].items()
        } == full[group]


def test_analyze_text_path(tmp_path):
    path = tmp_path / "text.txt"
    path.write_text(TEXT, encoding="utf-8")
    assert analyze_text(path=str(path)) == analyze_text(TEXT)


def test_analyze_text_no_letters():
    warnings = analyze_text("123 456 7.89 2024", groups=("basic", "readability"))["warnings"]
    assert warnings[0].startswith("The text has no letters")
    assert NO_WORDS_WARNING.format(group="readability") in warnings


def test_per_text(literature):
    """per_text: a row for every text of a query link and a summary over the corpus"""
    result = analyze_text(
        path=PROSE, per_text=("basic.n_words", "readability.consensus_grade", "basic.n_words")
    )
    table = result["per_text"]
    assert table["stats"] == ["basic.n_words", "readability.consensus_grade"]
    assert [(row["title"], row["basic.n_words"]) for row in table["rows"]] == [
        ("Text 1", 10),
        ("Text 2", 60),
        ("Text 3", 15),
        ("Text 4", 20),
    ]
    first = table["rows"][0]
    expected = analyze_text(path=first["path"])["readability"]["consensus_grade"]["value"]
    assert first["readability.consensus_grade"] == expected
    assert table["summary"]["basic.n_words"] == {"n": 4, "mean": 26.25, "min": 10, "max": 60}
    assert set(result) == {"per_text", "warnings"}


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"text": TEXT}, r"^per_text is computed by a link to a dataset in path"),
        ({"path": "/texts/1.txt"}, r"^per_text is computed by a link to a dataset"),
        ({"path": PROSE, "names": ("n_words",)}, r"is not «group.key»; the groups: basic,"),
        (
            {"path": PROSE, "names": ("basic.n_word",)},
            r"^No text has the statistic basic.n_word; the group basic gave: n_sents, n_words,",
        ),
        (
            {"path": PROSE, "names": ("basic.c_letters",)},
            r"^No text has the statistic basic.c_letters; .*; the distributions are given with "
            r"distributions=true$",
        ),
        (
            {"path": PROSE, "names": ("readability.level_mtld",), "reader_grade": 7},
            r"^No text has the statistic readability.level_mtld; .*, reading_time; enTS has no norms "
            r"of the stage middle school, .* are not computed \(texts: 4\); norms_genre is not set",
        ),
        (
            {"path": PROSE, "names": ("readability.level_consensus_grade",)},
            r"^No text has the statistic readability.level_consensus_grade; .* Set reader_grade, "
            r"the grade the text is for \(texts: 4\)",
        ),
    ],
)
def test_per_text_errors(literature, arguments, message):
    names = arguments.pop("names", ("basic.n_words",))
    with pytest.raises(ToolError, match=message):
        analyze_text(**arguments, per_text=names)


def test_per_text_links(literature):
    """The table comes both from a query link without filters and from a link to one record"""
    names = ("basic.n_words",)
    link = "ents://datasets/english_literature"
    assert len(analyze_text(path=link, per_text=names)["per_text"]["rows"]) == 6
    (row,) = analyze_text(path=f"{link}/0", per_text=names)["per_text"]["rows"]
    assert row["path"] == f"{link}/0"


def test_per_text_partial_key(literature, monkeypatch):
    """A statistic the group gives not for every text is null for the others, not an error"""

    def group(analysis):
        stats = {"n_words": {"value": len(analysis.text)}}
        if analysis.text.count("cat") > 2:
            stats["extra"] = {"value": 1}
        return stats, []

    monkeypatch.setitem(GROUPS, "basic", group)
    table = analyze_text(path=PROSE, per_text=("basic.extra",))["per_text"]
    assert [row["basic.extra"] for row in table["rows"]] == [None, 1, 1, 1]
    assert table["summary"]["basic.extra"] == {"n": 3, "mean": 1, "min": 1, "max": 1}


def test_per_text_warnings(literature):
    """The warnings of the texts are merged by template, of the undefined statistics only the requested ones"""
    warnings = analyze_text(path=PROSE, per_text=("diversity.ttr",))["warnings"]
    assert all(re.search(r" \(texts: \d\)$", warning) for warning in warnings)
    assert any(
        re.search(r"^Words in the text: 10-20, fewer than 50: .* \(texts: 3\)$", warning)
        for warning in warnings
    )
    assert not any(warning.startswith(UNDEFINED_PREFIX) for warning in warnings)


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("readability.consensus_grade", ["Sentences in the text: 2-12"]),
        (
            "readability.level_mtld",
            ["The stage of the norms, ", "Words in the text without numbers: 10-60"],
        ),
        ("readability.reading_time", []),
        ("lexical.mean_ipm", ["The frequency dictionary of Google Books Ngram is not downloaded"]),
        ("lexical.lexical_density", []),
        ("style.spam", ["Words in the text: 10-60, fewer than 200"]),
        ("style.mean_sentence_len", []),
        ("diversity.hdd", ["Undefined on this text: hdd - ", "Words in the text: 10-20"]),
    ],
)
def test_per_text_other_warnings(literature, name, shown):
    """The warnings about the statistics that are not in the table are left out"""
    warnings = analyze_text(path=PROSE, per_text=(name,))["warnings"]
    assert all(any(item.startswith(start) for item in warnings) for start in shown)
    assert bool(warnings) is bool(shown)


def test_per_text_dictionary_names(literature):
    """The warning about the dictionary names only the statistics of the table"""
    (warning,) = analyze_text(path=PROSE, per_text=("lexical.mean_ipm",))["warnings"]
    assert "not downloaded: the metrics mean_ipm are not computed" in warning


def test_per_text_language(literature):
    """A text that is not in English is counted in the warnings"""
    path = literature / "prose" / "austen" / "1.txt"
    path.write_text("El perro ladra mientras los pájaros vuelan sobre la casa", encoding="utf-8")
    (warning,) = analyze_text(path=PROSE, per_text=("basic.n_words",))["warnings"]
    assert warning.startswith("Word forms of the English dictionary - only ")
    assert warning.endswith(" (texts: 1)")


def test_per_text_markup(literature):
    """The markup of a text is counted in the warnings"""
    path = literature / "prose" / "austen" / "1.txt"
    path.write_text("The dog eats. <b>The cat</b> sleeps.", encoding="utf-8")
    (warning,) = analyze_text(path=PROSE, per_text=("basic.n_words",))["warnings"]
    assert warning.startswith("Code, HTML tags, links and rows of tables take ")
    assert warning.endswith(" (texts: 1)")


def test_per_text_dicts(poetry):
    """The summary of a dictionary statistic is the frequencies summed over the texts, of a string - the counts"""
    table = analyze_text(
        path=POETRY, per_text=("morph.pos", "verse.rhyme_schemes", "verse.meter")
    )["per_text"]
    totals = table["summary"]["morph.pos"]["totals"]
    assert totals["Noun"] == sum(row["morph.pos"].get("Noun", 0) for row in table["rows"])
    assert table["summary"]["verse.rhyme_schemes"]["totals"]["AABB"] == 2
    assert table["summary"]["verse.meter"] == {
        "n": 3,
        "counts": {"iambic": 1, "trochaic": 1, "anapestic": 1},
    }


def test_per_text_budget(poetry, monkeypatch):
    """The rows are limited in size, and the summary still covers all the texts"""
    monkeypatch.setattr("ents_mcp.tools.RESPONSE_BUDGET", 200)
    result = analyze_text(path=POETRY, per_text=("morph.pos",))
    table = result["per_text"]
    assert 1 <= len(table["rows"]) < 3
    assert table["summary"]["morph.pos"]["n"] == 3
    assert result["warnings"][0] == (
        f"Rows: {len(table['rows'])} of 3 are shown: the response is limited to 200 characters "
        "of rows, and the summary covers all the texts; narrow the query or pass fewer "
        "statistics to see more rows"
    )
