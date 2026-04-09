# notesToObsidian

Convierte automáticamente tus notas de voz del iPhone en entradas de diario en tu vault de Obsidian.

**Cómo funciona:**
1. Grabas una nota de voz en el iPhone con la app nativa
2. Compartirlo a una carpeta específica
3. `launchd` en tu Mac detecta el archivo nuevo y ejecuta el script
4. El script transcribe el audio con Whisper 
5. La transcripción se envía a Claude, que escribe una entrada de diario en español — primera persona, párrafos corridos, no una transcripción literal
6. La entrada se guarda como `YYYY-MM-DD.md` en tu vault de Obsidian
7. El audio se mueve a `/procesados/` para no reprocesarlo

---

## Requisitos

- macOS con iCloud Drive activo
- Python 3.9+
- [uv](https://docs.astral.sh/uv/) (gestor de paquetes de Python)
- [Homebrew](https://brew.sh)
- API key de Anthropic

---

## Instalación

### 1. Instalar uv y ffmpeg

```bash
# uv — gestor moderno de paquetes Python
curl -LsSf https://astral.sh/uv/install.sh | sh

# ffmpeg — necesario para que faster-whisper decodifique el audio
brew install ffmpeg
```

### 2. Clonar el repo e instalar dependencias

```bash
git clone https://github.com/TU_USUARIO/notesToObsidian.git
cd notesToObsidian

uv sync
```

`uv sync` lee el `pyproject.toml`, crea un entorno virtual e instala todo automáticamente.

### 3. Configurar las variables de entorno

```bash
cp .env.example .env
```

Edita `.env` con tus rutas reales y tu API key

### 4. Configurar el system prompt

Edita `system_prompt.txt` a tu gusto. Estas son las instrucciones que recibe Claude para escribir tus entradas de diario.

### 5. Probar el script manualmente

Una vez que haya un `.m4a` en `AudiosParaProcesar`, ejecuta:

```bash
uv run voice_to_obsidian.py
```

Verifica que el `.md` aparece en Obsidian antes de activar el daemon.

---

## Configurar launchd

`launchd` es el sistema de macOS para ejecutar tareas en segundo plano. Usamos `WatchPaths` para disparar el script automáticamente cada vez que llega un archivo nuevo a `AudiosParaProcesar` — sin polling, sin cron jobs.

### 1. Encuentra la ruta de uv

`launchd` no hereda el `PATH` de tu shell, así que necesita la ruta absoluta de `uv`:

```bash
which uv
```

Ubicaciones comunes:
- `~/.local/bin/uv` — instalado con el script oficial
- `/opt/homebrew/bin/uv` — instalado con Homebrew

### 2. Editar el archivo .plist

Abre `com.usuario.voicetoobsidian.plist` y reemplaza **todas** las ocurrencias de `TU_USUARIO` con tu nombre de usuario real:

```bash
whoami
```

Actualiza también la ruta de `uv` si la tuya es diferente a `~/.local/bin/uv`.

Los valores que debes cambiar:

| Clave | Qué poner |
|---|---|
| `ProgramArguments` | Ruta absoluta a `uv` y luego al script |
| `WorkingDirectory` | Ruta absoluta a la carpeta del proyecto |
| `WatchPaths` | Ruta absoluta a la carpeta `AudiosParaProcesar` en iCloud Drive |
| `StandardOutPath` / `StandardErrorPath` | Donde launchd escribe stdout/stderr |

Ejemplo con usuario `maria`:

```xml
<key>ProgramArguments</key>
<array>
    <string>/Users/maria/.local/bin/uv</string>
    <string>run</string>
    <string>/Users/maria/CodeProjects/notesToObsidian/voice_to_obsidian.py</string>
</array>

<key>WorkingDirectory</key>
<string>/Users/maria/CodeProjects/notesToObsidian</string>

<key>WatchPaths</key>
<array>
    <string>/Users/maria/Library/Mobile Documents/com~apple~CloudDocs/AudiosParaProcesar</string>
</array>

<key>StandardOutPath</key>
<string>/Users/maria/Library/Logs/voicetoobsidian.log</string>
<key>StandardErrorPath</key>
<string>/Users/maria/Library/Logs/voicetoobsidian_error.log</string>
```

> **Importante:** Nunca uses `~` en los `.plist`. launchd requiere rutas absolutas completas.

### 3. Instalar y activar el daemon

```bash
cp com.usuario.voicetoobsidian.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist
```

### 4. Verificar que está activo

```bash
launchctl list | grep voicetoobsidian
```

Si aparece en la lista, el daemon está registrado. La primera columna es el PID si está corriendo, o `-` si está en espera (que es el estado normal — solo se activa cuando llega un archivo).

### Comandos de launchd

```bash
# Desactivar
launchctl unload ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist

# Reactivar
launchctl load ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist

# Forzar ejecución manual sin poner un audio (para probar)
launchctl start com.usuario.voicetoobsidian

# Ver la salida de launchd en tiempo real
tail -f ~/Library/Logs/voicetoobsidian.log
tail -f ~/Library/Logs/voicetoobsidian_error.log

# Ver el log interno del script (qué archivos procesó)
tail -f ~/CodeProjects/notesToObsidian/procesados.log
```

### Si modificas el .plist después de haberlo cargado

Cualquier cambio al `.plist` requiere descargarlo y recargarlo:

```bash
launchctl unload ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist
launchctl load ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist
```