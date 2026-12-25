# Fortaleza — Diferencias con el juego original

El mundo `worlds/fortaleza/` se generó desde `FORT1.PAS` y `FORT2.PAS`.
`tests/original/test_fidelity.py` lee esos fuentes y comprueba pieza a pieza que
habitaciones, textos, pesos, pasajes, contraseñas, talismanes, criaturas, armas,
cosas ocultas, pantallas y metas coinciden. Aquí solo está lo que **no** es igual.

## La tabla `key` de FORT1

Los textos secretos de la Parte I están cifrados (byte − 20) en `key[1..47]`.
`key[16]` ocupa dos líneas del fuente: contar líneas en vez de cadenas desplaza
todos los índices siguientes. Con el índice correcto no hay «bugs de índices» en
el original: la puerta de cristal es «Agua», la triangular «Rumpelstinskin», los
pulmones mueren con la Espada, el estómago con el Látigo y el corazón con la Daga.

## Diferencias

1. **Una sola aventura.** El original son dos programas; aquí, al ganar la Parte I
   empieza la II. No se conserva nada de una a otra, como en el original.
2. **Cruzar con palabras.** En el original, `ir X con <contraseña correcta>` dice que
   X no existe, pero la abre sin avisar. Aquí dice lo mismo y no la abre: es un
   límite del motor, donde una regla no puede abrir un pasaje.
3. **Partidas.** `salvar` guarda la partida, no el rastro de comandos, y `ejecutar` la
   carga; no se pregunta por el rastro al terminar. Se añaden `guardar`,
   `cargar` y `partidas`; `deshacer` está apagado (`undo_levels: 0`).
4. **Pantalla.** Sin colores, sonidos ni menú inicial; las líneas las parte la terminal.
   `consejos` muestra la pantalla de consejos del menú.

## Cómo se comprueba

`tests/original/game.py` es una traducción de las reglas de `CASTLES.PAS`,
`EQSTRING.PAS` y `VOCABL.PAS`. `tests/original/test_side_by_side.py` da a esas reglas
y a nuestro motor los mismos comandos y exige las mismas palabras: las dos
soluciones completas, mirando, listando y midiendo el avance a cada paso, y paseos
al azar por las dos partes.

## Rarezas del original que se conservan

- `los bajos de las cataratas` (Parte II, 30) no tiene entradas ni salidas.
- El túnel del páramo (Parte I, 24) pide un talismán que no existe: siempre mata.
- El ébano y la tercera muralla (Parte II) no se rompen con nada.
- Soltar el pañuelo en la cocina mata, también con «dejar todo».
- Un regalo equivocado se pierde, y ofende a quien ya estaba contento.
