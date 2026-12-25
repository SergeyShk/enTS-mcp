from typing import Any

from ..analysis import Analysis, GroupResult, reason_warnings, stat

# Notes to the descriptions of enTS where the name alone does not say how to read a metric
PHON_NOTES = {
    "p_vowels": "the diphthongs (time, now) included, among the sounds",
    "p_sonorants": "m, n, l, r, w, the ng of sing and the y of yes among the sounds",
    "p_voiced": "b, d, g, v, z, the th of this, the s of measure and the j of joy among the sounds",
    "p_voiceless": "p, t, k, f, s, h, the th of thing, sh and ch among the sounds",
    "p_heavy_clusters": "among the runs of consonant sounds inside a word, single consonants "
    "included",
    "hiatuses_per_word": "two vowel sounds next to each other in a word (poet, create, radio); "
    "a diphthong is one vowel",
    "cv_entropy": "the higher, the more varied the phonetic shape of the words",
    "hardness": "voiceless obstruents to vowels and sonorants; the higher, the harder the sound",
    "alliteration": "windows of {window} words with a repeated consonant sound against a random "
    "order of the words: about 1 - as in a random order, well above 1 - alliteration",
    "assonance": "the same for the vowels: about 1 - as in a random order, well above 1 - "
    "assonance",
    "p_junction_hiatus": "a junction is two words of a sentence with only spaces between them, "
    "with a hiatus when the first ends and the second starts with a vowel sound (the apple); "
    "from 0 to 1",
    "p_junction_clusters": "consonants of the end of the first word and the start of the "
    "second (next street); from 0 to 1",
    "p_open_syllables": "syllables ending in a vowel sound, from 0 to 1",
}
JUNCTION_REASON = "the text has no two words with sounds in a row without a sign or a line break"
REPETITION_REASON = (
    "the text is shorter than the window or no such sound occurs in two of its words"
)
PHON_REASONS = {
    "p_junction_hiatus": JUNCTION_REASON,
    "p_junction_clusters": JUNCTION_REASON,
    "alliteration": REPETITION_REASON,
    "assonance": REPETITION_REASON,
}
NO_SOUNDS_REASON = "the text has no sounds the metric is computed from; numbers have none"


def phon_group(analysis: Analysis) -> GroupResult:
    """
    Phonostatistics of a text

    Description:
        The metrics of PhonStats of enTS by the transcription of the words in the
        American pronunciation of the CMU dictionary; a word out of it is read by
        its letters. The description of enTS gets a note where the name alone
        does not say how to read the metric. The metrics undefined on the text (a
        text shorter than the window of the alliteration, no sound in two words
        of the text, no junctions of words, numbers only) are None and listed in
        warnings by reason

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of an enTS metric - its value and
            description; warnings

    Raises:
        SourceError: If the text has no words

    Example:
        >>> stats, warnings = phon_group(Analysis("The cat saw me"))
        >>> stats["p_vowels"]["value"], stats["p_open_syllables"]["value"]
        (0.4444, 0.75)
    """
    from ents import PhonStats

    ps = PhonStats(analysis.text)
    stats: dict[str, Any] = {}
    for name, value in ps.get_stats().items():
        note = PHON_NOTES.get(name, "").format(window=ps.window_len)
        stats[name] = stat(value, ": ".join(filter(None, (ps.stats_desc[name], note))))
    return stats, reason_warnings(stats, PHON_REASONS, NO_SOUNDS_REASON)
