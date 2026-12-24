# Solver — definition-driven planner (design)

> **Implemented** in `autoplay/runtime.py`, `domain.py`, `search.py` and `solver.py`; the
> code and `docs/tdd.md` win over this draft. What changed: candidates come from
> `available_actions` (rule E7), so only commands possible now are offered; states that show
> a new fact, or pair of facts, go first (novelty), then fewer goals left, then the estimate;
> the relaxed model understands `when`, counters and the whole party; the search switches
> protagonist and waits when the world has `@tick` rules. `BlindExplorer` stays only as a test tool.

Dev tool under `src/fortress_engine/autoplay/`. Replaces the blind, brute-force
`Solver` (which drove `BlindExplorer`). Goal: prove an episode **completable**
for ANY world, using only what the world *defines* (macro edges, hyper edges +
cliques + operators, entities, goal). **No world-specific logic. No entity-type
branching. No hardcoded ids ("hero", "episode-01", ...).**

## Principle

* The **real engine is the transition function** (parser → orchestrator → operators).
  Correctness never depends on a re-implementation of engine semantics.
* A **relaxed (delete-free) model** derived statically from the definitions is
  used ONLY as an advisory heuristic (hadd). Candidate generation is independent:
  preserve negative-only actions and actions whose additions are already true.
  Neither infinite heuristic cost nor a missing positive effect proves impossibility.
* Search targets the selected episode only; its runtime does not auto-load a successor.
* Inventory capacity is world-authored: missing/null/false means unlimited;
  numeric zero is an explicit zero limit. No numeric fallback is injected.
* Search = greedy best-first, deferred evaluation, two queues (preferred/"helpful"
  vs regular), duplicate detection on a canonical state key.

## Modules

### `runtime.py` — `GameRuntime`
Builds a fully wired engine for `(world_path, episode_id)` WITHOUT hardcoded ids
(protagonist id = the world's `type=="player"` shared entity, else a default `Entity("hero",...)`).
Mirrors `cli/main.py::_build_engine` wiring (plugins via `plugins.factory`).

API:
* `GameRuntime(world_path, episode_id)`; attrs `loader, vocabulary, state, graph, orchestrator, goal_evaluator, protagonist_id`.
* `anchor() -> str|None` protagonist's `spatial_anchor`.
* `step(command) -> StepResult` — runs ONE `execute_turn`, `turns += 1`.
  `StepResult(command, ok, error_code, gate_code, game_over, goal_reached, output)`;
  `ok = no ERROR_OUTPUT and no GAME_OVER`; `goal_reached = EPISODE_COMPLETED event seen`;
  exceptions are caught → `ok=False, error_code="exception"`.
* `parse(command) -> ParsedCommand` (pure, no state change).
* `checkpoint() -> Checkpoint` / `restore(cp)` — COMPACT diff against the
  baseline captured right after `start_episode`: only entities whose
  `spatial_anchor`/`components` differ from baseline, the flag book, the set of
  macro edges whose `open` differs from baseline, `turn_number`.
  `restore` resets everything to baseline, then applies the diff, IN PLACE
  (no rebinding of `orchestrator._state`; uses `DualGraphEngine.iter_macro_edges()`).
* `state_key(cp=None) -> Hashable` canonical key of the *gameplay-relevant* state
  (entity anchors + components + true flags + closed edges; NOT turn_number).
* `turns` counter (all executed steps, including probes later restored).

### `domain.py` — `RelaxedDomain`
Static extraction from `EntityLoader` + initial runtime state.

Facts (tuples): `("at", room)`, `("has", item)`, `("loc", entity, room)`,
`("flag", name)`, `("comp", entity, key, repr(value))`, `("gone", entity)`,
`("near", entity)` (derived: has(entity) OR at(r)&loc(entity,r)).

`RAction(name, pre: tuple[Fact], add: tuple[Fact], spec: CommandSpec)`; derived
`near` axioms have cost 0 and `spec=None`.
`CommandSpec(kind: "move"|"act", verb, target, context, instrument, passage, speech, edge_id)`.

Grounding:
* Macro edge → move action: pre `at(from)` + `has(requires_item)` + `flag(requires_flag)`;
  add `at(to)`. Text gates need NO precondition: the command speaks `edge.requires_text`
  (`"{move_verb} {passage} {speech_marker} {text}"`, `move_verb = vocabulary.movement_verbs[0]`,
  marker = `vocabulary.speech_markers[0]`, fallbacks "ir"/"diciendo"). Negative gates
  (`forbids_*`) ignored by the model; the engine enforces them.
* Hyper edge → one action per grounding of `target`/`context`/`instrument` wildcards.
  pre: `near(target)`, `near(context)`, `near(instrument)` (concrete or grounded), `flag(clique.flag)`,
  `comp(target,k,v)` for `clique.component`. `subject` is the protagonist.
  Wildcard `"*"` is grounded over every non-protagonist, non-anchor entity.
  Operators → add facts (static interpretation of the 5 operators):
  TRANSFER→ `has(e)` if to_container is the protagonist, `loc(e,to)` for a room, `gone(e)` if `None`
  (an `"@anchor"` destination is grounded only for rooms in `drop_rooms` = rooms named by the goal);
  TRANSFORM→`comp(e,k,new)` (+ pre `comp(e,k,old)` when old is not None);
  COMBINE→`near(output)`, `gone(input)`; FLAG(true)→`flag(f)`;
  TELEPORT→`at(to)` if entity is the protagonist else `loc(e,to)`.
  Operator `entity:"*"` is bound to the grounded target.
  Actions with no `add` are dropped.
* Candidate rooms of an entity (for `near`) = initial room ∪ rooms in `loc` effects.

Goal → tree (`and`/`or`/atoms) over facts: `flag_is_set`→flag, `entity_in_room`→loc (or at if protagonist),
`entity_dead`→gone, `entity_has_component`→comp; `*_not_*` conditions are ignored by the heuristic
(the real `GoalEvaluator` is the only authority).

Heuristic: `evaluate(facts) -> HResult(h, costs, supporters, enabled, helpful)` — generalized
Dijkstra hadd (cost of action = 1 + Σ pre costs, axioms 0). `enabled` = real actions whose
pre all cost 0 AND adding ≥1 fact not currently true. `helpful` = enabled ∩ relaxed plan
(best-supporter back-chaining from the goal). `h = inf` if goal unreachable.
`facts_of(runtime)` builds the current fact set from the runtime state.
`reachable_facts(facts)` = relaxed closure (used for diagnosis).

Rendering: `render(spec, state) -> str|None` builds the command from entity `name`s
(`"{verb} {target}"`, `" a {context}"` via `vocabulary.prepositions.recipient[0]`,
`" con {instrument}"` via `prepositions.instrument[0]`), then verifies by
`runtime.parse()` that target/context/instrument resolve to the intended ids;
returns `None` (UNRENDERABLE) otherwise. Unrenderable actions are recorded.
`dynamic_candidates(state)`: for each hyper edge with wildcard target and an `@anchor` TRANSFER
(generic "drop"), one spec per inventory item at the current room (regular queue only) —
lets the search free weight / satisfy `forbids_item`.

### `solver.py` — `Solver(loader, episode).solve(max_turns, max_expansions)`
1. `GraphAudit` precondition (ERROR ⇒ negative verdict, no runtime) — unchanged.
2. Runtime + domain. Root checkpoint. GBFS:
   * entry = (priority, counter, parent_node, command, preferred); priority = h(parent).
     Two heaps, preferred popped first with 1-in-3 regular fairness.
   * pop → `restore(parent.cp)` → `step(command)`; discard if `not ok`; compute key; discard if
     seen or key == parent key (no effect); goal check (`goal_reached` or evaluator on state) ⇒ done;
     evaluate h; skip if `inf`-dead-end only when also `h` unreachable AND no regular value
     (keep, but with `INF` priority); enqueue enabled+dynamic candidates (rendered).
   * Budgets: `max_turns` (executed steps), `max_expansions`.
3. Verdict: walkthrough = command path root→goal. Negative verdict: `termination` ∈
   `exhausted|budget|unreachable`; diagnosis from relaxed closure of the INITIAL facts:
   unreachable rooms (`stuck_rooms`), blocked gates (`GateDiagnosis`: item_missing_from_world /
   item_unreachable / item_never_acquired / flag_never_set), unreachable goal atoms
   (`goal_unreachable`), unrenderable actions.
4. Preserve `AnswerBook` and `--answers`, including derived and curated answers,
   as required by the published solver contract. The real engine validates spoken text.

## Design reconciliation

This document is an implementation draft, not authority to remove public behavior.
The grounding and heuristic sections above describe a positive relaxed approximation,
not an exhaustive candidate generator. In particular, negative-effect-only actions,
negative goals, drops outside goal rooms, and partial operator effects require real-engine
search coverage. Grounding/search budgets must report an incomplete search rather than
claiming that a world has no solution. These corrections supersede conflicting positive-only
candidate/pruning language above pending implementation of the complete domain.

## Non-goals
Spoken-text predicates inside hyper-edge cliques (engine has none). Multi-protagonist
switching (single active protagonist assumed by the solver; engine API untouched).

## Test strategy
Fixture worlds in `tests/test_autoplay/conftest.py` (non-Spanish ids). Strict assertions on exact
walkthroughs, exact diagnosis tuples; coverage >99% branch (AGENTS.md hard gate). The Fortaleza
episodes are smoke tests only (never pin their verdicts).
