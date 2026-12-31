import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING, Any, Literal, Self

if TYPE_CHECKING:
    from anyseg import Document
    from ents import BasicStats

NormsGenre = Literal["fiction", "informational"]
GroupResult = tuple[dict[str, Any], list[str]]

SIGNIFICANT_DIGITS = 4
SIGNIFICANCE = 0.05
# The groups readability, unadapted_readability, lexical and verse do not count numbers as words
NO_WORDS_WARNING = "The group {group} is not computed: the text has no words, and numbers are not counted as words"
UNDEFINED_PREFIX = "Undefined on this text: "
OTHER_REASON = "the value is undefined on such a text"
# Characters of the lines or rows of a response in JSON
RESPONSE_BUDGET = 40_000
# The parse takes several times longer than the morphology the groups morph and style need
PARSED_GROUPS = frozenset({"cohesion", "syntax"})
# Prose does not have such sentences, a poem of a single sentence does
MAX_SENT_WORDS = 100


class StatsWarning(str):
    """
    Warning about some of the statistics of a group

    Arguments:
        template (str): Text, with {names} in place of the names of the statistics if it lists them
        names (Iterable[str]): Statistics the warning is about

    Methods:
        only: The warning about the statistics of a list

    Example:
        >>> warning = StatsWarning("Undefined: {names} - the text is short", ["hdd", "mtld"])
        >>> warning
        'Undefined: hdd, mtld - the text is short'
        >>> warning.only(["mtld", "ttr"]), warning.only(["ttr"])
        ('Undefined: mtld - the text is short', None)
    """

    template: str
    names: tuple[str, ...]

    def __new__(cls, template: str, names: Iterable[str]) -> Self:
        names = tuple(names)
        warning = super().__new__(cls, template.replace("{names}", ", ".join(names)))
        warning.template, warning.names = template, names
        return warning

    def only(self, keys: Iterable[str]) -> "StatsWarning | None":
        """The warning about those of its statistics that are in keys; None - there are none"""
        names = [name for name in self.names if name in keys]
        return StatsWarning(self.template, names) if names else None


@dataclass(frozen=True)
class Options:
    """
    Settings of the statistic groups

    Attributes:
        distributions (bool): Add the distributions to the group basic
        reader_grade (int | None): Grade of the reader for the norms of the school stages;
            None - the consensus grade of the text
        norms_genre (str | None): Genre of the norms of the school stages of enTS;
            None - not known, the norms of fiction
        blank_lines (bool): A paragraph of the group cohesion is a part of the text between
            blank lines, not a line
    """

    distributions: bool = False
    reader_grade: int | None = None
    norms_genre: NormsGenre | None = None
    blank_lines: bool = False


class Analysis:
    """
    Text with the settings and the enTS objects shared by the statistic groups

    Description:
        The basic statistics of the group basic and the parsed document of the groups
        cohesion and syntax are computed on first access

    Arguments:
        text (str): Text in English
        options (Options): Settings of the groups; None - the defaults
        groups (Iterable[str]): Groups computed on the text

    Attributes:
        text (str): Text in English
        options (Options): Settings of the groups
        parsed (bool): One of the groups needs the parsed document
    """

    def __init__(
        self, text: str, options: Options | None = None, groups: Iterable[str] = ()
    ) -> None:
        self.text = text
        self.options = Options() if options is None else options
        self.parsed = not PARSED_GROUPS.isdisjoint(groups)

    @cached_property
    def basic(self) -> "BasicStats":
        """Basic statistics of the text with the normalized shares"""
        from ents import BasicStats

        return BasicStats(self.text, normalize=True)

    @cached_property
    def document(self) -> "Document":
        """Document of anySeg with the morphology and the dependency tree"""
        from ents import parse_document

        return parse_document(self.text)

    @property
    def source(self) -> "str | Document":
        """Source of the groups morph and style: the document if the text is parsed anyway, or the text"""
        return self.document if self.parsed else self.text


def clean(value: Any) -> Any:
    """
    Value of a statistic ready for JSON

    Description:
        A float is rounded to four significant digits; nan and infinity, which
        JSON does not have, become None. Other values do not change

    Arguments:
        value (Any): Value of an enTS statistic

    Returns:
        Any: Value for the tool response

    Example:
        >>> clean(0.0061549), clean(1771.13), clean(float("nan")), clean(7)
        (0.006155, 1771.0, None, 7)
    """
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return float(f"{value:.{SIGNIFICANT_DIGITS}g}")
    return value


def stat(
    value: Any,
    description: str,
    share: float | None = None,
    interpretation: str | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Statistic in the tool response

    Arguments:
        value (Any): Value of the statistic
        description (str): What the statistic computes
        share (float): Share of all words or characters; None - no share
        interpretation (str): Reading of the value by a scale; None - no scale
        details (dict[str, Any]): Other keys of the statistic, before the description

    Returns:
        dict[str, Any]: Value, share, interpretation, other keys and description

    Example:
        >>> stat(0.85714, "Share", interpretation="high")
        {'value': 0.8571, 'interpretation': 'high', 'description': 'Share'}
    """
    item: dict[str, Any] = {"value": clean(value)}
    if share is not None:
        item["share"] = clean(share)
    if interpretation is not None:
        item["interpretation"] = interpretation
    item |= details or {}
    item["description"] = description
    return item


def undefined_warnings(stats: dict[str, dict[str, Any]], reason: str) -> list[str]:
    """
    Warning about the statistics undefined on the text

    Arguments:
        stats (dict[str, dict[str, Any]]): Statistics of a group
        reason (str): Why the values are undefined

    Returns:
        list[str]: Warning with the list of statistics with the value None, or an empty list

    Example:
        >>> undefined_warnings({"hdd": {"value": None}, "ttr": {"value": 1.0}}, "the text is short")
        ['Undefined on this text: hdd - the text is short']
    """
    names = [name for name, item in stats.items() if item["value"] is None]
    if not names:
        return []
    return [StatsWarning(f"{UNDEFINED_PREFIX}{{names}} - {reason}", names)]


def reason_warnings(
    stats: dict[str, dict[str, Any]], reasons: Mapping[str, str], other: str = OTHER_REASON
) -> list[str]:
    """
    Warnings about the statistics undefined on the text, one for every reason

    Arguments:
        stats (dict[str, dict[str, Any]]): Statistics of a group
        reasons (Mapping[str, str]): Why the value of a statistic is undefined, by its name
        other (str): Reason of the statistics that are not in reasons

    Returns:
        list[str]: Warnings in the order of the statistics

    Example:
        >>> reason_warnings({"p_modal": {"value": None}}, {"p_modal": "no finite forms"})
        ['Undefined on this text: p_modal - no finite forms']
    """
    by_reason: dict[str, dict[str, dict[str, Any]]] = {}
    for name, item in stats.items():
        by_reason.setdefault(reasons.get(name, other), {})[name] = item
    return [
        warning
        for reason, items in by_reason.items()
        for warning in undefined_warnings(items, reason)
    ]


def sentence_warnings(mean_len: float, names: Iterable[str]) -> list[str]:
    """
    Warning about a text whose sentences are too long to be sentences

    Arguments:
        mean_len (float): Words per sentence
        names (Iterable[str]): Statistics that rest on the length of the sentences

    Returns:
        list[str]: Warning if a sentence has more than 100 words on average, or an empty list

    Example:
        >>> sentence_warnings(21.5, ["lix"])
        []
        >>> sentence_warnings(1980, ["lix"])
        ['The sentences have more than 100 words on average: either the punctuation between them is lost or, as in some verse, they are that long; the values that rest on their length say nothing about the difficulty of the text']
    """
    if mean_len <= MAX_SENT_WORDS:
        return []
    return [
        StatsWarning(
            f"The sentences have more than {MAX_SENT_WORDS} words on average: either the "
            "punctuation between them is lost or, as in some verse, they are that long; the values "
            "that rest on their length say nothing about the difficulty of the text",
            names,
        )
    ]


def plural(count: int, noun: str) -> str:
    """
    Number with a noun in the singular or in the plural

    Arguments:
        count (int): Number
        noun (str): Noun in the singular with the plural in -s

    Returns:
        str: Number and noun

    Example:
        >>> plural(1, "word"), plural(250, "word")
        ('1 word', '250 words')
    """
    return f"{count} {noun}{'' if count == 1 else 's'}"


def within_budget(rows: list[dict[str, Any]], budget: int) -> list[dict[str, Any]]:
    """
    First rows of a response that fit a number of characters, at least one

    Arguments:
        rows (list[dict[str, Any]]): Rows
        budget (int): Largest number of characters of the rows in JSON

    Returns:
        list[dict[str, Any]]: First rows

    Example:
        >>> within_budget([{"word": "cat"}, {"word": "dog"}, {"word": "bird"}], 32)
        [{'word': 'cat'}, {'word': 'dog'}]
    """
    size = 0
    for number, row in enumerate(rows):
        size += len(json.dumps(row, ensure_ascii=False))
        if number and size > budget:
            return rows[:number]
    return rows
