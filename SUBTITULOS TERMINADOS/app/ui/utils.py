import os

EXT_VIDEOS = (".mp4", ".mov", ".avi", ".mkv", ".webm")
EXT_AUDIOS = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")


def listar_archivos(carpeta: str, extensiones):
    """
    Devuelve archivos dentro de 'carpeta' que terminen en 'extensiones'.

    - extensiones puede ser: str, list[str], tuple[str], set[str]
    - si carpeta no existe: []
    """
    if not carpeta or not os.path.exists(carpeta):
        return []

    # Normalizar extensiones a tuple[str] (lo que endswith necesita)
    if isinstance(extensiones, str):
        exts = (extensiones.lower(),)
    else:
        exts = tuple(str(e).lower() for e in extensiones)

    try:
        files = os.listdir(carpeta)
    except Exception:
        return []

    return [
        f for f in files
        if os.path.isfile(os.path.join(carpeta, f)) and f.lower().endswith(exts)
    ]


def asegurar_carpeta(path: str) -> str:
    os.makedirs(path, exist_ok=True)
    return path


def safe_name(name: str, max_len: int = 80) -> str:
    out = []
    for ch in (name or ""):
        out.append(ch if ch.isalnum() else "_")
    s = "".join(out).strip("_")
    return s[:max_len] if len(s) > max_len else s
