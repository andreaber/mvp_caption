import os
import time
import requests
from pathlib import Path
import urllib3

# Deshabilitar warnings SSL para desarrollo
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ASSEMBLY_BASE = "https://api.assemblyai.com/v2"
CHUNK_SIZE = 5 * 1024 * 1024  # 5 MB

def _get_key() -> str:
    key = os.getenv("ASSEMBLYAI_KEY")
    if not key:
        raise RuntimeError("Falta ASSEMBLYAI_KEY en .env")
    return key

def _get_session():
    """Crea una sesión con configuración SSL para desarrollo"""
    session = requests.Session()
    
    # Para desarrollo: deshabilitar verificación SSL si hay problemas
    if os.getenv("DISABLE_SSL_VERIFY", "false").lower() == "true":
        session.verify = False
        print("⚠️  ADVERTENCIA: Verificación SSL deshabilitada para desarrollo")
    
    return session

def _headers_json():
    return {
        "authorization": _get_key(),
        "content-type": "application/json",
    }

def _headers_upload():
    return {
        "authorization": _get_key(),
    }

def upload_local_file(file_path: str) -> str:
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"No existe el archivo: {file_path}")

    def _read_chunks():
        with p.open("rb") as f:
            while True:
                data = f.read(CHUNK_SIZE)
                if not data:
                    break
                yield data

    session = _get_session()
    r = session.post(f"{ASSEMBLY_BASE}/upload", headers=_headers_upload(), data=_read_chunks())
    r.raise_for_status()
    return r.json()["upload_url"]

def create_transcript(audio_url: str, language_code: str = "es") -> str:
    payload = {
        "audio_url": audio_url,
        "language_code": language_code,
    }
    session = _get_session()
    r = session.post(f"{ASSEMBLY_BASE}/transcript", headers=_headers_json(), json=payload)
    r.raise_for_status()
    return r.json()["id"]

def wait_for_completion(transcript_id: str, timeout_s: int = 300, poll_s: int = 3) -> dict:
    url = f"{ASSEMBLY_BASE}/transcript/{transcript_id}"
    start = time.time()
    session = _get_session()
    
    while True:
        r = session.get(url, headers=_headers_upload())
        r.raise_for_status()
        data = r.json()
        status = data.get("status")
        if status in ("completed", "error"):
            return data
        if time.time() - start > timeout_s:
            return {"status": "timeout", "id": transcript_id}
        time.sleep(poll_s)

def download_srt(transcript_id: str, out_path: str) -> str:
    url = f"{ASSEMBLY_BASE}/transcript/{transcript_id}/srt"
    session = _get_session()
    r = session.get(url, headers=_headers_upload())
    r.raise_for_status()
    Path(out_path).write_text(r.text, encoding="utf-8")
    return out_path