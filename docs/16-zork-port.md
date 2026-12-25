# Zork I, II y III como un solo mundo

**Para qué.** Comprobar que el motor no está escrito a la medida de Fortaleza. Los tres Zork serán un mundo, `worlds/zork`, con tres episodios.

**Estado.** Existe el árbitro. El mundo y los cambios del motor están por hacer.

## Fuentes y licencia

`historicalsource/zork1`, `zork2` y `zork3` publican el código en ZIL y el juego compilado, con licencia MIT (`tests/zork/original/LICENSE`). La licencia no cubre la marca ni el material comercial: el mundo se presenta como adaptación y no como producto oficial.

## El árbitro

`tests/zork/zmachine.py` ejecuta los `.z3` publicados, sin cambiarlos. Con él se comparan las respuestas orden a orden. El azar lleva semilla. Vive en `tests/`: el motor no puede usarlo.

## Reglas del trabajo

1. **Ninguna regla de Zork entra en el motor.** Lo que falte se añade como capacidad general, probada en un mundo diminuto que no sea Zork.
2. **No se interpreta ZIL en el juego.** Ejecutar el código original dentro del motor daría un Zork perfecto y no probaría nada.
3. **El texto se queda en inglés**, el del original.
4. **Fortaleza, La mina y El faro siguen igual**: sus pruebas no cambian.
5. Una parte está terminada cuando coincide con el árbitro en su solución completa y en paseos al azar, y alguien que no la conoce la termina en la terminal.

## Qué le falta al motor

Visto al montar la casa blanca con el motor 1.0.0 y al leer las reglas de Zork I:

| Zork necesita | Hoy | Hace falta |
|---|---|---|
| `s`, `south` | «No conozco la palabra» | Direcciones como órdenes |
| Coger el folleto del buzón abierto | «No ves leaflet» | Alcance y vista dentro de contenedores abiertos o transparentes |
| Meter X en Y | `validate` lo rechaza | Mover algo a lo que nombra el comando |
| `turn on lamp`, `look under rug` | Solo entiende `turn lamp on` | Verbos con partícula |
| `take all`, `take lamp and sword`, `it`, `again`, `then` | No | Órdenes a varias cosas, pronombre, repetir y encadenar |
| Mensajes del motor en inglés | Salen en español | Mensajes por idioma |
| Descripciones que cambian con el estado | Un solo texto | Textos con condiciones |
| Primera visita y visitas breves | No | Descripción según se haya visto |
| Lámpara, oscuridad y grue | No | Luz: qué se percibe sin ella |
| Combate, ladrón, mago | No hay azar | Azar con semilla dentro del estado (issue 96) |
| Puntuación y movimientos | Contadores sueltos | Decidir si basta con contadores |
| Bote, cubo y globo | No | Estar dentro de algo que se mueve |
| `robot, go east` | No | Dar órdenes a otro |

Lo que ya sirve: lugares, pasajes con condiciones, contadores, reglas `@tick` para mechas y pilas, partidas guardadas y cambio de episodio.

## Tamaño

Cada juego tiene entre 86 y 110 lugares, entre 121 y 147 objetos y unas 200 rutinas propias, más unas 250 comunes a los tres. Los lugares, objetos y textos se pueden extraer del ZIL con un programa; las rutinas hay que traducirlas a reglas una a una.

## Orden

1. **Casa blanca**: del buzón al sótano. Direcciones, contenedores, partículas, inglés, textos con condiciones y luz.
2. **Zork I completo**: azar, trol, ladrón, tesoros, puntos y bote.
3. **Zork II**: mago, robot, cubo y globo.
4. **Zork III**: reglas propias y final.

Cada paso se sube con sus pruebas y con la cobertura por encima del 99 %.
