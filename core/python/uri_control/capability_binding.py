"""Capability binding contract separating declaration, grant, read, and execute (CO-01).

Registering a capability declaration never grants execution authority. Read and
execute permissions are evaluated separately against explicit policy and a real
callable handler; missing bindings always return ``no-fit``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

BINDING_SCHEMA = "tellmesh.uricontrol.capability-binding/v1"
VALID_MODES: frozenset[str] = frozenset({"read", "execute"})


@dataclass(frozen=True)
class CapabilityBinding:
    uri: str
    handler: Callable[[Mapping[str, Any]], Any] | None
    supports_read: bool = True
    supports_execute: bool = False
    policy_version: str = "v1"


class CapabilityBindingRegistry:
    """Separates declaration registration from policy-gated read/execute dispatch."""

    def __init__(self) -> None:
        self._declarations: dict[str, CapabilityBinding] = {}

    def register_declaration(self, binding: CapabilityBinding) -> dict[str, Any]:
        """Register metadata only. Declaration never implies an execution grant."""
        if not isinstance(binding.uri, str) or not binding.uri.strip():
            raise ValueError("binding.uri must be a non-empty string")
        uri = binding.uri.strip()
        self._declarations[uri] = binding
        return {
            "schema": BINDING_SCHEMA,
            "uri": uri,
            "registered": True,
            "grants_authority": False,
            "has_handler": callable(binding.handler),
        }

    def invoke(
        self,
        uri: str,
        *,
        mode: str,
        payload: Mapping[str, Any],
        grants: Mapping[str, frozenset[str] | set[str]],
        policy_allowed: bool,
    ) -> dict[str, Any]:
        if mode not in VALID_MODES:
            raise ValueError(f"mode must be one of {sorted(VALID_MODES)}, got {mode!r}")

        binding = self._declarations.get(uri)
        if binding is None or not callable(binding.handler):
            return {
                "schema": BINDING_SCHEMA,
                "status": "no-fit",
                "uri": uri,
                "mode": mode,
                "executed": False,
                "reason": "missing_binding_or_handler",
            }

        if mode == "read" and not binding.supports_read:
            return {"schema": BINDING_SCHEMA, "status": "denied", "uri": uri, "mode": mode, "executed": False, "reason": "read_unsupported"}
        if mode == "execute" and not binding.supports_execute:
            return {"schema": BINDING_SCHEMA, "status": "denied", "uri": uri, "mode": mode, "executed": False, "reason": "execute_unsupported"}

        allowed_modes = grants.get(uri) or frozenset()
        if mode not in allowed_modes:
            return {
                "schema": BINDING_SCHEMA,
                "status": "denied",
                "uri": uri,
                "mode": mode,
                "executed": False,
                "reason": "missing_explicit_grant",
            }
        if not policy_allowed:
            return {
                "schema": BINDING_SCHEMA,
                "status": "denied",
                "uri": uri,
                "mode": mode,
                "executed": False,
                "reason": "policy_rejected",
            }

        result = binding.handler({"mode": mode, **dict(payload)})
        return {
            "schema": BINDING_SCHEMA,
            "status": "ok",
            "uri": uri,
            "mode": mode,
            "executed": True,
            "result": result,
        }
