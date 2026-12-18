> Traducción al español. La versión principal está en inglés: [DESIGN.md](DESIGN.md).

# Logos — Diseño

> Logos analiza debates en video (cristianismo frente a ateísmo, agnosticismo, judaísmo, gnosticismo…)
> para aprender a debatir: argumentos, posibles falacias, tácticas, respuestas a preguntas y lenguaje
> no verbal **medido**. Corre en tu equipo; la IA es intercambiable.
> Este documento explica **por qué** el diseño es así. Los valores viven en `tokens.css`.

Contenido: 1 Concepto · 2 Referencias · 3 Leyes de UX aplicadas · 4 Tipografía · 5 Color ·
6 Accesibilidad (contrastes medidos) · 7 Atajos de teclado · 8 Honestidad en la interfaz · 9 Archivos

---

## 1. Concepto: «la sala de lectura»

**Analogía:** Logos es una sala de lectura con una moviola. El video es la fuente primaria; la
transcripción es el texto anotado; las tarjetas de análisis son las **notas al margen** de un estudioso.
Un buen comentario académico nunca confunde lo que dice el texto con lo que el comentarista opina; Logos
tampoco confunde lo **medido** con lo que el **modelo interpreta**.

- **Mood:** sobrio, editorial, nocturno. Grafito cálido (no negro azulado de "app de IA"), tinta color
  hueso, papel de biblioteca en el tema claro. Nada de cruces, vitrales, pergaminos ni dorados de iglesia:
  el usuario es cristiano, pero el producto tiene que ser justo con un ateo o un judío que lo abra.
- **El guiño a "Logos":** está en la tipografía, no en la iconografía. Títulos y citas en **Newsreader**
  (serif de texto largo, con eje óptico) y la interfaz en **Inter**. La marca es una **λ en cursiva**: la
  inicial de *λόγος* (palabra, razón), sin ningún símbolo religioso.
- **Las observaciones del modelo se ven como marginalia:** cursiva serif, color sepia, borde punteado.
  Los datos medidos se ven como tabla: sans, tinta plena, borde sólido, unidad visible.
- **Un solo color "fuerte" por pantalla:** la acción principal es tinta clara sobre grafito (como Linear y
  Vercel usan el blanco), no un color de marca. El color se reserva para **información**: hablantes y
  marcadores.

## 2. Referencias (solo páginas que se abrieron de verdad)

| Referencia | Qué dice la fuente (abierta el 14-12-2026) | Qué tomó Logos |
|---|---|---|
| Claap · Speaker insights — https://help.claap.io/en/articles/7252571-speaker-insights | Una línea de tiempo por hablante con su tiempo total y % de palabra; línea de tiempo, barra del video y transcripción **sincronizadas** (tocar una mueve las otras); clic en el avatar reproduce solo a esa persona. | Carriles por hablante + **medidor de equidad** (% de palabra). Las tres vistas (video, transcripción, línea) son tres controles del mismo televisor. Atajo `S` = solo este hablante. |
| Hudl · Navigate video (vóley) — https://www.hudl.com/support/hudl-volleyball/guides/navigate-video | **Barra de contexto** arriba a la izquierda del video (acción, jugador, marcador); vista *Timeline* separada por equipo con una fila por tipo de acción; tocar cualquier acción salta el video ahí. | La **etiqueta de contexto** sobre el video («B · Posible falacia») y la idea de filas por tipo: carril «¿Respondió?», «Interrupciones», «Movimiento». |
| Hudl Sportscode · Components of a timeline — https://www.hudl.com/support/manuals/sportscode/code/the-timeline/components-of-a-timeline | Filas de código creadas en orden; cada *instancia* es una caja en su fila; cabezal (triángulo) arrastrable. | Turnos de palabra como cajas en su carril; cabezal con triángulo. (Página con capturas de 2015.) |
| Frame.io V4 · Player and commenting — https://blog.frame.io/2024/05/28/frame-io-v4-features-player-and-commenting/ | Vista previa de cuadro al pasar sobre la línea de tiempo; al enviar un comentario **el foco vuelve al reproductor** para seguir usando el teclado; empezar a escribir pausa el video. | Al marcar «No estoy de acuerdo» el foco vuelve al reproductor; escribir en la búsqueda pausa. Vista previa al pasar sobre el minimapa. |
| Descript · Editing with the script — https://help.descript.com/hc/en-us/articles/10164806394509-Editing-with-the-script | Las muletillas detectadas aparecen **subrayadas** en el editor de texto. | En entrenamiento, las muletillas medidas van subrayadas en ámbar en tu transcripción. |
| Kialo Edu · Features — https://kialo-edu.com/features | Una tesis central; debajo, afirmaciones a favor y en contra que a su vez tienen las suyas; vistas de árbol y *sunburst*; se ve qué ramas están poco desarrolladas. | Tarjeta **Steelman** y la estructura tesis → argumentos → contraargumentos (`counter_arguments` del esquema). La página **no** dice nada de colores verde/rojo: no se tomó eso de ahí. |
| Linear · How we redesigned the Linear UI — https://linear.app/now/how-we-redesigned-the-linear-ui | Temas generados en LCH (perceptualmente uniforme); el tema se define con 3 variables (base, acento, contraste); *Inter Display* para títulos; menos ruido y más densidad en navegación. | Neutros sin tinte azul, paleta validada en espacio perceptual (OKLab), densidad de escritorio, "L invertida" (riel + barra superior) alrededor del contenido. |
| Vercel Geist · Colors — https://vercel.com/geist/colors | Escala por función: 100–300 fondos, 400–600 bordes, 700–800 fondos de alto contraste, 900–1000 texto. | Tokens por **función** (`surface-1..3`, `line`, `line-strong`, `line-input`, `text`, `text-2`, `text-3`) en vez de por tono. |
| Raycast · A fresh look and feel — https://www.raycast.com/blog/a-fresh-look-and-feel | Barra de acciones que muestra el atajo al lado de cada acción para **enseñar** atajos; ⌘K abre las acciones. | Cada botón muestra su `kbd`; ⌘K es la paleta global. (Entrada de julio de 2022.) |
| Color Universal Design (Okabe & Ito) — https://jfly.uni-koeln.de/color/ | Usar bermellón en vez de rojo, verde azulado, púrpura rojizo; evitar la franja amarillo-verde; alternar cálidos y fríos; si dos colores son del mismo grupo, que difieran en brillo. | Principios para la paleta de hablantes. **Los hex no salen de esa página** (no trae valores): salieron de la búsqueda de §5 y se miden con `scripts/contraste.mjs`. |

**Buscadas pero no accesibles o no útiles** (no se citan como fuente): Catapult ProVideo (403), centro de
ayuda de Superhuman (403), manual de Raycast (404), shot de Happyscribe en Dribbble (página vacía), colección
"Video Timelines" de Dribbble (2 shots de galerías, nada de líneas de tiempo). **No se consultaron**
Mobbin, Behance, Pinterest ni Arc: no hay referencias de ahí en este diseño. Lo que dicen esas páginas
puede haber cambiado; verificar antes de citarlas afuera.

## 3. Leyes de UX aplicadas

| Ley / principio | Dónde | Cómo |
|---|---|---|
| **Jakob** (la gente espera que funcione como lo que ya usa) | Análisis | Reproductor + transcripción + línea de tiempo con carriles, como Descript, Frame.io y los editores de video. `J K L` como en editores; ⌘K como Linear/Raycast. |
| **Fitts** (objetivos grandes y cercanos son más rápidos) | Todo | Acción principal arriba a la derecha y en la barra inferior en móvil (48 px, al alcance del pulgar). Marcadores de 16 px en escritorio dentro de carriles de 46 px (toda la fila es clicable); atajos `[` `]` para no apuntar. |
| **Hick** (más opciones, más tiempo para decidir) | Inspector, filtros | 5 pestañas máximo; filtros de línea de tiempo en 4 segmentos; en móvil 4 pestañas. Proveedor: 3 opciones, una preseleccionada (local). |
| **Miller** (fragmentos pequeños) | Marcadores, tarjetas | 4 tipos de marcador + 3 tipos de respuesta. Tarjeta: etiqueta → título → confianza → cita → explicación → cómo responder. Línea de tiempo con zoom de 14 min y minimapa del total. |
| **Von Restorff** (lo distinto se recuerda) | Falacias | La posible falacia es lo único con borde de color a la izquierda y subrayado ondulado; el cabezal es el único elemento blanco sólido de la línea de tiempo. |
| **Zeigarnik** (lo incompleto tira) | Biblioteca, entrenamiento | Pipeline con pasos (3 de 5) y tiempo restante; «intento 3 de 3» + barra de tendencia; rúbrica con un punto a medias (…). |
| **Tesler** (la complejidad no desaparece, alguien la carga) | Proveedores | Logos carga con la estimación de costo y tiempo (palabras × tarifa) en vez de pedirle al usuario que la calcule. |
| **Refactoring UI** (jerarquía por peso y color, no solo tamaño) | Todo | Tres niveles de texto (`text`, `text-2`, `text-3`); etiquetas en versalitas pequeñas grises; números en tabulares; menos bordes, más espacio y fondos. |
| **Norman** (affordances y señales) | Línea de tiempo, video | Marcadores son botones con forma propia; cabezal con triángulo; zona de arrastre con borde punteado que *parece* soltable; foco siempre visible. |
| **Krug** (no me hagas pensar) | Textos | Microcopy directa: «Separando voces · quedan ~9 min», «No se pudo extraer el audio · El archivo no tiene pista de sonido · Elegir otro archivo». Errores con causa y acción. |
| **Shneiderman** (vista general primero, zoom y detalle a pedido) | Línea de tiempo | Minimapa del debate completo + ventana de 14 min + tarjeta del momento. |

## 4. Tipografía

| Rol | Fuente | Tamaños | Por qué |
|---|---|---|---|
| Títulos, citas, observaciones del modelo | Newsreader (Production Type, OFL) | 18 / 22 / 28 / 36 / 48 px | Serif de lectura con eje óptico: se ve "de estudio" sin ser antigua. La cursiva marca lo interpretado. |
| Interfaz, datos | Inter (OFL) | 11 / 12 / 13 / 14 / 16 px | Muy legible en tamaños chicos; cifras tabulares para tiempos y porcentajes. |
| Marcas de tiempo | JetBrains Mono (OFL) | 12 px | Los tiempos no "bailan" al reproducir. |

Las tres se sirven desde `fonts/` (woff2, solo latín y latín extendido): **cero CDN**, coherente con una app
100 % local. Licencias en `fonts/LICENSE-*.txt`. Verificado en cada captura: el script imprime las fuentes
cargadas (Newsreader normal e itálica, Inter, JetBrains Mono).

## 5. Color

**Neutros** por función (Geist): `bg` → `surface-1/2/3` → `line` / `line-strong` / `line-input` →
`text-3` / `text-2` / `text`. El video siempre se ve sobre `well` oscuro, también en tema claro (el área del
video fuerza `data-theme="dark"` para que las etiquetas sobre la imagen no pierdan contraste).

**Hablantes (hasta 4).** Cada hablante tiene **tres canales**, para que nadie dependa del color:
1. color, 2. **monograma** (A, B, M…) en un cuadrado, 3. **patrón** del carril: liso, rayado, punteado,
cuadriculado.

| Token | Oscuro | Claro | Patrón |
|---|---|---|---|
| `--spk-1` | `#6F9EFA` azul | `#083F93` | liso |
| `--spk-2` | `#DCB749` oro | `#914F0E` | rayado |
| `--spk-3` | `#D67C98` rosa | `#7C2539` | punteado |
| `--spk-4` | `#A0ECD6` menta | `#006B5C` | cuadriculado |

Cómo se eligieron (en dos partes, y conviene distinguirlas):
1. **Exploración (no reproducible al dígito):** `scripts/buscar-paleta.mjs` prueba combinaciones al azar en
   OKLCH, descarta las que no llegan al contraste pedido y se queda con la que maximiza la distancia mínima
   entre pares bajo visión normal y protan/deutan/tritan simuladas (matrices de Machado et al. 2009,
   severidad 1,0). Hablantes oscuros: 60 000 combinaciones, filtro 5,5:1 sobre `#0E0E0F`. Hablantes claros:
   60 000 combinaciones, filtro 4,5:1 sobre `#FBF9F4`. Los **marcadores oscuros** salieron de una corrida
   así y luego se eligieron y retocaron a mano; los claros, igual.
2. **Ajuste a mano y medición (reproducible):** se aclaró `--spk-3` oscuro y se oscurecieron `--spk-4`,
   `--mk-fallacy` y `--mk-evidence` claros para que el texto sobre chips llegue a 4,5:1; eso bajó la
   separación del tema claro (deutan de 9,9 a 6,9). Los números finales los mide `scripts/contraste.mjs`.

Las matrices de Machado las escribí de memoria: cada fila suma 1,0000 (control básico que pasa), pero no las
cotejé con el artículo; [Probable] que sean las correctas. Tabla de resultados en §6.

**Marcadores semánticos.** Siempre **glifo + palabra**; el color refuerza, no informa solo.

| Marcador | Glifo | Oscuro | Claro |
|---|---|---|---|
| Argumento sólido | ▲ | `#B9E8A2` | `#204B1C` |
| Posible falacia | ✕ (+ subrayado ondulado) | `#F2857B` | `#9E4535` |
| Evidencia | ■ | `#6CC6E2` | `#02677F` |
| Táctica | ◆ | `#A487E6` | `#69349B` |
| Responde / a otra cosa / evade | ● / ◐ / ○ | `#8BD3A0` / `#E7B75A` / `#F2857B` | `#276E41` / `#8A5A00` / `#9E4535` |

Hablantes y marcadores comparten algunos tonos (no hay 8 tonos distinguibles para daltónicos con este
contraste). Por eso los marcadores nunca se pintan como carril y los carriles nunca llevan glifo: la
**forma** separa las dos familias.

**Medido vs. observación del modelo.**

| | Medido | Observación del modelo |
|---|---|---|
| Borde | sólido `line-strong` | punteado `--observed` (sepia) |
| Texto | sans, cifra grande tabular **con unidad** | serif **cursiva**, frase |
| Etiqueta | «✓ MEDIDO» + fuente técnica (p. ej. «pose · 30 fps») | «◌ OBSERVACIÓN DEL MODELO» + «no es un hecho · basada en …» |

La etiqueta de la observación es la misma cadena fija del backend
(`NONVERBAL_LABEL = "model observation (not a fact)"` en `backend/logos/schema.py`).

**Movimiento.** 80 / 140 / 200 / 320 ms con `ease-out`; nada rebota salvo confirmaciones
(`ease-spring`). `prefers-reduced-motion` lleva todo a 0.

## 6. Accesibilidad — contrastes medidos

Generado con `node scripts/contraste.mjs` (WCAG 2.x; el script sale con error si algo baja del mínimo).
Mínimos usados: texto 4,5:1; foco y bordes de controles 3:1 (WCAG 1.4.11). Resultado actual: **0 fallas**.

Otros pisos:
- **Foco visible** en todo control: anillo de 2 px `--focus` con 2 px de separación (marfil en oscuro,
  tinta en claro; 13–16:1).
- **Áreas táctiles:** 48 px en móvil (`--hit-min`): barra inferior, pestañas, botones, filtros (40 px
  visibles + área extendida a 48). En escritorio con puntero fino, 32 px (`--hit-dense`, por encima de los
  24 px de WCAG 2.5.8).
- **Nada solo por color:** hablante = color + monograma + patrón; marcador = color + glifo + palabra;
  respuesta = color + glifo + palabra; muletillas = subrayado.
- **Lectores de pantalla:** cada marcador es un `button` con `aria-label` «Posible falacia · 45:10»;
  pestañas con `role="tab"`; radios de proveedor con `role="radio"`.
- **Debilidad conocida:** en el tema claro la separación para daltonismo baja. Peor par simulado
  (ΔE OKLab, tabla de arriba): hablantes **6,9** (deutan) en claro frente a **11,9** (tritan) en oscuro;
  marcadores **6,1** (protan) en claro frente a **10,9** (deutan) en oscuro. Pasa porque en papel los
  colores tienen que oscurecerse para llegar a 4,5:1. Ahí pesan más el monograma, el patrón y el glifo.
  El tema oscuro es el principal.


### Tema oscuro

| Primer plano | Fondo | Ratio | Nivel |
|---|---|---|---|
| text #EEEAE1 | bg #0E0E0F | 16.07 | AAA |
| text #EEEAE1 | surface-1 #151516 | 15.20 | AAA |
| text #EEEAE1 | surface-2 #1C1C1E | 14.17 | AAA |
| text #EEEAE1 | surface-3 #252528 | 12.73 | AAA |
| text-2 #B7B2A8 | bg #0E0E0F |  9.14 | AAA |
| text-2 #B7B2A8 | surface-1 #151516 |  8.64 | AAA |
| text-2 #B7B2A8 | surface-2 #1C1C1E |  8.06 | AAA |
| text-2 #B7B2A8 | surface-3 #252528 |  7.24 | AAA |
| text-3 #969189 | bg #0E0E0F |  6.16 | AA |
| text-3 #969189 | surface-1 #151516 |  5.83 | AA |
| text-3 #969189 | surface-2 #1C1C1E |  5.44 | AA |
| text-3 #969189 | surface-3 #252528 |  4.88 | AA |
| on-primary #111112 | primary #EEEAE1 | 15.72 | AAA |
| spk-1 #6F9EFA | bg #0E0E0F |  7.30 | AAA |
| spk-1 #6F9EFA | surface-2 #1C1C1E |  6.44 | AA |
| spk-2 #DCB749 | bg #0E0E0F | 10.03 | AAA |
| spk-2 #DCB749 | surface-2 #1C1C1E |  8.84 | AAA |
| spk-3 #D67C98 | bg #0E0E0F |  6.61 | AA |
| spk-3 #D67C98 | surface-2 #1C1C1E |  5.83 | AA |
| spk-4 #A0ECD6 | bg #0E0E0F | 14.21 | AAA |
| spk-4 #A0ECD6 | surface-2 #1C1C1E | 12.53 | AAA |
| mk-fallacy #F2857B | bg #0E0E0F |  7.73 | AAA |
| mk-fallacy #F2857B | surface-2 #1C1C1E |  6.82 | AA |
| mk-argument #B9E8A2 | bg #0E0E0F | 13.90 | AAA |
| mk-argument #B9E8A2 | surface-2 #1C1C1E | 12.26 | AAA |
| mk-evidence #6CC6E2 | bg #0E0E0F |  9.94 | AAA |
| mk-evidence #6CC6E2 | surface-2 #1C1C1E |  8.76 | AAA |
| mk-tactic #A487E6 | bg #0E0E0F |  6.60 | AA |
| mk-tactic #A487E6 | surface-2 #1C1C1E |  5.82 | AA |
| ans-yes #8BD3A0 | bg #0E0E0F | 10.95 | AAA |
| ans-yes #8BD3A0 | surface-2 #1C1C1E |  9.66 | AAA |
| ans-dodge #F2857B | bg #0E0E0F |  7.73 | AAA |
| ans-dodge #F2857B | surface-2 #1C1C1E |  6.82 | AA |
| ans-other #E7B75A | bg #0E0E0F | 10.40 | AAA |
| ans-other #E7B75A | surface-2 #1C1C1E |  9.17 | AAA |
| ok #8BD3A0 | bg #0E0E0F | 10.95 | AAA |
| ok #8BD3A0 | surface-2 #1C1C1E |  9.66 | AAA |
| warn #E7B75A | bg #0E0E0F | 10.40 | AAA |
| warn #E7B75A | surface-2 #1C1C1E |  9.17 | AAA |
| danger #FF8070 | bg #0E0E0F |  7.88 | AAA |
| danger #FF8070 | surface-2 #1C1C1E |  6.95 | AA |
| info #8AB4F8 | bg #0E0E0F |  9.16 | AAA |
| info #8AB4F8 | surface-2 #1C1C1E |  8.07 | AAA |
| measured #EEEAE1 | bg #0E0E0F | 16.07 | AAA |
| measured #EEEAE1 | surface-2 #1C1C1E | 14.17 | AAA |
| observed #C2B59B | bg #0E0E0F |  9.53 | AAA |
| observed #C2B59B | surface-2 #1C1C1E |  8.41 | AAA |
| focus #F4E3B5 | bg #0E0E0F | 15.16 | AAA |
| focus #F4E3B5 | surface-2 #1C1C1E | 13.37 | AAA |
| line-input #6E6A64 | bg #0E0E0F |  3.59 | AA (UI) |
| line-input #6E6A64 | surface-1 #151516 |  3.40 | AA (UI) |
| on-well #B7B2A8 | well #070708 |  9.54 | AAA |

| Texto sobre chip tintado | Ratio |
|---|---|
| mk-fallacy sobre su chip #3a2b2b |  5.39 (AA) · texto principal 11.21 |
| mk-argument sobre su chip #323930 |  8.58 (AAA) · texto principal  9.92 |
| mk-evidence sobre su chip #273439 |  6.61 (AA) · texto principal 10.69 |
| mk-tactic sobre su chip #2f2b3a |  4.70 (AA) · texto principal 11.45 |
| spk-1 sobre su chip #282e3d |  5.13 (AA) · texto principal 11.30 |
| spk-2 sobre su chip #373224 |  6.64 (AA) · texto principal 10.64 |
| spk-3 sobre su chip #36292f |  4.75 (AA) · texto principal 11.55 |
| spk-4 sobre su chip #2e3938 |  8.79 (AAA) · texto principal  9.95 |

| Grupo | Visión | ΔE OKLab mínimo entre pares | Par más cercano |
|---|---|---|---|
| Hablantes | normal | 17.6 | spk-2 / spk-4 |
| Hablantes | protan | 14.7 | spk-1 / spk-3 |
| Hablantes | deutan | 15.7 | spk-2 / spk-4 |
| Hablantes | tritan | 11.9 | spk-2 / spk-3 |
| Marcadores | normal | 16.8 | mk-argument / mk-evidence |
| Marcadores | protan | 15.6 | mk-argument / mk-evidence |
| Marcadores | deutan | 10.9 | mk-evidence / mk-tactic |
| Marcadores | tritan | 13.8 | mk-argument / mk-evidence |

### Tema claro

| Primer plano | Fondo | Ratio | Nivel |
|---|---|---|---|
| text #1A1916 | bg #FAF8F3 | 16.56 | AAA |
| text #1A1916 | surface-1 #FFFFFF | 17.58 | AAA |
| text #1A1916 | surface-2 #F3F0E8 | 15.44 | AAA |
| text #1A1916 | surface-3 #E9E5DA | 13.97 | AAA |
| text-2 #4F4B44 | bg #FAF8F3 |  8.17 | AAA |
| text-2 #4F4B44 | surface-1 #FFFFFF |  8.67 | AAA |
| text-2 #4F4B44 | surface-2 #F3F0E8 |  7.61 | AAA |
| text-2 #4F4B44 | surface-3 #E9E5DA |  6.89 | AA |
| text-3 #6B665D | bg #FAF8F3 |  5.37 | AA |
| text-3 #6B665D | surface-1 #FFFFFF |  5.70 | AA |
| text-3 #6B665D | surface-2 #F3F0E8 |  5.01 | AA |
| text-3 #6B665D | surface-3 #E9E5DA |  4.53 | AA |
| on-primary #FAF8F3 | primary #1A1916 | 16.56 | AAA |
| spk-1 #083F93 | bg #FAF8F3 |  9.23 | AAA |
| spk-1 #083F93 | surface-2 #F3F0E8 |  8.61 | AAA |
| spk-2 #914F0E | bg #FAF8F3 |  5.94 | AA |
| spk-2 #914F0E | surface-2 #F3F0E8 |  5.54 | AA |
| spk-3 #7C2539 | bg #FAF8F3 |  9.07 | AAA |
| spk-3 #7C2539 | surface-2 #F3F0E8 |  8.46 | AAA |
| spk-4 #006B5C | bg #FAF8F3 |  6.07 | AA |
| spk-4 #006B5C | surface-2 #F3F0E8 |  5.66 | AA |
| mk-fallacy #9E4535 | bg #FAF8F3 |  5.89 | AA |
| mk-fallacy #9E4535 | surface-2 #F3F0E8 |  5.49 | AA |
| mk-argument #204B1C | bg #FAF8F3 |  9.49 | AAA |
| mk-argument #204B1C | surface-2 #F3F0E8 |  8.85 | AAA |
| mk-evidence #02677F | bg #FAF8F3 |  6.09 | AA |
| mk-evidence #02677F | surface-2 #F3F0E8 |  5.68 | AA |
| mk-tactic #69349B | bg #FAF8F3 |  7.71 | AAA |
| mk-tactic #69349B | surface-2 #F3F0E8 |  7.19 | AAA |
| ans-yes #276E41 | bg #FAF8F3 |  5.83 | AA |
| ans-yes #276E41 | surface-2 #F3F0E8 |  5.43 | AA |
| ans-dodge #9E4535 | bg #FAF8F3 |  5.89 | AA |
| ans-dodge #9E4535 | surface-2 #F3F0E8 |  5.49 | AA |
| ans-other #8A5A00 | bg #FAF8F3 |  5.58 | AA |
| ans-other #8A5A00 | surface-2 #F3F0E8 |  5.20 | AA |
| ok #276E41 | bg #FAF8F3 |  5.83 | AA |
| ok #276E41 | surface-2 #F3F0E8 |  5.43 | AA |
| warn #8A5A00 | bg #FAF8F3 |  5.58 | AA |
| warn #8A5A00 | surface-2 #F3F0E8 |  5.20 | AA |
| danger #B3261E | bg #FAF8F3 |  6.16 | AA |
| danger #B3261E | surface-2 #F3F0E8 |  5.74 | AA |
| info #2F5FC4 | bg #FAF8F3 |  5.57 | AA |
| info #2F5FC4 | surface-2 #F3F0E8 |  5.19 | AA |
| measured #1A1916 | bg #FAF8F3 | 16.56 | AAA |
| measured #1A1916 | surface-2 #F3F0E8 | 15.44 | AAA |
| observed #6E5A36 | bg #FAF8F3 |  6.22 | AA |
| observed #6E5A36 | surface-2 #F3F0E8 |  5.80 | AA |
| focus #1A1916 | bg #FAF8F3 | 16.56 | AAA |
| focus #1A1916 | surface-2 #F3F0E8 | 15.44 | AAA |
| line-input #8C8576 | bg #FAF8F3 |  3.45 | AA (UI) |
| line-input #8C8576 | surface-1 #FFFFFF |  3.66 | AA (UI) |
| on-well #B7B2A8 | well #0E0E0F |  9.14 | AAA |

| Texto sobre chip tintado | Ratio |
|---|---|
| mk-fallacy sobre su chip #ece2da |  4.90 (AA) · texto principal 13.78 |
| mk-argument sobre su chip #e2e3d8 |  7.78 (AAA) · texto principal 13.57 |
| mk-evidence sobre su chip #e0e5e0 |  5.06 (AA) · texto principal 13.77 |
| mk-tactic sobre su chip #e8e1e2 |  6.35 (AA) · texto principal 13.64 |
| spk-1 sobre su chip #e0e2e1 |  7.53 (AAA) · texto principal 13.51 |
| spk-2 sobre su chip #ebe3d7 |  4.96 (AA) · texto principal 13.81 |
| spk-3 sobre su chip #e9e0da |  7.40 (AAA) · texto principal 13.51 |
| spk-4 sobre su chip #e0e5dd |  5.04 (AA) · texto principal 13.75 |

| Grupo | Visión | ΔE OKLab mínimo entre pares | Par más cercano |
|---|---|---|---|
| Hablantes | normal | 13.1 | spk-2 / spk-3 |
| Hablantes | protan | 9.3 | spk-2 / spk-4 |
| Hablantes | deutan | 6.9 | spk-3 / spk-4 |
| Hablantes | tritan | 8.1 | spk-1 / spk-4 |
| Marcadores | normal | 15.5 | mk-argument / mk-evidence |
| Marcadores | protan | 6.1 | mk-fallacy / mk-argument |
| Marcadores | deutan | 8.1 | mk-evidence / mk-tactic |
| Marcadores | tritan | 11.9 | mk-argument / mk-tactic |

Fallas: 0

## 7. Atajos de teclado

Se muestran al lado de cada acción (patrón Raycast) y con `?` se abre la hoja completa. Los saltos del
reproductor siguen a YouTube (ley de Jakob: es el reproductor que la gente ya conoce): `J`/`L` ±10 s y
`←`/`→` ±5 s. Los marcados *(planeado)* todavía no existen en la app; la hoja `?` muestra solo los que sí.

| Contexto | Atajo | Acción |
|---|---|---|
| Global | `⌘K` | Paleta: buscar debates y acciones (buscar frases y falacias: *planeado*) |
| | `G` `B` / `G` `A` / `G` `E` / `G` `,` | Ir a Biblioteca / Análisis / Entrenamiento / Ajustes *(planeado)* |
| | `?` | Hoja de atajos |
| | `⌘⇧L` (`Ctrl+Shift+L` en Linux) | Cambiar tema claro / oscuro (también con el botón del riel) |
| Reproductor | `K` o `Espacio` | Reproducir / pausar |
| | `J` / `L` | −10 s / +10 s |
| | `←` / `→` | −5 s / +5 s |
| | `<` / `>` | Velocidad −/+ *(planeado)* |
| | `C` / `F` / `M` | Subtítulos / pantalla completa / silencio *(planeado)* |
| Línea de tiempo | `[` / `]` | Marcador anterior / siguiente |
| | `⌥[` / `⌥]` | Falacia anterior / siguiente *(planeado)* |
| | `Q` | Siguiente pregunta del moderador *(planeado)* |
| | `1`–`4` | Filtro: Todo / Falacias / Preguntas / No verbal *(planeado)* |
| | `+` / `−` | Acercar / alejar *(planeado; hoy con los botones + y −)* |
| | `S` | Reproducir solo al hablante seleccionado (patrón Claap) *(planeado)* |
| Transcripción | `/` | Buscar en la transcripción (pausa el video) *(planeado)* |
| | `↵` | Ir al momento de la frase con foco |
| Inspector | `←` / `→` | Pestaña anterior / siguiente (con el foco en las pestañas) |
| | `↵` / `Esc` | Abrir / cerrar tarjeta *(planeado)* |
| | `D` | «No estoy de acuerdo» (el foco vuelve al video, patrón Frame.io) *(planeado)* |
| | `T` | Practicar este momento (va a Entrenamiento) *(planeado)* |
| Biblioteca | `U` | Elegir video |
| | `⌘V` | Pegar enlace *(planeado)* |
| | `⌘↵` | Analizar |
| | `↑` `↓` `↵` | Moverse y abrir *(planeado)* |
| Entrenamiento | `R` | Grabar / detener *(planeado)* |
| | `Espacio` | Reproducir tú y referencia a la vez *(planeado)* |

## 8. Honestidad en la interfaz

Reglas de diseño que siguen las del esquema del backend:
1. **Sin ganador.** No hay marcador, trofeo ni «quién ganó». El medidor de equidad muestra condiciones
   (tiempo de palabra, interrupciones, preguntas), no resultados.
2. **«Posible falacia», nunca «falacia».** Siempre con confianza (baja / media / alta + valor) y la línea
   «Por qué "posible": el modelo puede leer mal la intención», más el botón «No estoy de acuerdo».
3. **Medido vs. modelo** en todas partes (ver §5). En la tabla de equidad, palabra e interrupciones son
   medidas; «responde / a otra cosa / evade» lleva asterisco: juicio del modelo.
4. **Steelman de los dos lados** (selector «De A / De B»): enseña a responder a lo más fuerte del otro.
5. **Datos de ejemplo ficticios.** Arriaga, Benavente, Toledano, etc. no son personas reales; las frases
   son inventadas para el mockup. Las posibles falacias están repartidas entre los dos lados.

## 9. Archivos

| Archivo | Qué es |
|---|---|
| `tokens.css` | **Fuente única**: fuentes, escala, espaciado, radios, movimiento, colores oscuro/claro |
| `tailwind.preset.js` | Preset para Tailwind v3 (solo `var(--…)`, ningún hex) |
| `tailwind.v4.css` | Mapeo `@theme` para Tailwind v4. **No probado** contra un build real (la app aún no tiene frontend) |
| `COMPONENTS-es.md` | Especificación de componentes y estados |
| `mockups/*.html` | Mockups estáticos (se generan desde `mockups/_src/` con `scripts/build.py`, que incrusta el sprite SVG) |
| `mockups/logos.css` | Estilos de componentes de los mockups (solo consume tokens) |
| `capturas/*.png` | 1440×900 y 390×844 de cada mockup; `-claro` = tema claro; `-inspector` = panel derecho desplazado; `-completa` = página entera. `2-analisis-390x844` es solo el **respaldo** apilado del escritorio: el diseño móvil real es `2-analisis-movil` |
| `scripts/buscar-paleta.mjs` | Búsqueda exploratoria de paletas (aleatoria) |
| `scripts/contraste.mjs` | Contrastes WCAG y separación para daltonismo, leídos de `tokens.css` |
| `scripts/check-sync.mjs` | Verifica que `tailwind.v4.css` repita bien fuentes/radios/curvas |
| `scripts/capturas.mjs` | Capturas con Playwright (`PLAYWRIGHT_DIR=…/node_modules`) |
