from dataclasses import replace

import pytest

from ndx_sentinel.policy import authorize, classify
from ndx_sentinel.targets import Target


@pytest.mark.parametrize("environment", ["development", "lab", "production"])
@pytest.mark.parametrize("consequence", ["C0", "C1", "C2", "C3"])
def test_consequence_environment_matrix(environment, consequence):
    target = Target("example", environment=environment)
    expected = "allow" if consequence in {"C0", "C1"} else "approval_required"
    assert authorize(target, consequence, "store.create", "agent.quotes") == expected


@pytest.mark.parametrize("consequence", ["C0", "C1", "C2", "C3"])
def test_personal_owned_scope(consequence):
    target = Target("personal", personal=True, isolation_verified=True)
    assert authorize(target, consequence, "store.create", "agent.quotes") == (
        "approval_required" if consequence == "C3" else "allow"
    )


def test_lab_grant_does_not_authorize_production_or_c3():
    target = Target("lab", environment="lab", grants=("store.create",))
    assert authorize(target, "C2", "store.create", "agent.quotes") == "allow"
    assert authorize(target, "C3", "store.create", "agent.quotes") == "approval_required"
    assert (
        authorize(replace(target, environment="production"), "C2", "store.create", "agent.quotes")
        == "approval_required"
    )


def test_unowned_and_unisolated_are_blocked():
    target = Target("personal", personal=True)
    assert authorize(target, "C2", "kit.scaffold", "agent.quotes") == "approval_required"
    assert authorize(target, "C2", "kit.scaffold", "other.quotes") == "denied"


@pytest.mark.parametrize(
    "tool,args",
    [
        ("store", {"action": "drop"}),
        ("source", {"action": "write"}),
        ("flow", {"action": "run"}),
        ("trigger", {"action": "activate"}),
        ("trigger", {"action": "enable"}),
        ("trigger", {"action": "create", "kind": "webhook"}),
    ],
)
def test_effective_c3(tool, args):
    assert classify(tool, args) == "C3"


def test_confined_flow_c2():
    assert classify("flow", {"action": "run"}, verified_flow=True) == "C2"
