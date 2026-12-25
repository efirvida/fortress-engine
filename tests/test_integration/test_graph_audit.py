"""Integration tests for the autoplay graph audit against real worlds.

- ``worlds/_test_minimal`` audits clean (zero findings).
- The example worlds audit without errors.
"""

from __future__ import annotations

import pytest

from fortress_engine.autoplay import AuditReport, GraphAudit
from fortress_engine.entities.loader import EntityLoader

_MINIMAL_PATH = "worlds/_test_minimal"

_SEVERITY_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}
_CATEGORY_CATALOG = {
    "start_anchor_missing",
    "dangling_edge_endpoint",
    "dangling_spatial_anchor",
    "isolated_room",
    "orphan_room",
    "unreachable_room",
    "duplicate_passage",
    "self_loop_edge",
    "goal_unknown_entity",
    "entity_in_unreachable_room",
    "entity_limbo_at_load",
}


def _audit(world_path: str, episode_id: str) -> AuditReport:
    loader = EntityLoader(world_path)
    episode = next(ep for ep in loader.load_episodes() if ep.id == episode_id)
    return GraphAudit(loader, episode).run()


def _assert_structural_invariants(report: AuditReport) -> None:
    assert isinstance(report, AuditReport)
    assert report.unreachable_rooms == (
        report.declared_rooms - report.reachable_rooms
    )
    assert report.reachable_rooms <= report.declared_rooms
    for finding in report.findings:
        assert finding.severity in _SEVERITY_ORDER
        assert finding.category in _CATEGORY_CATALOG
        assert finding.location
        assert isinstance(finding.data, dict)
    ranked = [
        (
            _SEVERITY_ORDER[f.severity],
            f.category,
            f.location,
        )
        for f in report.findings
    ]
    assert ranked == sorted(ranked)


class TestMinimalWorldAudit:
    """The minimal world must audit clean."""

    def test_minimal_world_zero_findings(self) -> None:
        report = _audit(_MINIMAL_PATH, "episode-01")
        assert report.episode == "episode-01"
        assert report.declared_rooms == {"cell", "hall"}
        assert report.reachable_rooms == {"cell", "hall"}
        assert report.unreachable_rooms == set()
        assert report.findings == []
        assert len(report.passages) == 2

    def test_minimal_world_report_is_json_safe(self) -> None:
        import json

        payload = _audit(_MINIMAL_PATH, "episode-01").to_dict()
        assert json.dumps(payload, sort_keys=True)
        assert payload["declared_rooms"] == ["cell", "hall"]


@pytest.mark.parametrize("world, episode_id, rooms", [
    ("el_faro", "noche", 5), ("la_mina", "mina", 4),
])
def test_the_example_worlds_audit_without_errors(world, episode_id, rooms):
    report = _audit(f"worlds/{world}", episode_id)
    assert report.episode == episode_id
    assert len(report.declared_rooms) == rooms
    assert report.passages
    assert [f for f in report.findings if f.severity == "ERROR"] == []
    _assert_structural_invariants(report)
