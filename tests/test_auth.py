import pytest
from amp_playbooks_mcp.auth import Principal, principal_from_claims


def test_principal_from_full_claims():
    p = principal_from_claims({"sub": "user_1", "email": "a@b.com", "name": "Ada"})
    assert p == Principal(workos_id="user_1", email="a@b.com", name="Ada")


def test_principal_name_optional():
    p = principal_from_claims({"sub": "user_1", "email": "a@b.com"})
    assert p.name is None


def test_principal_requires_email():
    with pytest.raises(ValueError):
        principal_from_claims({"sub": "user_1"})
