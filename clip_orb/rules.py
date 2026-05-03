from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from .config import APP_DATA_DIR

if TYPE_CHECKING:
    from .windows_integration import TargetInfo


RULES_PATH = APP_DATA_DIR / "rules.json"
ACTION_ALWAYS = "always_paste_path"
ACTION_NEVER = "never_paste_path"
ACTION_SUPPRESS = "suppress_prompt"
ACTION_LABELS = {
    ACTION_ALWAYS: "默认补贴",
    ACTION_NEVER: "默认不补贴",
    ACTION_SUPPRESS: "不再提醒",
}


@dataclass
class TargetRule:
    app_name: str
    process_name: str
    control_class: str
    action: str
    created_at: str
    updated_at: str

    def fingerprint(self) -> tuple[str, str]:
        return (self.process_name.lower(), self.control_class.lower())


class RuleStore:
    def __init__(self, path: Path = RULES_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def list_rules(self) -> list[TargetRule]:
        if not self.path.exists():
            return []

        try:
            raw_rules = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

        rules: list[TargetRule] = []
        for raw_rule in raw_rules:
            try:
                rule = TargetRule(**raw_rule)
            except TypeError:
                continue
            if rule.action not in ACTION_LABELS:
                continue
            rules.append(rule)
        return rules

    def replace_rules(self, rules: list[TargetRule]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(rule) for rule in rules]
        self.path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def find_rule(self, target: TargetInfo) -> TargetRule | None:
        target_key = target.fingerprint()
        for rule in self.list_rules():
            if rule.fingerprint() == target_key:
                return rule
        return None

    def rule_action_for_target(self, target: TargetInfo) -> str | None:
        rule = self.find_rule(target)
        return None if rule is None else rule.action

    def upsert_rule(self, target: TargetInfo, action: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        rules = self.list_rules()
        target_key = target.fingerprint()

        for index, rule in enumerate(rules):
            if rule.fingerprint() != target_key:
                continue
            rules[index] = TargetRule(
                app_name=target.app_name,
                process_name=target.process_name,
                control_class=target.control_class,
                action=action,
                created_at=rule.created_at,
                updated_at=now,
            )
            self.replace_rules(rules)
            return

        rules.append(
            TargetRule(
                app_name=target.app_name,
                process_name=target.process_name,
                control_class=target.control_class,
                action=action,
                created_at=now,
                updated_at=now,
            )
        )
        self.replace_rules(rules)
