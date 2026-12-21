# Decisiones de color y espaciado

## Cómo está organizado
- `css/base.css`: única hoja compartida (componentes + variables que no cambian: espacios, radios, tipografía).
- `css/temas/azul.css`, `calida.css`, `violeta.css`: **solo variables** (colores y sombras), cada una con tema claro y oscuro.
- Para usar una paleta en la app: deja un solo `<link>` de tema y pon `data-paleta` y `data-tema` en `<html>`.
- `js/vista-previa.js` es opcional: solo cambia de paleta al revisar las maquetas. Se puede borrar.

## Color
- **Las caras mandan.** Las superficies son neutras y de poca saturación; el único color fuerte en pantalla es el acento y los estados. En oscuro, el fondo bajo las miniaturas es el más oscuro de la paleta, para que las caras destaquen sin deslumbrar.
- **Oscuro sin negro puro ni blanco puro.** Fondos entre L 5–12 % y texto a ~90 % de claridad: contraste alto (≥ 7:1) sin fatiga en sesiones largas.
- **Los semáforos no cambian entre paletas.** Verde («Muy parecido»), ámbar («Parecido») y rojo («Poco parecido») se mantienen iguales en las tres, porque son significado, no estilo. Siempre llevan texto y un punto, nunca solo color ni porcentajes.
- **Por eso los acentos evitan verde, ámbar y rojo:** azul (gris azulado), café-miel (cálida) y violeta. La cálida es la más cercana al ámbar; se resuelve con tonos más marrones/dorados en el acento y etiquetas siempre con texto.
- **Contraste verificado por script** (WCAG): texto ≥ 7:1, texto secundario ≥ 4,5:1, etiquetas y botones ≥ 4,5:1, bordes de controles y anillo de foco ≥ 3:1, en las 6 combinaciones.
- **Peligro es otra cosa que «poco parecido».** Las acciones irreversibles (Terminar instancia, juntar carpetas) usan borde rojo completo + fondo propio + botón rojo sólido solo en la confirmación.
- **Un principal por zona.** Solo el botón principal lleva el color de acento relleno.

## Espaciado
- Escala de 4 px (4, 8, 12, 16, 24, 32, 48). Entre caras: 12 px; dentro de tarjetas: 16–24 px; entre secciones: 24 px.
- Caras: mínimo 88 px (la tarjeta mide ≥ 120 px y la miniatura cuadrada llena su ancho). Muy poco adorno: borde de 2 px que solo cambia al seleccionar o enfocar.
- Objetivos táctiles/clic ≥ 40 px de alto; botones de acción principal 48 px.
- Escritorio ≥ 1280 px. Bajo ~1100 px los pasos no actuales muestran solo el número; bajo ~960 px las columnas se apilan. Probado hasta 800 px.

## Supuestos a confirmar
- Mapa de pasos ↔ pantallas: Inicio = Carpetas (mientras procesa: Mapeo), Revisión del mapeo = Revisión, Informe = Organizar, Corrección = Corrección, y Terminar tras confirmar.
- Los datos (860 fotos, nombres, cifras) son de ejemplo y consistentes entre pantallas.
- Los rostros son figuras de CSS como marcador de posición.
