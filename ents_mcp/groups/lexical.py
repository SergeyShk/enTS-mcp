from typing import Any

from ..analysis import (
    NO_WORDS_WARNING,
    Analysis,
    GroupResult,
    StatsWarning,
    reason_warnings,
    stat,
)
from ..data import (
    FREQ_DICT_TITLE,
    damaged_warning,
    dicts_dir,
    freq_dict,
    freq_dict_damaged,
    missing_warning,
)

CONTENT_WORDS = "nouns, proper nouns, adjectives, verbs and adverbs"
BAND_NOTE = (
    "words whose lemma is among the {top} most frequent lemmas of Google Books Ngram by the "
    "list embedded in enTS, from 0 to 1"
)
# Notes to the descriptions of enTS: what a metric is computed by and how to read it
LEXICAL_NOTES = {
    "coverage": "by the dictionary of Google Books Ngram (American books of 1980-2019, 90,359 "
    "lemmas; a British spelling, colour, looks rarer than it is), from 0 to 1; the mean frequency, range and dispersion are taken only over "
    "the words found",
    "mean_ipm": "occurrences of the lemma per million words of the corpus, mean over the "
    "words found; the lower, the rarer the words; the function words set it (the - 61,000)",
    "mean_ipm_content": f"the same among the {CONTENT_WORDS}",
    "mean_log_ipm": "mean decimal logarithm of the ipm of the words found, less dependent "
    "on the most frequent words",
    "mean_log_ipm_content": f"the same among the {CONTENT_WORDS}",
    "mean_range": "in how many years of 40 the lemma occurs in the books, mean over the "
    "words found; the lower, the more specialized the vocabulary",
    "mean_dispersion": "evenness of the use of the lemma over the years (Juilland's D, "
    "from 0 to 100), mean over the words found",
    "surprisal": "mean surprise of a word by the frequencies of the dictionary (unigram "
    "model), a word out of the dictionary gets its lowest frequency; the higher, the "
    "rarer the words",
    "perplexity": "2 to the power of the surprisal",
    "p_top1000": BAND_NOTE.format(top="1000"),
    "p_top2000": BAND_NOTE.format(top="2000"),
    "p_top5000": BAND_NOTE.format(top="5000"),
    "p_top10000": BAND_NOTE.format(top="10,000"),
    "p_beyond_top10000": "the rest of the words, the words out of the list included (most "
    "names of people and places among them), from 0 to 1; these shares leave out the "
    "abbreviations and the words of one or two letters that are not in the list",
    "lexical_density": f"share of the {CONTENT_WORDS} among the words, from 0 to 1; "
    "auxiliaries and demonstratives are not content words",
    "p_proper_nouns": "names of people, places and organizations and the titles before them "
    "(Mr., Dr.) by the analysis of enMorph in the context of the sentence, from 0 to 1",
    "p_abbreviations": "words with the period of an abbreviation (Mr., vol., U.S., p.m.) "
    "and initials among the words, from 0 to 1; acronyms (NASA) are none",
}
NOT_FOUND_REASON = "no word of the text is found in the frequency dictionary"
CONTENT_NOT_FOUND_REASON = "no content word of the text is found in the frequency dictionary"
LEXICAL_REASONS = {
    "mean_ipm": NOT_FOUND_REASON,
    "mean_log_ipm": NOT_FOUND_REASON,
    "mean_range": NOT_FOUND_REASON,
    "mean_dispersion": NOT_FOUND_REASON,
    "mean_ipm_content": CONTENT_NOT_FOUND_REASON,
    "mean_log_ipm_content": CONTENT_NOT_FOUND_REASON,
}


def lexical_group(analysis: Analysis) -> GroupResult:
    """
    Lexical sophistication of a text by the frequencies of English

    Description:
        The metrics of LexicalStats of enTS in the manner of TAALES: how rare
        the words of the text are against the language. The frequency, range,
        dispersion, surprisal and the share of the words found are computed
        by the frequency dictionary of Google Books Ngram, the shares of the
        frequency bands, the lexical density and the shares of the proper nouns
        and abbreviations - by the embedded list of the 10,000 most frequent
        lemmas and the analysis of enMorph in the context of the sentence.
        Without the dictionary downloaded the metrics by the dictionary are
        None, and a warning tells how to download it. Numbers are not words:
        a text without other words gets an empty group with a warning, while
        the other groups of the call are computed

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of an enTS metric - its value and
            description; warnings

    Example:
        >>> stats, warnings = lexical_group(Analysis("The cat watched the birds"))
        >>> stats["p_top1000"]["value"], stats["lexical_density"]["value"]
        (0.6, 0.6)
    """
    from ents import LexicalStats
    from ents.exceptions import DatasetNotFoundError, SourceError

    dictionary = freq_dict()
    damaged = freq_dict_damaged(dictionary)
    if damaged:
        # In an empty directory: the metrics by the dictionary are not computed, as without it
        dictionary = type(dictionary)(data_dir=dicts_dir() / "damaged")
    try:
        ls = LexicalStats(analysis.text, freq_dict=dictionary)
    except SourceError:
        return {}, [NO_WORDS_WARNING.format(group="lexical")]
    stats: dict[str, Any] = {}
    missing = []
    for name, title in ls.stats_desc.items():
        try:
            value = getattr(ls, name)
        except DatasetNotFoundError:
            value = None
            missing.append(name)
        stats[name] = stat(value, ": ".join(filter(None, (title, LEXICAL_NOTES.get(name)))))
    warnings = []
    if missing:
        message = damaged_warning if damaged else missing_warning
        template = message(FREQ_DICT_TITLE, "the metrics {names} are not computed")
        warnings.append(StatsWarning(template, missing))
    computed = {name: item for name, item in stats.items() if name not in missing}
    return stats, warnings + reason_warnings(computed, LEXICAL_REASONS)
