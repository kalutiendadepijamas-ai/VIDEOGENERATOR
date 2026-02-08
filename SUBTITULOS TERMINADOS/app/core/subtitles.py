from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import List, Optional

from PySide6.QtGui import QColor

from app.services.ffmpeg import (
    extract_audio_wav,
    probe_resolution,
    ensure_ffmpeg_or_raise,
    burn_ass_with_watermark_relative,
)

from app.ui.utils import asegurar_carpeta, safe_name


# =========================
# MODELOS
# =========================
@dataclass
class Segment:
    start: float
    end: float
    text: str


@dataclass
class WordTS:
    start: float
    end: float
    word: str


# =========================
# WHISPER (robusto)
# =========================
def transcribe_whisper_segments(wav_path: str, language: str = "es") -> List[Segment]:
    """
    Devuelve segmentos por frases.
    Intenta faster-whisper, y si falla, intenta openai-whisper.
    """
    # ---- faster-whisper
    try:
        from faster_whisper import WhisperModel

        model = WhisperModel("small", device="cpu", compute_type="int8")

        # Intento con VAD (si el .onnx falta en EXE, reintenta sin VAD)
        try:
            segments, _ = model.transcribe(
                wav_path,
                language=language,
                vad_filter=True,
                beam_size=5,
            )
        except Exception as e:
            msg = str(e).lower()
            if ("silero_vad" in msg) or ("onnx" in msg) or ("no_suchfile" in msg) or ("vad" in msg):
                segments, _ = model.transcribe(
                    wav_path,
                    language=language,
                    vad_filter=False,
                    beam_size=5,
                )
            else:
                raise

        out: List[Segment] = []
        for s in segments:
            txt = (getattr(s, "text", "") or "").strip()
            if txt:
                out.append(Segment(float(s.start), float(s.end), txt))
        return out

    except Exception:
        pass

    # ---- openai-whisper fallback
    try:
        import whisper  # type: ignore

        model = whisper.load_model("small")
        result = model.transcribe(wav_path, language=language, verbose=False)
        out: List[Segment] = []
        for s in result.get("segments", []):
            txt = (s.get("text") or "").strip()
            if txt:
                out.append(Segment(float(s["start"]), float(s["end"]), txt))
        return out

    except Exception as e:
        raise RuntimeError(
            "❌ No se pudo transcribir.\n\n"
            "Instala uno de estos:\n"
            "  pip install faster-whisper\n"
            "  (o) pip install -U openai-whisper\n\n"
            f"Detalle: {e}"
        )


def transcribe_whisper_words_faster(wav_path: str, language: str = "es") -> List[WordTS]:
    """
    Palabra-por-palabra usando faster-whisper con word_timestamps.
    Si falla VAD por falta de .onnx en el EXE, reintenta sin VAD.
    """
    from faster_whisper import WhisperModel

    model = WhisperModel("small", device="cpu", compute_type="int8")

    try:
        segments, _ = model.transcribe(
            wav_path,
            language=language,
            vad_filter=True,
            beam_size=5,
            word_timestamps=True,
        )
    except Exception as e:
        msg = str(e).lower()
        if ("silero_vad" in msg) or ("onnx" in msg) or ("no_suchfile" in msg) or ("vad" in msg):
            segments, _ = model.transcribe(
                wav_path,
                language=language,
                vad_filter=False,
                beam_size=5,
                word_timestamps=True,
            )
        else:
            raise

    words: List[WordTS] = []
    for s in segments:
        ws = getattr(s, "words", None)
        if not ws:
            continue
        for w in ws:
            wd = (getattr(w, "word", "") or "").strip()
            if wd:
                words.append(WordTS(float(w.start), float(w.end), wd))
    return words


# =========================
# ASS HELPERS
# =========================
def ass_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def sanitize_text_ass(txt: str) -> str:
    txt = txt.replace("{", "(").replace("}", ")")
    txt = txt.replace("\n", " ").replace("\r", " ")
    return txt.strip()


def dividir_en_lineas_tiktok(texto: str, max_chars: int = 34) -> str:
    palabras = texto.split()
    lineas = []
    actual = ""

    for p in palabras:
        if len(actual) + len(p) + (1 if actual else 0) <= max_chars:
            actual = (actual + " " + p).strip()
        else:
            if actual:
                lineas.append(actual)
            actual = p

    if actual:
        lineas.append(actual)

    if len(lineas) <= 2:
        return "\\N".join(lineas)

    return lineas[0] + "\\N" + " ".join(lineas[1:])


def normalizar_segmentos(segments: List[Segment]) -> List[Segment]:
    nuevos: List[Segment] = []
    for s in segments:
        t = (s.text or "").strip()
        partes = re.split(r"(?<=[\.\!\?…])\s+|(?<=,)\s+", t)
        partes = [p.strip() for p in partes if p.strip()]

        if len(partes) <= 1:
            nuevos.append(s)
            continue

        dur = max(0.35, s.end - s.start)
        step = dur / len(partes)
        st = s.start
        for part in partes:
            en = st + step
            nuevos.append(Segment(st, en, part))
            st = en

    return nuevos


def ass_align_for_mode(mode: str) -> int:
    if mode == "arriba":
        return 8
    if mode == "centro":
        return 5
    return 2


def qcolor_to_ass_bbggrr(q: QColor) -> str:
    b = q.blue()
    g = q.green()
    r = q.red()
    return f"&H00{b:02X}{g:02X}{r:02X}"


# =========================
# ESTILO / LAYOUT / ANIM
# =========================
@dataclass
class SubtitleStyle:
    font_name: str
    font_size: int
    primary_color: str
    secondary_color: str
    outline_color: str
    back_color: str
    outline: int
    shadow: int
    bold: bool


@dataclass
class SubtitleLayout:
    position_mode: str  # abajo|centro|arriba|custom
    custom_x: Optional[int]
    custom_y: Optional[int]
    margin_v: int
    margin_l: int
    margin_r: int


@dataclass
class SubtitleAnim:
    anim: str  # ninguna|fade|pop
    fade_in_ms: int
    fade_out_ms: int
    pop_ms: int


def build_ass_header(play_res_x: int, play_res_y: int, style: SubtitleStyle, layout: SubtitleLayout) -> str:
    bold = -1 if style.bold else 0
    align = ass_align_for_mode("abajo" if layout.position_mode == "custom" else layout.position_mode)

    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{style.font_name},{style.font_size},{style.primary_color},{style.secondary_color},{style.outline_color},{style.back_color},{bold},0,0,0,100,100,0,0,1,{style.outline},{style.shadow},{align},{layout.margin_l},{layout.margin_r},{layout.margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def anim_tags(anim: SubtitleAnim) -> str:
    if anim.anim == "ninguna":
        return ""
    if anim.anim == "fade":
        return f"{{\\fad({anim.fade_in_ms},{anim.fade_out_ms})}}"
    if anim.anim == "pop":
        return f"{{\\fscx120\\fscy120\\t(0,{anim.pop_ms},\\fscx100\\fscy100)}}"
    return ""


def position_override(layout: SubtitleLayout) -> str:
    if layout.position_mode != "custom":
        return ""
    if layout.custom_x is None or layout.custom_y is None:
        return ""
    return f"{{\\pos({layout.custom_x},{layout.custom_y})}}"


def build_ass_dialogue_line_text(
    start: float,
    end: float,
    text: str,
    anim: SubtitleAnim,
    layout: SubtitleLayout,
) -> str:
    st = ass_time(start)
    en = ass_time(end)
    at = anim_tags(anim)
    pos = position_override(layout)

    if pos and at:
        tags = pos[:-1] + at[1:]   # fusiona {pos(.,.)}{fad...}
    else:
        tags = pos or at

    return f"Dialogue: 0,{st},{en},Default,,0,0,0,,{tags}{text}\n"


def group_words_for_lines(
    words: List[WordTS],
    max_chars: int = 34,
    max_words: int = 7,
    gap_break: float = 0.65,
) -> List[List[int]]:
    groups: List[List[int]] = []
    cur: List[int] = []
    cur_text = ""

    for i, w in enumerate(words):
        token = (w.word or "").strip()
        if not token:
            continue

        if cur:
            prev = words[cur[-1]]
            if (w.start - prev.end) >= gap_break:
                groups.append(cur)
                cur = []
                cur_text = ""

        proposed = (cur_text + " " + token).strip()
        if cur and (len(proposed) > max_chars or len(cur) >= max_words):
            groups.append(cur)
            cur = []
            cur_text = ""

        cur.append(i)
        cur_text = proposed

    if cur:
        groups.append(cur)

    return groups


def to_cs(seconds: float) -> int:
    cs = int(round(seconds * 100.0))
    return max(1, cs)


# =========================
# GENERADORES ASS
# =========================
def generate_ass_file_phrases(
    segments: List[Segment],
    ass_path: str,
    video_w: int,
    video_h: int,
    style: SubtitleStyle,
    layout: SubtitleLayout,
    anim: SubtitleAnim,
):
    content = build_ass_header(video_w, video_h, style, layout)
    segments = normalizar_segmentos(segments)

    for s in segments:
        if (s.end - s.start) < 0.18:
            continue
        t = sanitize_text_ass(s.text)
        t = dividir_en_lineas_tiktok(t, max_chars=34)
        content += build_ass_dialogue_line_text(s.start, s.end, t, anim, layout)

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(content)


def generate_ass_karaoke_word_highlight(
    words: List[WordTS],
    ass_path: str,
    video_w: int,
    video_h: int,
    style: SubtitleStyle,
    layout: SubtitleLayout,
    anim: SubtitleAnim,
    mode: str,
):
    content = build_ass_header(video_w, video_h, style, layout)
    groups = group_words_for_lines(words, max_chars=34, max_words=7, gap_break=0.65)
    karaoke_tag = "\\k" if mode in ("A", "B") else "\\kf"

    for g in groups:
        start = words[g[0]].start
        end = words[g[-1]].end

        chunks = []
        for idx in g:
            w = sanitize_text_ass(words[idx].word)
            dur = max(1, to_cs(words[idx].end - words[idx].start))
            chunks.append(f"{{{karaoke_tag}{dur}}}{w}")

        line = " ".join(chunks).strip()
        line = dividir_en_lineas_tiktok(line.replace("\\N", " "), max_chars=34)
        content += build_ass_dialogue_line_text(start, end, line, anim, layout)

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(content)


# =========================
# SOLO LOGO / SOLO REENCODE
# =========================
def burn_watermark_only(
    video_in: str,
    video_out: str,
    watermark_image: Optional[str] = None,
    watermark_pos: str = "br",
    wm_scale: float = 0.20,
    wm_opacity: float = 0.85,
    crf: int = 20,
    preset: str = "fast",
):
    """
    Reutiliza burn_ass_with_watermark_relative metiendo un ASS vacío mínimo.
    Evita duplicar lógica de overlay.
    """
    # ASS vacío (sin eventos)
    tmp_dir = asegurar_carpeta(os.path.join(os.path.dirname(video_out), "_tmp_subs"))
    ass_path = os.path.join(tmp_dir, "__empty.ass")

    # Necesitamos PlayResX/Y -> lo sacamos del video
    vw, vh = probe_resolution(video_in)

    # Header ASS válido sin diálogos
    empty_ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {vw}
PlayResY: {vh}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,40,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(empty_ass)

    burn_ass_with_watermark_relative(
        video_in=video_in,
        ass_file=ass_path,
        video_out=video_out,
        watermark_image=watermark_image,
        watermark_pos=watermark_pos,
        wm_scale=wm_scale,
        watermark_opacity=wm_opacity,  # soporta ambos nombres
        crf=crf,
        preset=preset,
    )


# =========================
# PIPE PRINCIPAL
# =========================
def subtitular_y_watermark_video(
    video_path: str,
    out_dir: str,
    idioma: str,
    fuente: str,
    tamano: int,
    color_texto: QColor,
    highlight_color: QColor,
    usar_highlight: bool,
    highlight_mode: str,
    outline: int,
    shadow: int,
    animacion: str,
    pos_mode: str,
    pos_x: int,
    pos_y: int,
    watermark_image: Optional[str] = None,
    watermark_opacity: float = 0.85,
    watermark_pos: str = "br",
    aplicar_subtitulos: bool = True,
    aplicar_logo: bool = True,
    crf: int = 20,
    preset: str = "fast",
) -> str:
    """
    Devuelve la ruta del video FINAL.

    - aplicar_subtitulos=False => no transcribe, no genera ASS.
    - aplicar_logo=False => no aplica PNG (aunque se pase watermark_image).
    """

    ensure_ffmpeg_or_raise()

    out_dir = asegurar_carpeta(out_dir)
    base = safe_name(os.path.splitext(os.path.basename(video_path))[0])
    out_video = os.path.join(out_dir, f"{base}_FINAL.mp4")

    # Normalizamos logo
    wm_img = (watermark_image or "").strip() or None
    if not aplicar_logo:
        wm_img = None

    # --- Caso: sin subtítulos
    if not aplicar_subtitulos:
        burn_watermark_only(
            video_in=video_path,
            video_out=out_video,
            watermark_image=wm_img,
            watermark_pos=watermark_pos,
            wm_scale=0.20,
            wm_opacity=watermark_opacity,
            crf=crf,
            preset=preset,
        )
        return out_video

    # --- Con subtítulos: preparar temporales
    tmp_dir = asegurar_carpeta(os.path.join(out_dir, "_tmp_subs"))
    wav_path = os.path.join(tmp_dir, f"{base}.wav")
    ass_path = os.path.join(tmp_dir, f"{base}.ass")

    vw, vh = probe_resolution(video_path)
    extract_audio_wav(video_path, wav_path)

    # Ajustes visuales si highlight fuerte
    font_size = tamano
    outline2 = outline
    shadow2 = shadow
    if usar_highlight and highlight_mode == "B":
        font_size = min(140, font_size + 6)
        outline2 = min(16, outline2 + 2)
        shadow2 = min(16, shadow2 + 1)

    # Kalu: In ASS, PrimaryColour is the "fill" color (inactive if karaoke),
    # and SecondaryColour is the "karaoke" color (active).
    # so we want text to start as 'color_texto' and fill with 'highlight_color'.
    # HOWEVER, many players render \k by filling from Secondary -> Primary.
    # Let's try standard approach: Primary = Text, Secondary = Highlight.
    # If it was inverted before, we swap them.
    
    # OLD CODE was likely: Primary = Text, Secondary = Highlight
    # But user says "first phrase complete" and "blinks". 
    # That usually means the entire line is already "Active" color.
    
    # Let's set:
    # Primary = Inactive Color (Text Color)
    # Secondary = Active Color (Highlight Color)
    
    style = SubtitleStyle(
        font_name=fuente,
        font_size=font_size,
        primary_color=qcolor_to_ass_bbggrr(color_texto),      # Inactive
        secondary_color=qcolor_to_ass_bbggrr(highlight_color),# Active
        outline_color="&H00000000",
        back_color="&H00000000",
        outline=outline2,
        shadow=shadow2,
        bold=True,
    )

    layout = SubtitleLayout(
        position_mode=pos_mode,
        custom_x=pos_x if pos_mode == "custom" else None,
        custom_y=pos_y if pos_mode == "custom" else None,
        margin_v=90,
        margin_l=60,
        margin_r=60,
    )

    anim = SubtitleAnim(
        anim=animacion,
        fade_in_ms=120,
        fade_out_ms=120,
        pop_ms=140,
    )

    # --- Generar ASS (highlight o frases)
    if usar_highlight:
        try:
            words = transcribe_whisper_words_faster(wav_path, language=idioma)
            if not words:
                raise RuntimeError("No se obtuvieron words (0).")
            generate_ass_karaoke_word_highlight(words, ass_path, vw, vh, style, layout, anim, highlight_mode)
        except Exception:
            segs = transcribe_whisper_segments(wav_path, language=idioma)
            if not segs:
                raise RuntimeError("No se obtuvo transcripción (0 segmentos).")
            generate_ass_file_phrases(segs, ass_path, vw, vh, style, layout, anim)
    else:
        segs = transcribe_whisper_segments(wav_path, language=idioma)
        if not segs:
            raise RuntimeError("No se obtuvo transcripción (0 segmentos).")
        generate_ass_file_phrases(segs, ass_path, vw, vh, style, layout, anim)

    # --- Burn final: subs + logo
    burn_ass_with_watermark_relative(
        video_in=video_path,
        ass_file=ass_path,
        video_out=out_video,
        watermark_image=wm_img,
        watermark_opacity=watermark_opacity,
        watermark_pos=watermark_pos,
        crf=crf,
        preset=preset,
    )

    return out_video
