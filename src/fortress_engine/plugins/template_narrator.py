"""TemplateNarrator — data-driven narrator with configurable templates.

Follows narrator-template-v1 spec and TDD §4.16.
Dispatches exactly nine events: entity_entered, action_output, error_output,
episode_completed, game_over, system_message, entity_described, entity_examined,
inventory_listed. Uses payload keys, event descriptions, then
deterministic fallbacks. Unrelated events return None.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import TYPE_CHECKING

from fortress_engine.plugins.narrator_interface import NarratorInterface

if TYPE_CHECKING:
    from fortress_engine.events.event_bus import EventBus
    from fortress_engine.events.event_types import EngineEvent
    from fortress_engine.engine.perception import PerceptionView


# ---------------------------------------------------------------------------
# Default Spanish messages — code-driven dispatch (design.md table)
# ---------------------------------------------------------------------------

DEFAULT_SPANISH_MESSAGES: dict[str, str] = {
    # --- error_output codes ---
    "error_output.parser_error": "No entiendo ese comando.",
    "error_output.no_action": "No entiendes cómo hacer '{verb}' aquí.",
    "error_output.needs_target": "Falta decir qué quieres {verb}.",
    "error_output.wrong_target": "No puedes hacer eso con {target}.",
    "error_output.needs_context": "Falta decir a quién o dónde.",
    "error_output.wrong_context": "Con {context} eso no funciona.",
    "error_output.needs_instrument": "Falta decir con qué.",
    "error_output.wrong_instrument": "{instrument} no sirve para eso.",
    "error_output.not_now": "Ahora mismo no puedes hacer eso.",
    "error_output.empty": "¿Qué quieres hacer?",
    "error_output.unknown_verb": "No conozco la palabra «{phrase}».",
    "error_output.not_in_scope": "No ves «{phrase}» por aquí.",
    "error_output.ambiguous": "¿A cuál te refieres: {candidates}?",
    "error_output.blocked": "No puedes ir por ahí.",
    "error_output.no_repository": "Guardar no está disponible.",
    "error_output.invalid_slot": "Ranura inválida. Use 1, 2 o 3.",
    "error_output.save_failed": "No se pudo guardar la partida: {reason}",
    "error_output.save_incompatible": (
        "Esa partida se guardó con otra versión del juego."
    ),
    "error_output.load_failed": "No se pudo cargar la partida: {reason}",
    "error_output.missing_slot": "No hay partida guardada en la ranura {slot}.",
    "error_output.invalid_protagonist": "No se encuentra a '{name}'.",
    "error_output.operator_failed": "No puedes hacer eso.",
    "error_output.text_closed": "{passage_name} está cerrada.",
    "error_output.text_rejected": "{passage_name} sigue cerrada.",
    "error_output.riddle": "{question}",
    "error_output.riddle_rejected": "{question}",
    "error_output.already_open": "{passage_name} ya está abierta.",
    "error_output.nothing_to_move": "No tienes nada.",
    "error_output.requires_item": "No puedes pasar por {passage_name} aún.",
    "error_output.forbids_item": "{passage_name} está sellada.",
    "error_output.requires_flag": "No puedes pasar por {passage_name} aún.",
    "error_output.forbids_flag": "{passage_name} está sellada.",
    "error_output.condition": "No puedes pasar por {passage_name} aún.",
    "error_output.not_portable": "Usted no puede cargar con eso.",
    "error_output.too_heavy": "Sería demasiado peso.",
    "error_output.no_room": "No cabe.",
    "error_output.entity_not_found": "No se encuentra.",
    "error_output.entity_not_in_container": "No está donde lo buscas.",
    "error_output.inside_itself": "Nada cabe dentro de sí mismo.",
    "error_output.container_not_found": "No se encuentra el destino.",
    "error_output.transform_component_missing": "No puedes hacer eso.",
    "error_output.not_a_number": "No puedes hacer eso.",
    "error_output.combine_inputs_missing": "Faltan objetos para combinar.",
    "error_output.teleport_entity_not_found": "No se encuentra.",
    "error_output.teleport_anchor_not_found": "No puedes ir ahí.",
    "error_output.unknown_operator": "No puedes hacer eso.",
    "error_output.unhandled_operator": "No puedes hacer eso.",
    # --- system_message codes ---
    "system_message.passage_opened": "{passage_name} se abre.",
    "system_message.undo_offered": "(Escribe {undo} para volver atrás.)",
    "system_message.farewell": "¡Adiós!",
    "system_message.game_saved": "Partida guardada en la ranura {slot}.",
    "system_message.game_loaded": "Partida cargada de la ranura {slot}.",
    "system_message.turn_undone": "Deshecho: «{command}».",
    "error_output.nothing_to_undo": "No hay nada que deshacer.",
    "error_output.no_hint": "No hay pistas para este momento.",
    "error_output.no_saves": "No hay partidas guardadas.",
    "error_output.saves_unreadable": "No se pueden leer las partidas guardadas.",
    "system_message.save_slot": "Ranura {slot}: {episode_name}, turno {turn_number} ({date}).",
    "system_message.save_slot_outdated": "Ranura {slot}: de otra versión del mundo, no se puede cargar.",
    "system_message.protagonist_switched": "Ahora controlas a {name}.",
    "system_message.protagonists_listed": "Grupo: {names}.\n{places}",
    "system_message.party_active": "Controlas a {name}, en {location_name}.",
    "system_message.party_member": "{name} está en {location_name}.",
    "system_message.progress": "Has visitado {visited} de {total} lugares.",
    # Told only by the worlds that write them:
    #   error_output.closed_on_crossing   walking into a closed passage
    #   system_message.text_spoken        words said to open something
    #   system_message.riddle_solved      before passage_opened
    #   system_message.passage_one_way    before passage_opened
}

# ---------------------------------------------------------------------------
# Default templates (7 keys — error_output + system_message now use the
# messages dispatch above)
# ---------------------------------------------------------------------------

_DEFAULT_TEMPLATES: dict[str, str] = {
    "entity_entered": "Entras en {entity_name}.",
    "action_output": "{text}",
    "about_each": "{name}: {text}",
    "episode_started": "{episode_name}\n{description}",
    "episode_completed": "{victory_text}",
    "game_completed": "Has completado la aventura.",
    "game_over": "Fin del juego.",
    "entity_described": "{description}",
    "entity_examined": "{description}",
    "inventory_listed": "Tienes: {items}.",
    "inventory_empty": "No tienes nada.",
}

# ---------------------------------------------------------------------------
# Fallback text when payload keys are missing
# ---------------------------------------------------------------------------

_FALLBACK_TEXT: dict[str, str] = {
    "entity_entered": "Entras en una nueva ubicación.",
    "action_output": "Hecho.",
    "error_output": "Ha ocurrido un error.",
    "episode_completed": "Episodio completado.",
    "game_over": "Fin del juego.",
    "system_message": "Mensaje del sistema.",
    "entity_described": "No ves nada especial.",
    "entity_examined": "No ves nada especial.",
}

# ---------------------------------------------------------------------------
# The nine event types this narrator handles
# ---------------------------------------------------------------------------

_TEMPLATE_EVENTS: tuple[str, ...] = (
    "entity_entered",
    "action_output",
    "error_output",
    "episode_started",
    "episode_completed",
    "game_completed",
    "game_over",
    "system_message",
    "entity_described",
    "entity_examined",
    "inventory_listed",
    "game_saved",
    "game_loaded",
    "turn_undone",
    "hint_given",
    "saves_listed",
    "protagonist_switched",
    "protagonists_listed",
    "passage_opened",
    "text_spoken",
    "progress_shown",
)


# Why nothing answered: what a parser may report (tdd.md §3.7) and what the
# closest action was missing (§4.2).
_NO_ACTION_REASONS: tuple[str, ...] = (
    "empty", "unknown_verb", "not_in_scope", "ambiguous",
    "needs_target", "wrong_target", "needs_context", "wrong_context",
    "needs_instrument", "wrong_instrument", "not_now",
)


def _with_capitals(data: Mapping[str, object]) -> dict[str, object]:
    """Add ``{NAME}``, in capitals, for every text ``{name}`` of *data*."""
    return {
        **{k.upper(): v.upper() for k, v in data.items() if isinstance(v, str)},
        **data,
    }


class TemplateNarrator(NarratorInterface):
    """Data-driven narrator that uses templates for nine event types.

    Accepts optional *templates* dict that overrides any default template.
    Each template may contain ``{key}`` placeholders that are filled from
    the event payload or fallback text.

    ``initialize(event_bus)`` subscribes to the nine supported event types
    and is idempotent.
    """

    def __init__(
        self,
        language: str = "es",
        templates: dict[str, str] | None = None,
        messages: dict[str, str] | None = None,
        greetings: dict[int, str] | None = None,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        super().__init__(language)
        self._templates = dict(_DEFAULT_TEMPLATES)
        if templates:
            self._templates.update(templates)
        self._messages = dict(DEFAULT_SPANISH_MESSAGES)
        if messages:
            self._messages.update(messages)
            # A world with its own "I don't understand" keeps saying it until
            # it writes the more precise messages too.
            own = messages.get("error_output.no_action")
            for code in _NO_ACTION_REASONS:
                key = f"error_output.{code}"
                if own and key not in messages:
                    self._messages[key] = own
        # Said when an episode starts: the text of the last hour reached.
        self._greetings = sorted((greetings or {}).items())
        self._clock = clock
        self._initialized = False

    # ------------------------------------------------------------------
    # ABC properties
    # ------------------------------------------------------------------

    @property
    def language(self) -> str:
        """Return the language code for this narrator instance."""
        return self._language

    @property
    def faithful(self) -> bool:
        """The texts are the world's own."""
        return True

    # ------------------------------------------------------------------
    # Event subscription
    # ------------------------------------------------------------------

    def initialize(self, event_bus: EventBus) -> None:
        """Subscribe to the nine template event types (idempotent)."""
        if self._initialized:
            return
        self._initialized = True

        for ev_type in _TEMPLATE_EVENTS:
            event_bus.subscribe(ev_type, self._bus_handler)

    def _bus_handler(self, event: EngineEvent) -> None:
        """Bus-side handler — discards return value; subscribers are
        fire-and-forget."""
        _ = self.handle_event(event, None)  # type: ignore[arg-type]

    # ------------------------------------------------------------------
    # Event dispatch
    # ------------------------------------------------------------------

    def narrates(self, event_type: str) -> bool:
        """Tell whether there is a handler for *event_type*."""
        return event_type in _DISPATCH

    def handle_event(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str | None:
        """Dispatch *event* to the appropriate handler.

        Returns:
            Formatted text for one of the nine supported types,
            or ``None`` for unrelated/unknown event types.
        """
        handler_name = _DISPATCH.get(event.type)
        if handler_name is None:
            return None
        text = getattr(self, handler_name)(event, view)
        about = event.payload.get("about")
        if text and about:
            return self._templates["about_each"].format(name=about, text=text)
        return text

    # ------------------------------------------------------------------
    # Handlers — one per event type
    # ------------------------------------------------------------------

    def _handle_entity_entered(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str | None:
        payload = event.payload
        entity_name = payload.get("entity_name")
        if not self._templates["entity_entered"]:
            return None  # the world leaves arrivals untold
        if entity_name:
            text = self._templates["entity_entered"].format(entity_name=str(entity_name))
        else:
            text = _FALLBACK_TEXT["entity_entered"]
        return text

    def _handle_action_output(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        text = event.payload.get("text")
        if text:
            return self._templates["action_output"].format(text=str(text))
        return _FALLBACK_TEXT["action_output"]

    def _handle_error_output(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        code = event.payload.get("error_code", "")
        data = event.payload.get("data", {}) or {}
        if data.get("refusal"):
            return str(data["refusal"])
        if code == "blocked":
            code = data.get("gate_code") or code
            on_crossing = self._messages.get("error_output.closed_on_crossing")
            if code == "text_closed" and data.get("crossing") and on_crossing:
                code = "closed_on_crossing"
            elif code == "text_closed":
                # A closed passage that asks a question lets the player hear it.
                kind = "riddle" if data.get("question") else "text"
                if data.get("said_text"):
                    code = f"{kind}_rejected"
                elif kind == "riddle":
                    code = kind
        elif code == "operator_failed":
            code = data.get("op_code") or code
        if "passage_name" in data:
            data = {
                **data,
                "passage_name": str(data["passage_name"]).replace("_", " "),
            }
        if "candidates" in data:
            data = {**data, "candidates": ", ".join(data["candidates"])}
        key = f"error_output.{code}"
        template = self._messages.get(key) or _FALLBACK_TEXT["error_output"]
        try:
            return template.format(**_with_capitals(data))
        except (KeyError, IndexError, ValueError):
            return template  # deterministic fallback, no crash

    def _handle_episode_completed(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        victory_text = event.payload.get("victory_text")
        if victory_text:
            return self._templates["episode_completed"].format(victory_text=str(victory_text))
        return _FALLBACK_TEXT["episode_completed"]

    def _handle_episode_started(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        text = self._templates["episode_started"].format(
            episode_name=event.payload.get("episode_name", ""),
            description=event.payload.get("description", ""),
        ).strip()
        hour = self._clock().hour
        greeting = [said for since, said in self._greetings if hour >= since]
        return "\n\n".join([text, *greeting[-1:]])

    def _handle_game_completed(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        return self._templates["game_completed"]

    def _handle_game_over(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        template = self._templates["game_over"]
        reason = event.payload.get("reason")
        if reason and "{" in template:
            template = template.format(reason=str(reason))
        death_message = event.payload.get("death_message")
        return f"{death_message}\n{template}" if death_message else template

    def _handle_system_message(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        code = event.payload.get("code", "")
        data = event.payload.get("data", {}) or {}
        key = f"system_message.{code}"
        template = self._messages.get(key) or _FALLBACK_TEXT["system_message"]
        try:
            return template.format(**data)
        except (KeyError, IndexError, ValueError):
            return template  # deterministic fallback, no crash

    def _handle_entity_described(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        description = event.payload.get("description")
        if description:
            return self._templates["entity_described"].format(description=str(description))
        return _FALLBACK_TEXT["entity_described"]

    def _handle_entity_examined(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        description = event.payload.get("description")
        if description:
            return self._templates["entity_examined"].format(description=str(description))
        return _FALLBACK_TEXT["entity_examined"]

    def _handle_inventory_listed(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        items = event.payload.get("items")
        if items:
            # A world may have a special text for what is left to carry.
            template = self._templates.get(
                f"inventory_listed.{event.payload.get('remaining')}",
                self._templates["inventory_listed"],
            )
            return template.format(**event.payload)
        return self._templates["inventory_empty"]

    # ------------------------------------------------------------------
    # System-command feedback handlers (W4 — wire save/load/switch/group)
    # ------------------------------------------------------------------

    def _handle_game_saved(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        payload = dict(event.payload)
        if "save_slot" in payload and "slot" not in payload:
            payload["slot"] = payload["save_slot"]
        return self._render_system("game_saved", event, payload)

    def _handle_game_loaded(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        payload = dict(event.payload)
        if "save_slot" in payload and "slot" not in payload:
            payload["slot"] = payload["save_slot"]
        return self._render_system("game_loaded", event, payload)

    def _handle_hint_given(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        return str(event.payload["text"])

    def _handle_saves_listed(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        lines = []
        for save in event.payload["saves"]:
            when = datetime.fromisoformat(save["saved_at"]).astimezone()
            code = "save_slot" if save["loadable"] else "save_slot_outdated"
            lines.append(self._render_system(
                code, event, {**save, "date": when.strftime("%d/%m/%Y %H:%M")}
            ))
        return "\n".join(lines)

    def _handle_turn_undone(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        return self._render_system("turn_undone", event)

    def _handle_protagonist_switched(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        return self._render_system("protagonist_switched", event)

    def _handle_passage_opened(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str | None:
        # Crossing already tells the story of a passage opened on the way.
        if event.payload.get("crossing", True):
            return None
        name = str(event.payload.get("passage_name", "")).replace("_", " ")
        payload = {**event.payload, "passage_name": name}
        codes = [
            code
            for code, applies in (
                ("riddle_solved", payload.get("riddle")),
                ("passage_one_way", payload.get("one_way")),
            )
            if applies and f"system_message.{code}" in self._messages
        ]
        return "\n".join(
            self._render_system(code, event, payload)
            for code in (*codes, "passage_opened")
        )

    def _handle_text_spoken(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str | None:
        if "system_message.text_spoken" not in self._messages:
            return None
        return self._render_system("text_spoken", event)

    def _handle_progress_shown(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        return self._render_system("progress", event)

    def _handle_protagonists_listed(
        self, event: EngineEvent, view: PerceptionView | None
    ) -> str:
        prots = event.payload.get("protagonists") or []
        names = ", ".join(
            str(p.get("name", "")) for p in prots if p.get("name")
        )
        places = "\n".join(
            self._render_system(
                "party_active" if p.get("status") == "active" else "party_member",
                event,
                p,
            )
            for p in prots
            if p.get("location_name")
        )
        payload = {**event.payload, "names": names, "places": places}
        key = "system_message.protagonists_listed"
        template = self._messages.get(key) or _FALLBACK_TEXT["system_message"]
        try:
            return template.format(**payload).rstrip()
        except (KeyError, IndexError, ValueError):
            return template  # deterministic fallback, no crash

    def _render_system(
        self, code: str, event: EngineEvent, payload: dict | None = None
    ) -> str:
        """Render a system_message.<code> template from the event payload."""
        key = f"system_message.{code}"
        template = self._messages.get(key) or _FALLBACK_TEXT["system_message"]
        data = payload if payload is not None else event.payload
        try:
            return template.format(**_with_capitals(data))
        except (KeyError, IndexError, ValueError):
            return template  # deterministic fallback, no crash


# ---------------------------------------------------------------------------
# Dispatch table (built after class definition to reference bound methods)
# ---------------------------------------------------------------------------

_DISPATCH: dict[str, str] = {
    "entity_entered": "_handle_entity_entered",
    "action_output": "_handle_action_output",
    "error_output": "_handle_error_output",
    "episode_started": "_handle_episode_started",
    "episode_completed": "_handle_episode_completed",
    "game_completed": "_handle_game_completed",
    "game_over": "_handle_game_over",
    "system_message": "_handle_system_message",
    "entity_described": "_handle_entity_described",
    "entity_examined": "_handle_entity_examined",
    "inventory_listed": "_handle_inventory_listed",
    "game_saved": "_handle_game_saved",
    "game_loaded": "_handle_game_loaded",
    "turn_undone": "_handle_turn_undone",
    "hint_given": "_handle_hint_given",
    "saves_listed": "_handle_saves_listed",
    "protagonist_switched": "_handle_protagonist_switched",
    "protagonists_listed": "_handle_protagonists_listed",
    "passage_opened": "_handle_passage_opened",
    "text_spoken": "_handle_text_spoken",
    "progress_shown": "_handle_progress_shown",
}
