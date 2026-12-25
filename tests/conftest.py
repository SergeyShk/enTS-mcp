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
