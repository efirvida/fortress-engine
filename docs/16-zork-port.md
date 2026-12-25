# Zork I, II y III como un solo mundo

**Para qué.** Comprobar que el motor no está escrito a la medida de Fortaleza. Los tres Zork serán un mundo, `worlds/zork`, con tres episodios.

**Estado.** Existen el árbitro y `scripts/import_zil.py`, que saca del código original los lugares, salidas, objetos y textos como datos. El mundo está por hacer.

## Fuentes y licencia

`historicalsource/zork1`, `zork2` y `zork3` publican el código en ZIL y el juego compilado, con licencia MIT (`tests/zork/original/LICENSE`). La licencia no cubre la marca ni el material comercial: el mundo se presenta como adaptación y no como producto oficial.

## El árbitro

`tests/zork/zmachine.py` ejecuta los `.z3` publicados, sin cambiarlos. Con él se comparan las respuestas orden a orden. El azar lleva semilla. Vive en `tests/`: el motor no puede usarlo.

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
- Descripciones que cambian: varias reglas de `look` con `when`. Si un lugar combina muchos estados, las reglas se multiplican; se medirá al llegar a la sala de estar.
- Puntos y movimientos, con contadores y `{flag:puntos}`.
- La batería de la lámpara y otros relojes, con `@tick`.
- Estar dentro de algo: un `TELEPORT` a esa cosa. Que se mueva con alguien dentro está por probar.

**Pide ampliar el motor** (en el orden en que aparece al jugar):

1. Direcciones sueltas: `south`, `s`. **Hecho**: `directions`.
2. Ver y coger lo que hay en el buzón abierto. **Hecho**: `reach_inside`. Queda ver sin tocar (vitrina cerrada).
3. `put X in Y` para cualquier Y. **Hecho**: `@context` en los operadores.
4. `turn on` y `turn off`; `lamp` y `lantern` para la misma cosa. **Hecho**: verbos de varias palabras y `aliases`.
5. Oscuridad: que no se pueda tocar lo que no se ve. **Hecho**: `dark`, `light` e `is_dark`.
6. Una frase propia por cada cosa al mirar. **Hecho**: listas con reglas (`{contents:@verbo|newest}`, porque Zork pone primero lo último que se soltó).
7. Una frase propia en cada salida negada. **Hecho**: `refusal`.
8. `it`, `again`, `then`. **Hecho**: `pronouns`, `repeat_words`, `order_separators`. `take lamp and sword` y `take all`, cosa por cosa: **hecho**, con `conjunctions` y `@each`. Queda `all but`.
9. Azar: el trol y el ladrón. **Hecho**: `FLAG` con `roll`.
10. `robot, go east` (Zork II).

## Tamaño

Cada juego tiene entre 86 y 110 lugares, entre 121 y 147 objetos y unas 200 rutinas propias, más unas 250 comunes a los tres. Los lugares, objetos y textos se pueden extraer del ZIL con un programa; las rutinas hay que traducirlas a reglas una a una.

## Orden

1. **Casa blanca**: del buzón al sótano. Ampliaciones 1 a 5.
2. **Zork I completo**: azar, trol, ladrón, tesoros, puntos y bote.
3. **Zork II**: mago, robot, cubo y globo.
4. **Zork III**: reglas propias y final.

Cada paso se sube con sus pruebas y con la cobertura por encima del 99 %.
