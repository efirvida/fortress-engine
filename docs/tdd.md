# TDD — Documento de Diseño Técnico del Motor de Grafo Semántico

**Versión**: 1.0
**Tipo**: Technical Design Document
**Idioma**: Español
**Depende de**: PRD v2.0, GDD v1.0, Event System #13
**Última limpieza**: 2026-10-21 — contradicciones entre PRD/GDD/TDD resueltas contra el código. Decisiones de diseño abiertas: ver epic #99 (https://github.com/efirvida/fortress-engine/issues/99).

---

## 1. Introducción

### 1.1 Propósito y Relación con Otros Documentos

Este documento define **cómo** se implementa el Motor de Grafo Semántico. Es el documento que un desarrollador lee para escribir código Python. Describe la estructura de clases, firmas de métodos, esquemas de base de datos, flujos de ejecución y estrategia de testing.

| Documento | Rol |
|-----------|-----|
| **PRD** (`prd.md`) | Qué construimos, por qué, para quién. Define la visión, alcance y arquitectura conceptual. |
| **GDD** (`gdd.md`) | Puente entre PRD y TDD. Describe el diseño con detalle para diseñadores y desarrolladores. Responde WHAT y WHY. |
| **TDD** (este documento) | **Cómo se implementa.** Estructura de clases Python, esquema SQLite, API de plugins, flujos de carga, testing. Responde HOW. |
| **Event System** (`13-event-system.md`) | Especificación del bus de eventos síncrono, taxonomía de eventos y contratos motor-UI. Referenciado por este TDD. |

### 1.2 Convenciones

- Los nombres de módulos, clases y archivos en este documento son **sugerencias**. El implementador puede ajustarlos siempre que se preserve la arquitectura en capas, las interfaces públicas (métodos y firmas) y la separación de responsabilidades.
- Todas las firmas de métodos usan type hints de Python (PEP 484).
- Las clases de datos del núcleo del motor usan `@dataclass` de stdlib. Pydantic se reserva exclusivamente para validación de archivos YAML durante la carga del mundo.
- Los ejemplos de código asumen Python 3.11+.
- El código del motor se escribe en inglés (nombres de clases, métodos, variables). Los datos del mundo (YAML) y el texto del juego están en el idioma de ese mundo.

### 1.3 El mundo y el motor (normativo)

El motor es una **gramática**; cada juego la usa para decir lo que quiera. Un juego nuevo es una carpeta en `worlds/`, no un cambio en `src/`.

| Capa | Qué decide | Dónde vive |
|---|---|---|
| **Mundo** | Palabras y verbos, acciones, acertijos, puertas, enlaces, textos, idioma, metas | YAML en `worlds/<juego>/` |
| **Biblioteca** | Reglas que varios mundos repiten; son datos y nadie está obligado a usarlas | `stdlib/`, `imports` (§3.2) |
| **Plugins** | Cómo se convierte lo escrito en un comando y un evento en texto | Parser y narrador (§9) |
| **Motor** | Qué se puede *expresar*: papeles, condiciones, operadores, eventos, turnos, partidas | `engine/`, `entities/`, `persistence/` |

El motor no sabe qué significa ningún verbo. Una regla tiene dos mitades, y el mundo escribe las dos: **cuándo** (la clique y `when`) y **qué cambia** (los operadores).

**A1 — No declarado no es imposible.** Que un comando falle porque el mundo no define la palabra o la regla no es un límite del motor. Solo hay un límite cuando no existe forma de escribirlo, y eso se demuestra con un mundo diminuto y el parser real.

**A2 — Dónde va cada cosa.** Se elige la primera que sirva:

1. **Datos del mundo.** Una regla, una palabra, un mensaje.
2. **Biblioteca**, si es la misma regla en varios mundos.
3. **Plugin**, si solo cambia cómo se lee o cómo se cuenta.
4. **Motor**, si no se puede expresar, o si obliga a repetir la misma regla por cada cosa del mundo.

**A3 — Cómo se amplía el motor.** Con la pieza más pequeña, en este orden: usar un papel que ya existe donde aún no se admite; un parámetro nuevo; una condición nueva; una opción del vocabulario; un dato nuevo del estado. Los cinco operadores no aumentan.

**A4 — Los papeles son simétricos.** Un papel que se puede consultar en una condición (`player`, `@anchor`, `@target`, `@context`, `@instrument`) debería poder usarse en un operador. Donde no sea así, falta una pieza (tabla de abajo).

**A5 — Toda ampliación cumple esto:**

- Su nombre y su explicación no mencionan ningún juego ni nada de él. Si no se puede explicar sin nombrarlo, pertenece al mundo.
- Es opcional, y sin declararla todo sigue como antes: los mundos que existen y sus pruebas no cambian.
- `validate` la comprueba y rechaza lo mal escrito.
- Si guarda algo, vive en `WorldState`: se serializa, se deshace y se reconstruye desde el log.
- Los robots (`solve`, el explorador, `audit-graph`) la entienden o la declaran no soportada.
- Se prueba en un mundo diminuto que **no** es el juego que la pidió, y se documenta aquí en el mismo commit.

**A6 — Señales de que se está rompiendo la arquitectura:** un nombre propio, un verbo concreto o un `Entity.type` en una decisión del motor; una opción que solo entiende un juego; un sexto operador; ejecutar código del mundo.

#### Qué falta hoy

Comprobado con mundos diminutos sobre la versión 1.0.0. Al ampliar el motor se quita la fila.

| Lo que no se puede expresar | Mientras tanto | Pieza que falta |
|---|---|---|
| Ver lo que hay dentro de algo sin poder tocarlo (una urna de cristal) | Tenerlo al alcance y una regla que se niegue | Un componente como `reach_inside`, solo para ver |
| Que una regla abra un pasaje cerrado | Una bandera y `requires_flag` en el pasaje | Un operador `FLAG` que acepte un pasaje, o su equivalente |

**Lo que no es gramática.** Dos piezas no añaden nada que un mundo pueda decir, y por eso no están en la tabla: la caché de episodios (`cache=` en `build_session` y `EntityLoader`, apagada si no se pide; se descarta sola cuando cambian el mundo o el código que lo lee) y `fortress_engine.bench`, que juega un mundo cualquiera a ciegas y cuenta cómo fue. Ninguna conoce un juego ni cambia una partida.

**Deuda conocida.** Un resto de Fortaleza sigue en el código y no debe imitarse: el vocabulario por defecto del parser clásico, que es el suyo.

---

## 2. Estructura del Proyecto Python

```
fortress-engine/
├── pyproject.toml
├── README.md
├── src/
│   └── fortress_engine/
│       ├── __init__.py
│       ├── engine/
│       │   ├── __init__.py
│       │   ├── orchestrator.py
│       │   ├── graph.py
│       │   ├── state.py
│       │   ├── operators.py
│       │   ├── conditions.py
│       │   ├── goal_evaluator.py
│       │   └── episode_manager.py
│       ├── entities/
│       │   ├── __init__.py
│       │   ├── entity.py
│       │   ├── components.py
│       │   └── loader.py
│       ├── events/
│       │   ├── __init__.py
│       │   ├── event_bus.py
│       │   └── event_types.py
│       ├── persistence/
│       │   ├── __init__.py
│       │   ├── repository.py
│       │   ├── sqlite_repository.py
│       │   ├── event_log.py
│       │   └── models.py
│       ├── plugins/
│       │   ├── __init__.py
│       │   ├── parser_interface.py
│       │   ├── narrator_interface.py
│       │   ├── classic_parser.py
│       │   └── template_narrator.py
│       ├── bench.py          # un mundo jugado a ciegas, y medido (docs/benchmark.md)
│       └── cli/
│           ├── __init__.py
│           └── main.py
├── tests/
│   ├── test_engine/
│   │   ├── test_orchestrator.py
│   │   ├── test_graph.py
│   │   ├── test_operators.py
│   │   └── test_goal_evaluator.py
│   ├── test_entities/
│   │   └── test_loader.py
│   ├── test_events/
│   │   └── test_event_bus.py
│   ├── test_persistence/
│   │   └── test_event_sourcing.py
│   └── test_integration/
│       └── test_walkthrough.py
├── worlds/                           # Mundos pequeños que explican y prueban el motor
│   ├── la_mina/
│   ├── el_faro/
│   └── _test_minimal/
└── docs/                             # Documentación existente
```

### 2.1 Justificación de la Estructura

- **`src/fortress_engine/`** — layout `src/` para evitar importación accidental del código fuente sin instalar. Sigue PEP 517.
- **`engine/`** — núcleo del motor: grafo dual, operadores, estado, orquestador, episodios, goal evaluator. Ningún módulo aquí conoce detalles de UI ni de mundos concretos.
- **`entities/`** — modelo de entidad, validación de componentes, cargador YAML con Pydantic. Separado del motor porque el motor solo consume entidades ya validadas.
- **`events/`** — bus de eventos síncrono y tipos de evento. Implementación según `13-event-system.md`.
- **`persistence/`** — repositorio abstracto, implementación SQLAlchemy/SQLite, event sourcing log, ORM models. Acceso exclusivo a través de la interfaz `WorldStateRepository`.
- **`plugins/`** — interfaces ABC para parser y narrador, implementaciones V1 (clásico y plantillas). Plugins futuros (IA) se agregan aquí.
- **`cli/`** — punto de entrada para terminal. Lee stdin, escribe stdout.
- **`fortress-games`** — repositorio aparte (<https://github.com/efirvida/fortress-games>) con los juegos: La Fortaleza y Zork, cada uno con su mundo, sus pruebas, su licencia y su aspecto en la TUI. En este documento, `fortress-games/…` es una ruta de ese repositorio. Estructura multi-archivo por entidad según PRD 7.5 y GDD 3.1.

---

## 3. Modelo de Datos (Clases Python)

### 3.1 Entity

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass
class Entity:
    entity_id: str
    type: str                      # string opaco definido por el creador del mundo (el motor no lo valida)
    name: str
    components: dict[str, Any]     # key-value component dictionary
    spatial_anchor: str | None     # entity_id of container, or None (null = destroyed/limbo)
```

**Notas de implementación**:
- `spatial_anchor == None` es el estado "destruido" o "en limbo" (ver patrón Limbo Room, PRD 4.3).
- No hay herencia de clases para tipos de entidad. El comportamiento se define por componentes y por Hiper-Aristas (ver PRD 4.1 y GDD 2.1).
- `Entity.type` es un string opaco que pertenece al creador del mundo (p. ej. `"item"`, `"room"`, `"npc"`). El motor nunca lo valida, enumera ni ramifica sobre él.

### 3.2 HyperEdge

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass
class Clique:
    """Clique de Participación de una Hiper-Arista (PRD 4.3, GDD 2.3)."""
    subject: str | None           # entity_id del ejecutor; "player" = protagonista activo
    verb: str                     # verbo que dispara esta Hiper-Arista
    target: str | None            # entity_id del objetivo; "*" = any
    instrument: str | None        # instrumento que el comando debe NOMBRAR; "*" = cualquiera; None = sin restricción
    context: str | None           # entidad contextual que el comando debe NOMBRAR (ej: destinatario); "*" = cualquiera
    instrument_not: str | None    # el instrumento NOMBRADO no debe ser este entity_id
    instrument_any: bool = False  # True = el instrumento NOMBRADO puede ser cualquier ítem portable del inventario
    flag: str | None = None       # requiere bandera activa para formar clique
    flag_not: str | None = None   # requiere bandera inactiva para formar clique
    location: str | None = None   # anchor en el que debe estar el sujeto (T9)
    carries: str | None = None    # entidad que el sujeto debe llevar, la nombre o no (T9)
    component: dict[str, str] | None = None  # {component_name: expected_value} — predicado de componente


@dataclass
class HyperEdge:
    """Hiper-Arista: acción reificada en el Grafo Micro (PRD 4.3, GDD 2.3)."""
    hyper_edge_id: str
    name: str                     # nombre descriptivo humano (debugging)
    priority: int                 # mayor = se evalúa primero; en YAML es opcional (0)
    clique: Clique                # Clique de Participación requerida
    operators: list[dict[str, Any]]  # secuencia de operadores atómicos (dicts, se castean a tipos concretos al ejecutar)
    output: str | None            # texto emitido como action_output al ejecutarse
    when: list                    # más condiciones, todas obligatorias (§4.5)
    time_passes: bool | int = True  # si después actúan las reglas de turno (T11)
    refusal: str | None = None    # lo que se dice si los operadores no pueden ejecutarse
    asks: str | None = None       # el output es una pregunta: palabra entre la orden y la respuesta (E11)
```

**Notas de implementación**:
- `subject == "player"` es un valor especial: el motor lo resuelve al `active_protagonist_id` en tiempo de validación. Cualquier otro valor se interpreta como un `entity_id` literal.
- `target == "*"` e `instrument == "*"` son comodines: matchean cualquier entidad del tipo esperado en la room o inventario.
- **Binding wildcard de operadores**: un operador con `entity: "*"` en una Hiper-Arista cuyo clique matcheó por wildcard se une al `entity_id` concreto que el jugador nombró. Ejemplo: el edge genérico `dejar <item>` con `target: "*"` y operador `TRANSFER entity: "*" from_container: "hero" to_container: "@anchor"` mueve el item exacto que el jugador dijo. Si no hay target resuelto, el operador queda sin cambios y falla con `entity_not_found` (nunca crashea).
- **Lo que nombra el comando**: `@target`, `@context` y `@instrument` valen en cualquier campo de un operador que guarde una entidad. Así `TRANSFER entity: "*" from_container: player to_container: "@context"` mete lo que sea en lo que sea. `validate` los rechaza si la clique no garantiza que haya alguien en ese papel, y en las reglas `@tick`, metas y efectos sin comando.
- Nada puede acabar dentro de sí mismo, ni a través de otras cosas: el `TRANSFER` falla con `inside_itself`. Con `@all`, el destino no forma parte de «todo».
- **Lo que cabe.** Cualquier entidad con `max_weight` admite dentro hasta ese peso, contando lo que ya contiene; si no cabe, el `TRANSFER` falla con `no_room`. Sin `max_weight` cabe todo. Dárselo a otro protagonista no mira su límite: solo cuenta el del que está activo. `validate` rechaza un `weight` o un `max_weight` que no sea un número.
- El orden lo decide la regla E5 (§4.2): primero `priority`, después lo específica que es cada regla. Esto reemplaza la lógica `if/else` (PRD 4.3): basta con definir varias Hiper-Aristas con el mismo par `(verb, target)`.
- `operators` se almacena como `list[dict]` en el dataclass porque los datos vienen de YAML. El motor los convierte a los tipos concretos (`TransferOp`, `TransformOp`, etc.) al ejecutarlos.

**Bibliotecas de acciones.** `imports` en `world.yaml` añade a todos los episodios las Hiper-Aristas de otras carpetas, para no reescribir lo básico en cada mundo:

- `std/<nombre>` es una biblioteca que viene con el motor (`src/fortress_engine/stdlib/`). Son datos y nadie está obligado a usarlos. `std/es` trae mirar, examinar, tomar y dejar. Cualquier otro nombre es una ruta relativa al mundo.
- Las acciones de `std` tienen prioridad −1: cualquiera del mundo que encaje va antes (E5, §4.2). Para sustituir una del todo se define otra con el mismo `hyper_edge_id`; entre bibliotecas gana la primera.
- Lo importado forma parte del mundo: `validate` lo comprueba y cuenta en su huella, que distingue una versión del mundo de otra (§4.11).

### 3.3 MacroEdge

```python
from dataclasses import dataclass

@dataclass
class MacroEdge:
    """Arista del Grafo Macro: conexión entre anchors (PRD 4.2, GDD 2.2).

    Los predicados son GENÉRICOS y se evalúan de forma uniforme; NO existe
    connection_type. El creador del mundo decide la semántica según qué
    predicados defina. Una arista sin predicados siempre es transitable.
    """
    macro_edge_id: str
    from_anchor: str                 # entity_id del anchor origen
    to_anchor: str                   # entity_id del anchor destino
    direction: str                   # "bidirectional" | "unidirectional"
    passage_name: str                # nombre que el parser usa para matchear comandos de movimiento
    passage_description: str = ""    # texto mostrado al examinar el pasaje
    # Predicados genéricos — semántica decidida por el creador del mundo
    question: str | None = None      # texto de acertijo (narración, no se evalúa)
    requires_text: str | None = None # texto que el jugador debe decir para desbloquear (password/riddle)
    requires_item: str | None = None # ítem que debe estar en el inventario (danger)
    forbids_item: str | None = None  # ítem que NO debe estar en el inventario (danger_inverse)
    requires_flag: str | None = None # bandera que debe estar activa (conditional)
    forbids_flag: str | None = None  # bandera que debe estar inactiva/ausente (conditional)
    death_message: str | None = None # fatal si un predicado falla; si no → bloqueado
    refusal: str | None = None       # lo que se dice al bloquear, en vez del mensaje general
    crossing_text: str | None = None # se narra al cruzar (T10)
    revealed_by: str | None = None   # bandera que hace aparecer el pasaje (T10)
    when: list = field(default_factory=list)  # más condiciones (§4.5)
    open: bool = True                # estado INICIAL del pasaje; False = cerrado
    position: int | None = None      # lugar en la lista de lo que se ve (§4.4)
```

**Notas de implementación**:
- Las aristas con `requires_text` arrancan con `open: False`. Se abren cuando el jugador dice el texto correcto y el resto de predicados se cumple (regla E1, §3.5) (coincidencia insensible a mayúsculas y tildes).
- Con `open: False` y sin `requires_text`, el pasaje está cerrado pero sin llave: abrirlo o cruzarlo lo abre.
- La arista es inmutable después de la carga. Los pasajes abiertos durante la partida viven en `WorldState.opened_passages`.
- **Propagación bidireccional**: el loader expande cada arista `bidirectional` en una copia `<id>_reverse` (dirección opuesta, misma `passage_name`). Es la MISMA puerta vista desde ambos lados: abrir un lado abre también toda arista con el mismo `passage_name` en sentido opuesto.
- `refusal` es la frase propia del pasaje cuando lo bloquea un ítem, una bandera o `when`. No vale para la gate de texto ni si hay `death_message`. Viaja en `data.refusal` y sale tal cual.
- `death_message` es el único discriminador entre fatal y bloqueado; el motor nunca interpreta nombres de tipos de conexión.

### 3.4 Operators

```python
from dataclasses import dataclass
from typing import Any, Union

@dataclass
class TransferOp:
    """TRANSFER: Mueve una entidad de un contenedor a otro (PRD 4.4, GDD 2.4)."""
    type: str = "TRANSFER"
    entity: str                              # entity_id a mover
    from_container: str | None = None        # contenedor origen (None = limbo/spawn)
    to_container: str | None = None          # contenedor destino (None = destruir)


@dataclass
class TransformOp:
    """TRANSFORM: Cambia un componente de una entidad (PRD 4.4, GDD 2.4)."""
    type: str = "TRANSFORM"
    entity: str                              # entity_id a transformar
    component: str                           # nombre del componente a modificar
    old_value: Any                           # valor esperado actual (validación previa)
    new_value: Any                           # nuevo valor a establecer
    add: int | float | None = None           # en vez de lo anterior: cuánto sumar al número que haya


@dataclass
class CombineOp:
    """COMBINE: Destruye entradas y produce una entidad de salida (PRD 4.4, GDD 2.4)."""
    type: str = "COMBINE"
    input_entities: list[str]                # entity_ids de las entradas (se destruyen)
    output_entity: str                       # entity_id de la salida (debe existir, típicamente en _limbo)


@dataclass
class FlagOp:
    """FLAG: Establece o limpia una bandera global (PRD 4.4, GDD 2.4)."""
    type: str = "FLAG"
    flag: str                                # nombre de la bandera
    value: FlagValue = False                 # valor a establecer: bool, número o texto
    add: int | float | None = None           # en vez de value: cuánto sumar


@dataclass
class TeleportOp:
    """TELEPORT: Cambia el anclaje espacial de una entidad (PRD 4.4, GDD 2.4)."""
    type: str = "TELEPORT"
    entity: str                              # entity_id a teletransportar
    from_anchor: str | None = None           # anchor de origen (para logging/validación; None si es desde limbo)
    to_anchor: str                           # anchor de destino


Operator = Union[TransferOp, TransformOp, CombineOp, FlagOp, TeleportOp]
```

**Azar.** `FLAG` con `roll: 6` deja en la bandera un número del 1 al 6; no admite `value` ni `add`. Las reglas siguientes lo miran con `flag_compare`: así se escriben un golpe que a veces falla o un personaje que vaga.

**El número que se dice.** En una acción cuya clique pide `@number`, `FLAG` con `value: "@number"` deja en la bandera el número que nombra la orden: una rueda, un volumen, una página. `min` y `max` son opcionales y solo valen ahí; fuera de ellos la acción no se hace y habla su `refusal`. El evento lleva el número, así que reproducir la partida no necesita la orden. `solve` no se inventa números y deja fuera estas acciones.

- Toda la suerte sale de `WorldState.chance`: la misma semilla y las mismas órdenes dan la misma partida. `run` elige una nueva cada vez; `run --seed N` y `build_session(seed=N)` la fijan.
- Se guarda y se deshace con el resto: volver atrás y repetir la orden da el mismo número. El evento `flag_set` lleva el número y la suerte que queda (`chance`), así que reproducir no vuelve a tirar. Una partida guardada antes de la primera tirada no recuerda su semilla.
- Si los operadores de una acción fallan, su tirada no cuenta.
- El solucionador juega con la semilla 0. Que termine una partida demuestra que se puede ganar, no que se gane siempre.

**Contar.** `add` suma (o resta, si es negativo) en vez de fijar un valor, y no admite `value`, `old_value` ni `new_value`. En `FLAG`, una bandera sin fijar vale 0; en `TRANSFORM`, el componente tiene que ser ya un número. Sumar a algo que no es un número, `true` incluido, falla con `not_a_number`. El evento lleva el resultado ya calculado, así que reproducir una partida no vuelve a sumar.

```yaml
operators:
  - { type: FLAG, flag: monedas, add: 5 }
  - { type: TRANSFORM, entity: antorcha, component: aceite, add: -1 }
```

**Notas de implementación**:
- Los operadores se construyen a partir de los `dicts` en `HyperEdge.operators`. El loader YAML produce dicts; el motor los convierte usando una factory function `operator_from_dict(data: dict) -> Operator`.
- La validación de peso en `TransferOp` se aplica solo cuando `to_container` es el `entity_id` del protagonista activo (ver PRD 4.4).
- `entity: "@anchor"` es el lugar mismo donde está el protagonista en ese momento, por ejemplo para un `TRANSFORM` que lo marque como visto.
- Los valores especiales `"@anchor"` en `from_container` y `to_container` se resuelven al `spatial_anchor` actual del protagonista en tiempo de ejecución. Esto permite edges genéricos de `dejar <item>` / `tomar <item>` que operan sobre el anchor donde está el jugador, sin hardcodear un contenedor (ver GDD 2.4).
- `CombineOp.output_entity` debe ser una entidad que existe en el grafo, típicamente con `spatial_anchor: "_limbo"` (ver patrón Limbo Room, GDD 2.4).
- `operator_from_dict` rechaza claves desconocidas con `ValueError`. En `TRANSFER` las claves son `from_container` / `to_container` (`from` / `to` no son válidas).
- Los operadores se ejecutan en secuencia (`TurnOrchestrator._execute_operators`) y la secuencia es atómica (regla T3, §4.1): si un operador falla, el `WorldState` queda como antes del primero y no se emite ningún evento de cambio de estado (#80).

### 3.5 WorldState

```python
from dataclasses import dataclass, field

@dataclass
class WorldState:
    """Estado global del mundo en un instante dado (PRD 4.5, GDD 2.5)."""
    entities: dict[str, 'Entity']                         # entity_id → Entity
    flag_book: dict[str, FlagValue]                       # flag_name → bool, número o texto
    player_controlled_entities: list[str]                 # entity_ids controlables por el jugador
    active_protagonist_id: str                            # protagonista con foco de entrada actual
    current_episode_id: str                               # episodio activo
    turn_number: int = 0                                  # turno actual
    opened_passages: set[str] = field(default_factory=set)  # macro_edge_ids abiertos durante la partida
    arrivals: list[str] = field(default_factory=list)       # lo que cambió de sitio, en orden (§4.4)
    visited: set[str] = field(default_factory=set)          # lugares donde ha estado un protagonista
    chance: str = "0"                                       # de donde sale el azar (§3.4)

    def get_entity(self, entity_id: str) -> 'Entity':
        """Retorna la entidad por ID. Lanza KeyError si no existe."""
        return self.entities[entity_id]

    def set_flag(self, flag: str, value: FlagValue) -> None:
        """Establece una bandera global."""
        self.flag_book[flag] = value

    def get_flag(self, flag: str) -> FlagValue:
        """Retorna el valor de una bandera. False si no existe."""
        return self.flag_book.get(flag, False)

    def to_dict(self) -> dict:
        """Serializa el estado completo a un diccionario JSON-compatible."""
        ...

    @classmethod
    def from_dict(cls, data: dict) -> 'WorldState':
        """Deserializa un diccionario a un WorldState."""
        ...
```

**Reglas de estado (normativas)**. Si el código las contradice, el error está en el código:

- **E1 — El grafo es definición; lo mutable es `WorldState`.** Nada que cambie durante la partida vive en el grafo. Un pasaje está abierto si la arista lo declara (`open: True`) o si su id está en `opened_passages`. `validate_macro_edge` es una consulta pura: indica qué pasajes se abrirían y el orquestador aplica el cambio y emite `passage_opened`, solo si el cruce es válido. Decir el texto correcto sin cumplir los demás predicados no abre nada.
- **E2 — Las Hiper-Aristas son del episodio.** Se registran una vez, indexadas por verbo. La escena la delimita la clique: target, contexto e instrumento deben ser alcanzables. Una acción sin participantes vale en cualquier anchor.
- **E3 — Un episodio no hereda nada implícito.** Al iniciarlo, `entities` contiene solo lo que define ese episodio (más `shared/`), los protagonistas y lo que estos llevan encima tras `carry_over`. Un id repetido entre episodios designa entidades distintas; la única excepción es un ítem transferido, que prevalece sobre el homónimo del episodio nuevo. `opened_passages` se vacía.
- **E4 — Protagonistas.** `carry_over.inventory` se aplica al inventario de todos los protagonistas. Al transicionar, todos aparecen en `start_anchor`. Al iniciar una partida, un protagonista inactivo conserva su anchor si existe en el episodio; si no, aparece en `start_anchor`.

**Notas de implementación**:
- `from_dict()` acepta estados sin `opened_passages`, `arrivals` o `visited` (se interpretan como vacíos).
- `to_dict()` y `from_dict()` son necesarios para comparar estados y para exponer el estado a plugins. Ver PRD 4.5.
- `player_controlled_entities` es siempre una lista, incluso con un solo protagonista. El motor itera sobre esta colección sin asumir singleton (restricción #8 del PRD).
- Las entidades se almacenan en un diccionario plano por `entity_id`. No hay jerarquía de contenedores — el anclaje espacial es un campo de la entidad.

### 3.6 EngineEvent

```python
from dataclasses import dataclass
from uuid import UUID
from typing import Any

@dataclass(frozen=True)
class EngineEvent:
    """Evento inmutable emitido por el motor (Event System 3.1)."""
    event_id: UUID                    # identificador único
    type: str                         # tipo del evento (taxonomía en Event System 2)
    turn_number: int                  # turno en que se emitió
    timestamp: float                  # time.monotonic() para ordenamiento
    payload: dict[str, Any]           # datos específicos del tipo de evento
    protagonist_id: str | None = None # protagonista relacionado (None = global)
    episode_id: str | None = None     # episodio actual
```

**Notas de implementación**:
- `frozen=True`: los eventos son inmutables una vez creados. Crítico para event sourcing.
- `timestamp` usa `time.monotonic()`, no `time.time()`. Ver justificación en Event System 3.1.
- `payload` usa `dict[str, Any]` con contratos implícitos por tipo de evento documentados en Event System 2.

### 3.7 ParsedCommand

```python
from dataclasses import dataclass

@dataclass
class ParsedCommand:
    """Resultado estructurado del parser (PRD 5, GDD 2.5)."""
    subject: str | None             # entity_id del sujeto (normalmente el protagonista activo)
    verb: str                       # verbo en minúsculas y normalizado
    target: str | None              # entity_id del objetivo
    context: str | None = None      # entity_id contextual
    instrument: str | None = None   # entity_id del instrumento
    text: str | None = None         # texto hablado (DICIENDO/RESPONDIENDO)
    problems: tuple[ParseProblem, ...] = ()  # lo que no se entendió, lo más importante primero
    words: dict[str, str]           # lo que se escribió para target, instrument y context
```

**Lo que no se entendió.** Cada `ParseProblem(code, role, phrase, candidates)` dice qué papel del comando falló, con qué palabras y por qué:

| `code` | Significado |
|---|---|
| `empty` | No se escribió nada |
| `unknown_verb` | La primera palabra no es un verbo del vocabulario |
| `not_in_scope` | Nada de lo que hay a mano se llama así |
| `ambiguous` | Varias cosas encajan igual de bien; `candidates` lleva sus ids |

- Son **orientativos**: el parser deja en el campo las palabras del jugador (pueden nombrar un pasaje, que él no conoce) y el motor solo los lee cuando ninguna acción ni pasaje responde al comando. El `error_output` lleva entonces ese `code`, con `phrase` y, si hay varias opciones, sus nombres en `candidates`; sin problemas, el código es el de E6 (§4.2).
- `nobody: True` en un problema asegura que esas palabras no nombran nada, aunque sean el id de algo que está en otra parte. Lo marcan los mundos con alcances o con `name_choice: first` (§4.15).
- `not_in_scope` no distingue lo que está en otra parte de lo que no existe: hacerlo revelaría el mundo.
- El motor añade los pasajes: si uno solo encaja no hay problema, y si varios encajan es `ambiguous`.
- **La respuesta.** Tras un `ambiguous`, la entrada siguiente puede ser solo un nombre («la roja»): si no empieza por un verbo conocido, el motor pide al parser que elija (`choose`) y completa el comando anterior. Cualquier otra entrada, también un comando del sistema, descarta la pregunta. La pregunta no se guarda con la partida.
- Si el mundo define su propio `error_output.no_action` pero no estos mensajes, el narrador usa el suyo para todos.

### 3.8 Episode y GoalConditions

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass
class GoalCondition:
    """Una condición atómica de victoria (PRD 4.9, GDD 2.7)."""
    type: str                       # "entity_in_room" | "entity_not_in_room" | "entity_dead"
                                    # | "flag_is_set" | "flag_is_not_set" | "entity_has_component"
    params: dict[str, Any]          # parámetros según el tipo (entity, room, flag, component, value)
                                    # en YAML: planos (`flag: x`) o anidados bajo `params:`


@dataclass
class GoalConditions:
    """Árbol de condiciones de victoria con composición and/or (PRD 4.9)."""
    conditions: list[GoalCondition | dict[str, Any]]  # puede contener {"and": [...]} o {"or": [...]}
    output: str                                          # texto de victoria
    side_effects: list[dict] = field(default_factory=list)  # efectos adicionales al cumplir el goal


@dataclass
class CarryOver:
    """Reglas de continuidad entre episodios (PRD 4.9, GDD 2.7)."""
    inventory: list[str] = field(default_factory=list)  # ["*"] = todo, ["item_x"] = específicos, [] = nada
    flags: list[str] = field(default_factory=list)      # ["*"] = todas, ["flag_a"] = específicas, [] = nada


@dataclass
class Episode:
    """Definición de un episodio del mundo (PRD 4.9, GDD 2.7)."""
    id: str                          # identificador único (ej: "episode-01")
    name: str                        # nombre descriptivo
    order: int                       # orden secuencial
    description: str | None          # texto de introducción
    requires: list[str]              # IDs de episodios que deben completarse antes. [] = independiente.
    start_anchor: str                # entity_id de la anchor inicial
    goal: GoalConditions             # condiciones de victoria
    carry_over: CarryOver            # reglas de continuidad
    hints: list[Hint]                # pistas; [] = no hay
    full_progress: int | None = None # lugares visitados que suman el 100 %; None = todos


@dataclass
class Hint:
    """Ayuda para un momento del episodio."""
    texts: list[str]                 # de vago a claro; al menos uno
    when: list[Condition]            # cuándo viene al caso; [] = siempre
```

**Avance.** `progress` cuenta los lugares visitados sobre los que hay. Un episodio puede decir con `full_progress` cuántos bastan para el 100 % (los secretos quedan fuera de la cuenta, y con ellos se pasa de 100). Se redondea al entero más cercano; la mitad, hacia arriba.

**Pistas.** `PISTA` da la primera de `hints` cuyas condiciones se cumplen, en el lenguaje de §4.5 (`player` y `@anchor` incluidos). Conviene ordenarlas de lo más urgente a lo último que falta.

- Cada vez que se pide la misma pista se dice el siguiente texto; el último se repite.
- Pedir una pista no cambia el mundo, no gasta turno de `@tick` y no se guarda en la partida.
- Si ninguna viene al caso, `error_output` con `no_hint`. Si el mundo no tiene pistas, el comando no existe.
- Van en el episodio y no en cada acción porque se necesitan lejos de donde se resuelve el puzle, y porque muchos puzles son pasajes.

---

## 4. Diseño de Módulos

### 4.1 `engine/orchestrator.py` — Orquestador de Turnos

**Responsabilidad**: Bucle principal del motor. Coordina input del jugador → parseo → validación de Hiper-Aristas → ejecución de operadores → evaluación de goal → emisión de eventos. Es el punto de entrada del runtime del motor.

**Clases principales**:

- `TurnOrchestrator` — bucle de juego. Lee input, orquesta las fases, mantiene la referencia al estado.

**Dependencias**:
- `engine/graph.py` — `DualGraphEngine` (para buscar y validar Hiper-Aristas)
- `engine/state.py` — `WorldState` (para leer y mutar estado)
- `engine/operators.py` — funciones de operadores atómicos
- `engine/goal_evaluator.py` — `GoalEvaluator`
- `engine/episode_manager.py` — `EpisodeManager`
- `events/event_bus.py` — `EventBus`
- `plugins/parser_interface.py` — `ParserInterface`
- `plugins/narrator_interface.py` — `NarratorInterface`

**Interfaz pública**:

```python
class TurnOrchestrator:
    def __init__(
        self,
        state: WorldState,
        graph: DualGraphEngine,
        event_bus: EventBus,
        parser: ParserInterface,
        narrator: NarratorInterface,
        goal_evaluator: GoalEvaluator,
        episode_manager: EpisodeManager,
        save_system: EventSourcingSaveSystem | None = None,
        vocabulary: 'Vocabulary | None' = None,
        world_id: str = "",
        defeat_flag: str = "player_dead",
    ) -> None:
        """Inicializa el orquestador con todas sus dependencias inyectadas."""
        ...

    def execute_turn(self, raw_text: str) -> None:
        """
        Ejecuta un ciclo completo de turno (PRD 4.6, GDD 2.5).
        Flujo:
          1. emit turn_started
          2. parser.parse(raw_text, view) → ParsedCommand
          3. Comandos de sistema: guardar, cargar, terminar, cambiar protagonista
          4. emit input_received
          5. graph.get_hyper_edges_for_verb(verb) → candidates (ordenados por prioridad)
          6. Para cada candidate: _validate_clique() → si OK, break
          7. Si ninguna clique: emit error_output y cerrar el turno
          8. emit action_attempted
          9. _execute_operators(selected.operators) → atómico; si todos tienen éxito emite sus eventos de cambio
          10. emit action_output (solo si no hubo fallo y selected.output no vacío; placeholders resueltos, ver abajo)
          11. emit action_resolved
          11b. Si la acción salió bien: reglas de turno (`@tick`, T11)
          12. _evaluate_goal() → si goal cumplido: transición de episodio o game_completed
          13. Verificar player_dead → game_over  (bandera hard-codeada, ver nota abajo)
          14. avanzar turn_number y emit turn_ended
        El movimiento por una MacroEdge sustituye los pasos 5-11 y comparte
        los pasos 12-14 con las Hiper-Aristas (ver "Reglas del turno").
        """
        ...

    # ------------------------------------------------------------------
    # Placeholders en action_output (mecanismo genérico)
    # ------------------------------------------------------------------

    El texto de `HyperEdge.output` puede contener placeholders `{nombre}`
    que el motor resuelve contra los COMPONENTES de la entidad target del
    clique (el objeto/NPC/room que el jugador nombró). Se resuelven también
    los nombres especiales `{name}`, `{entity_id}`, `{type}`.

    - Si el clique matcheó una entidad (target concreto o wildcard), los
      placeholders se resuelven contra esa entidad.
    - Si el clique no tiene target (p.ej. `mirar` la habitación), los
      placeholders se resuelven contra el `spatial_anchor` actual del
      protagonista (la room donde está).
    - Los placeholders desconocidos se dejan INTACTOS (comportamiento
      determinista, no rompe el output).

    Ejemplo: un edge `he_mirar_habitacion` con `target: null` y
    `output: "{description}"` describe la room actual; un edge
    `he_ver_maza` con `target: "maza"` y `output: "Pesa {weight}."`
    resuelve el peso de la maza.

    Es un mecanismo GENÉRICO: el motor no conoce los verbos `mirar`/`ver`;
    solo sustituye los valores de componentes que el autor del mundo
    referencia. El narrador decora el texto final.

    # Private methods
    def _validate_clique(
        self, hyper_edge: HyperEdge, parsed: ParsedCommand, state: WorldState
    ) -> bool:
        """Valida si la Clique de Participación de la Hiper-Arista se forma (PRD 4.3)."""
        ...

    def _execute_operators(
        self, operators: list[dict], state: WorldState
    ) -> list[str]:
        """
        Ejecuta la secuencia de operadores en orden, todo o nada (regla T3).
        Retorna los tipos de operadores ejecutados, o None si alguno falló:
        en ese caso revierte el estado y emite un único error_output.
        """
        ...

    def _evaluate_goal(self) -> bool:
        """Evalúa condiciones de victoria del episodio. Retorna True si se cumplen."""
        ...
```

**Reglas del turno (normativas)**. Si el código las contradice, el error está en el código:

- **T1 — Participantes nombrados.** Una clique que declara `instrument` o `context` solo se forma si el comando nombra esa misma entidad y es alcanzable (inventario o anchor). Llevarla encima sin nombrarla no basta. `"*"` acepta cualquier entidad nombrada y alcanzable. `instrument_any` acepta cualquier ítem portable nombrado que esté en el inventario. `instrument_not` rechaza solo si el comando nombra ese instrumento; llevarlo encima es irrelevante. Si la clique no declara el participante, lo que diga el comando no la restringe.
- **T2 — Un solo cierre de turno.** Toda acción resuelta, sea Hiper-Arista o movimiento, termina igual: evaluar la meta, comprobar la derrota, avanzar `turn_number` y emitir un único `turn_ended`.
- **T3 — Atomicidad.** Los operadores de una Hiper-Arista se aplican todos o ninguno. Si uno falla, el estado se revierte, se emite un único `error_output`, no hay eventos de cambio ni `action_output`, y `action_resolved` lleva `operators_executed: []` y `has_effects: false`.
- **T4 — La derrota es estado.** La bandera que el mundo declara en `defeat_flag` (`world.yaml`, default `player_dead`) es la única representación de la derrota. Una gate fatal la activa y emite `flag_set`, igual que un operador `FLAG`. Con la bandera activa, un comando de juego no ejecuta nada: emite `game_over` y cierra el turno. Los comandos de sistema siguen disponibles (p. ej. `CARGAR`).
- **T5 — Meta antes que derrota.** Si la misma acción cumple la meta y mata al protagonista, gana la meta, como en el original (`FORT1.PAS:817-845`).
- **T6 — Qué consume turno.** Todo comando de juego avanza `turn_number` en 1, incluidos los no entendidos, bloqueados, fallidos y letales. `ESPERAR` también. El resto de comandos de sistema (incluido `INVENTARIO`) no.
- **T7 — Fin de sesión.** La UI termina al recibir `game_over` o `game_completed`; no inspecciona componentes ni banderas.
- **T8 — Abrir no es cruzar.** Un verbo de `opening_verbs` evalúa solo la gate de texto del pasaje y, si acierta, lo abre sin mover al protagonista. Fallar al abrir nunca mata, aunque el pasaje tenga `death_message`. Un verbo de `movement_verbs` abre y cruza en el mismo turno. La respuesta es el texto hablado o, si no lo hay, lo que se diga tras la preposición de instrumento (`abrir puerta con Agua`).
- **T9 — Participantes especiales de una clique.** `@none` (target, context, instrument): el comando no nombra a nadie en ese papel. `@all` (target): el comando dice una de las `all_words`; un operador con `entity: "@all"` actúa sobre todo lo que haya en `from_container` (salvo protagonistas) y falla con `nothing_to_move` si no hay nada. `@passage` (target): el comando nombra un pasaje visible; `{name}` y `{description}` se resuelven contra él. `instrument` junto con `instrument_any` exige ese instrumento y que se lleve encima. `location` exige que el sujeto esté en ese anchor y `carries` que lleve esa entidad, la nombre o no.
- **T10 — Pasajes.** Se nombran en lenguaje natural: sin distinguir mayúsculas, tildes ni `_`; gana el nombre exacto y, si no, el más corto que contenga todas las palabras dichas; un empate no resuelve. Con `revealed_by`, el pasaje no se puede nombrar ni listar hasta que esa bandera esté activa. `crossing_text` se narra al cruzar, antes de `entity_entered`.
- **T11 — Lo que ocurre solo.** Las Hiper-Aristas con `verb: "@tick"` son reglas de turno: ningún comando las dispara. Sirven para una antorcha que se gasta, un plazo o un personaje que actúa.
  - **Cuándo.** Tras cada acción o cruce que sale bien, al abrir un pasaje y al `ESPERAR`. No pasa el tiempo con un comando no entendido, bloqueado o fallido, ni con el resto de comandos de sistema. Si la acción del jugador ya cumple la meta o lo mata, tampoco. Después se comprueban meta y derrota, en ese orden (T5).
  - **Cuáles.** Todas las que cumplan sus condiciones, no solo la primera, en el orden de E5; cada una ve lo que cambiaron las anteriores. La derrota detiene las que falten. Para que algo ocurra una sola vez, se condiciona a una bandera.
  - **Quién.** `subject` es opcional y vale `player`. Puede ser cualquier entidad, que no actúa si está destruida. En las condiciones, `@anchor` es el lugar del `subject`; en los operadores, `player` y `@anchor` siguen siendo los del protagonista activo, y `@subject_anchor` es el lugar donde estaba el `subject` al empezar la regla. Vale en cualquier campo que guarde una entidad: así alguien recoge o suelta algo allí donde esté. `validate` lo rechaza fuera de estas reglas.
  - **Qué se lee.** El `output`, si el `subject` está donde el protagonista, o lo lleva encima, antes o después de actuar. Ahí `{name}` y `{description}` son los del `subject`, o los del lugar si es el protagonista.
  - Si un operador falla, la regla no hace nada y no se dice nada.
  - **Lo que no gasta turno.** Una acción con `time_passes: false` contesta y ya está: después no actúan las reglas de turno. Sirve para devolver una pregunta o una negativa, como cuando un comando no se entiende. Si el comando trata de varias cosas, basta con que una gaste turno. Las reglas `@…` no lo admiten.
  - **Lo que gasta varios.** Con `time_passes: N` las reglas de turno actúan hasta N veces y paran en cuanto una dice algo, se cumple la meta o llega la derrota. Sirve para esperar o dormir. Sigue siendo un solo comando: `turn_number` avanza en 1.
  - **Lo que se intenta y falla.** Si los operadores de una acción no pueden ejecutarse, se dice el motivo general y no pasa el tiempo. Con `refusal`, como en los pasajes, se dice esa frase y fallar cuenta como lo ocurrido: el tiempo pasa igual. Sirve para que el esfuerzo cueste, o para que la frase dependa del estado (una regla por caso).
  - No puede tener `target`, `context`, `instrument*` ni `component`: nadie ha nombrado nada. `validate` lo señala.
- **T12 — Deshacer.** `DESHACER` devuelve la partida a justo antes del último turno que cambió algo del mundo, con su episodio, su protagonista activo y su número de turno.
  - Los comandos que no cambian nada (mirar, un error, `GUARDAR`) no cuentan como paso.
  - Se recuerdan los últimos `undo_levels` turnos (`world.yaml`, 10 por defecto) y solo durante la sesión; cargar una partida los olvida. Con 0 el comando no existe.
  - También deshace una derrota. En `run`, morir no cierra la sesión mientras se pueda deshacer.
  - Sin nada que deshacer, `error_output` con `nothing_to_undo`.
- **T13 — Determinismo.** Un mundo y una lista de comandos dan siempre los mismos eventos, en el mismo orden y con los mismos datos (salvo `event_id` y la hora).
  - El motor no usa reloj, ni el orden de un conjunto, para decidir nada. El azar solo entra con `roll` (§3.4) y sale de `WorldState.chance`.
  - Un plugin puede no ser determinista, pero solo decide qué se entiende y cómo se cuenta. Al cargar una partida se aplican los cambios guardados: nunca se le vuelve a preguntar.

```yaml
- hyper_edge_id: antorcha_se_gasta
  name: La antorcha se consume
  clique: { verb: "@tick", carries: antorcha }
  when:
    - { type: component_compare, entity: antorcha, component: aceite, op: gt, value: 0 }
  operators:
    - { type: TRANSFORM, entity: antorcha, component: aceite, add: -1 }
```

**Notas**:
- Si ninguna Hiper-Arista responde, el `error_output` dice qué le faltó a la que más cerca estuvo (E6, §4.2).

- El motor solo interpreta tres componentes: `weight`, `max_weight` y `portable`. Todo lo demás es del mundo.
- Dos Hiper-Aristas que podrían responder al mismo comando no deben empatar en el orden de E5 (§4.2).

**Manejo de comandos de sistema** (PRD 4.6):

El orquestador intercepta los siguientes comandos antes del parseo normal. Las palabras de reconocimiento vienen del `Vocabulary` del mundo (`system_commands` en `shared/vocabulary.yaml`); las palabras listadas aquí son los defaults en código (`DEFAULT_SYSTEM_COMMANDS`) cuando el mundo no las declara. Lo mismo aplica a los verbos de movimiento (`movement_verbs`, default `{"ir", "abrir"}`):
- `"GUARDAR <slot>"` → `save_game(slot)`: guarda y después emite `game_saved({ save_slot, turn_number })`. Ranuras 1 a 3; sin número, la 1; cualquier otra cosa es `invalid_slot`.
- `"CARGAR <slot>"` → `load_game(slot)`: reproduce la partida, emite `game_loaded` y un `entity_entered` que muestra dónde se quedó. Ver §4.11.
- `"TERMINAR"` → emite `game_over({ reason: "player_quit" })`.
- `"CAMBIAR A <nombre>"` → busca entidad `player_controlled` con ese nombre, actualiza `active_protagonist_id`, emite `protagonist_switched` (comando prefijo — se recorta la surface).
- `"ESPERAR"` → consume un turno (T6) y deja pasar el tiempo (T11).
- `"PISTA"` → emite `hint_given` (§3.8).
- `"PARTIDAS"` → emite `saves_listed`: episodio, turno y fecha de cada ranura usada, y si aún se puede cargar (P6).
- `"DESHACER"` → vuelve a antes del último turno que cambió algo y emite `turn_undone` (T12).
- `"GRUPO"` → emite `protagonists_listed`: quiénes son, dónde está cada uno y a quién se controla.

**Output y binding genéricos (T1c)**:

- Tras validar la clique, `resolve_target_id(clique_target, parsed, state)` conserva
  `None` para cliques sin target (aunque el comando nombre uno), usa el target
  parseado para `"*"` y el valor declarado para targets concretos. Todos usan
  `resolve_special_values`, incluido `"player"` → protagonista activo. Esta
  consulta no valida presencia ni cambia estado.
- Solo `entity: "*"` en un operador se sustituye por ese target resuelto, en una
  copia del diccionario. Sin target se conserva el operador y su validación
  habitual; otros campos y las plantillas almacenadas no se modifican.
- Después de los operadores, `output` sustituye una sola vez tokens `{clave}`
  (claves `\w+`) con `str(valor)`: `name`, `entity_id`, `type` y componentes del
  target. Los componentes prevalecen sobre claves de identidad. Sin target, o
  si ya no existe, se consulta el anchor **actual del protagonista activo**.
  Sin anchor existente se conserva el texto. Tokens desconocidos, llaves no
  reconocidas y texto literal quedan intactos; output vacío/None no emite evento.
- `{contents}` enumera lo que hay en el lugar y `{said_target}` lo que escribió
  el jugador. `{flag:monedas}` es el valor de esa bandera, 0 si no está fijada. Con target `@passage`, `{name}` y `{description}` son los del pasaje.
- Los operadores son atómicos: si uno falla se revierten los anteriores, se emite
  `error_output` y no se narra el `output`.

### 4.2 `engine/graph.py` — Motor de Grafo Dual

**Responsabilidad**: Construye y consulta el Grafo Dual (Macro y Micro). Almacena las estructuras de grafo en memoria y provee métodos para búsqueda de aristas, validación de cliques y pathfinding.

**Clases principales**:

- `DualGraphEngine` — contiene el Grafo Macro (rooms + macro edges) y los Grafos Micro por room (Hiper-Aristas indexadas por verbo).

**Dependencias**:
- `entities/entity.py` — `Entity`
- `engine/state.py` — `WorldState`

**Interfaz pública**:

```python
class DualGraphEngine:
    def __init__(self) -> None:
        self._anchors: dict[str, Entity] = {}                  # anchor_id → Entity
        self._macro_edges: dict[str, list[MacroEdge]] = {}     # from_anchor_id → [MacroEdge]
        self._hyper_edges: dict[str, dict[str, list[HyperEdge]]] = {}  # anchor_id → { verb: [HyperEdge] }

    def add_anchor(self, anchor: Entity) -> None:
        """Registra una anchor como Nodo del Grafo Macro."""
        ...

    def add_macro_edge(self, edge: MacroEdge) -> None:
        """Registra una arista del Grafo Macro."""
        ...

    def add_hyper_edge(self, hyper_edge: HyperEdge) -> None:
        """Registra una Hiper-Arista del episodio (regla E2)."""
        ...

    def build_macro_graph(
        self, anchors: list[Entity], macro_edges: list[MacroEdge]
    ) -> None:
        """Construye el grafo completo desde listas de anchors y aristas macro."""
        ...

    def get_edges_from_anchor(self, anchor_id: str) -> list[MacroEdge]:
        """Retorna las aristas Macro que salen de una anchor."""
        return self._macro_edges.get(anchor_id, [])

    def iter_macro_edges(self) -> Iterator[MacroEdge]:
        """Itera referencias a las aristas registradas sin modificar el grafo.

        Orden: grupos de anchor origen según su primera inserción de arista;
        dentro de cada grupo, orden de inserción de aristas. Sin aristas,
        no produce valores. No crea aristas inversas ni ordena los datos.
        """
        ...

    def iter_hyper_edges(self) -> Iterator[HyperEdge]:
        """Itera referencias a las Hiper-Aristas registradas sin modificar el grafo.

        Orden: grupos de verbo según su primera inserción, luego prioridad
        descendente. Sin Hiper-Aristas, no produce valores.
        """
        ...

    def get_macro_edge_by_passage_name(
        self, anchor_id: str, passage_name: str
    ) -> MacroEdge | None:
        """Busca una arista Macro por nombre de pasaje en una anchor.

        La búsqueda NORMALIZA ambos lados: espacios→guion bajo y
        minúsculas. Así, el jugador escribe ``"ir puerta principal"``
        (español natural) y resuelve el pasaje YAML ``puerta_principal``.
        Los nombres de ENTIDAD no se normalizan (legítimamente contienen
        espacios: "pastel de cerezas").
        """
        ...

    def get_hyper_edges_for_verb(self, verb: str) -> list[HyperEdge]:
        """
        Retorna las Hiper-Aristas del episodio que matchean el verbo,
        en el orden de E5.
        """
        ...

    def validate_clique(
        self, hyper_edge: HyperEdge, parsed: ParsedCommand, state: WorldState
    ) -> bool:
        """
        Verifica si la Clique de Participación de la Hiper-Arista se satisface
        con el estado actual del mundo (PRD 4.3, GDD 2.3).

        Reglas de validación (GDD 2.3):
        - subject: debe ser el protagonista activo; en una regla @tick, cualquier entidad (T11).
        - verb: debe coincidir exactamente.
        - target: debe estar en la misma anchor que subject, o en el inventario de subject.
          "*" = any entity in anchor or inventory.
        - instrument: el comando debe nombrarlo, y debe estar en inventario de subject o en la anchor.
          "*" = cualquier instrumento nombrado y alcanzable.
        - context: misma regla que target.
        - "@absent" (target, instrument, context): lo nombrado no se encuentra
          al alcance. Sirve para decirlo con palabras del mundo.
        - "@number" (target, instrument, context): lo nombrado es un número
          entero y nada al alcance se llama así. Un operador puede guardarlo (§4.3).
        - instrument_not: el instrumento nombrado NO debe ser este. Si lo es, clique no se forma.
        - instrument_any: True = el instrumento nombrado es un ítem portable del inventario.
        - flag: la bandera debe estar activa (True).
        - flag_not: la bandera debe estar inactiva (False o inexistente).
        - component: {key: value} → entity.components[key] == value.
        """
        ...

    def validate_macro_edge(
        self, edge: MacroEdge, state: WorldState, text: str | None = None
    ) -> 'MacroGateResult':
        """
        Evalúa los predicados de una arista Macro (GDD 2.2).
        Retorna un `MacroGateResult` (dataclass congelada):
        - is_valid: True si todas las gates pasaron.
        - is_fatal: True si alguna gate falló Y `edge.death_message` está presente.
        - gate_code: uno de los 5 códigos planos cuando es inválido
          (`text_closed`, `requires_item`, `forbids_item`, `requires_flag`,
          `forbids_flag`); cadena vacía si es válido.
        - data: siempre incluye `passage_name` + el predicado que falló.
        - opens: ids de las aristas que este cruce abre (vacío si ya estaba
          abierto o si el cruce no es válido). No muta nada (regla E1).
        El orquestador enruta muerte-vs-bloqueo vía `is_fatal` (sin comparación
        de strings).
        """
        ...

    def resolve_special_values(
        self, clique_value: str | None, state: WorldState
    ) -> str | None:
        """
        Resuelve valores especiales en la clique:
        - "player" → active_protagonist_id
        - "*" → se mantiene como "*" (el validador de clique lo maneja)
        - Otro valor → se retorna tal cual (entity_id literal)
        """
        ...
```

**Notas de implementación**:
- Las Hiper-Aristas se indexan por `verb` para búsqueda O(1); el filtrado por escena ocurre en `validate_clique` (regla E2).
- **E5 — Qué regla va primero.** Las Hiper-Aristas de un verbo se ordenan al insertarlas, comparando en este orden:
  1. `priority`, la mayor primero. Es opcional y vale 0.
  2. El objetivo: concreto o `@number`, después `@none`/`@all`/`@passage`/`@absent`, después `*`, después ninguno.
  3. El instrumento, con la misma escala; `instrument_any` e `instrument_not` cuentan como `*`.
  4. El contexto, con la misma escala.
  5. Cuántas condiciones tiene, sumando campos cortos y `when`.
  6. El orden de inserción.

  Así una regla concreta va antes que su caso general sin numerarlas; `priority` queda para cuando el autor quiere otro orden.
- Hay advertencia (y problema en `validate`) si dos Hiper-Aristas con el mismo `(verb, target)` empatan en los puntos 1–5 y un mismo comando podría casar con ambas. No es el caso si exigen un `context`, `instrument` o `location` concreto distinto, o una tiene una condición que excluye otra de la otra: la misma bandera activa e inactiva, el mismo contador a 0 y a 1, el mismo componente con dos valores.
- **E6 — Por qué no ha pasado nada.** Cada Hiper-Arista se comprueba en este orden: verbo, sujeto, objetivo, contexto, instrumento y estado. Si ninguna responde, se explica el primer fallo de la que llegó más lejos (a igualdad, da igual cuál: el fallo es el mismo tipo):

  | Código | Qué pasó |
  |---|---|
  | `needs_target`, `needs_context`, `needs_instrument` | La acción pide a alguien en ese papel y el comando no nombra a nadie |
  | `wrong_target`, `wrong_context`, `wrong_instrument` | El comando nombra a otro; `target`, `context` e `instrument` llevan los nombres de lo nombrado |
  | `not_now` | Los participantes encajan, pero no el estado (campos cortos o `when`) |
  | `no_action` | No hay nada que decir: ninguna acción usa el verbo, o el texto no nombra nada conocido |

  - Nunca se dice qué objeto o condición faltaba: sería dar la solución. Quien quiera una pista escribe una acción de menor `priority`.
  - Un problema del parser (§3.7) se explica antes que esto.
  - Un mundo con su propio `error_output.no_action` lo sigue usando para todos (§3.7).
- **E7 — Qué se puede hacer ahora.** `DualGraphEngine.available_actions(state)` devuelve un `Affordance(hyper_edge_id, verb, target, context, instrument)` por cada comando del protagonista activo que dispararía una acción, con los comodines ya concretados en lo que hay a su alcance. Cada comando aparece una vez, con la acción que lo contestaría según E5.
  - Solo lee: ni cambia el estado ni emite eventos.
  - No comprueba si los operadores saldrían bien (por ejemplo, el peso).
  - No incluye los pasajes que cruzar (`get_visible_edges`) ni las reglas `@tick`.
- **E8 — Cada uno hace lo suyo.** El jugador solo mueve al protagonista activo: una acción con `subject: bruno` no la dispara nadie más, ni estando Bruno delante. Para usarla se cambia de protagonista o, si el mundo lo permite, se le ordena (E10).
- **E10 — Dar órdenes a otro.** Si el vocabulario declara cómo se habla a alguien (`address_marks`, `address_verbs`; §4.15), «ayudante, toma la vela» es un comando cuyo sujeto es el ayudante. Lo contestan las reglas con `subject: ayudante` o, para cualquiera que no sea el protagonista, `subject: "*"` (la concreta va antes). Las de `player` no.
  - El alcance, `@anchor`, `location` y `carries` son los de quien actúa; `player` sigue siendo quien lo ordena. `@subject` es quien actúa, en condiciones y operadores, y `{said_subject}` cómo se le llamó.
  - Los pasajes no se abren ni se cruzan solos para otro: lo escribe una regla con `target: "@passage"` y `TELEPORT` a `to_anchor: "@passage"`, el sitio al que lleva el pasaje nombrado. Si el pasaje no deja pasar, el operador falla y habla `refusal`.
  - Quien no está al alcance da `not_in_scope`; ninguna regla contesta.
  - `solve` no da órdenes a otros: las cuenta entre lo que no sabe escribir. `available_actions` solo da las del protagonista.
- **E11 — Preguntar lo que falta.** Una regla con `asks` pregunta con su `output` y espera: si lo siguiente que se escribe no empieza por un verbo, se une a la orden anterior y se da entera. «tomar» → «¿Tomar qué?» → «la vela» es «tomar la vela», con `asks: ""`; con `asks: "con"`, «abrir la puerta» → «¿Con qué?» → «la llave» es «abrir la puerta con la llave». Vale solo para la orden siguiente y no se guarda en la partida.
- **E12 — Algo lo impide.** Quien da la orden cruza un pasaje sin que intervenga ninguna regla. Pero si una con un verbo de `movement_verbs` y `target: "@passage"` cumple sus condiciones, el pasaje no se cruza: contestan las reglas, en el orden de siempre (E5, E9). Sirve para quien está atado, dormido o perdido, sin repetirlo en cada salida.
  - Para cruzar de todos modos, la regla usa `TELEPORT` a `to_anchor: "@passage"`, como al mandar a otro (E10).
  - Los verbos que solo abren (`opening_verbs`) no pasan por aquí. El solver planifica con los pasajes como si nada lo impidiera, y lo descubre al probar la orden en el juego real.
- **E9 — Contestar a cualquier orden.** Una regla con `verb: "@any"` contesta a lo que sea que se ordene: a quien duerme, a quien nadie oye. Sirve para no repetir la misma respuesta en cada verbo.
  - Compite con la acción que contestaría normalmente: gana la de mayor `priority` y, a igualdad, la del verbo. Sin acción que conteste, responde ella.
  - Sin `target` contesta incluso a lo que no se entiende, y una sola vez por orden aunque nombre varias cosas. Con `target` (`@none`, `*`, uno concreto) solo a verbos conocidos, como cualquier regla.
  - Van antes los pasajes (salvo E12), los comandos del sistema y la orden vacía.
  - `{said}` es la orden tal como se escribió y `{last_word}` su última palabra.
  - `available_actions` no incluye lo que una de estas reglas impide. El solver prueba las órdenes en el juego real, así que sus soluciones valen, pero no planifica con ellas.

### 4.3 `engine/operators.py` — Operadores Atómicos

**Responsabilidad**: Implementación de los 5 operadores atómicos. Cada operador es una función pura que toma `(WorldState, op_data)` y retorna `(OperatorResult)`. Las funciones no emiten eventos — el orquestador es responsable de emitir eventos según el resultado.

**Dependencias**:
- `engine/state.py` — `WorldState`
- `entities/entity.py` — `Entity`

**Interfaz pública**:

```python
from dataclasses import dataclass, field
from typing import Any


@dataclass
class OperatorResult:
    success: bool
    code: str | None = None                            # código plano de falla (None en éxito)
    data: dict[str, Any] = field(default_factory=dict)  # datos estructurados para el narrador
    events_payload: dict[str, Any] | None = None  # datos para que el orquestador emita eventos


def execute_transfer(
    state: WorldState, op: TransferOp, protagonist_id: str
) -> OperatorResult:
    """
    TRANSFER: Mueve entity de from_container a to_container (PRD 4.4, GDD 2.4).

    Validaciones:
    - Si to_container es el protagonista activo:
      max_weight ausente, None o booleano False significa capacidad ilimitada.
      Un límite numérico, incluido 0, es explícito; no hay default numérico.
      1. Si existe límite y entity.weight > player.max_weight → error_code: "not_portable" + data.
      2. Si existe límite y sum(inventory_items.weight) + entity.weight > player.max_weight → error_code: "too_heavy" + data.
      3. Si entity.portable == false → error: entidad no portable.
    - Si to_container es cualquier otra cosa con max_weight y no cabe → error_code: "no_room" + data.
    - entity debe existir en from_container.

    Postcondiciones:
    - entity.spatial_anchor = to_container
    - Si to_container es None, la entidad se marca como destruida.
    """
    ...


def execute_transform(
    state: WorldState, op: TransformOp
) -> OperatorResult:
    """
    TRANSFORM: Cambia un componente de una entidad (PRD 4.4, GDD 2.4).

    Validaciones:
    - entity existe.
    - entity.components[component] == old_value (protege transformaciones duplicadas).
      Con `add`: entity.components[component] es un número.

    Postcondiciones:
    - entity.components[component] = new_value, o el valor que había más `add`.
    """
    ...


def execute_combine(
    state: WorldState, op: CombineOp, anchor_id: str
) -> OperatorResult:
    """
    COMBINE: Destruye inputs y produce output (PRD 4.4, GDD 2.4).

    Validaciones:
    - Todas las input_entities existen.
    - output_entity existe en el grafo.

    Postcondiciones:
    - input_entities: TRANSFER a null (destruidas).
    - output_entity: TELEPORT desde su ubicación actual a anchor_id.
    """
    ...


def execute_flag(
    state: WorldState, op: FlagOp
) -> OperatorResult:
    """
    FLAG: Establece una bandera global (PRD 4.4, GDD 2.4).

    Fijar un valor siempre tiene éxito. `add` exige que la bandera sea un número o no esté fijada.

    Postcondiciones:
    - state.flag_book[flag] = value, o el valor que había más `add`.
    """
    ...


def execute_teleport(
    state: WorldState, op: TeleportOp
) -> OperatorResult:
    """
    TELEPORT: Cambia el anclaje espacial de una entidad (PRD 4.4, GDD 2.4).

    Validaciones:
    - entity existe.
    - to_anchor existe en el grafo (las anchors del grafo se pasan como parámetro o se consultan del state).

    Postcondiciones:
    - entity.spatial_anchor = to_anchor.
    """
    ...


def execute_operator(
    state: WorldState, op_data: dict, protagonist_id: str, graph: 'DualGraphEngine'
) -> OperatorResult:
    """
    Factory: despacha al operador concreto según op_data["type"].
    Convierte el dict al dataclass correspondiente y llama a la función.
    """
    ...
```

**Notas de implementación**:
- Los operadores son funciones puras sin efectos secundarios fuera de `WorldState`. No conocen al EventBus.
- El orquestador recibe el `OperatorResult` y emite los eventos correspondientes (`entity_transferred`, `entity_transformed`, etc.).
- Las validaciones de peso (`not_portable`, `too_heavy`), `portable == false` y las precondiciones de transform/combine/teleport pueden fallar: `OperatorResult` transporta `code` + `data` planos y el narrador renderiza el texto (`DEFAULT_SPANISH_MESSAGES`). `error_message` fue removido (spec de operadores atómicos).

### 4.4 `engine/state.py` — Contenedor de Estado

**Responsabilidad**: `WorldState` es el contenedor mutable del estado global. Provee métodos de acceso y mutación para entidades y banderas. También incluye serialización y deserialización.

**Dependencias**:
- `entities/entity.py` — `Entity`

**Interfaz pública**:

```python
from dataclasses import dataclass, field
from typing import Any


@dataclass
class WorldState:
    entities: dict[str, Entity] = field(default_factory=dict)
    flag_book: dict[str, FlagValue] = field(default_factory=dict)
    player_controlled_entities: list[str] = field(default_factory=list)
    active_protagonist_id: str = ""
    current_episode_id: str = ""
    turn_number: int = 0
    arrivals: list[str] = field(default_factory=list)
    visited: set[str] = field(default_factory=set)
    chance: str = "0"

    def move(self, entity_id: str, anchor_id: str | None) -> None:
        """Cambia de sitio una entidad. Es la única forma de hacerlo en juego."""
        ...

    def listing_order(self, entity: Entity) -> tuple[int, int]:
        """Clave de orden de una entidad en la lista de su sitio."""
        ...

    def get_entity(self, entity_id: str) -> Entity:
        """Retorna la entidad por ID. Lanza KeyError si no existe."""
        if entity_id not in self.entities:
            raise KeyError(f"Entity '{entity_id}' not found")
        return self.entities[entity_id]

    def entity_exists(self, entity_id: str) -> bool:
        """Retorna True si la entidad existe."""
        return entity_id in self.entities

    def set_flag(self, flag: str, value: FlagValue) -> None:
        """Establece una bandera global."""
        self.flag_book[flag] = value

    def get_flag(self, flag: str) -> FlagValue:
        """Retorna el valor de una bandera. False si no existe."""
        return self.flag_book.get(flag, False)

    def get_entities_in_container(self, container_id: str) -> list[Entity]:
        """Las entidades de ese contenedor, en el orden de la lista."""
        ...

    def get_player_inventory(self, protagonist_id: str) -> list[Entity]:
        """Retorna las entidades en el inventario de un protagonista."""
        return self.get_entities_in_container(protagonist_id)

    def get_inventory_weight(self, protagonist_id: str) -> int:
        """Retorna la suma de pesos de todos los ítems en el inventario del protagonista."""
        ...

    def to_dict(self) -> dict[str, Any]:
        """Serializa el estado completo a un diccionario JSON-compatible."""
        ...

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> 'WorldState':
        """Deserializa un diccionario a un WorldState. Lanza ValueError si los datos son inválidos."""
        ...
```

**Dentro de las cosas.** Una cosa con el componente `reach_inside: true` deja ver y usar lo que contiene, también a través de otras (`within_reach`). Sin él, lo de dentro no se ve ni se nombra. Abrir y cerrar son acciones del mundo: un `TRANSFORM` de ese componente, de `false` a `true` o al revés.

- `{contents}` sigue listando solo lo que está suelto en el lugar; `{inside}` da lo que contiene el objetivo.
- `entity_in_room` y `from_container` miran el contenedor inmediato: lo que está en una bolsa que se lleva está en la bolsa. Para coger algo de donde esté se omite `from_container`.
- El peso de algo incluye lo que contiene. Meter algo en una bolsa que se lleva cuenta como cogerlo.
- Nadie da acceso a lo que lleva encima un protagonista.
- El solucionador encuentra lo que hay dentro al llegar, pero su estimación no lo prevé.

**A oscuras.** Un lugar con `dark: true` no deja ver ni usar lo que hay en él, salvo que haya algo con `light: true`: en el lugar, en algo abierto de ese lugar o encima de un protagonista que esté allí (`WorldState.is_dark`).

- Lo que se lleva encima se sigue pudiendo usar, también para encenderlo.
- Los pasajes no se perciben ni se listan, pero quien dice por dónde va puede cruzarlos con sus condiciones.
- Encender y apagar son `TRANSFORM` de `light`. Lo que pasa a oscuras lo escribe el mundo con la condición `is_dark`, que también vale en reglas `@tick` y pasajes.
- Las reglas `@tick` de quien esté allí siguen ocurriendo.

**El orden de las cosas.** Cosas y pasajes de un lugar forman una sola lista (`DualGraphEngine.sight`), la que se lee en `{contents}` y en la que se buscan los nombres:

1. Lo que declara una posición (componente `position`, campo `position` del pasaje), por ese número.
2. Lo que no la declara, en el orden de los archivos; las cosas antes que los pasajes.
3. Lo que el jugador ha cambiado de sitio va detrás de las demás cosas, en el orden en que llegó.

Una cosa con `position` que aparece por primera vez (estaba en el limbo) ocupa su puesto. El orden se guarda con la partida y `DESHACER` lo devuelve.

### 4.5 `engine/conditions.py` — El lenguaje de condiciones

Metas, Hiper-Aristas y aristas Macro usan el mismo lenguaje y el mismo evaluador: `holds(condition, state, roles)` y `all_hold(conditions, state, roles)`. Evaluar no cambia nada.

| Átomo | Se cumple si |
|---|---|
| `entity_in_room` (`entity`, `room`) | La entidad está en ese lugar, o la lleva encima si `room` es alguien |
| `entity_not_in_room` (`entity`, `room`) | No está ahí (también si fue destruida o no existe) |
| `entity_dead` (`entity`) | Su `spatial_anchor` es `None` |
| `is_dark` (`room`) | Ahí no se ve nada: es un lugar `dark` sin luz (§4.4) |
| `container_empty` (`room`) | No hay nada ahí; con `player`, no lleva nada |
| `container_has_none` (`room`, `component`, `value`) | Nada de lo que hay ahí tiene ese componente con ese valor; vacío también vale. No mira dentro de otras cosas |
| `flag_is_set` / `flag_is_not_set` (`flag`) | La bandera está o no activa; una ausente cuenta como inactiva, igual que 0 y el texto vacío |
| `entity_has_component` (`entity`, `component`, `value`) | Tiene ese componente con ese valor exacto; uno ausente nunca coincide |
| `flag_compare` (`flag`, `op`, `value`) | La bandera guarda esa relación con el valor; una sin fijar vale 0 |
| `component_compare` (`entity`, `component`, `op`, `value`) | Lo mismo con un componente; uno ausente nunca se cumple |

`op` es `eq`, `ne`, `lt`, `lte`, `gt` o `gte`. Los cuatro últimos solo comparan números: con cualquier otra cosa no se cumplen.

Se combinan con `{and: [...]}` y `{or: [...]}`, anidados sin límite. Un tipo desconocido nunca se cumple, y `validate` lo señala.

**Roles.** `entity` y `room` aceptan `player` (el protagonista activo). En `when` valen además `@anchor` (el lugar del sujeto o el origen del pasaje) y, solo en Hiper-Aristas, `@target` (la entidad sobre la que recae el comando), `@context` (la otra que nombra, como a quién se le da algo) e `@instrument` (con qué se hace).

**`when`.** Hiper-Aristas y aristas Macro aceptan una lista de condiciones que deben cumplirse todas, además de sus campos cortos. En un pasaje, una que falla da el `gate_code` `condition`, y es fatal si hay `death_message`.

```yaml
when:
  - or:
      - { type: flag_is_set, flag: puente_bajado }
      - { type: entity_in_room, entity: cuerda, room: player }
```

**Campos cortos.** Son abreviaturas que se traducen a estas condiciones (`Clique.conditions()`, `MacroEdge.gates()`): `flag`, `flag_not`, `component`, `location` y `carries` en la clique; `requires_item`, `forbids_item`, `requires_flag` y `forbids_flag` en el pasaje. Quedan fuera los predicados sobre lo que dice el comando (`target`, `instrument*`, `context`, `requires_text`).

`GoalEvaluator` (`engine/goal_evaluator.py`) une las condiciones de un episodio con su texto y efectos finales: `check(state)`, `output` y `side_effects`. El texto admite las mismas marcas que el de una regla, como `{flag:puntos}`, leídas tras los efectos finales y sin objetivo.

### 4.6 `engine/episode_manager.py` — Gestor de Episodios

**Responsabilidad**: Carga y gestiona la transición entre episodios. Controla qué episodios están disponibles, aplica carry_over, y coordina la carga/descarga de grafos por episodio (PRD 4.9, GDD 2.7).

**Dependencias**:
- `engine/state.py` — `WorldState`
- `engine/graph.py` — `DualGraphEngine`
- `entities/loader.py` — `EntityLoader`
- `events/event_bus.py` — `EventBus`

**Interfaz pública**:

```python
class EpisodeManager:
    def __init__(
        self,
        episodes: list[Episode],
        world_path: str,
        event_bus: EventBus,
    ) -> None:
        """
        Inicializa el gestor con la lista de episodios del mundo.
        Marca como 'available' aquellos cuyo requires == [].
        """
        ...

    def start_episode(self, episode_id: str, state: WorldState) -> DualGraphEngine:
        """
        Carga el grafo del episodio desde archivos YAML.
        - Carga rooms, items, npcs, actions, macros del directorio del episodio.
        - Sustituye las entidades del estado (reglas E3 y E4, §3.5).
        - TELEPORT del protagonista a start_anchor.
        - Emite episode_started.
        - Retorna el DualGraphEngine construido.
        """
        ...

    def transition_to_next(
        self, current_episode_id: str, state: WorldState
    ) -> DualGraphEngine | None:
        """
        Transiciona al próximo episodio (PRD 4.9, GDD 2.7).
        - Aplica carry_over (inventario y flags).
        - Deja el grafo anterior intacto: DESHACER puede volver a él (T12).
        - Carga el grafo del próximo episodio.
        - Emite episode_transition, episode_started.
        - Retorna el nuevo DualGraphEngine, o None si no hay próximo episodio.
        """
        ...

    def apply_carry_over(self, carry_over: CarryOver, state: WorldState) -> None:
        """
        Aplica reglas de carry_over al estado actual:
        - inventory: ["*"] transfiere todos los ítems del inventario.
                     ["item_x", ...] transfiere ítems específicos.
                     [] no transfiere nada.
        - flags: ["*"] transfiere todas las banderas.
                 ["flag_a", ...] transfiere banderas específicas.
                 [] no transfiere nada.
        """
        ...

    def get_available_episodes(self) -> list[Episode]:
        """Retorna los episodios disponibles para iniciar."""
        ...

    def goal_evaluator_for(self, episode_id: str) -> GoalEvaluator:
        """Retorna un GoalEvaluator nuevo ligado al goal del episodio indicado.

        No inicia episodios ni cambia estado, disponibilidad o eventos; también
        permite consultar episodios no disponibles. ID desconocido: KeyError
        con args == (episode_id,).
        """
        ...
```

**Notas de implementación**:
- La gestión de memoria es explícita: el grafo y las entidades del episodio completado se descartan antes de cargar el siguiente (regla E3). Esto evita conflictos de `entity_id` entre episodios (PRD 4.9).
- El `carry_over` de Fortaleza es `{inventory: [], flags: []}` — no se transfiere nada entre Parte I y Parte II. El motor soporta transferencia total (`"*"`) o selectiva para mundos futuros.
- La carga de archivos YAML por episodio se delega en `EntityLoader`.

### 4.7 `events/event_bus.py` — Bus de Eventos Síncrono

**Responsabilidad**: Implementación del patrón Observer para desacoplar el motor de la UI y otros suscriptores. Diseño síncrono, en proceso, sin backpressure. Según especificación completa en `13-event-system.md` sección 4.

**Clases principales**:

- `EventBus` — registro y despacho de handlers por tipo de evento.

**Dependencias**: Solo stdlib (`collections.defaultdict`, `typing`).

**Interfaz pública**:

```python
from collections import defaultdict
from typing import Callable
from fortress_engine.events.event_types import EngineEvent

EventHandler = Callable[[EngineEvent], None]


class EventBus:
    """Bus de eventos síncrono con patrón Observer (Event System 4.1)."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """
        Registra un handler para un tipo de evento específico.
        Usa '*' para suscribirse a todos los eventos.
        """
        self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: str, handler: EventHandler) -> None:
        """
        Remueve un handler previamente registrado.
        No lanza error si el handler no estaba registrado.
        """
        try:
            self._subscribers[event_type].remove(handler)
        except ValueError:
            pass

    def emit(self, event: EngineEvent) -> None:
        """
        Despacha un evento a todos los suscriptores relevantes.
        El despacho es síncrono. Errores en handlers individuales no
        interrumpen a los demás handlers ni al motor.
        """
        handlers = (
            self._subscribers.get(event.type, []) +
            self._subscribers.get("*", [])
        )
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                if __debug__:
                    import sys
                    print(
                        f"[EventBus] Error in handler {handler.__name__} "
                        f"for event {event.type}: {e}",
                        file=sys.stderr,
                    )
```

**Suscriptores estándar** (Event System 4.2):
- **UI Layer**: se suscribe a `entity_entered`, `action_output`, `error_output`, `game_over`, `input_received`.
- **Save System**: se suscribe a `*` (todos los eventos → event log).
- **Debug Console**: se suscribe a `*` (todos los eventos → pretty print, solo en modo debug).

**Propiedades del despacho** (Event System 4.3):
- **Modo**: Síncrono. Todos los handlers se ejecutan antes de que `emit()` retorne.
- **Orden**: FIFO por tipo de evento (orden de registro).
- **Errores**: Aislados. Un handler que lanza no afecta a los demás.
- **Backpressure**: No existe. Si la UI es lenta, pierde frames.
- **Thread-safety**: No requerida en v1.0. Todo corre en un solo hilo.

### 4.8 `events/event_types.py` — Tipos de Evento

**Responsabilidad**: Define el dataclass `EngineEvent` inmutable y las funciones de serialización/deserialización a JSON para el event log.

**Implementación según Event System sección 3**:

```python
from dataclasses import dataclass
from uuid import UUID, uuid4
from typing import Any
import time
import json


@dataclass(frozen=True)
class EngineEvent:
    event_id: UUID
    type: str
    turn_number: int
    timestamp: float
    payload: dict[str, Any]
    protagonist_id: str | None = None
    episode_id: str | None = None

    @classmethod
    def create(
        cls,
        event_type: str,
        turn_number: int,
        payload: dict[str, Any],
        protagonist_id: str | None = None,
        episode_id: str | None = None,
    ) -> 'EngineEvent':
        """Factory method: genera UUID y timestamp automáticamente."""
        return cls(
            event_id=uuid4(),
            type=event_type,
            turn_number=turn_number,
            timestamp=time.monotonic(),
            payload=payload,
            protagonist_id=protagonist_id,
            episode_id=episode_id,
        )


def event_to_dict(event: EngineEvent) -> dict[str, Any]:
    """Serializa un EngineEvent a un diccionario JSON-compatible."""
    return {
        "event_id": str(event.event_id),
        "type": event.type,
        "turn_number": event.turn_number,
        "timestamp": event.timestamp,
        "payload": event.payload,
        "protagonist_id": event.protagonist_id,
        "episode_id": event.episode_id,
    }


def event_from_dict(data: dict[str, Any]) -> EngineEvent:
    """Deserializa un diccionario a un EngineEvent."""
    return EngineEvent(
        event_id=UUID(data["event_id"]),
        type=data["type"],
        turn_number=data["turn_number"],
        timestamp=data["timestamp"],
        payload=data["payload"],
        protagonist_id=data.get("protagonist_id"),
        episode_id=data.get("episode_id"),
    )
```

### 4.9 `persistence/repository.py` — Interfaz de Persistencia

**Responsabilidad**: Clase base abstracta que define el contrato de persistencia. Todo acceso a almacenamiento en el motor pasa por ella (restricción #7 del PRD).

```python
@dataclass(frozen=True)
class SavedGame:
    head: int          # posición del último evento de la partida
    turn_number: int   # los turnos sin efectos no dejan evento
    log_version: int
    world_fingerprint: str


class WorldStateRepository(ABC):
    @abstractmethod
    def save_game(
        self, world_id: str, slot: str, events: Sequence[EngineEvent],
        after: int | None, turn_number: int, log_version: int,
        world_fingerprint: str,
    ) -> int:
        """Apende `events` tras la posición `after`, hace que `slot` apunte al
        último y retorna su posición. Todo o nada."""

    @abstractmethod
    def find_save(self, world_id: str, slot: str) -> SavedGame | None: ...

    @abstractmethod
    def get_history(self, head: int) -> list[EngineEvent]:
        """La cadena de eventos que termina en `head`, en orden."""

    @abstractmethod
    def list_saves(self, world_id: str) -> list[SaveSummary]:
        """Las ranuras usadas de un mundo, en orden."""
```

Errores: `RepositoryError` y sus subclases `CorruptEventError(event_id, cause)` e `IncompatibleSaveError(found, expected)`.

### 4.10 `persistence/sqlite_repository.py` — Implementación SQLite

`SQLiteWorldStateRepository(db_path)` implementa la interfaz con SQLAlchemy sobre un único archivo, que puede guardar partidas de varios mundos. El archivo y su carpeta se crean al guardar por primera vez (`Base.metadata.create_all`; Alembic no está inicializado). Cualquier fallo de almacenamiento sale como `RepositoryError`.

### 4.11 `persistence/event_log.py` — Partidas guardadas (Event Sourcing)

**Responsabilidad**: `EventSourcingSaveSystem` recuerda los eventos de la partida en curso, los guarda y reconstruye partidas a partir de ellos. `build_session(..., repository=...)` lo crea antes de empezar el primer episodio.

**Reglas** (normativas, probadas en `tests/test_integration/test_save_and_load.py`):

- **P1 — Una partida es una lista de eventos.** Empieza por `episode_started` y contiene todo lo que cambia el `WorldState`: los 6 eventos de cambio de estado, `episode_started`, `episode_transition` y `protagonist_switched`. `action_resolved` con efectos se guarda como auditoría y el replay lo omite. Un cambio de estado sin evento es un defecto.
- **P2 — El log solo crece y es una cadena.** Cada evento apunta al anterior y una ranura apunta al último. Cargar una partida antigua y seguir jugando abre una rama; las demás ranuras no cambian.
- **P2b — Deshacer no borra nada guardado.** La partida vuelve al evento anterior y lo que venga después abre una rama, como al cargar. Un evento ya guardado no se escribe dos veces.
- **P3 — Se escribe al guardar.** Los eventos esperan en memoria hasta `GUARDAR`, que los escribe junto con la ranura en una sola transacción. Lo no guardado se pierde al salir.
- **P4 — Cargar es reproducir.** El replay parte de un mundo recién leído, no emite nada por el bus y usa el mismo código que el juego para entrar y salir de episodios. Al terminar se cambian a la vez estado, grafo y meta. No hay snapshots: reproducir cuesta lo que cuesta leer los YAML.
- **P5 — Los fallos se dicen.** Guardar y cargar son llamadas directas, no handlers del bus: un error emite `error_output` (`save_failed`, `load_failed`, `save_incompatible`, `missing_slot`, `invalid_slot`, `no_repository`, `no_saves`, `saves_unreadable`), la partida en curso queda como estaba y se puede volver a guardar.
- **P6 — Versión.** `LOG_VERSION` sube cuando cambia el significado o el payload de un evento persistido. La ranura guarda además una huella (SHA-256) de todos los YAML del mundo: `world.yaml`, `episodes/`, `shared/`, la carpeta de cada episodio y lo importado. Lo demás que haya en su carpeta (`tui/`, `tests/`) no cuenta. Una partida de otra versión del log se rechaza con `save_incompatible`. Una de otra versión del mundo se reproduce sobre el mundo de hoy, y solo se rechaza con `save_incompatible` si falta algo de lo que nombra: una entidad, un sitio, un paso o un episodio. Así una mejora de los textos o de las reglas no deja sin partidas a nadie; lo que ya pasó no cambia, y lo nuevo vale desde que se carga. Al guardarla de nuevo queda con la huella de hoy. `loadable`, en la lista de ranuras, lo comprueba igual. En una partida de la misma versión, un evento ilegible o que no encaja falla con `CorruptEventError`.

### 4.12 `entities/loader.py` — Cargador YAML de Entidades

**Responsabilidad**: Escanea directorios de archivos YAML, los valida con Pydantic, y construye los objetos `Entity`, `HyperEdge`, `MacroEdge` y `Episode` que el motor consume.

**Dependencias**:
- `entities/entity.py` — `Entity`
- `pyyaml` — parsing YAML
- `pydantic` — validación de esquemas

**Interfaz pública**:

```python
class EntityLoader:
    def __init__(self, world_path: str) -> None:
        """
        world_path: ruta al directorio del mundo (ej: "fortress-games/fortaleza/").
        """
        ...

    def load_world_config(self) -> dict[str, Any]:
        """Carga y valida world.yaml. Retorna el diccionario de configuración."""
        ...

    def load_episodes(self) -> list['Episode']:
        """Carga todos los episodios desde episodes/*.yaml.

        Omite exactamente el archivo `answers.yaml` (ver §4.20).
        """
        ...

    def load_shared_entities(self, episode_id: str) -> list[Entity]:
        """Carga entidades compartidas (player, vocabulario) desde shared/."""
        ...

    def load_vocabulary(self, world_path: str | None = None) -> 'Vocabulary' | None:
        """
        Carga el vocabulario del mundo desde `<world>/shared/vocabulary.yaml`.
        Retorna None si el archivo no existe (el parser usa su cascada de
        defaults). El `Vocabulary` resultante contiene: verbs, stopwords,
        prepositions, speech_markers, speech_verbs, messages (texto del
        narrador por error_code/system code), movement_verbs y
        system_commands.
        """
        ...

    def load_rooms(self, episode_id: str) -> list[Entity]:
        """Carga todas las rooms desde episode-XX/rooms/*.yaml."""
        ...

    def load_items(self, episode_id: str) -> list[Entity]:
        """Carga todos los ítems desde episode-XX/items/*.yaml."""
        ...

    def load_npcs(self, episode_id: str) -> list[Entity]:
        """Carga todos los NPCs desde episode-XX/npcs/*.yaml."""
        ...

    def load_macro_edges(self, episode_id: str) -> list['MacroEdge']:
        """Carga aristas Macro y expande las bidireccionales según §3.3."""
        ...

    def load_hyper_edges(self, episode_id: str) -> list['HyperEdge']:
        """Carga todas las Hiper-Aristas desde episode-XX/actions/*.yaml."""
        ...

    def load_episode_data(
        self, episode_id: str, episode: 'Episode'
    ) -> dict[str, Any]:
        """
        Carga todos los datos de un episodio:
        {
            'rooms': [...],
            'items': [...],
            'npcs': [...],
            'macro_edges': [...],
            'hyper_edges': [...],
        }
        """
        ...

    def validate_world(self) -> list[str]:
        """
        Valida la integridad del mundo:
        - Sin referencias colgantes (toda entidad referenciada existe).
        - Sin empates de orden entre Hiper-Aristas que casan con lo mismo (E5).
        - Todas las banderas en predicados flag/flag_not declaradas.
        - Todas las start_anchor existen.
        - carry_over: ítems y banderas existen en el episodio origen.
        - Todas las rooms alcanzables desde start_anchor.

        Retorna una lista de mensajes de error. Lista vacía = mundo válido.
        """
        ...
```

**Validación con Pydantic**:

Cada tipo de archivo YAML tiene un modelo Pydantic que valida su estructura antes de convertirlo a dataclass:

```python
from dataclasses import dataclass, field
from pydantic import BaseModel


@dataclass
class Vocabulary:
    """Vocabulario del mundo cargado desde shared/vocabulary.yaml."""
    language: str
    verbs: dict[str, list[str]]
    stopwords: list[str]
    prepositions: dict[str, list[str]]
    speech_markers: list[str]
    speech_verbs: list[str]
    messages: dict[str, str] = field(default_factory=dict)
    movement_verbs: list[str] = field(default_factory=list)
    system_commands: dict[str, list[str]] = field(default_factory=dict)
    opening_verbs: list[str] = field(default_factory=list)        # T8
    all_words: list[str] = field(default_factory=list)            # T9
    carried_first_verbs: list[str] = field(default_factory=list)  # entre homónimos, primero lo que se lleva
    # Cómo se buscan los nombres (§4.15)
    name_choice: str = "best"                                     # "best" | "first"
    scopes: dict[str, list[str]] = field(default_factory=dict)    # verbo, "@instrument" o "@context" → "around", "carried"
    speaking_verbs: list[str] = field(default_factory=list)       # vacío = todos
    instrument_verbs: list[str] = field(default_factory=list)     # vacío = todos
    recipient_verbs: list[str] = field(default_factory=list)      # vacío = todos
    directions: dict[str, list[str]] = field(default_factory=dict)  # pasaje → otras palabras; solas, es moverse
    strip_speech: bool = False                                    # quitar las stopwords de lo que se dice
    loose_orders: bool = False                                    # la orden es la primera palabra que dice algo


class PluginConfigYAML(BaseModel):
    plugin: str
    options: dict[str, Any] = {}


class WorldYAML(BaseModel):
    """Modelo Pydantic de world.yaml (PRD 4.8, GDD 3.1)."""
    world_id: str
    name: str
    language: str = "es"                                     # default "es"
    protagonists: list[str] = []                             # ids de shared/; el primero empieza activo
    defeat_flag: str = "player_dead"                         # regla T4
    imports: list[str] = []                                  # bibliotecas de acciones (§3.2)
    prompt: str = "> "                                       # lo que se lee antes de cada comando
    parser: str | PluginConfigYAML = PluginConfigYAML(plugin="classic")
    narrator: str | PluginConfigYAML = PluginConfigYAML(plugin="template")


class EntityYAML(BaseModel):
    entity_id: str
    type: str
    name: str
    components: dict[str, Any] = {}
    spatial_anchor: str | None = None


class HyperEdgeYAML(BaseModel):
    hyper_edge_id: str
    name: str
    priority: int = 0
    clique: CliqueYAML
    operators: list[dict[str, Any]] = []
    output: str | None = None
    when: list[dict[str, Any]] = []
    time_passes: bool | int = True
    refusal: str | None = None


class CliqueYAML(BaseModel):
    subject: str | None = None
    verb: str
    target: str | None = None
    instrument: str | None = None
    context: str | None = None
    instrument_not: str | None = None
    instrument_any: bool = False
    flag: str | None = None
    flag_not: str | None = None
    component: dict[str, str] | None = None
```

### 4.13 `plugins/parser_interface.py` — Interfaz de Parser

**Responsabilidad**: Define el contrato que todo parser debe implementar (PRD 5). Es una clase abstracta con la propiedad `language` y un único método de parseo.

**Interfaz pública**:

```python
from abc import ABC, abstractmethod


class ParserInterface(ABC):
    """Interfaz que todo parser debe implementar (PRD 5, GDD 2.5)."""

    def __init__(self, language: str = "es") -> None:
        self._language = language

    @property
    @abstractmethod
    def language(self) -> str:
        """Código de idioma en el que opera el parser (p. ej. 'es', 'en')."""
        ...

    @abstractmethod
    def parse(self, raw_text: str, view: 'PerceptionView') -> 'ParsedCommand':
        """
        Parsea texto crudo del jugador en una tupla estructurada.

        Args:
            raw_text: texto ingresado por el jugador.
            view: lo que percibe el protagonista activo (§4.14).

        Returns:
            ParsedCommand con subject, verb, target, context, instrument resueltos.
        """
        ...

    def choose(self, raw_text: str, names: Mapping[str, str]) -> str | None:
        """Clave del nombre que elige el texto tras un comando ambiguo (§3.7).

        None si no elige ninguno o siguen encajando varios. Opcional.
        """
        return None
```

Lo que el parser no entiende va en `ParsedCommand.problems` (§3.7).

### 4.14 `plugins/narrator_interface.py` — Interfaz de Narrador

**Responsabilidad**: Define el contrato que todo narrador debe implementar (PRD 6). El narrador se suscribe al EventBus y produce texto para el jugador.

**Interfaz pública**:

```python
from abc import ABC, abstractmethod


class NarratorInterface(ABC):
    """Interfaz que todo narrador debe implementar (PRD 6, GDD 2.5)."""

    def __init__(self, language: str = "es") -> None:
        self._language = language

    @property
    @abstractmethod
    def language(self) -> str:
        """Código de idioma en el que opera el narrador (p. ej. 'es', 'en')."""
        ...

    @property
    def faithful(self) -> bool:
        """Si muestra los textos del mundo tal cual. Por defecto, no."""
        return False

    def narrates(self, event_type: str) -> bool:
        """Si los eventos de ese tipo pueden darle algo que decir. Por defecto, todos.

        Solo para esos se calcula la vista y se llama a handle_event.
        """
        return True

    @abstractmethod
    def initialize(self, event_bus: 'EventBus') -> None:
        """
        Se suscribe a los eventos relevantes del EventBus.
        El narrador es responsable de registrar sus propios handlers.
        """
        ...

    @abstractmethod
    def handle_event(self, event: 'EngineEvent', view: 'PerceptionView') -> str | None:
        """
        Maneja un evento del motor y retorna texto para mostrar al jugador.
        Retorna None si el evento no produce salida de texto.

        Eventos que típicamente producen texto:
        - entity_entered → descripción de la habitación
        - action_output → texto del campo output de la Hiper-Arista
        - error_output → mensaje de error
        - episode_completed → texto de victoria
        - game_over → texto de derrota
        - system_message → mensaje del sistema
        """
        ...
```

**Lo que ve un plugin** (`engine/perception.py`). Parser y narrador reciben un `PerceptionView`, nunca el `WorldState`: no pueden cambiar la partida ni contar lo que está oculto. Es inmutable y lleva:

- `protagonist_id`, `protagonist` y `place`: quién se controla y dónde está.
- `around` y `carried`: lo que hay en el lugar y lo que lleva encima.
- `passages`: los pasajes a la vista. Uno con `revealed_by` no aparece hasta que se descubre, y nunca se dice qué exigen.
- `recent`: los últimos 10 textos que leyó el jugador.

De cada cosa solo se da `entity_id`, `name` y `description`. Ni banderas, ni otros componentes, ni contenidos, ni lo que está en el limbo o en otro lugar. Al cambiar de episodio, la vista ya es la del nuevo cuando se anuncia.

**Fidelidad del texto** (`world.yaml`, `text_fidelity`). Con `strict`, el mundo solo acepta narradores que muestran sus textos tal cual (`faithful`); con otro no arranca, tampoco si se pide con `--narrator`. Con `decorated`, el valor por defecto, vale cualquiera. `faithful` es `False` salvo que el narrador diga lo contrario. Fortaleza usa `strict`.

> **Límite:** la vista no filtra los eventos. Un narrador suscrito al bus recibe también los de estado (`flag_set`, por ejemplo); uno con IA solo debe pasar a su modelo los que cuentan algo al jugador.

### 4.15 `plugins/classic_parser.py` — Parser Clásico V1

**Responsabilidad**: Implementación del parser clásico que replica el comportamiento del parser original de Fortaleza (Turbo Pascal 7). Reconoce 37 verbos (canónicos + grupos de sinónimos, según `fortress-games/fortaleza/docs/07-vocabulary.md`), ~180 sustantivos, con matching parcial, normalización de tildes y filtrado de stopwords V2.

**Dependencias**:
- `plugins/parser_interface.py` — `ParserInterface`

**Interfaz pública**:

```python
class ClassicParser(ParserInterface):
    """
    Parser V1: réplica del parser original de Fortaleza (PRD 5, GDD 2.5).

    Características:
    - 37 verbos reconocidos: inventario ORIGINAL de Fortaleza según
      fortress-games/fortaleza/docs/07-vocabulary.md (autoritativo), con verbos canónicos + grupos de
      sinónimos — NO es una lista genérica de aventura textual.
    - ~180 sustantivos (nombres de entidades + sinónimos).
    - Matching parcial de nombres ("Puerta Principal" coincide con "Puerta").
    - Normalización de tildes: áéíóúüñ → aeiouun.
    - Stopwords V2: LA, EL, LOS, LAS, UN, UNA, AL, DEL, POR.
    - Sintaxis: VERBO [SUSTANTIVO] [PREPOSICIÓN SUSTANTIVO].

    V1 es una réplica fiel e intencional del parser original de Fortaleza y se
    mantiene simple (el matching de sustantivos usa solo `entity.name`). El
    español más rico (clíticos, multi-objeto, mapeo inteligente de verbos) se
    delega al plugin NLP basado en spaCy planificado — ver #91.
    """

    # Stopwords V2 (PRD 5). Desviación documentada del V1 sugerido en
    # docs/12-engine-gap-analysis.md P7: V2 = {LA, EL, POR, AL} + {UN, UNA, DEL,
    # LOS, LAS}. Es la lista que ya usa MinimalParser, V1 ⊂ V2 y mejora la UX.
    STOPWORDS: set[str] = {"LA", "EL", "LOS", "LAS", "UN", "UNA", "AL", "DEL", "POR"}

    # Verbos del parser clásico (PRD 7.1, fortress-games/fortaleza/docs/07-vocabulary.md).
    # Grupos de sinónimos (todos se resuelven al verbo canónico):
    #   ATRAVESAR/IR/CRUZAR/PASAR → ir      OBSERVAR/MIRAR → mirar
    #   TOMAR/COGER → tomar                 LEER/VER/EXAMINAR → examinar
    #   SOLTAR/DEJAR → dejar                ROMPER/FORZAR/DESTROZAR → romper
    #   PREGUNTAR/INTERROGAR → interrogar   REGALAR/DAR → dar
    #   MATAR/ASESINAR → matar              ABANDONAR/TERMINAR → terminar
    #   MIAR/ORINAR → orinar
    # Formas manejadas sin grupo: INVENTARIO, ABRIR, PESAR, SALVAR, EJECUTAR,
    # TODO, PORCIENTO, CLS, CON, A, DICIENDO, RESPONDIENDO, ESPERAR.
    VERBS: set[str] = {
        "IR", "ATRAVESAR", "CRUZAR", "PASAR",
        "TOMAR", "COGER",
        "SOLTAR", "DEJAR",
        "ABRIR",
        "MATAR", "ASESINAR",
        "OBSERVAR", "MIRAR",
        "LEER", "VER", "EXAMINAR",
        "ROMPER", "FORZAR", "DESTROZAR",
        "PREGUNTAR", "INTERROGAR",
        "INVENTARIO",
        "REGALAR", "DAR",
        "CON", "A",
        "ABANDONAR", "TERMINAR",
        "RESPONDIENDO", "DICIENDO",
        "EJECUTAR", "SALVAR",
        "PORCIENTO", "TODO", "PESAR",
        "MIAR", "ORINAR",
        "CLS",
    }

    # Vocabulario por defecto en código: {canónico: [sinónimos]} + stopwords V2.
    # Fallback del parser cuando no se recibe `vocabulary` y tampoco existe
    # worlds/<nombre>/shared/vocabulary.yaml (ver GDD 3.1).
    DEFAULT_SPANISH_VOCABULARY: dict[str, list[str]] = {
        "IR": ["ATRAVESAR", "CRUZAR", "PASAR"],
        "TOMAR": ["COGER"],
        "DEJAR": ["SOLTAR"],
        "MIRAR": ["OBSERVAR"],
        "EXAMINAR": ["LEER", "VER"],
        "ROMPER": ["FORZAR", "DESTROZAR"],
        "INTERROGAR": ["PREGUNTAR"],
        "DAR": ["REGALAR"],
        "MATAR": ["ASESINAR"],
        "TERMINAR": ["ABANDONAR"],
        "ORINAR": ["MIAR"],
    }

    def __init__(self, vocabulary: dict[str, list[str]] | None = None) -> None:
        """
        vocabulary: diccionario de sinónimos {canónico: [sinónimos]}.
        Resolución de vocabulario en cascada:
        1. El dict `vocabulary` recibido (si no es None).
        2. worlds/<nombre>/shared/vocabulary.yaml del mundo (si el archivo existe).
        3. DEFAULT_SPANISH_VOCABULARY (constante en código, mismo inventario de
           37 verbos + stopwords V2).
        """
        ...

    def parse(self, raw_text: str, view: 'PerceptionView') -> 'ParsedCommand':
        """
        Algoritmo de parseo:
        1. Normalizar: mayúsculas → minúsculas, tildes → ASCII.
        2. Tokenizar por espacios.
        3. Filtrar stopwords.
        4. Identificar verbo (primer token que matchea VERBS).
        5. Identificar target: buscar tokens restantes contra nombres de entidades
           en la room actual o inventario del protagonista, con matching parcial.
        6. Identificar instrument: tokens después de preposición "CON".
        7. Retornar ParsedCommand con entity_ids resueltos.
        """
        ...

    def _normalize(self, text: str) -> str:
        """Normaliza texto: minúsculas, tildes a ASCII."""
        ...

    def _match_entity(
        self, name: str, candidates: list['Entity']
    ) -> 'Entity' | None:
        """
        Busca una entidad por nombre con matching parcial.
        "Puerta Principal" matchea con entity.name == "Puerta principal".
        Retorna la entidad o None.
        """
        ...
```

**Cómo busca los nombres.** Cada mundo elige en `shared/vocabulary.yaml`:

- `name_choice: best` (lo normal): gana el nombre que mejor encaja, y un empate se pregunta (§3.7). Con `first` gana el primero de la lista de lo que se ve (§4.4) que contiene lo escrito, sin preguntar. Al abrir un pasaje, su otro lado se busca igual: lo primero de allí que contiene lo escrito, que puede no ser la misma puerta, y se abre si puede.
- `scopes`: dónde busca cada verbo, `around` (el lugar) o `carried` (lo que se lleva). `@instrument` y `@context` lo dicen para esos papeles.
- `speaking_verbs`, `instrument_verbs`, `recipient_verbs`: qué verbos aceptan palabras, un «con» o un «a». En los demás, eso es parte del nombre.
- Un verbo puede tener varias palabras (`echar abajo`). Gana el más largo, y sus últimas palabras pueden cerrar la orden: «echar abajo la puerta» y «echar la puerta abajo».
- `order_separators` (`[luego, "."]`) parte lo escrito en varias órdenes, un turno cada una. Si una falla, no se entiende del todo, acaba en una pregunta (E11) o termina el juego, las demás no se dan.
- `repeat_words` (`[otra vez]`), solas, dan otra vez la última orden.
- `pronouns` (`[lo, la]`) son la última cosa que fue objeto de un comando (`PerceptionView.mentioned`), si sigue al alcance. Ni ella ni la última orden se guardan en la partida.
- `conjunctions` (`[y, ","]`) unen varias cosas para un verbo: «toma la vela y la pala». El parser da un comando por cosa (`ParsedCommand.others`) y el motor los resuelve de uno en uno **en un solo turno**: cada uno con su regla y su respuesta (`vela: Tomada.`, plantilla `about_each`), aunque otro falle; las reglas `@tick` y la meta van una vez, al final. Una cosa cuyo nombre contiene la conjunción sigue siendo una. Solo une objetivos, y no pasajes. Si lo que sigue a la conjunción empieza por un verbo y no es una cosa a la vista, es otra orden, con su propio turno (`ParsedCommand.then`): «toma la vela y ve al norte»; una dirección sola también.
- `except_words` (`[menos]`) dejan cosas fuera de «todo»: «toma todo menos la vela y la pala» (`ParsedCommand.spared`). Lo que no está al alcance no hace falta excluirlo.
- `address_marks` (`[","]`) y `address_verbs` (`{decir: [que]}`) parten a quién se habla de lo que debe hacer (E10): «robot, sal» o «di al robot que salga». Un signo entre las palabras de `address_verbs` abre lo que se dice, y el que lo cierra se quita: con `{decir: [que, '"']}`, «di al robot "sal"». Lo que empieza por otro verbo o una dirección es una orden normal, así que la coma puede ser también conjunción.
- **«Todo», cosa por cosa.** Si el mundo escribe reglas del verbo `@each <verbo>`, «todo» con ese verbo son las cosas al alcance que alguna acepta, primero lo último que se movió, y cada una se resuelve como arriba. Si no acepta ninguna, o no hay reglas, responde la regla con `@all`.
- `directions`: `{norte: [n]}` hace que «norte» o «n», solos o tras un verbo de movimiento, sean cruzar el pasaje de ese nombre, con sus condiciones. Si no lo hay, la orden no nombra a nadie y una regla con `@absent` puede contestar.
- El componente `aliases` de una cosa es la lista de sus otros nombres. El nombre exacto gana al alias exacto; dos cosas con el mismo alias en el mismo sitio son `ambiguous`.
- `strip_speech`: también se quitan las stopwords de lo que se dice.
- `loose_orders: true`: manda la primera palabra que dice algo. Las stopwords que tenga delante no cuentan («la toma vela»), ni lo que siga a un comando de sistema («inventario vela»). Sin ella, eso no se entiende.

Los robots (`solve`, el explorador) leen lo mismo: si el verbo de moverse no acepta palabras, dicen la contraseña al abrir y luego cruzan.

### 4.16 `plugins/template_narrator.py` — Narrador por Plantillas V1

**Responsabilidad**: Narrador que emite texto directamente desde los datos del mundo (campo `output` de Hiper-Aristas, `description` de rooms, mensajes de sistema). Sin generación de texto — es el texto exacto definido por el diseñador.

**Dependencias**:
- `plugins/narrator_interface.py` — `NarratorInterface`
- `events/event_bus.py` — `EventBus`

**Interfaz pública**:

```python
class TemplateNarrator(NarratorInterface):
    """
    Narrador V1: texto directo desde datos del mundo (PRD 6, GDD 2.5).

    Responsable de TODO el texto que ve el jugador:
    - Descripciones de habitaciones (entity_entered → room.components.description)
    - Output de acciones (action_output → texto del campo output de Hiper-Arista)
    - Mensajes de error (error_output → mensaje)
    - Mensajes de sistema (system_message → mensaje)
    - Textos de victoria/derrota (episode_completed, game_over)
    """

    def __init__(self, templates: dict[str, str] | None = None) -> None:
        """
        templates: diccionario con textos de sistema (guardado, carga, etc.).
        Si es None, usa templates por defecto.
        """
        ...

    def initialize(self, event_bus: 'EventBus') -> None:
        """Se suscribe a eventos que producen texto para el jugador."""
        event_bus.subscribe("entity_entered", self._on_entity_entered)
        event_bus.subscribe("action_output", self._on_action_output)
        event_bus.subscribe("error_output", self._on_error_output)
        event_bus.subscribe("episode_completed", self._on_episode_completed)
        event_bus.subscribe("game_over", self._on_game_over)
        event_bus.subscribe("system_message", self._on_system_message)
        event_bus.subscribe("entity_described", self._on_entity_described)
        event_bus.subscribe("entity_examined", self._on_entity_examined)
        event_bus.subscribe("inventory_listed", self._on_inventory_listed)

    def handle_event(
        self, event: 'EngineEvent', view: 'PerceptionView'
    ) -> str | None:
        """Despacha el evento al handler correspondiente. Retorna el texto o None."""
        ...

    def _on_entity_entered(self, event: 'EngineEvent') -> str | None:
        """Retorna la descripción de la room desde el payload del evento."""
        ...

    def _on_action_output(self, event: 'EngineEvent') -> str | None:
        """Retorna el texto del campo output de la Hiper-Arista."""
        ...

    def _on_error_output(self, event: 'EngineEvent') -> str | None:
        """Retorna el mensaje de error."""
        ...
```

**Textos de un mundo.** Además de los mensajes:

- Un texto vacío calla ese evento: `entity_entered: ""` no anuncia la llegada.
- `inventory_listed.<n>` sustituye a `inventory_listed` cuando quedan justo `n` por cargar.
- `greetings` (opción del narrador): `{hora: texto}`. Al empezar se lee el de la última hora ya pasada; antes de la primera, ninguno.
- `{NOMBRE}` en mayúsculas escribe el valor de `{nombre}` en mayúsculas.
- Al abrir: `system_message.text_spoken` (lo que se dice), `riddle_solved` (el pasaje tenía pregunta) y `passage_one_way` (no hay vuelta). `error_output.closed_on_crossing` es para quien cruza sin abrir.
- **Listas con texto propio.** `{contents:@escena}`, `{inside:@escena}` y `{carried:@escena}` presentan, una por línea, las cosas del lugar, las que contiene el objetivo o las que lleva el protagonista. Lo que se dice de cada una lo deciden las reglas del verbo `@escena`, que el mundo nombra como quiera: habla la primera que acepta la cosa como `target`, con sus condiciones, prioridad y comodines. Si no hay ninguna, o su texto es vacío, la cosa no aparece; una lista vacía se lleva su salto de línea. Si el texto de una acción o de una regla de turno se queda en nada, no se emite `action_output`: no se dice nada, tampoco el «Hecho.» del narrador.
  - El texto de una regla puede abrir otra lista (`{inside:@fila}`) para lo que hay dentro. Nada se presenta dentro de su propia presentación.
  - Son verbos que empiezan por `@` (salvo `@tick`): ningún comando los dispara, no llevan operadores, y ni el solucionador ni `available_actions` los ven. `validate` avisa de una lista sin reglas.
  - El orden es el de siempre (§4.4); con `{contents:@escena|newest}`, primero lo último que se movió.
  - Los pasajes no se presentan así.
- En el texto de una acción: `{contents_lines}` (una cosa por línea) y `{said_target}`, `{said_instrument}`, `{said_context}` (lo que se escribió). `{said}` y `{last_word}`, en E9.

**Nota (Epic #3 — plugin factory)**: `TemplateNarrator` expone además la propiedad `language` (default `"es"`). La factory de plugins (`create_narrator`) la inyecta desde el `world.yaml` del mundo para que los mensajes de sistema y las plantillas sigan el idioma del mundo (ver §9.2).

### 4.17 `cli/main.py` — Punto de Entrada CLI

**Responsabilidad**: Interfaz de línea de comandos para ejecutar el motor, validar mundos y correr walkthroughs. Usa `argparse` de stdlib.

**Interfaz pública**:

```python
def main() -> None:
    """
    Punto de entrada CLI.

    Comandos:
      fortress-engine run <world_path> [--load SLOT] [--saves FILE]
          Inicia el juego. Lee comandos de stdin, escribe salida a stdout.

      fortress-engine validate <world_path>
          Valida la integridad de los datos del mundo. Retorna 0 si es válido.

      fortress-engine test <world_path> --walkthrough <file>
          Ejecuta un walkthrough (archivo de comandos, uno por línea) y verifica
          que el goal del episodio se cumple al final.
    """
    ...
```

**Protocolo stdin/stdout**:
- El motor lee una línea de stdin por turno (comando del jugador).
- La salida del narrador se escribe a stdout.
- Los eventos del motor son consumidos internamente por los suscriptores (narrador, save system). La UI de terminal simplemente imprime el texto producido por el narrador.
- El código de salida es 0 si el juego terminó normalmente, 1 si hubo error.

### 4.18 `autoplay/runtime.py` — GameRuntime (herramienta de desarrollo)

**Responsabilidad**: Cablea un motor completo para `(world_path, episode_id)`, ejecuta un turno por paso y captura/restaura el estado mutable de forma barata. Es la base de herramientas de exploración y resolución; el motor real sigue siendo la función de transición y el runtime no añade lógica de mundo.

**Dependencias**: `build_session` (`engine/session.py`) con `single_episode=True`. No importa ningún otro módulo de `autoplay`.

**Interfaz pública** (`fortress_engine.autoplay` exporta `GameRuntime`, `StepResult`, `Checkpoint`):

```python
@dataclass(frozen=True)
class StepResult:
    command: str
    ok: bool                        # sin error_output y sin game_over
    error_code: str | None = None   # payload.error_code del primer error_output
    gate_code: str | None = None    # payload.data.gate_code de ese error
    game_over: bool = False
    goal_reached: bool = False      # hubo episode_completed en este paso
    output: str = ""                # action_output del paso, unidos por espacio

@dataclass
class Checkpoint:
    entities: dict[str, tuple[str | None, dict]]  # solo difieren del baseline
    flags: dict[str, bool]                        # copia completa
    opened_passages: frozenset[str]               # pasajes abiertos durante el juego
    turn_number: int

class GameRuntime:
    def __init__(self, world_path: str | Path, episode_id: str) -> None: ...
    def anchor(self) -> str | None: ...                  # spatial_anchor del protagonista
    def parse(self, command: str) -> ParsedCommand: ...  # puro, no toca el estado
    def step(self, command: str) -> StepResult: ...      # exactamente un turno
    def checkpoint(self) -> Checkpoint: ...
    def restore(self, cp: Checkpoint) -> None: ...
    def state_key(self, cp: Checkpoint | None = None) -> Hashable: ...
```

**Contrato**:

| Tema | Decisión |
|------|----------|
| Protagonista | El primero que declara `protagonists` en `world.yaml`. |
| Episodio | Se construye un `EpisodeManager` con **solo** el episodio elegido (`KeyError` si no existe). Completar el objetivo emite `episode_completed` pero no descarga el grafo ni cambia el conjunto de entidades, aunque el mundo tenga episodios sucesores. |
| Baseline | Estado tras `start_episode`; los checkpoints son diffs contra él. |
| `step` | Cuenta un turno en `turns`; una excepción del motor se devuelve como `StepResult(ok=False, error_code="exception")` y nunca se propaga. Los eventos no se acumulan entre pasos. |
| `restore` | Muta **en el sitio** (mismos objetos `WorldState`, `Entity`, `components`, `flag_book` y `opened_passages`); restablece al baseline y aplica el diff con copias profundas. |
| `state_key` | Clave hashable y canónica (entidades, banderas verdaderas, pasajes abiertos); excluye `turn_number` y banderas falsas. |
| Capacidad | El runtime no define ningún `max_weight` por defecto: ausente, `null` o `false` es ilimitada y un valor numérico (incluido `0`) es un límite explícito, tal como lo decide el motor (PRD 4.4). |

### 4.19 `autoplay/domain.py` — Dominio de acciones (herramienta de desarrollo)

**Responsabilidad**: Convierte lo que el mundo define (aristas Macro, Hiper-Aristas, cliques, operadores) en comandos candidatos verificados por el parser real, y ofrece una heurística **solo consultiva**. No hace búsqueda ni emite veredictos. El motor real, vía `GameRuntime`, sigue siendo la función de transición.

**Dependencias**: `GameRuntime` y `DualGraphEngine.iter_macro_edges()` / `iter_hyper_edges()`. No importa el motor de reglas ni `Entity.type`.

**Interfaz pública** (`fortress_engine.autoplay` exporta `ActionDomain`, `CandidateSet`, `CommandSpec`, `RAction`, `Rejected`, `candidates`):

```python
@dataclass(frozen=True)
class CommandSpec:   # kind "move"|"act", verb, target, context, instrument, passage, speech, edge_id
@dataclass(frozen=True)
class RAction:       # spec, pre: frozenset[Fact], add: frozenset[Fact], command: str | None
@dataclass(frozen=True)
class CandidateSet:  # actions, unrenderable: tuple[Rejected, ...], skipped: tuple[Rejected, ...]

class ActionDomain:
    def __init__(self, runtime: GameRuntime) -> None: ...
    actions: tuple[RAction, ...]                    # modelo relajado estático (command=None)
    def candidates(self) -> CandidateSet: ...
    def facts(self) -> frozenset[Fact]: ...
    def h(self, facts) -> float: ...                # puro, consultivo, siempre finito
    def rank(self, candidates, facts) -> CandidateSet: ...

def candidates(runtime: GameRuntime) -> CandidateSet: ...
```

**Contrato**:

| Tema | Decisión |
|------|----------|
| Movimiento | Una acción por arista Macro que sale del anchor actual (`iter_macro_edges`). Texto: `"{movement_verbs[0]} {passage}"`; si la arista tiene `requires_text` y sigue cerrada se añade `"{speech_markers[0]} {texto}"`. Las palabras salen del `Vocabulary`, nunca de literales. |
| Hiper-Aristas | Todas las del episodio; las que exigen otro `location` y las de target `@all` o `@passage` salen en `skipped`. Los comodines `target`/`instrument` `"*"` se concretan sobre las entidades presentes (anchor + inventario, sin el protagonista). El comando usa `Entity.name` y las preposiciones `recipient[0]` (context) e `instrument[0]` del vocabulario. |
| Verificación | Todo comando se pasa por `runtime.parse()`; solo entra en `actions` si verbo, target, context, instrument (y texto hablado) se resuelven a lo previsto. |
| Nada se pierde | `unrenderable`: el parser no reproduce la acción (o falta vocabulario), con razón. `skipped`: faltan participantes concretos o no hay entidades para un comodín, con razón. Los predicados de clique (flags, instrumento, capacidad) **no** filtran: los valida el motor. |
| Protagonista | `runtime.protagonist_id`; sin literales ni consulta de `Entity.type`. Las salas son los extremos de las aristas Macro. |
| Modelo relajado | Hechos `at`, `loc`, `gone`, `flag`, `comp` y el derivado `here`. Solo suma efectos positivos (FLAG `false` y borrados no aportan); las precondiciones negativas y los `forbids_*` se ignoran. Sirve únicamente para ordenar. |
| `h` / `rank` | `h` es h-add sobre el cierre sin borrados contra el goal del episodio (átomos negativos cuestan 0); un átomo no derivable cuesta `UNREACHED_COST` (100), nunca infinito: el modelo subestima al motor, por lo que no prueba imposibilidad. `rank` devuelve una permutación de las mismas acciones (habilitadas primero, luego menor `h` tras la acción, luego orden original); no elimina ninguna y es determinista. |
| No-objetivos | Búsqueda, veredictos `unreachable`, AnswerBook y límites numéricos de capacidad (la capacidad la decide el motor, ver `inventory_capacity`). |

### 4.20 `autoplay/answers.py` — AnswerBook (herramienta de desarrollo)

**Responsabilidad**: base de conocimiento de respuestas que un solucionador puede pronunciar en pasajes con `requires_text`. Es un módulo independiente: solo importa `unicodedata`, `dataclasses`, `pathlib`, `typing`, `yaml` y `EntityLoader`.

**Interfaz pública** (`fortress_engine.autoplay` exporta `AnswerBook` y `normalize_answer`):

```python
def normalize_answer(text: str) -> str: ...      # NFKD + minúsculas + sin marcas combinantes

@dataclass(frozen=True)
class AnswerBook:
    episode_id: str
    world_path: Path | str
    answers_path: Path | str | None = None       # reemplaza SOLO el archivo curado
    @property
    def answers(self) -> list[str]: ...
```

**Contrato**:

| Tema | Decisión |
|------|----------|
| Derivadas | Todo `requires_text` de las aristas Macro del episodio elegido (`EntityLoader.load_macro_edges`), tal como fueron escritas. |
| Curadas | `episodes/answers.yaml`: mapa `episode_id -> {passwords: [...], riddle_answers: [...]}`. Se leen `passwords` y luego `riddle_answers`; un valor que no es lista o un ítem que no es `str` se descarta. Archivo ausente, raíz que no es mapa o episodio sin entrada: lista vacía, sin error. |
| `answers_path` | Reemplaza únicamente el archivo curado; las derivadas siguen aplicando. |
| Fusión | Primero derivadas y luego curadas. Se deduplica por `normalize_answer` conservando la primera grafía; las claves vacías se descartan. La salida se ordena por esa clave. |
| Errores propagados | Un YAML inválido (`yaml.YAMLError`) o un `world_path` inexistente (`FileNotFoundError` del loader) no se capturan. |

**Regla del loader**: `load_episodes` omite el nombre de archivo exacto `answers.yaml` en `episodes/`, porque no es un episodio y fallaría la validación `EpisodeYAML`. Cualquier otro nombre (`answers.yml`, `Answers.yaml`, `mis-answers.yaml`) se sigue validando como episodio; los subdirectorios quedan fuera del glob no recursivo.

---

## 5. Esquema SQLite (SQLAlchemy)

### 5.1 Modelos ORM

Definidos en `persistence/models.py`:

| Tabla `event_log` | |
|---|---|
| `id` | Posición en el log |
| `parent_id` | Evento anterior de la partida; nulo en el primero |
| `event_id` | UUID4, único |
| `event_type`, `turn_number`, `timestamp`, `payload` (JSON), `protagonist_id`, `episode_id` | El `EngineEvent` |

| Tabla `save_slots` | |
|---|---|
| `world_id`, `slot` | Clave primaria; `slot` es `"1"`, `"2"` o `"3"` |
| `head_id` | Último evento de la partida |
| `turn_number`, `log_version`, `world_fingerprint`, `saved_at` | |

### 5.2 Índices

Bastan las claves primarias: la cadena se recorre por `id` con una consulta recursiva.

### 5.3 Estrategia de Migraciones

> **Estado actual:** Alembic está instalado como dependencia de desarrollo pero **NO está inicializado** (no existe el directorio `alembic/`). `SQLiteWorldStateRepository.__init__` crea el esquema con `Base.metadata.create_all`.

> **Abierto:** inicializar Alembic y definir la estrategia de migraciones — ver #97 / #22.

**Futuro** — se recomienda **Alembic** para gestionar migraciones de esquema:

```
fortress-engine/
├── alembic/
│   ├── versions/
│   │   └── 001_initial_schema.py
│   ├── env.py
│   └── alembic.ini
```

**Futuro (aspiracional)**: ejecutar `alembic upgrade head` automáticamente al inicializar el repositorio (si la base de datos no existe, se crea con el esquema actual; si existe, se aplican las migraciones pendientes). Hoy esto NO ocurre.

**Comportamiento actual (MVP)**: `Base.metadata.create_all(engine)` al iniciar. Simple y suficiente para v1.0; Alembic se agrega cuando el esquema evolucione.

---

## 6. Flujo de Carga de Mundo

Este flujo describe lo que ocurre cuando el motor carga un mundo (PRD 4.8, GDD 2.5). No existe `TurnOrchestrator.run()`: `build_session` (`engine/session.py`) es la única forma de convertir un mundo en partida: la usan la CLI, el solver y el explorador, y se apoya en `EpisodeManager.start_episode`. El bucle de turnos vive en `cmd_run`.

### Paso a paso

1. **Leer `world.yaml`**
   - Cargar configuración global: `world_id`, `name`, `language`, `protagonists`, `defeat_flag`, `undo_levels`, `prompt`, `credits`, `text_fidelity`, `imports`, `parser`, `narrator`. `credits` dice de quién es el juego (autores, licencia y, en un port, en qué se diferencia del original); quien muestra el mundo lo enseña antes del primer texto. `world.yaml` NO contiene una lista de episodios.
   - Validar con Pydantic.
   - Los episodios se cargan aparte (`EntityLoader.load_episodes`, `entities/loader.py`), únicamente desde `episodes/*.yaml` (un archivo por episodio).

2. **Crear los protagonistas**
   - Son las entidades de `shared/` cuyos ids lista `protagonists`, en ese orden; el primero empieza activo.
   - Sin protagonistas, o con un id que no está en `shared/`, el mundo no es válido. El motor no mira `type` ni crea protagonistas por defecto.

3. **Determinar episodio activo**
   - Si es una partida nueva: el primer episodio con `requires: []`.
   - Si es carga desde save slot: reproducir su historia (§4.11), que incluye en qué episodio está.

4. **Cargar datos del episodio** desde `episodes/<id>.yaml`:
   - `goal`, `carry_over`, `start_anchor`.
   - Validar con Pydantic.

5. **Cargar entidades** desde cualquier subdirectorio de `episode-XX/` salvo `macros/` y `actions/` (`rooms/`, `items/` y `npcs/` son convenciones, pasos 5 a 7):
   - Cada archivo → una `Entity` (el `type` lo define el YAML del mundo).
   - El loader no valida los componentes `description`, `visited` ni `dark`; el motor no lee `visited` ni `dark` (la oscuridad no está implementada). `description` solo se usa vía placeholders `{description}`.

6. **Cargar ítems** desde `episode-XX/items/*.yaml`:
   - Cada archivo → una `Entity` (el `type` lo define el YAML del mundo).
   - Asignar `spatial_anchor` según el campo YAML (room donde aparece inicialmente).

7. **Cargar NPCs** desde `episode-XX/npcs/*.yaml`:
   - Cada archivo → una `Entity` (el `type` lo define el YAML del mundo).
   - El loader no valida los componentes `mood`, `brain_type` ni `hit_points`, y el motor tampoco los lee.

8. **Cargar aristas Macro** desde `episode-XX/macros/*.yaml`:
   - Cada declaración → un `MacroEdge`; luego se agregan las inversas bidireccionales faltantes según §3.3. La inserción en el grafo no vuelve a expandirlas.
   - Validar que no contengan campos legados (`connection_type`, `password`, `answer`): `MacroEdgeYAML` usa `extra="forbid"` y falla ruidosamente ante ellos.

9. **Cargar Hiper-Aristas** desde `episode-XX/actions/*.yaml`:
   - Cada archivo → una lista de `HyperEdge` (agrupadas por verbo, p. ej. `he_matar.yaml`; el loader acepta una lista por archivo).
   - Validar estructura de `clique` y `operators`.

10. **Construir el Grafo Dual**:
    - `DualGraphEngine.add_anchor()` para cada room.
    - `DualGraphEngine.add_macro_edge()` para cada arista Macro.
    - `DualGraphEngine.add_hyper_edge()` para cada Hiper-Arista (indexada por verbo, regla E2).

11. **Validar integridad del grafo**:
    - Sin referencias colgantes: toda entidad referenciada en cliques, predicados y operadores existe en `entities`.
    - Sin empates de orden (E5): emitir advertencia (no bloquear).
    - Todas las banderas en predicados `flag`/`flag_not` están declaradas en `world.yaml` o en el episodio.
    - `start_anchor` existe en las rooms cargadas.
    - Validación de `carry_over`: los ítems y banderas referenciados existen.
    - (Futuro v1.1) Rooms alcanzables desde `start_anchor`.

12. **Inicializar WorldState**:
    - `entities`: todas las entidades cargadas.
    - `flag_book`: banderas iniciales desde `world.yaml` (típicamente vacío).
    - `player_controlled_entities`: los ids de `protagonists`.
    - `active_protagonist_id`: el primero de ellos.
    - `current_episode_id`: episode.id.
    - `turn_number`: 0.

13. **Inicializar orquestador**:
    - Crear `EventBus`.
    - Registrar suscriptores estándar (narrador, save system, debug).
    - Inyectar dependencias en `TurnOrchestrator`.

14. **Emitir eventos de inicio**:
    - `turn_started({ turn_number: 1, active_protagonist_id })`.
    - `episode_started({ episode_id, episode_name, start_anchor_id })`.
    - `entity_entered` con la descripción de `start_anchor`.
    - El narrador produce la salida inicial que el jugador ve.

15. **Entrar en el bucle de turnos**:
    - Esperar input del jugador.
    - Ejecutar `execute_turn(raw_text)`.
    - Repetir hasta `game_over` o `game_completed`.

---

## 7. Estrategia de Testing

### 7.1 Tests Unitarios

#### `tests/test_engine/test_operators.py`

Cada operador atómico se prueba en aislamiento con un `WorldState` mínimo:

```python
def test_transfer_item_to_inventory_success():
    """TRANSFER: mover ítem de room a inventario del protagonista."""
    ...

def test_transfer_item_exceeds_max_weight():
    """TRANSFER: ítem con weight > player.max_weight → error 'Usted no puede cargar con eso.'"""
    ...

def test_transfer_inventory_full():
    """TRANSFER: inventario lleno → error 'Sería demasiado peso.'"""
    ...

def test_transfer_item_not_portable():
    """TRANSFER: ítem con portable=false → error."""
    ...

def test_transfer_to_null_destroys_entity():
    """TRANSFER a null → entidad destruida (spatial_anchor = None)."""
    ...

def test_transform_changes_component():
    """TRANSFORM: cambia state de una entidad."""
    ...

def test_transform_fails_if_old_value_mismatch():
    """TRANSFORM: old_value no coincide → error, no se modifica."""
    ...

def test_combine_destroys_inputs_and_creates_output():
    """COMBINE: inputs → null, output → room actual."""
    ...

def test_combine_fails_if_input_missing():
    """COMBINE: input_entity no existe → error."""
    ...

def test_flag_sets_value():
    """FLAG: establece bandera a true/false."""
    ...

def test_teleport_moves_entity():
    """TELEPORT: cambia spatial_anchor de una entidad."""
    ...

def test_teleport_fails_if_room_not_found():
    """TELEPORT: to_anchor no existe → error."""
    ...
```

#### `tests/test_engine/test_goal_evaluator.py`

```python
def test_all_condition_types():
    """Evalúa cada uno de los 6 tipos de condición atómica."""
    ...

def test_and_composition():
    """Composición and: todas deben cumplirse."""
    ...

def test_or_composition():
    """Composición or: al menos una debe cumplirse."""
    ...

def test_nested_and_or():
    """Composición anidada: and(or(...), ...)."""
    ...
```

#### `tests/test_engine/test_graph.py`

```python
def test_clique_validation_subject_verb_target():
    """Clique con subject, verb, target → se forma si todos están en la room."""
    ...

def test_clique_validation_instrument_required():
    """Clique con instrument específico → solo se forma si el comando lo nombra y es alcanzable."""
    ...

def test_clique_validation_instrument_not():
    """Clique con instrument_not → no se forma si el comando nombra ese ítem."""
    ...

def test_clique_validation_instrument_any():
    """Clique con instrument_any → se forma con cualquier ítem portable nombrado."""
    ...

def test_clique_validation_flag_required():
    """Clique con flag → solo se forma si la bandera es True."""
    ...

def test_clique_validation_flag_not():
    """Clique con flag_not → solo se forma si la bandera es False."""
    ...

def test_clique_validation_component_predicate():
    """Clique con component → verifica entity.components[key] == value."""
    ...

def test_hyper_edges_ordered_by_priority():
    """get_hyper_edges_for_verb retorna Hiper-Aristas en orden de prioridad descendente."""
    ...

def test_macro_edge_open_always_valid():
    """Arista sin predicados → siempre transitable."""
    ...

def test_macro_edge_requires_text_unlocks_with_correct_text():
    """Arista con requires_text → se abre con el texto correcto."""
    ...

def test_macro_edge_requires_item_blocks_or_kills():
    """Arista con requires_item → sin ítem se bloquea (o muere si hay death_message)."""
    ...

def test_macro_edge_forbids_item_blocks_or_kills():
    """Arista con forbids_item → con ítem se bloquea (o muere si hay death_message)."""
    ...

def test_macro_edge_requires_flag_blocks():
    """Arista con requires_flag → sin la bandera se bloquea."""
    ...
```

#### `tests/test_events/test_event_bus.py`

Según Event System 10.3 (tests ya definidos en ese documento):
- `test_event_bus_dispatches_to_subscriber`
- `test_event_bus_wildcard_receives_all`
- `test_event_bus_handler_error_does_not_block_others`
- `test_event_bus_unsubscribe_removes_handler`

#### `tests/test_entities/test_loader.py`

```python
def test_load_room_from_yaml():
    """Carga una room desde YAML y valida con Pydantic."""
    ...

def test_load_item_from_yaml():
    """Carga un ítem desde YAML."""
    ...

def test_load_hyper_edge_from_yaml():
    """Carga una Hiper-Arista con operadores."""
    ...

def test_yaml_validation_rejects_invalid_entity():
    """YAML sin entity_id → error de validación Pydantic."""
    ...

def test_validate_world_detects_dangling_references():
    """Validador detecta referencias a entidades inexistentes."""
    ...

def test_validate_world_detects_duplicate_priorities():
    """Validador detecta prioridades duplicadas para (verb, target)."""
    ...
```

### 7.2 Tests de Integración

#### `tests/test_integration/test_save_and_load.py`

- El log de una partida completa de Fortaleza (dos partes) y de El Faro (dos protagonistas) reconstruye un estado idéntico al jugado.
- Se puede guardar tras cualquier comando, cerrar, cargar en otra sesión y ganar.
- Ramas, ranura vacía o inválida, disco lleno, otra versión y mundo cambiado.

#### `tests/test_integration/` (adicionales)

```python
def test_full_turn_cycle():
    """
    Ciclo completo de turno:
    1. Input "TOMAR ANTORCHA" → parse → validar clique → TRANSFER → emitir eventos.
    2. Verificar que la entidad cambió de spatial_anchor.
    3. Verificar que se emitieron los eventos correctos (action_attempted, entity_transferred, action_output, action_resolved).
    """
    ...

def test_episode_transition():
    """
    Transición de episodio:
    1. Completar goal de episode-01.
    2. Verificar carry_over aplicado.
    3. Verificar que episode-02 cargó correctamente.
    4. Verificar que el jugador está en start_anchor de episode-02.
    """
    ...
```

### 7.3 Test de Aceptación — Fortaleza Walkthrough

Tres pruebas complementarias:

- **Fidelidad** (`fortress-games/fortaleza/tests/`): `source.py` lee `FORT1.PAS` y `FORT2.PAS` como datos y `test_fidelity.py` los compara con `fortress-games/fortaleza/`: habitaciones, textos, pesos, pasajes con sus contraseñas y talismanes, criaturas, guardianes, cosas ocultas y metas.
- **Partida completa** (`fortress-games/fortaleza/tests/test_fortaleza_game.py`): juega seguidos `fortress-games/fortaleza/walkthrough-1.txt` y `walkthrough-2.txt` en una sola sesión, sin inyectar estado y sin un solo `error_output` ni `game_over`, y comprueba los mensajes del original.
- **Agnosticismo** (`tests/test_integration/test_second_world.py`): `worlds/el_faro/`, con otros tipos, otros directorios, otra bandera de derrota y dos protagonistas, se completa con el mismo motor.
- **Mecánicas que Fortaleza no usa** (`tests/test_integration/test_la_mina.py`): `worlds/la_mina/` se completa, y también se pierde, con contenedores, luz y oscuridad, contadores y reglas de turno escritos solo en YAML.

### 7.4 Fixtures de Test

**Fixture: Mundo mínimo (`worlds/_test_minimal/`)**

Un mundo de 2 rooms, 1 ítem, 1 NPC, 1 puzle, usado por todos los tests unitarios y de integración:

```yaml
# world.yaml
world_id: "test-minimal"
name: "Test Minimal World"
player_defaults:
  max_weight: 40
```

```yaml
# episodes/ep-1.yaml
id: "ep-1"
name: "Test Episode"
requires: []
start_anchor: "test-room-01"
goal:
  conditions:
    - type: flag_is_set
      flag: "puzzle_solved"
  output: "Victoria!"
carry_over:
  inventory: []
  flags: []
```

> **Nota:** el loader real lee los episodios únicamente de `episodes/*.yaml` (un archivo por episodio); `world.yaml` no admite una clave `episodes:`. Las condiciones de `goal` aceptan parámetros planos (`flag: ...`) o anidados bajo `params:` (`_goal_condition_from_dict`, `entities/loader.py`); el mundo Fortaleza usa la forma anidada.

**Fixture: WorldState pre-construido**

```python
import pytest

@pytest.fixture
def world_state_with_item_in_room():
    """WorldState con 2 rooms, 1 ítem en room-01, jugador en room-01."""
    ...

@pytest.fixture
def world_state_with_enemy():
    """WorldState con 1 room, 1 NPC hostil, jugador con arma en inventario."""
    ...
```

**Fixture: Event log pre-construido**

```python
@pytest.fixture
def event_log_with_10_actions():
    """Lista de 10 EngineEvent de tipo action_resolved para tests de replay."""
    ...
```

---

## 8. Dependencias Python (`pyproject.toml`)

```toml
[build-system]
requires = ["setuptools>=68.0"]
build-backend = "setuptools.build_meta"

[project]
name = "fortress-engine"
version = "0.1.0"
description = "Motor de Grafo Semántico para Ficción Interactiva Generativa"
requires-python = ">=3.11"
license = {text = "MIT"}
authors = [
    {name = "Fortaleza Engine Contributors"}
]

dependencies = [
    "pyyaml>=6.0",
    "pydantic>=2.0",
    "sqlalchemy>=2.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-cov>=5.0",
    "pytest-xdist>=3.6",
    "alembic>=1.13",
]

[project.scripts]
fortress-engine = "fortress_engine.cli.main:main"

[project.entry-points."fortress_engine.parsers"]
classic = "fortress_engine.plugins.classic_parser:ClassicParser"

[project.entry-points."fortress_engine.narrators"]
template = "fortress_engine.plugins.template_narrator:TemplateNarrator"

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-v --tb=short"
python_files = "test_*.py"
```

**Justificación de dependencias**:
- **PyYAML**: parsing de archivos YAML del mundo. Sin dependencias externas, estable.
- **Pydantic ≥2.0**: validación de esquemas YAML al cargar. Solo se usa en la capa de carga (`entities/loader.py`). Las entidades en runtime son dataclasses simples.
- **SQLAlchemy ≥2.0**: ORM para persistencia. Abstrae el backend de base de datos. SQLite en v1.0, migrable a PostgreSQL en el futuro.
- **pytest ≥8.0**: framework de testing estándar.
- **pytest-cov**: cobertura de código.
- **pytest-xdist**: reparte las pruebas entre procesos (`pytest -n auto`).
- **Alembic**: migraciones de esquema de base de datos (v1.1+, opcional en MVP).

---

## 9. API de Plugins

### 9.1 Contratos

Los plugins son componentes intercambiables que implementan interfaces ABC. El motor nunca conoce la implementación concreta — solo la interfaz (PRD 5, PRD 6).

Ver §4.13 (`ParserInterface`) y §4.14 (`NarratorInterface`).

### 9.2 Carga de Plugins

> **SUPERSEDED (Epic #3)** — las funciones de carga `load_parser`/`load_narrator`
> que aparecen abajo quedan **reemplazadas** por la **plugin factory**
> (`plugins/factory.py`):
>
> ```python
> def create_parser(plugin_config: PluginConfig, world_language: str) -> ParserInterface
> def create_narrator(plugin_config: PluginConfig, world_language: str) -> NarratorInterface
> ```
>
> `PluginConfig` es un dataclass congelado con `name: str` y
> `options: dict[str, Any]`. La factory es el **único** código que toca los
> entry points (arch constant #7 preservada); el resto del motor habla con las
> interfaces. La factory inyecta `language=world_language` al construir la
> instancia. El Orquestador recibe las instancias ya construidas por **inyección
> de constructor**. El bloque de código siguiente es HISTÓRICO — se conserva
> como referencia pero no debe usarse en implementación nueva.

El motor descubre plugins mediante **Python entry points** definidos en `pyproject.toml`:

```toml
[project.entry-points."fortress_engine.parsers"]
classic = "fortress_engine.plugins.classic_parser:ClassicParser"

[project.entry-points."fortress_engine.narrators"]
template = "fortress_engine.plugins.template_narrator:TemplateNarrator"
```

Mecanismo de carga en el motor (HISTÓRICO — pre-factory, conservado solo como referencia):

```python
from importlib.metadata import entry_points

def load_parser(name: str) -> ParserInterface:
    """Carga un parser por nombre desde los entry points. SUPERSEDED: usar create_parser()."""
    eps = entry_points(group="fortress_engine.parsers")
    for ep in eps:
        if ep.name == name:
            cls = ep.load()
            return cls()
    raise ValueError(f"Parser '{name}' not found. Available: {[ep.name for ep in eps]}")

def load_narrator(name: str) -> NarratorInterface:
    """Carga un narrador por nombre desde los entry points. SUPERSEDED: usar create_narrator()."""
    eps = entry_points(group="fortress_engine.narrators")
    for ep in eps:
        if ep.name == name:
            cls = ep.load()
            return cls()
    raise ValueError(f"Narrator '{name}' not found. Available: {[ep.name for ep in eps]}")
```

El `world.yaml` especifica el idioma y qué parser/narrador usar. Se acepta la forma de objeto (`plugin:` + `options: {}`) y la forma legacy de string (`parser: "classic"`), ambas se normalizan a un `PluginConfigYAML`:

```yaml
# world.yaml
world_id: "fortaleza"
language: "es"
parser:
  plugin: "classic"
  options: {}
narrator:
  plugin: "template"
  options: {}
```

> Forma legacy equivalente (aún aceptada y normalizada): `parser: "classic"`,
> `narrator: "template"`.

### 9.3 Aislamiento de Errores

Los plugins son código externo desde la perspectiva del motor. Si un plugin lanza una excepción:
- El motor captura la excepción, emite `error_output` con `error_code="parser_error"` y `data={}`, y continúa.
- El plugin no puede tumbar el motor.
- En modo debug, el traceback completo se imprime en stderr.
- El texto del mensaje vive en el narrador (`error_output.parser_error` en `DEFAULT_SPANISH_MESSAGES`) — el motor no construye strings.

```python
def execute_turn(self, raw_text: str) -> None:
    try:
        parsed = self._parser.parse(raw_text, perceive(self._state, self._graph, self.recent))
    except Exception as e:
        self._event_bus.emit(EngineEvent.create(
            event_type="error_output",
            turn_number=self._state.turn_number,
            payload={
                "error_code": "parser_error",
                "data": {},
            },
            protagonist_id=self._state.active_protagonist_id,
        ))
        if __debug__:
            import traceback
            traceback.print_exc()
        return
    # ... resto del ciclo de turno
```

---

## 10. CLI (Interfaz de Línea de Comandos)

### 10.1 Comandos

```
fortress-engine run <world_path> [--load SLOT] [--saves FILE] [--parser NAME] [--narrator NAME]
    Inicia el juego interactivo.
    - world_path: ruta al directorio del mundo (ej: "fortress-games/fortaleza/")
    - --load SLOT: continúa la partida de esa ranura (1 a 3)
    - --saves FILE: archivo de partidas (default: saves/games.db)
    - --parser NAME: parser a usar (default: "classic")
    - --narrator NAME: narrador a usar (default: "template")

fortress-engine validate <world_path> [--verbose]
    Valida la integridad de los datos del mundo (EntityLoader.validate_world).
    - Retorna 0 e imprime "World validation passed." si no hay errores.
    - Retorna 1 y lista los errores por stderr si los hay.

fortress-engine test <world_path> --walkthrough <file> [--episode ID] [--parser NAME] [--narrator NAME]
    Ejecuta un walkthrough en modo no interactivo.
    - --walkthrough FILE (obligatorio): comandos del archivo, uno por línea.
    - --episode ID: episodio a ejecutar (default: "episode-01").
    - --parser / --narrator: como en `run` (defaults: "classic" / "template").
    - Retorna 0 si el goal del episodio se cumple; 1 si falla.

fortress-engine new <world_path>
    Crea un mundo pequeño y jugable en una carpeta que no exista.

fortress-engine add entity|passage|action <world_path> <id> [--episode ID] ...
    Añade una pieza al episodio, en su propio archivo. Si el mundo queda peor de
    lo que estaba según `validate`, la retira y dice por qué.
    - entity: --type, --name, [--in], [--description]
    - passage: --from, --to, --name, [--one-way]
    - action: --verb, --output, [--target], [--instrument], [--context]

fortress-engine list <world_path> [--episode ID]
    Entidades por tipo, pasajes y acciones. Los tres retornan 1 si fallan.

fortress-engine audit-graph <world_path> [--episode ID] [--json] [--include-info] [--strict]
    Auditoría estática del grafo macro del episodio (default: primer episodio cargado).
    - --json: reporte JSON determinista.
    - --include-info: incluye hallazgos INFO.
    - --strict: los hallazgos WARN también hacen fallar.
    - Retorna 0 sin hallazgos ERROR, 1 con al menos uno, 2 por uso/mundo ausente o mal formado/episodio desconocido.

fortress-engine solve <world_path> [--episode ID] [--answers FILE] [--json] [--max-turns N]
    Verifica que el episodio sea completable (auditoría estática + búsqueda jugando con el motor real).
    - --answers FILE: YAML con respuestas curadas (override).
    - --json: veredicto JSON determinista.
    - --max-turns N: presupuesto de turnos (default: 10000).
    - Prueba primero lo que lleva a situaciones nuevas y acerca a la meta; sabe
      cambiar de protagonista y esperar si hay reglas @tick.
    - SOLVABLE trae un recorrido que gana. NOT SOLVABLE es una prueba: no quedó
      nada por probar (`exhausted`). NOT SOLVED solo dice que se acabó el
      presupuesto o que algún comando no se puede escribir.
    - Resuelve El Faro y La mina. Fortaleza es demasiado grande; que se completa
      lo prueban sus walkthroughs con `fortress-engine test`.
    - Retorna 0 si es completable, 1 si no (con diagnóstico), 2 por uso/mundo ausente o mal formado/episodio desconocido.
```

### 10.2 Implementación del comando `run`

El comportamiento real vive en `src/fortress_engine/cli/main.py` (`_build_engine` y `cmd_run`); no hay `TurnOrchestrator.run()`. En resumen:

1. `_build_engine` comprueba que exista `world.yaml` y ejecuta `EntityLoader.validate_world()`; ante cualquier error imprime a stderr y sale con código 1.
2. Llama a `build_session`, que carga la configuración del mundo, el vocabulario y los episodios y crea el `EventBus`.
3. Crea parser y narrador con `plugins/factory.py` (`create_parser`, `create_narrator`) usando el idioma y los plugins que declara el mundo, que `--parser` / `--narrator` pueden sustituir; llama a `narrator.initialize(bus)`.
4. Construye el `WorldState` con los `protagonists` del mundo.
5. `EpisodeManager.start_episode` con el primer episodio carga el episodio y construye el grafo.
6. Construye `GoalEvaluator` y `TurnOrchestrator` con las dependencias inyectadas.
7. Un suscriptor `*`, instalado antes de empezar el episodio, imprime lo que devuelve `narrator.handle_event`. Con `--load`, `cmd_run` continúa esa partida sin mostrar la introducción, o sale con código 1 si no puede.
8. Bucle: `input("> ")`; EOF o Ctrl+C terminan; las líneas vacías se ignoran; `quit` / `exit` terminan, salvo que el mundo declare sus propias palabras para `quit` en `system_commands`; el resto va a `orchestrator.execute_turn(line)`. El bucle termina al recibir `game_over` o `game_completed` (T7).

### 10.3 Protocolo stdin/stdout

- El motor lee **una línea por turno** de stdin.
- La salida se escribe a stdout **a través del narrador**, que es un suscriptor del EventBus.
- La CLI instala un suscriptor `*` que imprime con `print()` el texto que devuelve `narrator.handle_event`. Un narrador futuro (IA) podría escribir a stdout o a un callback.
- Lo que dice la CLI por su cuenta (despedirse, ofrecer `DESHACER` tras una muerte) también pasa por el narrador, como `system_message` con los códigos `farewell` y `undo_offered`: cada mundo lo escribe en su idioma con `messages`.
- Los errores del motor (no del juego) se escriben a stderr.
- El código de salida: 0 = juego terminado normalmente, 1 = error de carga/validación.

---

## 11. Decisiones de Arquitectura

### 11.1 Dataclasses sobre Pydantic para Entidades en Runtime

**Decisión**: Las entidades (`Entity`, `HyperEdge`, `MacroEdge`, etc.) usan `@dataclass` de stdlib. Pydantic se usa exclusivamente para validar archivos YAML durante la carga del mundo.

**Razón**: Las dataclasses son más ligeras (sin overhead de validación en cada acceso). En runtime, las entidades ya fueron validadas durante la carga. Pydantic agregaría ~30% de overhead en cada operación de lectura/escritura de componentes, lo cual es innecesario porque el motor confía en los datos ya validados.

**Dónde se usa Pydantic**: `EntityYAML`, `HyperEdgeYAML`, `CliqueYAML`, etc., en `entities/loader.py`. Estos modelos validan la estructura al cargar desde YAML y luego se convierten a dataclasses.

### 11.2 Síncrono por Defecto

**Decisión**: El motor v1.0 es completamente síncrono y single-threaded. No hay `async/await` en el bucle principal. Los eventos se despachan sincrónicamente en el mismo hilo.

**Razón**: El motor es single-player y por turnos. La concurrencia agregaría complejidad sin beneficio. Un narrador con IA (supuesto de futuro) correría en un thread/process separado y se comunicaría con el motor vía el EventBus (que se wrappeará con un lock cuando sea necesario). Ver Event System 4.3.

### 11.3 Event Log como Fuente de Verdad

**Decisión**: La persistencia usa Event Sourcing (GDD 2.6). El event log en SQLite es la fuente de verdad. No se guardan snapshots (§4.11, P4).

**Razón**:
- El log de eventos es inmutable y auditable.
- Permite debugging determinístico (replay para reproducir bugs).
- Compatible con el sistema de "rastro" del Fortaleza original.
- Facilita la integración con IA: el log es contexto estructurado sin ambigüedad.
- Sin snapshots no puede haber conflicto entre dos versiones de la misma partida.

### 11.4 Datos del Mundo Inmutables Después de la Carga

**Decisión**: Las entidades se cargan desde YAML a `WorldState`. Ningún archivo YAML se modifica en runtime. Todas las mutaciones ocurren en memoria.

**Razón**:
- Los archivos YAML son la definición estática del mundo (source of truth para diseñadores).
- El estado mutable vive en `WorldState` y se persiste vía Event Sourcing.
- Separación clara entre "diseño del mundo" (YAML) y "estado de la partida" (event log).
- Permite que múltiples jugadores compartan los mismos archivos YAML con distintos save slots.

### 11.5 Sin ORM para Datos del Mundo

**Decisión**: SQLAlchemy se usa SOLO para la persistencia del estado de partida (event log y ranuras). Los datos del mundo (rooms, ítems, NPCs, Hiper-Aristas) viven en archivos YAML y se cargan en memoria como objetos Python.

**Razón**:
- Los datos del mundo son estáticos durante una partida. No necesitan queries complejas ni joins.
- YAML es el formato que los diseñadores editan. Ponerlos en SQLite requeriría herramientas de import/export.
- La carga en memoria desde YAML es instantánea para mundos de ~500 entidades.
- Separación de concerns: YAML = definición del mundo, SQLite = estado de la partida.

### 11.6 Colección, no Singleton para Protagonistas

**Decisión**: `WorldState.player_controlled_entities` es siempre una `list[str]`, incluso cuando el mundo define un solo protagonista. El código del motor itera sobre esta colección sin asumir `len() == 1`.

**Razón**: Restricción #8 del PRD. Si el motor asume singleton, agregar multi-protagonista en v1.1 requeriría refactorización masiva. Tratar `player_controlled_entities` como colección desde el día uno garantiza que la arquitectura está lista para múltiples protagonistas sin cambios en el núcleo.

### 11.7 Interfaces como ABCs para Plugins

**Decisión**: Parser y Narrador se definen como clases base abstractas (`ABC`). El motor depende de la interfaz, no de la implementación concreta.

**Razón**:
- Permite cambiar de parser/narrador sin modificar el motor (restricción #2 del PRD).
- Facilita testing: se puede inyectar un mock parser que retorna comandos predefinidos.
- Habilita la integración futura con IA (Parser Intencional V3, Narrador Inmersivo V2) como plugins que implementan la misma interfaz.
- Descubrimiento vía entry points: no hay importaciones hardcodeadas de implementaciones concretas.

---

## 12. Plan de Implementación (Roadmap)

Orden de implementación alineado con las prioridades MoSCoW del PRD sección 8.

Estado: las fases 1–2 se rastrean en los issues #1–#43 de GitHub (mayoría cerrados); la revisión de diseño de 2026-10 se rastrea en #99.

### Fase 1 — Núcleo del Motor (MVP — Must Have)

| # | Tarea | Módulo(s) | Depende de |
|---|-------|-----------|------------|
| 1 | Project scaffolding | `pyproject.toml`, estructura de directorios | — |
| 2 | `Entity` dataclass + `components.py` | `entities/entity.py`, `entities/components.py` | 1 |
| 3 | Modelos Pydantic para validación YAML | `entities/loader.py` (modelos YAML) | 2 |
| 4 | `EntityLoader` — carga de archivos YAML | `entities/loader.py` | 3 |
| 5 | `WorldState` container + `FlagBook` | `engine/state.py` | 2 |
| 6 | 5 operadores atómicos | `engine/operators.py` | 5 |
| 7 | `MacroEdge` + `HyperEdge` + `Clique` dataclasses | `engine/graph.py` (modelos), o archivo separado | 2 |
| 8 | `DualGraphEngine` — construcción y consulta | `engine/graph.py` | 7, 5 |
| 9 | `EngineEvent` + `EventBus` | `events/event_types.py`, `events/event_bus.py` | — |
| 10 | `GoalEvaluator` — 6 tipos de condición + and/or | `engine/goal_evaluator.py` | 5 |
| 11 | Modelos ORM + `SQLiteWorldStateRepository` | `persistence/models.py`, `persistence/sqlite_repository.py` | 9 |
| 12 | `EventSourcingSaveSystem` | `persistence/event_log.py` | 11, 9 |
| 13 | `ParserInterface` ABC + `ClassicParser` V1 | `plugins/parser_interface.py`, `plugins/classic_parser.py` | 2, 5 |
| 14 | `NarratorInterface` ABC + `TemplateNarrator` V1 | `plugins/narrator_interface.py`, `plugins/template_narrator.py` | 9 |
| 15 | `Episode` + `EpisodeManager` | `engine/episode_manager.py` | 3, 8 |
| 16 | `TurnOrchestrator` (bucle principal) | `engine/orchestrator.py` | 6, 8, 9, 10, 13, 14, 15 |
| 17 | CLI — comando `run` | `cli/main.py` | 16, 4, 11 |
| 18 | Datos del mundo Fortaleza en YAML | `fortress-games/fortaleza/` (88 rooms, ~120 ítems, ~50 NPCs, 248 Hiper-Aristas en 17 archivos, ~100 aristas Macro) | 3 |

### Fase 2 — Validación (MVP — Must Have)

| # | Tarea | Módulo(s) | Depende de |
|---|-------|-----------|------------|
| 19 | Tests unitarios de operadores | `tests/test_engine/test_operators.py` | 6 |
| 20 | Tests unitarios de `GoalEvaluator` | `tests/test_engine/test_goal_evaluator.py` | 10 |
| 21 | Tests unitarios de `DualGraphEngine` (clique + macro edges) | `tests/test_engine/test_graph.py` | 8 |
| 22 | Tests unitarios de `EventBus` | `tests/test_events/test_event_bus.py` | 9 |
| 23 | Tests unitarios de `EntityLoader` (carga + validación) | `tests/test_entities/test_loader.py` | 4 |
| 24 | Tests unitarios de `ClassicParser` con comandos de Fortaleza | `tests/` (nuevo archivo) | 13 |
| 25 | Tests de integración: event sourcing round-trip | `tests/test_persistence/test_event_sourcing.py` | 12 |
| 26 | Tests de integración: ciclo completo de turno | `tests/test_integration/` (nuevo archivo) | 16 |
| 27 | Tests de integración: transición de episodio | `tests/test_integration/` (nuevo archivo) | 15, 16 |
| 28 | Fortaleza walkthrough como test de aceptación | `tests/test_integration/test_walkthrough.py` | 18, 16 |
| 29 | CLI — comando `validate` | `cli/main.py` | 4 |
| 30 | CLI — comando `test --walkthrough` | `cli/main.py` | 28 |

### Fase 3 — v1.1 (Should Have)

| # | Tarea |
|---|-------|
| 31 | Herramienta de edición de mundos (CLI o visual) |
| 32 | Validador de mundos mejorado (rooms inalcanzables, puzles sin solución) |
| 33 | Cerebro scripteado de NPCs (selección por prioridad) |
| 34 | Comandos multi-protagonista: `CAMBIAR A`, `GRUPO`, `ESPERAR` |
| 35 | Cliques multi-protagonista (Hiper-Aristas con múltiples `player_controlled`) |
| 36 | Cerebros autónomos para otros protagonistas |
| 37 | Sistema de pistas (tres niveles: sutil, medio, explícito) |
| 38 | Múltiples slots de guardado (mínimo 3) |

### Fase 4 — v1.2 (Could Have)

| # | Tarea |
|---|-------|
| 42 | Mundos de ejemplo adicionales (tutorial 5 rooms + demo) |
| 43 | Visualización de grafos (herramienta de debugging) |

### Supuestos de futuro (sin versión, PRD 8.4)

| # | Supuesto |
|---|----------|
| 39 | Parser Intencional con IA (V3) — LLM traduce texto libre a tupla |
| 40 | Narrador Inmersivo con IA (V2) — LLM decora resultados con prosa |
| 41 | Cerebro generativo de NPCs — LLM selecciona acciones |

---

## Referencias

| Documento | Descripción |
|-----------|-------------|
| `prd.md` | Product Requirements Document v2.0 |
| `gdd.md` | Game Design Document v1.0 |
| `docs/13-event-system.md` | Diseño del sistema de eventos |
| `docs/12-engine-gap-analysis.md` | Gap analysis entre PRD y Fortaleza |
| `fortress-games/fortaleza/docs/06-mechanics.md` | Mecánicas del juego original |
| `fortress-games/fortaleza/docs/08-room-graph.md` | Grafo de conexiones entre habitaciones |
| `fortress-games/fortaleza/docs/09-walkthrough.md` | Walkthrough comando por comando |
| `fortress-games/fortaleza/docs/04-puzzles.md` | Los 93 puzles con mecánicas |
| `fortress-games/fortaleza/docs/10-puzzle-dependencies.md` | Grafo de dependencias entre puzles |
| `fortress-games/fortaleza/docs/07-vocabulary.md` | 37 verbos y ~180 sustantivos del parser |

---

*Documento preparado a partir del PRD v2.0, GDD v1.0, y el Event System #13. Define el HOW del motor: estructura de clases, firmas de métodos, esquemas de base de datos, flujos de ejecución y estrategia de testing.*
