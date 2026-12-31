import json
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


CAT = "The cat watched the birds"
# William Shakespeare, Sonnet 18 (1609)
SONNET = """Shall I compare thee to a summer's day?
Thou art more lovely and more temperate:
Rough winds do shake the darling buds of May,
And summer's lease hath all too short a date;
Sometime too hot the eye of heaven shines,
And often is his gold complexion dimm'd;
And every fair from fair sometime declines,
By chance or nature's changing course untrimm'd;
But thy eternal summer shall not fade,
Nor lose possession of that fair thou ow'st;
Nor shall death brag thou wander'st in his shade,
When in eternal lines to time thou grow'st:
So long as men can breathe or eyes can see,
So long lives this, and this gives life to thee."""
# William Blake, The Tyger (1794), the first two stanzas
TYGER = """Tyger Tyger, burning bright,
In the forests of the night;
What immortal hand or eye,
Could frame thy fearful symmetry?

In what distant deeps or skies.
Burnt the fire of thine eyes?
On what wings dare he aspire?
What the hand, dare seize the fire?"""
# Lemma, part of speech, ipm, range in years, dispersion, books - as in the dictionary of enTS
FREQ_ROWS = (
    ("the", "DET", 60911.65, 40, 100, 4535685),
    ("of", "ADP", 36142.91, 40, 99, 4534743),
    ("watch", "VERB", 116.92, 40, 92, 2190720),
    ("bird", "NOUN", 68.71, 40, 99, 1493727),
    ("cat", "NOUN", 46.59, 40, 97, 1318315),
)


@pytest.fixture
def dicts(data_dir):
    """A small frequency dictionary in the data directory of the test"""
    from ents.datasets.freq_dict import FILENAME, NAME, VERSION

    path = data_dir / "dicts" / f"{NAME}_v{VERSION}"
    path.mkdir(parents=True)
    rows = ["lemma\tpos\tipm\trange\tdispersion\tdocs"]
    rows += ["\t".join(map(str, row)) for row in FREQ_ROWS]
    path.joinpath(FILENAME).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return data_dir / "dicts"


FREQ_HEADER = "lemma\tpos\tipm\trange\tdispersion\tdocs\n"


@pytest.fixture(
    params=[
        "",
        f"{FREQ_HEADER}the\tDET\t60911.65\t40\t99\t9034",
        f"{FREQ_HEADER}the\tDET{chr(0) * 200_000}",
    ],
    ids=["empty", "cut row", "zero bytes"],
)
def damaged_dict(data_dir, request):
    """A damaged file of the frequency dictionary"""
    from ents.datasets.freq_dict import FILENAME, NAME, VERSION

    path = data_dir / "dicts" / f"{NAME}_v{VERSION}"
    path.mkdir(parents=True)
    path.joinpath(FILENAME).write_text(request.param, encoding="utf-8")
    return data_dir / "dicts"


AUSTEN = "Jane Austen"
POE = "Edgar Allan Poe"
# File, genre, author, title, year, country, text: the list of works of EnglishLiterature
LITERATURE = (
    ("prose/austen/1.txt", "prose", AUSTEN, "Text 1", 1811, "England", f"{CAT}. " * 2),
    ("prose/austen/2.txt", "prose", AUSTEN, "Text 2", 1813, "England", f"{CAT}. " * 12),
    ("prose/poe/3.txt", "prose", POE, "Text 3", 1838, "United States", f"{CAT}. " * 3),
    ("prose/poe/4.txt", "prose", POE, "Text 4", 1841, "United States", f"{CAT}. " * 4),
    ("poems/blake/5.txt", "poems", "William Blake", "Poetry", 1794, "England", TYGER),
    # The title of another work: enTS finds both by it
    ("drama/wilde/6.txt", "drama", "Oscar Wilde", "Text 1", 1895, "Ireland", f"{CAT}.\n\n" * 2),
)
# Identifier, author, years of life, title, text, meter, rhyme, tags: the poems of ECPA
POEMS = (
    (
        "1a",
        "William Shakespeare",
        1564,
        1616,
        "Sonnet 18",
        SONNET,
        ["-+|-+|-+|-+|-+"],
        list("ABABCDCDEFEFGG"),
        ["iamb", "pentameter", "sonnet"],
    ),
    (
        "2a",
        "William Blake",
        1757,
        1827,
        "The Tyger",
        TYGER,
        ["+-|+-|+-|+"],
        list("AABB"),
        ["trochee", "tetrameter", "quatrain"],
    ),
    (
        "3a",
        "Thomas Gray",
        1716,
        1771,
        "Cats & Birds",
        f"{CAT}.\n" * 14,
        ["-+|--+|-+"],
        [],
        ["iamb", "tetrameter"],
    ),
)
# Identifier, level, title, text: the articles of OneStopEnglish
ARTICLES = (
    ("elementary/Cats", "elementary", "Cats", f"{CAT}.\n" * 2),
    ("intermediate/Cats", "intermediate", "Cats", f"{CAT}.\n" * 3),
    ("advanced/Cats", "advanced", "Cats", f"{CAT}.\n" * 4),
)


@pytest.fixture
def records_cache():
    """The records read from the data directory of another test are forgotten"""
    from ents_mcp.datasets import _records

    _records.cache_clear()
    yield
    _records.cache_clear()


def write_jsonl(path, fields, rows):
    """A dataset of one JSONL file"""
    path.parent.mkdir(parents=True)
    lines = [json.dumps(dict(zip(fields, row, strict=True))) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def literature(data_dir, records_cache):
    """The dataset EnglishLiterature in the format of enTS: the list of works and a short text each"""
    from ents.datasets.english_literature import METADATA, NAME, VERSION

    root = data_dir / "texts" / f"{NAME}_v{VERSION}"
    rows = ["file\tgenre\tauthor\ttitle\tyear_from\tyear_to\tcountry\tbook\tcommit"]
    for file, genre, author, title, year, country, text in LITERATURE:
        root.joinpath(file).parent.mkdir(parents=True, exist_ok=True)
        root.joinpath(file).write_text(text, encoding="utf-8")
        rows.append("\t".join((file, genre, author, title, str(year), str(year), country, "", "")))
    root.joinpath(METADATA).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return root


@pytest.fixture
def poetry(data_dir, records_cache):
    """The dataset EighteenthCenturyPoetry in the format of enTS: one file of the poems"""
    from ents.datasets.eighteenth_century_poetry import FILENAME, NAME, VERSION

    fields = ("id", "author", "birth", "death", "title", "text", "meter", "rhyme", "tags")
    write_jsonl(data_dir / "texts" / f"{NAME}_v{VERSION}" / FILENAME, fields, POEMS)


@pytest.fixture
def articles(data_dir, records_cache):
    """The dataset OneStopEnglish in the format of enTS: one file of the articles"""
    from ents.datasets.one_stop_english import FILENAME, NAME, VERSION

    path = data_dir / "texts" / f"{NAME}_v{VERSION}" / FILENAME
    write_jsonl(path, ("id", "level", "title", "text"), ARTICLES)
