from functools import partial
from math import ceil
from typing import Annotated, Any, Literal

from fastmcp.exceptions import ToolError
from pydantic import Field

from .analysis import SIGNIFICANCE, clean, plural
from .corpus import sentence_words
from .data import (
    FREQ_DICT_TITLE,
    damaged_warning,
    freq_dict,
    freq_dict_damaged,
    missing_warning,
)
from .errors import ents_errors
from .inputs import (
    PATH,
    TEXT,
    check_length,
    load_corpus,
    prepare_text,
    read_sources,
    read_texts,
)
from .language import language_warnings

KeynessMeasure = Literal["log_likelihood", "log_ratio", "chi2", "diff", "bic", "ell", "odds_ratio"]
LOG_RATIO_ZERO = (
    "a zero frequency in the reference is replaced with 0.5, and log_ratio is then an estimate "
    "that can be below 0 though the word is more frequent in the text"
)
KEYNESS_MEASURES = {
    "log_likelihood": "log-likelihood G² (Rayson and Garside 2000): the significance of the "
    "difference, negative - the word is more frequent in the reference; critical values: "
    "{critical}",
    "log_ratio": "Log Ratio (Hardie 2014): the binary logarithm of the ratio of the frequencies "
    f"per million words, the effect size; 1 - the word is twice as frequent in the text; "
    f"{LOG_RATIO_ZERO}",
    "chi2": "chi-square with Yates's correction: the significance of the difference",
    "diff": "%DIFF (Gabrielatos and Marchi 2011): the difference of the frequencies per million "
    "words in percent of the frequency in the reference",
    "bic": "BIC (Wilson 2013): with the sign of g2, from 2 - positive evidence of the "
    "difference, from 6 - strong, from 10 - very strong; the sign opposite to g2 - no evidence",
    "ell": "ELL (Johnston, Berry and Mielke 2006): the effect size of G² with its sign, usually "
    "from 0 to 1; null when the smallest expected frequency is not above 1 - against the "
    "dictionary and on a short text for most words, and then frequent function words come to "
    "the top; log_ratio gives the effect size more reliably",
    "odds_ratio": "odds ratio: 1 - equal odds",
}
KEYWORD_FIELDS = (
    "freq_target",
    "freq_reference",
    "ipm_target",
    "ipm_reference",
    "g2",
    "p_value",
    "log_ratio",
    "score",
)
COMPARISON_FIELDS = {
    "mean_a": "mean_A",
    "mean_b": "mean_B",
    "median_diff": "median_diff",
    "ci_low": "ci_low",
    "ci_high": "ci_high",
    "cliff_delta": "cliff_delta",
    "p_holm": "p_holm",
}
MAX_TEXTS = 1000
AUTO_WINDOW = 1000
MIN_WINDOW = 100
# The texts of corpora whose mean lengths differ more are compared unfairly
WINDOW_RATIO = 1.25
# On fewer windows the test of enTS, a normal approximation with ties, finds differences of one kind of texts
FEW_WINDOWS = 5
# On less text the test often finds no difference of two authors: 1 time in 5 on 12 windows of 200 words, in 18 on 20
ENOUGH_WINDOWS = 20
ENOUGH_WORDS = ENOUGH_WINDOWS * 200
LOST_SHARE = 0.1
# With fewer than 8 in both corpora nothing is significant; the more windows, the more often passages of one text differ
TEST_WINDOWS = 10
TEST_WORDS = TEST_WINDOWS * MIN_WINDOW
# With such lengths passages of one text differ significantly 2-3 times as often as with equal ones
LENGTH_RATIO = 2


def keyness(
    text: Annotated[str, Field(description=TEXT)] = "",
    path: Annotated[str | None, Field(description=PATH)] = None,
    reference: Annotated[
        str | None,
        Field(
            description="Reference text; not set (nor reference_path) - the frequency "
            "dictionary of Google Books Ngram (American books of 1980-2019)"
        ),
    ] = None,
    reference_path: Annotated[
        str | None,
        Field(
            description="Absolute path to a file with the reference text or a link "
            "ents://datasets/... from find_texts instead of reference; a query link - all its "
            "texts as one reference"
        ),
    ] = None,
    measure: Annotated[
        KeynessMeasure,
        Field(
            description="Measure of the sorting: log_likelihood - the significance of the "
            "difference, log_ratio - how many times more frequent the word is"
        ),
    ] = "log_likelihood",
    positive: Annotated[
        bool,
        Field(
            description="Words more frequent in the text; false - more frequent in the reference"
        ),
    ] = True,
    min_freq: Annotated[
        int, Field(description="Smallest frequency of a word where it is more frequent", ge=1)
    ] = 2,
    n: Annotated[
        int,
        Field(
            description="Length of the n-grams: 1 - words, 2-3 - phrases of consecutive words "
            "within a sentence, only against a reference text; with lemmatize these are phrases "
            "of lemmas (make a decision for made a decision), and kwic finds them with "
            "by_lemma=true, a contraction as the text writes it (don't know for do not know)",
            ge=1,
            le=3,
        ),
    ] = 1,
    lemmatize: Annotated[
        bool,
        Field(
            description="Compare lemmas; against the frequency dictionary lemmas are always compared"
        ),
    ] = True,
    top_n: Annotated[
        int, Field(description="Number of keywords in the response", ge=1, le=200)
    ] = 20,
) -> dict[str, Any]:
    """Find the keywords of a text - words significantly more (or less) frequent in it than in a reference.

    Use it to see how the vocabulary of a text differs from the language at large (the default reference is the frequency dictionary, downloaded by the command ents-mcp download) or from another text (reference or reference_path). Against the dictionary the words of the text are read in the context of their sentences and compared by the lemmas of the dictionary: a contraction is two words (don't - do, not), the possessive 's is a word as well; a proper noun goes by the lemma of its form taken alone, under which the dictionary counts the proper nouns too, so a name that is also a form of another word appears as that word's lemma (Adams - adam, Woods - wood), and a word in capitals goes by the same word in lower case (US is counted with us, under we). Numbers in figures, initials and single words with a digit or a hyphen (16th, e-mail; well-known is two words) are left out: to find such terms compare with a reference text. A word outside the dictionary gets its smallest frequency, so names, terms and typos get into the keywords, and so do British spellings (colour, organise), rare in American books. The dictionary describes books of every kind, so the words of narration and of news (she, say) stand out in stories and articles. Against a text the words are compared in lower case, the lemmas by enMorph in the context of the sentence, as in collocations; with n from 2 - phrases of n consecutive words, which do not run across the end of a sentence nor the boundary of the texts of a query link ents://datasets/...?<filters>.

    The result has "n_words" - the number of words of the text compared with the reference, "reference" - the reference, "measure" - the measure of the sorting and how to read it, and "keywords" - the words by decreasing measure: the frequency in the text "freq_target" and in the reference "freq_reference", the same per million words (with n from 2 - phrases) "ipm_target" and "ipm_reference", the log-likelihood "g2" (the significance, negative - the word is more frequent in the reference) with its p-value "p_value", Log Ratio "log_ratio" (the effect size; with a zero frequency in the reference - an estimate with the correction 0.5, can be below 0) and the value of the measure "score". p_value is not corrected for the number of words tested: p < 0.0001 (g2 from 15.13) is more reliable. The key "warnings" lists the warnings: a text not in English, no keywords, keywords with p_value of 0.05 or more.
    """
    load_corpus("keyness")
    from anyts.constants import G2_CRITICAL_VALUES
    from ents.corpus import keyness as ents_keyness
    from ents.datasets.freq_dict import CORPUS_SIZE

    sources = read_sources(text, path)
    text = "\n\n".join(item.text for item in sources)
    warnings = language_warnings(text)
    target: Any
    source: Any
    if reference is None and not reference_path:
        if n > 1:
            raise ToolError(
                "Phrases (n from 2) are compared only with a reference text: pass reference or "
                "reference_path"
            )
        source = freq_dict()
        if source.filepath is None:
            raise ToolError(
                missing_warning(FREQ_DICT_TITLE, "the keywords are not computed")
                + "; the reference can also be another text (reference)"
            )
        if freq_dict_damaged(source):
            raise ToolError(damaged_warning(FREQ_DICT_TITLE, "the keywords are not computed"))
        # enTS reads the text in context itself, the response needs the number of words compared
        target = text
        n_words = dictionary_words(text)
        if not n_words:
            raise ToolError(
                "Only the words of Latin letters are compared with the dictionary, and the text "
                "has none: numbers in figures, initials and single words with a digit or a "
                "hyphen are left out; the reference can be another text (reference)"
            )
        title = f"{FREQ_DICT_TITLE} (American books of 1980-2019, {CORPUS_SIZE / 1e9:.0f} billion words)"
    else:
        references = read_sources(reference or "", reference_path, "Reference")
        warnings += [
            f"Reference: {warning}"
            for warning in language_warnings("\n\n".join(item.text for item in references))
        ]
        # Lists of sentences: the n-grams of enTS do not run across the lists
        target = [sent for item in sources for sent in sentence_words(item.text, lemmatize)]
        source = [sent for item in references for sent in sentence_words(item.text, lemmatize)]
        n_words = sum(map(len, target))
        n_reference = sum(map(len, source))
        if not n_words or not n_reference:
            raise ToolError(f"The {'text' if not n_words else 'reference'} has no words")
        title = f"Reference text, {plural(n_reference, 'word')}"
    search = partial(ents_keyness, target, source, measure=measure, positive=positive, n=n)
    with ents_errors():
        found = search(min_freq=min_freq, top_n=top_n)
        rare = not found and min_freq > 1 and search(top_n=1)
    if rare:
        warnings.append(f"No keywords with a frequency of {min_freq} or more: decrease min_freq")
    elif not found:
        direction = "more" if positive else "less"
        warnings.append(f"No words are {direction} frequent in the text than in the reference")
    critical = ", ".join(f"{value} - p < {level}" for level, value in G2_CRITICAL_VALUES.items())
    keywords: list[dict[str, Any]] = [
        # enTS joins the words of an n-gram with "_", the response with a space, as in the text
        {"word": keyword.word.replace("_", " ") if n > 1 else keyword.word}
        | {field: clean(getattr(keyword, field)) for field in KEYWORD_FIELDS}
        for keyword in found
    ]
    weak = [item["word"] for item in keywords if (item["p_value"] or 0) >= SIGNIFICANCE]
    if weak:
        warnings.append(
            f"Keywords with p_value of {SIGNIFICANCE} or more: {', '.join(weak)} - their "
            "difference from the reference can be chance; a longer text gives more reliable "
            "keywords"
        )
    return {
        "n_words": n_words,
        "reference": title,
        "measure": f"{measure}: {KEYNESS_MEASURES[measure].format(critical=critical)}",
        "keywords": keywords,
        "warnings": warnings,
    }


def dictionary_words(text: str) -> int:
    """
    Number of the words of a text that enTS compares with the frequency dictionary

    Description:
        Both words of a contraction and the possessive 's, without the numbers in
        figures, the initials and the single words with a digit or a hyphen (e-mail)

    Arguments:
        text (str): Text

    Returns:
        int: Number of words

    Example:
        >>> dictionary_words("J. Woods doesn't read 20 books.")
        5
    """
    from ents.datasets.freq_dict import WORD_PATTERN, lemma_key
    from ents.utils import get_document

    # With PROPN the key is the form itself as the dictionary writes it
    return sum(
        1
        for word in get_document(text).words
        if WORD_PATTERN.fullmatch(lemma_key(word.form, pos="PROPN"))
    )


def auto_window(sizes: dict[str, list[int]]) -> int:
    """
    Size of a window by the length of the texts

    Arguments:
        sizes (dict[str, list[int]]): Corpus - the number of words of every text

    Returns:
        int: At most 1000 words and such that each corpus has 10 windows at least and the
            shortest text splits into two at least; with too few words for 10 windows - as many
            windows as the smallest one of 100 words gives

    Example:
        >>> [auto_window({"A": [words], "B": [words]}) for words in (228, 950, 1500, 100_000)]
        [114, 105, 150, 1000]
        >>> auto_window({"A": [600] * 4, "B": [5000]})
        200
    """
    shortest = min(n for counts in sizes.values() for n in counts if n)

    def windows(size: int) -> list[int]:
        return [min(TEST_WINDOWS, sum(n // size for n in counts)) for counts in sizes.values()]

    limit = shortest // max(2, ceil(shortest / AUTO_WINDOW))
    sizes_down = range(limit, MIN_WINDOW, -1)
    return next((size for size in sizes_down if windows(size) == windows(MIN_WINDOW)), MIN_WINDOW)


def coverage_warnings(
    windows: dict[str, list[list[str]]], sizes: dict[str, list[int]], size: int | None
) -> list[str]:
    """
    Warnings about the part of the corpora left out of the comparison

    Description:
        The texts without windows (shorter than a window or without words), the
        words of the rests and of such texts if they take more than 10% of the
        words of a corpus, and for the whole texts - mean lengths of the texts
        of the corpora that differ more than 1.25 times

    Arguments:
        windows (dict[str, list[list[str]]]): Corpus - the windows of every text
        sizes (dict[str, list[int]]): Corpus - the number of words of every text
        size (int): Size of a window in words; None - the whole texts

    Returns:
        list[str]: Warnings
    """
    warnings = []
    for label, items in windows.items():
        dropped = sum(1 for item in items if not item)
        if dropped:
            reason = (
                "without words"
                if size is None
                else f"shorter than a window of {plural(size, 'word')}"
            )
            warnings.append(
                f"The texts of corpus {label} {reason} are left out of the comparison: "
                f"{dropped} of {len(items)}"
            )
        if size is not None:
            total = sum(sizes[label])
            lost = total - sum(map(len, items)) * size
            if lost > LOST_SHARE * total:
                where = "the rests of the texts" + (" and the texts" if dropped else "")
                advice = (
                    "a smaller window loses less text"
                    if size > MIN_WINDOW
                    else f"a window below {MIN_WINDOW} words is not allowed, whole_texts=true "
                    "compares the whole texts"
                )
                warnings.append(
                    f"The words of corpus {label} in {where} shorter than a window of "
                    f"{plural(size, 'word')} are left out of the comparison: {lost} of "
                    f"{plural(total, 'word')}; {advice}"
                )
    if size is None:
        means = {
            label: sum(counts) / sum(1 for count in counts if count)
            for label, counts in sizes.items()
        }
        if max(means.values()) > WINDOW_RATIO * min(means.values()):
            warnings.append(
                f"The mean length of a text is {plural(round(means['A']), 'word')} in A and "
                f"{means['B']:.0f} in B: the features that depend on the length of a text "
                "(lexical diversity, shares and frequencies of words) differ because of it too; "
                "to compare passages of one length, compare by windows (whole_texts=false)"
            )
    return warnings


def compare_texts(
    a: Annotated[
        tuple[str, ...],
        Field(description="Texts of the first corpus (A)", max_length=MAX_TEXTS),
    ] = (),
    b: Annotated[
        tuple[str, ...],
        Field(description="Texts of the second corpus (B)", max_length=MAX_TEXTS),
    ] = (),
    a_paths: Annotated[
        tuple[str, ...],
        Field(
            description="Absolute paths to files with the texts of corpus A or links "
            "ents://datasets/... from find_texts, with a or instead of it; a query link gives all "
            "its texts as separate texts of the corpus",
            max_length=MAX_TEXTS,
        ),
    ] = (),
    b_paths: Annotated[
        tuple[str, ...],
        Field(
            description="Absolute paths to files with the texts of corpus B or links "
            "ents://datasets/... from find_texts, with b or instead of it; a query link gives all "
            "its texts as separate texts of the corpus",
            max_length=MAX_TEXTS,
        ),
    ] = (),
    window: Annotated[
        int | None,
        Field(
            description="Size of a window in words; not set - at most 1000 and such that each "
            "corpus has 10 windows at least and the shortest text splits into two at least, but at "
            "least 100. With fewer than 8 windows in both corpora nothing is significant, and the "
            "more windows there are, the more often passages of one text differ too: from "
            "a much longer text take a passage as long as the shorter one",
            ge=MIN_WINDOW,
            le=10_000,
        ),
    ] = None,
    whole_texts: Annotated[
        bool,
        Field(
            description="Compare the whole texts, without windows; needs two texts at least in each corpus"
        ),
    ] = False,
    top_n: Annotated[
        int, Field(description="Number of the features with the largest difference", ge=1, le=200)
    ] = 15,
) -> dict[str, Any]:
    """Compare two corpora of texts by the features of style and find where they differ most.

    Use it for authorship attribution and for comparing genres, translations, texts by a person and by a model. The texts are cut in order into windows of exactly window words (whole_texts - the whole texts), 209 features of enTS are computed for every window, and the distributions of a feature in the corpora A and B are compared. The rest of a text shorter than a window and a text shorter than a window are left out: the response warns about such texts and about losing more than 10% of the words of a corpus. The comparison needs two windows at least in each corpus. The syntactic parse takes most of the time: two corpora of 250 thousand characters each are compared in about 9 seconds, of 500 thousand - in about 16. Pass the texts from files through a_paths and b_paths.

    Features by prefix: basic_ - shares of long, complex, simple, mono- and polysyllabic words, of letters, spaces and marks, letters and syllables per word; readability_ - the readability formulas, the shares of unfamiliar words and the consensus grade; diversity_ - measures of lexical diversity; morph_ - shares of the parts of speech and of the features of one value among all the words (morph_pos_NOUN, morph_polarity_Neg), of the values of the other features among the words that carry them (morph_tense_Past), of the modal verbs, passive participles, forms of be, contracted forms (morph_p_contracted) and adverbs in -ly; sents_ - the mean length of a sentence in words, its standard deviation, coefficient of variation and the autocorrelation of adjacent lengths; punct_ - the marks by type per 1000 words; cohesion_ - the cohesion statistics: repetitions between sentences, pronouns, givenness, repetition of tense and aspect, connectors per 1000 words; syntax_ - the statistics of the group syntax: dependency lengths, tree shape, clauses and the indices of L2SCA, chains, noun strings, participial and gerund clauses, the passive, phrasal verbs, word order, similarity of adjacent sentences.

    The result has "window" - the size of a window (null - the whole texts), "n_windows" and "n_texts" - the number of windows and texts in A and B, and "features" - the features by decreasing absolute Cliff's delta, the significant (p_holm < 0.05) first, with equal delta by the relative difference of the medians: the means over the windows "mean_a" and "mean_b", the difference of the medians A - B "median_diff" with its 95% bootstrap interval "ci_low" - "ci_high", Cliff's delta "cliff_delta" (from -1 to 1: the share of the pairs of windows where A is greater minus the share where it is smaller; in absolute value from 0.147 - a small, from 0.33 - a medium, from 0.474 - a large effect, Romano et al. 2006) and the p-value of the Mann-Whitney U test with Holm's correction for the number of features "p_holm". The windows of one text are not independent: p_holm takes them as independent and is too small when a corpus has few texts, while the bootstrap interval takes whole texts and is undefined with one text in a corpus. The key "warnings" lists the warnings: a corpus not in English, texts of the corpora of different length with whole_texts, texts or their rests left out of the comparison, one text in a corpus, a text much longer than the other, too few windows, no significant difference.
    """
    load_corpus("compare")
    from ents.corpus import compare_corpora, split_windows
    from ents.utils import iter_text_words

    warnings = []
    corpora = {}
    for label, texts, paths in (("A", a, a_paths), ("B", b, b_paths)):
        name = f"Corpus {label}"
        corpus = [prepare_text(text, name, check=False) for text in texts]
        for path in paths:
            corpus += [prepare_text(text, name, check=False) for text in read_texts(path, name)]
        if not corpus:
            raise ToolError(
                f"{name} is empty: pass texts in {label.lower()} or paths to files in "
                f"{label.lower()}_paths"
            )
        check_length(sum(map(len, corpus)), name)
        warnings += [f"{name}: {warning}" for warning in language_warnings("\n\n".join(corpus))]
        corpora[label] = corpus
    sizes = {
        label: [sum(1 for _ in iter_text_words(text)) for text in corpus]
        for label, corpus in corpora.items()
    }
    for label, counts in sizes.items():
        if not sum(counts):
            raise ToolError(f"Corpus {label}: the texts have no words")
    if whole_texts:
        size = None
    elif window is not None:
        size = window
    else:
        size = auto_window(sizes)
    with ents_errors():
        windows = {
            label: [split_windows(text, window=size) for text in corpus]
            for label, corpus in corpora.items()
        }
    n_windows = {label.lower(): sum(map(len, items)) for label, items in windows.items()}
    if min(n_windows.values()) < 2:
        if size is None:
            advice = (
                "pass two texts with words at least to each corpus or compare by windows "
                "(whole_texts=false)"
            )
        elif size > MIN_WINDOW:
            advice = (
                f"the texts are short for a window of {plural(size, 'word')}: set a smaller "
                f"window (at least {MIN_WINDOW}), add texts or compare the whole texts "
                "(whole_texts=true)"
            )
        else:
            advice = (
                f"the texts are short even for the smallest window of {MIN_WINDOW} words: compare "
                "the whole texts (whole_texts=true, two texts at least in each corpus) or, with "
                "fewer texts, compare the results of analyze_text"
            )
        raise ToolError(
            f"Windows in A: {n_windows['a']}, in B: {n_windows['b']}; the comparison of "
            f"distributions needs two windows at least in each corpus; {advice}"
        )
    warnings += coverage_warnings(windows, sizes, size)
    with ents_errors():
        table = compare_corpora(corpora["A"], corpora["B"], window=size, labels=("A", "B"))
    n_texts = {"a": int(table["n_texts_A"].max()), "b": int(table["n_texts_B"].max())}
    for label, count in n_texts.items():
        if count < 2:
            warnings.append(
                f"Corpus {label.upper()} has one text: the interval of the difference of the "
                "medians is undefined, and p_holm takes the windows of one text as independent "
                "and is too small; the differences may be features of the text, not of the corpus"
            )
    significant = (table["p_holm"] < SIGNIFICANCE).any()
    lengths = {label: sum(counts) for label, counts in sizes.items()}
    short, long = sorted(lengths, key=lengths.__getitem__)
    if (
        size
        and significant
        and max(n_texts.values()) == 1
        and lengths[long] >= LENGTH_RATIO * lengths[short]
    ):
        warnings.append(
            f"Text {long} is much longer than text {short}: with such lengths even passages of one "
            "text often differ significantly; it is more reliable to compare texts of about the "
            f"same length, from {TEST_WORDS} words: take a passage of text {long}"
        )
    more = "more text" if size else "more texts"
    in_corpora = f"windows in A: {n_windows['a']}, in B: {n_windows['b']}"
    if not significant:
        # With windows the words left out of them are not compared
        n_words = min(n_windows.values()) * size if size else min(map(sum, sizes.values()))
        warnings.append(
            f"No difference is significant after Holm's correction (p_holm < {SIGNIFICANCE}): "
            f"{in_corpora}. "
            + (
                f"So little text does not show that the corpora are alike: it needs {more}, and "
                "Cliff's delta is a rough estimate"
                if min(n_windows.values()) < ENOUGH_WINDOWS or n_words < ENOUGH_WORDS
                else "There is enough text, and no difference of the corpora is found"
            )
        )
    elif min(n_windows.values()) < FEW_WINDOWS:
        warnings.append(
            f"The significance is unreliable, {in_corpora}: with fewer than {FEW_WINDOWS} in a "
            "corpus p_holm is too small, and a feature that differs by chance may come as "
            f"significant. It needs {more}"
        )
    if (
        size
        and min(n_windows.values()) < TEST_WINDOWS
        and lengths[short] >= TEST_WORDS
        and (default := auto_window(sizes)) < size
    ):
        warnings.append(
            f"Too few windows for the test: the default window, {plural(default, 'word')}, suits "
            "these texts better"
        )
    scale = table[["mean_A", "mean_B"]].abs().max(axis=1)
    # The order of enTS - the significant first, by absolute delta within; with equal delta - medians
    ordered = table.assign(
        significant=table["p_holm"] < SIGNIFICANCE,
        delta=table["cliff_delta"].abs(),
        relative=(table["median_diff"].abs() / scale).fillna(0),
    ).sort_values(
        ["significant", "delta", "relative"], ascending=False, na_position="last", kind="stable"
    )
    shown = ordered.head(top_n)
    last = shown.iloc[-1]
    rest = ordered.iloc[top_n:]
    hidden = int(
        ((rest["delta"] == last["delta"]) & (rest["significant"] == last["significant"])).sum()
    )
    if hidden and last["delta"]:
        warnings.append(
            f"Beyond top_n there are {plural(hidden, 'more feature')} with the same absolute "
            f"Cliff's delta {clean(float(last['delta']))}: with equal delta the features are ordered by "
            "the relative difference of the medians; top_n gives more features"
        )
    return {
        "window": size,
        "n_windows": n_windows,
        "n_texts": n_texts,
        "features": [
            {"feature": feature}
            | {field: clean(float(row[column])) for field, column in COMPARISON_FIELDS.items()}
            for feature, row in shown.iterrows()
        ],
        "warnings": warnings,
    }
