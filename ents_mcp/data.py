from pathlib import Path
from typing import TYPE_CHECKING

from .settings import DEFAULT_DATA_DIR, Settings

if TYPE_CHECKING:
    from ents.datasets import FreqDict

FREQ_DICT_TITLE = "The frequency dictionary of Google Books Ngram"


def dicts_dir() -> Path:
    """Directory of the dictionaries: the subdirectory dicts of the data directory, as in enTS"""
    return Settings.from_env().data_dir / "dicts"


def freq_dict() -> "FreqDict":
    """Frequency dictionary of enTS from the directory of the dictionaries of the server"""
    from ents.datasets import FreqDict

    return FreqDict(data_dir=dicts_dir())


def download_hint(what: str, target: str = "") -> str:
    """
    Sentence with the command that downloads data to the data directory of the server

    Description:
        A data directory set by the variable ENTS_DATA_DIR is named with the
        variable: the command run in a terminal without it downloads to the
        default directory, where the server does not look

    Arguments:
        what (str): What is downloaded: «it», «the dictionaries», «a dataset»
        target (str): Arguments of the command: a dataset, --force; empty - the dictionaries

    Returns:
        str: Sentence without the final period
    """
    command = f"ents-mcp download {target}".rstrip()
    data_dir = Settings.from_env().data_dir
    hint = (
        f"The command {command} (uvx {command} when the server runs through uvx) downloads "
        f"{what} to the directory {data_dir}"
    )
    if data_dir != DEFAULT_DATA_DIR:
        hint += (
            f"; run it with the variable ENTS_DATA_DIR={data_dir}, as the server runs, "
            f"otherwise it downloads to {DEFAULT_DATA_DIR}"
        )
    return hint


def missing_warning(title: str, consequence: str) -> str:
    """
    Warning about a dictionary that is not downloaded

    Arguments:
        title (str): Name of the dictionary
        consequence (str): What is not computed without it

    Returns:
        str: Warning with the command that downloads the dictionary

    Example:
        >>> missing_warning("The dictionary", "the metrics are not computed")[:64]
        'The dictionary is not downloaded: the metrics are not computed. '
    """
    return f"{title} is not downloaded: {consequence}. {download_hint('it')}"


def damaged_warning(title: str, consequence: str) -> str:
    """
    Warning about a dictionary that is downloaded but cannot be read

    Arguments:
        title (str): Name of the dictionary
        consequence (str): What is not computed

    Returns:
        str: Warning with the command that downloads the dictionary again

    Example:
        >>> damaged_warning("The dictionary", "the metrics are not computed")[:57]
        'The dictionary is damaged: the metrics are not computed. '
    """
    return f"{title} is damaged: {consequence}. {download_hint('it again', '--force')}"


def freq_dict_damaged(dictionary: "FreqDict") -> bool:
    """
    Whether the downloaded file of the frequency dictionary cannot be read

    Arguments:
        dictionary (FreqDict): Frequency dictionary

    Returns:
        bool: True - the file is in place but damaged; False - it is read or not downloaded
    """
    from ents.exceptions import DatasetNotFoundError

    try:
        _ = dictionary.min_ipm
    except DatasetNotFoundError:
        return False
    # A truncated file: without rows, without fields in a row or with a frequency that is not a number
    except (ValueError, StopIteration):
        return True
    return False
