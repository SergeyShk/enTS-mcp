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

    Statistic groups:
    - basic: sentences, words, syllables, characters, letters, spaces and punctuation marks; unique, long (7 or more letters), complex (3 or more syllables), simple, monosyllabic and polysyllabic words with their share of all words; entropy of word lengths in letters and syllables.
    - readability: readability - the consensus grade and the formulas of English: Flesch-Kincaid, Coleman-Liau, ARI, SMOG, Gunning fog and Linsear Write, read, like the consensus grade, as a school stage of the United States and the reader age; the Flesch reading ease, Dale-Chall, LIX and RIX, read as a band of their scales; Spache, the shares of unfamiliar words, FORCAST, Powers-Sumner-Kearl, EFLAW, Strain, ELF, Wheeler-Smith and the reading time, which have no scale. The features level_* - words per sentence, letters per word, the share of words of three or more syllables, MTLD and, with reader_grade, the consensus grade - are read by the norms of a school stage (the quartiles of its texts: below, within or above) for reader_grade, without it for the consensus grade, by the genre norms_genre: "stage" is the stage, "norm" its quartiles; there are no norms above grade 12.
    - diversity: lexical diversity - TTR and its corrections, MATTR, MSTTR, MTLD, HD-D, the indices of Simpson, Yule and Honoré, Orlov's Z, entropy, the laws of Zipf and Heaps, burstiness of frequent words.
    - morph: morphology by enMorph in the context of the sentence - parts of speech and 15 grammatical features (the number and share of words with each value) and the shares of the forms that mark the register: the indicative, the imperative and the modal verbs among the finite forms, the infinitive, gerund, participle, passive participles, forms of be and contracted forms among the verb forms, adverbs in -ly.
    - phon: phonostatistics by the American pronunciation of the CMU dictionary - shares of vowels, sonorants, voiced and voiceless obstruents, the ratio of consonants to vowels, heavy consonant clusters, hiatuses inside words and at the junctions of words, junctions of 4 or more consonants, entropy of the CV patterns, hardness, open syllables and syllable length, alliteration and assonance indices.
    - cohesion: cohesion in the manner of Coh-Metrix - repetition of nouns, arguments and content words between sentences (adjacent, all pairs, the next two) and between adjacent paragraphs (a paragraph is a line of the text, with blank_lines a part between blank lines), pronouns and demonstratives, givenness, repetition of tense and aspect, connectors per 1000 words - between and inside sentences, by class (causal, adversative, concessive, temporal, additive, conditional, reformulative) and kind.
    - lexical: lexical sophistication by the frequencies of the language - share of the words found in the frequency dictionary of Google Books Ngram, mean frequency (ipm) and its logarithm, range and dispersion over the years, surprisal and perplexity, shares of the words among the 1000-10,000 most frequent lemmas, lexical density, shares of proper nouns and abbreviations. The metrics by the dictionary need it downloaded.
    - verse: verse - lines and stanzas, the accentual-syllabic meter (iambic, trochaic, anapestic, dactylic, amphibrachic) and its feet, feet off the meter and strong places without a stress, the share of rhymed lines (perfect or imperfect) and the rhyme schemes, masculine, feminine and dactylic endings, the strophes of the stanzas and the form of the poem (sonnet, blank verse, heroic couplets). Keep the line breaks and leave out the title and the author. No download is needed: the pronouncing dictionary is embedded.
    - syntax: syntax by the dependency tree of enSyntax - dependency lengths, depth and shape of the tree, words before the root, verb valency, clauses, subordinate and infinitive clauses, the indices of L2SCA (T-units, verb phrases, coordinate phrases, complex nominals), coordination chains, noun modifiers, prepositional chains and chains of of (the review of the accounts of the agency), noun strings, participial and gerund clauses, the passive with be and with get, read by the norm of plain English, infinitives with and without to, phrasal verbs with the verbs found, negations, split predicates (make a decision), the order of subjects and objects, similarity of adjacent sentences, the ratio of nouns to verbs.
    - style: the mean length of a sentence read by the norm of plain English; SEO metrics over word forms - classic and academic nausea, water, spam and naturalness by Zipf's law, with no norms for English (compare texts with each other), the most frequent word forms and the most frequent significant words the academic nausea is computed from; lexical markers of the administrative style with the words and phrases found: verbal nouns, compound prepositions, parenthetical expressions, clichés. The syntactic markers of the administrative style - the passive, split predicates, chains of of, noun strings, the ratio of nouns to verbs - are in the group syntax: to check a text for plain English take style and syntax.
    - unadapted_readability: readability formulas of German and Italian with their original coefficients - the four Wiener Sachtextformeln, Dickes-Steiwer, Gulpease, Fucks; they give no English grade and compare English texts with each other and with other tools.

    The result has a key for every requested group: a statistic with its value "value", its share "share" or its interpretation by a scale "interpretation", if it has them, and its description "description" - what it computes; the markers of the administrative style of the group style and the phrasal verbs of the group syntax also have the number of occurrences "count" and the words and phrases found "found". The value null means the statistic is undefined on this text. The key "warnings" lists the reasons why the values may be unstable or make no sense for this text: a short text, a text not in English, a dictionary not downloaded (then the warning names the command that downloads it). Read the warnings before drawing conclusions.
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
