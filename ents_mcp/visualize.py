import io
from collections import Counter
from collections.abc import Callable, Sequence
from itertools import chain
from statistics import mean, median, pstdev
from typing import TYPE_CHECKING, Annotated, Literal, cast

from fastmcp.exceptions import ToolError
from fastmcp.tools import ToolResult
from fastmcp.utilities.types import Image
from pydantic import Field

from .analysis import clean, plural
from .corpus import dispersion_warnings, form_lemmas, lemma_warnings, one_word, read_words
from .errors import ents_errors
from .groups.diversity import DIVERSITY_STATS, length_warnings
from .groups.verse import METER_REASON
from .inputs import PATH, TEXT, load_visualizers, read_source
from .language import language_warnings

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure

Chart = Literal[
    "zipf", "heaps", "spectrum", "sentence_lengths", "dispersion", "fingerprinting", "rhythm"
]
Plot = tuple[Callable[["Axes"], object], list[str]]
DPI = 100
# Inches to the right of a color bar and below it for its labels: the layout leaves no room for them
COLOR_BAR_LABELS = (0.55, 0.1)
DISPERSION_PARTS = 10
# The window of the moving average is 2% of the sentences, at least 10: otherwise it smooths nothing in a novel
MIN_SENTENCE_WINDOW = 10
SENTENCE_WINDOW_SHARE = 0.02
# Eight feet of three syllables, the longest line of a meter, and an unstressed ending
VERSE_SYLLABLES = 25
TOP_WORDS = 5


def zipf_plot(text: str, words: Sequence[str]) -> Plot:
    """Zipf's law: the frequencies of the words by rank with the Zipf-Mandelbrot fit"""
    from ents import DiversityStats
    from ents.visualizers import zipf

    ds = DiversityStats(text)
    counts = Counter(ds.words)
    top = ", ".join(f"{word} ({count})" for word, count in counts.most_common(TOP_WORDS))
    return lambda ax: zipf(counts, ax=ax, show_fit=True), [
        diversity_line("zipf_alpha", ds.zipf_alpha),
        f"Words: {len(ds.words)}, unique: {len(counts)}; the most frequent: {top}",
        *length_warnings(len(ds.words)),
    ]


def heaps_plot(text: str, words: Sequence[str]) -> Plot:
    """Heaps' law: the growth of the vocabulary with the length of the text"""
    from ents import DiversityStats
    from ents.visualizers import heaps_plot as ents_heaps_plot

    ds = DiversityStats(text)
    return lambda ax: ents_heaps_plot(ds.words, ax=ax), [
        diversity_line("heaps_beta", ds.heaps_beta),
        f"Words: {len(ds.words)}, unique: {len(set(ds.words))}",
        *length_warnings(len(ds.words)),
    ]


def spectrum_plot(text: str, words: Sequence[str]) -> Plot:
    """Frequency spectrum: how many unique words occur 1, 2, 3 and more times"""
    from ents import DiversityStats
    from ents.visualizers import frequency_spectrum_plot

    ds = DiversityStats(text)
    spectrum = Counter(Counter(ds.words).values())
    return lambda ax: frequency_spectrum_plot(ds.words, ax=ax), [
        diversity_line("hapax_ratio", ds.hapax_ratio),
        f"Unique words with frequency 1: {spectrum[1]}, 2: {spectrum[2]}, 3: {spectrum[3]}",
        *length_warnings(len(ds.words)),
    ]


def sentence_lengths_plot(text: str, words: Sequence[str]) -> Plot:
    """Lengths of the sentences in order with the moving average and the distribution"""
    from ents.visualizers import sentence_lengths, sentence_lengths_plot

    lengths = sentence_lengths(text)
    if not lengths:
        raise ToolError("The text has no sentences with words")
    window = max(MIN_SENTENCE_WINDOW, round(len(lengths) * SENTENCE_WINDOW_SHARE))
    summary = (
        f"Sentences: {len(lengths)}; words per sentence - mean {clean(mean(lengths)):g}, median "
        f"{clean(median(lengths)):g}, standard deviation {clean(pstdev(lengths)):g}, smallest "
        f"{min(lengths)}, largest {max(lengths)}"
    )
    # enTS draws the moving average only if there are at least as many sentences as the window
    if len(lengths) >= window:
        summary += f"; the line is the moving average over {window} sentences"
    return lambda ax: sentence_lengths_plot(lengths, window=window, ax=ax), [summary]


def dispersion_plot(text: str, words: Sequence[str]) -> Plot:
    """Places of the words in the text: every occurrence is a tick on the line of the text"""
    from ents.corpus import dispersion
    from ents.visualizers import dispersion_plot as ents_dispersion_plot

    if not words:
        raise ToolError("chart=dispersion needs the words in words")
    pairs = list(chain.from_iterable(read_words(text, lemmatize=True)))
    sequence = [word.lower() for _, word in pairs]
    lemmas = form_lemmas(pairs)
    targets = list(dict.fromkeys(one_word(word, True, lemmas) for word in words))
    found = [dispersion(sequence, parts=DISPERSION_PARTS, word=target)[0] for target in targets]
    lines = [
        f"{item.word}: {plural(item.freq, 'occurrence')}, DP {clean(item.dp)}"
        for item in found
        if item.freq
    ]
    lines.append(
        f"DP - Gries's deviation of proportions over {DISPERSION_PARTS} parts: 0 - the word is "
        "spread evenly over the text, about 0.9 - all the occurrences are in one part"
    )
    lines += dispersion_warnings(found, DISPERSION_PARTS) + lemma_warnings(words, lemmas)
    return lambda ax: ents_dispersion_plot(sequence, targets, ax=ax), lines


def fingerprinting_plot(text: str, words: Sequence[str]) -> Plot:
    """Literary fingerprinting: the TTR of the moving segments of the text in color"""
    from ents import DiversityStats
    from ents.visualizers import fingerprinting

    ds = DiversityStats(text)
    segment = ds.mattr_window_len

    def draw(ax: "Axes") -> None:
        fingerprinting([list(ds.words)], segment_len=segment, ax=ax)
        # The area is made for the blocks of many texts, and for one text the axes shrink to its block
        ax.autoscale(enable=True, tight=True)
        figure = cast("Figure", ax.figure)
        right, bottom = COLOR_BAR_LABELS / figure.get_size_inches()
        figure.set_layout_engine("constrained", rect=(0, bottom, 1 - right, 1 - bottom))

    return draw, [
        f"A square is a segment of {segment} words shifted by {max(segment // 10, 1)}, the "
        "squares go by rows from left to right, the color is the TTR of the segment: an even "
        "color - an even vocabulary, spots - the places where it is poorer or richer; the light "
        "grey cells after the last segment are empty",
        diversity_line("mattr", ds.mattr, window=segment),
        *length_warnings(len(ds.words)),
    ]


def rhythm_plot(text: str, words: Sequence[str]) -> Plot:
    """Rhythm of a verse: a line is a row of syllables, the stressed ones marked"""
    from ents import VerseStats
    from ents.constants import VERSE_MAX_LINE_FEET, VERSE_MIN_FEET
    from ents.verse_stats import PATTERN_STRESSED
    from ents.visualizers import rhythm_plot as ents_rhythm_plot

    vs = VerseStats(text)
    if not vs.n_lines:
        raise ToolError("The text has no lines with English words")
    meter = f"{vs.meter}, feet in a line: {vs.n_feet}" if vs.meter else "not determined"
    lines = [
        f"Lines: {vs.n_lines}; meter (meter of the group verse): {meter}",
        "A line is a row of syllables, the stressed ones in color, as the line is read, not as "
        "the meter prescribes: the columns of stresses show the rhythm of the meter, the gaps "
        "in them - the pyrrhics, the stresses outside them - the inverted feet and the other "
        "variations; a missing or an extra syllable shifts the rest of its row",
    ]
    if not vs.meter:
        reason = METER_REASON.format(max_feet=VERSE_MAX_LINE_FEET, min_feet=VERSE_MIN_FEET)
        lines.append(f"{reason.capitalize()}; the picture shows the stresses without a meter")
    lengths = [len(pattern) for pattern in vs.patterns]
    verses = [length for length in lengths if length <= VERSE_SYLLABLES]
    n_long = vs.n_lines - len(verses)
    # The paragraphs of a dedication in a volume of verse leave its lines a strip of some pixels
    is_cut = 0 < n_long < len(verses)
    if n_long:
        cut = "; the picture is cut at the longest of the other lines" if is_cut else ""
        lines.append(
            f"Lines longer than {VERSE_SYLLABLES} syllables, as the paragraphs of prose and the "
            f"long lines of free verse: {n_long} of {vs.n_lines}{cut}"
        )

    def draw(ax: "Axes") -> None:
        ents_rhythm_plot(vs.patterns, PATTERN_STRESSED, ax=ax)
        if is_cut:
            ax.set_xlim(right=max(verses) + 0.5)

    return draw, lines


def chart_figure(draw: Callable[["Axes"], object], width: int, height: int) -> "Figure":
    """Picture of a chart with a given size in pixels"""
    from matplotlib.figure import Figure

    figure = Figure(figsize=(width / DPI, height / DPI), dpi=DPI, layout="constrained")
    ax = figure.subplots()
    draw(ax)
    legend_below(ax)
    return figure


def legend_below(ax: "Axes") -> None:
    """The legend under the chart: in a small picture it covers the data or narrows the axes"""
    if legend := ax.get_legend():
        labels = [text.get_text() for text in legend.get_texts()]
        handles = [handle for handle in legend.legend_handles if handle]
        legend.remove()
        ax.figure.legend(handles, labels, loc="outside lower center", fontsize="x-small")


def diversity_line(name: str, value: float, **params: object) -> str:
    """Line of the summary with a measure of the group diversity: its name, value and description, as in analyze_text"""
    return f"{name}: {clean(value)} - {DIVERSITY_STATS[name].format(**params)}"


PLOTS: dict[str, Callable[[str, Sequence[str]], Plot]] = {
    "zipf": zipf_plot,
    "heaps": heaps_plot,
    "spectrum": spectrum_plot,
    "sentence_lengths": sentence_lengths_plot,
    "dispersion": dispersion_plot,
    "fingerprinting": fingerprinting_plot,
    "rhythm": rhythm_plot,
}


def visualize(
    chart: Annotated[Chart, Field(description="Chart (see the description of the tool)")],
    text: Annotated[str, Field(description=TEXT)] = "",
    path: Annotated[str | None, Field(description=PATH)] = None,
    words: Annotated[
        tuple[str, ...],
        Field(description="Words for chart=dispersion, up to 10", max_length=10),
    ] = (),
    width: Annotated[
        int, Field(description="Width of the image in pixels", ge=400, le=1200)
    ] = 800,
    height: Annotated[
        int, Field(description="Height of the image in pixels", ge=300, le=900)
    ] = 500,
) -> ToolResult:
    """Draw a chart of a text with the visualizers of enTS: a PNG image and a short summary in numbers.

    Use it when a distribution is clearer shown than retold: the user sees the image, and the summary gives the numbers for conclusions. The charts chart:
    - zipf: Zipf's law - the frequencies of the words by rank on a logarithmic scale with the Zipf-Mandelbrot fit; the summary - the slope and the most frequent words.
    - heaps: Heaps' law - the growth of the number of unique words with the length of the text; the summary - the exponent of the law.
    - spectrum: frequency spectrum - how many unique words occur 1, 2, 3 and more times; the summary - the share of hapaxes.
    - sentence_lengths: the lengths of the sentences in order with the moving average and the distribution; the summary - the number, the mean, the median, the standard deviation, the smallest and the largest length and the window of the moving average (2% of the sentences, at least 10), if the line is drawn: a text shorter than 10 sentences has none.
    - dispersion: the places of the words words (lemmas, as in the tool dispersion) in the text; the summary - the frequency and Gries's DP of every word.
    - fingerprinting: literary fingerprinting - the TTR of the moving segments in color, showing the places where the vocabulary is poorer or richer; the summary - MATTR.
    - rhythm: the rhythm of a verse - the lines as rows of syllables with the stressed ones; the summary - the number of lines, the meter and its feet, a warning for prose and other texts without a meter, and the number of lines longer than 25 syllables: where they are the minority, the picture is cut at the longest of the others.

    The result is the image and the text of the summary; the last lines of the summary are warnings: a short text, a word absent from the text, a text not in English.
    """
    load_visualizers()
    text = read_source(text, path)
    with ents_errors():
        draw, lines = PLOTS[chart](text, words)
        buffer = io.BytesIO()
        chart_figure(draw, width, height).savefig(buffer, format="png")
    summary = "\n".join(lines + language_warnings(text))
    return ToolResult(content=[Image(data=buffer.getvalue(), format="png"), summary])
