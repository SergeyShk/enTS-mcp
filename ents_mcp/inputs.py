import importlib
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

from fastmcp.exceptions import ToolError

from .settings import Settings

UTF8_MAX_BYTES = 4
TEXT = "Text in English; path can be given instead"
PATH = (
    "Absolute path to a UTF-8 text file on the machine where the server runs, or a link "
    "ents://datasets/... from find_texts, instead of text: a long text need not be sent in the "
    "argument"
)
DATASET_SCHEME = "ents://datasets/"
FILE_SCHEME = "file://"
PAGE_SCHEMES = ("http://", "https://")
# One line from the root or the home directory to an extension
FILE_PATH = re.compile(r"(?:~?/|file://|[A-Za-z]:[\\/])\S.*\.\w{2,5}")
# The files of a text with markup that are read as UTF-8
MARKUP_FILES = {
    "an RTF": re.compile(r"\s*\{\\rtf"),
    "an HTML": re.compile(r"\s*(?:<\?xml[^>]*>\s*)?<(?:!doctype\s+html|html)\b", re.IGNORECASE),
    "an FB2": re.compile(r"\s*(?:<\?xml[^>]*>\s*)?<FictionBook\b"),
}
LINK_PARAMETERS = {"Reference": "reference_path", "Corpus A": "a_paths", "Corpus B": "b_paths"}


@dataclass(frozen=True)
class Source:
    """
    Text of a tool with its place in a dataset

    Attributes:
        text (str): Text
        link (str | None): Link ents://datasets/... to the record; None - a text not from a dataset
        title (str | None): Title of the record of the dataset
    """

    text: str
    link: str | None = None
    title: str | None = None


ENTS_MODULES = (
    "anyts.constants",
    "ents",
    "ents.constants",
    "ents.exceptions",
    "ents.extractors",
    "ents.utils",
)
VISUALIZER_MODULES = (
    "matplotlib.backends.backend_agg",
    "matplotlib.figure",
    "matplotlib.pyplot",
    "mpl_toolkits.axes_grid1",
    "anyts.visualizers.sentences",
    "ents.corpus",
    "ents.corpus.dispersion",
    "ents.visualizers",
    "ents.visualizers.corpus",
    "ents.visualizers.fingerprinting",
    "ents.visualizers.sentences",
    "ents.visualizers.verse",
    "ents.visualizers.vocabulary",
    "ents.visualizers.zipf",
)

_import_lock = threading.Lock()
_imported: set[tuple[str, ...]] = set()
_files_restricted = False


def load_ents() -> None:
    """
    Importing enTS and anyTS once per process, under a lock

    Description:
        The tools run in a thread pool, and a simultaneous first import of enTS
        from several threads breaks; the modules the server imports inside
        functions are loaded here, and later imports take them from sys.modules
    """
    load_modules(ENTS_MODULES)


def load_modules(modules: tuple[str, ...]) -> None:
    """Importing a set of modules once per process, under the import lock"""
    with _import_lock:
        if modules not in _imported:
            for module in modules:
                importlib.import_module(module)
            _imported.add(modules)


def load_corpus(module: str) -> None:
    """
    Importing enTS and one corpus module of enTS once per process, under the same lock

    Description:
        Every corpus tool loads only its own module: kwic, collocations and
        dispersion need numpy, keyness - scipy.stats, compare - pandas and
        scipy, whose first import on a fresh installation takes seconds

    Arguments:
        module (str): Module of ents.corpus: kwic, collocations, dispersion, keyness, compare
    """
    load_modules(ENTS_MODULES)
    modules: tuple[str, ...] = ("ents.corpus", f"ents.corpus.{module}")
    if module == "compare":
        # The rhythm of the sentences, which compare_corpora takes from a lazy module of anyTS
        modules += ("anyts.visualizers.sentences",)
    load_modules(modules)


def load_visualizers() -> None:
    """Importing enTS and the visualizers of enTS once per process, under the same lock"""
    load_modules(ENTS_MODULES)
    load_modules(VISUALIZER_MODULES)


def normalize(text: str) -> str:
    """
    Text with the line breaks «\\n»

    Arguments:
        text (str): Text

    Returns:
        str: Text where «\\r\\n» and «\\r» are replaced with «\\n»

    Example:
        >>> normalize("One\\r\\ntwo\\rthree")
        'One\\ntwo\\nthree'
    """
    return text.replace("\r\n", "\n").replace("\r", "\n")


def check_length(length: int, label: str) -> None:
    """
    Checking that a text or a corpus is not longer than the server limit

    Arguments:
        length (int): Number of characters
        label (str): What is checked: «Text», «Reference», «Corpus A»

    Raises:
        ToolError: If there are more characters than Settings.max_text_length
    """
    limit = Settings.from_env().max_text_length
    if length > limit:
        raise ToolError(
            f"{label} is longer than the server limit (characters: {length}, limit: {limit}): "
            "pass a shorter text or a part of it; the limit is set by the variable "
            "ENTS_MCP_MAX_TEXT_LENGTH"
        )


def is_link(text: str) -> bool:
    """
    Whether a text is a link to a dataset: one line, since the filters of a query link keep their spaces

    Arguments:
        text (str): Text

    Returns:
        bool: True for a link ents://datasets/...

    Example:
        >>> is_link(" ents://datasets/english_literature?author=Jane Austen\\n")
        True
        >>> is_link("ents://datasets/one_stop_english/12\\nWhen you see the word")
        False
    """
    link = text.strip()
    return link.startswith(DATASET_SCHEME) and "\n" not in link


def prepare_text(text: str, label: str = "Text", check: bool = True) -> str:
    """
    Checking and normalizing a text passed to a tool

    Arguments:
        text (str): Text
        label (str): What text it is, for the error messages
        check (bool): Check the length limit; False - the limit is checked for the whole corpus

    Returns:
        str: Normalized text (normalize)

    Raises:
        ToolError: If the text is a link to a dataset or a path to a file, has lone UTF-16
            surrogates or is longer than the limit
    """
    if is_link(text):
        raise ToolError(
            f"{label}: {text.strip()} is a link to a dataset, not a text: pass it in "
            f"{LINK_PARAMETERS.get(label, 'path')}"
        )
    if FILE_PATH.fullmatch(text.strip()):
        raise ToolError(
            f"{label}: {text.strip()} is a path to a file, not a text: pass it in "
            f"{LINK_PARAMETERS.get(label, 'path')}"
        )
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise ToolError(
            f"{label} is damaged: it has lone UTF-16 surrogate characters - this happens "
            "when a string is cut in the middle of an emoji; pass the text again"
        ) from None
    if check:
        check_length(len(text), label)
    return normalize(text)


def restrict_files() -> None:
    """
    Reading files by path only from the directory ENTS_MCP_FILES_DIR

    Description:
        Called before running over HTTP: the calls come from the network, not
        from the user of the machine, and without the restriction a client could
        read any file the server can (kwic returns the text as it is)
    """
    global _files_restricted
    _files_restricted = True


def local_path(path: str) -> Path:
    """
    Path to a file from an argument of a tool

    Arguments:
        path (str): Path, «~» allowed, or a URI file://

    Returns:
        Path: Path with «~» expanded

    Example:
        >>> local_path("file:///data/new%20letter.txt").as_posix()
        '/data/new letter.txt'
    """
    if path.startswith(FILE_SCHEME):
        return Path(url2pathname(urlsplit(path).path))
    return Path(path).expanduser()


def read_file(path: str, label: str = "Text") -> str:
    """
    Reading a text from a file on the server machine

    Description:
        A link ents://datasets/... is a text of an enTS dataset (dataset_text).
        If the directory ENTS_MCP_FILES_DIR is set, the file must be in it,
        symbolic links resolved as well; without the directory no files are
        read over HTTP (restrict_files)

    Arguments:
        path (str): Absolute path to a UTF-8 text file, «~» and file:// allowed, or a link to a dataset
        label (str): What text it is, for the error messages

    Returns:
        str: Content of the file

    Raises:
        ToolError: If the path is relative or an address of a page, the file is outside the
            allowed directory, cannot be read, is longer than the limit, is empty or is not
            plain text in UTF-8
    """
    if path.startswith(DATASET_SCHEME):
        from .datasets import dataset_text

        return dataset_text(path, label)
    if path.lower().startswith(PAGE_SCHEMES):
        raise ToolError(
            f"{label}: {path} is an address of a page, and the server reads only files of its "
            "machine: pass the text of the page as an argument"
        )
    settings = Settings.from_env()
    if settings.files_dir is None and _files_restricted:
        raise ToolError(
            f"{label}: the server runs over HTTP and reads files only from the directory "
            "ENTS_MCP_FILES_DIR, which is not set; pass the text as an argument"
        )
    file = local_path(path)
    if not file.is_absolute():
        raise ToolError(f"{label}: the path {path} is relative, an absolute path is needed")
    if settings.files_dir is not None:
        file = file.resolve()
        if not file.is_relative_to(settings.files_dir):
            raise ToolError(
                f"{label}: the file {path} is outside the directory {settings.files_dir} "
                "the server reads files from (ENTS_MCP_FILES_DIR)"
            )
    limit = settings.max_text_length
    try:
        size = file.stat().st_size
        if size > limit * UTF8_MAX_BYTES:
            raise ToolError(
                f"{label}: the file {path} is larger than the server limit ({size} bytes "
                f"with a limit of {limit} characters); the limit is set by the variable "
                "ENTS_MCP_MAX_TEXT_LENGTH"
            )
        content = file.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ToolError(
            f"{label}: the file {path} is not a UTF-8 text file (a Word or PDF document, or "
            "another encoding such as Windows-1252): save it as plain text in UTF-8 or pass "
            "the text as an argument"
        ) from None
    except OSError as error:
        raise ToolError(f"{label}: cannot read the file {path} - {error.strerror}") from None
    for kind, start in MARKUP_FILES.items():
        if start.match(content):
            raise ToolError(
                f"{label}: the file {path} is {kind} document, and its markup would be counted as "
                "words: save it as plain text in UTF-8 or pass the text as an argument"
            )
    if not content.strip():
        raise ToolError(f"{label}: the file {path} is empty")
    return content


def read_texts(path: str, label: str = "Text") -> list[str]:
    """
    Texts of a corpus by one path: a query link to a dataset gives all its texts

    Arguments:
        path (str): Path to a file or a link ents://datasets/...
        label (str): What texts they are, for the error messages

    Returns:
        list[str]: Texts in their order

    Raises:
        ToolError: If the file or the link cannot be read (read_file, dataset_texts)
    """
    if path.startswith(DATASET_SCHEME):
        from .datasets import dataset_texts

        return dataset_texts(path, label)
    return [read_file(path, label)]


def read_sources(text: str, path: str | None, label: str = "Text") -> list[Source]:
    """
    Texts of a tool one by one: a query link to a dataset gives its texts with their links
    and titles, a text and a file - one text

    Arguments:
        text (str): Text from the argument
        path (str): Path to a file, a link ents://datasets/... or None
        label (str): What text it is, for the error messages

    Returns:
        list[Source]: Normalized texts (prepare_text)

    Raises:
        ToolError: If the text does not pass the checks of read_source and dataset_sources
    """
    if path and path.startswith(DATASET_SCHEME) and not text:
        from .datasets import dataset_sources

        return [
            Source(prepare_text(source.text, label, check=False), source.link, source.title)
            for source in dataset_sources(path, label)
        ]
    return [Source(read_source(text, path, label))]


def read_source(text: str, path: str | None, label: str = "Text") -> str:
    """
    Text of a tool: from the argument text or from the file path, checked and normalized

    Arguments:
        text (str): Text from the argument
        path (str): Path to a file with the text or None
        label (str): What text it is, for the error messages

    Returns:
        str: Normalized text (prepare_text)

    Raises:
        ToolError: If both the text and the file are given, or neither, or the
            text does not pass the checks of prepare_text and read_file
    """
    if path and text:
        raise ToolError(f"{label}: give either the text or the path to a file, not both")
    if path:
        text = read_file(path, label)
    elif not text:
        raise ToolError(f"{label} is not given: pass a text or a path to a file")
    return prepare_text(text, label)
