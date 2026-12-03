"""Tests for the YAML policy loader: the shipped file and the validation rules."""

import uuid
from dataclasses import dataclass

import pytest
import yaml

from app.authorization.actions import Action
from app.authorization.policy_engine import AllOf, AnyOf, Check, DenyKind, PolicyEngine
from app.authorization.policy_loader import (
    DEFAULT_POLICY_FILE,
    PolicyConfigError,
    build_policies,
    load_policy_file,
    parse_policies,
)
from app.authorization.resources import ProjectResource


@dataclass(frozen=True)
class FakeUser:
    id: uuid.UUID


def shipped_document() -> dict:
    return yaml.safe_load(DEFAULT_POLICY_FILE.read_text())


def build_with(action: str, **changes) -> list:
    document = shipped_document()
    document["policies"][action].update(changes)
    return build_policies(document)


def test_shipped_file_defines_every_action_once():
    policies = load_policy_file()
    assert sorted(p.action.value for p in policies) == sorted(a.value for a in Action)


def test_shipped_file_builds_the_expected_rule_trees():
    policies = {p.action: p for p in load_policy_file()}

    update = policies[Action.TASK_UPDATE]
    assert isinstance(update.rule, AllOf)
    assert isinstance(update.rule.rules[1], AnyOf)
    assert [c.condition.name for c in update.rule.rules[1].rules] == [
        "is_task_creator",
        "is_task_assignee",
    ]

    view = policies[Action.PROJECT_VIEW]
    assert isinstance(view.rule, Check)
    assert view.rule.condition.name == "is_project_member"

    assert policies[Action.TASK_COMPLETE].deny_kind == DenyKind.VALIDATION
    assert policies[Action.TASK_DELETE].deny_kind == DenyKind.FORBIDDEN


def test_policies_can_be_changed_without_code_changes():
    owner, member = FakeUser(uuid.uuid4()), FakeUser(uuid.uuid4())
    project = ProjectResource(uuid.uuid4(), owner.id, frozenset({owner.id, member.id}))
    relaxed = PolicyEngine(build_with("project:update", rule="is_project_member"))

    assert relaxed.authorize(member, Action.PROJECT_UPDATE, project).allowed
    assert not relaxed.authorize(member, Action.PROJECT_DELETE, project).allowed


@pytest.mark.parametrize(
    "mutate,message",
    [
        (lambda d: d.update(version=2), "unsupported version"),
        (lambda d: d.update(extra=True), "unknown keys: extra"),
        (lambda d: d["policies"].pop("task:delete"), "no policy defined for actions: task:delete"),
        (lambda d: d["policies"].update({"task:archive": {}}), "unknown action"),
        (
            lambda d: d["policies"]["task:delete"].update(rule="is_superuser"),
            "unknown condition 'is_superuser'",
        ),
        (
            lambda d: d["policies"]["project:update"].update(rule="is_task_creator"),
            "cannot be evaluated on a project resource",
        ),
        (
            lambda d: d["policies"]["task:update"].update(rule={"all": []}),
            "must be a non-empty list",
        ),
        (
            lambda d: d["policies"]["task:update"].update(rule={"xor": ["is_task_creator"]}),
            "exactly one key 'all' or 'any'",
        ),
        (
            lambda d: d["policies"]["task:complete"].update(deny_kind="maybe"),
            "deny_kind: must be one of",
        ),
        (
            lambda d: d["policies"]["task:view"].update(resource="comment"),
            "resource: must be one of",
        ),
        (lambda d: d["policies"]["task:view"].pop("deny_message"), "missing required keys"),
        (
            lambda d: d["policies"]["task:view"].update(description="  "),
            "must be a non-empty string",
        ),
        (lambda d: d["policies"]["task:view"].update(effect="allow"), "unknown keys: effect"),
    ],
)
def test_invalid_configuration_is_rejected(mutate, message):
    document = shipped_document()
    mutate(document)
    with pytest.raises(PolicyConfigError, match=message):
        build_policies(document)


def test_nested_rule_errors_report_their_location():
    document = shipped_document()
    document["policies"]["task:update"]["rule"]["all"][1]["any"][1] = "is_reviewer"
    with pytest.raises(PolicyConfigError, match=r"policies\.task:update\.rule\.all\[1\]\.any\[1\]"):
        build_policies(document)


def test_duplicate_keys_are_rejected():
    text = DEFAULT_POLICY_FILE.read_text() + (
        "\n  project:view:\n    resource: project\n    rule: is_project_owner\n"
        "    description: dup\n    deny_message: dup\n"
    )
    with pytest.raises(PolicyConfigError, match="Duplicate key 'project:view'"):
        parse_policies(text)


def test_invalid_yaml_and_missing_files_are_reported(tmp_path):
    with pytest.raises(PolicyConfigError, match="invalid YAML"):
        parse_policies("policies: [unclosed")
    with pytest.raises(PolicyConfigError, match="Cannot read policy file"):
        load_policy_file(tmp_path / "missing.yaml")
