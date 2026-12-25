import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from itertools import chain
from math import log2
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Any, Literal

from fastmcp.exceptions import ToolError
from pydantic import Field

from .analysis import RESPONSE_BUDGET, SIGNIFICANCE, clean, within_budget
from .errors import ents_errors
from .inputs import PATH, TEXT, load_corpus, read_sources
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
    "log_likelihood": "log-likelihood G² (Dunning 1993): the significance of the link, negative - "
    "the words occur together less often than by chance; critical values of a single pair for "
    "the window of {window}: {critical}; they are not corrected for the thousands of pairs of a "
    "text, and rare pairs (freq_pair 2-3) at the top pass them by chance",
    "npmi": "normalized pointwise mutual information NPMI (Bouma 2009): from -1 to 1; 1 - the "
    "words occur only together and at every distance in the window, with window above 1 a "
    "pair that always stands side by side gets less than 1",
    "min_sensitivity": "minimum sensitivity (Pedersen 1998): from 0 to 1; a pair that always "
    "stands side by side gets {adjacent}, 1 - a pair found at every distance in the window",
}
# The ending of the dog's, a word of its own in Universal Dependencies
POSSESSIVE = ("PART", "'s")
# The curly apostrophe, the soft hyphen and the ligatures of a text copied from PDF
TYPESET = str.maketrans(
    {"’": "'", "\u00ad": None, "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"}
)
# The share of the other lemmas of a form a query says about
OTHER_LEMMAS = 0.05
FORM_TIP = "; lemmatize=false counts the form"
KWIC_LIMIT = 500
DISPERSION_FIELDS = (
    "dp",
    "dp_norm",
    "juilland_d",
    "carroll_d2",
    "rosengren_s",
    "kl_divergence",
)


def read_words(text: str, lemmatize: bool) -> list[list[tuple[str, str]]]:
    """
    Words of a text by sentences: the form as written in the text and the compared word

    Description:
        The compared words are the tokens of WordsExtractor of enTS, a contraction
        being one word (don't); with lemmatize - the lemmas of enMorph in the
        context of the sentence (he leaves - leave, the leaves - leaf), and a
        contraction is the lemmas of its words, as kwic of enTS finds it with
        by_lemma (don't - do, not), a possessive - of its noun (the dog's - dog).
        The marks of typesetting (don’t, ﬁrst) and the period of an abbreviation
        are dropped, as kwic of enTS does: Mr. and Mr are one word

    Arguments:
        text (str): Text
        lemmatize (bool): Replace the words with their lemmas

    Returns:
        list[list[tuple[str, str]]]: Forms and words of every sentence in the case of the text

    Example:
        >>> read_words("Cats don't bark.", lemmatize=True)
        [[('Cats', 'cat'), ('do', 'do'), ("n't", 'not'), ('bark', 'bark')]]
    """
    from anyts.utils import has_words
    from ents.utils import get_document

    document = get_document(text)
    if lemmatize:
        document = morph_analyzer().annotate(document)
    sentences: dict[int, list[tuple[str, str]]] = {}
    for token in document.tokens:
        if not has_words(token.text):
            continue
        if lemmatize:
            pairs = [
                (word.form, word.lemma or word.form)
                for word in token.words
                if (word.upos, word.lemma) != POSSESSIVE
            ]
        else:
            pairs = [(token.text, token.text)]
        sentences.setdefault(token.sentence.start, []).extend(
            (spelling(form), spelling(word)) for form, word in pairs
        )
    return list(sentences.values())


def spelling(form: str) -> str:
    """A form without the period of an abbreviation and the marks of typesetting"""
    return unicodedata.normalize("NFC", form).removesuffix(".").translate(TYPESET)


def sentence_words(text: str, lemmatize: bool) -> list[tuple[str, ...]]:
    """
    Words of a text by sentences, in lower case and without punctuation (read_words)

    Arguments:
        text (str): Text
        lemmatize (bool): Replace the words with their lemmas

    Returns:
        list[tuple[str]]: Words of every sentence in their order

    Example:
        >>> sentence_words("He leaves the leaves. Don't touch the dog's bone!", lemmatize=True)
        [('he', 'leave', 'the', 'leaf'), ('do', 'not', 'touch', 'the', 'dog', 'bone')]
    """
    return [tuple(word.lower() for _, word in pairs) for pairs in read_words(text, lemmatize)]


def form_lemmas(words: Iterable[tuple[str, str]]) -> dict[str, Counter[str]]:
    """
    Lemmas of the word forms of a text with their frequencies

    Arguments:
        words (Iterable[tuple[str, str]]): Forms and lemmas of the text (read_words)

    Returns:
        dict[str, Counter[str]]: Lemmas in the case of enMorph by the form (form_key)

    Example:
        >>> form_lemmas([("leaves", "leave"), ("Leaves", "leaf"), ("leaves", "leaf")])
        {'leaves': Counter({'leaf': 2, 'leave': 1})}
    """
    lemmas: dict[str, Counter[str]] = {}
    for form, lemma in words:
        lemmas.setdefault(form_key(form), Counter())[lemma] += 1
    return lemmas


def form_key(form: str) -> str:
    """A word form in lower case, but in capitals as it is: the US is not a form of us"""
    return form if form.isupper() else form.lower()


def one_word(
    word: str, lemmatize: bool, lemmas: Mapping[str, Counter[str]] = MappingProxyType({})
) -> str:
    """
    Word of a query as the words of a text are compared (read_words)

    Description:
        A word of a query has no context: with lemmatize it goes by the lemma its
        form has most often in the text, and if the form is not there - by the most
        frequent in the text of the lemmas of its analyses, without them by the
        lemma of the word read alone. A word in capitals has other lemmas than the
        same word in lower case (form_key)

    Arguments:
        word (str): Word passed to a tool
        lemmatize (bool): Replace the word with its lemma
        lemmas (Mapping[str, Counter[str]]): Lemmas of the forms of the text (form_lemmas)

    Returns:
        str: Word in lower case or its lemma

    Raises:
        ToolError: If the string holds not one word

    Example:
        >>> text = {"leaves": Counter(leaf=2, leave=1), "leave": Counter(leave=5)}
        >>> one_word("leaves", True, text), one_word("leaving", True, text)
        ('leaf', 'leave')
    """
    found = list(chain.from_iterable(read_words(word, lemmatize)))
    if len(found) != 1:
        reading = f": it is read as {', '.join(item for _, item in found)}" if found else ""
        raise ToolError(f"One word is needed, got {word!r}{reading}")
    ((form, lemma),) = found
    if not lemmatize:
        return form.lower()
    known: Counter[str] = Counter()
    for item, count in lemmas.get(form_key(form), {}).items():
        known[item.lower()] += count
    if not known:
        analyses = [analysis.lemma for analysis in morph_analyzer().analyze(form)]
        usual = [item for item in analyses if item.isupper() == word.isupper()]
        for item in dict.fromkeys((lemma, *usual)):
            known[item.lower()] += sum(counts[item] for counts in lemmas.values())
    return max(known, key=known.__getitem__)


def lemma_warnings(
    words: Iterable[str], lemmas: Mapping[str, Counter[str]], tip: str = ""
) -> list[str]:
    """
    Warnings about the words of a query whose form has several lemmas in the text

    Description:
        A word of a query goes by one lemma (one_word), and the occurrences of its
        form with another lemma are not counted: people - person

    Arguments:
        words (Iterable[str]): Words passed to a tool
        lemmas (Mapping[str, Counter[str]]): Lemmas of the forms of the text (form_lemmas)
        tip (str): Advice with its separator

    Returns:
        list[str]: Warnings about the words with 5% of the occurrences or more left out

    Example:
        >>> lemma_warnings(["people"], {"people": Counter(people=128, person=31)})
        ['people: 128 of the 159 occurrences of the form have the lemma people and are counted, the others are read as person (31)']
    """
    warnings = []
    for word in dict.fromkeys(words):
        counts: Counter[str] = Counter()
        for item, count in lemmas.get(form_key(spelling(word.strip())), {}).items():
            counts[item.lower()] += count
        (lemma, counted), *others = counts.most_common() or [("", 0)]
        if counts.total() - counted < max(1, OTHER_LEMMAS * counts.total()):
            continue
        rest = ", ".join(f"{item} ({count})" for item, count in others)
        warnings.append(
            f"{word}: {counted} of the {counts.total()} occurrences of the form have the lemma "
            f"{lemma} and are counted, the others are read as {rest}{tip}"
        )
    return warnings


def dispersion_warnings(found: Sequence["Dispersion"], parts: int, tip: str = "") -> list[str]:
    """
    Warnings about the words whose measures of dispersion say nothing

    Arguments:
        found (list[Dispersion]): Dispersion of the words by enTS
        parts (int): Number of the parts of the text
        tip (str): Advice for the words less frequent than the parts, with its separator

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
            f"dispersion show concentration even with the most even spread{tip}"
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

    Use it to see how a word is used in the text and to quote it word for word (a line break comes as a space). Words are compared ignoring case; a contraction is one word (do does not find don't); with by_lemma - by the lemmas of enMorph in the context of the sentence, a contraction by the lemma of any of its words (be finds it's, not finds don't), and a word of the query by any lemma of its usual analyses: leaves finds the forms of both leave and leaf. A phrase does not run across the end of a sentence, and a contraction is one word in it too: with by_lemma do not know does not find don't know, don't know does. The texts of a query link ents://datasets/...?<filters> are searched one by one: the context does not run into the next text.

    The result has "n_matches" - the number of occurrences, and "matches" - the lines in the order of the text: the left context "left", the occurrence "keyword" as written in the text and the right context "right"; a line of a query link with several texts also has the link "path" and the title "title" of its text. The lines are limited by the parameter limit and by about 40 thousand characters of the response in all. The key "warnings" lists the warnings: a text not in English, not all occurrences shown.
    """
    load_corpus("kwic")
    from ents.corpus import kwic as ents_kwic

    sources = read_sources(text, path)
    warnings = language_warnings("\n\n".join(source.text for source in sources))
    with ents_errors():
        lines = [
            (source, line)
            for source in sources
            for line in ents_kwic(source.text, keyword, window=window, by_lemma=by_lemma)
        ]
    matches = [
        ({"path": source.link, "title": source.title} if len(sources) > 1 else {})
        | {"left": line.left, "keyword": line.keyword, "right": line.right}
        for source, line in lines[:limit]
    ]
    matches = within_budget(matches, RESPONSE_BUDGET)
    if len(matches) < min(limit, len(lines)):
        warnings.append(
            f"Occurrences: {len(lines)}, the first {len(matches)} are shown: the response is "
            f"limited to {RESPONSE_BUDGET} characters of lines; decrease window to see more lines"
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

    Use it for set phrases, terminology and the company of a word (the parameter node; side - only the words before or after it). A pair is ordered: the right word stands at most window words after the left one. The lemmas are those of enMorph in the context of the sentence, as kwic finds them with by_lemma: a contraction is the lemmas of its words (don't - do, not), a possessive is its noun (the dog's - dog), and node goes by the lemma its form has most often in the text. With lemmatize=false a contraction is one word. The texts of a query link ents://datasets/...?<filters> are read separately: a pair is not made of the words of two texts.

    The result has "n_words" - the number of words of the text, "measure" - the measure and how to read it, and "collocations" - the pairs by decreasing measure: the left word "left", the right word "right", their frequencies "freq_left" and "freq_right", the frequency of the pair "freq_pair" and the value of the measure "score". freq_pair is the number of pairs of positions where the right word stands in the window after the left one: a word repeated in the window gives several pairs, so freq_pair can exceed the frequency of a word, and such a pair is a repetition, not a set phrase. The key "warnings" lists the warnings: a text not in English, the word node is not in the text or has several lemmas there, no pairs of such frequency, pairs that may be chance (log_likelihood).
    """
    load_corpus("collocations")
    from anyts.constants import G2_CRITICAL_VALUES
    from ents.corpus import collocations as ents_collocations

    sources = read_sources(text, path)
    warnings = language_warnings("\n\n".join(source.text for source in sources))
    with ents_errors():
        texts = [list(chain.from_iterable(read_words(item.text, lemmatize))) for item in sources]
        by_text = [[word.lower() for _, word in pairs] for pairs in texts]
        node_word = None
        if node is not None:
            lemmas = form_lemmas(chain.from_iterable(texts))
            node_word = one_word(node, lemmatize, lemmas)
            if lemmatize:
                warnings += lemma_warnings([node], lemmas, FORM_TIP)
        found = ents_collocations(
            by_text,
            window=window,
            measure=measure,
            min_freq=min_freq,
            node=node_word,
            top_n=top_n,
            side=side,
        )
    words = list(chain.from_iterable(by_text))
    if node is not None and node_word not in words:
        shown = node_word if node_word == node.strip().lower() else f"{node} ({node_word})"
        warnings.append(f"The word is not in the text: {shown}")
    elif not found:
        warnings.append(
            f"No pairs occur together {min_freq} times or more at a distance of up to {window} "
            "words: decrease min_freq or increase window"
        )
    # The frequency of a pair is divided by the window, and G² is as many times smaller
    critical = {level: value / window for level, value in G2_CRITICAL_VALUES.items()}
    if measure == "log_likelihood":
        chance = sum(abs(pair.score) < critical[SIGNIFICANCE] for pair in found)
        if chance:
            warnings.append(
                f"Pairs that may occur together by chance (|G²| below "
                f"{critical[SIGNIFICANCE]:.3g}): {chance} of {len(found)}"
            )
    description = COLLOCATION_MEASURES[measure].format(
        logdice_max=f"{14 - log2(window):.1f}",
        adjacent=f"{1 / window:.2g}",
        window=window,
        critical=", ".join(f"{value:.3g} - p < {level}" for level, value in critical.items()),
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
        Field(
            description="Number of parts of the text of about equal size; for a query link "
            "ents://datasets/...?<filters> its texts are the parts",
            ge=2,
            le=100,
        ),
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

    Use it to tell a word that runs through the whole text from a word gathered in one place: frequency does not tell them apart. The text is divided into the given number of parts of about equal size, and the texts of a query link ents://datasets/...?<filters> are the parts themselves, so the measure shows whether a word runs through the texts of the corpus. With lemmatize a contraction is the lemmas of its words (don't - do, not), as in collocations, and a word of the query goes by the lemma its form has most often in the text: "word" in the result is that lemma.

    The result has "n_words" - the number of words of the text, "n_parts" - the number of parts, and "words" - the words in the order of the query or by decreasing frequency, with the frequency "freq" and the measures of dispersion:
    - dp: Gries's deviation of proportions DP, the main measure; 0 - the word is spread in proportion to the sizes of the parts, the largest value of about 1 - 1/n_parts - every occurrence in one part.
    - dp_norm: DP divided by its largest possible value; 1 - every occurrence in the smallest part.
    - juilland_d: Juilland's D; 1 - even, 0 - in one part.
    - carroll_d2: Carroll's D2 by the entropy of the distribution; 1 - even, 0 - in one part.
    - rosengren_s: Rosengren's S; 1 - proportional, about 1/n_parts - in one part.
    - kl_divergence: Kullback-Leibler divergence in bits; 0 - proportional, grows with concentration.
    A word absent from the text has the frequency 0 and the measures null. A word less frequent than n_parts cannot get into every part, and its measures show concentration even with the most even spread. The key "warnings" lists the warnings: a text not in English, words absent from the text, words of several lemmas, words less frequent than the number of parts.
    """
    load_corpus("dispersion")
    from ents.corpus import dispersion as ents_dispersion

    sources = read_sources(text, path)
    warnings = language_warnings("\n\n".join(source.text for source in sources))
    with ents_errors():
        texts = [list(chain.from_iterable(read_words(item.text, lemmatize))) for item in sources]
        sequence = [word.lower() for _, word in chain.from_iterable(texts)]
        sizes: int | list[int] = parts
        if len(sources) > 1:
            sizes = [len(pairs) for pairs in texts if pairs]
        table = ents_dispersion(sequence, parts=sizes)
        if words:
            by_word = {item.word: item for item in table}
            lemmas = form_lemmas(chain.from_iterable(texts))
            targets = dict.fromkeys(one_word(word, lemmatize, lemmas) for word in words)
            if lemmatize:
                warnings += lemma_warnings(words, lemmas, FORM_TIP)
            found = [
                by_word.get(target) or ents_dispersion(sequence, parts=sizes, word=target)[0]
                for target in targets
            ]
        else:
            found = table[:top_n]
    n_parts = parts if isinstance(sizes, int) else len(sizes)
    tip = "; for them decrease parts" if isinstance(sizes, int) else ""
    warnings += dispersion_warnings(found, n_parts, tip)
    return {
        "n_words": len(sequence),
        "n_parts": n_parts,
        "words": [
            {"word": item.word, "freq": item.freq}
            | {field: clean(getattr(item, field)) for field in DISPERSION_FIELDS}
            for item in found
        ],
        "warnings": warnings,
    }
