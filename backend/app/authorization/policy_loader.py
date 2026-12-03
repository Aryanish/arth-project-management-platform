"""Builds `Policy` objects from the declarative YAML policy file.

The file is validated strictly: every action must be defined exactly once, every rule
must reference a registered condition that supports the policy's resource type, and
unknown keys are rejected. Any problem raises `PolicyConfigError` with the location of
the offending entry, so a bad file stops the application at startup instead of
silently weakening authorization.
"""

from pathlib import Path
from typing import Any

import yaml

from app.authorization.actions import Action
from app.authorization.conditions import CONDITIONS
from app.authorization.policy_engine import AllOf, AnyOf, Check, DenyKind, Policy, Rule

DEFAULT_POLICY_FILE = Path(__file__).with_name("policies.yaml")
SUPPORTED_VERSION = 1
RESOURCE_TYPES = ("project", "task")

_REQUIRED_POLICY_KEYS = {"resource", "rule", "description", "deny_message"}
_OPTIONAL_POLICY_KEYS = {"deny_kind"}
_COMBINATORS = {"all": AllOf, "any": AnyOf}


class PolicyConfigError(ValueError):
    pass


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys instead of keeping the last one."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise PolicyConfigError(
                    f"Duplicate key '{key}' (line {key_node.start_mark.line + 1})"
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_policy_file(path: str | Path = DEFAULT_POLICY_FILE) -> list[Policy]:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PolicyConfigError(f"Cannot read policy file '{path}': {exc}") from exc
    return parse_policies(text, source=str(path))


def parse_policies(text: str, source: str = "<string>") -> list[Policy]:
    try:
        return build_policies(yaml.load(text, Loader=_UniqueKeyLoader))
    except yaml.YAMLError as exc:
        raise PolicyConfigError(f"{source}: invalid YAML: {exc}") from exc
    except PolicyConfigError as exc:
        raise PolicyConfigError(f"{source}: {exc}") from exc


def build_policies(document: Any) -> list[Policy]:
    if not isinstance(document, dict):
        raise PolicyConfigError("the document must be a mapping with 'version' and 'policies'")
    _reject_unknown_keys(document, {"version", "policies"}, "document")

    version = document.get("version")
    if version != SUPPORTED_VERSION:
        raise PolicyConfigError(f"unsupported version {version!r}; expected {SUPPORTED_VERSION}")

    entries = document.get("policies")
    if not isinstance(entries, dict) or not entries:
        raise PolicyConfigError("'policies' must be a non-empty mapping of action to policy")

    valid_actions = {action.value: action for action in Action}
    policies = []
    for action_name, spec in entries.items():
        location = f"policies.{action_name}"
        if action_name not in valid_actions:
            raise PolicyConfigError(
                f"{location}: unknown action; expected one of {sorted(valid_actions)}"
            )
        policies.append(_build_policy(valid_actions[action_name], spec, location))

    missing = sorted(set(valid_actions) - set(entries))
    if missing:
        raise PolicyConfigError(f"no policy defined for actions: {', '.join(missing)}")
    return policies


def _build_policy(action: Action, spec: Any, location: str) -> Policy:
    if not isinstance(spec, dict):
        raise PolicyConfigError(f"{location}: a policy must be a mapping")
    _reject_unknown_keys(spec, _REQUIRED_POLICY_KEYS | _OPTIONAL_POLICY_KEYS, location)
    absent = sorted(_REQUIRED_POLICY_KEYS - set(spec))
    if absent:
        raise PolicyConfigError(f"{location}: missing required keys: {', '.join(absent)}")

    resource_type = spec["resource"]
    if resource_type not in RESOURCE_TYPES:
        raise PolicyConfigError(
            f"{location}.resource: must be one of {list(RESOURCE_TYPES)}, got {resource_type!r}"
        )

    deny_kind_value = spec.get("deny_kind", DenyKind.FORBIDDEN.value)
    try:
        deny_kind = DenyKind(deny_kind_value)
    except ValueError as exc:
        raise PolicyConfigError(
            f"{location}.deny_kind: must be one of {[k.value for k in DenyKind]}, "
            f"got {deny_kind_value!r}"
        ) from exc

    return Policy(
        action=action,
        resource_type=resource_type,
        rule=_build_rule(spec["rule"], resource_type, f"{location}.rule"),
        description=_non_empty_text(spec["description"], f"{location}.description"),
        deny_message=_non_empty_text(spec["deny_message"], f"{location}.deny_message"),
        deny_kind=deny_kind,
    )


def _build_rule(node: Any, resource_type: str, location: str) -> Rule:
    if isinstance(node, str):
        condition = CONDITIONS.get(node)
        if condition is None:
            raise PolicyConfigError(
                f"{location}: unknown condition '{node}'; available: {sorted(CONDITIONS)}"
            )
        if resource_type not in condition.resource_types:
            raise PolicyConfigError(
                f"{location}: condition '{node}' cannot be evaluated on a "
                f"{resource_type} resource"
            )
        return Check(condition)

    if isinstance(node, dict) and len(node) == 1:
        ((operator, children),) = node.items()
        combinator = _COMBINATORS.get(operator)
        if combinator is not None:
            if not isinstance(children, list) or not children:
                raise PolicyConfigError(f"{location}.{operator}: must be a non-empty list")
            return combinator(
                tuple(
                    _build_rule(child, resource_type, f"{location}.{operator}[{index}]")
                    for index, child in enumerate(children)
                )
            )

    raise PolicyConfigError(
        f"{location}: a rule must be a condition name or a mapping with exactly one "
        f"key 'all' or 'any'"
    )


def _non_empty_text(value: Any, location: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PolicyConfigError(f"{location}: must be a non-empty string")
    return value.strip()


def _reject_unknown_keys(mapping: dict, allowed: set[str], location: str) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        raise PolicyConfigError(f"{location}: unknown keys: {', '.join(map(str, unknown))}")
