import json
from itertools import chain
from typing import get_args

import pytest
from anyts.constants import (
    COLLOCATION_MEASURES as CORE_COLLOCATION_MEASURES,
    DISPERSION_STATS_DESC,
)
from ents.corpus import collocations as ents_collocations, dispersion as ents_dispersion
from fastmcp.exceptions import ToolError

from ents_mcp.analysis import clean
from ents_mcp.corpus import (
    COLLOCATION_MEASURES,
    DISPERSION_FIELDS,
    CollocationMeasure,
    collocations,
    dispersion,
    kwic,
    one_word,
    sentence_words,
)

TEXT = "The cat sleeps. The cats play in the garden, and the cat watches the cats. The dog sleeps."
LANGUAGE_WARNING = "Word forms of the English dictionary - only "


def test_kwic():
    result = kwic("cat", TEXT, window=2)
    assert result == {
        "n_matches": 2,
        "matches": [
            {"left": "The", "keyword": "cat", "right": "sleeps. The"},
            {"left": "and the", "keyword": "cat", "right": "watches the"},
        ],
        "warnings": [],
    }
    assert kwic("cat", TEXT, by_lemma=True)["n_matches"] == 4


def test_kwic_contractions():
    """A contraction is one word, found by the lemma of any of its words"""
    text = "Don't touch it, it's hot. Do not touch it."
    assert kwic("do", text)["n_matches"] == 1
    for keyword in ("not", "do"):
        lines = kwic(keyword, text, by_lemma=True)["matches"]
        assert [line["keyword"].lower() for line in lines] == ["don't", keyword]


def test_kwic_limit():
    result = kwic("cat", TEXT, by_lemma=True, limit=3)
    assert len(result["matches"]) == 3
    assert result["warnings"] == [
        "Occurrences: 4, the first 3 are shown; the parameter limit gives more lines"
    ]


def test_kwic_max_limit(monkeypatch):
    monkeypatch.setattr("ents_mcp.corpus.KWIC_LIMIT", 3)
    result = kwic("cat", TEXT, by_lemma=True, limit=3)
    assert result["warnings"] == [
        "Occurrences: 4, the first 3 are shown; no more than 3 lines are shown per call"
    ]


def test_kwic_budget(monkeypatch):
    """The size of the response is limited: fewer lines than limit, and the warning advises a smaller window"""
    monkeypatch.setattr("ents_mcp.corpus.RESPONSE_BUDGET", 40)
    result = kwic("cat", TEXT, by_lemma=True, window=3)
    assert 1 <= len(result["matches"]) < 4
    assert result["warnings"] == [
        f"Occurrences: 4, the first {len(result['matches'])} are shown: the response is limited "
        "to 40 characters of lines; decrease window to see more lines"
    ]


def test_kwic_budget_json(monkeypatch):
    """The budget counts the lines as JSON, with the keys and the quotes"""
    lines = kwic("cat", TEXT, by_lemma=True, window=3)["matches"]
    sizes = [len(json.dumps(line, ensure_ascii=False)) for line in lines]
    monkeypatch.setattr("ents_mcp.corpus.RESPONSE_BUDGET", sizes[0] + sizes[1])
    assert kwic("cat", TEXT, by_lemma=True, window=3)["matches"] == lines[:2]


def test_kwic_not_found():
    """Without occurrences of the word form the warning points to the search by lemma"""
    assert kwic("watched", TEXT)["warnings"] == [
        "No occurrences. The search went by the word form: by_lemma finds the other forms of "
        "the word"
    ]
    assert kwic("horse", TEXT, by_lemma=True)["warnings"] == []


def test_kwic_errors():
    with pytest.raises(ToolError):
        kwic("...", TEXT)


def test_sentence_words():
    """With lemmas a contraction is its words, a possessive - its noun; without them both are one word"""
    text = "He leaves the leaves. They can’t find the dogs' bone, it's Mary's!"
    assert sentence_words(text, lemmatize=True) == [
        ("he", "leave", "the", "leaf"),
        ("they", "can", "not", "find", "the", "dog", "bone", "it", "be", "mary"),
    ]
    assert sentence_words(text, lemmatize=False)[1] == (
        "they",
        "can't",
        "find",
        "the",
        "dogs'",
        "bone",
        "it's",
        "mary's",
    )


def test_sentence_words_abbreviations():
    """An abbreviation is one word with the period and without it, which the end of a sentence splits off"""
    text = "He met Mr. Brown in the U.S. Army. She left the U.S."
    for lemmatize in (True, False):
        words = list(chain(*sentence_words(text, lemmatize)))
        assert words.count("u.s") == 2
        assert "mr" in words


def test_collocations(seeds):
    result = collocations(seeds, top_n=5)
    expected = ents_collocations(list(chain(*sentence_words(seeds, lemmatize=True))), top_n=5)
    assert result["n_words"] == 267
    assert [
        (pair["left"], pair["right"], pair["freq_pair"], pair["score"])
        for pair in result["collocations"]
    ] == [(pair.left, pair.right, pair.freq_pair, clean(pair.score)) for pair in expected]
    assert result["measure"].startswith("logdice: logDice (Rychlý 2008)")
    assert "always stands side by side gets 11.7," in result["measure"]
    assert result["warnings"] == []


def test_collocations_node(seeds):
    """The node goes to its lemma, as the words of the text"""
    result = collocations(seeds, node="Seeds", min_freq=1, top_n=3)
    assert result["collocations"]
    assert all("seed" in (pair["left"], pair["right"]) for pair in result["collocations"])
    assert collocations(seeds, node="Seeds", lemmatize=False, min_freq=1)["collocations"]
    with pytest.raises(
        ToolError, match=r"^One word is needed, got 'a seed': it is read as a, seed$"
    ):
        collocations(seeds, node="a seed")


def test_collocations_side(seeds):
    """side keeps the words on one side of node; without node it is an error of enTS"""
    left = collocations(seeds, node="seed", side="left", min_freq=1)["collocations"]
    right = collocations(seeds, node="seed", side="right", min_freq=1)["collocations"]
    assert left and right
    assert all(pair["right"] == "seed" for pair in left)
    assert all(pair["left"] == "seed" for pair in right)
    with pytest.raises(ToolError, match=r"^A side needs a node$"):
        collocations(seeds, side="left")


def test_collocations_measures():
    assert list(get_args(CollocationMeasure)) == list(COLLOCATION_MEASURES)
    assert set(COLLOCATION_MEASURES) == set(CORE_COLLOCATION_MEASURES)
    result = collocations(TEXT, window=1, measure="mi", min_freq=1)
    assert result["measure"].startswith("mi: mutual information MI")


def test_collocations_window_scales():
    """The scales of the Dice measures depend on the window: the frequency of a pair is divided by window"""
    assert "always stands side by side gets 0.2," in collocations(TEXT, measure="dice")["measure"]
    assert "gets 1," in collocations(TEXT, window=1, measure="min_sensitivity")["measure"]


def test_collocations_absent_node(seeds):
    assert collocations(seeds, node="dog", min_freq=1)["warnings"] == [
        "The word is not in the text: dog"
    ]
    assert collocations(seeds, node="Dogs", min_freq=1)["warnings"] == [
        "The word is not in the text: Dogs (dog)"
    ]


def test_collocations_not_found():
    result = collocations(TEXT, min_freq=10)
    assert result["collocations"] == []
    assert result["warnings"] == [
        "No pairs occur together 10 times or more at a distance of up to 5 words: decrease "
        "min_freq or increase window"
    ]


def test_dispersion(seeds):
    result = dispersion(seeds, words=["Seeds", "seed", "the", "dog"], parts=5)
    sequence = list(chain(*sentence_words(seeds, lemmatize=True)))
    assert result["n_words"] == len(sequence)
    assert [item["word"] for item in result["words"]] == ["seed", "the", "dog"]
    expected = ents_dispersion(sequence, parts=5, word="the")[0]
    assert result["words"][1] == {"word": "the", "freq": expected.freq} | {
        field: clean(getattr(expected, field)) for field in DISPERSION_FIELDS
    }
    assert result["words"][2]["freq"] == 0
    assert result["words"][2]["dp"] is None
    assert result["warnings"] == [
        "The words are not in the text: dog",
        "The frequency of the words is below the number of parts (5): seed. Such a word "
        "cannot get into every part, and the measures of dispersion show concentration even "
        "with the most even spread; for them decrease parts",
    ]


def test_dispersion_frequent(seeds):
    """A word at least as frequent as the number of parts gets no warning"""
    freq = dispersion(seeds, words=["the"])["words"][0]["freq"]
    assert dispersion(seeds, words=["the"], parts=freq)["warnings"] == []


def test_dispersion_top(seeds):
    result = dispersion(seeds, top_n=3)
    assert [item["word"] for item in result["words"]] == ["the", "a", "she"]
    assert set(DISPERSION_FIELDS) == set(DISPERSION_STATS_DESC)


def test_dispersion_errors():
    with pytest.raises(ToolError, match=r"^There must be at least two parts"):
        dispersion("The cat", parts=5)


def test_query_lemma_of_form():
    """A word of the query goes by the lemma its form has most often in the text"""
    leaves = (
        "The leaves fell. Dry leaves lay on the ground. He leaves. They leave us, we leave them."
    )
    assert dispersion(leaves, words=["leaves"], parts=2)["words"][0]["word"] == "leaf"
    leave = "He leaves home. She leaves too, and it leaves us. Dry leaves lay here."
    pairs = collocations(leave, node="leaves", min_freq=1)["collocations"]
    assert pairs
    assert all("leave" in (pair["left"], pair["right"]) for pair in pairs)
    # One thought that is a noun does not take the word from the three that are verbs
    thought = "He thought of her. She thought it over, and they thought too. A thought came."
    found = dispersion(thought, words=["thought"], parts=2)["words"][0]
    assert (found["word"], found["freq"]) == ("think", 3)


def test_query_lemma_of_analyses():
    """A form that is not in the text goes by the lemma of its analyses that is most frequent there"""
    for text, lemma in (
        ("A leaf fell. The leaf is dry. I leave.", "leaf"),
        ("A leaf fell. They leave us, and we leave them.", "leave"),
    ):
        assert dispersion(text, words=["leaves"], parts=2)["words"][0]["word"] == lemma
    result = dispersion(TEXT, words=["mice"], parts=2)
    assert result["words"][0]["word"] == "mouse"
    assert result["warnings"] == ["The words are not in the text: mouse"]


def test_query_name():
    """A name of the query is the name of the text, not the lemma of another word (Woods - wood)"""
    text = "Mr. Woods came home. Then Mr. Woods walked in the wood."
    for word in ("Woods", "woods"):
        found = dispersion(text, words=[word], parts=2)["words"][0]
        assert (found["word"], found["freq"]) == ("woods", 2)


@pytest.mark.parametrize(
    ("text", "query", "word", "freq"),
    [
        ("The US helped us. They saw us in the US. The US won.", "us", "we", 2),
        ("The US helped us. They saw us, and we saw the US.", "US", "us", 2),
        ("The US won. They live in the US.", "us", "we", 0),
        ("They saw us. We saw them.", "US", "us", 0),
        ("NASA flew. A ship of NASA.", "nasa", "nasa", 2),
        ("He hid the box. She hid too.", "hid", "hide", 2),
        ("The top is red. The tops are green, and the tops are flat.", "tops", "top", 3),
        ("The cats saw me. I saw the cats.", "CATS", "cat", 2),
        ("The cats saw me. I saw the cats.", "i", "i", 2),
    ],
)
def test_query_acronym(text, query, word, freq):
    """The pronoun us of the query is not the US, and the US is not the pronoun"""
    found = dispersion(text, words=[query], parts=2)["words"][0]
    assert (found["word"], found["freq"]) == (word, freq)


def test_one_word():
    assert one_word("Cats", lemmatize=True) == "cat"
    assert one_word("Cats", lemmatize=False) == "cats"
    assert one_word("dog's", lemmatize=True) == "dog"
    assert one_word("Don’t", lemmatize=False) == "don't"
    with pytest.raises(ToolError, match=r"^One word is needed, got '...'$"):
        one_word("...", lemmatize=True)
    with pytest.raises(
        ToolError, match=r"""^One word is needed, got "don't": it is read as do, not$"""
    ):
        one_word("don't", lemmatize=True)


def test_kwic_query_texts(literature):
    """The texts of a query link are searched apart: a line names its text"""
    result = kwic("birds", path="ents://datasets/english_literature?author=austen", window=3)
    assert result["n_matches"] == 2 + 12
    first, second, third = result["matches"][:3]
    assert (first["title"], second["title"], third["title"]) == ("Text 1", "Text 1", "Text 2")
    assert first["path"] == "ents://datasets/english_literature/0"
    assert second["right"] == ""
    assert third["left"] == "cat watched the"
    assert "path" not in kwic("cat", TEXT)["matches"][0]
    line = kwic("birds", path="ents://datasets/english_literature/0")["matches"][0]
    assert "path" not in line


def test_dispersion_query_texts(literature):
    """The parts of the dispersion of a query link are its texts"""
    result = dispersion(
        path="ents://datasets/english_literature?genre=prose", words=["cat", "dog"], parts=5
    )
    assert result["n_parts"] == 4
    assert result["words"][0]["freq"] == 2 + 12 + 3 + 4
    assert result["words"][0]["dp"] == 0
    assert result["warnings"] == ["The words are not in the text: dog"]
    assert dispersion(TEXT, parts=2)["n_parts"] == 2


def test_dispersion_query_rare(literature):
    """The parts of a query link are given by its texts: the warning does not advise fewer parts"""
    (warning,) = dispersion(path="ents://datasets/english_literature", words=["tyger"])["warnings"]
    assert warning.startswith("The frequency of the words is below the number of parts (6): tyger")
    assert warning.endswith("even with the most even spread")


def test_language_warnings():
    for tool in (kwic, collocations, dispersion):
        arguments = {"keyword": "perro"} if tool is kwic else {}
        result = tool(text="El perro ladra mientras los pájaros vuelan sobre la casa", **arguments)
        assert result["warnings"][0].startswith(LANGUAGE_WARNING)


def test_words_typeset():
    """The ligatures, soft hyphens and decomposed letters of a PDF are those of a plain text"""
    plain = "The first office of the committee is a café."
    typeset = "The ﬁrst oﬃce of the com\u00admittee is a cafe\u0301."
    for lemmatize in (True, False):
        assert sentence_words(typeset, lemmatize) == sentence_words(plain, lemmatize)


def test_lemma_warnings():
    """The occurrences of a form with another lemma are left out, and the response says how many"""
    text = "He leaves the house. She leaves the town. The leaves of the trees fall."
    expected = (
        "leaves: 2 of the 3 occurrences of the form have the lemma leave and are counted, the "
        "others are read as leaf (1); lemmatize=false counts the form"
    )
    assert expected in dispersion(text, words=["leaves"])["warnings"]
    assert expected in collocations(text, node="leaves", min_freq=1)["warnings"]
    for result in (
        dispersion(text, words=["leaves"], lemmatize=False),
        collocations(text, node="leaves", min_freq=1, lemmatize=False),
        dispersion(text, words=["house", "sea"]),
    ):
        assert not any("occurrences of the form" in item for item in result["warnings"])


@pytest.mark.parametrize("window", [1, 5])
def test_collocations_chance(seeds, window):
    """The pairs below the critical value of G², divided by the window as the frequency of a pair"""
    result = collocations(seeds, measure="log_likelihood", window=window, top_n=200)
    critical = 3.84 / window
    chance = sum(abs(item["score"]) < critical for item in result["collocations"])
    assert 0 < chance < len(result["collocations"])
    assert result["warnings"][-1].endswith(
        f"{critical:.3g}): {chance} of {len(result['collocations'])}"
    )
    assert f"window of {window}: {critical:.3g} - p < 0.05, " in result["measure"]
    strong = collocations(seeds, measure="log_likelihood", window=window, top_n=1)
    assert strong["warnings"] == []
