import os
import shutil
import random
import traceback
from typing import List

from PySide6.QtCore import Qt, QThread, Signal, QUrl, QSettings
from PySide6.QtGui import QDesktopServices, QColor, QFontDatabase
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QFileDialog, QSpinBox, QProgressBar, QTextEdit,
    QListWidget, QListWidgetItem, QGroupBox, QMessageBox, QCheckBox, QSlider,
    QSplitter, QSizePolicy, QComboBox, QTabWidget, QColorDialog
)

from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget

from app.ui.utils import listar_archivos, asegurar_carpeta, EXT_AUDIOS
from app.core.videos import generar_video_desde_audio
from app.core.subtitles import subtitular_y_watermark_video

EXT_VIDEOS = [".mp4", ".mov", ".mkv", ".webm"]


def first_existing_font(preferred):
    families = set(QFontDatabase.families())
    for f in preferred:
        if f in families:
            return f
    return "Arial"


PRESETS = {
    "TikTok Bold": {
        "fonts": ["Montserrat", "Inter", "Arial Black", "Arial"],
        "size": 72,
        "color": "#FFFFFF",
        "outline": 6,
        "shadow": 2,
        "anim": "pop",
        "pos": "abajo",
        "x": 540,
        "y": 1700,
        "highlight": "#FFD100"
    },
    "Reels Minimal": {
        "fonts": ["Inter", "SF Pro Display", "Helvetica", "Arial"],
        "size": 60,
        "color": "#FFFFFF",
        "outline": 4,
        "shadow": 1,
        "anim": "fade",
        "pos": "abajo",
        "x": 540,
        "y": 1700,
        "highlight": "#00E5FF"
    },
    "Podcast Pro": {
        "fonts": ["Roboto", "Open Sans", "Inter", "Arial"],
        "size": 56,
        "color": "#FFFFFF",
        "outline": 5,
        "shadow": 2,
        "anim": "ninguna",
        "pos": "centro",
        "x": 540,
        "y": 1200,
        "highlight": "#7CFF6B"
    },
    "Motivacional Impacto": {
        "fonts": ["Bebas Neue", "Oswald", "Impact", "Arial Black", "Arial"],
        "size": 86,
        "color": "#FFFFFF",
        "outline": 7,
        "shadow": 3,
        "anim": "pop",
        "pos": "centro",
        "x": 540,
        "y": 950,
        "highlight": "#FFB020"
    },
    "Gaming / Streamer": {
        "fonts": ["Orbitron", "Montserrat", "Inter", "Arial"],
        "size": 66,
        "color": "#FFFFFF",
        "outline": 6,
        "shadow": 2,
        "anim": "pop",
        "pos": "arriba",
        "x": 540,
        "y": 250,
        "highlight": "#00FFEA"
    },
    "Corporativo Clean": {
        "fonts": ["Inter", "Calibri", "Arial"],
        "size": 54,
        "color": "#FFFFFF",
        "outline": 3,
        "shadow": 1,
        "anim": "ninguna",
        "pos": "abajo",
        "x": 540,
        "y": 1700,
        "highlight": "#3B82F6"
    }
}


WM_POS_ITEMS = [
    ("Abajo derecha", "br"),
    ("Abajo centro", "bc"),
    ("Abajo izquierda", "bl"),
    ("Arriba derecha", "tr"),
    ("Arriba centro", "tc"),
    ("Arriba izquierda", "tl"),
    ("Centro", "c"),
    ("Centro izquierda", "lc"),
    ("Centro derecha", "rc"),
]


class PipelineWorker(QThread):
    log = Signal(str)
    progress = Signal(int)
    status = Signal(str)
    remaining = Signal(int)
    created = Signal(str)
    finished_ok = Signal()
    finished_fail = Signal(str)

    def __init__(
        self,
        carpeta_audios: str,
        carpeta_videos: str,
        carpeta_musica: str,
        carpeta_salida_base: str,
        carpeta_salida_final: str,
        cantidad_videos: int,
        volumen_musica: float,
        fade_out: float,
        usar_reverb: bool,
        reverb_delay: float,
        reverb_vol: float,
        evitar_repetidos: bool,
        mover_a_usados: bool,
        borrar_video_base: bool,
        aplicar_subtitulos: bool,
        aplicar_logo: bool,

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

        watermark_image: str,
        watermark_opacity: float,
        watermark_pos: str,

        parent=None
    ):
        super().__init__(parent)
        self.carpeta_audios = carpeta_audios
        self.carpeta_videos = carpeta_videos
        self.carpeta_musica = carpeta_musica
        self.carpeta_salida_base = carpeta_salida_base
        self.carpeta_salida_final = carpeta_salida_final
        self.cantidad_videos = cantidad_videos
        self.volumen_musica = volumen_musica
        self.fade_out = fade_out
        self.usar_reverb = usar_reverb
        self.reverb_delay = reverb_delay
        self.reverb_vol = reverb_vol
        self.evitar_repetidos = evitar_repetidos
        self.mover_a_usados = mover_a_usados
        self.borrar_video_base = borrar_video_base
        self.aplicar_subtitulos = aplicar_subtitulos
        self.aplicar_logo = aplicar_logo

        self.idioma = idioma
        self.fuente = fuente
        self.tamano = tamano
        self.color_texto = color_texto
        self.highlight_color = highlight_color
        self.usar_highlight = usar_highlight
        self.highlight_mode = highlight_mode
        self.outline = outline
        self.shadow = shadow
        self.animacion = animacion
        self.pos_mode = pos_mode
        self.pos_x = pos_x
        self.pos_y = pos_y

        self.watermark_image = watermark_image
        self.watermark_opacity = watermark_opacity
        self.watermark_pos = watermark_pos

        self._stop_requested = False

    def request_stop(self):
        self._stop_requested = True

    def _log(self, msg: str):
        self.log.emit(msg)

    def run(self):
        try:
            asegurar_carpeta(self.carpeta_salida_base)
            asegurar_carpeta(self.carpeta_salida_final)
            usados_dir = asegurar_carpeta(os.path.join(self.carpeta_audios, "usados"))

            audios = listar_archivos(self.carpeta_audios, EXT_AUDIOS)
            if not audios:
                self.finished_fail.emit("❌ No hay audios en la carpeta seleccionada.")
                return

            audios = audios[: min(self.cantidad_videos, len(audios))]
            total = len(audios)
            self.remaining.emit(total)

            self._log(f"Audios a procesar: {total}")
            self._log("Pipeline: (1) video base -> (2) subtítulos/logo -> FINAL")
            self._log("--------------------------------------------------")

            for i, nombre_audio in enumerate(audios, start=1):
                if self._stop_requested:
                    self._log("\n⛔ Detenido por el usuario.")
                    break

                restantes = total - (i - 1)
                self.remaining.emit(restantes)
                self.status.emit(f"Procesando: {nombre_audio}  ({i}/{total})")
                self._log(f"\n🎬 ({i}/{total}) Audio: {nombre_audio}")

                ruta_audio = os.path.join(self.carpeta_audios, nombre_audio)

                try:
                    self._log("   1) Generando video base...")
                    base_video = generar_video_desde_audio(
                        ruta_audio=ruta_audio,
                        carpeta_videos=self.carpeta_videos,
                        carpeta_musica=self.carpeta_musica,
                        carpeta_salida=self.carpeta_salida_base,
                        volumen_musica=self.volumen_musica,
                        fade_out=self.fade_out,
                        usar_reverb=self.usar_reverb,
                        reverb_delay=self.reverb_delay,
                        reverb_vol=self.reverb_vol,
                        evitar_repetidos=self.evitar_repetidos,
                        log_fn=self._log,
                        stop_flag_fn=lambda: self._stop_requested,
                    )
                    self._log("   ✅ Video base OK.")

                    if self._stop_requested:
                        break

                    self._log("   2) Procesando FINAL (subtítulos/logo)...")
                    final_video = subtitular_y_watermark_video(
                        video_path=base_video,
                        out_dir=self.carpeta_salida_final,
                        idioma=self.idioma,
                        fuente=self.fuente,
                        tamano=self.tamano,
                        color_texto=self.color_texto,
                        highlight_color=self.highlight_color,
                        usar_highlight=self.usar_highlight,
                        highlight_mode=self.highlight_mode,
                        outline=self.outline,
                        shadow=self.shadow,
                        animacion=self.animacion,
                        pos_mode=self.pos_mode,
                        pos_x=self.pos_x,
                        pos_y=self.pos_y,
                        watermark_image=self.watermark_image.strip() or None,
                        watermark_opacity=self.watermark_opacity,
                        watermark_pos=self.watermark_pos,
                        aplicar_subtitulos=self.aplicar_subtitulos,
                        aplicar_logo=self.aplicar_logo,
                        crf=20,
                        preset="fast",
                    )
                    self._log("   ✅ FINAL OK.")
                    self.created.emit(final_video)

                    # borrar base si se pidió
                    if self.borrar_video_base:
                        try:
                            if os.path.exists(base_video):
                                os.remove(base_video)
                                self._log("   🧹 Video base borrado (output).")
                        except Exception:
                            self._log("   ⚠️ No se pudo borrar el video base (está en uso o sin permisos).")

                    # mover audio a usados
                    if self.mover_a_usados:
                        base = os.path.splitext(nombre_audio)[0]
                        destino = os.path.join(usados_dir, nombre_audio)
                        if os.path.exists(destino):
                            destino = os.path.join(
                                usados_dir,
                                f"{base}_{random.randint(1000,9999)}{os.path.splitext(nombre_audio)[1]}"
                            )
                        shutil.move(ruta_audio, destino)
                        self._log(f"   📦 Audio movido a: {destino}")

                except Exception as e:
                    self._log(f"❌ Error: {e}")
                    self._log(traceback.format_exc())

                self.progress.emit(int((i / total) * 100))

            self.status.emit("Listo.")
            self.finished_ok.emit()

        except Exception as e:
            self.finished_fail.emit(f"Error general: {e}\n\n{traceback.format_exc()}")


class SubsOnlyWorker(QThread):
    log = Signal(str)
    progress = Signal(int)
    status = Signal(str)
    remaining = Signal(int)
    created = Signal(str)
    finished_ok = Signal()
    finished_fail = Signal(str)

    def __init__(
        self,
        carpeta_videos_in: str,
        carpeta_salida_final: str,
        aplicar_subtitulos: bool,
        aplicar_logo: bool,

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

        watermark_image: str,
        watermark_opacity: float,
        watermark_pos: str,
        parent=None
    ):
        super().__init__(parent)
        self.carpeta_videos_in = carpeta_videos_in
        self.carpeta_salida_final = carpeta_salida_final
        self.aplicar_subtitulos = aplicar_subtitulos
        self.aplicar_logo = aplicar_logo

        self.idioma = idioma
        self.fuente = fuente
        self.tamano = tamano
        self.color_texto = color_texto
        self.highlight_color = highlight_color
        self.usar_highlight = usar_highlight
        self.highlight_mode = highlight_mode
        self.outline = outline
        self.shadow = shadow
        self.animacion = animacion
        self.pos_mode = pos_mode
        self.pos_x = pos_x
        self.pos_y = pos_y

        self.watermark_image = watermark_image
        self.watermark_opacity = watermark_opacity
        self.watermark_pos = watermark_pos

        self._stop_requested = False

    def request_stop(self):
        self._stop_requested = True

    def _log(self, msg: str):
        self.log.emit(msg)

    def run(self):
        try:
            asegurar_carpeta(self.carpeta_salida_final)

            vids = listar_archivos(self.carpeta_videos_in, EXT_VIDEOS)
            if not vids:
                self.finished_fail.emit("❌ No hay videos en la carpeta seleccionada.")
                return

            total = len(vids)
            self.remaining.emit(total)

            self._log(f"Videos a procesar: {total}")
            self._log("Pipeline: subtítulos/logo -> FINAL")
            self._log("--------------------------------------------------")

            for i, nombre in enumerate(vids, start=1):
                if self._stop_requested:
                    self._log("\n⛔ Detenido por el usuario.")
                    break

                restantes = total - (i - 1)
                self.remaining.emit(restantes)
                self.status.emit(f"Procesando: {nombre}  ({i}/{total})")
                self._log(f"\n🎬 ({i}/{total}) Video: {nombre}")

                ruta = os.path.join(self.carpeta_videos_in, nombre)

                try:
                    final_video = subtitular_y_watermark_video(
                        video_path=ruta,
                        out_dir=self.carpeta_salida_final,
                        idioma=self.idioma,
                        fuente=self.fuente,
                        tamano=self.tamano,
                        color_texto=self.color_texto,
                        highlight_color=self.highlight_color,
                        usar_highlight=self.usar_highlight,
                        highlight_mode=self.highlight_mode,
                        outline=self.outline,
                        shadow=self.shadow,
                        animacion=self.animacion,
                        pos_mode=self.pos_mode,
                        pos_x=self.pos_x,
                        pos_y=self.pos_y,
                        watermark_image=self.watermark_image.strip() or None,
                        watermark_opacity=self.watermark_opacity,
                        watermark_pos=self.watermark_pos,
                        aplicar_subtitulos=self.aplicar_subtitulos,
                        aplicar_logo=self.aplicar_logo,
                        crf=20,
                        preset="fast",
                    )
                    self._log("   ✅ FINAL OK.")
                    self.created.emit(final_video)

                except Exception as e:
                    self._log(f"❌ Error: {e}")
                    self._log(traceback.format_exc())

                self.progress.emit(int((i / total) * 100))

            self.status.emit("Listo.")
            self.finished_ok.emit()

        except Exception as e:
            self.finished_fail.emit(f"Error general: {e}\n\n{traceback.format_exc()}")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🎬 Subtitle PRO - Professional Edition")
        self.setMinimumSize(1180, 720)

        self.settings = QSettings("KaluTools", "SubtitleProUnificado")
        self.worker = None

        root = QWidget()
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setSpacing(12)

        self.tabs = QTabWidget()
        main.addWidget(self.tabs, 1)

        self.tab_pipeline = self._build_tab_pipeline()
        self.tab_subs = self._build_tab_subs_style()
        self.tab_only = self._build_tab_subs_only()

        self.tabs.addTab(self.tab_pipeline, "⚡ 1 Click (Audio→Video→FINAL)")
        self.tabs.addTab(self.tab_subs, "🎨 Estilo (Subtítulos + Logo)")
        self.tabs.addTab(self.tab_only, "📝 Subtitular videos (carpeta)")

        self.load_settings()

    # -------------------------
    # TAB 1: PIPELINE
    # -------------------------
    def _build_tab_pipeline(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(12)

        cfg = QGroupBox("📂 Carpetas")
        cfg_layout = QVBoxLayout(cfg)
        cfg_layout.setSpacing(10)
        self.in_audios = self._path_row(cfg_layout, "Audios:", "audios")
        self.in_videos = self._path_row(cfg_layout, "Videos (clips):", "videos")
        self.in_musica = self._path_row(cfg_layout, "Música:", "musica")
        self.in_salida = self._path_row(cfg_layout, "Salida videos base (output):", "output")
        self.out_final = self._path_row(cfg_layout, "Salida FINAL (output_final):", "output_final")

        opts = QGroupBox("⚙️ Opciones")
        opts_layout = QVBoxLayout(opts)
        opts_layout.setSpacing(10)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Cantidad de videos:"))
        self.spin_cantidad = QSpinBox()
        self.spin_cantidad.setMinimum(1)
        self.spin_cantidad.setMaximum(9999)
        self.spin_cantidad.setValue(5)
        row1.addWidget(self.spin_cantidad)
        row1.addStretch(1)
        opts_layout.addLayout(row1)

        self.chk_no_repeat = QCheckBox("Evitar repetir clips dentro del mismo video (si es posible)")
        self.chk_no_repeat.setChecked(True)
        opts_layout.addWidget(self.chk_no_repeat)

        self.chk_reverb = QCheckBox("Activar reverb (eco) en la voz")
        self.chk_reverb.setChecked(True)
        opts_layout.addWidget(self.chk_reverb)

        self.chk_move_used = QCheckBox("Mover audios procesados a /usados")
        self.chk_move_used.setChecked(True)
        opts_layout.addWidget(self.chk_move_used)

        self.chk_subs = QCheckBox("Agregar subtítulos (Whisper)")
        self.chk_subs.setChecked(True)
        opts_layout.addWidget(self.chk_subs)

        self.chk_logo = QCheckBox("Agregar logo (PNG)")
        self.chk_logo.setChecked(True)
        opts_layout.addWidget(self.chk_logo)

        self.chk_delete_base = QCheckBox("Borrar videos base al terminar (limpiar output)")
        self.chk_delete_base.setChecked(True)
        opts_layout.addWidget(self.chk_delete_base)

        self.vol_slider, self.vol_label = self._slider_row(opts_layout, "Volumen música", "12%", 0, 40, 12)
        self.reverb_slider, self.reverb_label = self._slider_row(opts_layout, "Reverb intensidad", "30%", 0, 100, 30)
        self.delay_slider, self.delay_label = self._slider_row(opts_layout, "Reverb delay", "0.08s", 0, 200, 80)

        top.addWidget(cfg, 2)
        top.addWidget(opts, 2)
        layout.addLayout(top)

        controls = QHBoxLayout()
        controls.setSpacing(10)

        self.btn_start = QPushButton("▶ GENERAR TODO (1 CLICK)")
        self.btn_start.setObjectName("start")
        self.btn_start.setMinimumHeight(46)

        self.btn_stop = QPushButton("⛔ DETENER")
        self.btn_stop.setObjectName("stop")
        self.btn_stop.setMinimumHeight(46)
        self.btn_stop.setEnabled(False)

        self.btn_open_output = QPushButton("📁 Abrir carpeta FINAL")
        self.btn_open_output.setMinimumHeight(46)
        self.btn_open_output.clicked.connect(self.open_output_folder_final)

        self.lbl_status = QLabel("Listo.")
        self.lbl_remaining = QLabel("Audios restantes: —")

        controls.addWidget(self.btn_start)
        controls.addWidget(self.btn_stop)
        controls.addStretch(1)
        controls.addWidget(self.lbl_remaining)
        controls.addSpacing(12)
        controls.addWidget(self.btn_open_output)
        layout.addLayout(controls)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        splitter = QSplitter(Qt.Horizontal)

        preview_box = QGroupBox("🎥 Mini preview (FINAL)")
        preview_layout = QVBoxLayout(preview_box)
        preview_layout.setSpacing(10)

        self.video_widget = QVideoWidget()
        self.video_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        preview_layout.addWidget(self.video_widget, 1)

        preview_controls = QHBoxLayout()
        self.btn_play = QPushButton("▶")
        self.btn_pause = QPushButton("⏸")
        self.btn_stop_preview = QPushButton("⏹")
        self.btn_play.clicked.connect(self.play_preview)
        self.btn_pause.clicked.connect(self.pause_preview)
        self.btn_stop_preview.clicked.connect(self.stop_preview)

        self.lbl_now = QLabel("—")
        self.lbl_now.setObjectName("hint")
        self.lbl_now.setWordWrap(True)

        preview_controls.addWidget(self.btn_play)
        preview_controls.addWidget(self.btn_pause)
        preview_controls.addWidget(self.btn_stop_preview)
        preview_controls.addSpacing(10)
        preview_controls.addWidget(self.lbl_now, 1)
        preview_layout.addLayout(preview_controls)

        self.player = QMediaPlayer(self)
        self.audio_out = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_out)
        self.player.setVideoOutput(self.video_widget)
        self.audio_out.setVolume(0.8)

        splitter.addWidget(preview_box)

        right_box = QWidget()
        right_layout = QVBoxLayout(right_box)
        right_layout.setSpacing(10)

        vids_group = QGroupBox("🎞️ Videos FINAL (doble click para preview)")
        vids_layout = QVBoxLayout(vids_group)
        self.list_final = QListWidget()
        self.list_final.itemDoubleClicked.connect(self.load_selected_video_preview)
        vids_layout.addWidget(self.list_final)
        right_layout.addWidget(vids_group, 1)

        log_group = QGroupBox("📄 Log")
        log_layout = QVBoxLayout(log_group)
        self.logbox = QTextEdit()
        self.logbox.setReadOnly(True)
        self.logbox.setPlaceholderText("Aquí verás el log del proceso...")
        log_layout.addWidget(self.logbox)
        right_layout.addWidget(log_group, 1)

        splitter.addWidget(right_box)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 2)

        layout.addWidget(splitter, 1)

        self.btn_start.clicked.connect(self.start_pipeline)
        self.btn_stop.clicked.connect(self.stop_pipeline)

        return page

    # -------------------------
    # TAB 2: ESTILO
    # -------------------------
    def _build_tab_subs_style(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        opts = QGroupBox("🎨 Estilo de subtítulos + logo (se usa en el 1-click y en subtitular carpeta)")
        opts_layout = QVBoxLayout(opts)
        opts_layout.setSpacing(10)

        row_preset = QHBoxLayout()
        row_preset.addWidget(QLabel("Preset:"))
        self.cmb_preset = QComboBox()
        self.cmb_preset.addItem("— Personalizado —")
        for k in PRESETS.keys():
            self.cmb_preset.addItem(k)
        self.btn_apply_preset = QPushButton("Aplicar")
        self.btn_apply_preset.clicked.connect(self.apply_selected_preset)
        row_preset.addWidget(self.cmb_preset, 1)
        row_preset.addWidget(self.btn_apply_preset)
        opts_layout.addLayout(row_preset)

        row_font = QHBoxLayout()
        row_font.addWidget(QLabel("Fuente:"))
        self.cmb_font = QComboBox()
        self.cmb_font.setMinimumWidth(240)
        self.cmb_font.addItems(QFontDatabase.families())
        row_font.addWidget(self.cmb_font, 1)
        opts_layout.addLayout(row_font)

        row_sizes = QHBoxLayout()
        row_sizes.addWidget(QLabel("Tamaño:"))
        self.spin_font_size = QSpinBox()
        self.spin_font_size.setRange(12, 140)
        self.spin_font_size.setValue(72)
        row_sizes.addWidget(self.spin_font_size)

        row_sizes.addSpacing(12)
        row_sizes.addWidget(QLabel("Borde:"))
        self.spin_outline = QSpinBox()
        self.spin_outline.setRange(0, 16)
        self.spin_outline.setValue(6)
        row_sizes.addWidget(self.spin_outline)

        row_sizes.addSpacing(12)
        row_sizes.addWidget(QLabel("Sombra:"))
        self.spin_shadow = QSpinBox()
        self.spin_shadow.setRange(0, 16)
        self.spin_shadow.setValue(2)
        row_sizes.addWidget(self.spin_shadow)

        row_sizes.addStretch(1)
        opts_layout.addLayout(row_sizes)

        row_color = QHBoxLayout()
        row_color.addWidget(QLabel("Color texto:"))
        self.btn_color = QPushButton("Elegir…")
        self._sub_color = QColor(255, 255, 255)
        self.btn_color.clicked.connect(self.pick_sub_color)
        self.lbl_color_preview = QLabel("⬤")
        self.lbl_color_preview.setStyleSheet("color: #FFFFFF; font-size: 18px;")
        row_color.addWidget(self.btn_color)
        row_color.addWidget(self.lbl_color_preview)
        row_color.addStretch(1)
        opts_layout.addLayout(row_color)

        row_high = QHBoxLayout()
        self.chk_word_by_word = QCheckBox("Palabra por palabra (highlight)")
        self.chk_word_by_word.setChecked(False)
        self.chk_word_by_word.stateChanged.connect(self.update_highlight_controls)
        row_high.addWidget(self.chk_word_by_word)

        row_high.addSpacing(12)
        row_high.addWidget(QLabel("Modo:"))
        self.cmb_hi_mode = QComboBox()
        self.cmb_hi_mode.addItems([
            "A) Resaltado palabra (estable)",
            "B) Resaltado fuerte (más impacto)",
            "C) Karaoke fluido (suave)"
        ])
        row_high.addWidget(self.cmb_hi_mode, 1)

        row_high.addSpacing(12)
        row_high.addWidget(QLabel("Color highlight:"))
        self.btn_hi_color = QPushButton("Elegir…")
        self._hi_color = QColor(255, 209, 0)
        self.btn_hi_color.clicked.connect(self.pick_hi_color)
        self.lbl_hi_preview = QLabel("⬤")
        self.lbl_hi_preview.setStyleSheet(f"color: {self._hi_color.name()}; font-size: 18px;")
        row_high.addWidget(self.btn_hi_color)
        row_high.addWidget(self.lbl_hi_preview)
        row_high.addStretch(1)
        opts_layout.addLayout(row_high)

        row_anim = QHBoxLayout()
        row_anim.addWidget(QLabel("Animación:"))
        self.cmb_anim = QComboBox()
        self.cmb_anim.addItems(["ninguna", "fade", "pop"])
        row_anim.addWidget(self.cmb_anim)
        row_anim.addStretch(1)
        opts_layout.addLayout(row_anim)

        row_pos = QHBoxLayout()
        row_pos.addWidget(QLabel("Posición subtítulos:"))
        self.cmb_pos = QComboBox()
        self.cmb_pos.addItems(["abajo", "centro", "arriba", "custom"])
        self.cmb_pos.currentTextChanged.connect(self.update_pos_controls)
        row_pos.addWidget(self.cmb_pos)
        row_pos.addStretch(1)
        opts_layout.addLayout(row_pos)

        self.pos_x_slider, self.pos_x_label = self._slider_row(opts_layout, "X (custom)", "540", 0, 4000, 540)
        self.pos_y_slider, self.pos_y_label = self._slider_row(opts_layout, "Y (custom)", "1700", 0, 4000, 1700)
        self.pos_x_slider.valueChanged.connect(lambda v: self.pos_x_label.setText(str(v)))
        self.pos_y_slider.valueChanged.connect(lambda v: self.pos_y_label.setText(str(v)))

        wm_group = QGroupBox("💧 Logo (PNG)")
        wm_layout = QVBoxLayout(wm_group)
        wm_layout.setSpacing(10)

        row_img = QHBoxLayout()
        row_img.addWidget(QLabel("Imagen PNG:"))
        self.wm_img = QLineEdit("")
        btn_img = QPushButton("Elegir…")
        btn_img.clicked.connect(lambda: self.pick_file(self.wm_img, "PNG (*.png)"))
        row_img.addWidget(self.wm_img, 1)
        row_img.addWidget(btn_img)
        wm_layout.addLayout(row_img)

        row_wm2 = QHBoxLayout()
        row_wm2.addWidget(QLabel("Opacidad:"))
        self.wm_opacity = QSlider(Qt.Horizontal)
        self.wm_opacity.setMinimum(0)
        self.wm_opacity.setMaximum(100)
        self.wm_opacity.setValue(85)
        self.wm_opacity_lbl = QLabel("85%")
        self.wm_opacity_lbl.setObjectName("hint")
        self.wm_opacity.valueChanged.connect(lambda v: self.wm_opacity_lbl.setText(f"{v}%"))
        row_wm2.addWidget(self.wm_opacity, 1)
        row_wm2.addWidget(self.wm_opacity_lbl)
        wm_layout.addLayout(row_wm2)

        row_wm3 = QHBoxLayout()
        row_wm3.addWidget(QLabel("Posición logo:"))
        self.wm_pos = QComboBox()
        for label, code in WM_POS_ITEMS:
            self.wm_pos.addItem(label, code)
        row_wm3.addWidget(self.wm_pos)
        row_wm3.addStretch(1)
        wm_layout.addLayout(row_wm3)

        opts_layout.addWidget(wm_group)
        layout.addWidget(opts, 1)

        self.update_pos_controls(self.cmb_pos.currentText())
        self.update_highlight_controls()
        return page

    # -------------------------
    # TAB 3: SUBTITULAR CARPETA
    # -------------------------
    def _build_tab_subs_only(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        box = QGroupBox("📝 Subtitular videos de una carpeta (usa el estilo del tab 'Estilo')")
        box_l = QVBoxLayout(box)
        box_l.setSpacing(10)

        self.only_in_videos = self._path_row(box_l, "Carpeta de videos:", "videos_a_subtitular")
        self.only_out_final = self._path_row(box_l, "Carpeta salida FINAL:", "output_final")

        row = QHBoxLayout()
        self.only_chk_subs = QCheckBox("Agregar subtítulos (Whisper)")
        self.only_chk_subs.setChecked(True)
        self.only_chk_logo = QCheckBox("Agregar logo (PNG)")
        self.only_chk_logo.setChecked(True)

        row.addWidget(self.only_chk_subs)
        row.addSpacing(12)
        row.addWidget(self.only_chk_logo)
        row.addStretch(1)

        self.only_btn_start = QPushButton("▶ SUBTITULAR CARPETA")
        self.only_btn_start.setMinimumHeight(42)
        self.only_btn_stop = QPushButton("⛔ DETENER")
        self.only_btn_stop.setMinimumHeight(42)
        self.only_btn_stop.setEnabled(False)

        row.addWidget(self.only_btn_start)
        row.addWidget(self.only_btn_stop)

        box_l.addLayout(row)

        self.only_progress = QProgressBar()
        self.only_progress.setValue(0)
        box_l.addWidget(self.only_progress)

        self.only_log = QTextEdit()
        self.only_log.setReadOnly(True)
        self.only_log.setPlaceholderText("Aquí verás el log de subtitular carpeta…")
        box_l.addWidget(self.only_log, 1)

        layout.addWidget(box, 1)

        self.only_btn_start.clicked.connect(self.start_subs_only)
        self.only_btn_stop.clicked.connect(self.stop_pipeline)

        return page

    # -------------------------
    # HELPERS UI
    # -------------------------
    def _path_row(self, parent_layout, label, default_value):
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(QLabel(label))
        edit = QLineEdit(default_value)
        btn = QPushButton("Elegir…")
        btn.clicked.connect(lambda: self.pick_folder(edit))
        row.addWidget(edit, 1)
        row.addWidget(btn)
        parent_layout.addLayout(row)
        return edit

    def _slider_row(self, parent_layout, title, initial_text, mn, mx, val):
        wrap = QVBoxLayout()
        top = QHBoxLayout()
        lbl = QLabel(title)
        val_lbl = QLabel(initial_text)
        val_lbl.setObjectName("hint")
        top.addWidget(lbl)
        top.addStretch(1)
        top.addWidget(val_lbl)
        wrap.addLayout(top)

        s = QSlider(Qt.Horizontal)
        s.setMinimum(mn)
        s.setMaximum(mx)
        s.setValue(val)
        wrap.addWidget(s)
        parent_layout.addLayout(wrap)
        return s, val_lbl

    def update_pos_controls(self, mode: str):
        is_custom = (mode == "custom")
        self.pos_x_slider.setEnabled(is_custom)
        self.pos_y_slider.setEnabled(is_custom)

    def update_highlight_controls(self):
        enabled = self.chk_word_by_word.isChecked()
        self.cmb_hi_mode.setEnabled(enabled)
        self.btn_hi_color.setEnabled(enabled)

    def pick_folder(self, line_edit):
        d = QFileDialog.getExistingDirectory(self, "Selecciona carpeta", line_edit.text() or os.getcwd())
        if d:
            line_edit.setText(d)

    def pick_file(self, line_edit, filter_str):
        f, _ = QFileDialog.getOpenFileName(self, "Selecciona archivo", line_edit.text() or os.getcwd(), filter_str)
        if f:
            line_edit.setText(f)

    def open_output_folder_final(self):
        outdir = self.out_final.text().strip()
        if not outdir:
            return
        outdir = os.path.abspath(outdir)
        asegurar_carpeta(outdir)
        QDesktopServices.openUrl(QUrl.fromLocalFile(outdir))

    # -------------------------
    # PREVIEW
    # -------------------------
    def load_video(self, path: str):
        if not path or not os.path.exists(path):
            return
        self.lbl_now.setText(os.path.basename(path))
        self.player.setSource(QUrl.fromLocalFile(os.path.abspath(path)))
        self.player.play()

    def load_selected_video_preview(self, item: QListWidgetItem):
        path = item.data(Qt.UserRole)
        self.load_video(path)

    def play_preview(self):
        self.player.play()

    def pause_preview(self):
        self.player.pause()

    def stop_preview(self):
        self.player.stop()

    # -------------------------
    # ESTILO: COLORES / PRESETS
    # -------------------------
    def pick_sub_color(self):
        c = QColorDialog.getColor(self._sub_color, self, "Elegir color de subtítulo")
        if c.isValid():
            self._sub_color = c
            self.lbl_color_preview.setStyleSheet(f"color: {c.name()}; font-size: 18px;")
            self.cmb_preset.setCurrentText("— Personalizado —")

    def pick_hi_color(self):
        c = QColorDialog.getColor(self._hi_color, self, "Elegir color de highlight")
        if c.isValid():
            self._hi_color = c
            self.lbl_hi_preview.setStyleSheet(f"color: {c.name()}; font-size: 18px;")
            self.cmb_preset.setCurrentText("— Personalizado —")

    def apply_selected_preset(self):
        name = self.cmb_preset.currentText()
        if name not in PRESETS:
            return
        p = PRESETS[name]

        self.cmb_font.setCurrentText(first_existing_font(p["fonts"]))
        self.spin_font_size.setValue(int(p["size"]))
        self.spin_outline.setValue(int(p["outline"]))
        self.spin_shadow.setValue(int(p["shadow"]))
        self.cmb_anim.setCurrentText(p["anim"])
        self.cmb_pos.setCurrentText(p["pos"])
        self.pos_x_slider.setValue(int(p["x"]))
        self.pos_y_slider.setValue(int(p["y"]))

        self._sub_color = QColor(p["color"])
        self.lbl_color_preview.setStyleSheet(f"color: {self._sub_color.name()}; font-size: 18px;")

        self._hi_color = QColor(p["highlight"])
        self.lbl_hi_preview.setStyleSheet(f"color: {self._hi_color.name()}; font-size: 18px;")

        self.chk_word_by_word.setChecked(True)
        self.cmb_hi_mode.setCurrentIndex(0)
        self.update_highlight_controls()

    # -------------------------
    # LOG
    # -------------------------
    def append_log(self, msg: str):
        self.logbox.append(msg)

    def append_only_log(self, msg: str):
        self.only_log.append(msg)

    # -------------------------
    # ARRANQUES
    # -------------------------
    def _collect_style(self):
        fuente = self.cmb_font.currentText().strip() or "Arial"
        tam = int(self.spin_font_size.value())
        outline = int(self.spin_outline.value())
        shadow = int(self.spin_shadow.value())
        anim = self.cmb_anim.currentText().strip()
        pos_mode = self.cmb_pos.currentText().strip()
        pos_x = int(self.pos_x_slider.value())
        pos_y = int(self.pos_y_slider.value())
        usar_high = self.chk_word_by_word.isChecked()

        hi_mode_text = self.cmb_hi_mode.currentText()
        if hi_mode_text.startswith("A"):
            hi_mode = "A"
        elif hi_mode_text.startswith("B"):
            hi_mode = "B"
        else:
            hi_mode = "C"

        wm_img = self.wm_img.text().strip()
        wm_op = self.wm_opacity.value() / 100.0
        wm_pos = self.wm_pos.currentData() or "br"

        return fuente, tam, outline, shadow, anim, pos_mode, pos_x, pos_y, usar_high, hi_mode, wm_img, wm_op, wm_pos

    def start_pipeline(self):
        self.save_settings()

        aud_dir = self.in_audios.text().strip()
        vid_dir = self.in_videos.text().strip()
        mus_dir = self.in_musica.text().strip()
        out_base = self.in_salida.text().strip()
        out_final = self.out_final.text().strip()

        if not aud_dir or not vid_dir or not out_base or not out_final:
            QMessageBox.warning(self, "Falta configuración", "Selecciona carpetas de audios, videos y salida.")
            return

        audios = listar_archivos(aud_dir, EXT_AUDIOS)
        if not audios:
            QMessageBox.warning(self, "Sin audios", "No se encontraron audios en la carpeta.")
            return

        cantidad = int(self.spin_cantidad.value())
        evitar = self.chk_no_repeat.isChecked()
        usar_reverb = self.chk_reverb.isChecked()
        mover_usados = self.chk_move_used.isChecked()
        borrar_base = self.chk_delete_base.isChecked()
        aplicar_subs = self.chk_subs.isChecked()
        aplicar_logo = self.chk_logo.isChecked()

        vol_mus = self.vol_slider.value() / 100.0
        reverb_vol = self.reverb_slider.value() / 100.0
        delay_s = self.delay_slider.value() / 1000.0
        self.vol_label.setText(f"{int(vol_mus * 100)}%")
        self.reverb_label.setText(f"{int(reverb_vol * 100)}%")
        self.delay_label.setText(f"{delay_s:.2f}s")

        (fuente, tam, outline, shadow, anim, pos_mode, pos_x, pos_y,
         usar_high, hi_mode, wm_img, wm_op, wm_pos) = self._collect_style()

        self.progress.setValue(0)
        self.logbox.clear()
        self.list_final.clear()
        self.lbl_status.setText("Iniciando...")
        self.lbl_remaining.setText("Audios restantes: —")
        self.player.stop()
        self.lbl_now.setText("—")

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)

        self.worker = PipelineWorker(
            carpeta_audios=aud_dir,
            carpeta_videos=vid_dir,
            carpeta_musica=mus_dir,
            carpeta_salida_base=out_base,
            carpeta_salida_final=out_final,
            cantidad_videos=cantidad,
            volumen_musica=vol_mus,
            fade_out=2.0,
            usar_reverb=usar_reverb,
            reverb_delay=delay_s,
            reverb_vol=reverb_vol,
            evitar_repetidos=evitar,
            mover_a_usados=mover_usados,
            borrar_video_base=borrar_base,
            aplicar_subtitulos=aplicar_subs,
            aplicar_logo=aplicar_logo,

            idioma="es",
            fuente=fuente,
            tamano=tam,
            color_texto=self._sub_color,
            highlight_color=self._hi_color,
            usar_highlight=usar_high,
            highlight_mode=hi_mode,
            outline=outline,
            shadow=shadow,
            animacion=anim,
            pos_mode=pos_mode,
            pos_x=pos_x,
            pos_y=pos_y,

            watermark_image=wm_img,
            watermark_opacity=wm_op,
            watermark_pos=wm_pos,
        )

        self.worker.log.connect(self.append_log)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.status.connect(self.lbl_status.setText)
        self.worker.remaining.connect(lambda n: self.lbl_remaining.setText(f"Audios restantes: {n}"))
        self.worker.created.connect(self.on_created_final)
        self.worker.finished_ok.connect(self.on_done_ok)
        self.worker.finished_fail.connect(self.on_done_fail)
        self.worker.start()

    def start_subs_only(self):
        self.save_settings()

        in_dir = self.only_in_videos.text().strip()
        out_final = self.only_out_final.text().strip()
        if not in_dir or not out_final:
            QMessageBox.warning(self, "Falta configuración", "Selecciona carpeta de videos y salida final.")
            return

        vids = listar_archivos(in_dir, EXT_VIDEOS)
        if not vids:
            QMessageBox.warning(self, "Sin videos", "No se encontraron videos en la carpeta.")
            return

        aplicar_subs = self.only_chk_subs.isChecked()
        aplicar_logo = self.only_chk_logo.isChecked()

        (fuente, tam, outline, shadow, anim, pos_mode, pos_x, pos_y,
         usar_high, hi_mode, wm_img, wm_op, wm_pos) = self._collect_style()

        self.only_progress.setValue(0)
        self.only_log.clear()
        self.lbl_status.setText("Subtitulando carpeta...")
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.only_btn_start.setEnabled(False)
        self.only_btn_stop.setEnabled(True)

        self.worker = SubsOnlyWorker(
            carpeta_videos_in=in_dir,
            carpeta_salida_final=out_final,
            aplicar_subtitulos=aplicar_subs,
            aplicar_logo=aplicar_logo,

            idioma="es",
            fuente=fuente,
            tamano=tam,
            color_texto=self._sub_color,
            highlight_color=self._hi_color,
            usar_highlight=usar_high,
            highlight_mode=hi_mode,
            outline=outline,
            shadow=shadow,
            animacion=anim,
            pos_mode=pos_mode,
            pos_x=pos_x,
            pos_y=pos_y,

            watermark_image=wm_img,
            watermark_opacity=wm_op,
            watermark_pos=wm_pos,
        )

        self.worker.log.connect(self.append_only_log)
        self.worker.progress.connect(self.only_progress.setValue)
        self.worker.status.connect(self.lbl_status.setText)
        self.worker.remaining.connect(lambda n: None)
        self.worker.created.connect(self.on_created_final)
        self.worker.finished_ok.connect(self.on_done_ok)
        self.worker.finished_fail.connect(self.on_done_fail)
        self.worker.start()

    def stop_pipeline(self):
        if self.worker:
            self.worker.request_stop()
            self.append_log("⏳ Solicitando detención... (terminará el archivo actual y se detendrá)")
            self.append_only_log("⏳ Solicitando detención... (terminará el archivo actual y se detendrá)")
        self.btn_stop.setEnabled(False)
        self.only_btn_stop.setEnabled(False)

    # -------------------------
    # CALLBACKS
    # -------------------------
    def on_created_final(self, path: str):
        it = QListWidgetItem(os.path.basename(path))
        it.setData(Qt.UserRole, path)
        self.list_final.addItem(it)
        self.load_video(path)

    def on_done_ok(self):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.only_btn_start.setEnabled(True)
        self.only_btn_stop.setEnabled(False)
        self.lbl_status.setText("Listo.")
        self.append_log("\n✨ Proceso completado.")
        self.append_only_log("\n✨ Proceso completado.")

    def on_done_fail(self, msg: str):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.only_btn_start.setEnabled(True)
        self.only_btn_stop.setEnabled(False)
        self.lbl_status.setText("Error.")
        QMessageBox.critical(self, "Error", msg)
        self.append_log(msg)
        self.append_only_log(msg)

    # -------------------------
    # SETTINGS
    # -------------------------
    def save_settings(self):
        s = self.settings
        s.setValue("audios", self.in_audios.text())
        s.setValue("videos", self.in_videos.text())
        s.setValue("musica", self.in_musica.text())
        s.setValue("out_base", self.in_salida.text())
        s.setValue("out_final", self.out_final.text())

        s.setValue("cantidad", self.spin_cantidad.value())
        s.setValue("no_repeat", self.chk_no_repeat.isChecked())
        s.setValue("reverb", self.chk_reverb.isChecked())
        s.setValue("move_used", self.chk_move_used.isChecked())
        s.setValue("delete_base", self.chk_delete_base.isChecked())
        s.setValue("apply_subs", self.chk_subs.isChecked())
        s.setValue("apply_logo", self.chk_logo.isChecked())

        s.setValue("vol", self.vol_slider.value())
        s.setValue("reverb_vol", self.reverb_slider.value())
        s.setValue("reverb_delay", self.delay_slider.value())

        s.setValue("font", self.cmb_font.currentText())
        s.setValue("font_size", self.spin_font_size.value())
        s.setValue("outline", self.spin_outline.value())
        s.setValue("shadow", self.spin_shadow.value())
        s.setValue("anim", self.cmb_anim.currentText())
        s.setValue("pos_mode", self.cmb_pos.currentText())
        s.setValue("pos_x", self.pos_x_slider.value())
        s.setValue("pos_y", self.pos_y_slider.value())
        s.setValue("color", self._sub_color.name())
        s.setValue("hi_color", self._hi_color.name())
        s.setValue("word_by_word", self.chk_word_by_word.isChecked())
        s.setValue("hi_mode", self.cmb_hi_mode.currentIndex())
        s.setValue("preset", self.cmb_preset.currentText())

        s.setValue("wm_img", self.wm_img.text())
        s.setValue("wm_op", self.wm_opacity.value())
        s.setValue("wm_pos", self.wm_pos.currentData() or "br")

        s.setValue("only_in_videos", self.only_in_videos.text())
        s.setValue("only_out_final", self.only_out_final.text())
        s.setValue("only_apply_subs", self.only_chk_subs.isChecked())
        s.setValue("only_apply_logo", self.only_chk_logo.isChecked())

    def load_settings(self):
        s = self.settings
        self.in_audios.setText(s.value("audios", self.in_audios.text()))
        self.in_videos.setText(s.value("videos", self.in_videos.text()))
        self.in_musica.setText(s.value("musica", self.in_musica.text()))
        self.in_salida.setText(s.value("out_base", self.in_salida.text()))
        self.out_final.setText(s.value("out_final", self.out_final.text()))

        self.spin_cantidad.setValue(int(s.value("cantidad", self.spin_cantidad.value())))
        self.chk_no_repeat.setChecked(s.value("no_repeat", True) in [True, "true", "True", 1, "1"])
        self.chk_reverb.setChecked(s.value("reverb", True) in [True, "true", "True", 1, "1"])
        self.chk_move_used.setChecked(s.value("move_used", True) in [True, "true", "True", 1, "1"])
        self.chk_delete_base.setChecked(s.value("delete_base", True) in [True, "true", "True", 1, "1"])
        self.chk_subs.setChecked(s.value("apply_subs", True) in [True, "true", "True", 1, "1"])
        self.chk_logo.setChecked(s.value("apply_logo", True) in [True, "true", "True", 1, "1"])

        self.vol_slider.setValue(int(s.value("vol", self.vol_slider.value())))
        self.reverb_slider.setValue(int(s.value("reverb_vol", self.reverb_slider.value())))
        self.delay_slider.setValue(int(s.value("reverb_delay", self.delay_slider.value())))

        saved_font = s.value("font", "")
        if saved_font and saved_font in QFontDatabase.families():
            self.cmb_font.setCurrentText(saved_font)

        self.spin_font_size.setValue(int(s.value("font_size", self.spin_font_size.value())))
        self.spin_outline.setValue(int(s.value("outline", self.spin_outline.value())))
        self.spin_shadow.setValue(int(s.value("shadow", self.spin_shadow.value())))

        anim = s.value("anim", self.cmb_anim.currentText())
        if anim in ["ninguna", "fade", "pop"]:
            self.cmb_anim.setCurrentText(anim)

        pos_mode = s.value("pos_mode", self.cmb_pos.currentText())
        if pos_mode in ["abajo", "centro", "arriba", "custom"]:
            self.cmb_pos.setCurrentText(pos_mode)

        self.pos_x_slider.setValue(int(s.value("pos_x", self.pos_x_slider.value())))
        self.pos_y_slider.setValue(int(s.value("pos_y", self.pos_y_slider.value())))

        color_hex = s.value("color", "#ffffff")
        self._sub_color = QColor(color_hex)
        self.lbl_color_preview.setStyleSheet(f"color: {self._sub_color.name()}; font-size: 18px;")

        hi_hex = s.value("hi_color", "#ffd100")
        self._hi_color = QColor(hi_hex)
        self.lbl_hi_preview.setStyleSheet(f"color: {self._hi_color.name()}; font-size: 18px;")

        self.chk_word_by_word.setChecked(s.value("word_by_word", False) in [True, "true", "True", 1, "1"])
        hi_mode_idx = int(s.value("hi_mode", 0))
        if 0 <= hi_mode_idx <= 2:
            self.cmb_hi_mode.setCurrentIndex(hi_mode_idx)

        preset = s.value("preset", "— Personalizado —")
        if preset in PRESETS:
            self.cmb_preset.setCurrentText(preset)
        else:
            self.cmb_preset.setCurrentText("— Personalizado —")

        self.wm_img.setText(s.value("wm_img", ""))
        self.wm_opacity.setValue(int(s.value("wm_op", 85)))

        wm_code = s.value("wm_pos", "br")
        idx = self.wm_pos.findData(wm_code)
        if idx >= 0:
            self.wm_pos.setCurrentIndex(idx)

        self.only_in_videos.setText(s.value("only_in_videos", self.only_in_videos.text()))
        self.only_out_final.setText(s.value("only_out_final", self.only_out_final.text()))
        self.only_chk_subs.setChecked(s.value("only_apply_subs", True) in [True, "true", "True", 1, "1"])
        self.only_chk_logo.setChecked(s.value("only_apply_logo", True) in [True, "true", "True", 1, "1"])

        self.update_pos_controls(self.cmb_pos.currentText())
        self.update_highlight_controls()

    def closeEvent(self, event):
        try:
            self.save_settings()
        except Exception:
            pass
        super().closeEvent(event)
