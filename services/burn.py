import os
import subprocess
from pathlib import Path

def burn_subtitles(
    input_mp4: str,
    srt_file: str,
    output_mp4: str | None = None,
    fontsize: int = 16,
    margin_v: int = 20,   # ← NUEVO
) -> str:
    """
    Quema subtítulos SRT en un MP4 (hard subs) con FFmpeg.

    Args:
        input_mp4 (str): Ruta del MP4 de entrada.
        srt_file (str): Ruta del SRT a incrustar.
        output_mp4 (str, opcional): Nombre/salida. Si es None → "<input>_es.mp4".
        fontsize (int, opcional): Tamaño de fuente (10–48). Default 16.
        margin_v (int, opcional): Margen inferior en px (0–120). Default 20.

    Returns:
        str: Ruta absoluta del MP4 generado.
    """
    ffmpeg_bin = os.getenv("FFMPEG_BIN", "ffmpeg")
    in_path = Path(input_mp4)
    srt_path = Path(srt_file)

    if not in_path.exists():
        raise FileNotFoundError(f"No existe el MP4: {in_path}")
    if not srt_path.exists():
        raise FileNotFoundError(f"No existe el SRT: {srt_path}")

    if output_mp4 is None:
        output_mp4 = f"{in_path.stem}_es.mp4"
    out_path = in_path.parent / output_mp4

    # Ruta POSIX para evitar problemas con backslashes en Windows
    srt_posix = srt_path.as_posix()

    # Estilo: tamaño + margen inferior + contorno/sombra
    style = f"Fontsize={int(fontsize)},MarginV={int(margin_v)},Outline=1,Shadow=1"
    vf = f"subtitles={srt_posix}:force_style='{style}'"

    cmd = [ffmpeg_bin, "-y", "-i", str(in_path), "-vf", vf, "-c:a", "copy", str(out_path)]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return str(out_path)

