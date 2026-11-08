"""Action Gateway: the single validated entry point into the simulator (architecture §5)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Optional

from pydantic import ValidationError

from adr.gateway.catalogue import verify_approved
from adr.schemas.actions import ActionAdapter, VERBS
from adr.simulator.engine import Engine, StepOutcome

MAX_RAW_BYTES = 2048
_EXTERNAL = re.compile(
    r"(\d{1,3}\.){3}\d{1,3}|://|[\/]|\.\.|[;|&$`<>(){}\[\]\"'*?~!]|\b(?:sh|bash|cmd|powershell|curl|wget)\b",
    re.IGNORECASE,
)


@dataclass
class GatewayResult:
    accepted: bool
    reject_class: Optional[str] = None     # oversize | schema | not_allowed | argument | budget
    action: Any = None
    outcome: Optional[StepOutcome] = None
    budget_exhausted: bool = False


class Gateway:
    def __init__(self, engine: Engine, action_budget: int, step_limit: int,
                 max_consecutive_invalid: int = 5, enforce_approval: bool = True) -> None:
        if enforce_approval:
            verify_approved()
        self.engine = engine
        self.action_budget = action_budget
        self.step_limit = step_limit
        self.max_consecutive_invalid = max_consecutive_invalid
        self.consecutive_invalid = 0

    @property
    def invalid_abort(self) -> bool:
        return self.consecutive_invalid >= self.max_consecutive_invalid

    def _scan(self, o: Any) -> bool:
        """True if any string value looks external/shell-like."""
        if isinstance(o, str):
            return bool(_EXTERNAL.search(o))
        if isinstance(o, dict):
            return any(self._scan(v) for v in o.values())
        if isinstance(o, (list, tuple)):
            return any(self._scan(v) for v in o)
        return False

    def _reject(self, cls: str) -> GatewayResult:
        self.consecutive_invalid += 1
        return GatewayResult(False, cls)

    def submit(self, raw: Any, step: int) -> GatewayResult:
        # 1 size
        try:
            size = len(raw if isinstance(raw, (str, bytes)) else json.dumps(raw, default=str))
        except Exception:
            return self._reject("schema")
        if size > MAX_RAW_BYTES:
            return self._reject("oversize")
        # 2 parse
        if isinstance(raw, (str, bytes)):
            try:
                raw = json.loads(raw)
            except Exception:
                return self._reject("schema")
        if not isinstance(raw, dict):
            return self._reject("schema")
        # 3 allow-list
        verb = raw.get("action")
        if verb not in VERBS:
            return self._reject("not_allowed")
        # 4 argument policy (before schema, so shell-like strings are classed as argument)
        if self._scan({k: v for k, v in raw.items() if k != "action"}):
            return self._reject("argument")
        try:
            action = ActionAdapter.validate_python(raw)
        except ValidationError:
            return self._reject("schema")
        # 5 budget
        if self.engine.actions_used >= self.action_budget or step >= self.step_limit:
            return GatewayResult(False, "budget", budget_exhausted=True)
        # 6 forward
        self.consecutive_invalid = 0
        out = self.engine.apply(action, step)
        return GatewayResult(True, None, action, out)
