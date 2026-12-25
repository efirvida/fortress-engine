"""ClassicParser — deterministic Spanish parser per TDD §4.15.

Implements the full Fortaleza vocabulary (37 constants + EXAMINAR),
NFKD normalization, V2 stopword stripping, preposition routing (CON→instrument,
A→context), speech extraction (DICIENDO/RESPONDIENDO/DECIR/RESPONDER), and
entity resolution against the spatial anchor + protagonist inventory.

The parser is entity-agnostic — Entity.type is never validated or branched on.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import TYPE_CHECKING

from fortress_engine.engine.graph import EVERYTHING
from fortress_engine.entities.entity import ParsedCommand, ParseProblem
from fortress_engine.entities.loader import Vocabulary
from fortress_engine.plugins.parser_interface import ParserInterface

if TYPE_CHECKING:
    from fortress_engine.engine.perception import PerceptionView


# ---------------------------------------------------------------------------
# DEFAULT_SPANISH_VOCABULARY — full 37-constant Fortaleza inventory + EXAMINAR
# ---------------------------------------------------------------------------

DEFAULT_SPANISH_VOCABULARY: dict = {
    "language": "es",
    "verbs": {
        "ir":           ["ATRAVESAR", "IR", "CRUZAR", "PASAR"],
        "tomar":        ["TOMAR", "COGER"],
        "dejar":        ["SOLTAR", "DEJAR"],
        "abrir":        ["ABRIR"],
        "matar":        ["MATAR", "ASESINAR"],
        "mirar":        ["OBSERVAR", "MIRAR"],
        "examinar":     ["LEER", "VER", "EXAMINAR"],
        "romper":       ["ROMPER", "FORZAR", "DESTROZAR"],
        "interrogar":   ["PREGUNTAR", "INTERROGAR"],
        "inventario":   ["INVENTARIO"],
        "dar":          ["REGALAR", "DAR"],
        "con":          ["CON"],
        "a":            ["A"],
        "terminar":     ["ABANDONAR", "TERMINAR"],
        "respondiendo": ["RESPONDIENDO"],
        "diciendo":     ["DICIENDO"],
        "ejecutar":     ["EJECUTAR"],
        "salvar":       ["SALVAR"],
        "porciento":    ["PORCIENTO"],
        "todo":         ["TODO"],
        "pesar":        ["PESAR"],
        "orinar":       ["MIAR", "ORINAR"],
        "cls":          ["CLS"],
    },
    "stopwords": [
        "el", "la", "los", "las", "un", "una", "al", "del", "por",
    ],
    "prepositions": {
        "instrument": ["con"],
        "recipient":   ["a"],
    },
    "speech_markers": ["diciendo", "respondiendo"],
    "speech_verbs":   ["decir", "responder"],
}


# Where a phrase is looked for, best place first.
_AROUND_FIRST = ["around", "carried"]
_CARRIED_FIRST = ["carried", "around"]


# ---------------------------------------------------------------------------
# Normalization helper
# ---------------------------------------------------------------------------


def _normalize(text: str) -> str:
    """Lowercase and remove Spanish diacritics (tildes, dieresis, enye).

    áéíóúüñ → aeiouun

    Identical to the module-level helper in parser_interface.py.
    Duplicated to avoid coupling internal helpers across modules.
    """
    text = text.strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text


# ---------------------------------------------------------------------------
# ClassicParser
# ---------------------------------------------------------------------------


class ClassicParser(ParserInterface):
    """Deterministic Spanish parser with full Fortaleza vocabulary.

    Implements the 5-step algorithm from the design:
      1. Normalize (NFKD + combining-mark strip)
      2. Tokenize on whitespace
      3. Strip V2 stopwords from command/entity phrases (NOT from speech text)
      4. Verb lookup → canonical via synonym groups
      5. Speech-marker scan → split text
      6. Preposition routing: CON → instrument, A → context
      7. Entity resolution against spatial anchor + protagonist inventory

    Constructor:
        language: Language code (default "es").
        vocabulary: Override vocabulary — a Vocabulary dataclass or a dict
                    with keys ``verbs``, ``stopwords``, ``prepositions``,
                    ``speech_markers``, ``speech_verbs``, and optional
                    ``language``.  When None (default), the hardcoded
                    ``DEFAULT_SPANISH_VOCABULARY`` is used.

    Vocabulary cascade (per design §3):
        constructor override > DEFAULT_SPANISH_VOCABULARY

    The e-word MUST NOT appear anywhere in this module.
    """

    def __init__(
        self,
        language: str = "es",
        vocabulary: Vocabulary | dict | None = None,
    ) -> None:
        super().__init__(language)

        # Resolve vocabulary cascade: override → default constant
        if vocabulary is not None:
            if isinstance(vocabulary, Vocabulary):
                vocab_dict = _vocabulary_to_dict(vocabulary)
            else:
                vocab_dict = dict(vocabulary)
        else:
            vocab_dict = dict(DEFAULT_SPANISH_VOCABULARY)

        # The vocabulary dict may carry a language field (informational).
        # The constructor's *language* parameter always takes precedence.
        # Only use the vocabulary language when no explicit override was
        # given (i.e., language is still the default "es").
        # Since the constructor already set self._language, we do NOT
        # override it from the vocabulary.

        # --- Build internal lookup tables ---

        # Verb synonym → canonical map
        self._verb_map: dict[str, str] = {}
        for canonical, synonyms in vocab_dict["verbs"].items():
            # The canonical itself is also a valid input (e.g. "ir" → "ir")
            self._verb_map[canonical.lower()] = canonical.lower()
            for syn in synonyms:
                self._verb_map[syn.lower()] = canonical.lower()

        # Verbs of several words, the longest first.
        self._verb_phrases: list[list[str]] = sorted(
            (words.split() for words in self._verb_map if " " in words),
            key=len, reverse=True,
        )
        # Words that alone mean moving that way → the name of the passage.
        self._directions: dict[str, str] = {
            _normalize(word): _normalize(direction)
            for direction, words in vocab_dict.get("directions", {}).items()
            for word in (direction, *words)
        }
        # Words for the last thing a command was about.
        self._pronouns: frozenset[str] = frozenset(
            _normalize(w) for w in vocab_dict.get("pronouns", [])
        )
        # Words that join several things for the same verb.
        self._conjunctions: frozenset[str] = frozenset(
            _normalize(w) for w in vocab_dict.get("conjunctions", [])
        )
        # Words that leave things out of "everything".
        self._except_words: frozenset[str] = frozenset(
            _normalize(w) for w in vocab_dict.get("except_words", [])
        )
        # What parts who has to act from what is to be done.
        self._address_marks: frozenset[str] = frozenset(
            _normalize(w) for w in vocab_dict.get("address_marks", [])
        )
        self._address_verbs: dict[str, frozenset[str]] = {
            verb.lower(): self._address_marks | {_normalize(w) for w in words}
            for verb, words in vocab_dict.get("address_verbs", {}).items()
        }
        self._movement_verbs: list[str] = [
            w.lower() for w in vocab_dict.get("movement_verbs", [])
        ]

        # Stopwords (for entity/command phrases, NOT speech text)
        self._stopwords: frozenset[str] = frozenset(
            w.lower() for w in vocab_dict.get("stopwords", [])
        )

        # Prepositions: instrument_preps, recipient_preps
        preps = vocab_dict.get("prepositions", {})
        self._instrument_preps: frozenset[str] = frozenset(
            w.lower() for w in preps.get("instrument", [])
        )
        self._recipient_preps: frozenset[str] = frozenset(
            w.lower() for w in preps.get("recipient", [])
        )

        # Words that mean "everything" and verbs that act on what is carried.
        self._all_words: frozenset[str] = frozenset(
            w.lower() for w in vocab_dict.get("all_words", [])
        )
        self._carried_first_verbs: frozenset[str] = frozenset(
            w.lower() for w in vocab_dict.get("carried_first_verbs", [])
        )

        # Speech markers — split target from spoken text
        self._speech_markers: tuple[str, ...] = tuple(
            w.lower() for w in vocab_dict.get("speech_markers", [])
        )

        # Standalone speech verbs (DECIR, RESPONDER)
        self._speech_verbs: frozenset[str] = frozenset(
            w.lower() for w in vocab_dict.get("speech_verbs", [])
        )
        # Verbs that take each complement; every one when not given.
        self._takers: dict[str, frozenset[str]] = {
            kind: frozenset(w.lower() for w in vocab_dict.get(kind, []))
            for kind in ("speaking_verbs", "instrument_verbs", "recipient_verbs")
        }
        self._strip_speech: bool = vocab_dict.get("strip_speech", False)

        # Which of several fitting names is meant, and where each verb looks.
        self._loose_orders: bool = vocab_dict.get("loose_orders", False)
        self._takes_first: bool = vocab_dict.get("name_choice") == "first"
        self._scopes: dict[str, list[str]] = vocab_dict.get("scopes", {})

    # -------------------------------------------------------------------
    # ParserInterface contract
    # -------------------------------------------------------------------

    @property
    def language(self) -> str:
        """Return the language code for this parser instance."""
        return self._language

    def parse(self, raw_text: str, view: PerceptionView) -> ParsedCommand:
        """Parse *raw_text* into a structured ``ParsedCommand``.

        Algorithm:
            1. Normalize (NFKD, lowercase, combining-mark strip)
            2. Tokenize on whitespace
            3. If empty → return empty command
            4. Verb lookup → canonical (unknown verbs kept as-is, non-throwing)
            5. Speech-marker scan (DICIENDO/RESPONDIENDO) → split ``text``
            6. Standalone speech verbs (DECIR/RESPONDER) → whole remainder to
               ``text``
            7. Preposition routing (CON→instrument, A→context)
            8. Entity resolution (anchor + inventory scope)
        """
        text = _normalize(raw_text)

        if "," in self._conjunctions | self._address_marks:
            text = text.replace(",", " , ")
        tokens = self._part_quotes(text.split())
        addressed = self._split_addressed(tokens)
        if addressed is not None:
            command = self._parse_for(*addressed, view)
            if command.then:  # the rest is for the same one
                name = tokens[:len(tokens) - len(addressed[1])]
                command = replace(command, then=" ".join([*name, command.then]))
            return command
        while self._loose_orders and tokens and tokens[0] in self._stopwords:
            tokens = tokens[1:]
        if not tokens:
            return ParsedCommand(
                subject=view.protagonist_id,
                verb="",
                target=None,
                problems=(ParseProblem("empty", "verb"),),
            )

        cut = self._next_order(tokens, view)
        if cut is not None:
            first = self.parse(" ".join(tokens[:cut]), view)
            return replace(first, then=" ".join(tokens[cut + 1:]))

        problems: list[ParseProblem] = []
        if len(tokens) == 1 and tokens[0] in self._directions:
            tokens = [self._movement_verbs[0], *tokens]
        verb, rest = self._split_verb(tokens)
        if verb not in self._verb_map and verb not in self._speech_verbs:
            problems.append(ParseProblem("unknown_verb", "verb", verb))

        # --- Speech extraction ------------------------------------------
        spoken_text: str | None = None

        # 5. The first speech marker (DICIENDO/RESPONDIENDO) opens what is said
        speaks = self._takes("speaking_verbs", verb)
        marks = (i for i, w in enumerate(rest) if w in self._speech_markers)
        first = next(marks, None) if speaks else None
        if first is not None:
            said = rest[first + 1:]
            if self._strip_speech:
                said = self._strip_stopwords(said)
            spoken_text = " ".join(said) or None
            rest = rest[:first]

        # 6. Standalone speech verbs: whole remainder is text
        if verb in self._speech_verbs and spoken_text is None:
            spoken_text = " ".join(rest) if rest else None
            rest = []

        # --- Stopword stripping (entity phrases only — not speech) ------
        entity_tokens = self._strip_stopwords(rest)

        # --- Preposition routing ----------------------------------------
        # A direction alone is where to go, even if it is also a preposition.
        way = next(
            (
                words for words in (rest, entity_tokens)
                if verb in self._movement_verbs
                and len(words) == 1 and words[0] in self._directions
            ),
            None,
        )
        target_tokens, instrument_tokens, context_tokens = (
            (way, [], []) if way is not None
            else self._route_prepositions(entity_tokens, verb)
        )

        # --- Entity resolution ------------------------------------------
        scope = self._scopes.get(
            verb,
            _CARRIED_FIRST
            if verb in self._carried_first_verbs
            else _AROUND_FIRST,
        )
        spared: list[str] = []
        if (
            len(target_tokens) > 1
            and target_tokens[0] in self._all_words
            and target_tokens[1] in self._except_words
        ):
            for tokens in self._split_things(target_tokens[2:], view, scope):
                left_out: list[ParseProblem] = []
                thing = self._resolve_phrase(
                    "target", tokens, view, left_out, scope
                )
                if thing is not None and not left_out:
                    spared.append(thing)
            target_tokens = target_tokens[:1]
        parts = self._split_things(target_tokens, view, scope)
        target_tokens = parts[0]
        target: str | None
        if len(target_tokens) == 1 and target_tokens[0] in self._all_words:
            target = EVERYTHING
        elif way is not None:
            # A way out, whatever else may be called like it.
            target = self._directions[target_tokens[0]]
            if target not in {_normalize(p.name) for p in view.passages}:
                problems.append(ParseProblem("not_in_scope", "target", target))
        else:
            target = self._resolve_phrase(
                "target", target_tokens, view, problems, scope
            )
        instrument = self._resolve_phrase(
            "instrument",
            instrument_tokens,
            view,
            problems,
            self._scopes.get("@instrument", _CARRIED_FIRST),
        )
        context = self._resolve_phrase(
            "context",
            context_tokens,
            view,
            problems,
            self._scopes.get("@context", _AROUND_FIRST),
        )

        command = ParsedCommand(
            subject=view.protagonist_id,
            verb=verb,
            target=target,
            context=context,
            instrument=instrument,
            text=spoken_text,
            problems=tuple(problems),
            spared=tuple(spared),
            words={
                role: " ".join(words)
                for role, words in (
                    ("target", target_tokens),
                    ("instrument", instrument_tokens),
                    ("context", context_tokens),
                )
                if words
            },
        )
        others: list[ParsedCommand] = []
        rest_of = tuple(p for p in problems if p.role != "target")
        for tokens in parts[1:]:
            lost: list[ParseProblem] = []
            thing = self._resolve_phrase("target", tokens, view, lost, scope)
            others.append(replace(
                command,
                target=thing,
                problems=(*lost, *rest_of),
                words={**command.words, "target": " ".join(tokens)},
            ))
        return replace(command, others=tuple(others))

    def _next_order(
        self, tokens: list[str], view: PerceptionView
    ) -> int | None:
        """Return where a conjunction gives way to another order, if it does.

        «take the lamp and go north».  What is said aloud is not looked at,
        and a thing in sight called like a verb is still a thing.
        """
        verb, _ = self._split_verb(tokens)
        known = verb in self._verb_map or tokens[0] in self._directions
        if not known or verb in self._speech_verbs:
            return None
        for at, word in enumerate(tokens[1:-1], start=1):
            if word in self._speech_markers:
                return None
            if word not in self._conjunctions:
                continue
            after = tokens[at + 1:]
            if after[0] in self._directions:
                if len(after) == 1 or after[1] in self._conjunctions:
                    return at
                continue
            if self._split_verb(after)[0] not in self._verb_map:
                continue
            ends = (i for i, w in enumerate(after) if w in self._conjunctions)
            lost: list[ParseProblem] = []
            self._resolve_phrase(
                "target", after[:next(ends, None)], view, lost, _AROUND_FIRST
            )
            if lost:
                return at
        return None

    def _part_quotes(self, tokens: list[str]) -> list[str]:
        """Set apart the signs that open and close what somebody is told.

        Only those that the verb declares in ``address_verbs``: «tell the
        robot "go east"».  The one that closes says nothing and is left out.
        """
        signs = [
            mark for mark in self._address_verbs.get(self._split_verb(tokens)[0], ())
            if not any(ch.isalnum() for ch in mark)
        ] if tokens else []
        if not signs:
            return tokens
        said = " ".join(tokens)
        for sign in signs:
            said = said.replace(sign, f" {sign} ")
        parted = said.split()
        if parted[-1] in signs:
            parted.pop()
        return parted if self._split_addressed(parted) else tokens

    def _split_addressed(
        self, tokens: list[str]
    ) -> tuple[list[str], list[str]] | None:
        """Return who *tokens* address and what they order them, if anyone.

        «robot, go east» or «tell the robot to go east».  What starts with
        any other verb, or a direction, is an order as usual.
        """
        if not tokens:
            return None
        verb, rest = self._split_verb(tokens)
        marks = self._address_marks
        if verb in self._address_verbs:
            tokens, marks = rest, self._address_verbs[verb]
        elif verb in self._verb_map or verb in self._directions:
            return None
        at = next((i for i, word in enumerate(tokens) if word in marks), 0)
        return (tokens[:at], tokens[at + 1:]) if at else None

    def _parse_for(
        self, name: list[str], order: list[str], view: PerceptionView
    ) -> ParsedCommand:
        """Parse *order* as something whoever *name* means has to do."""
        lost: list[ParseProblem] = []
        name = self._strip_stopwords(name)
        subject = self._resolve_phrase(
            "subject", name, view, lost, _AROUND_FIRST
        )

        def told(command: ParsedCommand) -> ParsedCommand:
            return replace(
                command,
                subject=subject,
                problems=(*lost, *command.problems),
                words={**command.words, "subject": " ".join(name)},
                others=tuple(told(other) for other in command.others),
            )

        return told(self.parse(" ".join(order), view))

    def _split_things(
        self, tokens: list[str], view: PerceptionView, scope: list[str]
    ) -> list[list[str]]:
        """Return the phrases that conjunctions join in *tokens*.

        A thing whose own name has the word is still one thing.
        """
        if self._conjunctions.isdisjoint(tokens):
            return [tokens]
        lost: list[ParseProblem] = []
        self._resolve_phrase("target", list(tokens), view, lost, scope)
        if not lost:
            return [tokens]
        parts: list[list[str]] = [[]]
        for token in tokens:
            if token in self._conjunctions:
                parts.append([])
            else:
                parts[-1].append(token)
        return [part for part in parts if part] or [[]]

    def choose(self, raw_text: str, names: Mapping[str, str]) -> str | None:
        """Return the key of the only name that fits *raw_text*."""
        tokens = self._strip_stopwords(_normalize(raw_text).split())
        if not tokens:
            return None
        matches = _best_matches(
            tokens, {_normalize(name): key for key, name in names.items()}
        )
        return matches[0] if len(matches) == 1 else None

    # -------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------

    def _split_verb(self, tokens: list[str]) -> tuple[str, list[str]]:
        """Return the verb *tokens* start with, and the rest.

        The last words of a verb of several may also close the command:
        «turn on the lamp» and «turn the lamp on».
        """
        for words in self._verb_phrases:
            verb = self._verb_map[" ".join(words)]
            size = len(words)
            if tokens[:size] == words:
                return verb, tokens[size:]
            particle = words[1:]
            if (
                len(tokens) > size
                and tokens[0] == words[0]
                and tokens[-len(particle):] == particle
            ):
                return verb, tokens[1:-len(particle)]
        return self._verb_map.get(tokens[0], tokens[0]), tokens[1:]

    def _strip_stopwords(self, tokens: list[str]) -> list[str]:
        """Remove stopwords from a token list.

        Applied to command/entity phrases ONLY — never to speech text.
        """
        return [t for t in tokens if t not in self._stopwords]

    def _takes(self, kind: str, verb: str) -> bool:
        """Tell whether *verb* takes the complement *kind* is about."""
        return not self._takers[kind] or verb in self._takers[kind]

    def _route_prepositions(
        self, tokens: list[str], verb: str
    ) -> tuple[list[str], list[str], list[str]]:
        """Split tokens into (target, instrument, context) groups.

        CON (and synonyms) route following tokens to instrument.
        A (and synonyms) route following tokens to context.
        The remaining tokens become the target phrase.

        Tokens are processed left-to-right; the first occurrence of a
        preposition captures everything until the other one.
        """
        target: list[str] = []
        instrument: list[str] = []
        context: list[str] = []
        with_words = (
            self._instrument_preps
            if self._takes("instrument_verbs", verb) else frozenset()
        )
        to_words = (
            self._recipient_preps
            if self._takes("recipient_verbs", verb) else frozenset()
        )

        # Determine the first preposition index (CON or A)
        i = 0
        n = len(tokens)

        while i < n:
            token = tokens[i]
            if token in with_words:
                # Everything after CON until A is instrument, another CON too
                i += 1
                while i < n and tokens[i] not in to_words:
                    instrument.append(tokens[i])
                    i += 1
                continue
            elif token in to_words:
                # Everything after A is context (to end, or until CON)
                i += 1
                while i < n and tokens[i] not in with_words:
                    context.append(tokens[i])
                    i += 1
                continue
            else:
                target.append(token)
                i += 1

        return target, instrument, context

    def _resolve_phrase(
        self,
        role: str,
        tokens: list[str],
        view: PerceptionView,
        problems: list[ParseProblem],
        scope: list[str],
    ) -> str | None:
        """Resolve a token phrase to an entity_id.

        *scope* says where to look, ``"around"`` and ``"carried"``: between
        two equally good matches, the place named first wins.

        Returns:
            - ``entity_id`` if exactly one entity matches.
            - Raw phrase (joined tokens) if no match or ambiguous.
            - ``None`` if *tokens* is empty.

        A phrase left unresolved is noted in *problems*.
        """
        if not tokens:
            return None

        phrase = " ".join(tokens)
        if phrase in self._pronouns:
            for thing in (*view.around, *view.carried):
                if thing.entity_id == view.mentioned:
                    tokens[:] = thing.name.split()  # how it is told back
                    return thing.entity_id
            problems.append(
                ParseProblem("not_in_scope", role, phrase, nobody=True)
            )
            return phrase
        if self._takes_first:
            named = _first_match(tokens, scope, view)
            if named is None:
                problems.append(
                    ParseProblem("not_in_scope", role, phrase, nobody=True)
                )
            return named or phrase

        # Normalized name → entity_id; the first of two equal names wins.
        around: dict[str, str] = {}
        carried: dict[str, str] = {}
        here = (*view.around, view.protagonist) if view.protagonist else ()
        for thing in here:
            around.setdefault(_normalize(thing.name), thing.entity_id)
        for thing in view.carried:
            carried.setdefault(_normalize(thing.name), thing.entity_id)
        places = {"around": around, "carried": carried}
        candidates: dict[str, str] = {}
        for place in reversed(scope):
            candidates |= places[place]

        aliases = {
            place: [
                (_normalize(alias), thing.entity_id)
                for thing in things for alias in thing.aliases
            ]
            for place, things in (("around", here), ("carried", view.carried))
        }
        matches = _best_matches(
            tokens, candidates, [aliases[place] for place in scope]
        )
        if len(matches) == 1:
            return matches[0]
        problems.append(
            ParseProblem("ambiguous", role, phrase, tuple(matches))
            if matches
            # What lies outside a narrow scope may well have it for an id.
            else ParseProblem(
                "not_in_scope", role, phrase, nobody=len(scope) == 1
            )
        )
        return phrase


# ---------------------------------------------------------------------------
# Name matching (the Equals algorithm of the original Fortaleza)
# ---------------------------------------------------------------------------


def _first_match(
    tokens: list[str], scope: list[str], view: PerceptionView
) -> str | None:
    """Return the first thing *tokens* fit, as the original Fortaleza did.

    Each place of *scope* is searched in the order things are listed: the
    exact name first, then any name with every word.  A passage is returned
    by its name, which is how a command refers to it.
    """
    passages = {passage.entity_id for passage in view.passages}
    places = {"around": view.sight, "carried": view.carried}
    for place in scope:
        names = [
            (_normalize(name), thing)
            for thing in places[place] for name in (thing.name, *thing.aliases)
        ]
        for name, thing in (
            *((n, t) for n, t in names if n.split() == tokens),
            *((n, t) for n, t in names if set(tokens) <= set(n.split())),
        ):
            if thing.entity_id in passages:
                return name
            return thing.entity_id
    return None


def _best_matches(
    tokens: list[str],
    names: dict[str, str],
    aliases: Iterable[list[tuple[str, str]]] = (),
) -> list[str]:
    """Return the ids whose name fits *tokens* best; several when tied.

    *names* maps normalized names to ids; *aliases* are the other names of
    each place, in the order to search.  The exact name wins, then the exact
    alias; otherwise the shortest of the names that contain every word.
    """
    phrase = " ".join(tokens)
    exact = names.get(phrase)
    if exact is not None:
        return [exact]
    known = list(names.items())
    for place in aliases:
        called = dict.fromkeys(eid for alias, eid in place if alias == phrase)
        if called:
            return list(called)
        known += place
    lengths: dict[str, int] = {}
    for name, eid in known:
        words = set(name.split())
        if set(tokens) <= words:
            lengths[eid] = min(len(words), lengths.get(eid, len(words)))
    shortest = min(lengths.values(), default=0)
    return [eid for eid, length in lengths.items() if length == shortest]


# ---------------------------------------------------------------------------
# Vocabulary conversion helper
# ---------------------------------------------------------------------------


def _vocabulary_to_dict(v: Vocabulary) -> dict:
    """Convert a Vocabulary dataclass to the internal dict format."""
    return {
        "language": v.language,
        "verbs": {k: list(w) for k, w in v.verbs.items()},
        "stopwords": list(v.stopwords),
        "prepositions": {k: list(w) for k, w in v.prepositions.items()},
        "speech_markers": list(v.speech_markers),
        "speech_verbs": list(v.speech_verbs),
        "all_words": list(v.all_words),
        "carried_first_verbs": list(v.carried_first_verbs),
        "name_choice": v.name_choice,
        "scopes": {k: list(w) for k, w in v.scopes.items()},
        "speaking_verbs": list(v.speaking_verbs),
        "instrument_verbs": list(v.instrument_verbs),
        "recipient_verbs": list(v.recipient_verbs),
        "strip_speech": v.strip_speech,
        "directions": {k: list(w) for k, w in v.directions.items()},
        "movement_verbs": list(v.movement_verbs),
        "pronouns": list(v.pronouns),
        "conjunctions": list(v.conjunctions),
        "except_words": list(v.except_words),
        "address_marks": list(v.address_marks),
        "address_verbs": {k: list(w) for k, w in v.address_verbs.items()},
        "loose_orders": v.loose_orders,
    }
