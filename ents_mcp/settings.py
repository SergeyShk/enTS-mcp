from collections.abc import Mapping
from dataclasses import dataclass
from os import environ as os_environ
from pathlib import Path
from typing import Self

from platformdirs import user_data_dir

ENV_PREFIX = "ENTS_MCP_"
DEFAULT_DATA_DIR = Path(user_data_dir("ents-mcp", appauthor=False))


@dataclass(frozen=True)
class Settings:
    """
    Server settings

    Description:
        A setting is read from the environment variable with its name in upper
        case and the prefix ENTS_MCP_ (ENTS_MCP_MAX_TEXT_LENGTH); without the
        variable the default value stays. The data directory is set by the enTS
        variable ENTS_DATA_DIR, without it it is the user data directory:
        ~/Library/Application Support/ents-mcp on macOS, ~/.local/share/ents-mcp
        on Linux, %LOCALAPPDATA%\\ents-mcp on Windows

    Attributes:
        max_text_length (int): Largest number of characters of a text a tool accepts
        data_dir (Path): Data directory; the dictionaries are in its subdirectory dicts
            and the datasets in texts, as in enTS
        files_dir (Path | None): Directory from which the tools read files by path;
            None - any file over stdio and none over HTTP
    """

    max_text_length: int = 500_000
    data_dir: Path = DEFAULT_DATA_DIR
    files_dir: Path | None = None

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Self:
        """
        Reading the settings from the environment

        Arguments:
            environ (Mapping[str, str]): Environment variables; None - os.environ

        Returns:
            Settings: Server settings

        Raises:
            ValueError: If a value is not a positive integer or a directory is
                given as a relative path

        Example:
            >>> settings = Settings.from_env({"ENTS_MCP_MAX_TEXT_LENGTH": "1000"})
            >>> settings.max_text_length, settings.data_dir.name
            (1000, 'ents-mcp')
        """
        environ = os_environ if environ is None else environ
        return cls(
            max_text_length=_positive_int(environ, "MAX_TEXT_LENGTH", cls.max_text_length),
            data_dir=_directory(environ, "ENTS_DATA_DIR") or DEFAULT_DATA_DIR,
            files_dir=_directory(environ, ENV_PREFIX + "FILES_DIR"),
        )


def _directory(environ: Mapping[str, str], variable: str) -> Path | None:
    """Directory from an environment variable; None if it is not set or empty"""
    raw = environ.get(variable)
    if not raw:
        return None
    directory = Path(raw).expanduser()
    # The client starts the server from its own working directory, which a relative path would point to
    if not directory.is_absolute():
        raise ValueError(f"{variable} must be an absolute path, got {raw!r}")
    return directory.resolve()


def _positive_int(environ: Mapping[str, str], name: str, default: int) -> int:
    """Positive integer value of a variable or the default if it is not set"""
    variable = ENV_PREFIX + name
    if variable not in environ:
        return default
    raw = environ[variable]
    try:
        value = int(raw)
    except ValueError:
        value = 0
    if value < 1:
        raise ValueError(f"{variable} must be a positive integer, got {raw!r}")
    return value
