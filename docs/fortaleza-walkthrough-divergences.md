# Fortaleza — Diferencias con el juego original

El mundo `worlds/fortaleza/` se generó desde `FORT1.PAS` y `FORT2.PAS`.
`tests/original/test_fidelity.py` lee esos fuentes y comprueba pieza a pieza que
habitaciones, textos, pesos, pasajes, contraseñas, talismanes, criaturas, armas,
cosas ocultas y metas coinciden. Aquí solo está lo que **no** es igual.

## La tabla `key` de FORT1

Los textos secretos de la Parte I están cifrados (byte − 20) en `key[1..47]`.
`key[16]` ocupa dos líneas del fuente: contar líneas en vez de cadenas desplaza
todos los índices siguientes. Con el índice correcto no hay «bugs de índices» en
el original: la puerta de cristal es «Agua», la triangular «Rumpelstinskin», los
pulmones mueren con la Espada, el estómago con el Látigo y el corazón con la Daga.

## Diferencias

1. **Una sola aventura.** El original son dos programas; aquí, al ganar la Parte I
   empieza la II. No se conserva nada de una a otra, como en el original.
2. **Mensajes con varias causas.** Cuando el arma nombrada no se lleva encima, el
   mensaje no repite su nombre («Eso no está dentro de sus pertenencias.»). Al dar
   algo a quien no está, o algo que no se tiene, se lee «No puede hacer eso.».
3. **Puerta cerrada.** `ir` ante una puerta cerrada explica que hacen falta unas
   palabras mágicas, en vez de «OUCH! Usted se ha golpeado las narices.».
4. **Nombres ambiguos.** El original elige la primera cosa que encaja; aquí
   «ir puerta» con varias puertas igual de buenas no elige ninguna. Se lee «No le
   comprendo.», y basta con escribir después el nombre completo, sin repetir el verbo.
5. **Antorcha como talismán.** En la Parte I el original acepta cualquier antorcha
   («Antorcha 3» contiene «Antorcha») para la puerta secreta; aquí, solo la Antorcha.
6. **Regalos.** El original compara el nombre completo; aquí, el objeto en sí.
7. **Llegada.** Tras el texto del pasaje se dice en qué lugar se está.
8. **Comandos.** No existen `porciento` ni `ejecutar`. `salvar` guarda la partida,
   no el rastro de comandos. Los saludos según la hora tampoco están.

## Rarezas del original que se conservan

- `los bajos de las cataratas` (Parte II, 30) no tiene entradas ni salidas.
- El túnel del páramo (Parte I, 24) pide un talismán que no existe: siempre mata.
- El ébano y la tercera muralla (Parte II) no se rompen con nada.
- Soltar el pañuelo en la cocina mata, también con «dejar todo».
- Un regalo equivocado se pierde, y ofende a quien ya estaba contento.
