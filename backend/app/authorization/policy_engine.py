"""Central authorization entry point: `authorize(user, action, resource)`.

A policy is a rule tree of named conditions combined with `AllOf` / `AnyOf`. The engine
looks up the policy registered for the requested action, evaluates it against the
subject and the resource snapshot, and returns a `Decision`. `enforce()` turns a deny
decision into the matching application error (403 for forbidden, 422 for a policy
requirement that the resource itself does not yet satisfy).

Routers and services never compare owner IDs or membership themselves; they only call
`enforce(...)`. Unknown actions are denied by default.
"""

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.authorization.actions import Action
from app.authorization.authorization_errors import AuthorizationError, PolicyValidationError
from app.authorization.conditions import Condition, get_condition
from app.authorization.resources import Resource, Subject

logger = logging.getLogger("app.authorization")


class DenyKind(str, Enum):
    FORBIDDEN = "forbidden"
    VALIDATION = "validation"


@dataclass(frozen=True)
class Check:
    condition: Condition

    def evaluate(self, subject: Subject, resource: Resource) -> list[dict[str, Any]]:
        if self.condition.check(subject, resource):
            return []
        failure: dict[str, Any] = {
            "condition": self.condition.name,
            "message": self.condition.failure_message,
        }
        if self.condition.details is not None:
            failure.update(self.condition.details(subject, resource))
        return [failure]


@dataclass(frozen=True)
class AllOf:
    rules: tuple["Rule", ...]

    def evaluate(self, subject: Subject, resource: Resource) -> list[dict[str, Any]]:
        failures: list[dict[str, Any]] = []
        for rule in self.rules:
            failures.extend(rule.evaluate(subject, resource))
        return failures


@dataclass(frozen=True)
class AnyOf:
    rules: tuple["Rule", ...]

    def evaluate(self, subject: Subject, resource: Resource) -> list[dict[str, Any]]:
        failures: list[dict[str, Any]] = []
        for rule in self.rules:
            rule_failures = rule.evaluate(subject, resource)
            if not rule_failures:
                return []
            failures.extend(rule_failures)
        return failures


Rule = Check | AllOf | AnyOf


def check(name: str) -> Check:
    return Check(get_condition(name))


def all_of(*rules: Rule | str) -> AllOf:
    return AllOf(tuple(check(r) if isinstance(r, str) else r for r in rules))


def any_of(*rules: Rule | str) -> AnyOf:
    return AnyOf(tuple(check(r) if isinstance(r, str) else r for r in rules))


@dataclass(frozen=True)
class Policy:
    action: Action
    resource_type: str
    rule: Rule
    description: str
    deny_message: str
    deny_kind: DenyKind = DenyKind.FORBIDDEN


@dataclass(frozen=True)
class Decision:
    allowed: bool
    action: Action
    reason: str
    deny_kind: DenyKind | None = None
    failures: list[dict[str, Any]] = field(default_factory=list)


class PolicyEngine:
    def __init__(self, policies: Iterable[Policy] = ()) -> None:
        self._policies: dict[Action, Policy] = {}
        for policy in policies:
            self.register(policy)

    def register(self, policy: Policy) -> None:
        if policy.action in self._policies:
            raise ValueError(f"A policy is already registered for '{policy.action.value}'")
        self._policies[policy.action] = policy

    def replace_policies(self, policies: Iterable[Policy]) -> None:
        self._policies = {}
        for policy in policies:
            self.register(policy)

    @property
    def policies(self) -> dict[Action, Policy]:
        return dict(self._policies)

    def authorize(self, subject: Subject, action: Action, resource: Resource) -> Decision:
        policy = self._policies.get(action)
        if policy is None:
            logger.warning("No policy registered for action %s; denying", action)
            return Decision(False, action, "No policy allows this action", DenyKind.FORBIDDEN)

        if policy.resource_type != resource.resource_type:
            raise TypeError(
                f"Policy '{action.value}' expects a {policy.resource_type} resource, "
                f"got {resource.resource_type}"
            )

        failures = policy.rule.evaluate(subject, resource)
        if not failures:
            return Decision(True, action, policy.description)

        logger.info(
            "PBAC deny: user=%s action=%s resource=%s:%s failed=%s",
            subject.id,
            action.value,
            resource.resource_type,
            resource.id,
            [f["condition"] for f in failures],
        )
        return Decision(False, action, policy.deny_message, policy.deny_kind, failures)

    def enforce(self, subject: Subject, action: Action, resource: Resource) -> Decision:
        decision = self.authorize(subject, action, resource)
        if decision.allowed:
            return decision
        if decision.deny_kind == DenyKind.VALIDATION:
            raise PolicyValidationError(decision.reason, errors=decision.failures)
        raise AuthorizationError(decision.reason, errors=_public_failures(decision.failures))


def _public_failures(failures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"condition": f["condition"], "message": f["message"]} for f in failures]


def _build_default_engine() -> PolicyEngine:
    from app.authorization.policy_loader import DEFAULT_POLICY_FILE, load_policy_file
    from app.core.config import settings

    return PolicyEngine(load_policy_file(settings.PBAC_POLICY_FILE or DEFAULT_POLICY_FILE))


policy_engine = _build_default_engine()


def authorize(subject: Subject, action: Action, resource: Resource) -> Decision:
    return policy_engine.authorize(subject, action, resource)


def enforce(subject: Subject, action: Action, resource: Resource) -> Decision:
    return policy_engine.enforce(subject, action, resource)
