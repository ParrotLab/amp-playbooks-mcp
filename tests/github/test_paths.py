import pytest
from amp_playbooks_mcp.github.paths import resolve_playbook_path, PathSafetyError


def test_valid_nested_path():
    assert resolve_playbook_path("outbound-sales", "templates/cold.md") \
        == "outbound-sales/templates/cold.md"


def test_root_file():
    assert resolve_playbook_path("outbound-sales", "SKILL.md") \
        == "outbound-sales/SKILL.md"


@pytest.mark.parametrize("bad", [
    "../other-playbook/SKILL.md",     # sibling playbook folder
    "../../secrets.md",               # up two levels
    "/etc/passwd",                    # absolute path
    "templates/../../escape.md",      # traversal after a valid segment
    "./../sibling.md",                # leading ./ then ..
    "references/../../.github/workflows/deploy.yml",  # reach repo internals
    "a/b/c/../../../../root.md",      # deep nested traversal to repo root
    "..",                             # bare parent
    "templates/..",                   # parent via subdir
])
def test_escapes_are_rejected(bad):
    with pytest.raises(PathSafetyError):
        resolve_playbook_path("outbound-sales", bad)


def test_deeply_nested_valid_path_allowed():
    assert resolve_playbook_path("outbound-sales", "references/deep/notes.md") \
        == "outbound-sales/references/deep/notes.md"


def test_empty_request_rejected():
    with pytest.raises(PathSafetyError):
        resolve_playbook_path("outbound-sales", "")
