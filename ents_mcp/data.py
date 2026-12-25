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


def missing_warning(title: str, consequence: str) -> str:
    """
    Warning about a dictionary that is not downloaded

    Description:
        The warning names the command that downloads the dictionary. A data
        directory set by the variable ENTS_DATA_DIR is named with the variable:
        the command run in a terminal without it downloads to the default
        directory, where the server does not look

    Arguments:
        title (str): Name of the dictionary
        consequence (str): What is not computed without it

    Returns:
        str: Warning without the final period

    Example:
        >>> missing_warning("The dictionary", "the metrics are not computed")[:64]
        'The dictionary is not downloaded: the metrics are not computed. '
    """
    data_dir = Settings.from_env().data_dir
    warning = (
        f"{title} is not downloaded: {consequence}. The command ents-mcp download (uvx "
        "ents-mcp download when the server runs through uvx) downloads it to the directory "
        f"{data_dir}"
    )
    if data_dir != DEFAULT_DATA_DIR:
        warning += (
            f"; run it with the variable ENTS_DATA_DIR={data_dir}, as the server runs, "
            f"otherwise it downloads to {DEFAULT_DATA_DIR}"
        )
    return warning
