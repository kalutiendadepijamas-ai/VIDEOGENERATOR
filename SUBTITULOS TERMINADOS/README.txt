SUBTITLE PRO UNIFICADO (Videos + Subtítulos + Watermark)

1) Crear venv (Windows CMD):
   python -m venv .venv
   .venv\Scripts\activate

2) Instalar dependencias:
   python -m pip install -r requirements.txt

3) Para palabra-por-palabra real (opcional pero recomendado):
   python -m pip install faster-whisper
   (o) python -m pip install -U openai-whisper

4) Asegúrate de tener FFmpeg en PATH:
   ffmpeg -version
   ffprobe -version

5) Ejecutar:
   python -m app.main

Notas:
- El pipeline "1 click" crea el video y lo subtitula + watermark.
- Watermark: puedes usar PNG (con transparencia) y/o texto.
