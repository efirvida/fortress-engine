# Changelog

## 1.0.0 — 2026-12-24

First version. Any valid world written in YAML loads, is played and is completed
without touching the engine.

### Engine

- Worlds as data: places, things, passages and actions, with five operators,
  conditions, counters and rules that run on their own every turn (`@tick`).
- Several episodes and several protagonists.
- It says why an action failed.
- `DESHACER`, `PISTA` and `PARTIDAS`, next to `GUARDAR`, `CARGAR`, `GRUPO`,
  `CAMBIAR A` and `ESPERAR`.
- Saved games are a log of what changed; the same commands always give the same
  events.
- Parser and narrator are plugins. They receive only what the protagonist
  perceives. A world can demand that its texts are shown as written.

### Tools

- `run`, `new`, `add`, `list`, `validate`, `audit-graph`, `solve` and `test`.
- `std/es`: the basic actions in Spanish, ready to import.

### Worlds

- `fortaleza`: the 1995 game, both parts, playable from beginning to end.
- `la_mina`: short and commented, to learn from.
- `el_faro`: two protagonists.

### Known limits

- `solve` does not find the solution of Fortaleza within its default budget. Its
  walkthroughs are the proof that it can be completed.
- A saved game stops loading when any YAML file of its world changes.
- Built-in messages and `std` actions are only in Spanish.
