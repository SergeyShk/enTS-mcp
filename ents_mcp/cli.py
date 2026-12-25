import argparse
import sys
from collections.abc import Sequence
from importlib.metadata import version

from . import __version__
from .data import FREQ_DICT_TITLE, freq_dict
from .inputs import restrict_files
from .server import mcp
from .settings import Settings

INTERRUPTED = 130
HTTP_HOST = "127.0.0.1"
HTTP_PORT = 8000
MAX_PORT = 65535
DICTIONARIES = {"freq_dict": (FREQ_DICT_TITLE, freq_dict)}


def main(argv: Sequence[str] | None = None) -> None:
    """
    Running the server over stdio or HTTP or the command download

    Description:
        The settings are checked before the start: a wrong environment variable
        stops the command with its message. Over HTTP the server takes calls at
        http://<host>:<port>/mcp and reads files by path only from the directory
        ENTS_MCP_FILES_DIR; on loopback it rejects requests with foreign Host and
        Origin. Ctrl+C ends the command with the code 130 without a traceback

    Arguments:
        argv (list[str]): Command line arguments; None - sys.argv
    """
    parser = argparse.ArgumentParser(
        prog="ents-mcp",
        description="MCP server for enTS: statistics of English texts as tools for LLM "
        "agents. Without a command it runs the server, over stdio by default; the settings "
        "are given by the environment variables ENTS_MCP_*, the data directory by ENTS_DATA_DIR",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"ents-mcp {__version__}, ents {version('pyents')}",
        help="show the versions of ents-mcp and enTS and exit",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "http"),
        default="stdio",
        help="server transport: stdio (default) or http - Streamable HTTP at "
        "http://HOST:PORT/mcp; over HTTP files by path are read only from the directory "
        "ENTS_MCP_FILES_DIR",
    )
    parser.add_argument(
        "--host", default=HTTP_HOST, metavar="HOST", help=f"HTTP host (default {HTTP_HOST})"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=HTTP_PORT,
        metavar="PORT",
        help=f"HTTP port (default {HTTP_PORT})",
    )
    commands = parser.add_subparsers(dest="command", title="commands", metavar="COMMAND")
    download_parser = commands.add_parser(
        "download",
        help="download the dictionary of the group lexical and of the keywords",
        prog="ents-mcp download",
        description="Downloads the data of enTS to the data directory (ENTS_DATA_DIR if it is "
        "set, otherwise the user data directory). Without arguments - all the dictionaries: "
        "the frequency dictionary of Google Books Ngram freq_dict (0.9 MB, 3 MB on disk) for "
        "the group lexical and the tool keyness",
    )
    download_parser.add_argument(
        "data",
        nargs="*",
        metavar="DATA",
        help=f"dictionaries {', '.join(DICTIONARIES)}; all of them by default",
    )
    download_parser.add_argument(
        "--force", action="store_true", help="download again even if the data are downloaded"
    )
    args = parser.parse_args(argv)
    if not 1 <= args.port <= MAX_PORT:
        parser.error(f"argument --port: port {args.port} out of range 1-{MAX_PORT}")
    try:
        Settings.from_env()
    except ValueError as error:
        parser.error(str(error))
    try:
        if args.command == "download":
            for name in args.data:
                if name not in DICTIONARIES:
                    download_parser.error(
                        f"argument DATA: invalid choice: {name!r} (choose from "
                        f"{', '.join(DICTIONARIES)})"
                    )
            download(args.data, force=args.force)
        elif args.transport == "http":
            restrict_files()
            # On loopback the server checks Host and Origin: protection against DNS rebinding from a browser
            mcp.run(
                transport="http",
                host=args.host,
                port=args.port,
                show_banner=False,
                host_origin_protection="auto",
            )
        else:
            mcp.run(show_banner=False)
    except KeyboardInterrupt:
        sys.exit(INTERRUPTED)


def download(names: Sequence[str] = (), force: bool = False) -> None:
    """
    Downloading the dictionaries of the statistic groups

    Description:
        Without names all the dictionaries are downloaded. What is downloaded
        already is not downloaded again unless force is set. The downloads are
        independent: an error is printed with its cause, and the command ends with
        the code 1 after trying all of them

    Arguments:
        names (Sequence[str]): Dictionaries; empty - all of them
        force (bool): Download again even if the data are downloaded
    """
    from ents import EntsError

    print(f"Data directory: {Settings.from_env().data_dir}")
    failed = False
    for name in dict.fromkeys(names or DICTIONARIES):
        title, open_dictionary = DICTIONARIES[name]
        dictionary = open_dictionary()
        if dictionary.filepath and not force:
            print(f"{title}: already downloaded")
            continue
        print(f"{title}: downloading...", flush=True)
        try:
            dictionary.download(force=force)
        except (EntsError, OSError) as error:
            # The message of an enTS download often has the cause already: it is not printed twice
            reason = error.__cause__
            cause = f" ({reason})" if reason and str(reason) not in str(error) else ""
            print(f"{title}: cannot download - {error}{cause}", file=sys.stderr)
            failed = True
        else:
            print(f"{title}: downloaded")
    if failed:
        sys.exit(1)
