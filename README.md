# Wallpapers

Catálogo central y pipeline automatizado de fondos para los icon packs de **Edzon Diaz**.
Con soporte nativo para **Parallax**, **Depth (2 capas)** y **Live Wallpapers** en **VectraDashboard**.

---

## Regla de oro

| Qué subir | Dónde ponerlo | Qué hace GitHub Actions al hacer `push` |
| :--- | :--- | :--- |
| **Wallpaper normal** | Raíz (`/Nombre.jpg`) | Limpia espacios, genera `Preview/Nombre.webp` y actualiza `Walls.json`. |
| **Depth** (2 capas) | `Depth/Nombre_bg.jpeg` + `Depth/Nombre_fg.png` | Compone `/Nombre.jpg` si falta y enlaza en `Walls.json`. |
| **Live** (video) | `Live/Nombre.mp4` | Se sube con el loop ya listo; el script **no lo modifica**, solo lo enlaza en `Walls.json`. |
| **Variante** | `Variants/Nombre_Variant.jpg` | No la modifica ni la lista como fondo propio; la enlaza como `variantUrl` en la entrada de `/Nombre.jpg`. |

> **Importante:** el nombre base (`Nombre`) debe coincidir exactamente entre la raíz, `Depth/`, `Live/` y `Variants/`.

---

## Cómo agregar cada tipo de wallpaper

### 1. Wallpaper estático
1. Coloca la imagen en la **raíz** del repositorio (`Mi_Fondo.jpg`, `.png` o `.webp`).
2. Haz `commit` y `push` a `main`.

### 2. Wallpaper **Depth** *(2 capas con profundidad real)*
1. Coloca las dos capas dentro de `Depth/`:
   - **Capa de fondo limpia:** `Mi_Fondo_bg.jpeg`
   - **Capa frontal transparente:** `Mi_Fondo_fg.png`
2. Haz `commit` y `push` a `main`.
   - Si ya existe `/Mi_Fondo.jpg` en la raíz, **se conserva intacto** sin recomprimir.
   - Si no existe, se compone automáticamente desde los originales en alta calidad

#### Usar las 2 capas solo en **Depth** *(y no en Parallax)*
Si las capas de un fondo no combinan bien al moverse en Parallax, agrega `"parallaxLayers": false` a su entrada en `Walls.json`:

```json
"parallaxLayers": false
```

- **Depth** sigue usando las 2 capas, con el reloj entre ellas.
- **Parallax** mueve la imagen completa (`/Mi_Fondo.jpg`) como una sola pieza.
- Si no pones el campo, las 2 capas se usan en los dos modos, como siempre.
- Primero sube las capas y espera a que GitHub Actions cree la entrada; después agrega el campo. El script lo **conserva** en cada `push`.

#### Estilo por defecto del reloj en **Depth** *(cómo abre la primera vez)*
El campo opcional `depthDefault` de una entrada de `Walls.json` es el estilo con el que VectraDashboard abre Depth en ese fondo hasta que el usuario lo edite. Sin él, abre con el estilo genérico.

1. Sube el fondo y espera a que GitHub Actions cree su entrada.
2. Deja el fondo en Depth como quieres que se vea.
3. Pídele a Claude el prompt de abajo: saca el estilo de tu teléfono y lo pone en la entrada.
4. Revisa el cambio y haz `push`. No hace falta publicar una versión nueva de la app.

<details>
<summary><strong>Estilo Depth por defecto (Claude)</strong></summary>

```text
Actualiza el JSON con la configuración del fondo "NOMBRE":
- Saca de mi teléfono el estilo Depth guardado de ese fondo con una compilación temporal y quita después todo el código de depuración.
- Pégalo como `depthDefault` en su entrada de /Users/edson/Downloads/GitHub/Wallpapers/Walls.json, sin tocar nada más.
- No hagas commit ni push.
```

</details>

### 3. **Live Wallpaper** *(video vertical en bucle)*
1. Asegúrate de tener su imagen estática en la raíz (`/Mi_Fondo.jpg`).
2. Prepara el loop final **antes de subirlo**, revísalo y colócalo en `Live/Mi_Fondo.mp4` *(también acepta `.mov` o `.webm`)*.
3. Haz `commit` y `push` a `main`.
   - El script **nunca convierte, recodifica, renombra ni borra** los videos: solo añade `liveUrl` en `Walls.json`. Lo que subes es exactamente lo que se publica.

### 4. **Variante** *(otra versión del mismo wallpaper)*
1. El wallpaper principal va en la raíz (`/Mi_Fondo.jpg`).
2. Coloca su otra versión en `Variants/Mi_Fondo_Variant.jpg` (mismo nombre + `_Variant`).
3. Haz `commit` y `push` a `main`.
   - La variante no aparece como fondo propio: solo se añade `variantUrl` a la entrada principal.

---

## Qué NO debes tocar manualmente

- **`Preview/`** — Todas las miniaturas (`.webp`, 600 px) se generan y limpian automáticamente; las huérfanas se eliminan solas.
- **`Walls.json`** — Se regenera en cada `push` conservando el orden y los metadatos personalizados (`name`, `author`, `collections`, `downloadable`, `parallaxLayers`, `depthDefault`). Esos campos sí puedes editarlos a mano.
- **Archivos ya convertidos en `Depth/` (`*_bg.jpg`, `*_fg.webp`) y `Live/` (`*.mp4`)** — Para actualizar un fondo, simplemente reemplázalo con los nuevos archivos y haz `push`.
- **`.github/`** — Contiene el script de sincronización (`scripts/sync_wallpapers.py`) y el workflow (`workflows/sync-wallpapers.yml`).

---

## Prompts

<details>
<summary><strong>Live Wallpapers (Google Flow)</strong></summary>

Configuración: relación **`9:16`**, modelo **`Omni 1.2 Flash`**, **`720p - 8s`**

```text
- Usa siempre la imagen adjunta como fotograma inicial (Start Frame) Y como fotograma final (End Frame) para bucle infinito continuo.
- Formato vertical 9:16, duración 8 segundos, sin audio ni efectos de sonido.
- Cámara 100% fija en trípode (cero zoom, cero paneo, cero vibración).
- Preserva al 100% el estilo artístico, nitidez, simetría y colores del original sin redibujar ni deformar.
- Anima únicamente movimientos sutiles, lentos e hipnóticos (brillo/luz respirando en su lugar, parpadeo lento, pelaje/cintas/energía ondulando suavemente en onda continua).
- Nunca agregues chispas, partículas flotantes, humo extra ni aros/ondas expandiéndose a menos que yo lo pida explícitamente.
```

</details>

<details>
<summary><strong>Depth 2 Capas (Nano Banana)</strong></summary>

```text
- Genera 2 imágenes independientes 100% alineadas píxel a píxel con el mismo encuadre, proporción, escala y colores (sin zoom, sin recortar y sin mover al sujeto).
- Imagen 1 (Fondo limpio): elimina por completo al sujeto principal y reconstruye el fondo detrás de forma natural e invisible.
- Imagen 2 (Primer plano): conserva únicamente al sujeto principal en su posición y tamaño exactos, con bordes limpios, sobre fondo 100% transparente (PNG).
```

</details>
