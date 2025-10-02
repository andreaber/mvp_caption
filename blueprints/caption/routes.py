from flask import Blueprint, request, jsonify, current_app, send_from_directory
from pathlib import Path
import uuid
import time

# TEMPORALMENTE usando mock para testing
from services.assembly_ai_mock import (
    upload_local_file,
    create_transcript,
    wait_for_completion,
    download_srt,
)

bp = Blueprint("caption", __name__)
WORKDIR = Path("workdir")

@bp.get("/ping")
def ping():
    return {"pong": True}

@bp.post("/transcribe")
def transcribe_endpoint():
    if "file" not in request.files:
        return jsonify({"error": "Falta 'file' (multipart/form-data)"}), 400

    f = request.files["file"]
    current_app.logger.info(f"[transcribe] recv file={f.filename}")

    if not (f.mimetype and f.mimetype.startswith("video/")):
        return jsonify({"error": "MIME inválido. Se espera video/*"}), 400

    if not f.filename.lower().endswith(".mp4"):
        return jsonify({"error": "Solo se acepta .mp4 en esta fase"}), 400

    WORKDIR.mkdir(exist_ok=True)
    uid = uuid.uuid4().hex[:8]
    in_name = f"{Path(f.filename).stem}_{uid}.mp4"
    in_path = WORKDIR / in_name
    f.save(in_path)
    current_app.logger.info(f"[transcribe] saved={in_name}")

    try:
        upload_url = upload_local_file(str(in_path))
        tid = create_transcript(upload_url, language_code="es")
        result = wait_for_completion(tid, timeout_s=300, poll_s=3)

        if result.get("status") != "completed":
            current_app.logger.warning(
                f"[transcribe] not-completed tid={tid} status={result.get('status')}"
            )
            return jsonify({"error": "Transcripción no completada", "detail": result}), 502

        srt_name = f"{Path(in_name).stem}.srt"
        srt_path = WORKDIR / srt_name
        download_srt(tid, str(srt_path))

        current_app.logger.info(f"[transcribe] ok tid={tid} srt={srt_name}")

        return jsonify({
            "ok": True,
            "input_mp4": in_name,
            "srt_file": srt_name,
            "transcript_id": tid
        })
    except Exception as e:
        current_app.logger.exception(f"[transcribe] error for {in_name}")
        return jsonify({"error": "Fallo en transcripción", "detail": str(e)}), 500

@bp.post("/burn")
def burn_endpoint():
    data = request.get_json(silent=True) or {}
    input_mp4 = data.get("input_mp4")
    srt_file = data.get("srt_file")
    fontsize = data.get("fontsize", 16)
    margin_v = data.get("margin_v", 20)   # ← nuevo

    current_app.logger.info(f"[burn] in={input_mp4} srt={srt_file} fontsize={fontsize} margin_v={margin_v}")

    if not input_mp4 or not srt_file:
        return jsonify({"error": "Faltan campos: input_mp4 y srt_file"}), 400

    if Path(input_mp4).name != input_mp4 or Path(srt_file).name != srt_file:
        return jsonify({"error": "Nombres de archivo inválidos"}), 400

    # Validaciones
    try:
        fontsize = int(fontsize)
    except Exception:
        return jsonify({"error": "fontsize debe ser entero"}), 400
    if not (10 <= fontsize <= 48):
        return jsonify({"error": "fontsize fuera de rango (10–48)"}), 400

    try:
        margin_v = int(margin_v)
    except Exception:
        return jsonify({"error": "margin_v debe ser entero"}), 400
    if not (0 <= margin_v <= 120):
        return jsonify({"error": "margin_v fuera de rango (0–120)"}), 400

    in_path = WORKDIR / input_mp4
    srt_path = WORKDIR / srt_file
    if not in_path.exists() or not srt_path.exists():
        return jsonify({"error": "Archivo no encontrado"}), 404

    try:
        from services.burn import burn_subtitles
        out_path = burn_subtitles(str(in_path), str(srt_path), fontsize=fontsize, margin_v=margin_v)
        current_app.logger.info(f"[burn] ok out={Path(out_path).name}")
        return jsonify({"ok": True, "output_mp4": Path(out_path).name})
    except Exception as e:
        current_app.logger.exception(f"[burn] error for in={input_mp4}")
        return jsonify({"error": "Fallo en quemado", "detail": str(e)}), 500

@bp.get("/download/<path:filename>")
def download_endpoint(filename):
    name = Path(filename).name          # normaliza primero
    current_app.logger.info(f"[download] {name}")

    if name != filename:
        return jsonify({"error": "Nombre de archivo inválido"}), 400
    if Path(name).suffix.lower() not in {".mp4", ".srt"}:
        return jsonify({"error": "Extensión no permitida"}), 400

    try:
        return send_from_directory(WORKDIR, name, as_attachment=True)
    except FileNotFoundError:
        return jsonify({"error": "No encontrado"}), 404

@bp.post("/cleanup")
def cleanup_endpoint():
    """Elimina .mp4/.srt de workdir más antiguos que older_than_min (por defecto 60)."""
    data = request.get_json(silent=True) or {}
    older = data.get("older_than_min", 60)

    try:
        older = int(older)
    except Exception:
        return jsonify({"error": "older_than_min debe ser entero"}), 400
    if older < 1 or older > 1440:
        return jsonify({"error": "older_than_min fuera de rango (1–1440)"}), 400

    cutoff = time.time() - older * 60
    deleted, errors = [], []

    for p in WORKDIR.glob("*"):
        if p.suffix.lower() not in {".mp4", ".srt"}:
            continue
        try:
            if p.stat().st_mtime < cutoff:
                p.unlink()
                deleted.append(p.name)
        except Exception as e:
            errors.append({"file": p.name, "error": str(e)})

    current_app.logger.info(f"[cleanup] older>{older}min deleted={len(deleted)} errors={len(errors)}")
    return jsonify({"ok": True, "older_than_min": older, "deleted": deleted, "errors": errors})

# endpoint de diagnóstico para AssemblyAI (sirve cuando haya problemas de red/DNS)
@bp.get("/diagnostics/assemblyai")
def diagnostics_assemblyai():
    """Chequea DNS y salida HTTPS hacia api.assemblyai.com."""
    import socket, time, requests

    host = "api.assemblyai.com"
    started = time.time()

    # DNS
    ip, dns_error = None, None
    try:
        ip = socket.gethostbyname(host)
        dns_ok = True
    except Exception as e:
        dns_ok = False
        dns_error = str(e)

    # HTTPS (si DNS resolvió). GET a /v2/upload deberá dar 401/405, y eso ya prueba conectividad
    http_status, https_error, https_ok = None, None, False
    if dns_ok:
        try:
            r = requests.get("https://api.assemblyai.com/v2/upload", timeout=6)
            http_status = r.status_code  # 401/405 esperado
            https_ok = True
        except Exception as e:
            https_error = str(e)

    payload = {
        "dns_ok": dns_ok,
        "resolved_ip": ip,
        "dns_error": dns_error,
        "https_ok": https_ok,
        "http_status": http_status,
        "https_error": https_error,
        "elapsed_ms": int((time.time() - started) * 1000),
    }
    return jsonify(payload), (200 if dns_ok and https_ok else 503)

# diagnóstico de FFmpeg para detectar rápido si está instalado y qué versión hay
@bp.get("/diagnostics/ffmpeg")
def diagnostics_ffmpeg():
    """Verifica disponibilidad de FFmpeg y devuelve la versión."""
    import os, shutil, subprocess, time
    from flask import jsonify

    started = time.time()
    bin_name = os.getenv("FFMPEG_BIN", "ffmpeg")
    resolved = shutil.which(bin_name)

    if not resolved:
        return jsonify({
            "ffmpeg_ok": False,
            "bin": bin_name,
            "resolved_path": None,
            "error": f"No se encontró '{bin_name}' en PATH"
        }), 503

    try:
        p = subprocess.run(
            [bin_name, "-version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=5
        )
        version_line = (p.stdout or "").splitlines()[0] if p.stdout else ""
        return jsonify({
            "ffmpeg_ok": p.returncode == 0,
            "bin": bin_name,
            "resolved_path": resolved,
            "version": version_line,
            "elapsed_ms": int((time.time() - started) * 1000)
        }), (200 if p.returncode == 0 else 503)
    except Exception as e:
        return jsonify({
            "ffmpeg_ok": False,
            "bin": bin_name,
            "resolved_path": resolved,
            "error": str(e)
        }), 503


# /api/openapi.json — Esquema OpenAPI 3.0 estático del microservicio.
# Contrato para integración (Swagger/clients). No incluye claves ni datos sensibles.
# Recordatorio: actualizar info.version al publicar un nuevo tag.
@bp.get("/openapi.json")
def openapi_json():
    """Esquema OpenAPI 3.0 del microservicio (contrato para integrar)."""
    from flask import jsonify
    spec = {
        "openapi": "3.0.0",
        "info": {"title": "Caption Microservice", "version": "v0.1.0"},
        "paths": {
            "/api/ping": {
                "get": {
                    "summary": "Ping",
                    "responses": {
                        "200": {
                            "description": "OK",
                            "content": {"application/json": {"schema": {
                                "type": "object",
                                "properties": {"pong": {"type": "boolean"}}
                            }}}
                        }
                    }
                }
            },
            "/api/transcribe": {
                "post": {
                    "summary": "Transcribir MP4 (AssemblyAI) → SRT",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "multipart/form-data": {
                                "schema": {
                                    "type": "object",
                                    "properties": {"file": {"type": "string", "format": "binary"}},
                                    "required": ["file"]
                                }
                            }
                        }
                    },
                    "responses": {
                        "200": {"description": "SRT generado", "content": {"application/json": {"schema": {
                            "type": "object",
                            "properties": {
                                "ok": {"type": "boolean"},
                                "input_mp4": {"type": "string"},
                                "srt_file": {"type": "string"},
                                "transcript_id": {"type": "string"}
                            }
                        }}}},
                        "400": {"description": "Solicitud inválida / MIME inválido"},
                        "413": {"description": "Archivo > 20 MB"},
                        "502": {"description": "Transcripción no completada"},
                        "500": {"description": "Error interno"}
                    }
                }
            },
            "/api/burn": {
                "post": {
                    "summary": "Quemar SRT en MP4 (FFmpeg)",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "input_mp4": {"type": "string"},
                                        "srt_file": {"type": "string"},
                                        "fontsize": {"type": "integer", "minimum": 10, "maximum": 48, "default": 16},
                                        "margin_v": {"type": "integer", "minimum": 0, "maximum": 120, "default": 20}
                                    },
                                    "required": ["input_mp4", "srt_file"]
                                }
                            }
                        }
                    },
                    "responses": {
                        "200": {"description": "MP4 quemado listo", "content": {"application/json": {"schema": {
                            "type": "object",
                            "properties": {"ok": {"type": "boolean"}, "output_mp4": {"type": "string"}}
                        }}}},
                        "400": {"description": "Validación fallida"},
                        "404": {"description": "Archivos no encontrados"},
                        "500": {"description": "Error ffmpeg"}
                    }
                }
            },
            "/api/download/{filename}": {
                "get": {
                    "summary": "Descargar .mp4 o .srt desde workdir/",
                    "parameters": [
                        {"name": "filename", "in": "path", "required": True, "schema": {"type": "string"}}
                    ],
                    "responses": {
                        "200": {"description": "Archivo"},
                        "400": {"description": "Nombre/Ext inválida"},
                        "404": {"description": "No encontrado"}
                    }
                }
            },
            "/api/cleanup": {
                "post": {
                    "summary": "Eliminar temporales antiguos de workdir/",
                    "requestBody": {
                        "content": {
                            "application/json": {"schema": {
                                "type": "object",
                                "properties": {"older_than_min": {"type": "integer", "default": 60, "minimum": 1, "maximum": 1440}}
                            }}
                        }
                    },
                    "responses": {"200": {"description": "OK"}, "400": {"description": "Parámetro inválido"}}
                }
            },
            "/api/diagnostics/assemblyai": {
                "get": {
                    "summary": "Diagnóstico DNS/HTTPS a AssemblyAI",
                    "responses": {"200": {"description": "OK"}, "503": {"description": "Fallo de red/DNS"}}
                }
            },
            "/api/diagnostics/ffmpeg": {
                "get": {
                    "summary": "Diagnóstico de FFmpeg",
                    "responses": {"200": {"description": "OK"}, "503": {"description": "FFmpeg no disponible"}}
                }
            }
        }
    }
    return jsonify(spec)


# /api/docs — Swagger UI embebido.
# Carga el esquema desde /api/openapi.json y renderiza la documentación interactiva.
# Usa assets por CDN (sin dependencias locales). No expone secretos.
# Útil para pruebas manuales e integración con la Central de IAs.
@bp.get("/docs")
def docs():
    """Swagger UI simple que consume /api/openapi.json."""
    from flask import Response
    html = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>Caption · API Docs</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
  <style>body{margin:0} .swagger-ui .topbar{display:none}</style>
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    window.onload = () => {
      SwaggerUIBundle({
        url: "/api/openapi.json",
        dom_id: "#swagger-ui",
        deepLinking: true,
        defaultModelsExpandDepth: -1,
        docExpansion: "none",
        layout: "BaseLayout",
      });
    };
  </script>
</body>
</html>"""
    return Response(html, mimetype="text/html")
