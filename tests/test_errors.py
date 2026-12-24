import pytest
from ents import BasicStats, SourceError
from fastmcp.exceptions import ToolError

from ents_mcp.errors import ents_errors


def test_ents_errors():
    with (
        pytest.raises(ToolError, match=r"^The data source has no words$") as info,
        ents_errors(),
    ):
        BasicStats("")
    assert isinstance(info.value.__cause__, SourceError)


def test_other_errors_pass():
    with pytest.raises(ZeroDivisionError), ents_errors():
        _ = 1 / 0
