from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Optional, Tuple


# =========================================================
# RUTAS FFmpeg (dev + pyinstaller onedir/onefile)
# =========================================================

def _base_dirs():
    """
    Devuelve posibles carpetas base donde podría estar `vendor/ffmpeg`.

    Soporta:
      - Dev: carpeta de este archivo (app/services)
      - PyInstaller ONEDIR: carpeta del exe y carpeta _internal
      - PyInstaller ONEFILE: sys._MEIPASS (si existe)
    """
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        yield exe_dir
        yield os.path.join(exe_dir, "_internal")  # onedir suele meter cosas aquí
        meipass = getattr(sys, "_MEIPASS", None)  # onefile
        if meipass:
            yield meipass
    else:
        yield os.path.dirname(__file__)


def _ffmpeg_bin(name: str) -> str:
    """
    Devuelve ruta absoluta a ffmpeg/ffprobe si están en vendor/ffmpeg,
    si no, retorna el nombre para usar PATH.
    """
    for base in _base_dirs():
        cand = os.path.join(base, "vendor", "ffmpeg", name)
        if os.path.exists(cand):
            return cand
    return name  # fallback PATH


# =========================================================
# EJECUCIÓN DE COMANDOS
# =========================================================

def run_cmd(cmd):
    """
    Ejecuta un comando y retorna (code, stdout, stderr).
    Lanza error claro si no se encuentra el ejecutable.
    """
    try:
        p = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="ignore",
            check=False,
        )
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError as e:
        raise RuntimeError(
            f"❌ No se pudo ejecutar: {cmd[0]}\n\n"
            f"Revisa que exista:\n"
            f"  vendor/ffmpeg/{os.path.basename(str(cmd[0]))}\n\n"
            f"O instala FFmpeg y agrégalo al PATH."
        ) from e


def ensure_ffmpeg_or_raise():
    """
    Valida ffmpeg disponible (vendor o PATH).
    """
    code, out, err = run_cmd([_ffmpeg_bin("ffmpeg.exe"), "-version"])
    if code != 0:
        raise RuntimeError(
            "❌ FFmpeg no encontrado.\n\n"
            "Solución:\n"
            "1) Copia estos archivos junto al .exe (o dentro de _internal):\n"
            "   vendor/ffmpeg/ffmpeg.exe\n"
            "   vendor/ffmpeg/ffprobe.exe\n\n"
            "2) O instala FFmpeg y agrégalo al PATH.\n"
            "   Prueba en consola: ffmpeg -version\n\n"
            f"Detalle:\n{err}"
        )


# =========================================================
# UTILIDADES FFPROBE / EXTRACT AUDIO
# =========================================================

def probe_resolution(video_path: str) -> Tuple[int, int]:
    cmd = [
        _ffmpeg_bin("ffprobe.exe"),
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "csv=p=0:s=x",
        video_path,
    ]
    code, out, err = run_cmd(cmd)
    if code != 0:
        raise RuntimeError(f"FFprobe error:\n{err}")

    out = (out or "").strip()
    if "x" not in out:
        raise RuntimeError(f"No se pudo leer resolución. Salida:\n{out}\n{err}")

    w, h = out.split("x", 1)
    return int(w), int(h)


def extract_audio_wav(video_path: str, wav_path: str):
    cmd = [
        _ffmpeg_bin("ffmpeg.exe"),
        "-y",
        "-i", video_path,
        "-ac", "1",
        "-ar", "16000",
        wav_path,
    ]
    code, out, err = run_cmd(cmd)
    if code != 0:
        raise RuntimeError(f"FFmpeg error extrayendo WAV:\n{err}")


# =========================================================
# WATERMARK ONLY (para modo solo logo / solo re-encode)
# =========================================================

def _normalize_pos(watermark_pos: str, wm_x: int = 20, wm_y: int = 20):
    p = (watermark_pos or "").strip().lower().replace("-", "_").replace(" ", "_")

    # soporta "x,y"
    if "," in p:
        try:
            x_str, y_str = p.split(",", 1)
            x = int(x_str.strip())
            y = int(y_str.strip())
            return str(x), str(y)
        except Exception:
            pass

    aliases = {
        "bottom_right": "br",
        "bottom_left": "bl",
        "top_right": "tr",
        "top_left": "tl",
        "bottom_center": "bc",
        "top_center": "tc",
        "left_center": "lc",
        "right_center": "rc",
        "center": "c",
    }
    p = aliases.get(p, p)

    if p in ("tl", "top_left", "arriba_izq", "arriba_izquierda"):
        return "20", "20"
    if p in ("tr", "top_right", "arriba_der", "arriba_derecha"):
        return "W-w-20", "20"
    if p in ("bl", "bottom_left", "abajo_izq", "abajo_izquierda"):
        return "20", "H-h-20"
    if p in ("br", "bottom_right", "abajo_der", "abajo_derecha"):
        return "W-w-20", "H-h-20"
    if p in ("tc", "top_center", "arriba_centro"):
        return "(W-w)/2", "20"
    if p in ("bc", "bottom_center", "abajo_centro"):
        return "(W-w)/2", "H-h-20"
    if p in ("lc", "left_center", "centro_izq", "centro_izquierda"):
        return "20", "(H-h)/2"
    if p in ("rc", "right_center", "centro_der", "centro_derecha"):
        return "W-w-20", "(H-h)/2"
    if p in ("c", "center", "centro", "middle"):
        return "(W-w)/2", "(H-h)/2"

    return str(int(wm_x)), str(int(wm_y))


def burn_watermark_only(
    video_in: str,
    video_out: str,
    watermark_image: Optional[str] = None,
    watermark_pos: str = "br",
    wm_scale: float = 0.20,
    wm_opacity: float = 0.85,
    wm_x: int = 20,
    wm_y: int = 20,
    crf: int = 20,
    preset: str = "fast",
):
    """
    Aplica SOLO logo (PNG) o solo reencode si no hay watermark_image.
    """
    ensure_ffmpeg_or_raise()

    input_args = ["-i", video_in]

    if watermark_image and os.path.exists(watermark_image):
        input_args += ["-i", watermark_image]

        ox, oy = _normalize_pos(watermark_pos, wm_x, wm_y)

        filter_complex = ";".join([
            f"[1:v]format=rgba,colorchannelmixer=aa={wm_opacity}[wm0]",
            f"[wm0][0:v]scale2ref=w='min(iw,main_w*{wm_scale})':h='-1'[wm][v0]",
            f"[v0][wm]overlay={ox}:{oy}:format=auto,format=yuv420p[vout]",
        ])

        cmd = [
            _ffmpeg_bin("ffmpeg.exe"), "-y",
            *input_args,
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-map", "0:a?",
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", str(crf),
            "-c:a", "aac",
            "-b:a", "192k",
            video_out
        ]
    else:
        # reencode simple (sin logo)
        cmd = [
            _ffmpeg_bin("ffmpeg.exe"), "-y",
            *input_args,
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", str(crf),
            "-c:a", "aac",
            "-b:a", "192k",
            video_out
        ]

    code, out, err = run_cmd(cmd)
    if code != 0:
        raise RuntimeError(f"FFmpeg error aplicando logo:\n{err}")


# =========================================================
# SUBTÍTULOS (ASS) + LOGO (PNG) - WINDOWS SAFE
# =========================================================

def burn_ass_with_watermark_relative(
    video_in: str,
    ass_file: str,
    video_out: str,
    watermark_image: Optional[str] = None,
    watermark_pos: str = "br",
    wm_scale: float = 0.20,
    wm_x: int = 20,
    wm_y: int = 20,

    # ✅ soportar ambos nombres
    wm_opacity: float = 0.85,
    watermark_opacity: Optional[float] = None,

    crf: int = 20,
    preset: str = "fast",

    # ✅ por si llegan args viejos
    **kwargs,
):
    """
    - Quema subtítulos ASS usando ruta relativa (fix Windows + libass)
    - Aplica watermark SOLO IMAGEN (PNG) con escala relativa
    - Soporta posiciones: tl,tr,bl,br,tc,bc,lc,rc,c o "x,y"
    """
    ensure_ffmpeg_or_raise()

    # si viene watermark_opacity úsalo
    if watermark_opacity is not None:
        wm_opacity = float(watermark_opacity)

    # --- copiar ASS a ruta relativa ---
    tmp_root = os.path.join(os.path.abspath(os.getcwd()), "_ass_tmp")
    os.makedirs(tmp_root, exist_ok=True)

    ass_tmp_abs = os.path.join(tmp_root, "subtitles.ass")
    shutil.copyfile(ass_file, ass_tmp_abs)
    ass_rel = "_ass_tmp/subtitles.ass"

    # --- filtro base (subtítulos) ---
    filter_parts = [f"[0:v]ass={ass_rel}[v0]"]
    out_label = "v0"
    input_args = ["-i", video_in]

    # --- watermark imagen ---
    if watermark_image and os.path.exists(watermark_image):
        input_args += ["-i", watermark_image]

        # opacidad (alpha)
        filter_parts.append(f"[1:v]format=rgba,colorchannelmixer=aa={wm_opacity}[wm0]")

        # escala relativo a main_w usando scale2ref
        filter_parts.append(
            f"[wm0][{out_label}]scale2ref="
            f"w='min(iw,main_w*{wm_scale})':h='-1'"
            f"[wm][v1]"
        )

        ox, oy = _normalize_pos(watermark_pos, wm_x, wm_y)

        # overlay: W/H (main) y w/h (logo)
        filter_parts.append(f"[v1][wm]overlay={ox}:{oy}:format=auto[v2]")
        out_label = "v2"

    # salida compatible
    filter_parts.append(f"[{out_label}]format=yuv420p[vout]")
    filter_complex = ";".join(filter_parts)

    cmd = [
        _ffmpeg_bin("ffmpeg.exe"),
        "-y",
        *input_args,
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "0:a?",
        "-c:v", "libx264",
        "-preset", preset,
        "-crf", str(crf),
        "-c:a", "aac",
        "-b:a", "192k",
        video_out,
    ]

    code, out, err = run_cmd(cmd)
    if code != 0:
        raise RuntimeError(f"FFmpeg error aplicando subtítulos/logo:\n{err}")
