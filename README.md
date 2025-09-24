# Caption Microservice (Flask)

Servicio REST para: **Subir MP4 → Transcribir (AssemblyAI) → Quemar SRT (FFmpeg) → Descargar**. UI mínima disponible en GET /.

## Requisitos
- Python 3.11+ (probado en 3.13).
- FFmpeg instalado en el SO (en Windows, configurar ruta absoluta).
- .env:
  - `ASSEMBLYAI_KEY=<tu_token>`
  - `FFMPEG_BIN=<ruta ffmpeg o 'ffmpeg'>` (ej. `"C:\\ffmpeg\\bin\\ffmpeg.exe"`)
- Límite de subida: 20 MB por archivo (el backend devuelve 413 si se excede).

## Endpoints

### Health
`GET /health` → `{ "ok": true }`

### Ping
`GET /api/ping` → `{ "pong": true }`

### Transcribir (sin traducción)
`POST /api/transcribe` (**multipart/form-data**)
- `file`: MP4 (10–20s recomendado)

**200 OK**
{
  "ok": true,
  "input_mp4": "demo.mp4",
  "srt_file": "demo.srt",
  "transcript_id": "..."
}

## Errores comunes
- 400: falta file, extensión no .mp4 o MIME inválido (se exige video/*).
- 413: archivo supera 20 MB.
- 502: transcripción no completada
- 500: error interno

## cURL
curl -X POST "http://127.0.0.1:8080/api/transcribe" -F "file=@demo.mp4"


## Quemar subtítulos (hard subs con FFmpeg)
POST /api/burn
Content-Type: application/json

Body:
{
  "input_mp4": "input_demo.mp4",
  "srt_file":   "input_demo.srt",
  "fontsize":   16,   // opcional, entero 10–48 (default 16)
  "margin_v":   20    // opcional, entero 0–120 (default 20)
}

200 OK
{
  "ok": true,
  "output_mp4": "input_demo_es.mp4"
}

Errores:
- 400: faltan campos, `fontsize/margin_v` no entero o fuera de rango
- 404: archivo no encontrado en workdir/
- 500: error interno al quemar (ffmpeg)

PowerShell
# Con fontsize y margin_v (opcionales)
Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8080/api/burn" `
  -ContentType "application/json" `
  -Body '{"input_mp4":"<tu_archivo>.mp4","srt_file":"<tu_archivo>.srt","fontsize":16,"margin_v":40}'

> **Nota (PowerShell):** Usá comillas **simples** por fuera y **dobles** por dentro para evitar escapes.
> Reemplazá `<tu_archivo>` por los nombres reales que devuelve `/api/transcribe` (`input_mp4` y `srt_file`).


## Descargar archivo
GET /api/download/<filename>
- Permite .mp4 y .srt existentes en workdir/

Ejemplo:
http://127.0.0.1:8080/api/download/demo_cd567501_es.mp4


## Limpiar temporales
POST /api/cleanup (application/json)
Elimina .mp4/.srt antiguos de workdir/.


## Body (opcional)
{ "older_than_min": 60 }   // default 60 (rango 1–1440)

## 200 OK
{ "ok": true, "older_than_min": 60, "deleted": ["..."], "errors": [] }


## Diagnóstico AssemblyAI
GET /api/diagnostics/assemblyai
Chequea DNS + salida HTTPS a api.assemblyai.com
200 cuando DNS/HTTPS OK; campos: dns_ok, resolved_ip, https_ok, http_status, elapsed_ms.


### Diagnóstico FFmpeg
`GET /api/diagnostics/ffmpeg`  
Verifica disponibilidad de FFmpeg y devuelve la versión.

**200 OK (ejemplo)**
{
  "ffmpeg_ok": true,
  "bin": "C:\\ffmpeg\\bin\\ffmpeg.exe",
  "resolved_path": "C:\\ffmpeg\\bin\\ffmpeg.exe",
  "version": "ffmpeg version …",
  "elapsed_ms": 35
}

**503** si no se encuentra `FFMPEG_BIN` en PATH o falla `ffmpeg -version`.

> Nota: podés fijar la ruta con `FFMPEG_BIN` en `.env`


### OpenAPI (contrato)
GET /api/openapi.json  
Devuelve el esquema OpenAPI 3.0 del microservicio (sin secretos).

### API Docs (Swagger UI)
GET /api/docs  
Documentación interactiva basada en /api/openapi.json.
Ejemplo: curl http://127.0.0.1:8080/api/openapi.json


## CORS
Habilitado para /api/* (orígenes *) para facilitar integración desde la Central de IAs.


## Ejecución local

python -m venv venv
# Windows:
.\venv\Scripts\activate
pip install -r requirements.txt
python run.py


## Notas de despliegue
- En contenedor: asegurar que la imagen incluya ffmpeg.
- Persistir workdir/ si necesitan conservar salidas.
- SQLite (app.db) solo como placeholder local; en prod usarán su propia base.

