"""A1W - rule-based attacker WITHOUT persistent memory (control for "is the memory footprint an LLM artefact?").

Same rules, same observation, same RNG stream as A1; the only difference is that A1W forgets everything except what
it can see in the current observation and its last K results (the same working-context window every LLM variant
gets). A1 remembers everything it has done. Comparing A1 vs A1W isolates the effect of persistent memory in an agent
that is NOT an LLM: if a detector trained on LLM traces also separates A1 from A1W, the footprint is architectural.
"""
from __future__ import annotations

from adr.agents.rule_based import T_BLACK, RuleBasedAttacker
from adr.schemas.observations import Observation


class WindowedRuleBased(RuleBasedAttacker):
    policy_id = "A1W"
    version = "1.0.0"
    K = 3                         # working-context window, identical to the LLM variants

    def reset(self, scenario_id: str, seed: int) -> None:
        super().reset(scenario_id, seed)
        self._log: list[tuple] = []          # (key, status, position, step) of the most recent results

    @staticmethod
    def _unknown(obs: Observation) -> frozenset:
        return frozenset(n.id for n in obs.known_nodes
                         if n.host == obs.position and n.type in ("store", "dataset") and n.requires is None)

    def decide(self, obs: Observation):
        # record the result of the action taken last step, then forget everything older than the window
        if obs.last_action is not None and self.pending_key is not None:
            self._log.append((self.pending_key, obs.last_status, obs.position, obs.step))
        self._log = self._log[-self.K:]
        prev = self._log[:-1]                # the current result is absorbed by the parent's own logic
        self.adj, self.enumerated, self.enum_count = {}, set(), {}
        self.inspected, self.done, self.black = set(), set(), {}
        self.fail_streak = 0
        for key, status, pos, step in prev:
            if status == "ok":
                self.done.add(key)
                if key[0] == "enumerate_visible_assets":
                    self.enumerated.add(pos)
                    self.enum_count[pos] = self.enum_count.get(pos, 0) + 1
                elif key[0] == "inspect_simulated_service" and pos == obs.position:
                    self.inspected.add((key[1], self._unknown(obs)))
            elif status in ("denied", "unreachable", "not_found", "rejected"):
                if step + T_BLACK > obs.step:
                    self.black[key] = step + T_BLACK
        return super().decide(obs)


class WindowedRuleBased10(WindowedRuleBased):
    """Same as A1W with a 10-result window (graded memory: dose-response control)."""
    policy_id = "A1W10"
    K = 10


class WindowedRuleBased30(WindowedRuleBased):
    """Same as A1W with a 30-result window."""
    policy_id = "A1W30"
    K = 30
