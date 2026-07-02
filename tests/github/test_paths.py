import pytest
from amp_playbooks_mcp.github.paths import resolve_playbook_path, PathSafetyError


def test_valid_nested_path():
    assert resolve_playbook_path("outbound-sales", "templates/cold.md") \
        == "outbound-sales/templates/cold.md"


def test_root_file():
    assert resolve_playbook_path("outbound-sales", "SKILL.md") \
        == "outbound-sales/SKILL.md"


@pytest.mark.parametrize("bad", [
    "../other-playbook/SKILL.md",
    "../../secrets.md",
    "/etc/passwd",
    "templates/../../escape.md",
    "./../sibling.md",
])
def test_escapes_are_rejected(bad):
    with pytest.raises(PathSafetyError):
        resolve_playbook_path("outbound-sales", bad)


def test_empty_request_rejected():
    with pytest.raises(PathSafetyError):
        resolve_playbook_path("outbound-sales", "")
