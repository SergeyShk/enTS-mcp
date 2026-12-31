import re
from collections import Counter
from collections.abc import Sequence
from typing import Annotated, Any, cast

from fastmcp.exceptions import ToolError
from pydantic import Field

from .analysis import (
    RESPONSE_BUDGET,
    Analysis,
    NormsGenre,
    Options,
    StatsWarning,
    clean,
    within_budget,
)
from .errors import ents_errors
from .groups import DEFAULT_GROUPS, GROUPS, Group
from .groups.basic import BASIC_DISTRIBUTIONS
from .inputs import DATASET_SCHEME, PATH, TEXT, load_ents, read_source, read_sources
from .language import language_warnings, markup_warnings

NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
# Frequencies of a statistic that is a dictionary over a corpus: top_words of hundreds of texts has thousands of keys
TOTALS_TOP = 20


def analyze_text(
    text: Annotated[str, Field(description=TEXT)] = "",
    path: Annotated[str | None, Field(description=PATH)] = None,
    groups: Annotated[
        tuple[Group, ...],
        Field(description="Statistic groups; each is a key of the result"),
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
        NormsGenre | None,
        Field(
            description="Genre of the norms of the stages (group readability): fiction - "
            "stories, with norms for grades 1-5 and 9-12; informational - essays, speeches, "
            "documents and popular science, with norms for all the grades 1-12; not set - fiction, "
            "with a warning"
        ),
    ] = None,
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
    per_text: Annotated[
        tuple[str, ...],
        Field(
            description="Statistics «group.key» of every text of a query link to a dataset in "
            "path (verse.meter, readability.consensus_grade): the response is a table of the "
            "texts with these values and a summary over the corpus instead of the groups; "
            "groups are not needed then",
            max_length=10,
        ),
    ] = (),
) -> dict[str, Any]:
    """Measure an English text with the statistics of the enTS library.

    Use it to get exact numbers about a text instead of judging it by eye. Only the requested groups are computed. Pass a text from a file through path instead of sending it whole: this is faster, and the statistics are computed on the original text.

    The result has a key for every requested group: a statistic with its value "value", its share "share" or its interpretation by a scale "interpretation", if it has them, and its description "description" - what it computes; the markers of the administrative style (group style) and the phrasal verbs (group syntax) also have the number of occurrences "count" and what is found "found". The value null means the statistic is undefined on this text. The key "warnings" lists the reasons why the values may be unstable or make no sense for this text: a short text, a text not in English, a dictionary not downloaded (then the warning names the command that downloads it). Read the warnings before drawing conclusions.

    With per_text the response is "per_text" instead of the groups: "rows" - for every text the link "path", the title "title" and the values by the keys «group.key» (null where a text has none), "summary" - over all the texts: "n" - how many texts have the value, "mean", "min" and "max" of numbers, "counts" of strings, "totals" of dictionaries.

    Statistic groups:
    - basic: sentences, words, syllables, letters and punctuation marks; unique, long (7 or more letters), complex (3 or more syllables) and monosyllabic words with their shares.
    - readability: the formulas of English and their consensus grade, read as a school stage of the United States and the reader age or by the bands of their scales, numbers not counted as words (Flesch-Kincaid, Flesch reading ease, Coleman-Liau, ARI, SMOG, Gunning fog, Dale-Chall and others); the reading time. The features level_* are read by the norms of a school stage, the quartiles of its texts: for reader_grade, without it for the consensus grade, by the genre norms_genre; there are no norms above grade 12.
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
    if per_text:
        return texts_table(text, path, per_text, options)
    if not groups:
        raise ToolError(f"No statistic groups are given; the groups: {', '.join(GROUPS)}")
    text = read_source(text, path)
    analysis = Analysis(text, options, groups)
    result: dict[str, Any] = {}
    warnings = language_warnings(text) + markup_warnings(text)
    with ents_errors():
        for group in dict.fromkeys(groups):
            result[group], group_warnings = GROUPS[group](analysis)
            warnings += group_warnings
    if not descriptions:
        for stats in result.values():
            for item in stats.values():
                item.pop("description", None)
    # Two groups may warn about the same sentences
    return result | {"warnings": list(dict.fromkeys(warnings))}


def texts_table(
    text: str, path: str | None, names: tuple[str, ...], options: Options
) -> dict[str, Any]:
    """
    Statistics of every text of a link to a dataset

    Description:
        The groups the statistics «group.key» need are computed for every text
        of the link apart. A row of the table is the link and the title of the
        text and the values of the statistics; a text where the group does not
        give the statistic has None. The summary is column_summary. The warnings
        about other statistics of the groups (StatsWarning) are left out, the
        others are merged by merge_warnings. The rows are limited to
        RESPONSE_BUDGET characters, the summary covers all the texts

    Arguments:
        text (str): Text from the argument; the table is computed only by a link to a dataset
        path (str | None): Link ents://datasets/... to a query or a record
        names (tuple[str, ...]): Statistics «group.key»
        options (Options): Settings of the groups

    Returns:
        dict[str, Any]: Table "per_text" with the statistics, rows and summary, and "warnings"

    Raises:
        ToolError: If path is not a link to a dataset, a statistic is given wrong or no
            text has it in its group
    """
    if text or path is None or not path.startswith(DATASET_SCHEME):
        raise ToolError(
            "per_text is computed by a link to a dataset in path (ents://datasets/... from "
            "find_texts), without text"
        )
    wanted: dict[str, list[str]] = {}
    for name in dict.fromkeys(names):
        group, _, key = name.partition(".")
        if group not in GROUPS or not key:
            raise ToolError(
                f"The statistic of per_text {name!r} is not «group.key»; the groups: "
                f"{', '.join(GROUPS)}"
            )
        wanted.setdefault(group, []).append(key)
    rows = []
    known: dict[str, dict[str, None]] = {group: {} for group in wanted}
    collected: list[str] = []
    for source in read_sources(text, path):
        analysis = Analysis(source.text, options, wanted)
        found = language_warnings(source.text) + markup_warnings(source.text)
        row: dict[str, Any] = {"path": source.link, "title": source.title}
        for group, keys in wanted.items():
            with ents_errors():
                stats, group_warnings = GROUPS[cast(Group, group)](analysis)
            known[group].update(dict.fromkeys(stats))
            for warning in group_warnings:
                about = warning.only(keys) if isinstance(warning, StatsWarning) else warning
                found += [about] if about else []
            for key in keys:
                row[f"{group}.{key}"] = stats[key]["value"] if key in stats else None
        collected += dict.fromkeys(found)
        rows.append(row)
    for group, keys in wanted.items():
        # A group without words gives no statistics at all, and its warning says why
        missing = [key for key in keys if known[group] and key not in known[group]]
        if missing:
            reasons = [
                item
                for item in collected
                if isinstance(item, StatsWarning) and missing[0] in item.names
            ]
            hint = "".join(f"; {item}" for item in merge_warnings(reasons))
            if (
                group == "basic"
                and missing[0] in BASIC_DISTRIBUTIONS
                and not options.distributions
            ):
                hint = "; the distributions are given with distributions=true"
            raise ToolError(
                f"No text has the statistic {group}.{missing[0]}; the group {group} gave: "
                f"{', '.join(known[group])}{hint}"
            )
    summary = {name: column_summary([row[name] for row in rows]) for name in dict.fromkeys(names)}
    shown = within_budget(rows, RESPONSE_BUDGET)
    warnings = merge_warnings(collected)
    if len(shown) < len(rows):
        warnings.insert(
            0,
            f"Rows: {len(shown)} of {len(rows)} are shown: the response is limited to "
            f"{RESPONSE_BUDGET} characters of rows, and the summary covers all the texts; narrow "
            "the query or pass fewer statistics to see more rows",
        )
    return {
        "per_text": {"stats": list(dict.fromkeys(names)), "rows": shown, "summary": summary},
        "warnings": warnings,
    }


def merge_warnings(warnings: Sequence[str]) -> list[str]:
    """
    Equal warnings of different texts as one line with the number of texts

    Description:
        The warnings that differ only in numbers (the number of words of a text)
        are merged into one: different numbers as a range from the smallest to
        the largest

    Arguments:
        warnings (Sequence[str]): Warnings of all the texts, without repetitions within a text

    Returns:
        list[str]: Warnings by decreasing number of texts

    Example:
        >>> merge_warnings(["Words: 12, fewer than 100", "Words: 40, fewer than 100", "No meter"])
        ['Words: 12-40, fewer than 100 (texts: 2)', 'No meter (texts: 1)']
    """
    templates: dict[str, list[list[str]]] = {}
    for warning in warnings:
        template = NUMBER.sub("{}", warning.replace("{", "{{").replace("}", "}}"))
        templates.setdefault(template, []).append(NUMBER.findall(warning))
    merged = []
    for template, numbers in sorted(templates.items(), key=lambda item: -len(item[1])):
        values = []
        for column in zip(*numbers, strict=True):
            low, high = min(column, key=to_number), max(column, key=to_number)
            values.append(low if low == high else f"{low}-{high}")
        merged.append(f"{template.format(*values)} (texts: {len(numbers)})")
    return merged


def to_number(value: str) -> float:
    """Number written with a point or a comma"""
    return float(value.replace(",", "."))


def column_summary(values: list[Any]) -> dict[str, Any]:
    """
    Summary of a column of the table per_text

    Arguments:
        values (list[Any]): Values of a statistic by text; None - undefined

    Returns:
        dict[str, Any]: Number of the defined values and the mean, the smallest and the
            largest for numbers, the frequencies of the values for strings or the summed
            frequencies, up to TOTALS_TOP most frequent, for dictionaries (parts of speech,
            rhyme schemes)

    Example:
        >>> column_summary([1, 2, None]), column_summary(["iambic", "trochaic", "iambic"])
        ({'n': 2, 'mean': 1.5, 'min': 1, 'max': 2}, {'n': 3, 'counts': {'iambic': 2, 'trochaic': 1}})
        >>> column_summary([{"Verb": 2, "Noun": 1}, {"Verb": 3}])
        {'n': 2, 'totals': {'Verb': 5, 'Noun': 1}}
    """
    defined = [value for value in values if value is not None]
    if defined and all(isinstance(value, dict) for value in defined):
        totals: Counter[str] = Counter()
        for value in defined:
            totals.update(value)
        return {"n": len(defined), "totals": dict(totals.most_common(TOTALS_TOP))}
    if defined and all(isinstance(value, (int, float)) for value in defined):
        return {
            "n": len(defined),
            "mean": clean(sum(defined) / len(defined)),
            "min": min(defined),
            "max": max(defined),
        }
    counts = Counter(str(value) for value in defined)
    return {"n": len(defined), "counts": dict(counts.most_common())}
