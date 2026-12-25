from collections import Counter
from string import ascii_uppercase
from typing import Any

from ..analysis import (
    NO_WORDS_WARNING,
    Analysis,
    GroupResult,
    reason_warnings,
    stat,
    undefined_warnings,
)

TOP_SCHEMES = 10
MAX_SCHEME = 32
UNRHYMED = "-"

# Notes to the descriptions of enTS: what a statistic computes
VERSE_NOTES = {
    "n_lines": "lines with English words; a title and the name of the author in the text count "
    "as lines too",
    "n_stanzas": "the stanzas are split by blank lines",
    "meter": "iambic, trochaic, anapestic, dactylic or amphibrachic - the one that fits the "
    "lines of the text best",
    "n_feet": "the most common number: an iambic meter of 5 feet is the iambic pentameter",
    "p_deviations": "inverted feet, missing and extra syllables, from 0 to 1; the first unstressed "
    "syllable that anapestic lines often lack, those of limericks above all, counts too",
    "p_pyrrhics": "an ictus is the strong place of a foot, from 0 to 1",
    "p_rhymed": "lines that rhyme with another line at most {window} lines away, across the "
    "stanzas, both lines of a pair counted, by the sounds of today's American pronunciation: "
    "a rhyme that history has broken may be missed; from 0 to 1",
    "p_masculine": "no syllables after the last strong place of the line, from 0 to 1",
    "p_feminine": "one syllable after the last strong place of the line, from 0 to 1",
    "p_dactylic": "two syllables after the last strong place of the line, from 0 to 1",
}
RHYME_SCHEMES = (
    "Most frequent rhyme schemes of the stanzas, up to {top}, with the number of stanzas each: "
    "the rhyming lines get one letter in the order of the rhymes of the stanza, an unrhymed "
    "line a hyphen (ABAB, -A-A); the letters start anew in every stanza, so the stanzas of one "
    "strophe share a scheme, and a letter met once is a line that rhymes with another stanza; a "
    f"scheme longer than {MAX_SCHEME} lines is cut with an ellipsis"
)
RHYMES = (
    "Number of the rhymed lines by the kind of the rhyme: perfect - the same sounds (day - "
    "May), imperfect - the same letters or near sounds (love - prove, heaven - given)"
)
STROPHES = (
    "Strophes of the stanzas by their meter, feet and rhyme schemes (quatrain, ballad stanza, "
    "heroic couplet, rhyme royal...) with the number of stanzas each; a stanza that fits no "
    "strophe is not counted"
)
FORM = (
    "Form of the poem: Shakespearean, Petrarchan or Spenserian sonnet, heroic couplets, blank "
    "verse, terza rima or the strophe of all its stanzas; null if no form fits"
)
METER_REASON = (
    "the meter is not determined: the lines depart too far from every meter (free verse), are "
    "longer than {max_feet} feet on average (the paragraphs of prose) or the text has fewer "
    "than {min_feet} feet"
)
NEAREST_METER = "the rhyme and the endings are read by the nearest meter"
METER_STATS = ("meter", "n_feet", "p_deviations", "p_pyrrhics")
NO_LINES_REASON = "the text has no lines with English words"


def stanza_scheme(scheme: str) -> str:
    """
    Rhyme scheme of a stanza with its letters in the order of its own rhymes

    Description:
        enTS letters the rhymes of the whole poem, so the stanzas of one strophe
        get different schemes (ABAB, CDCD); here every stanza starts from A, and
        the hyphen of an unrhymed line stays

    Arguments:
        scheme (str): Rhyme scheme of a stanza by enTS

    Returns:
        str: Scheme with the letters of the stanza

    Example:
        >>> stanza_scheme("CDCD"), stanza_scheme("-E-E")
        ('ABAB', '-A-A')
    """
    letters = {UNRHYMED: UNRHYMED}
    for char in scheme:
        if char not in letters:
            letters[char] = ascii_uppercase[len(letters) - 1]
    return "".join(letters[char] for char in scheme)


def verse_group(analysis: Analysis) -> GroupResult:
    """
    Verse statistics of a text: meter, rhyme, line endings and strophes

    Description:
        The statistics of VerseStats of enTS: the syllables and stresses come
        from the pronouncing dictionary embedded in enTS, every line is fitted to
        a meter, the rhyme is read by the sounds from the vowel of the last
        strong place on. The group adds the most frequent rhyme schemes of the
        stanzas, the rhymed lines by the kind of the rhyme, the strophes of the
        stanzas and the form of the poem. A text without letters gets an empty
        group with a warning. The statistics undefined on the text (no meter
        found, no lines with English words) are None with the reason

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of an enTS statistic - its value and
            description; warnings

    Example:
        >>> text = "Had we but world enough, and time,\\nThis coyness, lady, were no crime."
        >>> stats, warnings = verse_group(Analysis(text))
        >>> stats["meter"]["value"], stats["n_feet"]["value"], stats["form"]["value"]
        ('iambic', 4, 'couplet')
    """
    from ents import VerseStats
    from ents.constants import RHYME_WINDOW, VERSE_MAX_LINE_FEET, VERSE_MIN_FEET
    from ents.exceptions import SourceError

    try:
        vs = VerseStats(analysis.text)
    except SourceError:
        return {}, [NO_WORDS_WARNING.format(group="verse")]
    stats: dict[str, Any] = {}
    for name, value in vs.get_stats().items():
        note = VERSE_NOTES.get(name, "").format(window=RHYME_WINDOW)
        stats[name] = stat(value, ": ".join(filter(None, (vs.stats_desc[name], note))))
    schemes = Counter(
        scheme if len(scheme) <= MAX_SCHEME else scheme[: MAX_SCHEME - 1] + "…"
        for scheme in map(stanza_scheme, vs.rhyme_schemes)
    )
    stats["rhyme_schemes"] = stat(
        dict(schemes.most_common(TOP_SCHEMES)), RHYME_SCHEMES.format(top=TOP_SCHEMES)
    )
    stats["rhymes"] = stat(dict(vs.c_rhymes), RHYMES)
    strophes = Counter(name for name in vs.strophes if name is not None)
    stats["strophes"] = stat(dict(strophes.most_common()), STROPHES)
    stats["form"] = stat(vs.form, FORM)
    if not vs.n_lines:
        return stats, undefined_warnings(stats, NO_LINES_REASON)
    meter_reason = METER_REASON.format(max_feet=VERSE_MAX_LINE_FEET, min_feet=VERSE_MIN_FEET)
    meter_reason += f"; {NEAREST_METER}"
    others = {name: item for name, item in stats.items() if name != "form"}
    return stats, reason_warnings(others, dict.fromkeys(METER_STATS, meter_reason))
