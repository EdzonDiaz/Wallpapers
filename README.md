# Wallpapers

Catálogo central y pipeline automatizado de fondos para los icon packs de **Edzon DM**.
Compatible con apps en Google Play (**Blueprint / Frames**) y con soporte nativo para **Parallax**, **Depth 2 capas** y **Live Wallpapers** en **VectraDashboard**.

---

## Regla de oro

| Qué subir | Dónde ponerlo | Qué hace GitHub Actions al hacer `push` |
| :--- | :--- | :--- |
| **Wallpaper normal** (Estático + Parallax 1 capa) | Raíz (`/Nombre.jpg`) | Limpia espacios, genera `Preview/Nombre.webp` y actualiza `Walls.json`. |
| **Depth 3D** (2 capas) | `Depth/Nombre_1.jpeg` + `Depth/Nombre_2.png` | Compone `/Nombre.jpg` si falta (q95 4:4:4), optimiza `_bg.jpg` + `_fg.webp` y enlaza en `Walls.json`. |
| **Live Wallpaper** (video) | `Live/Nombre.mp4` | Se sube con el loop ya listo; el script **no lo modifica**, solo lo enlaza en `Walls.json`. |
| **Variante claro/oscuro** | `Variants/Nombre_Variant.jpg` | No la modifica ni la lista como fondo propio; la enlaza como `variantUrl` en la entrada de `/Nombre.jpg`. |

> **Importante:** el nombre base (`Nombre`) debe coincidir exactamente entre la raíz, `Depth/`, `Live/` y `Variants/` (por ejemplo: `Eclipse_Deer.jpg`, `Depth/Eclipse_Deer_1.jpeg`, `Depth/Eclipse_Deer_2.png`, `Live/Eclipse_Deer.mp4`).

---

## Cómo agregar cada tipo de wallpaper

### 1. Wallpaper estático *(incluye Parallax de 1 capa automático)*
1. Coloca la imagen en la **raíz** del repositorio (`Mi_Fondo.jpg`, `.png` o `.webp`).
2. Haz `commit` y `push` a `main`.

### 2. Wallpaper **Depth** *(2 capas con profundidad 3D real)*
1. Coloca las dos capas dentro de `Depth/`:
   - **Capa de fondo limpia:** `Mi_Fondo_1.jpeg` *(o `Mi_Fondo_bg.jpg`)*
   - **Capa frontal transparente:** `Mi_Fondo_2.png` *(o `Mi_Fondo_fg.webp`)*
2. Haz `commit` y `push` a `main`.
   - Si ya existe `/Mi_Fondo.jpg` en la raíz, **se conserva intacto** sin recomprimir.
   - Si no existe, se compone automáticamente desde los originales en alta calidad (`JPEG q95`, chroma `4:4:4`).

#### Usar las 2 capas solo en **Depth** *(y no en Parallax)*
Si las capas de un fondo no combinan bien al moverse en Parallax, agrega `"parallaxLayers": false` a su entrada en `Walls.json`:

```json
"foregroundUrl": "https://raw.githubusercontent.com/EdzonDiaz/Wallpapers/main/Depth/Mi_Fondo_fg.webp",
"downloadable": true,
"parallaxLayers": false
```

- **Depth** sigue usando las 2 capas, con el reloj entre ellas.
- **Parallax** mueve la imagen completa (`/Mi_Fondo.jpg`) como una sola pieza.
- Si no pones el campo, las 2 capas se usan en los dos modos, como siempre.
- Primero sube las capas y espera a que GitHub Actions cree la entrada; después agrega el campo. El script lo **conserva** en cada `push`.
- Las versiones de VectraDashboard que no conocen el campo lo ignoran.

### 3. **Live Wallpaper** *(video vertical en bucle)*
1. Asegúrate de tener su imagen estática en la raíz (`/Mi_Fondo.jpg`).
2. Prepara el loop final **antes de subirlo** (con IA o a mano), revísalo y colócalo en `Live/Mi_Fondo.mp4` *(también acepta `.mov` o `.webm`)*.
3. Haz `commit` y `push` a `main`.
   - El script **nunca convierte, recodifica, renombra ni borra** los videos: solo añade `liveUrl` en `Walls.json`. Lo que subes es exactamente lo que se publica.

### 4. **Variante claro/oscuro** *(otra versión del mismo wallpaper)*
1. El wallpaper principal va en la raíz (`/Mi_Fondo.jpg`).
2. Coloca su otra versión (por ejemplo, la de día) en `Variants/Mi_Fondo_Variant.jpg` (mismo nombre + `_Variant`).
3. Haz `commit` y `push` a `main`.
   - La variante **no aparece como fondo propio** en Blueprint/Frames; solo se añade `variantUrl` a la entrada principal.
   - En VectraDashboard, el botón claro/oscuro cambia entre las dos versiones en modo Estático (Live y Depth usan siempre la versión principal).

---

## Qué NO debes tocar manualmente

- **`Preview/`** — Todas las miniaturas (`.webp`, 600 px) se generan y limpian automáticamente; las huérfanas se eliminan solas.
- **`Walls.json`** — Se regenera en cada `push` conservando el orden y los metadatos personalizados (`name`, `author`, `collections`, `downloadable`, `parallaxLayers`). Esos campos sí puedes editarlos a mano.
- **Archivos ya convertidos en `Depth/` (`*_bg.jpg`, `*_fg.webp`) y `Live/` (`*.mp4`)** — Para actualizar un fondo, simplemente reemplázalo con los nuevos archivos y haz `push`.
- **`.github/`** — Contiene el script de sincronización (`scripts/sync_wallpapers.py`) y el workflow (`workflows/sync-wallpapers.yml`).

---

## Retrocompatibilidad con Google Play

`Walls.json` mantiene siempre las claves estándar (`name`, `author`, `url`, `thumbnail`, `downloadable`) y añade campos opcionales solo cuando existen capas o video:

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

- **Icon packs anteriores (Blueprint / Frames):** usan `url` y `thumbnail` e ignoran los campos opcionales sin errores.
- **VectraDashboard:** activa automáticamente **Depth 2 capas** si existen `backgroundUrl`/`foregroundUrl` (solo en el modo Depth si `parallaxLayers` es `false`), **Live** si existe `liveUrl`, y **Parallax 1 capa** en todos los demás.

---

## Prompts de producción (Google Flow)

Configuración recomendada en Flow: modelo **`Omni 1.2 Flash`**, relación **`9:16`** y **`Generar videos sin sonido`** activado.

<details>
<summary><strong>Memoria 1 — Live Wallpapers AMOLED (Loop)</strong></summary>

```text
Cuando te suba un wallpaper para animarlo como Live Wallpaper:
- Usa siempre la imagen adjunta como fotograma inicial (Start Frame) Y como fotograma final (End Frame) para bucle infinito continuo.
- Formato vertical 9:16, duración 8 segundos, sin audio ni efectos de sonido.
- Cámara 100% fija en trípode (cero zoom, cero paneo, cero vibración).
- Preserva al 100% el estilo artístico, nitidez, simetría, colores y fondo negro puro #000000 del original sin redibujar ni deformar.
- Anima únicamente movimientos sutiles, lentos e hipnóticos (brillo/luz respirando en su lugar, parpadeo lento, pelaje/cintas/energía ondulando suavemente en onda continua).
- Nunca agregues chispas, partículas flotantes, humo extra ni aros/ondas expandiéndose a menos que yo lo pida explícitamente.
```

</details>

<details>
<summary><strong>Memoria 2 — Depth 2 Capas (Nano Banana)</strong></summary>

```text
Cuando te pida separar un wallpaper en 2 capas para efecto Depth/Parallax:
- Genera 2 imágenes independientes 100% alineadas píxel a píxel con el mismo encuadre, proporción, escala y colores (sin zoom, sin recortar y sin mover al sujeto).
- Imagen 1 (Fondo limpio): elimina por completo al sujeto principal y reconstruye el fondo detrás de forma natural e invisible.
- Imagen 2 (Primer plano): conserva únicamente al sujeto principal en su posición y tamaño exactos, con bordes limpios sin halos, sobre fondo 100% transparente (PNG alfa = 0).
```

</details>

---

## Ejecución local *(opcional)*

No es necesaria si usas GitHub Actions, pero puedes correr el sincronizador localmente (requiere Python 3, `pillow` y `ffmpeg`/`ffprobe`):

```bash
python3 .github/scripts/sync_wallpapers.py
python3 .github/scripts/sync_wallpapers.py --force-previews  # Regenera todas las miniaturas
```
