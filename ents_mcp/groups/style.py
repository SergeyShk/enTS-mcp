from collections import Counter

from ..analysis import (
    Analysis,
    GroupResult,
    StatsWarning,
    reason_warnings,
    sentence_warnings,
    stat,
)

MIN_WORDS = 200
MAX_WORDS = 1000
TOP_FOUND = 20
SEO_METRICS = ("classic_nausea", "academic_nausea", "water", "spam", "zipf_naturalness")

OFFICIALESE = "a marker of the administrative style the guides to plain English warn about"
# Notes to the descriptions of enTS: what a metric computes
STYLE_NOTES = {
    "classic_nausea": "square root of the occurrences of the most frequent word form; grows "
    "with the length of the text",
    "academic_nausea": "share of the occurrences of the {top_n} most frequent significant "
    "word forms (nausea_words) among all the words",
    "water": "share of the words without content - articles, pronouns, prepositions, "
    "conjunctions, auxiliaries, interjections, adverbs such as here, now, very - and of the "
    "one-word parenthetical expressions (however); high in English by its grammar alone: 41% "
    "in the news and 61% in the conversations of the treebank GUM (medians)",
    "spam": "share of the repetitions - the occurrences of a word form but the first; grows "
    "with the length of the text",
    "zipf_naturalness": "agreement of the frequencies of the {top_n} most frequent word forms "
    "with Zipf's law",
    "verbal_nouns": "nouns in -tion, -sion, -ment, -ance, -ence (decision, payment) and the "
    "nouns of a verb with another suffix or without one (approval, use), by lemma, without the "
    f"frequent nouns of other origins (station, moment); hidden verbs, {OFFICIALESE}. The "
    "suffix also catches rarer nouns that come from no verb (pigment, parchment): sift them "
    "out of found",
    "compound_prepositions": "prior to, in accordance with, for the purpose of and the like; "
    f"{OFFICIALESE}",
    "parentheticals": "however, for example, in other words and the like; those with another "
    "use inside a clause (finally, after all) only between punctuation marks",
    "cliches": "in the event that, take action to, utilize, hereby and the like with the forms "
    f"of their verbs; {OFFICIALESE}",
    "mean_sentence_len": "read by the advice of the Plain English Campaign, an average of 15 "
    "to 20 words: up to 20 is plain English; a norm of texts that inform, not of fiction and verse",
}
FOUND_NOTE = (
    "count - the number of occurrences, found - the words and phrases found with their "
    "frequencies (up to {top} most frequent)"
)
STYLE_REASONS = {
    "zipf_naturalness": "every word of the text occurs once or the text repeats one word",
    "verbal_nouns": "the text has no common nouns",
}


def style_group(analysis: Analysis) -> GroupResult:
    """
    SEO metrics of style, markers of the administrative style and the sentence length

    Description:
        The metrics of StyleStats of enTS over the word forms in lower case,
        without lemmatization; the description of enTS gets a note on what the
        metric computes. The interpretation is given by enTS (describe): the mean
        length of a sentence is read by the norm of plain English, the SEO
        metrics have no norms for English. The markers of the administrative
        style also give the number of occurrences and the words and phrases found
        (StyleStats.markers). The group adds the number of words, the most
        frequent word forms, which the classic nausea and the naturalness by
        Zipf's law are computed from, and the most frequent significant word
        forms, which the academic nausea is computed from
        (StyleStats.nausea_words). A text shorter than 200 or longer than 1000
        words gets a warning: the metrics of the SEO services are meant for
        texts of several hundred words, and the classic nausea and the spam
        grow with the length of the text

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of an enTS metric - its value,
            interpretation and description; warnings

    Raises:
        SourceError: If the text has no words

    Example:
        >>> text = "Prior to the meeting, please utilize the attached form."
        >>> stats, warnings = style_group(Analysis(text))
        >>> stats["compound_prepositions"]["found"], stats["cliches"]["found"]
        ({'prior to': 1}, {'utilize': 1})
    """
    from ents import StyleStats

    ss = StyleStats(analysis.source)
    n_words = len(ss.words)
    found = ss.markers()
    stats = {
        "n_words": stat(n_words, "Number of words the metrics are computed over"),
        "top_words": stat(
            dict(Counter(ss.words).most_common(ss.top_n)),
            f"{ss.top_n} most frequent word forms with their frequencies: the naturalness "
            "by Zipf's law is computed from them, the classic nausea from the first one",
        ),
        "nausea_words": stat(
            ss.nausea_words(),
            f"{ss.top_n} most frequent significant word forms with their frequencies, without "
            "articles, prepositions, conjunctions, pronouns and other stopwords: the academic "
            "nausea is computed from them",
        ),
    }
    for name, value in ss.get_stats().items():
        note = STYLE_NOTES.get(name, "").format(top_n=ss.top_n)
        details = None
        if name in found:
            note += "; " + FOUND_NOTE.format(top=TOP_FOUND)
            counts = Counter(found[name])
            details = {"count": len(found[name]), "found": dict(counts.most_common(TOP_FOUND))}
        description = ": ".join(filter(None, (ss.stats_desc[name], note)))
        stats[name] = stat(value, description, interpretation=ss.describe(name), details=details)
    warnings = sentence_warnings(ss.mean_sentence_len, ["mean_sentence_len"])
    if n_words < MIN_WORDS:
        warnings.append(
            StatsWarning(
                f"Words in the text: {n_words}, fewer than {MIN_WORDS}. The SEO metrics are meant "
                "for texts of several hundred words: on a short text the nausea, the spam and the "
                "naturalness by Zipf's law are uninformative",
                SEO_METRICS,
            )
        )
    elif n_words > MAX_WORDS:
        warnings.append(
            StatsWarning(
                f"Words in the text: {n_words}, more than {MAX_WORDS}. The classic nausea and the "
                "spam grow with the length of the text: compare them only between texts of "
                "a similar length",
                ("classic_nausea", "spam"),
            )
        )
    return stats, warnings + reason_warnings(stats, STYLE_REASONS)
