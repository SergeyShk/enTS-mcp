import re
from typing import get_args

from ents import BasicStats, ReadabilityStats
from ents.constants import LEVEL_NORMS, LEVEL_NORMS_DESC
from ents.readability_stats import level_features

from ents_mcp.analysis import NO_WORDS_WARNING, Analysis, NormsGenre, Options, clean
from ents_mcp.groups.basic import basic_group
from ents_mcp.groups.readability import (
    CONSENSUS_BIAS,
    NORMS_GENRES,
    READABILITY_STATS,
    readability_group,
)

PROVERB = "There are three kinds of lies: lies, damned lies, and statistics"
COLLEGE = (
    "Notwithstanding considerable methodological heterogeneity, contemporary investigations "
    "consistently demonstrate substantial correlations between socioeconomic circumstances and "
    "educational attainment across industrialized societies."
)


def norms(stats):
    return {name: item for name, item in stats.items() if name.startswith("level_")}


def test_readability_group():
    stats, _ = readability_group(Analysis(PROVERB))
    rs = ReadabilityStats(PROVERB)
    metrics = {name: item for name, item in stats.items() if name not in norms(stats)}
    assert list(metrics) == list(READABILITY_STATS)
    assert set(READABILITY_STATS) == set(ReadabilityStats.stats_desc)
    assert {name: item["value"] for name, item in metrics.items()} == {
        name: clean(value) for name, value in rs.get_stats().items()
    }
    for name, item in metrics.items():
        assert item.get("interpretation") == rs.describe(name)
    assert stats["consensus_grade"]["interpretation"] == "middle school, grades 6-8 (11-14 years)"
    assert stats["flesch_reading_ease"]["interpretation"] == "5th grade"
    assert stats["dale_chall"]["interpretation"] == "grades 9-10"
    assert "interpretation" not in stats["spache"]
    assert "interpretation" not in stats["reading_time"]


def test_readability_thresholds():
    """The descriptions name the thresholds the values were computed with"""
    stats, _ = readability_group(Analysis(PROVERB))
    rs = ReadabilityStats(PROVERB)
    smog = f"words of {rs.smog_complex_syl_factor} or more syllables per sentence"
    assert smog in stats["smog_index"]["description"]
    fog = f"share of words of {rs.bs.complex_syl_factor} or more syllables"
    assert fog in stats["gunning_fog_index"]["description"]
    assert f"{rs.lix_long_word_letter_factor} or more letters" in stats["rix"]["description"]
    assert f"at {rs.reading_speed} words per minute" in stats["reading_time"]["description"]
    assert all("{" not in item["description"] for item in stats.values())


def test_consensus_formulas():
    """The description of the consensus grade names the grade formulas of enTS"""
    names = {
        "flesch_kincaid_grade": "Flesch-Kincaid",
        "coleman_liau_index": "Coleman-Liau",
        "automated_readability_index": "ARI",
        "smog_index": "SMOG",
        "gunning_fog_index": "Gunning fog",
        "linsear_write": "Linsear Write",
    }
    assert set(names) == set(ReadabilityStats.grade_stats)
    assert f"({', '.join(names.values())})" in READABILITY_STATS["consensus_grade"]


def test_readability_numbers():
    """Numbers are not words of the formulas, as in ReadabilityStats of enTS, while basic counts them"""
    text = "In 2026 the 3 classes read 1250 pages. It is a lot."
    analysis = Analysis(text)
    stats, _ = readability_group(analysis)
    grade = stats["flesch_kincaid_grade"]["value"]
    assert grade == clean(ReadabilityStats(text).flesch_kincaid_grade)
    assert grade != clean(ReadabilityStats(BasicStats(text)).flesch_kincaid_grade)
    assert basic_group(analysis)[0]["n_words"]["value"] == BasicStats(text).n_words


def test_readability_numbers_only():
    """Numbers are not words for the formulas: the group is empty, the call does not fail"""
    expected = ({}, [NO_WORDS_WARNING.format(group="readability")])
    assert readability_group(Analysis("123 456 7.89 2024")) == expected


def test_readability_warnings(seeds):
    options = Options(reader_grade=4, norms_genre="fiction")
    words, sentences = readability_group(Analysis(PROVERB, options))[1]
    assert words.startswith("Words in the text without numbers: 11, fewer than 100. The norms")
    assert sentences.startswith("Sentences in the text: 1, fewer than 30. The readability")
    assert readability_group(Analysis(seeds, options))[1] == []


def test_no_punctuation(seeds):
    """A text without periods is one sentence: the values that rest on its length make no sense"""
    options = Options(reader_grade=4, norms_genre="fiction")
    text = " ".join(re.findall(r"\w+", seeds))
    stats, warnings = readability_group(Analysis(text, options))
    assert stats["consensus_grade"]["value"] > 50
    assert warnings[0].startswith("The sentences have more than 100 words on average: either")
    assert "forcast" not in warnings[0].names
    assert {"consensus_grade", "level_words_per_sent"} <= set(warnings[0].names)


def test_level_norms(seeds):
    """With the grade of the reader the features are read by the norms of its stage"""
    options = Options(reader_grade=4, norms_genre="fiction")
    stats, warnings = readability_group(Analysis(seeds, options))
    features = level_features(seeds)
    levels = norms(stats)
    assert list(levels) == [f"level_{name}" for name in LEVEL_NORMS_DESC]
    assert {name: item["value"] for name, item in levels.items()} == {
        f"level_{name}": clean(value) for name, value in features.items()
    }
    assert levels["level_words_per_sent"] == {
        "value": 7.824,
        "interpretation": "below the norm of the stage",
        "stage": "elementary school, grades 1-5 (6-11 years)",
        "genre": "fiction",
        "norm": [8.5, 15.0],
        "description": "Words per sentence against norm, the quartiles of the texts of the "
        "school stage in stage, of the genre in genre; numbers are not counted as words",
    }
    assert levels["level_mtld"]["interpretation"] == "within the norm of the stage"
    assert warnings == []


def test_level_norms_consensus_grade(seeds):
    """Without the grade of the reader the stage is that of the consensus grade, which is not read by it"""
    stats, (warning, _) = readability_group(Analysis(seeds))
    levels = norms(stats)
    assert list(levels) == [
        f"level_{name}" for name in LEVEL_NORMS_DESC if name != "consensus_grade"
    ]
    assert levels["level_mtld"]["stage"] == "elementary school, grades 1-5 (6-11 years)"
    assert warning == (
        "The stage of the norms, elementary school, grades 1-5 (6-11 years), is that of the "
        "consensus grade, which for the genre fiction runs above the grade of the readers in "
        "primary school and below it in high school: the stage of the readers may be another "
        "one. Set reader_grade, the grade the text is for"
    )


def test_level_norms_genre(seeds):
    options = Options(norms_genre="informational")
    stats, (warning,) = readability_group(Analysis(seeds, options))
    assert stats["level_words_per_sent"]["norm"] == [8.8, 14.2]
    assert "for the genre informational runs above the grade of the readers:" in warning
    options = Options(norms_genre="informational", reader_grade=7)
    stats, warnings = readability_group(Analysis(seeds, options))
    assert stats["level_words_per_sent"]["norm"] == [16.9, 19.8]
    assert warnings == []


def test_level_norms_no_genre(seeds):
    """Without the genre the norms are those of fiction, and the response says so"""
    stats, (warning,) = readability_group(Analysis(seeds, Options(reader_grade=4)))
    assert {item["genre"] for item in norms(stats).values()} == {"fiction"}
    assert warning == (
        "norms_genre is not set, and the genre of the norms is fiction (stories): for a text that "
        "informs and tells no story set informational"
    )


def test_level_norms_boundary(monkeypatch):
    """The reading is that of the value in the response, not of the digits it leaves out"""
    monkeypatch.setattr(
        "ents.readability_stats.level_features", lambda text: {"letters_per_word": 4.40002}
    )
    stats, _ = readability_group(Analysis(PROVERB, Options(reader_grade=10)))
    assert stats["level_letters_per_word"]["value"] == 4.4
    assert stats["level_letters_per_word"]["norm"] == [4.2, 4.4]
    assert stats["level_letters_per_word"]["interpretation"] == "within the norm of the stage"


def test_level_norms_missing(seeds):
    """The fiction of grades 6-8 has no norms in enTS, and above the school there are none at all"""
    options = Options(reader_grade=7, norms_genre="fiction")
    stats, (warning,) = readability_group(Analysis(seeds, options))
    assert norms(stats) == {}
    assert warning == (
        "enTS has no norms of the stage middle school, grades 6-8 (11-14 years) for the genre "
        "fiction (stories): the features level_* are not computed"
    )
    stats, (missing, stage, *others) = readability_group(Analysis(COLLEGE))
    assert stats["consensus_grade"]["value"] > 12.5
    assert norms(stats) == {}
    assert missing.startswith("enTS has no norms of the stage graduate school")
    assert "Set reader_grade" in stage
    assert not any("norms_genre is not set" in item for item in others)
    _, (_, genre) = readability_group(Analysis(seeds, Options(reader_grade=7)))
    assert genre.startswith("norms_genre is not set")


def test_level_norms_undefined():
    """MTLD of a text without repetitions is infinite: no value and no reading"""
    stats, warnings = readability_group(Analysis("Hello."))
    assert "Undefined on this text: level_mtld - every word of the text occurs once" in warnings
    assert stats["level_mtld"]["value"] is None
    assert "interpretation" not in stats["level_mtld"]


def test_norms_genres():
    assert (
        set(NORMS_GENRES) == set(CONSENSUS_BIAS) == set(LEVEL_NORMS) == set(get_args(NormsGenre))
    )
