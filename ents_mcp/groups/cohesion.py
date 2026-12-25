from ..analysis import OTHER_REASON, Analysis, GroupResult, reason_warnings, stat

# Definitions of the metrics table of the enTS documentation where the short description is not enough
COHESION_NOTES = {
    "noun_overlap_adjacent": "share of the pairs of adjacent sentences with a shared noun",
    "noun_overlap_all": "share of all the pairs of sentences with a shared noun",
    "argument_overlap_adjacent": "share of the pairs of adjacent sentences with a shared noun "
    "or pronoun",
    "argument_overlap_all": "share of all the pairs of sentences with a shared noun or pronoun",
    "content_overlap_adjacent": "share of the pairs of adjacent sentences with a shared "
    "content word",
    "content_overlap_all": "share of all the pairs of sentences with a shared content word",
    "content_overlap_prop_adjacent": "mean share of the shared content words (Dice) over the "
    "pairs of adjacent sentences",
    "content_overlap_prop_all": "mean share of the shared content words (Dice) over all the "
    "pairs of sentences",
    "noun_overlap_2_sent": "share of the nouns of a sentence repeated in one of the next two "
    "sentences",
    "argument_overlap_2_sent": "share of the nouns and pronouns of a sentence repeated in one "
    "of the next two sentences",
    "content_overlap_2_sent": "share of the content words of a sentence repeated in one of the "
    "next two sentences",
    "noun_overlap_para": "share of the nouns of a paragraph ({paragraph}) repeated in the next "
    "paragraph",
    "argument_overlap_para": "share of the nouns and pronouns of a paragraph ({paragraph}) "
    "repeated in the next paragraph",
    "content_overlap_para": "share of the content words of a paragraph ({paragraph}) repeated "
    "in the next paragraph",
    "p_pronouns": "pronouns, the possessive ones (my) and the demonstrative determiners (this "
    "book) included, among the words",
    "p_demonstratives": "this, that, these, those, here, there, now and then among the words, "
    "without the linking that (I know that he left, the man that came) and the there of there "
    "is",
    "p_given": "share of the content words whose lemma was used before in the text; grows with "
    "the length of the text",
    "tense_repetition": "share of the pairs of adjacent sentences with the same dominant tense: "
    "present, past or future",
    "aspect_repetition": "share of the pairs of adjacent sentences with the same dominant "
    "aspect: simple, progressive, perfect or perfect progressive",
    "temporal_cohesion": "mean of the repetitions of the tense and of the aspect",
}
CONNECTOR_NOTES = {
    "connectors": "conjunctions and linking phrases of the dictionary of enTS (because, "
    "however, for example), found by the rules of their context; the word and counts in every "
    "coordination, of phrases too (bread and butter)",
    "connectors_inter": "at the start of a sentence (However, As a result, But, Because), "
    "except the subordinators whose clause or phrase belongs to the same sentence (When he "
    "came, Despite the rain)",
    "connectors_intra": "all the others - inside a sentence (he, however, left) and the "
    "subordinators at its start (When he came)",
    "connectors_causal": "because, so, therefore; since is counted here whatever its meaning",
    "connectors_adversative": "but, however, on the other hand",
    "connectors_concessive": "although, even if, despite, nevertheless",
    "connectors_temporal": "when, then, after; while is counted here whatever its meaning",
    "connectors_additive": "and, also, moreover; firstly, secondly and thirdly included",
    "connectors_conditional": "if, unless, as long as, otherwise",
    "connectors_reformulative": "that is, in other words, in fact; for example included",
    "connectors_primary": "conjunctions, conjunctive phrases and adverbs (because, as soon as, "
    "however)",
    "connectors_secondary": "the other phrases (as a result, for example)",
}
OVERLAP_REASON = "the overlaps are computed over pairs of sentences, and the text has one sentence"
FEW_SENTS_REASON = (
    "the repetition in the next two sentences is computed for the sentences followed by two "
    "more, and the text has fewer than three sentences"
)
ONE_PARAGRAPH_REASON = (
    "the repetition in adjacent paragraphs is computed over pairs of paragraphs, and the text "
    "has one paragraph (a paragraph is {paragraph}; a paragraph without content words, such "
    "as the number of a chapter, joins its neighbour)"
)
PARAGRAPHS = {False: "a line of the text", True: "a part of the text between blank lines"}
OVERLAP_ITEMS = {
    "noun": "nouns",
    "argument": "nouns or pronouns",
    "content": "content words",
}
TEMPORAL_REASON = (
    "the text has no two adjacent sentences with finite verbs that have a tense and an aspect "
    "(can, may, must and the like have no tense)"
)
COHESION_REASONS = {
    "pronoun_noun_ratio": "the text has no nouns",
    "p_given": "the text has no content words",
    "tense_repetition": TEMPORAL_REASON,
    "aspect_repetition": TEMPORAL_REASON,
    "temporal_cohesion": TEMPORAL_REASON,
}


def cohesion_group(analysis: Analysis) -> GroupResult:
    """
    Cohesion statistics of a text in the manner of Coh-Metrix

    Description:
        The metrics of CohesionStats of enTS on the parsed text: the parts of
        speech, tense and aspect by enMorph in the context of the sentence, the
        connectors by the dictionary of enTS with its context rules, apart for
        the links between and inside sentences; a paragraph is a line of the
        text, and with blank_lines - a part of the text between blank lines. The
        overlaps and shares of pairs lie from 0 to 1. The metrics undefined on
        the text are None and listed in warnings by reason: one sentence, fewer
        than three sentences, one paragraph, no nouns or content words, no finite
        verbs with a tense and an aspect in adjacent sentences

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of an enTS metric - its value and
            description; warnings

    Raises:
        SourceError: If the text has no words

    Example:
        >>> stats, warnings = cohesion_group(Analysis("The dog eats. The dog sleeps."))
        >>> stats["noun_overlap_adjacent"]["value"]
        1.0
    """
    from ents import CohesionStats

    blank_lines = analysis.options.blank_lines
    paragraph = PARAGRAPHS[blank_lines]
    cs = CohesionStats(analysis.document, blank_lines=blank_lines)
    stats = {}
    reasons = {}
    for name, value in cs.get_stats().items():
        description = cs.stats_desc[name]
        if name in COHESION_NOTES:
            note = COHESION_NOTES[name].format(paragraph=paragraph)
            description = f"{description}: {note}, from 0 to 1"
        elif name in CONNECTOR_NOTES:
            description = f"{description}: {CONNECTOR_NOTES[name]}"
        stats[name] = stat(value, description)
        kind = OVERLAP_ITEMS.get(name.split("_")[0])
        if name.endswith("_2_sent"):
            reasons[name] = (
                FEW_SENTS_REASON
                if cs.n_sents < 3
                else f"the sentences of the text but the last two have no {kind}"
            )
        elif name.endswith("_para"):
            reasons[name] = (
                ONE_PARAGRAPH_REASON.format(paragraph=paragraph)
                if cs.n_paragraphs < 2
                else f"the paragraphs of the text but the last one have no {kind}"
            )
        elif "_overlap_" in name:
            reasons[name] = OVERLAP_REASON
        else:
            reasons[name] = COHESION_REASONS.get(name, OTHER_REASON)
    return stats, reason_warnings(stats, reasons)
