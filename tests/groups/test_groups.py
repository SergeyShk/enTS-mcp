from typing import get_args

from ents_mcp.groups import DEFAULT_GROUPS, GROUPS, Group


def test_groups():
    assert DEFAULT_GROUPS == ("basic", "readability")
    assert set(DEFAULT_GROUPS) <= set(GROUPS)
    assert list(GROUPS) == list(get_args(Group))
