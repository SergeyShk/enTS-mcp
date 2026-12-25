from ..analysis import Analysis, GroupResult, stat

BASIC_STATS = {
    "n_sents": "Sentences that contain words",
    "n_words": "Words, numbers included; numbers and words without vowels (km, hmm), but not "
    "abbreviations in capitals (NHS), have 0 syllables, so they are neither simple nor complex, "
    "neither monosyllabic nor polysyllabic",
    "n_unique_words": "Unique words, case ignored; share of all words",
    "n_long_words": "Long words, {long_letters} or more letters; share of all words",
    "n_complex_words": "Complex words, {complex_syllables} or more syllables; share of all words",
    "n_simple_words": "Simple words, 1 to {simple_syllables} syllables; share of all words",
    "n_monosyllable_words": "Monosyllabic words; share of all words",
    "n_polysyllable_words": "Polysyllabic words, 2 or more syllables; share of all words",
    "n_chars": "Characters without line breaks",
    "n_letters": "Letters; share of all characters",
    "n_spaces": "Spaces and tabs; share of all characters",
    "n_syllables": "Syllables",
    "n_punctuations": "Punctuation marks and other signs and symbols (%, $, emoji); "
    "share of all characters",
    "letters_entropy": "Shannon entropy of the distribution of words by number of letters, "
    "bits; 0 - all words of one length, underestimated on a short text",
    "syllables_entropy": "Shannon entropy of the distribution of words by number of syllables, "
    "bits; 0 - all words of one length, underestimated on a short text",
}
BASIC_DISTRIBUTIONS = {
    "c_letters": "Number of words by number of letters",
    "c_syllables": "Number of words by number of syllables",
    "c_punctuations": "Number of punctuation marks by type; other - other signs and symbols, "
    "emoji included",
}


def basic_group(analysis: Analysis) -> GroupResult:
    """
    Basic statistics of a text with their descriptions

    Description:
        The counts and the entropies of word lengths of BasicStats of enTS; a count
        of words or characters comes with its share of all words or all characters.
        The thresholds of long and complex words in the descriptions are those the
        values were computed with. The distributions are added by the setting
        distributions, their keys are strings, as in JSON; the punctuation types
        absent from the text are left out

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of the enTS statistic - its value, share
            and description; the group has no warnings

    Raises:
        SourceError: If the text has no words

    Example:
        >>> stats, warnings = basic_group(Analysis("The dog eats meat."))
        >>> stats["n_sents"]
        {'value': 1, 'description': 'Sentences that contain words'}
        >>> stats["n_long_words"]["share"]
        0.0
    """
    bs = analysis.basic
    stats = bs.get_stats()
    params = {
        "long_letters": bs.long_word_letter_factor,
        "complex_syllables": bs.complex_syl_factor,
        "simple_syllables": bs.complex_syl_factor - 1,
    }
    result = {
        name: stat(stats[name], description.format(**params), share=stats.get("p" + name[1:]))
        for name, description in BASIC_STATS.items()
    }
    if analysis.options.distributions:
        for name, description in BASIC_DISTRIBUTIONS.items():
            counts = {str(key): count for key, count in stats[name].items() if count}
            result[name] = {"value": counts, "description": description}
    return result, []
