<div align="center">

<img src="docs/assets/logo.svg" width="112" alt="Logo de Logos: una lambda en cursiva con un punto azul y uno dorado, los dos lados de un debate">

# Logos

**Aprende a debatir estudiando debates reales.**<br>
Sube el video de un debate. Logos mapea cada argumento, marca *posibles* falacias con su nivel de confianza,
revisa si cada pregunta se respondió de verdad y arma la versión más fuerte de cada lado.
Todo en tu propio equipo.

[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-EEEAE1?labelColor=0E0E0F)](LICENSE)
![Local primero](https://img.shields.io/badge/local-Whisper%20%2B%20pyannote%20%2B%20Ollama-6F9EFA?labelColor=0E0E0F)
![Plataforma](https://img.shields.io/badge/macOS-Apple%20Silicon-DCB749?labelColor=0E0E0F)
[![PRs bienvenidos](https://img.shields.io/badge/PRs-bienvenidos-7FB77E?labelColor=0E0E0F)](CONTRIBUTING.md)

[Inicio rápido](#inicio-rápido) · [Qué obtienes](#qué-obtienes) · [Cómo funciona](#cómo-funciona) · [Qué funciona hoy](#qué-funciona-hoy) · [Limitaciones](#limitaciones-honestas) · [Ayuda](#ayuda) · [English](README.md)

<img src="docs/assets/demo.gif" width="860" alt="Logos: biblioteca, progreso, línea de tiempo del análisis, señales medidas y resumen">

</div>

## Por qué

- **Los debates pasan demasiado rápido para aprender de ellos.** La evasiva y el hombre de paja se te escapan mientras ocurren. Logos fija cada hallazgo a su segundo, con la cita exacta, para que vuelvas a él.
- **La mayoría de herramientas elige un ganador. Logos no.** Muestra la estructura y la técnica de *los dos* lados con el mismo rigor, y te da el *steelman* (la mejor versión) de cada uno.
- **Tus videos siguen siendo tuyos.** La transcripción, la separación de hablantes y la IA por defecto corren en local. Nada sale de tu equipo salvo que *tú* elijas un proveedor en la nube.

## Qué obtienes

| | Medido (determinista, sin IA) | Interpretado por el modelo (siempre etiquetado) |
|---|---|---|
| **Quién habló** | Tiempo de palabra, % del turno, turnos, monólogo más largo | Tesis y argumentos clave de cada lado |
| **Cómo** | Interrupciones (voces superpuestas >= 0,3 s), palabras por minuto, pausas, latencia de respuesta, muletillas (un *mínimo*) | Evidencia, tácticas, *posibles* falacias (lista cerrada como *hombre de paja*, *falso dilema*, *apelación a la autoridad*; cada una con cita, segundo y confianza de 0 a 1) |
| **¿Respondió?** | | Cada pregunta marcada como *Responde*, *Evade* o *Responde a otra cosa* |
| **Equidad** | Medidor de equidad: balance de tiempo e interrupciones | |
| **Cuerpo** | Energía de movimiento, gestos, asentimientos (MediaPipe, opcional) | Observaciones no verbales *solo* si las respalda una señal medida |
| **Aprendizaje** | | *Steelman* de cada lado, contraargumentos, lecciones con ejercicios |

Sirve para cualquier debate grabado: ciencia, política, filosofía, religión y cosmovisiones. La postura de cada lado siempre es solo una *sugerencia* que tú confirmas; Logos nunca toma partido. Por ahora se probó con debates de cosmovisiones y con un debate terraplanista.

Además: transcripción sincronizada con el video, línea de tiempo con marcadores para saltar entre ellos (`[` `]`), atajos de teclado,
un botón **No estoy de acuerdo** en cada hallazgo y exportación a un mapa de argumentos en [Argdown](https://argdown.org).

**Idiomas.** La interfaz está en inglés por defecto; el español se elige en **Settings → Interface language**.
**Settings → AI output language** define el idioma del análisis: *el de la interfaz*, *el mismo del video*,
*inglés* o *español*. Las citas siempre van textuales, en el idioma en que se dijeron.

<table>
<tr>
<td width="50%"><img src="docs/capturas/04-analisis.png" alt="Vista de análisis: video, transcripción sincronizada, línea de tiempo con marcadores y un posible ad hominem con confianza 0,85"></td>
<td width="50%"><img src="docs/capturas/06-medido.png" alt="Pestaña de medidas: palabras por minuto, muletillas, pausas y latencia de respuesta por hablante"></td>
</tr>
<tr>
<td><sub><b>Cada hallazgo va fijado a un segundo y a una cita.</b> Las posibles falacias muestran su confianza y por qué son solo "posibles".</sub></td>
<td><sub><b>Medido, no adivinado.</b> Ritmo, pausas, muletillas y latencia salen del audio, no del modelo.</sub></td>
</tr>
</table>

<sub>GIF y capturas: interfaz en inglés, análisis hecho en local por `gemma4:12b` sobre 3 minutos de "Modern Day Debate - Aron Ra vs Nathan Thompson flat earth debate (2020)", Modern-Day Debate,
<a href="https://commons.wikimedia.org/wiki/File:Modern_Day_Debate_-_Aron_Ra_vs_Nathan_Thompson_flat_earth_debate_(2020).webm">CC BY 3.0 vía Wikimedia Commons</a>, más un debate sintético con voces de macOS (proveedor <i>Example</i>, sin IA). La salida del modelo se muestra tal cual, con sus errores: sugiere "ateísmo" para el hablante terraplanista, y por eso las posturas siempre son solo sugerencias.</sub>

## Qué funciona hoy

| | Estado |
|---|---|
| macOS en Apple Silicon | **Probado**: todo el flujo (MLX Whisper, pyannote, MediaPipe, Ollama). Una instalación nueva con `./setup.sh` no se volvió a verificar desde la versión en inglés |
| Linux | Sin probar. Debería usar faster-whisper; espera detalles por pulir |
| Windows | No soportado |
| `ollama` (local, por defecto) | **Probado** con `gemma4:12b` |
| `mock` (datos de ejemplo, sin IA) | **Probado** |
| `claude-cli`, `anthropic`, `openai`, `gemini` | Adaptadores escritos y con pruebas unitarias sobre respuestas simuladas; **aún sin verificar con claves reales** |
| Modo video completo, descarga por URL (yt-dlp) | Sin probar |
| Modo entrenamiento | Diseñado, sin construir |

## Inicio rápido

Requisitos: macOS en Apple Silicon (probado), Python 3.12 con [uv](https://docs.astral.sh/uv/), `ffmpeg`, [bun](https://bun.sh) o Node, y [Ollama](https://ollama.com) para la IA local.

```bash
git clone https://github.com/hidech/logos && cd logos
./setup.sh                      # venv, dependencias, frontend, modelos de MediaPipe, Whisper
ollama pull gemma4:12b          # modelo local por defecto (también ve imágenes)
./dev.sh                        # -> http://127.0.0.1:5181
```

### Modelos (un paso extra, una sola vez)

| Modelo | Para qué | Acceso |
|---|---|---|
| `mlx-community/whisper-large-v3-mlx-4bit` (Apple Silicon) / `Systran/faster-whisper-large-v3` (otros) | transcripción | abierto |
| [`pyannote/speaker-diarization-3.1`](https://huggingface.co/pyannote/speaker-diarization-3.1) + [`pyannote/segmentation-3.0`](https://huggingface.co/pyannote/segmentation-3.0) + `pyannote/wespeaker-voxceleb-resnet34-LM` | quién habla cuándo | **restringido** (MIT, gratis) |

1. Abre los dos enlaces de pyannote con tu sesión de Hugging Face iniciada y acepta las condiciones.
2. Crea un token de *lectura* en <https://huggingface.co/settings/tokens> e inicia sesión una vez: `.venv/bin/hf auth login`
   (o sáltate el login y pásalo como `HF_TOKEN=hf_xxx` en el paso siguiente).
3. Descarga: `.venv/bin/python scripts/fetch_models.py`

La primera descarga necesita internet; después Logos corre **totalmente sin conexión** (`HF_HUB_OFFLINE=1` va en cada
proceso, así que nunca descarga nada a escondidas). `./setup.sh` y `./dev.sh` muestran estos pasos si falta pyannote.

`./dev.sh stop` detiene lo que inició `./dev.sh`, **incluida una transcripción o diarización en curso**
(el video queda como "interrumpido" y se retoma desde su caché con *Retry*). Si `./dev.sh` dice que Logos ya está
corriendo, ejecuta antes `./dev.sh stop`. Puertos: `LOGOS_WEB_PORT` (5181), `LOGOS_API_PORT` (8781); solo escucha en `127.0.0.1`.

**Número de hablantes:** por defecto pyannote lo estima (entre 2 y 6). Si lo sabes, indícalo al subir el video
(1-6): fijar el número correcto es más preciso que el automático.

<details>
<summary>Sin la interfaz web (CLI)</summary>

```bash
cd backend
../.venv/bin/python -m logos.cli run ../debate.mp4 --provider mock          # sin IA, datos de ejemplo
../.venv/bin/python -m logos.cli analyze <id> --provider ollama --model gemma4:12b
```
</details>

## Cómo funciona

```mermaid
flowchart LR
  V[Video del debate] --> A[Audio 16 kHz]
  A --> W[Whisper<br/>tiempos por palabra]
  A --> P[pyannote<br/>quién habla cuándo]
  W & P --> T[Turnos + señales medidas<br/>sin IA]
  V --> F[Fotogramas] --> N[Señales no verbales<br/>MediaPipe, opcional]
  T & N --> L[Proveedor de IA<br/>Ollama local por defecto]
  L --> R[Informe JSON validado<br/>línea de tiempo, falacias, steelman]
```

Todo lo que está antes de la IA es **medido** y determinista; solo el último paso lo interpreta un modelo, y la interfaz siempre indica qué es qué.

Cada etapa se guarda en caché en `data/<id>/`; volver a analizar con otro proveedor solo repite la última etapa.
Las etapas pesadas corren en un subproceso que libera la RAM al terminar, y una sola cola procesa un video a la vez (pensado para una Mac de 16 GB).

## Proveedores de IA

Se elige por video. Logos no depende de una IA: cada proveedor implementa la misma interfaz pequeña ([`backend/logos/providers/base.py`](backend/logos/providers/base.py)) y se valida contra el mismo esquema JSON.

| Proveedor | Corre | Ve | Modelo por defecto | Configuración |
|---|---|---|---|---|
| `mock` | local | texto | ninguno (reglas) | Nada. La interfaz marca su salida como **datos de ejemplo**. |
| `ollama` | local | texto + imágenes (modelos con visión) | `gemma4:12b` | [Ollama](https://ollama.com) |
| `claude-cli` | CLI local -> Anthropic | texto + imágenes | `opus` | [Claude Code](https://claude.com/claude-code) con sesión iniciada. **Solo uso personal**: un producto para otros debe usar una clave de API. |
| `anthropic` | nube | texto + imágenes | `claude-opus-5-5` | `ANTHROPIC_API_KEY` |
| `openai` | nube | texto + imágenes + video | `gpt-6.3-astra` | `OPENAI_API_KEY` |
| `gemini` | nube | texto + imágenes + video | `gemini-4-hydrogen` | `GEMINI_API_KEY` |

Las claves van en `.env` o en Settings (se guardan en `settings.local.json` con permiso 600; la API nunca las devuelve completas).
El **estimador de costo** muestra su fórmula y usa los precios de [`prices.yaml`](packages/providers/logos_providers/prices.yaml) (cada uno con fuente y fecha de revisión).
Los precios y nombres de modelos cambian: toma la estimación como aproximada y verifícala con el proveedor.

## Privacidad

Con `mock` u `ollama` nada sale de tu computadora: video, audio, transcripción y análisis quedan en `data/`.
Con un proveedor en la nube, Logos envía la transcripción, las señales medidas y algunos fotogramas (o el video completo en modo "video"); Settings indica qué proveedores envían datos fuera.
`data/`, `.env` y `settings.local.json` están en `.gitignore`.

## Limitaciones honestas

- **Detectar falacias es probabilístico.** Sigue siendo un problema de investigación abierto ([Jin et al., 2022, *Findings of EMNLP*](https://doi.org/10.18653/v1/2022.findings-emnlp.532)). En nuestra prueba sintética, `gemma4:12b` no detectó una apelación a la mayoría plantada a propósito y marcó como "ad hominem" justo la frase en la que un hablante *denunciaba* un ad hominem. Por eso cada hallazgo es una *posible* falacia con su confianza y un botón "No estoy de acuerdo".
- **Lenguaje corporal no es emoción.** Logos mide movimiento, gestos y asentimientos; nunca afirma lo que alguien *siente*. Inferir emociones desde los movimientos de la cara no es confiable ([Barrett et al., 2019, *Psychological Science in the Public Interest*](https://doi.org/10.1177/1529100619832930)).
- **Las citas heredan los errores de transcripción.** Logos vuelve a anclar cada cita y segundo en la transcripción y avisa cuando no la encuentra, pero Whisper también se equivoca.
- **Interrupciones** = voces superpuestas >= 0,3 s; un "ajá" cuenta. Con voces parecidas en un solo micrófono, pyannote puede perder superposiciones.
- **Las muletillas son un mínimo**: Whisper tiende a limpiarlas.
- **Persona en pantalla <-> voz** se asocia con una heurística (la boca que se abre cuando suena esa voz) y se marca como tal; corrígelo en la pestaña **Measured** ("P2 es Hablante 1") y solo se recalcula esa etapa.
- **La prueba de simetría** verifica que el *prompt* no favorezca una postura (intercambia quién defiende qué y compara el prompt). No puede garantizar que el *modelo* no tenga sesgo.
- **Aún sin probar:** proveedores en la nube con claves reales, modo video completo, descarga por URL (yt-dlp), Linux (usa faster-whisper) y el modo entrenamiento (diseñado, sin construir).

## Estructura del repositorio

| Ruta | Qué es |
|---|---|
| `backend/` | App FastAPI, flujo de procesamiento, señales medidas, proveedores `mock` y `ollama`, pruebas |
| `frontend/` | Interfaz con React 19 + Vite + Tailwind v4 |
| `packages/providers/` | Adaptadores de nube + `claude-cli`, estimador de costo, `prices.yaml` |
| `packages/nonverbal/` | Señales de cara / postura / manos con MediaPipe (sin LLM) |
| `design/` | Sistema de diseño: tokens, componentes, mockups, contrastes medidos ([DESIGN-es.md](design/DESIGN-es.md), [COMPONENTS-es.md](design/COMPONENTS-es.md)) |

## Pruebas

```bash
(cd backend && ../.venv/bin/python -m pytest -q)               # señales medidas, proveedores, simetría, Argdown
(cd packages/providers && ../../.venv/bin/python -m pytest -q)  # adaptadores, reparación de esquema, costos, ocultar claves
(cd packages/nonverbal && ../../.venv/bin/python -m pytest -q)  # señales no verbales
.venv/bin/python scripts/make_test_clip.py data/_testclips     # debate sintético con respuesta conocida (voces de macOS)
```

## Hoja de ruta

- [ ] Modo entrenamiento: graba tu propia respuesta a una objeción y compárala con una referencia ([mockup](design/capturas/3-entrenamiento-1440x900.png))
- [ ] Linux + NVIDIA probado de punta a punta
- [ ] Proveedores en la nube verificados con claves reales; modo video completo
- [ ] Búsqueda en toda tu biblioteca de debates

## Ayuda

- **Error o pregunta:** abre un [issue](https://github.com/hidech/logos/issues). Incluye tu sistema, chip, el proveedor y la etapa que falló (la pantalla de progreso la muestra).
- **Idea:** abre un issue describiendo el debate que querías estudiar y qué se le pasó a Logos.

## Contribuir

Los issues y PRs son bienvenidos. Lee primero [CONTRIBUTING.md](CONTRIBUTING.md): tiene las dos reglas que hacen confiable a Logos (lo medido y lo interpretado nunca se mezclan; simetría) y las pruebas que hay que correr.

Si Logos te ayuda a estudiar un debate, una estrella ayuda a que otras personas lo encuentren.

## Agradecimientos

Logos se apoya en trabajo abierto: [Whisper](https://github.com/openai/whisper) y [MLX Whisper](https://github.com/ml-explore/mlx-examples), [pyannote](https://github.com/pyannote/pyannote-audio), [MediaPipe](https://github.com/google-ai-edge/mediapipe), [Ollama](https://ollama.com) y [Argdown](https://argdown.org). Video de la demo: Modern-Day Debate (CC BY 3.0).

## Licencia

[MIT](LICENSE). Las fuentes incluidas (Inter, Newsreader, JetBrains Mono) conservan sus propias licencias OFL (ver `frontend/src/design/fonts/`).
MediaPipe es Apache-2.0; sus modelos `.task` los descarga `packages/nonverbal/scripts/fetch_models.sh` desde los servidores de Google y no se redistribuyen aquí.
Los modelos de voz se descargan de Hugging Face con sus propias licencias (pyannote: MIT).
