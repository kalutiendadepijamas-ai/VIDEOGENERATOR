# run_app.py
import os, sys

def _base_dirs():
    # dev
    yield os.path.dirname(__file__)

    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        yield exe_dir
        yield os.path.join(exe_dir, "_internal")  # onedir
        meipass = getattr(sys, "_MEIPASS", None)  # onefile (por si acaso)
        if meipass:
            yield meipass

def _find_vendor_ffmpeg():
    for base in _base_dirs():
        ffmpeg = os.path.join(base, "vendor", "ffmpeg", "ffmpeg.exe")
        ffprobe = os.path.join(base, "vendor", "ffmpeg", "ffprobe.exe")
        if os.path.exists(ffmpeg) and os.path.exists(ffprobe):
            return ffmpeg, ffprobe
    return None, None

ffmpeg, ffprobe = _find_vendor_ffmpeg()
if ffmpeg and ffprobe:
    os.environ["FFMPEG_BINARY"] = ffmpeg
    os.environ["FFPROBE_BINARY"] = ffprobe

# Recomendación: temp seguro (AppData)
import tempfile
from pathlib import Path
safe_tmp = Path(tempfile.gettempdir()) / "SubtitlePRO"
safe_tmp.mkdir(parents=True, exist_ok=True)
os.environ["TMP"] = str(safe_tmp)
os.environ["TEMP"] = str(safe_tmp)

from app.main import main

if __name__ == "__main__":
    main()
