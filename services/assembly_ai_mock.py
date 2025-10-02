"""
Mock service para AssemblyAI - Solo para testing cuando hay problemas de conectividad
"""
import os
import time
import uuid
from pathlib import Path

def upload_local_file(file_path):
    """Mock de upload_local_file - simula subida exitosa"""
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"No existe el archivo: {file_path}")
    
    # Simular URL de upload
    mock_upload_url = f"https://mock-assemblyai.com/upload/{uuid.uuid4().hex}"
    print(f"[MOCK] Upload simulado: {file_path} -> {mock_upload_url}")
    return mock_upload_url

def create_transcript(audio_url, language_code="es"):
    """Mock de create_transcript - simula creación de transcripción"""
    transcript_id = f"mock_{uuid.uuid4().hex[:8]}"
    print(f"[MOCK] Transcript creado: {transcript_id} (language: {language_code})")
    return transcript_id

def wait_for_completion(transcript_id, timeout_s=300, poll_s=3):
    """Mock de wait_for_completion - simula transcripción completada"""
    print(f"[MOCK] Simulando transcripción en progreso para {transcript_id}...")
    
    # Simular un poco de tiempo de procesamiento
    time.sleep(2)
    
    print(f"[MOCK] Transcripción completada: {transcript_id}")
    return {
        "status": "completed",
        "id": transcript_id,
        "text": "Hola, este es un texto de transcripción simulado para probar el MVP. Este video contiene audio en español que ha sido transcrito correctamente.",
        "confidence": 0.95,
        "audio_duration": 30.5
    }

def download_srt(transcript_id, out_path):
    """Mock de download_srt - crea un archivo SRT simulado"""
    mock_srt_content = """1
00:00:00,000 --> 00:00:05,000
Hola, este es un texto de transcripción simulado

2
00:00:05,000 --> 00:00:10,000
para probar el MVP de caption.

3
00:00:10,000 --> 00:00:15,000
Este video contiene audio en español

4
00:00:15,000 --> 00:00:20,000
que ha sido transcrito correctamente.

5
00:00:20,000 --> 00:00:25,000
El sistema está funcionando perfectamente.
"""
    
    Path(out_path).write_text(mock_srt_content, encoding="utf-8")
    print(f"[MOCK] SRT simulado creado: {out_path}")
    return out_path