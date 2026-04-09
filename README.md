# notesToObsidian

Automatically converts iPhone voice memos into diary entries in your Obsidian vault.

**How it works:**
1. You record a voice memo on your iPhone using the native app
2. Share it to a specific folder
3. `launchd` on your Mac detects the new file and runs the script
4. The script transcribes the audio locally using Whisper
5. The transcription is sent to Claude, which writes a diary entry in Spanish — first person, natural paragraphs, not a literal transcript
6. The entry is saved as `YYYY-MM-DD.md` in your Obsidian vault
7. The audio file is moved to `/procesados/` so it isn't processed again

---

## Requirements

- macOS with iCloud Drive enabled
- Python 3.9+
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- [Homebrew](https://brew.sh)
- Anthropic API key

---

## Setup

### 1. Install uv and ffmpeg

```bash
# uv — modern Python package manager
curl -LsSf https://astral.sh/uv/install.sh | sh

# ffmpeg — required by faster-whisper to decode audio
brew install ffmpeg
```

### 2. Clone the repo and install dependencies

```bash
git clone https://github.com/YOUR_USERNAME/notesToObsidian.git
cd notesToObsidian

uv sync
```

`uv sync` reads `pyproject.toml`, creates a virtual environment, and installs everything automatically.

### 3. Set up environment variables

```bash
cp .env.example .env
```

Edit `.env` with your actual paths and API key.

### 4. Set up the system prompt

Edit `system_prompt.txt` to your liking. This is the instruction Claude receives when writing your diary entries.

### 5. Test the script manually

Once a `.m4a` is in `AudiosParaProcesar`, run:

```bash
uv run voice_to_obsidian.py
```

Verify the `.md` file appears in Obsidian before activating the daemon.

---

## Setting up launchd

`launchd` is macOS's built-in daemon manager. We use `WatchPaths` to trigger the script automatically whenever a new file arrives in `AudiosParaProcesar` — no polling, no cron jobs.

### 1. Find your uv path

`launchd` doesn't inherit your shell's `PATH`, so you need the absolute path to `uv`:

```bash
which uv
```

Common locations:
- `~/.local/bin/uv` — installed via the official install script
- `/opt/homebrew/bin/uv` — installed via Homebrew

### 2. Edit the .plist file

Copy the example and fill in your paths:

```bash
cp com.usuario.voicetoobsidian.plist.example com.usuario.voicetoobsidian.plist
```

The values to update:

| Key | What to set |
|---|---|
| `ProgramArguments` | Absolute path to `uv`, then to the script |
| `WorkingDirectory` | Absolute path to the project folder |
| `WatchPaths` | Absolute path to the `AudiosParaProcesar` iCloud Drive folder |
| `StandardOutPath` / `StandardErrorPath` | Where launchd writes stdout/stderr |

Example with username `maria`:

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

> **Important:** Never use `~` in `.plist` files. launchd requires full absolute paths.

### 3. Install and start the daemon

```bash
cp com.usuario.voicetoobsidian.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist
```

### 4. Verify it's running

```bash
launchctl list | grep voicetoobsidian
```

If it shows up, the daemon is registered. The first column is the PID if actively running, or `-` if idle (the normal state — it wakes up only when a file arrives).

### launchd cheatsheet

```bash
# Disable
launchctl unload ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist

# Re-enable
launchctl load ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist

# Trigger manually without dropping a file (for testing)
launchctl start com.usuario.voicetoobsidian

# Watch launchd's output in real time
tail -f ~/Library/Logs/voicetoobsidian.log
tail -f ~/Library/Logs/voicetoobsidian_error.log

# Watch the script's own processing log
tail -f ~/CodeProjects/notesToObsidian/procesados.log
```

### After editing the .plist

Any change requires unloading and reloading:

```bash
launchctl unload ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist
launchctl load ~/Library/LaunchAgents/com.usuario.voicetoobsidian.plist
```
