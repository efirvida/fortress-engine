"""Autoplay solver — can this episode be completed? (development tool)

The static audit goes first: with an ERROR finding no game is even built.
Then :mod:`~fortress_engine.autoplay.search` plays the real engine looking
for the goal, and a failed search is explained by the passages that never let
anyone through.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, TYPE_CHECKING

from fortress_engine.autoplay.explorer import Discovery
from fortress_engine.autoplay.graph_audit import (
    Finding,
    GraphAudit,
    PassageRecord,
    split_rooms,
)
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.search import search
from fortress_engine.autoplay.answers import AnswerBook, normalize_answer
from fortress_engine.entities.loader import EntityLoader

if TYPE_CHECKING:
    from fortress_engine.entities.entity import Episode


# ---------------------------------------------------------------------------
# Typed solve verdicts (chunk 2a)
# ---------------------------------------------------------------------------

GateReason = Literal[
    "answer_not_in_kb",
    "item_unreachable",
    "item_missing_from_world",
    "item_never_acquired",
    "flag_never_set",
]


@dataclass(frozen=True)
class GateDiagnosis:
    """Why one required gate could not be satisfied at the fixed point."""

    passage: str
    predicate: str
    required: str
    reason: GateReason

    def to_dict(self) -> dict[str, Any]:
        """JSON-safe serialization with the documented field order."""
        return {
            "passage": self.passage,
            "predicate": self.predicate,
            "required": self.required,
            "reason": self.reason,
        }


@dataclass
class SolveVerdict:
    """Typed solver outcome: completable proof or a diagnosis of why not."""

    completable: bool
    episode: str
    walkthrough: list[str]
    total_turns: int
    probe_count: int
    stuck_rooms: list[str]
    unsatisfiable_gates: list[GateDiagnosis]
    static_errors: list[Finding]
    # Nothing was left to try: a negative verdict is then a proof.
    exhausted: bool = False

    def to_dict(self) -> dict[str, Any]:
        """JSON-safe serialization with exactly these 9 fields, keys sorted."""
        return {
            key: value
            for key, value in sorted(
                {
                    "completable": self.completable,
                    "episode": self.episode,
                    "walkthrough": list(self.walkthrough),
                    "total_turns": self.total_turns,
                    "probe_count": self.probe_count,
                    "stuck_rooms": list(self.stuck_rooms),
                    "unsatisfiable_gates": [
                        g.to_dict() for g in self.unsatisfiable_gates
                    ],
                    "static_errors": [f.to_dict() for f in self.static_errors],
                    "exhausted": self.exhausted,
                }.items()
            )
        }


# ---------------------------------------------------------------------------
# Solver driver (chunk 2a: audit precondition only)
# ---------------------------------------------------------------------------


@dataclass
class Solver:
    """Audit-gated completability verifier (driver).

    Chunk 2a provides the static gate: ``GraphAudit`` first, and any ERROR
    finding returns a typed negative verdict without ever building a runtime.
    The ``BlindExplorer``-driven walk lands in chunk 2b.
    """

    loader: EntityLoader
    episode: "Episode"

    @staticmethod
    def _locate_item_room(
        item_id: str,
        discovery: Discovery,
        all_items: dict[str, Any],
    ) -> str | None:
        """Find where *item_id* lives: runtime discovery first, then loader."""
        room = discovery.found_items.get(item_id)
        if room is not None:
            return room
        entity = all_items.get(item_id)
        if entity is not None:
            return entity.spatial_anchor
        return None

    @staticmethod
    def _diagnose(
        blocked_rooms: dict[str, set[str]],
        passages: list[PassageRecord],
        all_items: dict[str, Any],
        discovery: Discovery,
        reachable: set[str],
        answers: list[str],
    ) -> list[GateDiagnosis]:
        """Produce one GateDiagnosis per blocked passage at the fixed point.

        Predicate priority order (first unsatisfied wins):
        requires_text → requires_item → forbids_item →
        requires_flag → forbids_flag.
        """
        result: list[GateDiagnosis] = []
        passage_index: dict[tuple[str, str], PassageRecord] = {}
        for p in passages:
            passage_index[(p.from_anchor, p.passage_name)] = p

        for room in sorted(blocked_rooms):
            for token in sorted(blocked_rooms[room]):
                precord = passage_index.get((room, token))
                if precord is None:
                    continue

                if precord.requires_text:
                    if not precord.requires_text or not any(
                        normalize_answer(precord.requires_text)
                        == normalize_answer(a)
                        for a in answers
                    ):
                        result.append(
                            GateDiagnosis(
                                passage=token,
                                predicate="requires_text",
                                required=precord.requires_text or "",
                                reason="answer_not_in_kb",
                            )
                        )
                        continue

                if precord.requires_item:
                    item_id = precord.requires_item
                    item_room = Solver._locate_item_room(
                        item_id, discovery, all_items,
                    )
                    if item_room is None:
                        result.append(
                            GateDiagnosis(
                                passage=token,
                                predicate="requires_item",
                                required=item_id,
                                reason="item_missing_from_world",
                            )
                        )
                    elif item_room not in reachable:
                        result.append(
                            GateDiagnosis(
                                passage=token,
                                predicate="requires_item",
                                required=item_id,
                                reason="item_unreachable",
                            )
                        )
                    else:
                        result.append(
                            GateDiagnosis(
                                passage=token,
                                predicate="requires_item",
                                required=item_id,
                                reason="item_never_acquired",
                            )
                        )
                    continue

                if precord.forbids_item:
                    result.append(
                        GateDiagnosis(
                            passage=token,
                            predicate="forbids_item",
                            required=precord.forbids_item,
                            reason="item_never_acquired",
                        )
                    )
                    continue

                if precord.requires_flag:
                    result.append(
                        GateDiagnosis(
                            passage=token,
                            predicate="requires_flag",
                            required=precord.requires_flag,
                            reason="flag_never_set",
                        )
                    )
                    continue

                if precord.forbids_flag:
                    result.append(
                        GateDiagnosis(
                            passage=token,
                            predicate="forbids_flag",
                            required=precord.forbids_flag,
                            reason="flag_never_set",
                        )
                    )
                    continue

                if not precord.open and not any(
                    getattr(precord, p, None)
                    for p in ("requires_text", "requires_item",
                              "forbids_item", "requires_flag", "forbids_flag")
                ):
                    result.append(
                        GateDiagnosis(
                            passage=token,
                            predicate="requires_text",
                            required="",
                            reason="answer_not_in_kb",
                        )
                    )

        result.sort(key=lambda g: (g.passage, g.predicate, g.required, g.reason))
        return result

    def _run_audit_precondition(self) -> SolveVerdict | None:
        """Run the static audit; stop on ERROR, otherwise signal proceed.

        Returns ``None`` when the audit reports zero ERROR findings (the walk
        may start), or a typed negative :class:`SolveVerdict` carrying the
        ERROR findings in ``static_errors`` — no ``WorldState``, ``EventBus``,
        or plugin is ever constructed on this path.
        """
        report = GraphAudit(self.loader, self.episode).run()
        errors = [
            finding
            for finding in report.findings
            if finding.severity == "ERROR"
        ]
        if not errors:
            return None
        return SolveVerdict(
            completable=False,
            episode=self.episode.id,
            walkthrough=[],
            total_turns=0,
            probe_count=0,
            stuck_rooms=[],
            unsatisfiable_gates=[],
            static_errors=errors,
        )

    def solve(self, max_turns: int = 10_000) -> SolveVerdict:
        """Look for a way to reach the goal in at most *max_turns* turns.

        A negative verdict proves the episode impossible only when it is
        ``exhausted``; otherwise the search stopped looking.
        """
        rejected = self._run_audit_precondition()
        if rejected is not None:
            return rejected

        report = GraphAudit(self.loader, self.episode).run()
        world_path = str(self.loader._world_path)
        found = search(GameRuntime(world_path, self.episode.id), max_turns)
        blocked = {r: names for r, names in found.blocked.items() if names}
        diagnosis: list[GateDiagnosis] = []
        if found.walkthrough is None and found.turns < max_turns:
            others = split_rooms(self.loader, self.episode)[1]
            diagnosis = self._diagnose(
                blocked,
                report.passages,
                {e.entity_id: e for e in others},
                Discovery(found_items=found.found),
                report.reachable_rooms,
                AnswerBook(self.episode.id, world_path).answers,
            )
        solved = found.walkthrough is not None
        return SolveVerdict(
            completable=solved,
            episode=self.episode.id,
            walkthrough=found.walkthrough or [],
            total_turns=found.turns,
            probe_count=0,
            stuck_rooms=[] if solved else sorted(
                (report.reachable_rooms - found.visited) | set(blocked)
            ),
            unsatisfiable_gates=diagnosis,
            static_errors=[],
            exhausted=found.exhausted,
        )
