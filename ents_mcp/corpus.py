import json
from collections import Counter
from collections.abc import Sequence
from itertools import chain
from math import log2
from typing import TYPE_CHECKING, Annotated, Any, Literal

from fastmcp.exceptions import ToolError
from pydantic import Field

from .analysis import clean
from .errors import ents_errors
from .inputs import PATH, TEXT, load_corpus, read_source
from .language import language_warnings, morph_analyzer

if TYPE_CHECKING:
    from anyts.corpus.dispersion import Dispersion

CollocationMeasure = Literal[
    "logdice", "mi", "mi3", "t_score", "dice", "log_likelihood", "npmi", "min_sensitivity"
]
COLLOCATION_MEASURES = {
    "logdice": "logDice (Rychlý 2008): the higher, the stronger the pair, independent of the "
    "size of the text; a pair that always stands side by side gets {logdice_max}, the maximum "
    "14 goes to a pair found at every distance in the window, below zero is a weak link",
    "mi": "mutual information MI (Church and Hanks 1990): overrates rare pairs",
    "mi3": "MI³ (Oakes 1998): favours frequent pairs",
    "t_score": "t-score (Church et al. 1991): favours frequent pairs",
    "dice": "Dice coefficient: from 0 to 1, independent of the size of the text; a pair that "
    "always stands side by side gets {adjacent}, 1 - a pair found at every distance in the "
    "window",
    "log_likelihood": "log-likelihood G² (Dunning 1993)",
    "npmi": "normalized pointwise mutual information NPMI (Bouma 2009): from -1 to 1; 1 - the "
    "words occur only together and at every distance in the window, with window above 1 a "
    "pair that always stands side by side gets less than 1",
    "min_sensitivity": "minimum sensitivity (Pedersen 1998): from 0 to 1; a pair that always "
    "stands side by side gets {adjacent}, 1 - a pair found at every distance in the window",
}
# The ending of the dog's, a word of its own in Universal Dependencies
POSSESSIVE = ("PART", "'s")
# Enough for the saw of a carpenter (0.03) and to found (0.002), but not for a noun us
MIN_ANALYSIS_PROB = 0.001
KWIC_LIMIT = 500
KWIC_BUDGET = 40_000
DISPERSION_FIELDS = (
    "dp",
    "dp_norm",
    "juilland_d",
    "carroll_d2",
    "rosengren_s",
    "kl_divergence",
)


def sentence_words(text: str, lemmatize: bool) -> list[tuple[str, ...]]:
    """
    Words of a text by sentences, in lower case and without punctuation

    Description:
        The words are the tokens of WordsExtractor of enTS, a contraction being one
        word (don't); with lemmatize - the lemmas of enMorph in the context of the
        sentence (he leaves - leave, the leaves - leaf), and a contraction is the
        lemmas of its words, as kwic of enTS finds it with by_lemma (don't - do,
        not), a possessive - of its noun (the dog's - dog). The curly apostrophe is
        the straight one, and the period of an abbreviation is dropped, as kwic of
        enTS does: Mr. and Mr are one word

    Arguments:
        text (str): Text
        lemmatize (bool): Replace the words with their lemmas

    Returns:
        list[tuple[str]]: Words of every sentence in their order

    Example:
        >>> sentence_words("He leaves the leaves. Don't touch the dog's bone!", lemmatize=True)
        [('he', 'leave', 'the', 'leaf'), ('do', 'not', 'touch', 'the', 'dog', 'bone')]
    """
    from anyts.utils import has_words
    from ents.utils import get_document

    document = get_document(text)
    if lemmatize:
        document = morph_analyzer().annotate(document)
    sentences: dict[int, list[str]] = {}
    for token in document.tokens:
        if not has_words(token.text):
            continue
        if lemmatize:
            forms = [
                word.lemma or word.form
                for word in token.words
                if (word.upos, word.lemma) != POSSESSIVE
            ]
        else:
            forms = [token.text]
        sentences.setdefault(token.sentence.start, []).extend(
            form.removesuffix(".").replace("’", "'").lower() for form in forms
        )
    return [tuple(words) for words in sentences.values()]


def text_words(text: str, lemmatize: bool) -> tuple[str, ...]:
    """
    Words of a text in their order, as sentence_words

    Arguments:
        text (str): Text
        lemmatize (bool): Replace the words with their lemmas

    Returns:
        tuple[str]: Words in their order

    Example:
        >>> text_words("The cats are asleep. They dream.", lemmatize=True)
        ('the', 'cat', 'be', 'asleep', 'they', 'dream')
    """
    return tuple(chain.from_iterable(sentence_words(text, lemmatize)))


def one_word(word: str, lemmatize: bool, words: Sequence[str] = ()) -> str:
    """
    Word of a query in the form the words of a text are compared in (text_words)

    Description:
        A word of a query has no context. Its analyses are those of the word form
        and of its capitalized spelling, which alone gets the analysis of some names.
        If the word form is the lemma of one of them and occurs among the words of
        the text, it is taken (saw in a text on tools, not see), else the most
        frequent in the text of their lemmas (leaves in a text with leaf and no
        leave - leaf), and without them the lemma of text_words. An acronym is no
        analysis of a word in lower case (us is not the US)

    Arguments:
        word (str): Word passed to a tool
        lemmatize (bool): Replace the word with its lemma
        words (list[str]): Words of the text (text_words)

    Returns:
        str: Word in lower case or its lemma

    Raises:
        ToolError: If the string holds not one word

    Example:
        >>> one_word("leaves", True, ["the", "leaf"]), one_word("leaves", True, ["leave"])
        ('leaf', 'leave')
    """
    found = text_words(word, lemmatize)
    if len(found) != 1:
        contraction = lemmatize and len(text_words(word, lemmatize=False)) == 1
        reason = (
            f": with lemmatize a contraction is the lemmas of its words ({', '.join(found)})"
            if contraction
            else ""
        )
        raise ToolError(f"One word is needed, got {word!r}{reason}")
    if not lemmatize or not words:
        return found[0]
    counts = Counter(words)
    (form,) = text_words(word, lemmatize=False)
    known = [
        lemma
        for spelling in (form, form.capitalize())
        for analysis in morph_analyzer().analyze(spelling)
        if counts[lemma := analysis.lemma.lower()]
        and analysis.prob >= MIN_ANALYSIS_PROB
        and (word.isupper() or not analysis.lemma.isupper())
    ]
    if form in known:
        return form
    return max(known, key=counts.__getitem__) if known else found[0]


def dispersion_warnings(found: Sequence["Dispersion"], parts: int) -> list[str]:
    """
    Warnings about the words whose measures of dispersion say nothing

    Arguments:
        found (list[Dispersion]): Dispersion of the words by enTS
        parts (int): Number of the parts of the text

    Returns:
        list[str]: The words absent from the text and the words less frequent than the parts
    """
    warnings = []
    absent = [item.word for item in found if not item.freq]
    if absent:
        warnings.append(f"The words are not in the text: {', '.join(absent)}")
    rare = [item.word for item in found if 0 < item.freq < parts]
    if rare:
        warnings.append(
            f"The frequency of the words is below the number of parts ({parts}): "
            f"{', '.join(rare)}. Such a word cannot get into every part, and the measures of "
            "dispersion show concentration even with the most even spread; for them decrease parts"
        )
    return warnings


def kwic(
    keyword: Annotated[str, Field(description="Word or phrase", min_length=1)],
    text: Annotated[str, Field(description=TEXT)] = "",
    path: Annotated[str | None, Field(description=PATH)] = None,
    window: Annotated[
        int,
        Field(description="Number of words of context on the left and on the right", ge=0, le=50),
    ] = 5,
    by_lemma: Annotated[
        bool,
        Field(description="Find every form of a word by its lemma: cat finds cats, go finds went"),
    ] = False,
    limit: Annotated[
        int, Field(description="Largest number of lines in the response", ge=1, le=KWIC_LIMIT)
    ] = 50,
) -> dict[str, Any]:
    """Find every occurrence of a word or a phrase in a text with its context (KWIC concordance).

    Use it to see how a word is used in the text and to quote it exactly. Words are compared ignoring case; a contraction is one word (do does not find don't); with by_lemma - by the lemmas of enMorph in the context of the sentence, a contraction by the lemma of any of its words (be finds it's, not finds don't), and a word of the query by any lemma of its usual analyses: leaves finds the forms of both leave and leaf. A phrase does not run across the end of a sentence.

    The result has "n_matches" - the number of occurrences, and "matches" - the lines in the order of the text: the left context "left", the occurrence "keyword" as written in the text and the right context "right". The lines are limited by the parameter limit and by about 40 thousand characters of the response in all. The key "warnings" lists the warnings: a text not in English, not all occurrences shown.
    """
    load_corpus("kwic")
    from ents.corpus import kwic as ents_kwic

    text = read_source(text, path)
    warnings = language_warnings(text)
    with ents_errors():
        lines = ents_kwic(text, keyword, window=window, by_lemma=by_lemma)
    matches: list[dict[str, str]] = []
    size = 0
    for line in lines[:limit]:
        match = {"left": line.left, "keyword": line.keyword, "right": line.right}
        size += len(json.dumps(match, ensure_ascii=False))
        if matches and size > KWIC_BUDGET:
            break
        matches.append(match)
    if len(matches) < min(limit, len(lines)):
        warnings.append(
            f"Occurrences: {len(lines)}, the first {len(matches)} are shown: the response is "
            f"limited to {KWIC_BUDGET} characters of lines; decrease window to see more lines"
        )
    elif len(lines) > limit:
        more = (
            "the parameter limit gives more lines"
            if limit < KWIC_LIMIT
            else f"no more than {KWIC_LIMIT} lines are shown per call"
        )
        warnings.append(f"Occurrences: {len(lines)}, the first {limit} are shown; {more}")
    if not lines and not by_lemma:
        warnings.append(
            "No occurrences. The search went by the word form: by_lemma finds the other forms "
            "of the word"
        )
    return {"n_matches": len(lines), "matches": matches, "warnings": warnings}


def collocations(
    text: Annotated[str, Field(description=TEXT)] = "",
    path: Annotated[str | None, Field(description=PATH)] = None,
    window: Annotated[
        int,
        Field(
            description="Largest distance between the words of a pair; 1 - bigrams", ge=1, le=10
        ),
    ] = 5,
    measure: Annotated[
        CollocationMeasure,
        Field(
            description="Association measure: logdice - the strength of a pair, independent of "
            "the size of the text; mi overrates rare pairs; mi3 and t_score favour frequent ones"
        ),
    ] = "logdice",
    min_freq: Annotated[
        int,
        Field(
            description="Smallest freq_pair - the number of pairs of positions in the window", ge=1
        ),
    ] = 2,
    node: Annotated[
        str | None,
        Field(description="Word whose company is needed; not set - all the pairs"),
    ] = None,
    side: Annotated[
        Literal["left", "right"] | None,
        Field(
            description="Side of the company of node: left - the words before it, right - after "
            "it; not set - on both sides"
        ),
    ] = None,
    lemmatize: Annotated[
        bool,
        Field(description="Compare lemmas: state of mind and states of mind give one pair"),
    ] = True,
    top_n: Annotated[
        int, Field(description="Number of collocations in the response", ge=1, le=200)
    ] = 20,
) -> dict[str, Any]:
    """Find the collocations of a text - pairs of words that occur together more often than by chance.

    Use it for set phrases, terminology and the company of a word (the parameter node; side - only the words before or after it). A pair is ordered: the right word stands at most window words after the left one. The lemmas are those of enMorph in the context of the sentence, as kwic finds them with by_lemma: a contraction is the lemmas of its words (don't - do, not), a possessive is its noun (the dog's - dog). With lemmatize=false a contraction is one word.

    The result has "n_words" - the number of words of the text, "measure" - the measure and how to read it, and "collocations" - the pairs by decreasing measure: the left word "left", the right word "right", their frequencies "freq_left" and "freq_right", the frequency of the pair "freq_pair" and the value of the measure "score". freq_pair is the number of pairs of positions where the right word stands in the window after the left one: a word repeated in the window gives several pairs, so freq_pair can exceed the frequency of a word, and such a pair is a repetition, not a set phrase. The key "warnings" lists the warnings: a text not in English, the word node is not in the text, no pairs of such frequency.
    """
    load_corpus("collocations")
    from ents.corpus import collocations as ents_collocations

    text = read_source(text, path)
    warnings = language_warnings(text)
    with ents_errors():
        words = text_words(text, lemmatize)
        node_word = None if node is None else one_word(node, lemmatize, words)
        found = ents_collocations(
            words,
            window=window,
            measure=measure,
            min_freq=min_freq,
            node=node_word,
            top_n=top_n,
            side=side,
        )
    if node is not None and node_word not in words:
        shown = node_word if node_word == node.strip().lower() else f"{node} ({node_word})"
        warnings.append(f"The word is not in the text: {shown}")
    elif not found:
        warnings.append(
            f"No pairs occur together {min_freq} times or more at a distance of up to {window} "
            "words: decrease min_freq or increase window"
        )
    description = COLLOCATION_MEASURES[measure].format(
        logdice_max=f"{14 - log2(window):.1f}", adjacent=f"{1 / window:.2g}"
    )
    return {
        "n_words": len(words),
        "measure": f"{measure}: {description}",
        "collocations": [
            {
                "left": pair.left,
                "right": pair.right,
                "freq_left": pair.freq_left,
                "freq_right": pair.freq_right,
                "freq_pair": pair.freq_pair,
                "score": clean(pair.score),
            }
            for pair in found
        ],
        "warnings": warnings,
    }


def dispersion(
    text: Annotated[str, Field(description=TEXT)] = "",
    path: Annotated[str | None, Field(description=PATH)] = None,
    words: Annotated[
        list[str] | None,
        Field(
            description="Words whose dispersion is needed; not set - the most frequent words",
            max_length=200,
        ),
    ] = None,
    parts: Annotated[
        int,
        Field(description="Number of parts of the text of about equal size", ge=2, le=100),
    ] = 10,
    lemmatize: Annotated[
        bool, Field(description="Compare lemmas: the forms of a word count as one word")
    ] = True,
    top_n: Annotated[
        int,
        Field(description="Number of the most frequent words if words is not set", ge=1, le=200),
    ] = 20,
) -> dict[str, Any]:
    """Measure how evenly words are spread over a text (Gries's dispersion).

    Use it to tell a word that runs through the whole text from a word gathered in one place: frequency does not tell them apart. The text is divided into the given number of parts of about equal size. With lemmatize a contraction is the lemmas of its words (don't - do, not), as in collocations.

    The result has "n_words" - the number of words of the text, "n_parts" - the number of parts, and "words" - the words in the order of the query or by decreasing frequency, with the frequency "freq" and the measures of dispersion:
    - dp: Gries's deviation of proportions DP, the main measure; 0 - the word is spread in proportion to the sizes of the parts, the largest value of about 1 - 1/n_parts - every occurrence in one part.
    - dp_norm: DP divided by its largest possible value; 1 - every occurrence in the smallest part.
    - juilland_d: Juilland's D; 1 - even, 0 - in one part.
    - carroll_d2: Carroll's D2 by the entropy of the distribution; 1 - even, 0 - in one part.
    - rosengren_s: Rosengren's S; 1 - proportional, about 1/n_parts - in one part.
    - kl_divergence: Kullback-Leibler divergence in bits; 0 - proportional, grows with concentration.
    A word absent from the text has the frequency 0 and the measures null. A word less frequent than n_parts cannot get into every part, and its measures show concentration even with the most even spread. The key "warnings" lists the warnings: a text not in English, words absent from the text, words less frequent than the number of parts.
    """
    load_corpus("dispersion")
    from ents.corpus import dispersion as ents_dispersion

    text = read_source(text, path)
    warnings = language_warnings(text)
    with ents_errors():
        sequence = text_words(text, lemmatize)
        table = ents_dispersion(sequence, parts=parts)
        if words:
            by_word = {item.word: item for item in table}
            targets = dict.fromkeys(one_word(word, lemmatize, sequence) for word in words)
            found = [
                by_word.get(target) or ents_dispersion(sequence, parts=parts, word=target)[0]
                for target in targets
            ]
        else:
            found = table[:top_n]
    warnings += dispersion_warnings(found, parts)
    return {
        "n_words": len(sequence),
        "n_parts": parts,
        "words": [
            {"word": item.word, "freq": item.freq}
            | {field: clean(getattr(item, field)) for field in DISPERSION_FIELDS}
            for item in found
        ],
        "warnings": warnings,
    }
