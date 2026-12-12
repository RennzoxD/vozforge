# ▶️ Cómo ejecutar VozForge desde VS Code (Windows)

Guía paso a paso para arrancar el programa cada vez que abras el proyecto.

---

## 🧠 Antes de empezar: cómo está armado

VozForge tiene **backend** y **frontend**, pero **corren juntos en un solo servidor**:

```
Navegador (frontend: web/index.html, css, js)
        │   http://127.0.0.1:8000
        ▼
Servidor Python FastAPI (backend: carpeta app/)
  ├── sirve la página web (carpeta web/)
  └── sirve la API (/api/...)  →  Edge TTS · Fish Audio · ElevenLabs
```

- El **backend** es lo que tienes que **arrancar** (paso 2).
- El **frontend** no se compila ni se arranca aparte: solo lo **abres en el navegador** (paso 3).
- **No necesitas Node.js, npm ni `npm run dev`.** Si el backend está apagado, la página no carga.

---

## 1️⃣ Abrir el proyecto en VS Code

1. Abre VS Code.
2. `Archivo → Abrir carpeta…` → elige:
   `C:\ProgramacionAPP\CambiarVoz\VOCES_PARA_VIDEOS\vozforge`
   > Abre la carpeta **`vozforge`**, no la de arriba. Si no, VS Code no encuentra `.venv`, `.env` ni `.vscode`.
3. Abre la terminal integrada: **`Ctrl + ñ`** (o `Ver → Terminal`).
   Debe estar ubicada en la carpeta del proyecto, algo así:
   ```
   PS C:\ProgramacionAPP\CambiarVoz\VOCES_PARA_VIDEOS\vozforge>
   ```

> **Solo la primera vez en un PC nuevo** (en este PC ya está hecho): si no existe la carpeta `.venv`, ejecuta
> `scripts\setup.bat`. Crea el entorno virtual, instala las dependencias y crea el `.env`.

---

## 2️⃣ Arrancar el BACKEND (servidor)

Elige **una** de estas formas. Todas hacen lo mismo.

### Opción A — Terminal (recomendada, la más clara)

En la terminal de VS Code (PowerShell):

```powershell
# 1. Activar el entorno virtual (verás "(.venv)" al inicio de la línea)
.venv\Scripts\Activate.ps1

# 2. Arrancar el servidor
python -m app
```

Si todo va bien, verás algo así:

```
  VozForge en http://127.0.0.1:8000   (API: http://127.0.0.1:8000/docs)   Ctrl+C para detener

INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Application startup complete.
```

✅ **Deja esa terminal abierta.** Mientras siga abierta, el servidor está encendido.
Si necesitas otra terminal, abre una nueva con el botón **`+`** del panel de terminal.

> **¿PowerShell no deja activar el entorno?** Si sale *"la ejecución de scripts está deshabilitada"*:
> - Solución rápida (sin activar): `.venv\Scripts\python -m app`
> - Solución permanente (una sola vez): `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y responde `S`.

### Opción B — Atajo de tarea: `Ctrl + Shift + B`

Ejecuta la tarea **"VozForge: iniciar"** (`.vscode/tasks.json`). Abre una terminal con el servidor corriendo.

### Opción C — Con depurador: `F5`

Usa la configuración **"VozForge: servidor (debug)"** (`.vscode/launch.json`). Sirve para poner
*breakpoints* (puntos rojos) en los archivos de `app/` y ver qué pasa por dentro.
Requiere la extensión **Python** de Microsoft (VS Code te la sugiere al abrir el proyecto).
> Con F5 el navegador **no** se abre solo: haz el paso 3 a mano.

### Opción D — Doble clic

Doble clic en **`scripts\run.bat`** desde el Explorador de Windows. Se abre una ventana negra con el servidor.

---

## 3️⃣ Abrir el FRONTEND (la interfaz)

Con el backend encendido:

1. Con la Opción A, B o D, el navegador se abre solo a los ~2 segundos (`OPEN_BROWSER=true` en `.env`).
2. Si no se abre, entra tú a: **<http://127.0.0.1:8000>**

| Dirección | Qué es |
|---|---|
| <http://127.0.0.1:8000> | La aplicación (pestañas Generar, Probar voces, Clonar voz, Historial, Motores) |
| <http://127.0.0.1:8000/docs> | Documentación interactiva de la API (Swagger) |
| <http://127.0.0.1:8000/api/health> | Comprobación rápida: muestra qué motores están activos |

> 💡 Si cambiaste archivos de `web/` (HTML, CSS o JS) y no ves los cambios, pulsa **`Ctrl + F5`** en el navegador para recargar sin caché.

### Comprobar que todo está bien

Abre <http://127.0.0.1:8000/api/health>. Deberías ver algo así:

```json
{"status":"ok","app":"VozForge","version":"1.0.0","providers_available":["edge","fish","elevenlabs"]}
```

O revisa la pestaña **Motores** de la app: cada motor dice si está *activo* y, si no, por qué.

---

## 4️⃣ Detener el programa

- En la terminal donde corre el servidor, pulsa **`Ctrl + C`**.
- Si lo abriste con F5, pulsa el cuadrado rojo ⏹ (o `Shift + F5`).
- Cerrar el navegador **no** apaga el servidor. Cerrar la terminal o VS Code **sí** lo apaga.

---

## 🔁 Cuándo hay que REINICIAR el servidor

Detén (`Ctrl + C`) y vuelve a ejecutar `python -m app` cuando:

| Cambiaste… | ¿Reiniciar? |
|---|---|
| El archivo **`.env`** (claves API, puerto, etc.) | ✅ **Sí, siempre** |
| Archivos de **`app/`** (Python) | ✅ Sí. En Windows la recarga automática a veces no aplica los cambios |
| Archivos de **`web/`** (HTML, CSS o JS) | ❌ No. Basta con `Ctrl + F5` en el navegador |
| Permisos de una clave en la web de Fish o ElevenLabs (misma clave) | ❌ No |

---

## 🧪 Comandos útiles (con el entorno activado)

```powershell
python -m pytest -v                 # correr los tests (o la tarea "VozForge: tests")
python -m ruff check app tests      # revisar el estilo del código
python -m ruff format app tests     # formatear el código
pip install -r requirements-dev.txt # reinstalar dependencias si algo falta
```

---

## 🩺 Problemas frecuentes

| Problema | Solución |
|---|---|
| `No module named 'fastapi'` (u otro módulo) | No activaste el entorno. Ejecuta `.venv\Scripts\Activate.ps1`, o usa `.venv\Scripts\python -m app`. |
| `python` no se reconoce | Usa `py -3.11 -m app`, o mejor `.venv\Scripts\python -m app`. |
| **Puerto 8000 ocupado** (`address already in use` / `Errno 10048`) | Ya hay otro VozForge abierto. Ciérralo, o busca y mata el proceso con:<br>`Get-NetTCPConnection -LocalPort 8000 \| Select-Object OwningProcess`<br>`Stop-Process -Id <número>`<br>O cambia `PORT=8001` en `.env`. |
| La página dice *"No se pudo conectar con el servidor"* | El backend está apagado: vuelve al paso 2. |
| Un motor aparece *inactivo* | Mira el motivo en la pestaña **Motores**. Casi siempre falta la clave en `.env` (y luego hay que reiniciar). |
| Fish Audio: error **503** "service is drained" | Es una caída temporal de Fish. Espera unos minutos y reintenta. |
| ElevenLabs: *"Unusual activity… Free Tier access has been disabled"* | Es un bloqueo de tu cuenta por parte de ElevenLabs (VPN, proxy o varias cuentas gratis), no un fallo del programa. Apaga la VPN y escribe a su soporte, o pasa a un plan de pago. Mientras tanto, en **Probar voces** puedes escuchar sus **muestras oficiales** gratis. |
| No suena el audio en "Probar voces" | Haz clic dentro de la página antes de reproducir (el navegador bloquea el audio automático) y revisa que la pestaña no esté silenciada. |

---

## ⚡ Resumen ultrarrápido (para el día a día)

```powershell
# 1. Abrir la carpeta vozforge en VS Code y la terminal con Ctrl + ñ
.venv\Scripts\Activate.ps1      # 2. activar el entorno
python -m app                   # 3. backend encendido (no cierres esta terminal)
# 4. frontend: se abre solo, o entra a http://127.0.0.1:8000
# 5. para apagar: Ctrl + C en la terminal
```
