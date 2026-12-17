# Wallpapers — Catálogo & Pipeline Automatizado

Repositorio central de fondos para los icon packs de **Edzon DM** (100% retrocompatible con dashboards **Blueprint / Frames** en Google Play y con soporte nativo para **Parallax**, **Depth 2 capas** y **Live Wallpapers** en **VectraDashboard**).

---

## Estructura del repositorio

```text
Wallpapers/
├── Nombre.jpg                    # Wallpaper completo (modo Estático, Parallax 1 capa y apps en Play Store)
├── Preview/
│   └── Nombre.webp               # Miniatura optimizada (600px WebP, generada automáticamente)
├── Depth/                        # Opcional: pares de 2 capas para efecto Depth 3D real
│   ├── Nombre_bg.jpg             # Capa de fondo limpia (JPEG q92, chroma 4:4:4)
│   └── Nombre_fg.webp            # Capa frontal recortada con transparencia (WebP RGBA q90)
├── Live/                         # Opcional: videos en bucle para modo Live Wallpaper
│   └── Nombre.mp4                # Video H.264 sin audio, +faststart y bucle continuo
├── Walls.json                    # Índice generado automáticamente por GitHub Actions
└── .github/
    ├── scripts/sync_wallpapers.py
    └── workflows/sync-wallpapers.yml
```

---

## Flujos de trabajo (solo sube archivos y haz `push`)

Al hacer `push` a `main`, **GitHub Actions** ejecuta `.github/scripts/sync_wallpapers.py`, procesa los archivos nuevos, actualiza `Walls.json` y hace commit automático (`[skip ci]`).

### 1. Wallpaper normal (Estático + Parallax 1 capa)
1. Sube `Mi_Fondo.jpg` (o `.png`/`.webp`) a la **raíz** del repositorio.
2. Haz `push`.
   - Se limpian espacios en el nombre (`Mi Fondo.jpg` → `Mi_Fondo.jpg`).
   - Se genera `Preview/Mi_Fondo.webp` y se añade al inicio de `Walls.json`.

### 2. Wallpaper con **Depth en 2 capas**
1. Suelta las 2 capas en `Depth/` usando el mismo nombre base:
   - **Fondo limpio:** `Mi_Fondo_1.jpeg` (o `Mi_Fondo_bg.jpg`)
   - **Primer plano transparente:** `Mi_Fondo_2.png` (o `Mi_Fondo_fg.webp`)
2. Haz `push`.
   - Si `Mi_Fondo.jpg` **ya existe** en la raíz, se conserva intacto sin recomprimir.
   - Si **no existe** en la raíz, el script lo compone automáticamente desde los originales sin comprimir (`JPEG q95`, chroma `4:4:4` `subsampling=0`) y genera su `Preview/Mi_Fondo.webp`.
   - Convierte las capas a `Depth/Mi_Fondo_bg.jpg` y `Depth/Mi_Fondo_fg.webp`, elimina los originales pesados e inyecta `backgroundUrl` y `foregroundUrl` en `Walls.json`.

### 3. **Live Wallpaper** (video en bucle)
El archivo en `Live/` debe tener el mismo nombre base que su wallpaper raíz (`Mi_Fondo.jpg`):

- **Video recién salido de Google Flow (necesita bucle continuo):**
  - Súbelo como **`Live/Mi_Fondo_raw.mp4`** (o `.mov`/`.webm`).
  - El script genera un bucle continuo *boomerang* sin duplicar los fotogramas de vuelta (`trim=start_frame=1:end_frame=N-1`), elimina el audio (`-an`), aplica `+faststart`, guarda **`Live/Mi_Fondo.mp4`**, borra el `_raw` y agrega `liveUrl` en `Walls.json`.
- **Video que ya viene en bucle listo:**
  - Súbelo directamente como **`Live/Mi_Fondo.mp4`** (sin `_raw`).
  - El script **nunca** vuelve a generar bucle; solo elimina la pista de audio sin recomprimir (`-c:v copy -an -movflags +faststart`) si existiera y agrega `liveUrl` en `Walls.json`.

---

## Formato de `Walls.json` y retrocompatibilidad

```json
{
    "name": "",
    "author": "",
    "url": "https://raw.githubusercontent.com/EdzonDiaz/Wallpapers/main/Eclipse_Deer.jpg",
    "thumbnail": "https://raw.githubusercontent.com/EdzonDiaz/Wallpapers/main/Preview/Eclipse_Deer.webp",
    "backgroundUrl": "https://raw.githubusercontent.com/EdzonDiaz/Wallpapers/main/Depth/Eclipse_Deer_bg.jpg",
    "foregroundUrl": "https://raw.githubusercontent.com/EdzonDiaz/Wallpapers/main/Depth/Eclipse_Deer_fg.webp",
    "liveUrl": "https://raw.githubusercontent.com/EdzonDiaz/Wallpapers/main/Live/Eclipse_Deer.mp4",
    "downloadable": true
}
```

- **Apps anteriores en Google Play (Blueprint / Frames):** leen `url`, `thumbnail` y `downloadable` e ignoran los campos opcionales (`backgroundUrl`, `foregroundUrl`, `liveUrl`). No se rompe nada.
- **VectraDashboard:**
  - Usa `url` para modo **Estático** y **Parallax 1 capa**.
  - Si existen `backgroundUrl` + `foregroundUrl`, el botón **Parallax** sube automáticamente a **Depth 3D en 2 capas**.
  - Si existe `liveUrl`, muestra además el botón **Live** con vista previa de video y *auto-fit* AMOLED (0% zoom en fondos negros `#000000`).

---

## Prompts recomendados para Google Flow (`Memoria`)

En **Google Flow** → *Configuración de agentes* → **Memoria**, guarda estas dos reglas reutilizables (video: `Omni 1.2 Flash`, `9:16`, *Generar videos sin sonido* activado):

### Memoria 1 — `Live Wallpapers AMOLED (Loop)`
```text
Cuando te suba un wallpaper para animarlo como Live Wallpaper:
- Usa siempre la imagen adjunta como fotograma inicial (Start Frame) Y como fotograma final (End Frame) para bucle infinito continuo.
- Formato vertical 9:16, duración 8 segundos, sin audio ni efectos de sonido.
- Cámara 100% fija en trípode (cero zoom, cero paneo, cero vibración).
- Preserva al 100% el estilo artístico, nitidez, simetría, colores y fondo negro puro #000000 del original sin redibujar ni deformar.
- Anima únicamente movimientos sutiles, lentos e hipnóticos (brillo/luz respirando en su lugar, parpadeo lento, pelaje/cintas/energía ondulando suavemente en onda continua).
- Nunca agregues chispas, partículas flotantes, humo extra ni aros/ondas expandiéndose a menos que yo lo pida explícitamente.
```

### Memoria 2 — `Depth 2 Capas (Nano Banana)`
```text
Cuando te pida separar un wallpaper en 2 capas para efecto Depth/Parallax:
- Genera 2 imágenes independientes 100% alineadas píxel a píxel con el mismo encuadre, proporción, escala y colores (sin zoom, sin recortar y sin mover al sujeto).
- Imagen 1 (Fondo limpio): elimina por completo al sujeto principal y reconstruye el fondo detrás de forma natural e invisible.
- Imagen 2 (Primer plano): conserva únicamente al sujeto principal en su posición y tamaño exactos, con bordes limpios sin halos, sobre fondo 100% transparente (PNG alfa = 0).
```

---

## Ejecución local manual (opcional)

Si prefieres ejecutar el script en tu Mac antes de hacer `push`:

```bash
python3 .github/scripts/sync_wallpapers.py
# Regenerar todas las miniaturas en Preview/:
python3 .github/scripts/sync_wallpapers.py --force-previews
```

Requisitos locales: Python 3 + `pillow` (para `Preview/` y `Depth/`) y `ffmpeg`/`ffprobe` (para `Live/`). En GitHub Actions todo se instala y ejecuta automáticamente.
