"""Tests for CO-01 capability binding contract."""

import pytest

from uri_control.capability_binding import CapabilityBinding, CapabilityBindingRegistry


def test_declaration_never_grants_and_read_is_separate_from_execute():
    reg = CapabilityBindingRegistry()
    receipt = reg.register_declaration(
        CapabilityBinding(
            uri="uri://reactor/valve-1",
            handler=lambda req: {"mode": req["mode"], "value": 42},
            supports_read=True,
            supports_execute=True,
        )
    )
    assert receipt["registered"] is True
    assert receipt["grants_authority"] is False

    # No grant -> denied
    no_grant = reg.invoke("uri://reactor/valve-1", mode="read", payload={}, grants={}, policy_allowed=True)
    assert no_grant["status"] == "denied" and no_grant["executed"] is False

    # Read grant does NOT allow execute
    grants = {"uri://reactor/valve-1": {"read"}}
    ok_read = reg.invoke("uri://reactor/valve-1", mode="read", payload={}, grants=grants, policy_allowed=True)
    assert ok_read["status"] == "ok" and ok_read["executed"] is True
    denied_exec = reg.invoke("uri://reactor/valve-1", mode="execute", payload={}, grants=grants, policy_allowed=True)
    assert denied_exec["status"] == "denied" and denied_exec["reason"] == "missing_explicit_grant"

    # Policy rejection blocks even with execute grant
    grants_exec = {"uri://reactor/valve-1": {"read", "execute"}}
    blocked = reg.invoke("uri://reactor/valve-1", mode="execute", payload={}, grants=grants_exec, policy_allowed=False)
    assert blocked["status"] == "denied" and blocked["reason"] == "policy_rejected"


def test_missing_binding_or_handler_returns_no_fit():
    reg = CapabilityBindingRegistry()
    assert reg.invoke("uri://missing/cap", mode="read", payload={}, grants={}, policy_allowed=True)["status"] == "no-fit"
    reg.register_declaration(CapabilityBinding(uri="uri://stub/only", handler=None, supports_read=True))
    res = reg.invoke("uri://stub/only", mode="read", payload={}, grants={"uri://stub/only": {"read"}}, policy_allowed=True)
    assert res["status"] == "no-fit" and res["executed"] is False
    with pytest.raises(ValueError):
        reg.invoke("uri://stub/only", mode="write", payload={}, grants={}, policy_allowed=True)
