import os
import time
import requests
from pathlib import Path
import urllib3

# Deshabilitar warnings SSL para desarrollo
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ASSEMBLY_BASE = "https://api.assemblyai.com/v2"
CHUNK_SIZE = 5 * 1024 * 1024  # 5 MB

def _get_key():
    key = os.getenv("ASSEMBLYAI_KEY")
    if not key:
        raise RuntimeError("Falta ASSEMBLYAI_KEY en .env")
    return key

def _headers_json():
    return {
        "authorization": _get_key(),
        "content-type": "application/json",
    }

def _headers_upload():
    return {
        "authorization": _get_key(),
    }

def upload_local_file(file_path):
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

    # Usar verify=False para desarrollo
    r = requests.post(f"{ASSEMBLY_BASE}/upload", headers=_headers_upload(), data=_read_chunks(), verify=False)
    r.raise_for_status()
    return r.json()["upload_url"]

def create_transcript(audio_url, language_code="es"):
    payload = {
        "audio_url": audio_url,
        "language_code": language_code,
    }
    r = requests.post(f"{ASSEMBLY_BASE}/transcript", headers=_headers_json(), json=payload, verify=False)
    r.raise_for_status()
    return r.json()["id"]

def wait_for_completion(transcript_id, timeout_s=300, poll_s=3):
    url = f"{ASSEMBLY_BASE}/transcript/{transcript_id}"
    start = time.time()
    while True:
        r = requests.get(url, headers=_headers_upload(), verify=False)
        r.raise_for_status()
        data = r.json()
        status = data.get("status")
        if status in ("completed", "error"):
            return data
        if time.time() - start > timeout_s:
            return {"status": "timeout", "id": transcript_id}
        time.sleep(poll_s)

def download_srt(transcript_id, out_path):
    url = f"{ASSEMBLY_BASE}/transcript/{transcript_id}/srt"
    r = requests.get(url, headers=_headers_upload(), verify=False)
    r.raise_for_status()
    Path(out_path).write_text(r.text, encoding="utf-8")
    return out_path
