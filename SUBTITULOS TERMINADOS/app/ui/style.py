# app/ui/style.py

APP_STYLE = """
/* ===========================
   VARS (Implicit)
   Background: #1e1e2e (Deep Slate)
   Surface:    #2a2a3c (Lighter Slate)
   Primary:    #7aa2f7 (Soft Blue)
   Accent:     #bb9af7 (Soft Violet)
   Text:       #c0caf5 (Soft White)
   Success:    #9ece6a (Green)
   Error:      #f7768e (Red)
=========================== */

/* ===========================
   BASE
=========================== */

QWidget {
    background-color: #1e1e2e;
    color: #c0caf5;
    font-family: 'Segoe UI', 'Inter', sans-serif;
    font-size: 14px;
}

/* ===========================
   LABELS
=========================== */

QLabel {
    color: #c0caf5;
    font-weight: 500;
}

QLabel#hint {
    color: #7aa2f7; /* Primary Blue for hints */
    font-size: 12px;
    font-style: italic;
}

QLabel#title {
    font-size: 18px;
    font-weight: bold;
    color: #ffffff;
}

/* ===========================
   BUTTONS
=========================== */

QPushButton {
    background-color: #2a2a3c;
    color: #c0caf5;
    border: 1px solid #3b3b52;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #3b3b52;
    border-color: #7aa2f7;
    color: #ffffff;
}

QPushButton:pressed {
    background-color: #7aa2f7;
    color: #1e1e2e;
}

QPushButton:disabled {
    color: #565f89;
    border-color: #2a2a3c;
    background-color: #242436;
}

/* Main Action Button (Generate) */
QPushButton#start {
    background-color: #7aa2f7;
    color: #1e1e2e;
    font-size: 15px;
    border: none;
}

QPushButton#start:hover {
    background-color: #89b4fa;
}

QPushButton#start:pressed {
    background-color: #6a92d7;
}

/* Stop Button */
QPushButton#stop {
    background-color: #f7768e;
    color: #1e1e2e;
    border: none;
}

QPushButton#stop:hover {
    background-color: #ff8f9e;
}

/* ===========================
   INPUTS & LISTS
=========================== */

QLineEdit, QTextEdit, QListWidget {
    background-color: #181825;
    border: 1px solid #3b3b52;
    border-radius: 8px;
    padding: 8px;
    color: #ffffff;
    selection-background-color: #7aa2f7;
    selection-color: #1e1e2e;
}

QLineEdit:focus, QTextEdit:focus, QListWidget:focus {
    border: 1px solid #7aa2f7;
    background-color: #1e1e2e;
}

QListWidget::item {
    padding: 8px;
    border-bottom: 1px solid #2a2a3c;
}

QListWidget::item:selected {
    background-color: #2a2a3c;
    color: #7aa2f7;
    border-left: 3px solid #7aa2f7;
}

/* ===========================
   COMBO / SPIN / SLIDER
=========================== */

QComboBox, QSpinBox {
    background-color: #2a2a3c;
    border: 1px solid #3b3b52;
    border-radius: 6px;
    padding: 6px;
    min-height: 20px;
}

QComboBox:hover, QSpinBox:hover {
    border-color: #7aa2f7;
}

QComboBox::drop-down {
    border: none;
    background: transparent;
    width: 20px;
}

QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 5px solid #c0caf5;
    margin-right: 6px;
}

QSlider::groove:horizontal {
    height: 6px;
    background: #181825;
    border-radius: 3px;
}

QSlider::sub-page:horizontal {
    background: #7aa2f7;
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #ffffff;
    width: 14px;
    height: 14px;
    margin: -4px 0;
    border-radius: 7px;
    box-shadow: 0 0 4px rgba(0,0,0,0.3);
}

QSlider::handle:horizontal:hover {
    background: #bb9af7;
    transform: scale(1.1);
}

/* ===========================
   GROUP BOX
=========================== */

QGroupBox {
    border: 1px solid #3b3b52;
    border-radius: 10px;
    margin-top: 1.5em; /* Leave space for title */
    padding-top: 15px;
    background-color: #242436; /* Slightly lighter bg for groups */
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 5px;
    color: #7aa2f7;
    font-weight: bold;
    font-size: 13px;
    background-color: #1e1e2e; /* Match main background to cut line */
}

/* ===========================
   TABS
=========================== */

QTabWidget::pane {
    border: 1px solid #3b3b52;
    border-radius: 8px;
    background-color: #1e1e2e;
    top: -1px; /* Overlap with tab bar */
}

QTabBar::tab {
    background: #181825;
    color: #787c99;
    padding: 10px 20px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 4px;
    border: 1px solid #2a2a3c;
    border-bottom: none;
    font-weight: 600;
}

QTabBar::tab:hover {
    background: #2a2a3c;
    color: #c0caf5;
}

QTabBar::tab:selected {
    background: #1e1e2e; /* Same as pane */
    color: #7aa2f7;
    border-color: #3b3b52;
    border-bottom: 2px solid #7aa2f7; /* Visual connector */
}

/* ===========================
   PROGRESS BAR
=========================== */

QProgressBar {
    background-color: #181825;
    border: 1px solid #3b3b52;
    border-radius: 8px;
    text-align: center;
    color: #ffffff;
    font-weight: bold;
}

QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7aa2f7, stop:1 #bb9af7);
    border-radius: 7px;
}

/* ===========================
   SCROLLBAR
=========================== */

QScrollBar:vertical {
    background: #1e1e2e;
    width: 12px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #3b3b52;
    min-height: 20px;
    border-radius: 6px;
    margin: 2px;
}

QScrollBar::handle:vertical:hover {
    background: #565f89;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* ===========================
   CHECKBOX
=========================== */
QCheckBox {
    spacing: 8px;
    color: #c0caf5;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #565f89;
    background: #181825;
}

QCheckBox::indicator:hover {
    border-color: #7aa2f7;
}

QCheckBox::indicator:checked {
    background-color: #7aa2f7;
    border-color: #7aa2f7;
    image: url(:/qt/qml/root/check.png); /* No tenemos icono interno facil, confiamos en el check por defecto o estilo solido */
}

/* Hack para simular check */
QCheckBox::indicator:checked {
    background-color: #7aa2f7;
     /* Using a simple internal style or color to indicate checked if image invalid */
}

"""
