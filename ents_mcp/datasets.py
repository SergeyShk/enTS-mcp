import inspect
import os
import re
from collections import Counter
from difflib import get_close_matches
from functools import lru_cache
from itertools import accumulate, chain
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal
from urllib.parse import parse_qsl, urlsplit

from fastmcp.exceptions import ToolError
from pydantic import Field

from .analysis import RESPONSE_BUDGET, plural, within_budget
from .data import download_hint
from .errors import ents_errors
from .inputs import DATASET_SCHEME, Source, load_ents
from .settings import Settings

if TYPE_CHECKING:
    from anyts.datasets import Dataset

DatasetName = Literal["english_literature", "eighteenth_century_poetry", "one_stop_english"]
# The enTS class and what the dataset is good for to an agent
DATASETS = {
    "english_literature": (
        "EnglishLiterature",
        "200 works by 125 authors of England, Scotland, Ireland, the United States, Australia "
        "and Canada, from the 1590s to the 1920s (Standard Ebooks, public domain): prose, "
        "poems, drama, nonfiction; the poems of an author are one text; a paragraph "
        "of prose is a line, a speech of a drama and a stanza are several lines up to a blank "
        "one; authorship attribution and comparison of genres and epochs",
    ),
    "eighteenth_century_poetry": (
        "EighteenthCenturyPoetry",
        "3720 poems by 323 poets of the Eighteenth-Century Poetry Archive ECPA (ed. A. Huber, "
        "CC BY-SA 4.0): author, title, years of life, the meter, the rhyme scheme and the tags "
        "of the form and the genre given by the editor; meter, rhyme and comparison of poets",
    ),
    "one_stop_english": (
        "OneStopEnglish",
        "186 newspaper articles, each rewritten for elementary, intermediate and advanced "
        "learners of English, 558 texts (S. Vajjala and I. Lučić, CC BY-SA 4.0): readability "
        "and simplification of texts; a paragraph is a line",
    ),
}
FILTERS = (
    "author",
    "title",
    "genre",
    "country",
    "year_from",
    "year_to",
    "tag",
    "level",
    "min_len",
    "max_len",
)
INT_FILTERS = ("year_from", "year_to", "min_len", "max_len")
# Parameters of a link besides the filters: the part of a record and the number of texts of a query
LINK_NUMBERS = ("part", "limit")
# The characters parse_qsl reads; accents and spaces stay as they are, so that an agent reads the link
QUERY_ESCAPES = str.maketrans({"%": "%25", "&": "%26", "=": "%3D", "#": "%23", "+": "%2B"})
HIDDEN_FIELDS = ("text", "file", "id")
MIN_HINT_WORD = 3
HINT_NAMES = 30
HINT_STOPWORDS = ("the", "and")
# The smallest similarity of a misspelled word (Shakespear)
CLOSE_WORD = 0.8
# The smallest similarity of a whole name of several words (Marc Twane)
CLOSE_NAME = 0.7
# enTS looks for a part of the name, and us is a part of Australia
COUNTRIES = dict.fromkeys(("us", "usa", "u.s.", "america"), "United States")
WORD = re.compile(r"\w+")
# Between the texts of a query read as one text
SEPARATOR = "\n\n"
VERSE_LINES = (
    "In poems and drama a stanza and a speech are several lines and end with a blank line: for "
    "the paragraphs of the group cohesion of analyze_text pass blank_lines=true"
)


def texts_dir() -> Path:
    """Directory of the datasets: the subdirectory texts of the data directory, as in enTS"""
    return Settings.from_env().data_dir / "texts"


def open_dataset(name: str) -> "Dataset":
    """
    Dataset of enTS from the directory of the datasets of the server

    Arguments:
        name (str): Dataset

    Returns:
        Dataset: enTS object of the dataset
    """
    from ents import datasets

    dataset: Dataset = getattr(datasets, DATASETS[name][0])(data_dir=texts_dir())
    return dataset


def dataset_filters(name: str) -> list[str]:
    """
    Filters of find_texts the dataset has: the filters of get_records of enTS

    Arguments:
        name (str): Dataset

    Returns:
        list[str]: Filters in the order of the parameters of find_texts
    """
    parameters = inspect.signature(open_dataset(name).get_records).parameters
    return [key for key in FILTERS if key in parameters]


def is_downloaded(name: str) -> bool:
    """
    Whether the whole dataset is downloaded

    Arguments:
        name (str): Dataset

    Returns:
        bool: True - the dataset is downloaded
    """
    from ents.exceptions import DatasetNotFoundError

    try:
        return bool(open_dataset(name).check_data())
    except DatasetNotFoundError:
        return False


def is_writable(path: Path) -> bool:
    """Whether files can be created in the directory: in a Docker image the data directory belongs to root"""
    while not path.exists():
        path = path.parent
    return os.access(path, os.W_OK)


def check_downloaded(name: str) -> None:
    """
    Checking that the dataset is downloaded

    Arguments:
        name (str): Dataset

    Raises:
        ToolError: If the dataset is not downloaded, with the command that downloads it,
            and if the directory of the datasets is read-only (a Docker image) - with how
            to mount it
    """
    if is_downloaded(name):
        return
    raise ToolError(f"The dataset {name} is not downloaded. {dataset_download_hint(name)}")


def dataset_download_hint(name: str, what: str = "it") -> str:
    """
    How to download a dataset: the command, and for a read-only directory of the datasets
    (a Docker image) - how to mount it

    Arguments:
        name (str): Dataset; «<dataset>» - any dataset
        what (str): What is downloaded: «it», «a dataset»

    Returns:
        str: Sentences without the final period
    """
    if is_writable(texts_dir()):
        return download_hint(what, name)
    return (
        f"The directory {texts_dir()} is read-only. For a Docker image the datasets are "
        f"downloaded on the machine (ENTS_DATA_DIR=<dir> uvx ents-mcp download {name}) and "
        f"mounted as a directory: -v <dir>/texts:{texts_dir()}:ro"
    )


def dataset_records(name: str) -> tuple[dict[str, Any], ...]:
    """
    All the records of the dataset in order; the number of a record is its index in this order

    Arguments:
        name (str): Dataset

    Returns:
        tuple[dict[str, Any]]: enTS records with the length of the text "n_chars"; the text
            itself is given by record_text
    """
    return _records(name, texts_dir())


@lru_cache(maxsize=len(DATASETS))
def _records(name: str, directory: Path) -> tuple[dict[str, Any], ...]:
    """Records of the dataset from the directory, without the texts that lie in files of their own:
    the literature would take 200 MB of memory"""
    records = []
    for record in open_dataset(name).get_records():
        record["n_chars"] = len(record["text"])
        if "file" in record:
            del record["text"]
        records.append(record)
    return tuple(records)


def record_text(name: str, number: int) -> str:
    """
    Text of a record of the dataset

    Arguments:
        name (str): Dataset
        number (int): Number of the record

    Returns:
        str: Text
    """
    record = dataset_records(name)[number]
    if "text" in record:
        return str(record["text"])
    # enTS reads the files of the records with the title only
    found = open_dataset(name).get_records(title=record["title"])
    return next(str(item["text"]) for item in found if item["id"] == record["id"])


def find_records(name: str, filters: dict[str, Any]) -> list[int]:
    """
    Numbers of the records of the dataset that pass the filters of get_records of enTS

    Arguments:
        name (str): Dataset
        filters (dict[str, Any]): Filters of find_texts

    Returns:
        list[int]: Numbers of the records in the order of the dataset

    Raises:
        ToolError: If the dataset has no such filter or the value of a filter is wrong
    """
    allowed = dataset_filters(name)
    unknown = [key for key in filters if key not in allowed]
    if unknown:
        raise ToolError(
            f"The dataset {name} has no filters {', '.join(unknown)}; it has: {', '.join(allowed)}"
        )
    if "country" in filters:
        country = str(filters["country"])
        filters = filters | {"country": COUNTRIES.get(country.strip().lower(), country)}
    index = {record["id"]: number for number, record in enumerate(dataset_records(name))}
    with ents_errors():
        return [index[record["id"]] for record in open_dataset(name).get_records(**filters)]


def empty_hints(name: str, filters: dict[str, Any]) -> list[str]:
    """
    Hints to an empty result: the authors and the titles with the words of the query, the
    countries and the tags of the dataset

    Arguments:
        name (str): Dataset
        filters (dict[str, Any]): Filters with which nothing was found

    Returns:
        list[str]: Hints
    """
    hints = []
    if "author" in filters:
        hints.append(words_hint(name, "author", str(filters["author"])))
    if "title" in filters and not find_records(name, {"title": filters["title"]}):
        hints.append(words_hint(name, "title", str(filters["title"])))
    records = dataset_records(name)
    if "country" in filters and not find_records(name, {"country": filters["country"]}):
        countries = sorted({str(record["country"]) for record in records})
        hints.append(
            f"No country of the dataset {name} matches «{filters['country']}»; the countries: "
            f"{', '.join(countries)}"
        )
    if "tag" in filters:
        tags = Counter(chain.from_iterable(record["tags"] for record in records))
        if filters["tag"] not in tags:
            hints.append(
                f"No text of the dataset {name} has the tag «{filters['tag']}»; the tags by "
                f"decreasing number of texts: {', '.join(tag for tag, _ in tags.most_common())}"
            )
    return hints


def words_hint(name: str, field: Literal["author", "title"], query: str) -> str:
    """
    Authors or titles of the dataset with the most words of the query

    Description:
        The words of the query of MIN_HINT_WORD letters or more, except the and
        and, are compared with the words of the names regardless of case and
        accents, and if no name has any of them - the words closest to them in
        spelling, if every word has one, or the name is compared as a whole; the
        names are given up to HINT_NAMES in alphabetical order

    Arguments:
        name (str): Dataset
        field (str): Field of the records
        query (str): Author or title of the query

    Returns:
        str: Hint: the names with all the words of the query, else with some of them, else
            with words close to them, else that no name has them
    """
    from anyts.datasets import fold_diacritics

    names = {str(record[field]) for record in dataset_records(name)}
    vocabulary = {item: set(WORD.findall(fold_diacritics(item))) for item in names}
    words = {
        word
        for word in WORD.findall(fold_diacritics(query))
        if len(word) >= MIN_HINT_WORD and word not in HINT_STOPWORDS
    }

    def matched(words: set[str]) -> tuple[int, str]:
        best = max((len(words & known) for known in vocabulary.values()), default=0)
        found = sorted(item for item, known in vocabulary.items() if len(words & known) == best)
        more = f" and {len(found) - HINT_NAMES} more" if len(found) > HINT_NAMES else ""
        return best, ", ".join(found[:HINT_NAMES]) + more

    best, found = matched(words)
    if not best:
        known = sorted(set().union(*vocabulary.values()))
        close = [get_close_matches(word, known, 1, CLOSE_WORD) for word in words]
        hint = f"No {field} of the dataset {name} has a word of «{query}»"
        # An absent work has a word close to some other title too
        found = ""
        if close and all(close):
            found = matched(set(chain.from_iterable(close)))[1]
        elif len(words) > 1:
            folded = {fold_diacritics(item): item for item in names}
            whole = get_close_matches(fold_diacritics(query), folded, cutoff=CLOSE_NAME)
            found = ", ".join(folded[item] for item in whole)
        return f"{hint}; close to it: {found}" if found else hint
    if best == len(words):
        return f"{field.capitalize()}s of the dataset {name} with the words of «{query}»: {found}"
    return (
        f"No {field} of the dataset {name} has all the words of «{query}»; with some of them: "
        f"{found}"
    )


def split_parts(text: str, size: int) -> list[str]:
    """
    Parts of a text at most size characters long, at the boundaries of lines

    Description:
        A part is made of whole lines; a line longer than size is cut at a space or at the length

    Arguments:
        text (str): Text
        size (int): Largest length of a part

    Returns:
        list[str]: Parts in order; together they give the text

    Example:
        >>> split_parts("aa bb\\ncc\\ndd", 6), split_parts("aa\\nbbbb cccc", 6)
        (['aa bb\\n', 'cc\\ndd'], ['aa\\n', 'bbbb ', 'cccc'])
    """
    parts: list[str] = []
    current = ""
    for line in text.splitlines(keepends=True):
        while len(line) > size:
            cut = line.rfind(" ", 0, size) + 1 or size
            if current:
                parts.append(current)
                current = ""
            parts.append(line[:cut])
            line = line[cut:]
        if len(current) + len(line) > size:
            parts.append(current)
            current = ""
        current += line
    return [*parts, current] if current else parts


def joined_lengths(name: str, found: list[int]) -> list[int]:
    """Lengths of the first record found, of the first two and so on, joined by a blank line"""
    records = dataset_records(name)
    lengths = accumulate(int(records[number]["n_chars"]) for number in found)
    return [length + len(SEPARATOR) * n for n, length in enumerate(lengths)]


def limit_advice(lengths: list[int], limit: int) -> str:
    """
    How to take the texts of a query that are together longer than the server limit

    Arguments:
        lengths (list[int]): Lengths of the first texts joined (joined_lengths)
        limit (int): Server limit for a text

    Returns:
        str: Advice: the first texts within the limit, the texts one by one

    Example:
        >>> limit_advice([60, 130], 100)[:55]
        'take the first 1 with the parameter limit=1 in the link'
    """
    apart = "take the texts one by one by their links from find_texts, a longer one by parts (?part=<k>)"
    fit = sum(length <= limit for length in lengths)
    return (
        f"take the first {fit} with the parameter limit={fit} in the link or {apart}"
        if fit
        else apart
    )


def record_link(name: str, number: int, part: int | None = None) -> str:
    """Link to a record of a dataset or to its part"""
    link = f"{DATASET_SCHEME}{name}/{number}"
    return link if part is None else f"{link}?part={part}"


def dataset_sources(uri: str, label: str) -> list[Source]:
    """
    Texts by a link to a dataset with their links and titles

    Description:
        ents://datasets/<dataset>/<number> - the text of the record, ?part=<k> -
        its k-th part at most the server limit long (for the texts longer than
        the limit); ents://datasets/<dataset>?<filters> - the texts of all the
        records that pass the filters (find_records), with limit=<n> - of the
        first n. The length of the texts together is checked before they are
        collected

    Arguments:
        uri (str): Link to a record, its part or a query to a dataset
        label (str): What texts they are, for the error messages

    Returns:
        list[Source]: Texts in the order of the dataset

    Raises:
        ToolError: If the link is wrong, the dataset is not downloaded, there is no
            such record or the texts are longer than the limit
    """
    load_ents()
    parts = urlsplit(uri)
    name, _, number = parts.path.strip("/").partition("/")
    if name not in DATASETS:
        raise ToolError(
            f"{label}: the link {uri} has an unknown dataset; there are: {', '.join(DATASETS)}"
        )
    check_downloaded(name)
    records = dataset_records(name)
    limit = Settings.from_env().max_text_length
    query: dict[str, Any] = {}
    for key, value in parse_qsl(parts.query):
        if key in query:
            raise ToolError(
                f"{label}: the filter {key} is repeated in the link {uri}, and it has one value; "
                "the texts of two authors are two links in a_paths or b_paths"
            )
        if key in INT_FILTERS or key in LINK_NUMBERS:
            try:
                query[key] = int(value)
            except ValueError:
                raise ToolError(
                    f"{label}: the parameter {key} in the link {uri} is not an integer: {value!r}"
                ) from None
        else:
            query[key] = value
    if number:
        if not number.isdecimal() or int(number) >= len(records):
            raise ToolError(
                f"{label}: the dataset {name} has no record {number}, the numbers are from 0 to "
                f"{len(records) - 1}"
            )
        text = record_text(name, int(number))
        pieces = split_parts(text, limit) if len(text) > limit else [text]
        part = query.pop("part", None)
        if query:
            raise ToolError(f"{label}: a link to a record {uri} has the parameter part only")
        if part is None and len(pieces) > 1:
            raise ToolError(
                f"{label}: the text {uri} is longer than the server limit ({len(text)} characters "
                f"with a limit of {limit}): take it by parts - {record_link(name, int(number), 1)} "
                f"... {record_link(name, int(number), len(pieces))}, or raise the limit with the "
                "variable ENTS_MCP_MAX_TEXT_LENGTH"
            )
        if part is not None and not 1 <= part <= len(pieces):
            raise ToolError(
                f"{label}: the text {uri} has {plural(len(pieces), 'part')}, not {part}"
            )
        title = str(records[int(number)]["title"])
        if part is None:
            return [Source(text, uri, title)]
        return [Source(pieces[part - 1], uri, f"{title}, part {part} of {len(pieces)}")]
    if "part" in query:
        raise ToolError(f"{label}: only a link to a record has a part, not a query")
    first = query.pop("limit", None)
    found = find_records(name, query)
    if first is not None:
        found = found[: max(first, 0)]
    if not found:
        raise ToolError(f"{label}: the query {uri} finds no texts")
    if len(found) == 1:
        return dataset_sources(record_link(name, found[0]), label)
    lengths = joined_lengths(name, found)
    if lengths[-1] > limit:
        raise ToolError(
            f"{label}: the query {uri} finds {len(found)} texts of {lengths[-1]} characters with "
            f"a limit of {limit}: {limit_advice(lengths, limit)}; or raise the limit with the "
            "variable ENTS_MCP_MAX_TEXT_LENGTH"
        )
    return [
        Source(record_text(name, n), record_link(name, n), str(records[n]["title"])) for n in found
    ]


def dataset_texts(uri: str, label: str) -> list[str]:
    """
    Texts by a link to a dataset (dataset_sources)

    Arguments:
        uri (str): Link to a record, its part or a query to a dataset
        label (str): What texts they are, for the error messages

    Returns:
        list[str]: Texts in the order of the dataset
    """
    return [source.text for source in dataset_sources(uri, label)]


def dataset_text(uri: str, label: str) -> str:
    """
    Text by a link to a dataset: the texts of a query joined by a blank line

    Arguments:
        uri (str): Link to a record, its part or a query to a dataset
        label (str): What text it is, for the error messages

    Returns:
        str: Text
    """
    return SEPARATOR.join(dataset_texts(uri, label))


def find_texts(
    dataset: Annotated[DatasetName, Field(description="Dataset of enTS")],
    author: Annotated[
        str | None,
        Field(
            description="Author, whole words of the name in any order, an initial standing for "
            "a word, regardless of case and accents"
        ),
    ] = None,
    title: Annotated[
        str | None,
        Field(description="Title, a part of it regardless of case, accents and punctuation"),
    ] = None,
    genre: Annotated[
        Literal["prose", "poems", "drama", "nonfiction"] | None,
        Field(
            description="Genre of english_literature; nonfiction - essays, treatises, "
            "autobiographies, biographies, travel"
        ),
    ] = None,
    country: Annotated[
        str | None,
        Field(
            description="Country of the author in english_literature, a part of its name: "
            "England, United States, Ireland, Scotland, Australia, Canada"
        ),
    ] = None,
    year_from: Annotated[
        int | None,
        Field(
            description="Earliest year of the first publication in english_literature; a work "
            "published over several years is found if all of them are in year_from - year_to"
        ),
    ] = None,
    year_to: Annotated[
        int | None,
        Field(description="Latest year of the first publication in english_literature"),
    ] = None,
    tag: Annotated[
        str | None,
        Field(
            description="Tag of eighteenth_century_poetry, one: of the form (sonnet, couplet, "
            "heroiccouplet, quatrain, blankverse, ballad), the meter (iamb, trochee, anapaest, "
            "tetrameter, pentameter) or the genre (ode, elegy, hymn, song, epistle, fable, satire)"
        ),
    ] = None,
    level: Annotated[
        Literal["elementary", "intermediate", "advanced"] | None,
        Field(description="Level of the readers in one_stop_english"),
    ] = None,
    min_len: Annotated[
        int | None, Field(description="Smallest length of a text in characters", ge=1)
    ] = None,
    max_len: Annotated[
        int | None, Field(description="Largest length of a text in characters", ge=1)
    ] = None,
    limit: Annotated[int, Field(description="Number of texts in the response", ge=1, le=200)] = 20,
    offset: Annotated[
        int, Field(description="How many texts found to skip: the next page", ge=0)
    ] = 0,
) -> dict[str, Any]:
    """Find texts in the datasets of enTS and get links to them for the other tools.

    Use it when a reference text or corpus is needed: the sonnets of a poet, the prose of a classic, the drama of an epoch, articles of a known level. The texts do not come in the response: pass the link "path" (ents://datasets/<dataset>/<number>) to path, reference_path, a_paths or b_paths of any tool instead of a path to a file, or the link "query" to take all the texts found: analyze_text takes them as one text (with per_text - a table of the statistics of every text), kwic, collocations, dispersion and keyness tell the texts apart, in a_paths and b_paths of compare_texts they are separate texts of the corpus. A text longer than the server limit is taken by parts: "path" with ?part=<k>, k from 1 to "parts"; the texts of a query together are within the same limit, and limit=<n> among its filters takes the first n texts.

    Datasets, each with its own filters; a filter the dataset does not have gives an error with the list of those it has:
    - english_literature: 200 works by 125 authors of Britain, Ireland, the United States, Australia and Canada from the 1590s to the 1920s (the poems of an author are one text); author, title, genre, country, years.
    - eighteenth_century_poetry: 3720 poems, each a text of its own, the stanzas separated by blank lines; author, title, tag.
    - one_stop_english: 186 newspaper articles in three versions, for elementary, intermediate and advanced learners; title (the same for the three versions), level.
    All of them have min_len and max_len. A dataset needs downloading by the command ents-mcp download <dataset>; the resource ents://datasets shows what is downloaded.

    The result has "dataset" - the dataset, "n_found" - how many texts were found, "query" - the link to all the texts found, "query_chars" - their length together in characters, with the blank lines between them, "max_text_length" - the server limit for a text, and "texts" - limit texts after the first offset, fewer if they take over about 40 thousand characters of the response: the link "path", the fields of the record of the dataset, the length "n_chars" in characters and, for a text longer than the limit, the number of parts "parts". The fields of a poem are the author with the years of birth and death, the title and, as the editor of the archive gave them, the tags, the rhyme scheme "rhyme" and the meter "meter" by the lines of a stanza or one for all the lines (- an unstressed syllable, + a stressed one, | between feet). The key "warnings" lists the hints if nothing was found (the authors, titles, countries and tags of the dataset), how many texts are left beyond the page, how to take the texts of a query longer than the limit and, for poems and drama, that the paragraphs of cohesion need blank_lines.
    """
    load_ents()
    check_downloaded(dataset)
    values = (author, title, genre, country, year_from, year_to, tag, level, min_len, max_len)
    filters = {key: value for key, value in zip(FILTERS, values, strict=True) if value is not None}
    found = find_records(dataset, filters)
    records = dataset_records(dataset)
    max_length = Settings.from_env().max_text_length
    texts = []
    for number in found[offset : offset + limit]:
        record = records[number]
        item: dict[str, Any] = {"path": record_link(dataset, number)}
        item |= {key: value for key, value in record.items() if key not in HIDDEN_FIELDS}
        if record["n_chars"] > max_length:
            item["parts"] = len(split_parts(record_text(dataset, number), max_length))
        texts.append(item)
    texts = within_budget(texts, RESPONSE_BUDGET)
    pairs = "&".join(
        f"{key}={str(value).translate(QUERY_ESCAPES)}" for key, value in filters.items()
    )
    query = f"{DATASET_SCHEME}{dataset}" + (f"?{pairs}" if pairs else "")
    lengths = joined_lengths(dataset, found) or [0]
    warnings = [] if found else empty_hints(dataset, filters)
    shown = offset + len(texts)
    if shown < len(found):
        warnings.append(
            f"Texts found: {len(found)}, shown {offset + 1}-{shown}; offset={shown} gives the "
            "next ones"
        )
    elif found and offset >= len(found):
        warnings.append(f"Texts found: {len(found)}, and offset={offset} skips them all")
    if lengths[-1] > max_length:
        warnings.append(
            f"The link query is over the limit of {max_length} characters: "
            f"{limit_advice(lengths, max_length)}"
        )
    if any(
        "meter" in records[number] or records[number].get("genre") in ("drama", "poems")
        for number in found
    ):
        warnings.append(VERSE_LINES)
    return {
        "dataset": dataset,
        "n_found": len(found),
        "query": query,
        "query_chars": lengths[-1],
        "max_text_length": max_length,
        "texts": texts,
        "warnings": warnings,
    }


def datasets_status() -> str:
    """
    Datasets of enTS: what is in them, their filters and whether they are downloaded

    Returns:
        str: Markdown text with the table of the datasets and the command that downloads them
    """
    load_ents()
    rows = ["| Dataset | What is in it | Filters of find_texts | State |", "|---|---|---|---|"]
    for name, (_, description) in DATASETS.items():
        state = "downloaded" if is_downloaded(name) else "not downloaded"
        rows.append(f"| {name} | {description} | {', '.join(dataset_filters(name))} | {state} |")
    return (
        "# Datasets of enTS\n\n"
        f"Directory of the datasets: {texts_dir()}\n\n"
        + "\n".join(rows)
        + "\n\nThe tool find_texts looks for texts; a link ents://datasets/<dataset>/<number> or "
        "a query ents://datasets/<dataset>?<filters> goes to path, reference_path, a_paths and "
        f"b_paths of the other tools. {dataset_download_hint('<dataset>', 'a dataset')}.\n"
    )
