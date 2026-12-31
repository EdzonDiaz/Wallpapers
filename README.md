# Wallpapers

Catálogo de Wallpapers para los icon packs de **Edzon Diaz**.
Con soporte nativo para **Parallax**, **Depth (2 capas)** y **Live Wallpapers**.

---

## Regla de oro

| Qué subir | Dónde ponerlo | Qué hace GitHub Actions al hacer `push` |
| :--- | :--- | :--- |
| **Wallpaper normal** | Raíz (`/Nombre.jpg`) | Limpia espacios, genera `Preview/Nombre.webp` y actualiza `Walls.json`. |
| **Depth** (2 capas) | `Depth/Nombre_bg.jpeg` + `Depth/Nombre_fg.png` | Compone `/Nombre.jpg` si falta y enlaza en `Walls.json`. |
| **Live** (video) | `Live/Nombre.mp4` | Se sube con el loop ya listo. Si tiene audio, se lo quita sin recomprimir; la imagen no cambia. Lo enlaza en `Walls.json`. |
| **Variante** | `Variants/Nombre_Variant.jpg` | No la modifica ni la lista como fondo propio; la enlaza como `variantUrl` en la entrada de `/Nombre.jpg`. |

> **Importante:** el nombre base (`Nombre`) debe coincidir exactamente entre la raíz, `Depth/`, `Live/` y `Variants/`.

> El nombre que se ve en la app se rellena solo desde el archivo (`F8_Crimson` → *F8 Crimson*)
---

## **Agregar un wallpaper y sus modos**

*Todo tiene que estar basado en el Wallpaper principal, sus modos (Variante/Depth/Parallax/Live) son opcionales.*

### 1. Wallpaper Principal (Estático)
- Coloca el wallpaper en la **raíz** del repositorio (`.jpg`, `.png`, `.webp`)

### 2. Wallpaper Variante *(otra versión del mismo wallpaper)*
- Coloca su variante dentro de `Variants/` (mismo nombre + `_Variant`)
- Al hacer `commit` y `push` se agregará automáticamente en `Walls.json` como `"variantUrl"`

### 3. Wallpaper **Depth** *(2 capas)*
* Coloca las dos capas del wallpaper dentro de `Depth/`:
   - Capa 1: Fondo completo y limpio (mismo nombre + `_bg`)
   - Capa 2: Objeto frontal transparente (mismo nombre + `_fg`)
* Al hacer `commit` y `push` se agregará automáticamente en `Walls.json` como `"backgroundUrl"` y `"foregroundUrl"`

- Si las 2 capas se descuadran al separarse *(por ejemplo, un coche sobre su carretera)*, agrega a su entrada en `Walls.json` esto. Con **Movimiento** solo se moverá el reloj, y las capas se quedarán quietas:

```json
"movingLayers": false
```


#### Agregar una configuración personalizada del reloj en **Depth**
Agrega el campo `"depthDefault"` y sus propiedades en `Walls.json`

1. Sube el wallpaper (`commit` y `push`), espera a que termine la Action de GitHub y haz `pull`.
2. En la app, abre el wallpaper, entra en **Depth** y ajusta el reloj a tu gusto.
3. Mantén pulsado el botón **Depth** hasta que salga *Estilo del reloj copiado*.
4. Pega lo copiado dentro de la entrada de ese wallpaper en `Walls.json`, con una coma entre ese campo y el anterior. Si ya tenía un `"depthDefault"`, reemplázalo. Guarda y haz `commit` y `push`:

```json
"depthDefault": {
  "style": "Stacked",
  "font": "Cyber",
  "scale": 1.2943,
  "centerX": 0.6743,
  "centerY": 0.3376,
  "color": "DuoTonesInverted"
}
```

El color va en una sola propiedad, `"color"`:

| Valor | Color del reloj |
|---|---|
| Sin `"color"` | Automático |
| `"AutoLit"` | Automático con la luz del fondo |
| `"DuoDominant"` | Dúo: los dos colores principales del fondo |
| `"DuoNeutral"` | Dúo: blanco (negro en fondos claros) y el color principal |
| `"DuoSides"` | Dúo: el color de la izquierda y el de la derecha |
| `"DuoTones"` | Dúo: dos tonos del mismo color |
| `"#2DBCC9"` | Ese color fijo |

Para invertir un Dúo, añade `Inverted` al final: `"DuoTonesInverted"`.

### 4. **Live Wallpaper** *(video vertical en bucle)*
- Coloca su video `.mp4` o `.mov` dentro de `Live/` (mismo nombre del principal)
- Al hacer `commit` y `push` se agregará automáticamente en `Walls.json` como `"liveUrl"`

---

## Reemplazar los archivos de un wallpaper

- Usa **el mismo nombre** y borra el archivo anterior en el mismo `push`. La extensión puede cambiar (`.jpg` → `.jpeg`).
- Conserva su lugar y su configuración en `Walls.json`, y su miniatura se vuelve a generar.
- Si cambias el nombre, para el catálogo es un wallpaper nuevo: sube arriba y empieza sin configuración.
- El enlace de lo reemplazado en `Walls.json` cambia solo (lleva la versión en lugar de `main`), así la app muestra la imagen nueva al recargar. Si reemplazas la imagen principal, en la app sale como "Nuevo" y su reloj vuelve al del catálogo.

---

## Si pegas un archivo en la carpeta equivocada

La Action lo ordena por su nombre en cada `push`. Después haz `pull`, porque el cambio se hace en GitHub.

| Archivo | A dónde va |
| :--- | :--- |
| `Nombre_bg` / `Nombre_fg` | `Depth/` |
| `Nombre_Variant` | `Variants/` |
| Videos | `Live/` |
| Imagen sin sufijo dentro de `Live/` | Raíz |

- **Nunca reemplaza un archivo.** Si el destino ya está ocupado, deja los dos y avisa.
- **Si no está segura, no lo mueve y avisa.** También avisa si las capas están intercambiadas, si `_fg` no es transparente, si los tamaños no coinciden, si el nombre es casi igual al de otro fondo o si el formato no se usa.
- **Action en rojo** = lo correcto ya se publicó, pero queda algo por resolver. Abre la ejecución y mira *Por resolver a mano*.

---

## Antes de subir un fondo negro

Una imagen pegada sobre negro puede dejar un recuadro casi negro que apenas se ve en el ordenador, pero sí en una pantalla AMOLED. Para buscarlo, desde esta carpeta (necesita `ffmpeg`):

```bash
python3 .github/scripts/revisar_negro.py
```

Solo revisa, no cambia nada. Para llevar ese recuadro a negro puro sin tocar la figura, indica los archivos (`.jpg` o `.png`):

```bash
python3 .github/scripts/revisar_negro.py --corregir Nombre.jpg Depth/Nombre_bg.jpg
```

En los videos de `Live/` solo avisa: mira el primer fotograma y no los modifica.

---

## Qué NO debes tocar manualmente

- **`Preview/`** — Se genera sola, en webp ligero. La app la usa en la lista y al abrir el fondo; la imagen original solo se descarga al aplicarlo.
- **`Walls.json`** — Se regenera en cada `push` conservando el orden y los metadatos personalizados (`name`, `author`, `collections`, `downloadable`, `movingLayers`, `depthDefault`). Esos campos sí puedes editarlos a mano.
- **`.github/`** — Contiene el script de sincronización (`scripts/sync_wallpapers.py`), el revisor de negros (`scripts/revisar_negro.py`) y el workflow (`workflows/sync-wallpapers.yml`).

---

## Prompts

<details>
<summary><strong>Live Wallpapers (Google Flow)</strong></summary>

Configuración: relación **`9:16`**, el modelo **Omni Flash** más reciente, **`720p - 8s`**. Sirve para cualquier fondo: se pega tal cual, con la imagen adjunta. El formato y la duración se eligen en los controles de Flow. El video sale con audio; la automatización lo quita sola al subirlo. Si además pesa mucho, se comprime antes:

```bash
ffmpeg -i original.mp4 -an -c:v libx264 -preset slow -crf 22 -pix_fmt yuv420p -movflags +faststart Nombre.mp4
```

```text
- Usa siempre la imagen adjunta como fotograma inicial (Start Frame) Y como fotograma final (End Frame) para bucle infinito continuo, sin saltos.
- Cámara 100% fija en trípode (cero zoom, cero paneo, cero vibración).
- Preserva al 100% el estilo artístico, nitidez, composición, encuadre y colores del original sin redibujar ni deformar. Las zonas negras siguen en negro puro.
- Mira qué hay en la imagen y anima solo lo que se movería de forma natural, con movimientos sutiles, lentos e hipnóticos:
  - Personas o personajes: un parpadeo lento, respiración apenas visible, cabello y ropa con brisa suave. Misma pose, mirada y expresión; boca cerrada.
  - Animales y criaturas: respiración, parpadeo, pelaje o plumas ondulando suavemente.
  - Vehículos y objetos: permanecen quietos; solo se mueven reflejos y luces sobre su superficie.
  - Paisajes: agua, nubes, niebla o vegetación que ya estén en la imagen, fluyendo despacio.
  - Arte abstracto o minimalista: luz y brillo que respiran en su lugar, energía o formas ondulando en onda continua.
- Lo que no esté en la lista y no se movería en la realidad, se queda quieto.
- No agregues elementos nuevos: nada de chispas, partículas, humo ni aros u ondas expandiéndose que no estén ya en la imagen.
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