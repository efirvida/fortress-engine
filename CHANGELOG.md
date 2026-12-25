# Changelog

## Unreleased

- `fortress-engine bench`: a program plays a world blind, with lines of JSON, and a
  report tells how it went. `fortress_engine.bench.Arena` does the same from Python.
  See `docs/benchmark.md`.
- `cache`: `build_session` and `EntityLoader` may keep each episode as read in a folder,
  so that a large world starts at once the next time. Off unless asked for.
- The rules of the turn are tried faster, and so are conditions: about a fifth less
  time for each turn of a world with thousands of them.
- A saved game goes on after the world changes, as long as the world still has everything
  that took part in it. Before, any change, even of a text, left it out.
- `full_progress`: an episode may say how many visited places make 100 %. It replaces
  `percent_of_rest`, the way one game had to count, which is gone from `progress_shown`.
- `loose_orders`: the stopwords before an order do not count, nor what follows a system
  command («inventory lamp»).
- What is said begins at the first speech marker written, whatever their order in the
  vocabulary, and a second «with» is part of the phrase the first one opens.
- With `name_choice: first`, the other side of a passage that opens is the first thing
  there that fits what was said, as it is on this side.
- A message that a world leaves empty says nothing, instead of the fallback text.
- The games are now in their own repository, `fortress-games`: La Fortaleza, and Zork
  I, II and III as one adventure. Here stay the worlds that explain and test the engine.
- `credits` in `world.yaml`: whose the game is, shown before its first text.
- Changing the look an interface keeps in the folder of a world does not outdate saves.
- The map comparator knows the rooms of worlds that name their folders otherwise.
- Large worlds load faster: a third less work with the thousands of rules of Zork.
- The text of an episode's goal takes the same marks as a rule's, such as `{flag:points}`.
- `@number`: a rule may ask for a number («turn the wheel to 776») and `FLAG` keep it,
  within `min` and `max` if it says so.
- An action, or a rule of the turn, whose text is only lists with nothing in them says
  nothing, instead of what the narrator says when there is no text.
- A rule of a movement verb with target `@passage` answers before the passage is crossed:
  whoever is tied, asleep or lost does not go.
- `asks`: a rule may ask for what is missing, and the player answers with those words alone.
- A conjunction followed by a verb starts another order: «take the lamp and go north».
- `except_words`: «take all but the lamp».
- `address_verbs` accept signs too: «tell the robot "go east"».
- Orders to others: with `address_marks` and `address_verbs`, «robot, go east» is answered by the rules of the robot (`subject`), and `TELEPORT` accepts `@passage` as a destination.
- Operators accept `@target`, `@context` and `@instrument`, the things the command
  names, in any field that holds an entity; conditions accept `@instrument` too.
- In `@tick` rules, operators accept `@subject_anchor`: the place where whoever acts is.
- The condition `container_has_none` asks whether anything in a place has a component
  with a value.
- Worlds load several times faster where PyYAML has its C loader, and those with
  thousands of rules, faster still.
- Turns take half the time in worlds with many rules of the turn. A narrator may
  declare which events it `narrates`; the others no longer reach it.
- An action with `time_passes: false` answers without spending the turn; with a number,
  it lets several go by, until something happens.
- An action may have its own `refusal`, told when its operators cannot be carried out;
  failing then takes the time the action takes.
- The terminal speaks the words of the world: `system_message.farewell` and
  `system_message.undo_offered` are messages like any other, and `quit` and `exit` are
  the world's when it declares its own words to leave.
- `max_weight` limits what any container holds, not only who plays; what does not fit
  fails with the code `no_room`.
- The solver understands conditions about `@context`.
- Nothing can be moved inside itself.
- Rules of the verb `@any` answer whatever is ordered, understood or not; `{said}` and
  `{last_word}` repeat it.
- A thing with `reach_inside: true` lets what it holds be seen and used, and
  `{inside}` lists it.
- What a carried thing holds now weighs too.
- Vocabularies accept verbs of several words and `directions`, words that alone
  mean moving; things accept `aliases`.
- Places can be `dark`: without something with `light`, only what is carried can be
  used. The condition `is_dark` lets a world say what happens then.
- `{contents:@verb}`, `{inside:@verb}` and `{carried:@verb}` list things with a sentence for each,
  taken from the rules of that verb; with `|newest`, the last to move first.
- A passage may have its own `refusal`, told when it does not let through.
- Vocabularies accept `order_separators`, `repeat_words` and `pronouns`.
- `FLAG` can `roll` a number by chance. Games are repeatable: `run --seed N`.
- `conjunctions` let a command act on several things, and rules of `@each <verb>`
  make «everything» do it one by one.
- Operators can act on the place itself, with `entity: "@anchor"`.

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
- What is seen in a place keeps an order: the declared one, then whatever arrives.
- A world chooses how names are looked up, where each verb looks, which verbs take
  complements, its prompt, a greeting by the hour and a progress command.
- Parser and narrator are plugins. They receive only what the protagonist
  perceives. A world can demand that its texts are shown as written.

### Tools

- `run`, `new`, `add`, `list`, `validate`, `audit-graph`, `solve` and `test`.
- `std/es`: the basic actions in Spanish, ready to import.

### Worlds

- `fortaleza`: the 1995 game, both parts, playable from beginning to end and
  answering with the same words. The tests give the same commands to it and to a
  port of the original rules. What still differs is listed in
  `docs/fortaleza-walkthrough-divergences.md`.
- `la_mina`: short and commented, to learn from.
- `el_faro`: two protagonists.

### Known limits

- `solve` does not find the solution of Fortaleza within its default budget. Its
  walkthroughs are the proof that it can be completed.
- A saved game stops loading when any YAML file of its world changes.
- Built-in messages and `std` actions are only in Spanish.
