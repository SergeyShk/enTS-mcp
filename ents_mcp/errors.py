from collections.abc import Iterator
from contextlib import contextmanager

from fastmcp.exceptions import ToolError

from .inputs import load_ents


@contextmanager
def ents_errors() -> Iterator[None]:
    """
    Translation of the exceptions of enTS into tool errors

    Description:
        The message of EntsError and its subclasses says what is wrong with the
        input, so the model gets it as a tool error and not as a server failure.
        enTS is loaded on entry (load_ents)

    Raises:
        ToolError: If enTS raises EntsError
    """
    load_ents()
    from ents import EntsError

    try:
        yield
    except EntsError as error:
        raise ToolError(str(error)) from error
