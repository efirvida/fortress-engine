"""GoalEvaluator — the victory conditions of an episode (tdd.md §4.5)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from fortress_engine.engine.conditions import all_hold

if TYPE_CHECKING:
    from fortress_engine.engine.state import WorldState
    from fortress_engine.entities.entity import GoalConditions


class GoalEvaluator:
    """Evaluate victory conditions without world-specific logic."""

    def __init__(self, conditions: GoalConditions) -> None:
        self._conditions = conditions

    def check(self, state: WorldState) -> bool:
        """Tell whether every victory condition is satisfied."""
        return all_hold(self._conditions.conditions, state)

    # -------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------

    @property
    def output(self) -> str:
        """Victory text displayed when the goal is met."""
        return self._conditions.output

    @property
    def side_effects(self) -> list[dict[str, Any]]:
        """Additional effects applied on goal completion."""
        return list(self._conditions.side_effects)
