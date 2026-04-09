import os
import sys
import time
import logging
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
import anthropic
from faster_whisper import WhisperModel

SCRIPT_DIR = Path(__file__).parent
load_dotenv(SCRIPT_DIR / ".env")

AUDIO_SOURCE   = Path(os.environ["AUDIO_SOURCE"])
OBSIDIAN_DEST  = Path(os.environ["OBSIDIAN_DEST"])
PROCESSED_DIR  = AUDIO_SOURCE / "procesados"
LOG_FILE       = SCRIPT_DIR / "procesados.log"
WHISPER_MODEL  = os.getenv("WHISPER_MODEL", "base")
API_KEY        = os.environ["ANTHROPIC_API_KEY"]

PROMPT_FILE = SCRIPT_DIR / "system_prompt.txt"
if not PROMPT_FILE.exists():
    print(f"ERROR: Falta {PROMPT_FILE}. Copia system_prompt.example.txt y edítalo.")
    sys.exit(1)
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8").strip()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)


def wait_for_stable_file(path: Path, wait_seconds: int = 5) -> bool:
    """Espera a que iCloud termine de descargar el archivo antes de procesarlo."""
    size_before = path.stat().st_size
    time.sleep(wait_seconds)
    size_after = path.stat().st_size
    return size_before == size_after


def transcribe(audio_path: Path) -> str:
    log.info(f"Transcribiendo: {audio_path.name}")
    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(audio_path), language="es")
    text = " ".join(seg.text.strip() for seg in segments)
    log.info(f"Transcripción lista — idioma detectado: {info.language}, duración: {info.duration:.1f}s")
    return text


def generate_diary_entry(transcription: str, date_str: str) -> dict:
    """Devuelve un dict con 'titulo' y 'contenido'."""
    log.info("Enviando transcripción a Claude...")
    client = anthropic.Anthropic(api_key=API_KEY)
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Fecha: {date_str}\n\nTranscripción:\n{transcription}",
            }
        ],
    )
    raw = response.content[0].text.strip()
    lines = raw.split("\n", 1)
    titulo = lines[0].strip()
    contenido = lines[1].strip() if len(lines) > 1 else ""
    return {"titulo": titulo, "contenido": contenido}


def save_markdown(entry: dict, date_str: str) -> Path:
    OBSIDIAN_DEST.mkdir(parents=True, exist_ok=True)
    file_path = OBSIDIAN_DEST / f"{date_str}.md"
    titulo = entry.get("titulo", "")
    contenido = entry.get("contenido", "")

    if file_path.exists():
        existing = file_path.read_text(encoding="utf-8")
        file_path.write_text(existing + f"\n\n---\n\n{contenido}\n", encoding="utf-8")
        log.info(f"Entrada añadida a entrada existente: {file_path.name}")
    else:
        frontmatter = (
            f"---\n"
            f"fecha: {date_str}\n"
            f"titulo: {titulo}\n"
            f"tags:\n"
            f"  - diario\n"
            f"  - voz\n"
            f"---\n\n"
        )
        file_path.write_text(frontmatter + contenido + "\n", encoding="utf-8")
        log.info(f"Nueva entrada creada: {file_path.name}")

    return file_path


def move_to_processed(audio_path: Path) -> Path:
    PROCESSED_DIR.mkdir(exist_ok=True)
    dest = PROCESSED_DIR / audio_path.name
    if dest.exists():
        stem = audio_path.stem
        suffix = audio_path.suffix
        timestamp = datetime.now().strftime("%H%M%S")
        dest = PROCESSED_DIR / f"{stem}_{timestamp}{suffix}"
    audio_path.rename(dest)
    return dest


def process_file(audio_path: Path):
    log.info(f"=== Procesando: {audio_path.name} ===")

    if not wait_for_stable_file(audio_path):
        log.warning(f"El archivo sigue cambiando (¿aún sincronizando?). Se omite: {audio_path.name}")
        return

    try:
        transcription = transcribe(audio_path)
    except OSError as e:
        if e.errno == 11:
            log.warning(f"iCloud aún no terminó de descargar el archivo. Esperando 15s para reintentar...")
            time.sleep(15)
            try:
                transcription = transcribe(audio_path)
            except OSError:
                log.warning(f"Archivo no disponible todavía. Se procesará en la próxima ejecución: {audio_path.name}")
                return
        else:
            raise

    if not transcription.strip():
        log.warning(f"Transcripción vacía para {audio_path.name}. Se omite.")
        return

    date_str = datetime.now().strftime("%d-%m-%y")
    diary_entry = generate_diary_entry(transcription, date_str)
    md_path = save_markdown(diary_entry, date_str)
    processed_path = move_to_processed(audio_path)

    log.info(f"Nota guardada: {md_path}")
    log.info(f"Audio movido a: {processed_path}")


def main():
    audio_files = [f for f in AUDIO_SOURCE.glob("*.m4a") if f.is_file()]

    if not audio_files:
        log.info("No se encontraron archivos .m4a nuevos.")
        return

    log.info(f"Archivos encontrados: {len(audio_files)}")
    for audio_file in audio_files:
        try:
            process_file(audio_file)
        except Exception as e:
            log.error(f"Error al procesar {audio_file.name}: {e}", exc_info=True)


if __name__ == "__main__":
    main()
