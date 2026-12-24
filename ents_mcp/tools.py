from typing import Annotated, Any

from pydantic import Field

from .analysis import Analysis, NormsGenre, Options
from .errors import ents_errors
from .groups import DEFAULT_GROUPS, GROUPS, Group
from .inputs import PATH, TEXT, load_ents, read_source
from .language import language_warnings


def analyze_text(
    text: Annotated[str, Field(description=TEXT)] = "",
    path: Annotated[str | None, Field(description=PATH)] = None,
    groups: Annotated[
        tuple[Group, ...],
        Field(description="Statistic groups; each is a key of the result", min_length=1),
    ] = DEFAULT_GROUPS,
    distributions: Annotated[
        bool,
        Field(
            description="Add the distributions of words by number of letters and syllables "
            "and of punctuation marks by type (group basic)"
        ),
    ] = False,
    reader_grade: Annotated[
        int | None,
        Field(
            description="School grade of the reader for the norms of the stages (features level_* "
            "of the group readability); not set - the consensus grade of the text. The consensus "
            "grade is not the grade of the readers: if the grade the text is for is known, set it",
            ge=1,
            le=12,
        ),
    ] = None,
    norms_genre: Annotated[
        NormsGenre,
        Field(
            description="Genre of the norms of the stages (group readability): fiction - "
            "stories, with norms for grades 1-5 and 9-12; informational - essays, speeches, "
            "documents and popular science, with norms for all the grades 1-12"
        ),
    ] = "fiction",
    descriptions: Annotated[
        bool,
        Field(
            description="Add the descriptions to the statistics; false - a shorter response "
            "when the descriptions are already known from a previous call"
        ),
    ] = True,
) -> dict[str, Any]:
    """Measure an English text with the statistics of the enTS library.

    Use it to get exact numbers about a text instead of judging it by eye. Only the requested groups are computed. Pass a text from a file through path instead of sending it whole: this is faster, and the statistics are computed on the original text.

    Statistic groups:
    - basic: sentences, words, syllables, characters, letters, spaces and punctuation marks; unique, long (7 or more letters), complex (3 or more syllables), simple, monosyllabic and polysyllabic words with their share of all words; entropy of word lengths in letters and syllables.
    - readability: readability - the consensus grade and the formulas of English: Flesch-Kincaid, Coleman-Liau, ARI, SMOG, Gunning fog and Linsear Write, read, like the consensus grade, as a school stage of the United States and the reader age; the Flesch reading ease, Dale-Chall, LIX and RIX, read as a band of their scales; Spache, the shares of unfamiliar words, FORCAST, Powers-Sumner-Kearl, EFLAW, Strain, ELF, Wheeler-Smith and the reading time, which have no scale. The features level_* - words per sentence, letters per word, the share of words of three or more syllables, MTLD and, with reader_grade, the consensus grade - are read by the norms of a school stage (the quartiles of its texts: below, within or above) for reader_grade, without it for the consensus grade, by the genre norms_genre: "stage" is the stage, "norm" its quartiles; there are no norms above grade 12.
    - diversity: lexical diversity - TTR and its corrections, MATTR, MSTTR, MTLD, HD-D, the indices of Simpson, Yule and Honoré, Orlov's Z, entropy, the laws of Zipf and Heaps, burstiness of frequent words.
    - unadapted_readability: readability formulas of German and Italian with their original coefficients - the four Wiener Sachtextformeln, Dickes-Steiwer, Gulpease, Fucks; they give no English grade and compare English texts with each other and with other tools.

    The result has a key for every requested group: a statistic with its value "value", its share "share" or its interpretation by a scale "interpretation", if it has them, and its description "description" - what it computes. The value null means the statistic is undefined on this text. The key "warnings" lists the reasons why the values may be unstable or make no sense for this text: a short text, a text not in English. Read the warnings before drawing conclusions.
    """
    load_ents()
    options = Options(
        distributions=distributions, reader_grade=reader_grade, norms_genre=norms_genre
    )
    text = read_source(text, path)
    analysis = Analysis(text, options)
    result: dict[str, Any] = {}
    warnings = language_warnings(text)
    with ents_errors():
        for group in dict.fromkeys(groups):
            result[group], group_warnings = GROUPS[group](analysis)
            warnings += group_warnings
    if not descriptions:
        for stats in result.values():
            for item in stats.values():
                item.pop("description", None)
    return result | {"warnings": warnings}
