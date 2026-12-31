import json
import sys
from itertools import chain
from typing import get_args, get_type_hints

import pytest
from ents.corpus import collocations as ents_collocations
from ents.datasets import EnglishLiterature, OneStopEnglish
from ents.datasets.english_literature import GENRES
from ents.datasets.one_stop_english import LEVELS
from fastmcp.exceptions import ToolError

from ents_mcp.compare import compare_texts, keyness
from ents_mcp.corpus import collocations, sentence_words
from ents_mcp.datasets import (
    DATASETS,
    FILTERS,
    VERSE_LINES,
    dataset_filters,
    datasets_status,
    find_texts,
    is_writable,
    record_text,
    split_parts,
    words_hint,
)
from ents_mcp.inputs import read_file, read_sources, restrict_files
from ents_mcp.tools import analyze_text
from tests.conftest import CAT, LITERATURE, SONNET

LITERATURE_LINK = "ents://datasets/english_literature"
POETRY_LINK = "ents://datasets/eighteenth_century_poetry"
ARTICLES_LINK = "ents://datasets/one_stop_english"
AUSTEN_QUERY = f"{LITERATURE_LINK}?author=austen"


def test_filter_values():
    """The values of the filters in the schema of the tool are those of enTS"""
    hints = get_type_hints(find_texts)
    for name, values in (("genre", GENRES), ("level", LEVELS)):
        literal, _ = get_args(hints[name])
        assert get_args(literal) == values
    assert all(genre in DATASETS["english_literature"][1] for genre in GENRES)


def test_find_texts(literature):
    """The filters of enTS select the records, the links lead to their texts, the text is not in the response"""
    result = find_texts("english_literature", author="austen", limit=1)
    assert result["dataset"] == "english_literature"
    assert result["n_found"] == 2
    assert result["query"] == AUSTEN_QUERY
    (first,) = result["texts"]
    assert first == {
        "path": f"{LITERATURE_LINK}/0",
        "genre": "prose",
        "author": "Jane Austen",
        "title": "Text 1",
        "year_from": 1811,
        "year_to": 1811,
        "country": "England",
        "n_chars": len(read_file(first["path"])),
    }
    assert result["query_chars"] == len(read_file(result["query"]))
    assert result["max_text_length"] == 500_000
    assert result["warnings"] == ["Texts found: 2, shown 1-1; offset=1 gives the next ones"]


def test_find_poems(poetry):
    """A poem comes with the fields of the editor of the archive"""
    result = find_texts("eighteenth_century_poetry", tag="quatrain")
    assert result["query"] == f"{POETRY_LINK}?tag=quatrain"
    assert result["texts"] == [
        {
            "path": f"{POETRY_LINK}/1",
            "author": "William Blake",
            "birth": 1757,
            "death": 1827,
            "title": "The Tyger",
            "meter": ("+-|+-|+-|+",),
            "rhyme": ("A", "A", "B", "B"),
            "tags": ("trochee", "tetrameter", "quatrain"),
            "n_chars": result["query_chars"],
        }
    ]
    assert result["warnings"] == [VERSE_LINES]
    assert read_file(f"{POETRY_LINK}/0") == SONNET


def test_find_articles(articles):
    result = find_texts("one_stop_english", title="cats", level="advanced")
    assert result["query"] == f"{ARTICLES_LINK}?title=cats&level=advanced"
    (item,) = result["texts"]
    assert item == {
        "path": f"{ARTICLES_LINK}/2",
        "level": "advanced",
        "title": "Cats",
        "n_chars": result["query_chars"],
    }
    assert find_texts("one_stop_english", title="cats")["n_found"] == 3


@pytest.mark.parametrize(
    ("name", "dataset"),
    [("english_literature", EnglishLiterature), ("one_stop_english", OneStopEnglish)],
)
def test_record_text(literature, articles, data_dir, name, dataset):
    """The text of a record is that of enTS, for the works read from their files too"""
    texts = list(dataset(data_dir=data_dir / "texts").get_texts())
    assert [record_text(name, number) for number in range(len(texts))] == texts


def test_query_escapes(poetry):
    """A filter with the signs of a link stays one value in it"""
    result = find_texts("eighteenth_century_poetry", title="Cats & Birds")
    assert result["query"] == f"{POETRY_LINK}?title=Cats %26 Birds"
    (source,) = read_sources("", result["query"])
    assert source.title == "Cats & Birds"


def test_verse_lines(literature):
    """In poems and drama the stanzas and the speeches are separated by blank lines, in prose the paragraphs are lines"""
    for genre in ("poems", "drama"):
        assert find_texts("english_literature", genre=genre)["warnings"] == [VERSE_LINES]
    assert find_texts("english_literature", genre="prose")["warnings"] == []


def test_query_text(literature):
    """A query joins the texts of all the records found by a blank line"""
    text = read_file(AUSTEN_QUERY)
    assert text.count(CAT) == 2 + 12
    assert text.count("\n\n") == 1
    assert analyze_text(path=f"{LITERATURE_LINK}/0")["basic"]["n_words"]["value"] == 10
    result = keyness(CAT, reference_path=AUSTEN_QUERY, min_freq=1)
    assert result["reference"] == "Reference text, 70 words"


def test_collocations_query_texts(literature):
    """The texts of a query link are read separately: no pair is made across two texts"""
    sources = read_sources("", AUSTEN_QUERY)
    by_text = [list(chain(*sentence_words(source.text, lemmatize=True))) for source in sources]
    expected = ents_collocations(by_text, min_freq=1, top_n=50)
    assert expected != ents_collocations(list(chain(*by_text)), min_freq=1, top_n=50)
    result = collocations(path=AUSTEN_QUERY, min_freq=1, top_n=50)
    assert [
        (pair["left"], pair["right"], pair["freq_pair"]) for pair in result["collocations"]
    ] == [(pair.left, pair.right, pair.freq_pair) for pair in expected]


def test_dataset_links_over_http(literature, monkeypatch):
    """The links to the datasets are not files of the machine: over HTTP they are read without ENTS_MCP_FILES_DIR"""
    from ents_mcp import inputs

    monkeypatch.setattr(inputs, "_files_restricted", False)
    restrict_files()
    assert CAT in read_file(f"{LITERATURE_LINK}/0")


@pytest.mark.parametrize(
    ("uri", "message"),
    [
        (
            "ents://datasets/unknown/1",
            r"^Reference: the link .* has an unknown dataset; there are: english_literature, ",
        ),
        (f"{LITERATURE_LINK}/6", r"has no record 6, the numbers are from 0 to 5$"),
        (f"{LITERATURE_LINK}/abc", r"has no record abc"),
        (
            f"{LITERATURE_LINK}?level=advanced",
            r"has no filters level; it has: author, title, genre, country, year_from",
        ),
        (f"{LITERATURE_LINK}?genre=novel", r"^Unknown genre novel"),
        (f"{LITERATURE_LINK}?min_len=100000", r"the query .* finds no texts$"),
        (f"{LITERATURE_LINK}?limit=0", r"the query .* finds no texts$"),
        (
            f"{LITERATURE_LINK}?year_from=XIX",
            r"the parameter year_from in the link .* is not an integer: 'XIX'$",
        ),
        (
            f"{AUSTEN_QUERY}&author=poe",
            r"the filter author is repeated .* and it has one value; the texts of two authors",
        ),
    ],
)
def test_link_errors(literature, uri, message):
    with pytest.raises(ToolError, match=message):
        read_file(uri, "Reference")


def test_not_downloaded(data_dir):
    with pytest.raises(
        ToolError,
        match=r"^The dataset one_stop_english is not downloaded\. The command ents-mcp download "
        r"one_stop_english \(uvx ents-mcp download one_stop_english when",
    ):
        find_texts("one_stop_english", title="Amazon")
    with pytest.raises(ToolError, match=r"^The dataset english_literature is not downloaded"):
        read_file(f"{LITERATURE_LINK}/0")


def test_unknown_filter(literature):
    with pytest.raises(
        ToolError, match=r"^The dataset english_literature has no filters tag, level; it has: "
    ):
        find_texts("english_literature", tag="sonnet", level="advanced")


def test_filters():
    """Every filter of find_texts belongs to a dataset, every dataset has filters"""
    by_dataset = {name: dataset_filters(name) for name in DATASETS}
    assert {key for keys in by_dataset.values() for key in keys} == set(FILTERS)
    assert by_dataset == {
        "english_literature": [
            "author",
            "title",
            "genre",
            "country",
            "year_from",
            "year_to",
            "min_len",
            "max_len",
        ],
        "eighteenth_century_poetry": ["author", "title", "tag", "min_len", "max_len"],
        "one_stop_english": ["title", "level", "min_len", "max_len"],
    }


def test_datasets_status(literature):
    text = datasets_status()
    assert "| english_literature | 200 works by 125 authors" in text
    assert (
        "| author, title, genre, country, year_from, year_to, min_len, max_len | downloaded |"
        in text
    )
    assert text.count("| not downloaded |") == len(DATASETS) - 1
    assert "The command ents-mcp download <dataset> (uvx ents-mcp download <dataset> when" in text


APART = (
    "take the texts one by one by their links from find_texts, a longer one by parts (?part=<k>)"
)


def test_query_limit(literature, monkeypatch):
    """The length is checked before the texts are joined, and the advice says how many texts fit"""
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "100")
    query = f"{LITERATURE_LINK}?author=poe"
    advice = f"take the first 1 with the parameter limit=1 in the link or {APART}"
    with pytest.raises(ToolError) as info:
        read_file(query)
    assert str(info.value) == (
        f"Text: the query {query} finds 2 texts of 189 characters with a limit of 100: {advice}; "
        "or raise the limit with the variable ENTS_MCP_MAX_TEXT_LENGTH"
    )
    assert [source.link for source in read_sources("", f"{query}&limit=1")] == [
        f"{LITERATURE_LINK}/2"
    ]
    assert find_texts("english_literature", author="poe")["warnings"] == [
        f"The link query is over the limit of 100 characters: {advice}"
    ]


def test_query_limit_first_text(literature, monkeypatch):
    """When the first text alone is over the limit, only the texts one by one are advised"""
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "30")
    assert find_texts("english_literature", author="austen")["warnings"] == [
        f"The link query is over the limit of 30 characters: {APART}"
    ]


def test_query_limit_joined(articles, monkeypatch):
    """The advised first texts are within the limit together with the blank lines between them"""
    first, second, _ = (item["n_chars"] for item in find_texts("one_stop_english")["texts"])
    for limit, fit in ((first + second + 1, 1), (first + second + 2, 2)):
        monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", str(limit))
        (warning,) = find_texts("one_stop_english")["warnings"]
        assert f"the parameter limit={fit} in the link" in warning
        assert analyze_text(path=f"{ARTICLES_LINK}?limit={fit}")["basic"]


def test_find_texts_budget(poetry, monkeypatch):
    """A page is cut by the size of the response, and the warning gives the next one"""
    texts = find_texts("eighteenth_century_poetry")["texts"]
    size = sum(len(json.dumps(item)) for item in texts[:2])
    monkeypatch.setattr("ents_mcp.datasets.RESPONSE_BUDGET", size)
    result = find_texts("eighteenth_century_poetry")
    assert result["texts"] == texts[:2]
    assert result["warnings"][0] == "Texts found: 3, shown 1-2; offset=2 gives the next ones"


def test_compare_query_texts(literature):
    """In the corpus of compare_texts a query link gives separate texts, not one"""
    result = compare_texts(
        a_paths=(AUSTEN_QUERY,),
        b_paths=(f"{LITERATURE_LINK}?author=poe", f"{LITERATURE_LINK}/4"),
        whole_texts=True,
        top_n=1,
    )
    assert result["n_texts"] == {"a": 2, "b": 3}


def test_offset(literature):
    """offset turns the pages of the texts found, the warning says how many are left"""
    result = find_texts("english_literature", genre="prose", limit=2, offset=1)
    assert [item["title"] for item in result["texts"]] == ["Text 2", "Text 3"]
    assert result["warnings"] == ["Texts found: 4, shown 2-3; offset=3 gives the next ones"]
    assert find_texts("english_literature", genre="prose", offset=3)["warnings"] == []
    result = find_texts("english_literature", genre="prose", offset=10)
    assert result["texts"] == []
    assert result["warnings"] == ["Texts found: 4, and offset=10 skips them all"]


def test_empty_hints(literature):
    """An empty result names the authors of the dataset with the words of the author of the query"""
    result = find_texts("english_literature", author="Allan Poe", genre="poems")
    assert result["n_found"] == 0
    assert result["warnings"] == [
        "Authors of the dataset english_literature with the words of «Allan Poe»: Edgar Allan Poe"
    ]
    assert find_texts("english_literature", author="Chaucer")["warnings"] == [
        "No author of the dataset english_literature has a word of «Chaucer»"
    ]
    assert find_texts("english_literature", genre="drama", year_from=1900)["warnings"] == []


@pytest.mark.parametrize(
    ("author", "hint"),
    [
        (
            "William",
            "Authors of the dataset eighteenth_century_poetry with the words of «William»: "
            "William Blake, William Shakespeare",
        ),
        ("Will", "No author of the dataset eighteenth_century_poetry has a word of «Will»"),
        (
            "William Gray",
            "No author of the dataset eighteenth_century_poetry has all the words of «William "
            "Gray»; with some of them: Thomas Gray, William Blake and 1 more",
        ),
    ],
    ids=["all", "none", "some"],
)
def test_author_hint(poetry, monkeypatch, author, hint):
    """The words of the query are whole words of the names, the authors are named up to HINT_NAMES"""
    monkeypatch.setattr("ents_mcp.datasets.HINT_NAMES", 2)
    assert words_hint("eighteenth_century_poetry", "author", author) == hint


@pytest.mark.parametrize(
    ("filters", "hint"),
    [
        (
            {"author": "Austin"},
            "No author of the dataset english_literature has a word of «Austin»; close to it: "
            "Jane Austen",
        ),
        (
            {"title": "The Poetry & the Prose"},
            "No title of the dataset english_literature has all the words of «The Poetry & the "
            "Prose»; with some of them: Poetry",
        ),
        (
            {"title": "Poetri Zarathustra"},
            "No title of the dataset english_literature has a word of «Poetri Zarathustra»",
        ),
        ({"title": "The"}, "No title of the dataset english_literature has a word of «The»"),
        (
            {"author": "Jhan Austin"},
            "No author of the dataset english_literature has a word of «Jhan Austin»; close to "
            "it: Jane Austen",
        ),
    ],
    ids=["misspelled", "title", "absent", "stopword", "short word"],
)
def test_words_hint(literature, filters, hint):
    """An empty result names the closest authors and titles"""
    assert find_texts("english_literature", **filters)["warnings"] == [hint]


def test_title_hint_other_filter(literature):
    """The title is in the dataset, and another filter leaves nothing"""
    assert find_texts("english_literature", title="Poetry", genre="drama")["warnings"] == []


@pytest.mark.parametrize("country", ["US", "usa", "America", "United States"])
def test_country_names(literature, country):
    """The usual names of the United States are not parts of the names of other countries"""
    texts = find_texts("english_literature", country=country)["texts"]
    assert {item["country"] for item in texts} == {"United States"}
    assert len(read_sources("", f"{LITERATURE_LINK}?country={country}")) == len(texts)


def test_country_hint(literature):
    """A country that matches nothing gives the countries of the dataset"""
    assert find_texts("english_literature", country="Britain")["warnings"] == [
        "No country of the dataset english_literature matches «Britain»; the countries: England, "
        "Ireland, United States"
    ]
    assert find_texts("english_literature", country="England", genre="drama")["warnings"] == []


def test_tag_hint(poetry):
    """An unknown tag gives the tags of the dataset, the most frequent first"""
    (hint,) = find_texts("eighteenth_century_poetry", tag="sonnets")["warnings"]
    assert hint == (
        "No text of the dataset eighteenth_century_poetry has the tag «sonnets»; the tags by "
        "decreasing number of texts: iamb, tetrameter, pentameter, sonnet, trochee, quatrain"
    )
    result = find_texts("eighteenth_century_poetry", tag="sonnet", min_len=10_000)
    assert result["n_found"] == 0
    assert result["warnings"] == []


def test_text_parts(literature, monkeypatch):
    """A text longer than the limit is taken by parts: a link to a part, errors of a link to the whole text"""
    monkeypatch.setenv("ENTS_MCP_MAX_TEXT_LENGTH", "100")
    (item,) = find_texts("english_literature", author="austen", min_len=100)["texts"]
    link = item["path"]
    pieces = split_parts(LITERATURE[1][-1].strip(), 100)
    assert item["parts"] == len(pieces) > 1
    with pytest.raises(
        ToolError, match=rf"by parts - {link}\?part=1 \.\.\. {link}\?part={len(pieces)}"
    ):
        read_file(link)
    (source,) = read_sources("", f"{link}?part=2")
    assert source.text == pieces[1]
    assert source.title == f"Text 2, part 2 of {len(pieces)}"
    assert source.link == f"{link}?part=2"
    with pytest.raises(ToolError, match=rf"has {len(pieces)} parts, not 99$"):
        read_file(f"{link}?part=99")
    with pytest.raises(ToolError, match=r"english_literature/0\?part=2 has 1 part, not 2$"):
        read_file(f"{LITERATURE_LINK}/0?part=2")
    with pytest.raises(ToolError, match=r"the parameter part .* is not an integer: 'x'$"):
        read_file(f"{link}?part=x")
    with pytest.raises(ToolError, match=r"has the parameter part only$"):
        read_file(f"{link}?limit=2")
    with pytest.raises(ToolError, match=rf"by parts - {link}\?part=1 "):
        read_file(f"{AUSTEN_QUERY}&min_len=100")
    with pytest.raises(ToolError, match=r"only a link to a record has a part, not a query$"):
        read_file(f"{LITERATURE_LINK}?genre=prose&part=1")


def test_read_only_data_dir(data_dir, monkeypatch):
    """In a Docker image the directory is read-only: the error advises mounting the datasets"""
    monkeypatch.setattr("ents_mcp.datasets.is_writable", lambda path: False)
    with pytest.raises(ToolError, match=r"is read-only\. For a Docker image .* -v <dir>/texts:"):
        find_texts("one_stop_english")
    text = datasets_status()
    assert "uvx ents-mcp download <dataset>) and mounted as a directory: -v <dir>/texts:" in text
    assert "The command" not in text


def test_is_writable(tmp_path):
    assert is_writable(tmp_path / "data" / "texts")
    if sys.platform != "win32":
        tmp_path.chmod(0o500)
        try:
            assert not is_writable(tmp_path / "data")
        finally:
            tmp_path.chmod(0o700)
