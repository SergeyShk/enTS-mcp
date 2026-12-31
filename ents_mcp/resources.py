from collections.abc import Iterable
from math import inf, nextafter

from .data import FREQ_DICT_TITLE, download_hint, freq_dict, freq_dict_damaged
from .groups.readability import NORMS_GENRES
from .inputs import load_ents
from .settings import Settings


def bound(value: float) -> tuple[float, bool]:
    """
    Lower bound of a band of enTS: the number to read and whether the band includes it

    Description:
        A band «more than X» of enTS starts at the number next to X
        (nextafter(X, inf)): if only the number before the bound has a short
        notation, the bound is read as that number, not included

    Arguments:
        value (float): Lower bound of a band

    Returns:
        tuple[float, bool]: Bound to read and whether the band includes it

    Example:
        >>> bound(90), bound(nextafter(20, inf))
        ((90, True), (20.0, False))
    """
    below = nextafter(value, -inf)
    if float(f"{value:.10g}") != value and float(f"{below:.10g}") == below:
        return below, False
    return value, True


def scale_table(header: str, bands: Iterable[tuple[float, object]]) -> str:
    """
    Markdown table of the bands of a scale of enTS with the intervals of the values

    Arguments:
        header (str): Header of the column of the bands
        bands (list[tuple[float, object]]): Lower bounds and bands in descending order, the
            last band open below

    Returns:
        str: Table: the interval of the values of a band and the band

    Example:
        >>> print(scale_table("Norm", [(nextafter(7, inf), "above"), (5, "norm"), (0, "below")]))
        | Interval | Norm |
        |---|---|
        | (7, ∞) | above |
        | [5, 7] | norm |
        | (-∞, 5) | below |
    """
    rows = [f"| Interval | {header} |", "|---|---|"]
    upper = "∞)"
    bands = list(bands)
    for index, (value, label) in enumerate(bands):
        number, included = bound(value)
        lower = "(-∞" if index == len(bands) - 1 else f"{'[' if included else '('}{number:g}"
        rows.append(f"| {lower}, {upper} | {label} |")
        upper = f"{number:g}{')' if included else ']'}"
    return "\n".join(rows)


def readability_scales() -> str:
    """
    Scales of the interpretation of the readability metrics of enTS

    Description:
        The school stages and reader ages of the grade formulas and the consensus
        grade, the bands of the reading ease with the grade the consensus takes from
        it, the bands of Dale-Chall, LIX and RIX and the norms of the school
        stages by genre - by the data of enTS (LEVEL_NORMS and the scales of
        ReadabilityStats)

    Returns:
        str: Markdown text
    """
    load_ents()
    from ents import ReadabilityStats
    from ents.constants import (
        LEVEL_NORMS,
        LEVEL_NORMS_DESC,
        READABILITY_GRADE_STATS,
        READABILITY_STATS_DESC,
    )

    formulas = ", ".join(READABILITY_STATS_DESC[name] for name in READABILITY_GRADE_STATS)
    scales = ReadabilityStats.level_scales
    levels = ReadabilityStats.grade_age_levels
    grades = ["| Years of schooling | Stage | Age |", "|---|---|---|"]
    grades += [
        f"| {f'up to {last}' if index == 0 else f'{first}-{last}'} | {stage} | {age} |"
        for index, (first, last, stage, age) in enumerate(levels)
    ]
    grades.append(f"| over {levels[-1][1]} | {' | '.join(ReadabilityStats.postgraduate_level)} |")
    sections = [
        "# Readability scales of enTS",
        "## Grade and reader age",
        f"The grade formulas ({formulas}) and the consensus grade give the years of schooling "
        "needed to understand the text. The number is rounded half up (6.5 - to 7), a value "
        "below 1 counts as the first stage, and it is read by the stages of the school of the "
        "United States:",
        "\n".join(grades),
        f"## {READABILITY_STATS_DESC['flesch_reading_ease']}",
        "Nominally from 0 to 100, the higher the easier the text:",
        scale_table("Level", scales["flesch_reading_ease"]),
        "The consensus grade takes the years of schooling from the reading ease by another table:",
        scale_table("Grade in the consensus", ReadabilityStats.reading_ease_grades),
        f"## {READABILITY_STATS_DESC['dale_chall']}",
        scale_table("Grades", scales["dale_chall"]),
        f"## {READABILITY_STATS_DESC['lix']}",
        scale_table("Texts", scales["lix"]),
        f"## {READABILITY_STATS_DESC['rix']}",
        scale_table("Grade", scales["rix"]),
        "## Norms of the school stages",
        "The features level_* of the group readability are compared with the quartiles q1-q3 of "
        "the texts of a genre (norms_genre) that the pupils of a stage read (reader_grade): "
        "below q1 - below the norm of the stage, above q3 - above it. A stage that is not in "
        "the table has no norms.",
    ]
    stages = {first: stage for first, _, stage, _ in levels}
    features = " | ".join(f"{title} (level_{name})" for name, title in LEVEL_NORMS_DESC.items())
    for genre, title in NORMS_GENRES.items():
        rows = [f"| Stage | {features} |", "|---" * (len(LEVEL_NORMS_DESC) + 1) + "|"]
        rows += [
            f"| {stages[first]} | "
            + " | ".join("{}-{}".format(*norms[name]) for name in LEVEL_NORMS_DESC)
            + " |"
            for first, norms in LEVEL_NORMS[genre].items()
        ]
        sections += [f"### {genre}: {title}", "\n".join(rows)]
    sections.append(
        "The other metrics of the group have no scale: their descriptions in analyze_text say "
        "how to read them."
    )
    return "\n\n".join(sections) + "\n"


def style_norms() -> str:
    """
    Norms of plain English the statistics of the groups style and syntax are read by

    Returns:
        str: Markdown text
    """
    load_ents()
    from ents import StyleStats, SyntaxStats

    sections = [
        "# Norms of plain English of enTS",
        "The advice of the Plain English Campaign: an average sentence of 15 to 20 words and 80 "
        "to 90% of the verbs in the active. The norms are for the averages of a text that informs "
        "the reader, not for its every sentence, and not for fiction and verse.",
    ]
    for group, stats in (("style", StyleStats), ("syntax", SyntaxStats)):
        for name, bands in stats.level_scales.items():
            sections += [
                f"## {name} (group {group}): {stats.stats_desc[name]}",
                scale_table("Reading", bands),
            ]
    sections.append(
        "The other statistics of the two groups have no norms, the markers of the administrative "
        "style and the metrics of the SEO services among them: compare them between texts of one "
        "kind."
    )
    return "\n\n".join(sections) + "\n"


def data_status() -> str:
    """
    Which dictionaries of the server are downloaded

    Returns:
        str: Markdown text with the data directory, the state of the dictionaries and
            the command that downloads them if they are not downloaded or damaged
    """
    load_ents()
    dictionary = freq_dict()
    state, hint = "downloaded", ""
    if dictionary.filepath is None:
        state, hint = "not downloaded", f"{download_hint('the dictionaries')}. "
    elif freq_dict_damaged(dictionary):
        state, hint = "damaged", f"{download_hint('the dictionaries again', '--force')}. "
    rows = [
        "| Data | Groups and tools | State |",
        "|---|---|---|",
        f"| {FREQ_DICT_TITLE} | lexical, keyness | {state} |",
    ]
    return (
        "# Data of enTS-mcp\n\n"
        f"Data directory: {Settings.from_env().data_dir}\n\n"
        + "\n".join(rows)
        + f"\n\n{hint}The datasets of find_texts are in the resource ents://datasets.\n"
    )
