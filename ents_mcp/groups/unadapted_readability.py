from ..analysis import NO_WORDS_WARNING, Analysis, GroupResult, sentence_warnings, stat

HARDER = "the higher the harder the text"
# Language, readers and direction of the scale - by the enTS documentation of the formulas
UNADAPTED_NOTES = {
    "wiener_sachtextformel_1": f"German non-fiction, grade 4 to 15; {HARDER}",
    "wiener_sachtextformel_2": f"German non-fiction, grade 4 to 15; {HARDER}",
    "wiener_sachtextformel_3": f"German non-fiction, grade 4 to 15; {HARDER}",
    "wiener_sachtextformel_4": f"German non-fiction, grade 4 to 15; {HARDER}",
    "dickes_steiwer": "German, without syllables; it subtracts the type-token ratio, which "
    "falls as the text grows, so the value grows with the length of the text and compares "
    "texts of one length; the higher the easier the text",
    "gulpease": "Italian, by letters, 0 to 100 for most texts; the higher the easier the text",
    "fucks": f"German, syllables per sentence; {HARDER}",
}


def unadapted_readability_group(analysis: Analysis) -> GroupResult:
    """
    Readability formulas of other languages with their original coefficients

    Description:
        The metrics of UnadaptedReadabilityStats of enTS: the formulas of German
        and Italian are computed on the letters and syllables of English words
        without calibration. The values compare English texts with each
        other and with other tools, but give no English grade and have no
        interpretation by a scale. Numbers are not counted as words, as in the
        group readability: a number has no syllables

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of the enTS metric - its value and
            description; warnings

    Example:
        >>> stats, _ = unadapted_readability_group(Analysis("The dog eats meat. The girl plays."))
        >>> stats["gulpease"]["value"]
        137.6
    """
    from ents import UnadaptedReadabilityStats
    from ents.exceptions import SourceError

    try:
        urs = UnadaptedReadabilityStats(analysis.text, filter_nums=True)
    except SourceError:
        return {}, [NO_WORDS_WARNING.format(group="unadapted_readability")]
    return {
        name: stat(value, f"{urs.stats_desc[name]}: {UNADAPTED_NOTES[name]}")
        for name, value in urs.get_stats().items()
    }, [
        "The formulas of unadapted_readability were made for German and Italian: they give no "
        "English grade, the values compare English texts with each other",
        *sentence_warnings(urs.bs.n_words / urs.bs.n_sents, UNADAPTED_NOTES),
    ]
