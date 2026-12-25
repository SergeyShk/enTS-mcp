from typing import Any

from ..analysis import Analysis, GroupResult, clean, reason_warnings, stat

# Names of the bases of the shares (MORPHOLOGY_MARKERS_BASE of enTS) for the warnings
MARKER_BASES = {
    "finite_forms": "finite forms",
    "verb_forms": "verb forms",
    "adverbs": "adverbs",
}
ING_NOTE = (
    "a form in -ing is a gerund or a participle by the annotation of Universal Dependencies; "
    "the gerund clauses of the group syntax read it by its place in the sentence"
)
# What the shares count, by the enTS documentation
MARKER_NOTES = {
    "p_modal": "can, could, may, might, must, ought, shall, should, will, would and their "
    "contracted forms",
    "p_gerund": ING_NOTE,
    "p_participle": ING_NOTE,
    "p_passive_participles": "was built",
    "p_be": "a copula or an auxiliary",
    "p_contracted": "it's, don't, let's; cannot and a possessive (Mary's) are none",
    "p_ly_adverbs": "without those with the form of their adjective (only, early, daily)",
}


def morph_group(analysis: Analysis) -> GroupResult:
    """
    Morphological profile of a text: parts of speech, grammatical features and shares of forms

    Description:
        The features of MorphStats of enTS by the analysis of enMorph in the
        context of the sentence. The value of a feature is the number of words
        with each of its values in decreasing order, with the labels of the
        values of enTS, the share is taken of all the words; the words without
        the feature are not counted. The shares of the forms are get_markers;
        a share without the forms it is taken of (its base MORPHOLOGY_MARKERS_BASE
        of enTS: finite forms, verb forms, adverbs) is None and listed in a warning

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of an enTS feature or share - value,
            share and description; warnings

    Raises:
        SourceError: If the text has no words

    Example:
        >>> stats, warnings = morph_group(Analysis("The old house by the river."))
        >>> stats["pos"]["value"], stats["pos"]["share"]["Adjective"]
        ({'Determiner': 2, 'Noun': 2, 'Adjective': 1, 'Adposition': 1}, 0.1667)
        >>> stats["p_modal"]["value"], len(warnings)
        (None, 3)
    """
    from ents import MorphStats
    from ents.constants import MORPHOLOGY_MARKERS_BASE

    ms = MorphStats(analysis.text)
    n_words = len(ms.words)
    result: dict[str, Any] = {}
    for name, counts in ms.get_stats(filter_none=True).items():
        ranked = [
            (ms.value_desc(name, code), count)
            for code, count in sorted(counts.items(), key=lambda item: -item[1])
        ]
        result[name] = {
            "value": dict(ranked),
            "share": {label: clean(count / n_words) for label, count in ranked},
            "description": f"{ms.stats_desc[name]}: number of words with each value and their "
            "share of all the words; the words of a contraction are counted apart (do, n't)",
        }
    markers = {
        name: stat(
            share,
            f"{ms.markers_desc[name]}, "
            + "; ".join(filter(None, ("from 0 to 1", MARKER_NOTES.get(name)))),
        )
        for name, share in ms.get_markers().items()
    }
    reasons = {
        name: f"the text has no {MARKER_BASES[base]}, of which the share is taken"
        for name, base in MORPHOLOGY_MARKERS_BASE.items()
    }
    return result | markers, reason_warnings(markers, reasons)
