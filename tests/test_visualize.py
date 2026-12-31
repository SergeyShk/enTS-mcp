import base64
import io
import re
import struct
from collections import Counter
from itertools import chain
from typing import get_args

import pytest
from ents import DiversityStats, VerseStats
from ents.corpus import dispersion as ents_dispersion
from ents.visualizers import sentence_lengths
from fastmcp.exceptions import ToolError
from matplotlib.image import imread

from ents_mcp.corpus import dispersion_warnings, sentence_words
from ents_mcp.groups.diversity import DIVERSITY_STATS, length_warnings
from ents_mcp.visualize import PLOTS, Chart, chart_figure, visualize
from tests.conftest import SONNET, TYGER


def unpack(result):
    """Size of a PNG image by its IHDR header and the text of the summary"""
    image, summary = result.content
    png = base64.b64decode(image.data)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", png[16:24])
    return (width, height), len(png), summary.text


def test_charts_listed():
    assert set(get_args(Chart)) == set(PLOTS)
    for chart in PLOTS:
        assert f"- {chart}: " in visualize.__doc__


@pytest.mark.parametrize(
    "chart", ["zipf", "heaps", "spectrum", "sentence_lengths", "fingerprinting"]
)
def test_charts(seeds, chart):
    """An image of the given size and a summary with the numbers of enTS"""
    size, _, summary = unpack(visualize(chart, seeds, width=640, height=400))
    assert size == (640, 400)
    assert summary


def test_summaries(seeds):
    ds = DiversityStats(seeds)
    assert unpack(visualize("zipf", seeds))[2] == (
        f"zipf_alpha: 0.5613 - {DIVERSITY_STATS['zipf_alpha']}\nWords: 266, unique: 154; "
        "the most frequent: the (21), a (14), her (11), she (10), in (7)"
    )
    assert unpack(visualize("heaps", seeds))[2] == (
        f"heaps_beta: {round(ds.heaps_beta, 4)} - {DIVERSITY_STATS['heaps_beta']}\n"
        "Words: 266, unique: 154"
    )
    assert unpack(visualize("spectrum", seeds))[2] == (
        f"hapax_ratio: {round(ds.hapax_ratio, 4)} - {DIVERSITY_STATS['hapax_ratio']}\n"
        "Unique words with frequency 1: 117, 2: 21, 3: 6"
    )
    fingerprinting = unpack(visualize("fingerprinting", seeds))[2]
    assert fingerprinting.startswith("A square is a segment of 50 words shifted by 5, ")
    assert fingerprinting.endswith(
        f"\nmattr: {round(ds.mattr, 4)} - {DIVERSITY_STATS['mattr'].format(window=50)}"
    )
    assert unpack(visualize("sentence_lengths", seeds))[2] == (
        "Sentences: 34; words per sentence - mean 7.824, median 8, standard deviation 2.007, "
        "smallest 4, largest 12; the line is the moving average over 10 sentences"
    )


def test_dispersion(seeds):
    """The words are compared by their lemmas, as in the tool dispersion"""
    _, _, summary = unpack(visualize("dispersion", seeds, words=("Seeds", "the", "seed", "dog")))
    lines = summary.splitlines()
    assert lines[0] == "seed: 4 occurrences, DP 0.7004"
    assert lines[1] == "the: 21 occurrences, DP 0.3574"
    assert lines[2].startswith("DP - Gries's deviation of proportions over 10 parts: ")
    sequence = [word.lower() for word in chain.from_iterable(sentence_words(seeds, True))]
    assert lines[3:] == dispersion_warnings(
        [ents_dispersion(sequence, parts=10, word=word)[0] for word in ("seed", "the", "dog")], 10
    )
    assert lines[3] == "The words are not in the text: dog"


def test_dispersion_lemma():
    """A form goes by the lemma it has in the text, a name is found in any case"""
    text = "Elinor leaves at noon. Her sister leaves at one. Elinor never leaves the house alone."
    _, _, summary = unpack(visualize("dispersion", text, words=("leaves", "elinor")))
    lines = summary.splitlines()
    assert lines[0].startswith("leave: 3 occurrences, ")
    assert lines[1].startswith("elinor: 2 occurrences, ")
    text = "He leaves the house. She leaves the town. The leaves of the trees fall."
    _, _, summary = unpack(visualize("dispersion", text, words=("leaves",)))
    assert "2 of the 3 occurrences of the form have the lemma leave" in summary


def test_rhythm():
    _, _, summary = unpack(visualize("rhythm", SONNET))
    lines = summary.splitlines()
    assert lines[0] == "Lines: 14; meter (meter of the group verse): iambic, feet in a line: 5"
    assert len(lines) == 2
    _, _, summary = unpack(visualize("rhythm", TYGER))
    assert summary.startswith(
        "Lines: 8; meter (meter of the group verse): trochaic, feet in a line: 4\n"
    )


def test_rhythm_prose(seeds):
    """In prose a line is a paragraph: no meter, and the picture shows the whole lines"""
    _, _, summary = unpack(visualize("rhythm", seeds))
    lines = summary.splitlines()
    assert lines[0] == "Lines: 3; meter (meter of the group verse): not determined"
    assert lines[2].startswith("The meter is not determined: the lines depart too far from every")
    assert lines[2].endswith("; the picture shows the stresses without a meter")
    assert lines[3:] == [
        "Lines longer than 25 syllables, as the paragraphs of prose and the long lines of free "
        "verse: 3 of 3"
    ]
    assert axes("rhythm", seeds).get_xlim()[1] == max(map(len, VerseStats(seeds).patterns)) + 0.5


def test_rhythm_dedication():
    """A line of prose among the verses does not squeeze them: the picture is cut at the longest verse"""
    text = (
        "To the only begetter of these ensuing sonnets, all happiness and that eternity promised "
        f"by our ever-living poet.\n\n{SONNET}"
    )
    _, _, summary = unpack(visualize("rhythm", text))
    assert "meter (meter of the group verse): iambic, feet in a line: 5" in summary
    assert summary.splitlines()[2:] == [
        "Lines longer than 25 syllables, as the paragraphs of prose and the long lines of free "
        "verse: 1 of 15; the picture is cut at the longest of the other lines"
    ]
    assert axes("rhythm", text).get_xlim()[1] == 10.5


def test_rhythm_without_meter():
    # Walt Whitman, Song of Myself
    text = "I celebrate myself, and sing myself,\nAnd what I assume you shall assume,"
    _, _, summary = unpack(visualize("rhythm", text))
    (warning,) = summary.splitlines()[2:]
    assert warning.startswith("The meter is not determined: ")


def axes(chart, text, words=(), width=800, height=500):
    """Axes with the chart, laid out as in a picture of the given size"""
    draw, _ = PLOTS[chart](text, words)
    figure = chart_figure(draw, width, height)
    figure.draw_without_rendering()
    return figure.axes[0]


def test_zipf_picture(seeds):
    """The frequencies of all the words by rank with the fit"""
    ax = axes("zipf", seeds)
    curve, fit = ax.get_lines()
    counts = sorted(Counter(DiversityStats(seeds).words).values(), reverse=True)
    assert list(curve.get_ydata()) == counts
    assert fit.get_label().startswith("Zipf-Mandelbrot")


@pytest.mark.parametrize("chart", ["zipf", "heaps", "sentence_lengths", "rhythm"])
def test_legend(seeds, chart):
    """In a small picture the whole legend is under the chart and does not narrow the axes"""
    ax = axes(chart, seeds, width=400, height=300)
    (legend,) = ax.figure.legends
    extent = legend.get_window_extent()
    assert ax.get_legend() is None
    assert len(legend.get_texts()) == 2
    assert not extent.overlaps(ax.get_tightbbox())
    assert 0 <= extent.x0 < extent.x1 <= 400
    assert ax.get_window_extent().width > 250


def test_heaps_picture(seeds):
    curve, _ = axes("heaps", seeds).get_lines()
    assert (curve.get_xdata()[-1], curve.get_ydata()[-1]) == (266, 154)


def test_spectrum_picture(seeds):
    (points,) = axes("spectrum", seeds).get_lines()
    spectrum = Counter(Counter(DiversityStats(seeds).words).values())
    assert dict(zip(points.get_xdata(), points.get_ydata(), strict=True)) == spectrum


def test_sentence_lengths_picture(seeds):
    """All the sentences and the window of the summary"""
    curve, average = axes("sentence_lengths", seeds * 20).get_lines()
    assert list(curve.get_ydata()) == sentence_lengths(seeds * 20)
    assert average.get_label() == "Moving average (14)"


def test_dispersion_picture(seeds):
    """A row for every lemma of the query with a tick for every occurrence"""
    ax = axes("dispersion", seeds, ("Seeds", "the"))
    assert [label.get_text() for label in ax.get_yticklabels()] == ["seed", "the"]
    assert [len(row.get_positions()) for row in ax.collections] == [4, 21]


def test_fingerprinting_picture(seeds):
    """The block of the segments of the summary fills the axes"""
    ax = axes("fingerprinting", seeds)
    (mesh,) = ax.collections
    values = mesh.get_array()
    # 266 words: 44 segments of 50 words shifted by 5 and the last one up to the end of the text
    assert values.count() == 45
    n_rows, n_cols = values.shape
    width, height = (abs(high - low) for low, high in (ax.get_xlim(), ax.get_ylim()))
    assert width / height == pytest.approx(n_cols / n_rows)


def test_rhythm_picture():
    """The cells of the stressed syllables are 1"""
    grid = axes("rhythm", SONNET).get_images()[0].get_array()
    patterns = ["".join("+" if cell else "-" for cell in row) for row in grid]
    assert patterns == list(VerseStats(SONNET).patterns)


@pytest.mark.parametrize(("width", "height"), [(800, 500), (400, 300), (1200, 900)])
@pytest.mark.parametrize("times", [1, 5], ids=["narrow", "wide"])
def test_color_bar_labels(seeds, times, width, height):
    """The labels of the color bar are not cut: the image has empty edges"""
    image, _ = visualize("fingerprinting", seeds * times, width=width, height=height).content
    pixels = imread(io.BytesIO(base64.b64decode(image.data)))
    assert (pixels[-2:] == 1).all()
    assert (pixels[:, -2:] == 1).all()


def test_path(seeds, tmp_path):
    path = tmp_path / "text.txt"
    path.write_text(seeds, encoding="utf-8")
    image, summary = visualize("heaps", path=str(path)).content
    expected_image, expected_summary = visualize("heaps", seeds).content
    assert (image.data, summary.text) == (expected_image.data, expected_summary.text)


def test_largest_image(seeds):
    """The largest image stays small: the response does not swell the context of the agent"""
    size, length, _ = unpack(visualize("sentence_lengths", seeds * 20, width=1200, height=900))
    assert size == (1200, 900)
    assert length < 250_000


@pytest.mark.parametrize(
    ("chart", "text", "message"),
    [
        ("sentence_lengths", "...", "The text has no sentences with words"),
        ("zipf", "...", "The data source has no words"),
        ("rhythm", "...", "The data source has no words"),
        ("rhythm", "Мама мыла раму", "The text has no lines with English words"),
        ("dispersion", "The dog eats meat.", "chart=dispersion needs the words in words"),
    ],
)
def test_errors(chart, text, message):
    with pytest.raises(ToolError, match=f"^{re.escape(message)}$"):
        visualize(chart, text)


def test_language_warning():
    _, _, summary = unpack(visualize("heaps", "El gato miraba a los pájaros y el perro dormía"))
    assert summary.splitlines()[-1].startswith("Word forms of the English dictionary - only ")


@pytest.mark.parametrize("chart", ["zipf", "heaps", "spectrum", "fingerprinting"])
def test_short_text_warning(chart):
    """The summaries of the measures of diversity warn about a short text, as the group diversity"""
    text = "The cat watched the birds from the window, and the birds sang in the tree."
    _, _, summary = unpack(visualize(chart, text))
    assert summary.splitlines()[-1] == length_warnings(len(DiversityStats(text).words))[0]


def test_sentence_window(seeds):
    """The window of the moving average grows with the number of sentences: 2%, at least 10"""
    _, _, summary = unpack(visualize("sentence_lengths", seeds * 20))
    assert summary.endswith("the line is the moving average over 14 sentences")


def test_sentence_window_short():
    """A text shorter than the window has no line of the moving average, and the summary says nothing of it"""
    _, _, summary = unpack(visualize("sentence_lengths", "The cat sleeps. " * 10))
    assert summary.endswith("; the line is the moving average over 10 sentences")
    _, _, summary = unpack(visualize("sentence_lengths", "The cat sleeps. The dog barks."))
    assert summary == (
        "Sentences: 2; words per sentence - mean 3, median 3, standard deviation 0, smallest 3, "
        "largest 3"
    )
