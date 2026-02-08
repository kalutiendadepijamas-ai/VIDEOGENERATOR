import os
import random
from typing import Callable, Optional

from moviepy.editor import (
    VideoFileClip,
    AudioFileClip,
    concatenate_videoclips,
    CompositeAudioClip,
)

from app.ui.utils import listar_archivos, asegurar_carpeta


def generar_video_desde_audio(
    ruta_audio: str,
    carpeta_videos: str,
    carpeta_musica: str,
    carpeta_salida: str,
    volumen_musica: float = 0.12,
    fade_out: float = 2.0,
    usar_reverb: bool = False,      # reservado (no rompe)
    reverb_delay: float = 0.08,     # reservado
    reverb_vol: float = 0.3,        # reservado
    evitar_repetidos: bool = True,
    log_fn: Optional[Callable[[str], None]] = None,
    stop_flag_fn: Optional[Callable[[], bool]] = None,
) -> str:
    """
    Genera un video base a partir de:
    - audio principal (voz)
    - clips de video aleatorios
    - música de fondo opcional

    Devuelve la ruta del video generado.
    """

    def log(msg: str):
        if log_fn:
            log_fn(msg)

    carpeta_salida = asegurar_carpeta(carpeta_salida)

    # -----------------------
    # Audio principal
    # -----------------------
    voz = AudioFileClip(ruta_audio)
    duracion = voz.duration

    # -----------------------
    # Clips de video
    # -----------------------
    videos = listar_archivos(carpeta_videos, (".mp4", ".mov", ".avi", ".mkv"))
    if not videos:
        raise RuntimeError("❌ No hay videos en la carpeta de clips.")

    usados = []
    clips = []
    total = 0.0

    while total < duracion:
        if stop_flag_fn and stop_flag_fn():
            raise RuntimeError("⛔ Proceso detenido por el usuario.")

        if evitar_repetidos:
            disponibles = [v for v in videos if v not in usados]
            if not disponibles:
                usados.clear()
                disponibles = videos
        else:
            disponibles = videos

        elegido = random.choice(disponibles)
        usados.append(elegido)

        ruta_clip = os.path.join(carpeta_videos, elegido)
        clip = VideoFileClip(ruta_clip).without_audio()

        clips.append(clip)
        total += clip.duration

    video = concatenate_videoclips(clips, method="compose")
    video = video.subclip(0, duracion)

    # -----------------------
    # Música de fondo (opcional)
    # -----------------------
    audios = [voz]

    musica_files = listar_archivos(carpeta_musica, (".mp3", ".wav", ".m4a"))
    if musica_files:
        musica_path = os.path.join(carpeta_musica, random.choice(musica_files))
        musica = AudioFileClip(musica_path)

        if musica.duration < duracion:
            musica = musica.audio_loop(duration=duracion)
        else:
            musica = musica.subclip(0, duracion)

        musica = musica.volumex(volumen_musica)
        audios.append(musica)

    audio_final = CompositeAudioClip(audios)

    if fade_out > 0:
        audio_final = audio_final.audio_fadeout(fade_out)

    video = video.set_audio(audio_final)

    # -----------------------
    # Render final
    # -----------------------
    base_name = os.path.splitext(os.path.basename(ruta_audio))[0]
    salida = os.path.join(
        carpeta_salida,
        f"Video_Final_{base_name}.mp4"
    )

    log(f"🚀 Renderizando: {os.path.basename(salida)}")

    video.write_videofile(
        salida,
        codec="libx264",
        audio_codec="aac",
        fps=30,
        threads=4,
        preset="medium",
        verbose=False,
        logger=None,
    )

    video.close()
    voz.close()

    return salida
