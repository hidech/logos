> Traducción al español. La versión principal está en inglés: [COMPONENTS.md](COMPONENTS.md).

# Logos — Componentes

Cada componente: **anatomía → estados → comportamiento → accesibilidad → datos que consume** (campos de
`backend/logos/schema.py` cuando existen; lo que no existe en el esquema va marcado como **[nuevo]** para
que el backend lo agregue). Clases de referencia en `mockups/logos.css`.

---

## 1. Reproductor de video (`.player`)

- **Anatomía:** pozo oscuro 16:9 (`--well`, siempre tema oscuro) · etiqueta de contexto arriba a la
  izquierda (monograma del hablante + marcador activo, patrón Hudl) · subtítulos abajo (fondo 60 % negro,
  16 px) · barra de controles: −10 s, reproducir/pausa, +10 s, tiempo actual / total (mono), barra de avance
  con muescas de marcadores, velocidad, subtítulos, pantalla completa.
- **Estados:** cargando (esqueleto del cuadro + barra deshabilitada) · reproduciendo · pausado · error de
  códec («Este formato no se puede reproducir aquí. Convertir a MP4» + botón) · sin video (solo audio: forma
  de onda en el pozo).
- **Comportamiento:** escribir en cualquier campo pausa (Frame.io); al cerrar una tarjeta o enviar «No estoy
  de acuerdo» el foco vuelve al reproductor. Al pasar sobre la barra: vista previa del cuadro + marcador
  más cercano.
- **A11y:** todos los botones con `aria-label` que incluye el atajo («Pausa (K / espacio)»); tiempo con
  `aria-live="off"` (no se anuncia cada segundo).

## 2. Línea de tiempo con carriles (`.tl`)

- **Anatomía (arriba → abajo):** cabecera (título · rango visible · **minimapa** del debate completo con
  ventana · filtros Todo/Falacias/Preguntas/No verbal · zoom) · regla de tiempo · **Bloques** (capítulos
  temáticos) · un **carril por hablante** (46 px) con turnos como cajas (color + patrón + borde superior) y
  marcadores encima · carril **¿Respondió?** (●/◐/○) · **Interrupciones** (marca del color de quien
  interrumpe) · señales medidas (**Movimiento A/B**, sparkline) · leyenda con atajos.
- **Marcador (`.pin`):** botón 16 px con glifo; seleccionado = anillo `--focus`. Toda la fila es zona de
  clic (Fitts): clic en el carril vacío mueve el cabezal.
- **Estados:** vacío (sin análisis IA: solo turnos y señales; mensaje «Corre el análisis para ver
  marcadores») · cargando (carriles en esqueleto) · filtrado (los demás marcadores bajan a 25 % de
  opacidad, no desaparecen, para no perder contexto) · zoom (8 niveles, de 2 min al debate completo).
- **Comportamiento:** cabezal arrastrable; `[` `]` saltan entre marcadores visibles; hover muestra
  tooltip «Posible falacia · 45:10 · Benavente»; clic abre la tarjeta en el inspector y mueve el video.
- **Datos:** turnos y solapamientos = diarización; marcadores = `key_arguments[].t_start`,
  `fallacies[].t`, `evidence[].t`, `tactics[].t`; preguntas **[nuevo]**
  `questions[] {t, asked_by, to, answer_t, verdict: "answers"|"evades"|"answers something else", confidence}`;
  bloques **[nuevo]** `chapters[] {t_start, t_end, title}`; señales = pipeline no verbal.

## 3. Transcripción sincronizada (`.tr`)

- **Anatomía:** intervención = monograma · nombre · marca de tiempo (botón) · etiqueta de respuesta si
  aplica · texto a 13 px / 1,65. Fragmentos marcados con subrayado del color del marcador (ondulado para
  posible falacia, Von Restorff). La palabra actual con fondo `--selection`.
- **Estados:** sigue al video (por defecto; se suelta al hacer scroll manual y aparece «Volver al momento
  actual») · búsqueda (`/`, resultados resaltados, `↵` salta) · transcribiendo (párrafos en esqueleto
  después del último segundo procesado).
- **Datos:** segmentos de la transcripción con palabras y tiempos; `quote` de cada hallazgo para ubicar el
  subrayado.

## 4. Tarjetas de análisis (`.card`)

Estructura común: **etiqueta** (glifo + tipo en versalitas) · hablante · tiempo → **título** en serif →
(confianza) → **cita** en cursiva serif → explicación → bloque «Cómo responder» → pie con acciones.

| Tipo | Específico | Campos |
|---|---|---|
| Argumento ▲ | Apoyo + evidencia vinculada | `Argument.claim/support/quote/t_start/t_end` |
| **Posible falacia** ✕ | Título = nombre; medidor de confianza de 3 barras + valor («media · 0,62»); «Por qué "posible"»; botón **No estoy de acuerdo** | `Fallacy.name/explanation/quote/t/confidence` + valor numérico **[nuevo]** `confidence_score` |
| Evidencia ■ | Tipo (escritura, historia, ciencia…) como chip | `Evidence.type/description/t` |
| Táctica ◆ | Qué hace y por qué funciona | `Tactic.name/description/quote/t` |
| **¿Respondió?** ●◐○ | Pregunta + resumen de la respuesta + veredicto con glifo y palabra | **[nuevo]** `questions[]` |
| **Steelman** | Selector «De A / De B»; título = la versión más fuerte de la postura; 2–4 premisas numeradas; «Úsalo para responder a lo más fuerte» | **[nuevo]** `SpeakerAnalysis.steelman {thesis, premises[], moments[]}` |
| Lección | Título, por qué, ejercicio («Practicar» → Entrenamiento) | `Lesson.title/why/drill/t` |

- **Estados:** por defecto · seleccionada (borde izquierdo del color del marcador) · en desacuerdo (atenuada,
  etiqueta «Marcaste que no estás de acuerdo») · esqueleto.

## 5. No verbal: medido vs. observación del modelo (`.nv`)

| | `.nv.measured` | `.nv.observed` |
|---|---|---|
| Borde | sólido | punteado sepia |
| Encabezado | «✓ MEDIDO» | «◌ OBSERVACIÓN DEL MODELO» |
| Cuerpo | cifra tabular grande + unidad + qué es | frase en cursiva serif |
| Pie | fuente técnica («pose · 30 fps · MediaPipe») | «no es un hecho · basada en "<related_signal>"» |

Siempre en pareja cuando existe la observación: la observación muestra **en qué señal medida se apoya**
(`NonVerbalObservation.related_signal`), y la etiqueta es la fija del backend (`NONVERBAL_LABEL`).

## 6. Medidor de equidad (`.fair`)

- **Anatomía:** barra apilada de tiempo de palabra (color + patrón por hablante) · tabla: participante ·
  % y minutos · interrupciones · respuestas (● ◐ ○ de N preguntas) · nota «Palabra e interrupciones:
  medidas. * Respuestas: juicio del modelo».
- **Reglas:** no hay «ganador» ni color rojo/verde por persona. Se resalta en negrita el máximo de cada
  columna, nada más.
- **Datos [nuevo]:** `fairness {speakers[]: {id, talk_seconds, interruptions_made, questions_received,
  answers: {"answers", "evades", "answers something else"}}}`. Talk time e interrupciones salen de la diarización
  (solapamientos > 0,5 s), no del LLM.

## 7. Progreso del pipeline (`.steps`)

- **5 pasos fijos:** Extraer audio → Transcribir → Separar voces → Señales no verbales → Análisis IA.
  Segmentos: hecho (gris claro), en curso (relleno parcial), pendiente (vacío).
- **Texto:** «Separando voces · 68 % · quedan ~9 min · paso 3 de 5» (Zeigarnik + Krug). En cola: «En cola ·
  2.º». Cancelar con `⌫` sobre la fila.
- **Error:** en rojo `--danger` qué pasó, debajo la causa en lenguaje simple y **una** acción («Elegir otro
  archivo», «Reintentar», «Cambiar a modelo más chico»). Nunca un código de error solo.

## 8. Proveedor y ajustes con costo estimado (`.opt`)

- **Opciones (radio):** Local · Ollama (preseleccionada, insignia PRIVADO, «US$0 · ~22 min») · API en la
  nube con tu clave («≈ US$0,40 estimado · el texto sale de tu equipo; el video no») · Solo medir, sin IA.
- **Estimación:** `palabras de transcripción × tokens por palabra × tarifa configurada`; tiempo local =
  benchmark del equipo. Se muestra «estimado» y la base del cálculo debajo. Las cifras del mockup son de
  ejemplo.
- **Ajustes:** clave de API (campo con `line-input`, botón «Probar»), modelo local (lista de Ollama
  instalados), idioma de transcripción, «Borrar todos los datos».

## 9. Zona para subir (`.drop`)

- **Estados:** reposo (borde punteado, ícono, «Arrastra un video de debate», formatos, `U`) · arrastre
  encima (borde sólido `--text`, fondo `surface-2`, «Suelta para analizar») · validando · rechazado
  («Ese archivo no es un video» en `--danger`) · enlace pegado (vista previa con título y duración).
- **Móvil:** se compacta a una fila de 48 px de alto mínimo; el selector de proveedor pasa a una hoja inferior.

## 10. Estados vacío / carga / error

- **Vacío (biblioteca nueva):** «λ» grande en cursiva + «Tu biblioteca está vacía» + «Arrastra un debate o
  pega un enlace» + un botón. Sin ilustraciones religiosas.
- **Carga:** esqueletos con la forma final (no spinners) y animación de brillo que se apaga con
  `prefers-reduced-motion`.
- **Error de sección:** `.alert` con borde `--danger` al 45 %, causa y acción; el resto de la pantalla sigue
  usable.
- **Modelo no disponible:** «Ollama no está corriendo» + comando para iniciarlo + «Reintentar».

## 11. Entrenamiento: vista de comparación

- **Columnas (escritorio):** consigna (ejercicio, objeción en versión steelman, rúbrica con ✓ / … / ✕,
  tiempo usado) · comparación (tú y referencia lado a lado, reproducción simultánea, «Sincronizar por
  idea», línea de tiempo comparada con carriles Tú / Muletillas / Referencia / Pausas, estructura de cada
  respuesta en 4 pasos, tu transcripción con muletillas subrayadas) · métricas **medidas** (ritmo,
  muletillas, pausas > 1 s, mirada a cámara, energía de movimiento; con referencia y tendencia de los
  últimos 3 intentos) + **observaciones del modelo** punteadas + «Siguiente intento».
- **Estados:** preparado (cámara, cuenta 3-2-1) · grabando (punto rojo, tiempo restante, subtítulos en
  vivo; `R` detiene) · procesando · revisión (lo del mockup).
- **Móvil:** consigna → tu video → métricas; la referencia se abre como hoja; botón fijo «Grabar otra vez»
  de 48 px.
- **Datos [nuevo]:** `attempt {id, exercise_id, duration, metrics {wpm, fillers[], pauses[], gaze_pct,
  motion_delta}, rubric[] {criterion, verdict, t, confidence}, structure[] {step, t_start, t_end}}`.

## 12. Análisis en móvil (390 px)

Video fijo arriba · tira de línea de tiempo resumida (2 carriles + marcas, se arrastra) · 4 pestañas de 48
px (Momento, Texto, Equidad, Lecciones) · tarjetas a 16 px · barra inferior fija: marcador anterior ·
**Practicar esta respuesta** · siguiente. No es el escritorio encogido: la línea de tiempo completa se
reemplaza por la tira y la navegación pasa a la barra del pulgar.

Implementado en `frontend/src/VideoView.tsx` (`MobileAnalysis`, `Strip`), por debajo de 760 px. Reparto del
contenido en las 4 pestañas: **Momento** = tarjeta del marcador + Hallazgos (posibles falacias / preguntas) +
steelman · **Texto** = transcripción · **Equidad** = tabla de equidad + señales medidas · **Lecciones** =
lecciones + resumen y participantes. Desviación del mockup: mientras Práctica no exista, el botón central es
**Reproducir / Pausa** (no se muestra una acción que no funciona). En análisis no se muestra el riel: se
vuelve con la flecha de la cabecera.

Inspector de escritorio: 5 pestañas (Momento · Resumen · Hallazgos · Lecciones · Medido). Falacias y
Preguntas comparten «Hallazgos» con un selector adentro (ley de Hick).
