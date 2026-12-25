from ..analysis import Analysis, GroupResult, stat, undefined_warnings

MIN_WORDS = 50
STABLE_WORDS = 200

DIVERSITY_STATS = {
    "ttr": "Share of unique words (TTR); falls as the text grows, texts of different lengths "
    "are not compared by it",
    "rttr": "Guiraud's TTR: unique words over the square root of the number of words; depends "
    "on the text length",
    "cttr": "Carroll's TTR: unique words over the square root of twice the number of words; "
    "depends on the text length",
    "httr": "Herdan's TTR: logarithm of the number of unique words over the logarithm of the "
    "number of words; depends on the text length",
    "sttr": "Summer's TTR: double decimal logarithm of the unique words over the double "
    "logarithm of the words; depends on the text length",
    "mttr": "Maas index by decimal logarithms; the lower the richer the vocabulary; unstable on short texts",
    "dttr": "Dugast's U by decimal logarithms, the inverse of the Maas index; the higher the richer the vocabulary",
    "mattr": "Mean TTR in a moving window of {window} words (MATTR); stable on texts of 50-200 "
    "words and more",
    "msttr": "Mean TTR over segments of {window} words (MSTTR); does not depend on the text "
    "length, an incomplete last segment is dropped",
    "mtld": "Mean length of a segment over which TTR falls to {threshold} (MTLD), in words; the "
    "higher the richer the vocabulary; stable on texts of 50-200 words and more",
    "mamtld": "MTLD in a moving window (MA-MTLD), in words; unstable on short texts",
    "mtldw": "MTLD with the text wrapped around (MTLD-W), in words; unstable on texts shorter "
    "than 100 words",
    "hdd": "Expected TTR of a random sample of {sample} words (HD-D), 0 to 1; stable on texts "
    "of 50-200 words and more, undefined on texts shorter than 50 words",
    "simpson_index": "Simpson's index: probability that two random words of the text are the "
    "same; the lower the richer the vocabulary",
    "inverse_simpson_index": "Inverse Simpson's index; the higher the richer the vocabulary",
    "gini_simpson_index": "Gini-Simpson index, one minus Simpson's index; the higher the "
    "richer the vocabulary",
    "hapax_index": "Honoré's hapax index by the share of words met once; the higher the richer "
    "the vocabulary",
    "yule_k": "Yule's characteristic K; the lower the richer the vocabulary; in theory does "
    "not depend on the text length",
    "yule_i": "Yule's inverse characteristic I; the higher the richer the vocabulary",
    "herdan_vm": "Herdan's Vm; the lower the richer the vocabulary; in theory does not depend "
    "on the text length",
    "sichel_s": "Sichel's S: share of the words met twice among the unique words; stable on "
    "texts of different lengths",
    "michea_m": "Michéa's M, the inverse of Sichel's S; undefined without words met twice",
    "brunet_w": "Brunet's W; usually 10 to 20, the lower the richer the vocabulary",
    "dugast_k": "Dugast's k: decimal logarithm of the number of unique words over the double "
    "logarithm of the number of words",
    "baayen_p": "Baayen's P: share of the words met once among all words - the probability "
    "of meeting a new word",
    "orlov_z": "Orlov's Z: text length in words at which Zipf's law best describes its "
    "vocabulary; the higher the richer the vocabulary; on texts shorter than about ten "
    "thousand words it is unstable and grows with the length, texts of one length are compared",
    "hapax_ratio": "Share of the words met once among the unique words",
    "alpha2": "Evert's α₂: one minus twice the ratio of the words met twice to those met "
    "once; undefined without words met once",
    "entropy": "Shannon entropy of the word distribution, bits; the higher the more varied "
    "the text",
    "evenness": "Evenness: the entropy divided by the largest possible one, 0 to 1",
    "perplexity": "Perplexity: two to the power of the entropy, the number of equally likely "
    "words with the same entropy",
    "zipf_alpha": "Slope of Zipf's law; about 1 for natural texts, the law describes large "
    "corpora, on short texts the value is unstable",
    "heaps_beta": "Exponent of Heaps' law; 0.6 to 0.9 for a single text, needs hundreds of words",
    "burstiness": "Burstiness of the words met {burst_freq} or more times (Kim and Jo), "
    "averaged over the words: -1 - the word comes at equal intervals, about 0 - at random "
    "places, up to 1 - in bursts; on a short text these are mostly function words, the value "
    "grows with the text length",
}
UNDEFINED_REASON = (
    "the formula of the measure is undefined on such a word distribution: too few words, "
    "no repetitions or no words met once or twice"
)


def diversity_group(analysis: Analysis) -> GroupResult:
    """
    Lexical diversity measures of a text with their descriptions

    Description:
        The measures of DiversityStats of enTS over the word forms in lower case;
        the description of a measure says in which direction the richness of the
        vocabulary grows and how the measure behaves on texts of different
        lengths, where the documentation of enTS or anyTS says so. By Zenker and
        Kyle (2021) MATTR, MTLD and HD-D are stable on texts of 50-200 words and
        more, so a text shorter than 200 words gets a warning. The measures
        undefined on the text (nan or infinity) are given as None and listed in
        the warnings

    References:
        https://doi.org/10.1016/j.asw.2020.100505

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of the enTS measure - its value and
            description; warnings

    Raises:
        SourceError: If the text has no words

    Example:
        >>> stats, warnings = diversity_group(Analysis("The dog eats meat, and the cat eats fish."))
        >>> stats["ttr"]["value"], stats["hdd"]["value"]
        (0.7778, None)
    """
    from anyts.constants import BURSTINESS_MIN_FREQ
    from ents import DiversityStats

    ds = DiversityStats(analysis.text)
    values = ds.get_stats()
    params = {
        "window": ds.mattr_window_len,
        "threshold": ds.mtld_threshold,
        "sample": ds.hdd_sample_size,
        "burst_freq": BURSTINESS_MIN_FREQ,
    }
    stats = {
        name: stat(values[name], description.format(**params))
        for name, description in DIVERSITY_STATS.items()
    }
    warnings = length_warnings(len(ds.words))
    others = {name: item for name, item in stats.items() if name != "burstiness"}
    warnings += undefined_warnings(others, UNDEFINED_REASON)
    warnings += undefined_warnings(
        {"burstiness": stats["burstiness"]},
        f"the text has no words met {BURSTINESS_MIN_FREQ} or more times",
    )
    return stats, warnings


def length_warnings(n_words: int) -> list[str]:
    """
    Warning about a text too short for the lexical diversity measures

    Arguments:
        n_words (int): Number of words of the text

    Returns:
        list[str]: Warning or an empty list

    Example:
        >>> length_warnings(30)[0][:24], length_warnings(500)
        ('Words in the text: 30, f', [])
    """
    if n_words < MIN_WORDS:
        return [
            f"Words in the text: {n_words}, fewer than {MIN_WORDS}: the lexical diversity "
            "measures are unstable on such a text, texts cannot be compared by them"
        ]
    if n_words < STABLE_WORDS:
        return [
            f"Words in the text: {n_words}, fewer than {STABLE_WORDS}. By Zenker and Kyle "
            f"(2021) MATTR, MTLD and HD-D are stable on texts of {MIN_WORDS}-{STABLE_WORDS} "
            "words and more, while MA-MTLD, MTLD-W and the Maas index are unstable on short "
            "texts: compare texts by MATTR, MTLD and HD-D"
        ]
    return []
