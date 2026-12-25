# Zork I, II y III como un solo mundo

**Para qué.** Comprobar que el motor no está escrito a la medida de Fortaleza. Los tres Zork son un mundo, `worlds/zork`, con tres episodios.

**Estado.** Zork I está completo: se termina con los 350 puntos y responde como el original en los recorridos comparados. Un jugador aislado, que solo tenía la terminal, lo terminó con 350 puntos en 956 movimientos. Zork II está completo: se termina con los 400 puntos y, sin el Mago, responde como el original orden a orden de principio a fin. Un jugador aislado lo terminó en la terminal con 400 puntos en 775 movimientos, aunque reconoció el juego. Zork III está completo: se termina con los 7 puntos de potencial y responde como el original en la partida entera y en las escenas comparadas. Un jugador aislado lo terminó en la terminal con 7 de 7 en 530 movimientos, aunque reconoció el juego, usó lo que recordaba y buscó con un programa la solución del puzle real. Al acabar cada uno empieza el siguiente.

## Fuentes y licencia

`historicalsource/zork1`, `zork2` y `zork3` publican el código en ZIL y el juego compilado, con licencia MIT (`tests/zork/original/LICENSE`). La licencia no cubre la marca ni el material comercial: el mundo se presenta como adaptación y no como producto oficial.

## El árbitro

`tests/zork/zmachine.py` ejecuta los `.z3` publicados, sin cambiarlos. Con él se comparan las respuestas orden a orden. El azar lleva semilla. Vive en `tests/`: el motor no puede usarlo.

## Cómo se escribe el mundo

`worlds/zork` no se edita a mano: lo escribe `scripts/zork/build.py`, que llama al generador de cada juego (`z1/`, `z2/`, `z3/`). Lo que comparten los tres está en `common.py` y `talk.py`. Cada generador toma los lugares, objetos y textos del código publicado (`scripts/zork/zil/`) y añade las reglas, escritas una a una; en Zork II y III, un fichero por zona. `tests/zork/test_generated.py` comprueba que el YAML del repositorio es justo ese.

Las pruebas comparan orden a orden:

- `test_walkthrough.py`: la partida entera, en los dos juegos.
- `test_calm.py`: treinta paseos por todas las zonas, sin trol ni ladrón.
- `test_troll.py` y `test_maze.py`: peleas y laberinto, con semillas en que los dos juegos tienen la misma suerte. Si el mundo cambia cuántas veces tira los dados hay que buscarlas otra vez (`python -m tests.zork.find_fights`, `python -m tests.zork.calm`).
- `test_zork2.py`: la partida entera de Zork II (`WALK`), unas cincuenta escenas sueltas (`SCENES`), los doce hechizos y lo que dice el Mago. En las comparaciones el Mago está quieto en los dos juegos, porque todo lo suyo es azar. `python -m tests.zork.zork2 [escena]` enseña las diferencias.
- `test_zork3.py`: la partida entera de Zork III y sus escenas. `python -m tests.zork.zork3 [walk|escena]` enseña las diferencias. Lo que depende del azar (`CHANCE`) no se compara: los golpes de la figura encapuchada, el terremoto, el roc y las visitas en la orilla.

## En qué difiere del original

- Las frases al azar pueden repetirse seguidas.
- Al morir, las cosas caen en sitios fijos.
- La sala ruidosa cuenta un turno más, y lo que queda de una línea con varias órdenes no se pierde en ella.
- El ladrón no pasea por el embalse vacío, y el espejo no le afecta.
- `put X on Y` responde como `put X in Y`; no se entiende `give troll sword`, sin `to`.
- El original dice que no conoce una palabra; aquí, si es el nombre de una cosa, que no se ve.
- No hay `restart` ni `script`. Falta también un verbo del original, a propósito: `rape`.
- **Zork II, a propósito**: al mirar dentro de una esfera se ve lo que hay donde está la siguiente, que es lo que manda el código publicado. En el juego compilado que se vendió siempre se ve oscuridad, por un error al compilarlo.
- Zork II: el globo puede posarse un turno después que en el original, y las cosas que se encogen o crecen con uno pueden listarse en otro orden.
- Zork III: donde hay otra pared además de las cuatro (la de las runas, la de piedra), `examine wall` pregunta cuál.
- Zork III: al coger las joyas del museo el original escribe basura (`svery mm`); aquí se dice la frase entera.
- `undo`, `saves` y las tres ranuras para guardar son del motor.

## Reglas del trabajo

1. **Ninguna regla de Zork entra en el motor.** Lo que falte se añade según A1–A6 (`tdd.md` §1.3).
2. **No se interpreta ZIL en el juego.** Ejecutar el código original dentro del motor daría un Zork perfecto y no probaría nada.
3. **El texto se queda en inglés**, el del original.
4. **Fortaleza, La mina y El faro siguen igual**: sus pruebas no cambian.
5. Una parte está terminada cuando coincide con el árbitro en su solución completa y en paseos al azar, y alguien que no la conoce la termina en la terminal.

## Qué escribe el mundo y qué le falta al motor

Probado en mundos diminutos con el motor 1.0.0. Los límites generales están en `tdd.md` §1.3; aquí, lo que Zork hace con ellos.

**Lo escribe el mundo, sin tocar el motor:**

- Todos sus verbos, sinónimos, acciones, acertijos y puertas.
- Los mensajes en inglés (`messages` y las plantillas del narrador).
- `take all`, con `@all`.
- Descripciones que cambian: varias reglas de `look` con `when`.
- Puntos y movimientos, con contadores y `{flag:puntos}`.
- La batería de la lámpara y otros relojes, con `@tick`.
- Estar dentro de algo: un `TELEPORT` a esa cosa. La barca del río navega con quien va dentro.

**Pide ampliar el motor** (en el orden en que aparece al jugar):

1. Direcciones sueltas: `south`, `s`. **Hecho**: `directions`.
2. Ver y coger lo que hay en el buzón abierto. **Hecho**: `reach_inside`. Queda ver sin tocar: la vitrina cerrada enseña lo que tiene y una regla dice que no se alcanza.
3. `put X in Y` para cualquier Y. **Hecho**: `@context` en los operadores.
4. `turn on` y `turn off`; `lamp` y `lantern` para la misma cosa. **Hecho**: verbos de varias palabras y `aliases`.
5. Oscuridad: que no se pueda tocar lo que no se ve. **Hecho**: `dark`, `light` e `is_dark`.
6. Una frase propia por cada cosa al mirar. **Hecho**: listas con reglas (`{contents:@verbo|newest}`, porque Zork pone primero lo último que se soltó).
7. Una frase propia en cada salida negada. **Hecho**: `refusal`.
8. `it`, `again`, `then`. **Hecho**: `pronouns`, `repeat_words`, `order_separators`. `take lamp and sword` y `take all`, cosa por cosa: **hecho**, con `conjunctions` y `@each`. `all but`: **hecho**, con `except_words`. Contestar a «What do you want to take?»: **hecho**, con `asks`.
9. Azar: el trol y el ladrón. **Hecho**: `FLAG` con `roll`.
10. Lo que cabe en un recipiente. **Hecho**: `max_weight` en cualquier cosa.
11. Una acción que falla con su propia frase y gasta el turno. **Hecho**: `refusal` en las acciones.
12. Reglas para cualquier orden (la sala ruidosa, estar muerto). **Hecho**: `@any`.
13. `robot, go east` (Zork II). **Hecho** en el motor: `address_marks`. Entre comillas, `tell master "go north"`: **hecho**, con una marca en `address_verbs`.
14. Números dichos por el jugador, `turn dial to 776` (Zork III). **Hecho**: `@number`.

## Tamaño

Cada juego tiene entre 86 y 119 lugares, entre 121 y 181 cosas y unas 200 rutinas propias, más unas 250 comunes a los tres. Los lugares, objetos y textos se pueden extraer del ZIL con un programa; las rutinas hay que traducirlas a reglas una a una.

## Orden

1. **Casa blanca**: del buzón al sótano. Hecho.
2. **Zork I completo**: azar, trol, ladrón, tesoros, puntos y bote. Hecho.
3. **Zork II**: mago, robot, cubo y globo. Hecho.
4. **Zork III**: figura encapuchada, museo, puzle real, caja de espejos y final. Hecho.

Cada paso se sube con sus pruebas y con la cobertura por encima del 99 %.
