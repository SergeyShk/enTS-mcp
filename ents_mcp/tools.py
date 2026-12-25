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
    blank_lines: Annotated[
        bool,
        Field(
            description="A paragraph is a part of the text between blank lines, not a line "
            "(group cohesion): for a text whose lines are wrapped inside its paragraphs"
        ),
    ] = False,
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

    The result has a key for every requested group: a statistic with its value "value", its share "share" or its interpretation by a scale "interpretation", if it has them, and its description "description" - what it computes; the markers of the administrative style (group style) and the phrasal verbs (group syntax) also have the number of occurrences "count" and what is found "found". The value null means the statistic is undefined on this text. The key "warnings" lists the reasons why the values may be unstable or make no sense for this text: a short text, a text not in English, a dictionary not downloaded (then the warning names the command that downloads it). Read the warnings before drawing conclusions.

    Statistic groups:
    - basic: sentences, words, syllables, letters and punctuation marks; unique, long (7 or more letters), complex (3 or more syllables) and monosyllabic words with their shares.
    - readability: the formulas of English and their consensus grade, read as a school stage of the United States and the reader age or by the bands of their scales (Flesch-Kincaid, Flesch reading ease, Coleman-Liau, ARI, SMOG, Gunning fog, Dale-Chall and others); the reading time. The features level_* are read by the norms of a school stage, the quartiles of its texts: for reader_grade, without it for the consensus grade, by the genre norms_genre; there are no norms above grade 12.
    - diversity: lexical diversity - TTR and its corrections, MATTR, MTLD, HD-D, entropy, the laws of Zipf and Heaps.
    - morph: parts of speech and 15 grammatical features in the context of the sentence; shares of the modal verbs, participles, passive participles, forms of be, contracted forms and adverbs in -ly.
    - phon: the sound of a text by the American pronunciation - vowels, sonorants and obstruents, consonant clusters, hiatuses, syllables, alliteration and assonance.
    - cohesion: links between sentences in the manner of Coh-Metrix - repetition of nouns and content words between sentences and between paragraphs (lines of the text, with blank_lines its parts between blank lines), pronouns, givenness, repetition of tense and aspect, connectors by class.
    - lexical: how rare the words are by the frequency dictionary of Google Books Ngram, which has to be downloaded; shares of the words among the 1000-10,000 most frequent lemmas, lexical density, proper nouns.
    - verse: meter, feet, rhyme schemes, line endings, strophes and the form of a poem. Keep the line breaks and leave out the title and the author.
    - syntax: dependency lengths and depth of the tree, clauses and T-units, chains of of and noun strings, the passive, read by the norm of plain English, infinitives, phrasal verbs, negations, split predicates (make a decision), word order, the ratio of nouns to verbs.
    - style: the mean length of a sentence, read by the norm of plain English; verbal nouns, compound prepositions, parenthetical expressions and clichés of the administrative style; SEO metrics (nausea, water, spam), with no norms for English. To check a text for plain English take style and syntax.
    - unadapted_readability: formulas of German and Italian with their original coefficients, for comparison of texts with each other and with other tools; they give no English grade.
    """
    load_ents()
    options = Options(
        distributions=distributions,
        reader_grade=reader_grade,
        norms_genre=norms_genre,
        blank_lines=blank_lines,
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
