"""
Saql Studio  |  صقل ستوديو   v2
Gameplay + facecam clip enhancer for TikTok / Instagram / YouTube.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from PySide6.QtCore import (Qt, QThread, Signal, QTimer, QRectF, QPointF, QUrl, QSize,
                            QStandardPaths, QPropertyAnimation, Property, QEasingCurve)
from PySide6.QtGui import (QPainter, QPixmap, QColor, QPen, QFont, QIcon, QBrush,
                           QPainterPath, QDesktopServices, QLinearGradient, QRadialGradient,
                           QFontMetrics)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QComboBox, QListWidget, QListWidgetItem, QFileDialog, QFrame, QScrollArea,
    QDoubleSpinBox, QMessageBox, QDialog, QDialogButtonBox, QInputDialog, QLineEdit,
    QGridLayout, QSplitter, QStackedWidget, QAbstractButton, QStyledItemDelegate, QStyle,
    QGraphicsDropShadowEffect, QButtonGroup, QListView, QAbstractItemView,
)
from PySide6.QtGui import QShortcut, QKeySequence, QFontDatabase, QImage, QFontMetricsF
from PySide6.QtWidgets import (QPlainTextEdit, QColorDialog, QToolButton, QTableWidget,
                               QTableWidgetItem, QHeaderView)
from PySide6.QtGui import QTextLayout, QTextOption
import re
from PySide6.QtCore import QPoint
import hashlib

import engine as E
import facecam as FC
import captions as CAP

try:
    from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
    from PySide6.QtMultimediaWidgets import QVideoWidget
    HAVE_MM = True
except Exception:  # noqa
    HAVE_MM = False

APP_NAME = "VIBORY Studio"
APP_LATIN = "VIBORY Studio"
DATA_NAME = "Saql Studio"   # keeps your saved settings/presets from older versions
VERSION = "5.0"
VIDEO_EXT = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".m4v", ".ts"}

LUT_NAMES = {
    "WZ_Punch_TealOrange.cube": "وورزون حاد — Teal & Orange",
    "WZ_Vivid_Clean.cube": "زاهي ونظيف",
    "WZ_Tactical_Cold.cube": "بارد تكتيكي",
    "WZ_Night_Neon.cube": "ليلي نيون",
    "FaceCam_Warm_Skin.cube": "فيس كام — بشرة دافية",
}
COLOR_KEYS = ["lut", "lut_strength", "contrast", "brightness", "saturation", "gamma",
              "vibrance", "realism", "denoise", "sharpen"]

# --------------------------------------------------------------------------
# Theme
# --------------------------------------------------------------------------
ACCENT = "#E5101E"
ACCENT2 = "#FF4F5A"
DARKRED = "#5A0C12"
RING = "#1B1B1D"
GOOD = "#34D399"
BAD = "#FB7185"
QSS = f"""
* {{ color: #ECECEE; font-size: 13px; }}
QMainWindow, QDialog {{ background: #08080A; }}
QFrame#Panel {{ background: rgba(14, 14, 17, 0.90); border: 1px solid rgba(255,255,255,0.06);
               border-radius: 18px; }}
QFrame#Card {{ background: rgba(255,255,255,0.025); border: 1px solid rgba(255,255,255,0.06);
              border-radius: 14px; }}
QLabel#CardTitle {{ font-size: 14px; font-weight: 800; color: #FFFFFF; }}
QLabel#CardIcon {{ font-size: 15px; background: rgba(229,16,30,0.16); border-radius: 9px;
                  min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px; }}
QLabel#Muted {{ color: #8F8F98; font-size: 12px; }}
QLabel#Value {{ color: {ACCENT2}; font-weight: 700; min-width: 46px; }}
QLabel#Badge {{ border-radius: 11px; padding: 5px 12px; font-weight: 700; font-size: 12px; }}
QLabel#Hint {{ color: #B4B4BC; font-size: 12px; background: rgba(255,79,90,0.07);
              border: 1px solid rgba(255,79,90,0.18); border-radius: 9px; padding: 7px 9px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 1px; }}
QScrollBar::handle:vertical {{ background: rgba(255,255,255,0.12); border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: rgba(229,16,30,0.6); }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QPushButton {{ background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.09);
              border-radius: 10px; padding: 8px 14px; font-weight: 700; }}
QPushButton:hover {{ background: rgba(229,16,30,0.14); border-color: {ACCENT}; }}
QPushButton:pressed {{ background: rgba(229,16,30,0.25); }}
QPushButton:disabled {{ color: #5C5C64; background: rgba(255,255,255,0.02); border-color: rgba(255,255,255,0.04); }}
QPushButton#Primary {{ border: none; color: white; font-size: 15px; font-weight: 800;
    padding: 13px 30px; border-radius: 13px;
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {ACCENT}, stop:1 {ACCENT2}); }}
QPushButton#Primary:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #FF2433, stop:1 #FF6E77); }}
QPushButton#Primary:disabled {{ background: #1E1E22; color: #66666E; }}
QPushButton#Accent {{ background: rgba(229,16,30,0.18); border: 1px solid rgba(229,16,30,0.55); }}
QPushButton#Accent:hover {{ background: rgba(229,16,30,0.3); }}
QPushButton#Danger {{ background: rgba(251,113,133,0.12); border-color: rgba(251,113,133,0.45); color: {BAD}; }}
QPushButton#Step {{ background: rgba(255,255,255,0.035); border: 1px solid rgba(255,255,255,0.08);
    border-radius: 13px; padding: 10px 22px; font-size: 14px; font-weight: 800; color: #8F8F98; }}
QPushButton#Step:hover {{ color: #FFFFFF; border-color: {ACCENT}; }}
QPushButton#Step:checked {{ color: #FFFFFF; border: 1px solid {ACCENT};
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #8E0A13, stop:1 {ACCENT}); }}
QListWidget#Library::item {{ border-radius: 10px; padding: 4px; color: #D0D0D6; }}
QListWidget#Library::item:selected {{ background: rgba(229,16,30,0.22); border: 1px solid {ACCENT}; }}
QListWidget#Library::item:hover {{ background: rgba(255,255,255,0.05); }}
QFrame#Bubble {{ background: #141417; border: 1px solid {ACCENT}; border-radius: 16px; }}
QLabel#BubbleTitle {{ font-size: 16px; font-weight: 800; color: #FFFFFF; }}
QLabel#BubbleBody {{ font-size: 13px; color: #D0D0D6; }}
QFrame#Sidebar {{ background: rgba(14, 14, 17, 0.92); border: 1px solid rgba(255,255,255,0.06);
                 border-radius: 20px; }}
QToolButton#Nav {{ background: transparent; border: none; border-radius: 16px; color: #8F8F98;
                   font-size: 12px; font-weight: 800; padding: 8px 4px; }}
QToolButton#Nav:hover {{ background: rgba(255,255,255,0.05); color: #FFFFFF; }}
QToolButton#Nav:checked {{ color: #FFFFFF; border: 1px solid rgba(229,16,30,0.9);
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(229,16,30,0.55), stop:1 rgba(120,8,16,0.45)); }}
QLabel#PageTitle {{ font-size: 24px; font-weight: 900; color: #FFFFFF; }}
QLabel#CardArrow {{ color: #8F8F98; font-size: 13px; }}
QTableWidget {{ background: rgba(0,0,0,0.25); border: 1px solid rgba(255,255,255,0.07); border-radius: 10px;
               gridline-color: rgba(255,255,255,0.05); }}
QTableWidget::item {{ padding: 6px; }}
QTableWidget::item:selected {{ background: rgba(229,16,30,0.3); }}
QHeaderView::section {{ background: rgba(255,255,255,0.04); color: #8F8F98; border: none; padding: 6px;
                       font-weight: 800; }}
QPushButton#Chip {{ padding: 5px 11px; font-size: 12px; border-radius: 8px; }}
QPushButton#Seg {{ background: transparent; border: none; border-radius: 10px; padding: 8px 16px;
                  color: #8F8F98; font-weight: 800; }}
QPushButton#Seg:hover {{ color: #FFFFFF; }}
QPushButton#Seg:checked {{ color: #FFFFFF; background: rgba(229,16,30,0.28); }}
QComboBox, QLineEdit, QDoubleSpinBox {{ background: rgba(0,0,0,0.28); border: 1px solid rgba(255,255,255,0.08);
    border-radius: 9px; padding: 7px 10px; min-height: 20px; }}
QComboBox:hover, QLineEdit:hover, QDoubleSpinBox:hover {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{ background: #131316; border: 1px solid #2A2A2E;
    selection-background-color: {ACCENT}; outline: none; padding: 4px; }}
QSlider::groove:horizontal {{ height: 6px; background: rgba(255,255,255,0.08); border-radius: 3px; }}
QSlider::sub-page:horizontal {{ border-radius: 3px;
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {ACCENT}, stop:1 {ACCENT2}); }}
QSlider::add-page:horizontal {{ background: rgba(255,255,255,0.08); border-radius: 3px; }}
QSlider::handle:horizontal {{ background: #FFFFFF; width: 16px; height: 16px; margin: -6px 0;
    border-radius: 8px; border: 3px solid {ACCENT}; }}
QSlider::handle:horizontal:hover {{ border-color: {ACCENT2}; }}
QListWidget {{ background: transparent; border: none; outline: none; }}
QToolTip {{ background: #161619; color: #ECECEE; border: 1px solid #5A0C12; padding: 7px; border-radius: 6px; }}
QSplitter::handle {{ background: transparent; }}
"""


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def data_dir() -> Path:
    p = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or
             (Path.home() / ".saql_studio"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def fmt_time(sec: float) -> str:
    sec = max(0, sec)
    m, s = divmod(sec, 60)
    return f"{int(m)}:{s:04.1f}"


def pct(v):
    return f"{int(round(v * 100))}%"


def signed(v):
    return f"{v:+.2f}"


def glow(widget, color=ACCENT, radius=34, alpha=150):
    e = QGraphicsDropShadowEffect(widget)
    c = QColor(color)
    c.setAlpha(alpha)
    e.setColor(c)
    e.setBlurRadius(radius)
    e.setOffset(0, 4)
    widget.setGraphicsEffect(e)


def card(icon: str, title: str, subtitle: str = "", open_: bool = True) -> tuple[QFrame, QVBoxLayout]:
    """Card with a clickable header that folds/unfolds its content."""
    f = QFrame(objectName="Card")
    outer = QVBoxLayout(f)
    outer.setContentsMargins(14, 12, 14, 14)
    outer.setSpacing(10)
    head = QWidget()
    head.setCursor(Qt.PointingHandCursor)
    hl = QHBoxLayout(head)
    hl.setContentsMargins(0, 0, 0, 0)
    hl.setSpacing(10)
    ic = QLabel(icon, objectName="CardIcon")
    ic.setAlignment(Qt.AlignCenter)
    hl.addWidget(ic)
    col = QVBoxLayout()
    col.setSpacing(0)
    col.addWidget(QLabel(title, objectName="CardTitle"))
    if subtitle:
        sl = QLabel(subtitle, objectName="Muted")
        sl.setWordWrap(True)
        col.addWidget(sl)
    hl.addLayout(col, 1)
    arrow = QLabel("▾" if open_ else "◂", objectName="CardArrow")
    hl.addWidget(arrow)
    body = QWidget()
    lay = QVBoxLayout(body)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    outer.addWidget(head)
    outer.addWidget(body)
    body.setVisible(open_)

    def toggle(_e=None):
        body.setVisible(not body.isVisible())
        arrow.setText("▾" if body.isVisible() else "◂")
    head.mousePressEvent = toggle
    f.body = body
    return f, lay


def card_of(w):
    while w is not None and w.objectName() != "Card":
        w = w.parentWidget()
    return w


def emoji_icon(ch: str, size: int = 26) -> QIcon:
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    f = QFont()
    f.setPixelSize(int(size * 1.35))
    p.setFont(f)
    p.drawText(QRectF(0, 0, size * 2, size * 2), Qt.AlignCenter, ch)
    p.end()
    return QIcon(pm)


# --------------------------------------------------------------------------
# Fonts & text layers (rendered with Qt -> perfect Arabic shaping in any font)
# --------------------------------------------------------------------------
FONT_DIR = E.base_dir() / "fonts"
STICKER_DIR = E.base_dir() / "stickers"
BUNDLED_FONTS: list = []
SYSTEM_AR_FONTS: list = []


def load_fonts():
    fams = []
    if FONT_DIR.exists():
        for f in sorted(list(FONT_DIR.glob("*.ttf")) + list(FONT_DIR.glob("*.otf"))):
            fid = QFontDatabase.addApplicationFont(str(f))
            for fam in QFontDatabase.applicationFontFamilies(fid):
                if fam not in fams:
                    fams.append(fam)
    BUNDLED_FONTS[:] = fams
    try:
        sysar = QFontDatabase.families(QFontDatabase.WritingSystem.Arabic)
    except Exception:  # noqa
        sysar = []
    SYSTEM_AR_FONTS[:] = [f for f in sysar if f not in fams and not f.startswith("@")]


TEXT_PRESETS = {
    "plain": dict(text="نص جديد", font="Cairo", size=72, bold=True, y=0.5),
    "handle": dict(text="@iivibory", font="Cairo", size=56, bold=True, y=0.11, shadow=True),
    "title": dict(text="لقطة أسطورية 🔥", font="Lalezar", size=110, bold=False, outline=True,
                  outline_w=8, y=0.13),
    "caption": dict(text="اكتب الكابشن هنا", font="Tajawal", size=54, bold=True, box=True,
                    box_color="#000000", box_opacity=0.6, y=0.84, shadow=False),
}


def new_text_layer(kind="plain"):
    L = dict(type="text", text="", font="Cairo", size=72, bold=True, color="#FFFFFF",
             outline=False, outline_color="#000000", outline_w=6, shadow=True,
             box=False, box_color="#E5101E", box_opacity=0.85, icon="", icon_side="right",
             x=0.5, y=0.5, start=0.0, end=0.0, image="", opacity=1.0,
             glow=False, glow_color="#E5101E", glow_size=18, gradient=False, color2="#E5101E",
             anim_in="fade", anim_out="none", anim_dur=0.4)
    L.update(TEXT_PRESETS.get(kind, {}))
    return L


def _layer_active(L, t):
    a, b = float(L.get("start") or 0), float(L.get("end") or 0)
    if b > a:
        return a <= t <= b
    return t >= a


def render_layer(L: dict, W: int, H: int) -> QImage:
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    k = min(W, H) / 1080.0
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setRenderHint(QPainter.TextAntialiasing)
    cx, cy = float(L.get("x", 0.5)) * W, float(L.get("y", 0.5)) * H
    if L.get("type") == "image":
        src = QImage(str(STICKER_DIR / L.get("image", ""))) if L.get("image") else QImage()
        if not src.isNull():
            h = float(L.get("size", 160)) * k
            w = h * src.width() / max(1, src.height())
            p.setOpacity(float(L.get("opacity", 1.0)))
            p.drawImage(QRectF(cx - w / 2, cy - h / 2, w, h), src)
        p.end()
        return img
    px = max(6, int(float(L.get("size", 72)) * k))
    font = QFont(L.get("font") or "Cairo")
    font.setPixelSize(px)
    font.setBold(bool(L.get("bold")))
    fm = QFontMetricsF(font)
    lines = (L.get("text") or "").split("\n")
    widths = [fm.horizontalAdvance(x) for x in lines]
    lh = fm.height() * 1.05
    tw, th = (max(widths) if widths else 0), lh * len(lines)
    icon = QImage(str(STICKER_DIR / L["icon"])) if L.get("icon") else QImage()
    ih = fm.height() * 0.95 if not icon.isNull() else 0
    iw = ih * icon.width() / max(1, icon.height()) if not icon.isNull() else 0
    gap = px * 0.3 if iw else 0
    bw, bh = tw + iw + gap, max(th, ih)
    bx, by = cx - bw / 2, cy - bh / 2
    if L.get("icon_side", "right") == "right":
        tx, ix = bx, bx + tw + gap
    else:
        ix, tx = bx, bx + iw + gap
    if L.get("box"):
        pad = px * 0.35
        c = QColor(L.get("box_color", "#000000"))
        c.setAlphaF(max(0.0, min(1.0, float(L.get("box_opacity", 0.8)))))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(bx - pad, by - pad * 0.6, bw + 2 * pad, bh + 1.2 * pad), pad * 0.8, pad * 0.8)
    top = by + (bh - th) / 2

    def draw_lines(painter, color, dx=0.0, dy=0.0):
        painter.setFont(font)
        painter.setPen(QColor(color))
        for i, line in enumerate(lines):
            painter.drawText(QRectF(tx + dx - px, top + i * lh + dy, tw + 2 * px, lh),
                             Qt.AlignHCenter | Qt.AlignVCenter, line)

    def silhouette(offsets, color):
        """Text shape (emoji included) filled with one colour/brush, drawn at several offsets."""
        m = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
        m.fill(0)
        mp = QPainter(m)
        mp.setRenderHint(QPainter.Antialiasing)
        mp.setRenderHint(QPainter.TextAntialiasing)
        for dx, dy in offsets:
            draw_lines(mp, "#FFFFFF", dx, dy)
        mp.setCompositionMode(QPainter.CompositionMode_SourceIn)
        mp.fillRect(m.rect(), color if isinstance(color, (QBrush, QLinearGradient)) else QColor(color))
        mp.end()
        return m

    if L.get("shadow"):
        sh = silhouette([(px * 0.04, px * 0.07)], QColor(0, 0, 0, 210))
        small = sh.scaled(max(1, W // 6), max(1, H // 6), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        p.drawImage(QRectF(0, 0, W, H), small)
    if L.get("glow"):
        gs = max(2.0, float(L.get("glow_size", 18)) * k)
        gl = silhouette([(0, 0)], L.get("glow_color", "#E5101E"))
        f_ = max(2, int(gs / 2))
        small = gl.scaled(max(1, W // f_), max(1, H // f_), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        for _ in range(2):
            p.drawImage(QRectF(0, 0, W, H), small)
    if L.get("outline") and float(L.get("outline_w", 0)) > 0:
        import math
        r = float(L["outline_w"]) * k
        offs = []
        for rad in (r, r * 0.5):
            for a in range(0, 360, 20):
                offs.append((rad * math.cos(math.radians(a)), rad * math.sin(math.radians(a))))
        p.drawImage(0, 0, silhouette(offs, L.get("outline_color", "#000000")))
    if L.get("gradient"):
        g = QLinearGradient(0, top, 0, top + th)
        c1, c2 = QColor(L.get("color", "#FFFFFF")), QColor(L.get("color2", "#E5101E"))
        g.setColorAt(0.0, c1)
        g.setColorAt(0.42, c1.lighter(125))
        g.setColorAt(0.5, QColor(255, 255, 255))      # the shine line
        g.setColorAt(0.58, c2.lighter(115))
        g.setColorAt(1.0, c2)
        p.drawImage(0, 0, silhouette([(0, 0)], QBrush(g)))
    else:
        draw_lines(p, L.get("color", "#FFFFFF"))
    if not icon.isNull():
        p.drawImage(QRectF(ix, cy - ih / 2, iw, ih), icon)
    p.end()
    return img


def render_texts(layers, W, H, tmp, at=None) -> list:
    """-> [[png, start, end], ...]. With at=<seconds> only the layers visible then (whole clip)."""
    out = []
    for L in layers or []:
        if L.get("type") == "text" and not (L.get("text") or "").strip():
            continue
        if L.get("type") == "image" and not L.get("image"):
            continue
        if at is not None and not _layer_active(L, at):
            continue
        key = hashlib.sha1((json.dumps(L, sort_keys=True, ensure_ascii=False) + f"{W}x{H}").encode()).hexdigest()[:16]
        png = os.path.join(tmp, f"txt_{key}.png")
        if not os.path.exists(png):
            render_layer(L, W, H).save(png)
        if at is not None:
            out.append([png, 0, 0])
        else:
            out.append([png, float(L.get("start") or 0), float(L.get("end") or 0),
                        L.get("anim_in", "none"), L.get("anim_out", "none"), float(L.get("anim_dur", 0.4))])
    return out


def import_sticker(src: str) -> str:
    import re as _re
    import shutil as _sh
    pth = Path(src)
    STICKER_DIR.mkdir(parents=True, exist_ok=True)
    stem = _re.sub(r"[^A-Za-z0-9_\-]+", "_", pth.stem).strip("_") or "Sticker"
    name = f"{stem}{pth.suffix.lower() or '.png'}"
    i = 2
    while (STICKER_DIR / name).exists() and (STICKER_DIR / name).stat().st_size != pth.stat().st_size:
        name = f"{stem}_{i}{pth.suffix.lower()}"
        i += 1
    if not (STICKER_DIR / name).exists():
        _sh.copyfile(pth, STICKER_DIR / name)
    return name


# --------------------------------------------------------------------------
# Auto-caption drawing (Qt: perfect Arabic order + shaping, emoji in colour)
# --------------------------------------------------------------------------
AR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
CAP_DEFAULT = dict(font="Cairo", size=84, bold=True, color="#FFFFFF", hl="#E5101E", mode="word",
                   anim="pop", stroke=True, stroke_w=7, stroke_color="#000000", glow=False,
                   glow_color="#E5101E", box=False, box_color="#000000", y=0.74, words=4, upper=False,
                   lang="ar", quality="fast", track=-1)


def _cursor_x(line, pos):
    r = line.cursorToX(pos)
    return r[0] if isinstance(r, (tuple, list)) else r


def render_caption(words, active, st, W, BH, k, scale=1.0, alpha=1.0) -> QImage:
    mode = st.get("mode", "word")
    if mode == "single" and 0 <= active < len(words):
        words, active = [words[active]], 0
    texts = [(w["w"].upper() if st.get("upper") else w["w"]) for w in words]
    text = " ".join(texts)
    rtl = bool(AR_RE.search(text))
    font = QFont(st.get("font") or "Cairo")
    font.setPixelSize(max(8, int(float(st.get("size", 84)) * k * scale)))
    font.setBold(bool(st.get("bold", True)))
    width = W * 0.86
    lay = QTextLayout(text, font)
    opt = QTextOption(Qt.AlignHCenter)
    opt.setTextDirection(Qt.RightToLeft if rtl else Qt.LeftToRight)
    opt.setWrapMode(QTextOption.WordWrap)
    lay.setTextOption(opt)
    lay.beginLayout()
    lines, y = [], 0.0
    while True:
        ln = lay.createLine()
        if not ln.isValid():
            break
        ln.setLineWidth(width)
        ln.setPosition(QPointF(0, y))
        y += ln.height()
        lines.append(ln)
    lay.endLayout()
    pos = QPointF((W - width) / 2, (BH - y) / 2)
    ranges, i = [], 0
    for tx in texts:
        ranges.append((i, i + len(tx)))
        i += len(tx) + 1

    def word_rects(idx):
        out = []
        if not (0 <= idx < len(ranges)):
            return out
        a, b = ranges[idx]
        for ln in lines:
            ls, le = ln.textStart(), ln.textStart() + ln.textLength()
            if b <= ls or a >= le:
                continue
            x1, x2 = _cursor_x(ln, max(a, ls)), _cursor_x(ln, min(b, le))
            out.append(QRectF(pos.x() + min(x1, x2), pos.y() + ln.y(), abs(x2 - x1), ln.height()))
        return out

    img = QImage(W, BH, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    px = font.pixelSize()

    def sil(offsets, color):
        m = QImage(W, BH, QImage.Format_ARGB32_Premultiplied)
        m.fill(0)
        mp = QPainter(m)
        mp.setRenderHint(QPainter.Antialiasing)
        mp.setPen(QColor("white"))
        for dx, dy in offsets:
            lay.draw(mp, pos + QPointF(dx, dy))
        mp.setCompositionMode(QPainter.CompositionMode_SourceIn)
        mp.fillRect(m.rect(), QColor(color))
        mp.end()
        return m

    if st.get("box"):
        r = QRectF()
        for ln in lines:
            nr = ln.naturalTextRect()
            r = r.united(QRectF(pos.x() + nr.x(), pos.y() + nr.y(), nr.width(), nr.height()))
        c = QColor(st.get("box_color", "#000000"))
        c.setAlpha(170)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(r.adjusted(-px * 0.35, -px * 0.12, px * 0.35, px * 0.12), px * 0.3, px * 0.3)
    if mode == "box":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(st.get("hl", "#E5101E")))
        for r in word_rects(active):
            p.drawRoundedRect(r.adjusted(-px * 0.14, px * 0.02, px * 0.14, -px * 0.02), px * 0.2, px * 0.2)
    if st.get("glow"):
        g = sil([(0, 0)], st.get("glow_color", "#E5101E"))
        f_ = max(2, int(px / 10))
        small = g.scaled(max(1, W // f_), max(1, BH // f_), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        p.drawImage(QRectF(0, 0, W, BH), small)
        p.drawImage(QRectF(0, 0, W, BH), small)
    if st.get("stroke", True) and float(st.get("stroke_w", 7)) > 0:
        import math
        r0 = float(st.get("stroke_w", 7)) * k * scale
        offs = [(rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a)))
                for rr in (r0, r0 * 0.5) for a in range(0, 360, 20)]
        p.drawImage(0, 0, sil(offs, st.get("stroke_color", "#000000")))
    else:
        p.drawImage(0, 0, sil([(px * 0.03, px * 0.06)], QColor(0, 0, 0, 160)))
    p.setPen(QColor(st.get("color", "#FFFFFF")))
    lay.draw(p, pos)
    if mode == "word" and active >= 0:
        p.save()
        path = QPainterPath()
        for r in word_rects(active):
            path.addRect(r.adjusted(-2, -2, 2, 2))
        p.setClipPath(path)
        p.setPen(QColor(st.get("hl", "#E5101E")))
        lay.draw(p, pos)
        p.restore()
    p.end()
    if alpha < 0.999:
        out = QImage(W, BH, QImage.Format_ARGB32_Premultiplied)
        out.fill(0)
        q = QPainter(out)
        q.setOpacity(alpha)
        q.drawImage(0, 0, img)
        q.end()
        return out
    return img


def _cap_band(st, W, H):
    BH = int(H * (0.30 if H > W else 0.36))
    Y = int(min(H - BH, max(0, float(st.get("y", 0.74)) * H - BH / 2)))
    return BH, Y


def _cap_states(ln, mode):
    ws = ln["words"]
    if mode == "line":
        return [(-1, ln["s"], ln["e"])]
    out = []
    for i, w in enumerate(ws):
        a = ln["s"] if (i == 0 and mode != "single") else w["s"]
        b = ws[i + 1]["s"] if i + 1 < len(ws) else ln["e"]
        out.append((i, a, max(b, a + 0.08)))
    return out


def caption_still(lines, st, W, H, t, tmp):
    """Full-frame PNG of the caption visible at output time t (or None)."""
    for ln in lines:
        if ln["s"] - 0.01 <= t <= ln["e"]:
            act = -1
            for i, a, b in _cap_states(ln, st.get("mode", "word")):
                if a <= t < b:
                    act = i
            if act < 0 and st.get("mode") in ("single",):
                act = 0
            BH, Y = _cap_band(st, W, H)
            k = min(W, H) / 1080.0
            band = render_caption(ln["words"], act, st, W, BH, k)
            full = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
            full.fill(0)
            q = QPainter(full)
            q.drawImage(0, Y, band)
            q.end()
            key = hashlib.sha1((json.dumps([ln, act, st], sort_keys=True, ensure_ascii=False)
                                + f"{W}x{H}").encode()).hexdigest()[:16]
            png = os.path.join(tmp, f"capstill_{key}.png")
            full.save(png)
            return png
    return None


def build_caption_stream(lines, st, W, H, total, tmp, key, progress=None):
    """Draw every caption state (+ a few pop/fade frames) and write an ffconcat list.
    -> [ffconcat_path, band_y] for engine.caption_chain."""
    if not lines:
        return []
    BH, Y = _cap_band(st, W, H)
    k = min(W, H) / 1080.0
    d = os.path.join(tmp, f"cap_{key}")
    os.makedirs(d, exist_ok=True)
    cache = {}

    def get(words, act, sc=1.0, al=1.0):
        ck = (tuple(w["w"] for w in words), act, round(sc, 2), round(al, 2))
        if ck not in cache:
            path = os.path.join(d, f"c{len(cache):05d}.png")
            render_caption(words, act, st, W, BH, k, sc, al).save(path)
            cache[ck] = path
        return cache[ck]

    blank = os.path.join(d, "blank.png")
    bi = QImage(W, BH, QImage.Format_ARGB32_Premultiplied)
    bi.fill(0)
    bi.save(blank)
    entries, t = [], 0.0
    step = 1 / 30
    mode, anim = st.get("mode", "word"), st.get("anim", "pop")
    for n, ln in enumerate(lines):
        if progress:
            progress(n / max(1, len(lines)))
        for si, (act, a, b) in enumerate(_cap_states(ln, mode)):
            a = max(a, t)
            if b <= a + 0.01:
                continue
            if a > t + 0.001:
                entries.append((blank, a - t))
                t = a
            first = si == 0 or mode == "single"
            frames = []
            if first and anim == "pop":
                frames = [(0.72, 1.0), (0.9, 1.0), (1.07, 1.0), (1.03, 1.0)]
            elif first and anim == "fade":
                frames = [(1.0, 0.3), (1.0, 0.6), (1.0, 0.85)]
            elif anim == "pop" and mode in ("word", "box"):
                frames = [(1.04, 1.0)]
            for sc, al in frames:
                if t + step >= b - 0.02:
                    break
                entries.append((get(ln["words"], act, sc, al), step))
                t += step
            entries.append((get(ln["words"], act), b - t))
            t = b
    if total > t:
        entries.append((blank, total - t))
    lst = os.path.join(d, "list.ffconcat")
    with open(lst, "w", encoding="utf-8") as fh:
        fh.write("ffconcat version 1.0\n")
        for path, dur in entries:
            pp = Path(path).as_posix().replace("'", "'\\''")
            fh.write(f"file '{pp}'\nduration {max(0.001, dur):.4f}\n")
        pp = Path(entries[-1][0]).as_posix().replace("'", "'\\''")
        fh.write(f"file '{pp}'\n")
    return [lst, Y]


# --------------------------------------------------------------------------
# Guided tour
# --------------------------------------------------------------------------
class TourOverlay(QWidget):
    def __init__(self, win, steps):
        super().__init__(win)
        self.win, self.steps, self.i = win, steps, 0
        self.hole = None
        self.setGeometry(win.rect())
        self.setFocusPolicy(Qt.StrongFocus)
        self.bubble = QFrame(self, objectName="Bubble")
        self.bubble.setFixedWidth(360)
        bl = QVBoxLayout(self.bubble)
        bl.setContentsMargins(18, 16, 18, 14)
        bl.setSpacing(8)
        top = QHBoxLayout()
        self.b_title = QLabel(objectName="BubbleTitle")
        self.b_count = QLabel(objectName="Muted")
        top.addWidget(self.b_title, 1)
        top.addWidget(self.b_count)
        bl.addLayout(top)
        self.b_body = QLabel(objectName="BubbleBody")
        self.b_body.setWordWrap(True)
        bl.addWidget(self.b_body)
        row = QHBoxLayout()
        self.b_skip = QPushButton("إنهاء الشرح", objectName="Chip")
        self.b_prev = QPushButton("→ السابق", objectName="Chip")
        self.b_next = QPushButton("التالي ←", objectName="Primary")
        self.b_next.setStyleSheet("padding:8px 18px;font-size:13px;")
        self.b_skip.clicked.connect(self.finish)
        self.b_prev.clicked.connect(lambda: self.go(self.i - 1))
        self.b_next.clicked.connect(lambda: self.go(self.i + 1))
        row.addWidget(self.b_next)
        row.addWidget(self.b_prev)
        row.addStretch(1)
        row.addWidget(self.b_skip)
        bl.addLayout(row)
        win.installEventFilter(self)
        self.show()
        self.raise_()
        self.setFocus()
        self.go(0)

    def eventFilter(self, obj, ev):
        if obj is self.win and ev.type() == ev.Type.Resize:
            self.setGeometry(self.win.rect())
            QTimer.singleShot(0, self._place)
        return False

    def go(self, i):
        if i >= len(self.steps):
            return self.finish()
        self.i = max(0, i)
        st = self.steps[self.i]
        if "page" in st:
            self.win.set_page(st["page"])
        w = st["w"]()
        if w is not None:
            par = w.parentWidget()
            while par is not None:
                if isinstance(par, QScrollArea):
                    par.ensureWidgetVisible(w, 0, 30)
                    break
                par = par.parentWidget()
        self.b_title.setText(st["title"])
        self.b_body.setText(st["text"])
        self.b_count.setText(f"{self.i + 1} / {len(self.steps)}")
        self.b_prev.setEnabled(self.i > 0)
        self.b_next.setText("يلا نبدأ! ✓" if self.i == len(self.steps) - 1 else "التالي ←")
        QTimer.singleShot(80, self._place)

    def _place(self):
        st = self.steps[self.i]
        w = st["w"]()
        self.bubble.adjustSize()
        bw, bh = self.bubble.width(), self.bubble.height()
        W, H = self.width(), self.height()
        if w is None or not w.isVisible():
            self.hole = None
            self.bubble.move(int((W - bw) / 2), int((H - bh) / 2))
        else:
            tl = w.mapTo(self.win, QPoint(0, 0))
            r = QRectF(tl.x(), tl.y(), w.width(), w.height()).adjusted(-6, -6, 6, 6)
            self.hole = r
            if r.bottom() + bh + 16 < H:
                y = r.bottom() + 14
            elif r.top() - bh - 16 > 0:
                y = r.top() - bh - 14
            else:
                y = r.center().y() - bh / 2
            x = r.center().x() - bw / 2
            if r.height() > H * 0.55:  # tall target: put the bubble beside it
                y = r.center().y() - bh / 2
                x = r.left() - bw - 16 if r.left() - bw - 16 > 0 else r.right() + 16
            self.bubble.move(int(min(max(12, x), W - bw - 12)), int(min(max(12, y), H - bh - 12)))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        full = QPainterPath()
        full.addRect(QRectF(self.rect()))
        if self.hole:
            hp = QPainterPath()
            hp.addRoundedRect(self.hole, 12, 12)
            full = full.subtracted(hp)
        p.fillPath(full, QColor(0, 0, 0, 175))
        if self.hole:
            for i, a in ((6, 40), (3, 90), (0, 255)):
                c = QColor(ACCENT)
                c.setAlpha(a)
                p.setPen(QPen(c, 2 + i))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(self.hole.adjusted(-i / 2, -i / 2, i / 2, i / 2), 12, 12)

    def mousePressEvent(self, e):
        e.accept()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.finish()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.go(self.i + 1)

    def finish(self):
        self.win.removeEventFilter(self)
        self.hide()
        self.deleteLater()
        self.win.tour = None


class Backdrop(QWidget):
    """Window background with soft colour glows."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#08080A"))
        w, h = self.width(), self.height()
        for (cx, cy, r, col, a) in ((0.12 * w, -0.1 * h, 0.55 * w, ACCENT, 46),
                                    (0.95 * w, 1.05 * h, 0.5 * w, ACCENT, 30),
                                    (0.55 * w, 0.45 * h, 0.35 * w, DARKRED, 40)):
            g = QRadialGradient(QPointF(cx, cy), r)
            c = QColor(col)
            c.setAlpha(a)
            g.setColorAt(0, c)
            c2 = QColor(col)
            c2.setAlpha(0)
            g.setColorAt(1, c2)
            p.fillRect(self.rect(), QBrush(g))


class GradientTitle(QWidget):
    def __init__(self, text, size=23):
        super().__init__()
        self.text = text
        self.f = QFont(QApplication.font())
        self.f.setPointSize(size)
        self.f.setBold(True)
        fm = QFontMetrics(self.f)
        self.setFixedSize(fm.horizontalAdvance(text) + 8, fm.height() + 4)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, self.width(), 0)
        g.setColorAt(0, QColor("#FFFFFF"))
        g.setColorAt(0.55, QColor("#FF6E77"))
        g.setColorAt(1, QColor(ACCENT))
        path = QPainterPath()
        fm = QFontMetrics(self.f)
        path.addText(QPointF(4, fm.ascent() + 2), self.f, self.text)
        p.fillPath(path, QBrush(g))


class Toggle(QAbstractButton):
    """Animated on/off switch."""

    def __init__(self, text=""):
        super().__init__()
        self.setCheckable(True)
        self.setText(text)
        self._t = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.anim = QPropertyAnimation(self, b"knob", self)
        self.anim.setDuration(170)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._animate)

    def _animate(self, on):
        self.anim.stop()
        self.anim.setStartValue(self._t)
        self.anim.setEndValue(1.0 if on else 0.0)
        self.anim.start()

    def set_now(self, on: bool):
        self.blockSignals(True)
        self.setChecked(on)
        self.blockSignals(False)
        self._t = 1.0 if on else 0.0
        self.update()

    def _get(self):
        return self._t

    def _set(self, v):
        self._t = v
        self.update()

    knob = Property(float, _get, _set)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(56 + fm.horizontalAdvance(self.text()), max(28, fm.height() + 8))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rtl = self.layoutDirection() == Qt.RightToLeft
        tw, th = 42, 22
        y = (self.height() - th) / 2
        x = self.width() - tw - 2 if rtl else 2
        track = QRectF(x, y, tw, th)
        off, on = QColor(255, 255, 255, 30), QColor(ACCENT)
        c = QColor(int(off.red() + (on.red() - off.red()) * self._t),
                   int(off.green() + (on.green() - off.green()) * self._t),
                   int(off.blue() + (on.blue() - off.blue()) * self._t),
                   int(off.alpha() + (255 - off.alpha()) * self._t))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(track, th / 2, th / 2)
        kx = x + 3 + (tw - th) * (self._t if not rtl else 1 - self._t)
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(kx, y + 3, th - 6, th - 6))
        p.setPen(QColor("#ECECEE") if self.isEnabled() else QColor("#5C5C64"))
        tr = QRectF(0, 0, self.width() - tw - 12, self.height()) if rtl else \
            QRectF(tw + 12, 0, self.width() - tw - 12, self.height())
        p.drawText(tr, (Qt.AlignRight if rtl else Qt.AlignLeft) | Qt.AlignVCenter, self.text())


class LabeledSlider(QWidget):
    changed = Signal()

    def __init__(self, title, vmin, vmax, default, scale=100, fmt=None, tip=""):
        super().__init__()
        self.scale, self.default = scale, default
        self.fmt = fmt or (lambda v: f"{v:.2f}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        top = QHBoxLayout()
        self.title = QLabel(title)
        self.val = QLabel(objectName="Value")
        self.val.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        top.addWidget(self.title)
        top.addStretch(1)
        top.addWidget(self.val)
        lay.addLayout(top)
        self.s = QSlider(Qt.Horizontal)
        self.s.setLayoutDirection(Qt.LeftToRight)
        self.s.setRange(int(round(vmin * scale)), int(round(vmax * scale)))
        self.s.valueChanged.connect(self._on)
        lay.addWidget(self.s)
        self.setToolTip((tip + "\n" if tip else "") + "دبل كليك يرجع القيمة الافتراضية")
        self.setValue(default)

    def _on(self, _):
        self.val.setText(self.fmt(self.value()))
        self.changed.emit()

    def value(self) -> float:
        return self.s.value() / self.scale

    def setValue(self, v: float, silent=False):
        if silent:
            self.s.blockSignals(True)
        self.s.setValue(int(round(float(v) * self.scale)))
        self.val.setText(self.fmt(self.value()))
        if silent:
            self.s.blockSignals(False)

    def mouseDoubleClickEvent(self, e):
        self.setValue(self.default)


# --------------------------------------------------------------------------
# Preview widgets
# --------------------------------------------------------------------------
class CompareView(QWidget):
    """Before / after with a draggable divider."""

    def __init__(self):
        super().__init__()
        self.before: QPixmap | None = None
        self.after: QPixmap | None = None
        self.ratio = 0.5
        self.busy = False
        self.guard = None          # normalized facecam rect to outline (protected area)
        self.compare = True
        self.title = "اسحب مقاطعك هنا"
        self.sub = "أو اضغط «إضافة مقاطع» — MP4, MKV, MOV"
        self.setMinimumSize(420, 280)
        self.setMouseTracking(True)
        self.setLayoutDirection(Qt.LeftToRight)

    def set_images(self, before, after):
        self.before, self.after = before, after
        self.update()

    def _target(self) -> QRectF:
        pm = self.after or self.before
        r = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        if not pm or pm.isNull():
            return r
        a = pm.width() / pm.height()
        if r.width() / r.height() > a:
            w = r.height() * a
            return QRectF(r.center().x() - w / 2, r.top(), w, r.height())
        h = r.width() / a
        return QRectF(r.left(), r.center().y() - h / 2, r.width(), h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        t = self._target()
        if not self.after:
            self._empty(p, t)
            return
        # soft shadow
        p.setPen(Qt.NoPen)
        for i in range(8, 0, -2):
            c = QColor(0, 0, 0, 14)
            p.setBrush(c)
            p.drawRoundedRect(t.adjusted(-i, -i + 4, i, i + 4), 16 + i, 16 + i)
        path = QPainterPath()
        path.addRoundedRect(t, 14, 14)
        p.save()
        p.setClipPath(path)
        p.drawPixmap(t, self.after, QRectF(self.after.rect()))
        x = t.left() + t.width() * self.ratio
        show_cmp = self.compare and self.before and not self.before.isNull()
        if show_cmp:
            p.save()
            p.setClipRect(QRectF(t.left(), t.top(), x - t.left(), t.height()), Qt.IntersectClip)
            p.drawPixmap(t, self.before, QRectF(self.before.rect()))
            p.restore()
        if self.guard:
            gx, gy, gw, gh = self.guard
            gr = QRectF(t.left() + gx * t.width(), t.top() + gy * t.height(),
                        gw * t.width(), gh * t.height())
            pen = QPen(QColor(GOOD), 2, Qt.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(gr, 6, 6)
            self._tag(p, QPointF(gr.center().x(), gr.bottom() - 32), "🔒 الفيس كام محمي", "#064E3BDD",
                      center=True)
        p.restore()
        if show_cmp:
            p.setPen(QPen(QColor("white"), 2))
            p.drawLine(QPointF(x, t.top()), QPointF(x, t.bottom()))
            g = QLinearGradient(x - 16, 0, x + 16, 0)
            g.setColorAt(0, QColor(ACCENT))
            g.setColorAt(1, QColor(ACCENT2))
            p.setBrush(QBrush(g))
            p.setPen(QPen(QColor("white"), 2))
            p.drawEllipse(QPointF(x, t.center().y()), 17, 17)
            p.setPen(QColor("white"))
            f = p.font()
            f.setPointSize(11)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(x - 17, t.center().y() - 17, 34, 34), Qt.AlignCenter, "⇆")
            self._tag(p, QPointF(t.left() + 12, t.top() + 12), "قبل", "#000000B0")
            self._tag(p, QPointF(t.right() - 12, t.top() + 12), "بعد ✨", ACCENT + "E6", right=True)
        if self.busy:
            self._tag(p, QPointF(t.center().x(), t.bottom() - 42), "⚡ جاري التحديث…", "#000000B0",
                      center=True)

    def _empty(self, p, t):
        r = t.adjusted(14, 14, -14, -14)
        p.setPen(QPen(QColor(255, 255, 255, 40), 2, Qt.DashLine))
        p.setBrush(QColor(255, 255, 255, 6))
        p.drawRoundedRect(r, 20, 20)
        c = r.center()
        g = QLinearGradient(c.x() - 40, c.y() - 80, c.x() + 40, c.y())
        g.setColorAt(0, QColor(ACCENT))
        g.setColorAt(1, QColor(ACCENT2))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(QRectF(c.x() - 36, c.y() - 92, 72, 72), 22, 22)
        p.setPen(QColor("white"))
        f = p.font()
        f.setPointSize(26)
        p.setFont(f)
        p.drawText(QRectF(c.x() - 36, c.y() - 92, 72, 72), Qt.AlignCenter, "🎬")
        f.setPointSize(15)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(r.left(), c.y() - 6, r.width(), 30), Qt.AlignCenter, self.title)
        f.setPointSize(11)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor("#8F8F98"))
        p.drawText(QRectF(r.left(), c.y() + 26, r.width(), 24), Qt.AlignCenter, self.sub)

    def _tag(self, p, pt, text, bg, right=False, center=False):
        f = p.font()
        f.setBold(True)
        f.setPointSize(10)
        p.setFont(f)
        w = p.fontMetrics().horizontalAdvance(text) + 22
        x = pt.x() - w if right else (pt.x() - w / 2 if center else pt.x())
        r = QRectF(x, pt.y(), w, 28)
        p.setPen(Qt.NoPen)
        c = QColor(bg[:7])
        if len(bg) > 7:
            c.setAlpha(int(bg[7:], 16))
        p.setBrush(c)
        p.drawRoundedRect(r, 9, 9)
        p.setPen(QColor("white"))
        p.drawText(r, Qt.AlignCenter, text)

    def _drag(self, e):
        t = self._target()
        if t.width() > 0:
            self.ratio = min(1, max(0, (e.position().x() - t.left()) / t.width()))
            self.update()

    def mousePressEvent(self, e):
        if self.compare:
            self._drag(e)

    def mouseMoveEvent(self, e):
        if self.compare and e.buttons() & Qt.LeftButton:
            self._drag(e)


class RectPicker(QWidget):
    def __init__(self, pm: QPixmap, rect):
        super().__init__()
        self.pm = pm
        self.r = list(rect)
        self.start = None
        self.setMinimumSize(800, 450)
        self.setCursor(Qt.CrossCursor)
        self.setLayoutDirection(Qt.LeftToRight)

    def _target(self):
        r = QRectF(self.rect())
        a = self.pm.width() / max(1, self.pm.height())
        if r.width() / r.height() > a:
            w = r.height() * a
            return QRectF(r.center().x() - w / 2, 0, w, r.height())
        h = r.width() / a
        return QRectF(0, r.center().y() - h / 2, r.width(), h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._target()
        p.drawPixmap(t, self.pm, QRectF(self.pm.rect()))
        sel = QRectF(t.left() + self.r[0] * t.width(), t.top() + self.r[1] * t.height(),
                     self.r[2] * t.width(), self.r[3] * t.height())
        dim = QPainterPath()
        dim.addRect(t)
        hole = QPainterPath()
        hole.addRect(sel)
        p.fillPath(dim.subtracted(hole), QColor(0, 0, 0, 150))
        p.setPen(QPen(QColor(ACCENT2), 3))
        p.setBrush(Qt.NoBrush)
        p.drawRect(sel)
        p.setPen(QColor("white"))
        p.drawText(sel.adjusted(6, 4, 0, 0), Qt.AlignLeft | Qt.AlignTop, "🎥 الفيس كام")

    def _norm(self, pos):
        t = self._target()
        return (min(1, max(0, (pos.x() - t.left()) / t.width())),
                min(1, max(0, (pos.y() - t.top()) / t.height())))

    def mousePressEvent(self, e):
        self.start = self._norm(e.position())

    def mouseMoveEvent(self, e):
        if self.start:
            x2, y2 = self._norm(e.position())
            x1, y1 = self.start
            self.r = [min(x1, x2), min(y1, y2), max(0.02, abs(x2 - x1)), max(0.02, abs(y2 - y1))]
            self.update()

    def mouseReleaseEvent(self, e):
        self.start = None


class FacecamDialog(QDialog):
    def __init__(self, parent, pm: QPixmap, rect):
        super().__init__(parent)
        self.setWindowTitle("حدد مكان الفيس كام")
        lay = QVBoxLayout(self)
        tip = QLabel("ارسم مستطيل حول الفيس كام بالماوس، أو اختر زاوية جاهزة:", objectName="Hint")
        lay.addWidget(tip)
        row = QHBoxLayout()
        corners = {"يمين فوق": [0.73, 0.03, 0.25, 0.25], "يسار فوق": [0.02, 0.03, 0.25, 0.25],
                   "يمين تحت": [0.73, 0.72, 0.25, 0.25], "يسار تحت": [0.02, 0.72, 0.25, 0.25],
                   "شريط فوق (عمودي)": [0.0, 0.0, 1.0, 0.35]}
        self.picker = RectPicker(pm, rect)
        for name, r in corners.items():
            b = QPushButton(name, objectName="Chip")
            b.clicked.connect(lambda _=False, r=r: self._set(r))
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(self.picker, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("تم")
        bb.button(QDialogButtonBox.Cancel).setText("إلغاء")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.resize(1100, 740)

    def _set(self, r):
        self.picker.r = list(r)
        self.picker.update()

    def rect(self):
        return [round(v, 4) for v in self.picker.r]


class Timeline(QWidget):
    """Fast scrub bar: thumbnails strip + playhead + green cut range. Seconds-based."""
    scrubbed = Signal(float)
    released = Signal()

    def __init__(self):
        super().__init__()
        self.duration = 1.0
        self.pos = 0.0
        self.mark_in = None
        self.mark_out = None
        self.strip: QPixmap | None = None
        self.blocks: list = []      # sequence mode: [(t0, t1, QPixmap|None)]
        self.hover = None
        self._drag = False
        self.setMinimumHeight(74)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setLayoutDirection(Qt.LeftToRight)

    def set_duration(self, d):
        self.duration = max(0.1, float(d))
        self.update()

    def set_pos(self, sec):
        self.pos = min(self.duration, max(0.0, float(sec)))
        self.update()

    def set_strip(self, pm):
        self.strip = pm
        self.update()

    def _area(self):
        return QRectF(8, 14, self.width() - 16, self.height() - 22)

    def _x(self, sec):
        a = self._area()
        return a.left() + a.width() * (sec / self.duration)

    def _sec(self, x):
        a = self._area()
        return min(self.duration, max(0.0, (x - a.left()) / a.width() * self.duration))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        a = self._area()
        path = QPainterPath()
        path.addRoundedRect(a, 9, 9)
        p.save()
        p.setClipPath(path)
        p.fillRect(a, QColor(255, 255, 255, 12))
        if self.strip and not self.strip.isNull():
            p.drawPixmap(a, self.strip, QRectF(self.strip.rect()))
        for i, (b0, b1, pm) in enumerate(self.blocks):
            r = QRectF(self._x(b0), a.top(), self._x(b1) - self._x(b0), a.height())
            if pm and not pm.isNull():
                src = QRectF(pm.rect())
                ar = r.width() / max(1.0, r.height())
                if src.width() / src.height() > ar:
                    w = src.height() * ar
                    src = QRectF(src.center().x() - w / 2, 0, w, src.height())
                else:
                    h = src.width() / max(0.01, ar)
                    src = QRectF(0, src.center().y() - h / 2, src.width(), h)
                p.drawPixmap(r, pm, src)
            else:
                p.fillRect(r, QColor(255, 255, 255, 20 if i % 2 else 10))
            p.fillRect(QRectF(r.left(), r.top(), r.width(), 16), QColor(0, 0, 0, 150))
            p.setPen(QColor("white"))
            f = p.font()
            f.setPointSize(8)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(r.left() + 4, r.top(), r.width() - 8, 16), Qt.AlignLeft | Qt.AlignVCenter,
                       str(i + 1))
            p.fillRect(QRectF(r.right() - 1.5, a.top(), 3, a.height()), QColor(ACCENT))
        # dim outside the cut
        if self.mark_in is not None or self.mark_out is not None:
            x1 = self._x(self.mark_in or 0.0)
            x2 = self._x(self.mark_out if self.mark_out is not None else self.duration)
            dim = QColor(0, 0, 0, 150)
            p.fillRect(QRectF(a.left(), a.top(), x1 - a.left(), a.height()), dim)
            p.fillRect(QRectF(x2, a.top(), a.right() - x2, a.height()), dim)
            p.fillRect(QRectF(x1, a.top(), x2 - x1, a.height()), QColor(52, 211, 153, 40))
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(a, 9, 9)
        # cut handles
        if self.mark_in is not None or self.mark_out is not None:
            x1 = self._x(self.mark_in or 0.0)
            x2 = self._x(self.mark_out if self.mark_out is not None else self.duration)
            p.setPen(QPen(QColor(GOOD), 2))
            p.drawLine(QPointF(x1, a.top()), QPointF(x2, a.top()))
            p.drawLine(QPointF(x1, a.bottom()), QPointF(x2, a.bottom()))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(GOOD))
            if self.mark_in is not None:
                p.drawRoundedRect(QRectF(x1 - 4, a.top() - 2, 8, a.height() + 4), 3, 3)
            if self.mark_out is not None:
                p.drawRoundedRect(QRectF(x2 - 4, a.top() - 2, 8, a.height() + 4), 3, 3)
        # hover line
        if self.hover is not None and not self._drag:
            hx = self._x(self.hover)
            p.setPen(QPen(QColor(255, 255, 255, 90), 1, Qt.DashLine))
            p.drawLine(QPointF(hx, a.top()), QPointF(hx, a.bottom()))
        # playhead
        x = self._x(self.pos)
        p.setPen(QPen(QColor("white"), 2.5))
        p.drawLine(QPointF(x, a.top() - 4), QPointF(x, a.bottom() + 2))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white"))
        tri = QPainterPath()
        tri.moveTo(x - 7, 2)
        tri.lineTo(x + 7, 2)
        tri.lineTo(x, 12)
        tri.closeSubpath()
        p.drawPath(tri)
        if self.hover is not None:
            f = p.font()
            f.setPointSize(8)
            f.setBold(True)
            p.setFont(f)
            txt = fmt_time(self.hover)
            w = p.fontMetrics().horizontalAdvance(txt) + 12
            hx = min(max(self._x(self.hover) - w / 2, a.left()), a.right() - w)
            r = QRectF(hx, a.bottom() - 20, w, 16)
            p.setBrush(QColor(0, 0, 0, 190))
            p.drawRoundedRect(r, 5, 5)
            p.setPen(QColor("white"))
            p.drawText(r, Qt.AlignCenter, txt)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = True
            self.set_pos(self._sec(e.position().x()))
            self.scrubbed.emit(self.pos)

    def mouseMoveEvent(self, e):
        self.hover = self._sec(e.position().x())
        if self._drag:
            self.set_pos(self.hover)
            self.scrubbed.emit(self.pos)
        else:
            self.update()

    def mouseReleaseEvent(self, e):
        if self._drag:
            self._drag = False
            self.released.emit()
            self.update()

    def leaveEvent(self, e):
        self.hover = None
        self.update()


class SegDelegate(QStyledItemDelegate):
    W, H = 168, 104

    def sizeHint(self, option, index):
        return QSize(self.W, self.H)

    def paint(self, p: QPainter, option, index):
        d = index.data(Qt.UserRole)
        if not d:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(option.rect).adjusted(4, 4, -4, -4)
        sel = option.state & QStyle.State_Selected
        p.setPen(QPen(QColor(ACCENT) if sel else QColor(255, 255, 255, 18), 1.5))
        p.setBrush(QColor(229, 16, 30, 40) if sel else QColor(255, 255, 255, 8))
        p.drawRoundedRect(r, 10, 10)
        th = QRectF(r.left() + 6, r.top() + 6, r.width() - 12, r.height() - 40)
        path = QPainterPath()
        path.addRoundedRect(th, 7, 7)
        p.save()
        p.setClipPath(path)
        pm = d.get("thumb")
        if pm and not pm.isNull():
            src = QRectF(pm.rect())
            a = th.width() / th.height()
            if src.width() / src.height() > a:
                w = src.height() * a
                src = QRectF(src.center().x() - w / 2, 0, w, src.height())
            else:
                h = src.width() / a
                src = QRectF(0, src.center().y() - h / 2, src.width(), h)
            p.drawPixmap(th, pm, src)
        else:
            p.fillRect(th, QColor(255, 255, 255, 14))
        p.restore()
        # order badge
        f = QFont(option.font)
        f.setBold(True)
        f.setPointSize(9)
        p.setFont(f)
        badge = QRectF(th.right() - 26, th.top() + 4, 22, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(badge, 6, 6)
        p.setPen(QColor("white"))
        p.drawText(badge, Qt.AlignCenter, str(index.row() + 1))
        dur = d["end"] - d["start"]
        tag = QRectF(th.left() + 4, th.bottom() - 22, 58, 18)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawRoundedRect(tag, 5, 5)
        p.setPen(QColor("white"))
        p.drawText(tag, Qt.AlignCenter, f"{dur:.1f}ث")
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor("#D0D0D6"))
        name = QFontMetrics(f).elidedText(Path(d["path"]).stem, Qt.ElideMiddle, int(r.width() - 12))
        p.drawText(QRectF(r.left() + 6, th.bottom() + 3, r.width() - 12, 16), Qt.AlignCenter, name)
        p.setPen(QColor("#8F8F98"))
        p.setLayoutDirection(Qt.LeftToRight)
        p.drawText(QRectF(r.left() + 6, th.bottom() + 17, r.width() - 12, 14), Qt.AlignCenter,
                   f"{fmt_time(d['start'])} → {fmt_time(d['end'])}")
        p.restore()


# --------------------------------------------------------------------------
# Queue item delegate (thumbnail cards)
# --------------------------------------------------------------------------
class ClipDelegate(QStyledItemDelegate):
    H = 84

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), self.H)

    def paint(self, p: QPainter, option, index):
        d = index.data(Qt.UserRole)
        if not d:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(option.rect).adjusted(2, 4, -2, -4)
        sel = option.state & QStyle.State_Selected
        hov = option.state & QStyle.State_MouseOver
        p.setPen(QPen(QColor(ACCENT) if sel else QColor(255, 255, 255, 22 if hov else 12), 1.4))
        if sel:
            g = QLinearGradient(r.topLeft(), r.topRight())
            g.setColorAt(0, QColor(229, 16, 30, 38))
            g.setColorAt(1, QColor(255, 79, 90, 22))
            p.setBrush(QBrush(g))
        else:
            p.setBrush(QColor(255, 255, 255, 10 if hov else 6))
        p.drawRoundedRect(r, 12, 12)
        # thumbnail on the right (RTL)
        th = QRectF(r.right() - 10 - 88, r.top() + 10, 88, r.height() - 20)
        path = QPainterPath()
        path.addRoundedRect(th, 8, 8)
        p.save()
        p.setClipPath(path)
        pm = d.get("thumb")
        if pm and not pm.isNull():
            src = QRectF(pm.rect())
            a = th.width() / th.height()
            if src.width() / src.height() > a:
                w = src.height() * a
                src = QRectF(src.center().x() - w / 2, 0, w, src.height())
            else:
                h = src.width() / a
                src = QRectF(0, src.center().y() - h / 2, src.width(), h)
            p.drawPixmap(th, pm, src)
        else:
            p.fillRect(th, QColor(255, 255, 255, 14))
        p.restore()
        # text
        tx = QRectF(r.left() + 12, r.top() + 10, th.left() - r.left() - 22, 22)
        f = QFont(option.font)
        f.setBold(True)
        f.setPointSize(10)
        p.setFont(f)
        p.setPen(QColor("white"))
        name = Path(d["path"]).name
        name = QFontMetrics(f).elidedText(name, Qt.ElideMiddle, int(tx.width()))
        p.drawText(tx, Qt.AlignRight | Qt.AlignVCenter, name)
        info = d["info"]
        f.setBold(False)
        f.setPointSize(9)
        p.setFont(f)
        p.setPen(QColor("#8F8F98"))
        meta = f"{info.width}x{info.height} • {info.fps:.0f}fps • {int(info.duration // 60)}:{int(info.duration % 60):02d}"
        if d["ts"] or d["te"]:
            meta += "  ✂"
        meta = QFontMetrics(f).elidedText(meta, Qt.ElideLeft, int(tx.width()))
        p.drawText(tx.translated(0, 22), Qt.AlignRight | Qt.AlignVCenter, meta)
        # status
        st = d.get("status", "")
        chip = {"ok": ("تم ✓", GOOD), "err": ("خطأ", BAD), "run": (pct(d.get("prog", 0)), ACCENT2),
                "wait": ("بالدور", "#8F8F98")}.get(st)
        if chip:
            text, col = chip
            f.setBold(True)
            p.setFont(f)
            w = QFontMetrics(f).horizontalAdvance(text) + 16
            cr = QRectF(tx.right() - w, tx.top() + 46, w, 20)
            c = QColor(col)
            c.setAlpha(40)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(cr, 7, 7)
            p.setPen(QColor(col))
            p.drawText(cr, Qt.AlignCenter, text)
            if st == "run":
                bar = QRectF(tx.left(), tx.top() + 54, tx.width() - w - 10, 5)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 20))
                p.drawRoundedRect(bar, 2.5, 2.5)
                fill = QRectF(bar.right() - bar.width() * d.get("prog", 0), bar.top(),
                              bar.width() * d.get("prog", 0), bar.height())
                g = QLinearGradient(fill.topLeft(), fill.topRight())
                g.setColorAt(0, QColor(ACCENT2))
                g.setColorAt(1, QColor(ACCENT))
                p.setBrush(QBrush(g))
                p.drawRoundedRect(fill, 2.5, 2.5)
        p.restore()


# --------------------------------------------------------------------------
# Workers
# --------------------------------------------------------------------------
class FuncWorker(QThread):
    result = Signal(object)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.result.emit(self.fn())
        except Exception as ex:  # noqa
            self.result.emit(ex)


class PreviewWorker(QThread):
    done = Signal(int, str, str, str, str)  # gen, before, enhanced, final, error

    def __init__(self, gen, src, t, s: E.Settings, info: E.MediaInfo, tmp: str, cache: dict):
        super().__init__()
        self.gen, self.src, self.t, self.s, self.info, self.tmp = gen, src, t, s, info, tmp
        self.cache = cache

    def run(self):
        g = self.gen
        key = (self.src, round(self.t, 1))
        before = self.cache.get(key)
        err = ""
        if not before or not os.path.exists(before):
            before = os.path.join(self.tmp, f"src_{abs(hash(key))}.png")
            ok, e1 = E.run_frame(E.frame_command(self.src, before, self.t, None, self.info))
            if not ok:
                self.done.emit(g, "", "", "", e1)
                return
            self.cache[key] = before
        enh = os.path.join(self.tmp, f"enh_{g}.png")
        final = os.path.join(self.tmp, f"final_{g}.png")
        cmp_s = E.Settings.from_dict(self.s.to_dict())
        cmp_s.resolution, cmp_s.fps = "source", "source"
        ok, e2 = E.run_frame(E.frame_command(before, enh, 0, cmp_s, self.info, "landscape"))
        if not ok:
            err = e2
        if self.s.layout == "landscape":
            final = enh
        else:
            ok, e3 = E.run_frame(E.frame_command(before, final, 0, self.s, self.info))
            if not ok:
                err = err or e3
        self.done.emit(g, before, enh, final, err)


class LiveWorker(QThread):
    done = Signal(int, str, str)  # gen, path, error

    def __init__(self, gen, src, t, dur, s, info, split, gpu, tmp):
        super().__init__()
        self.a = (gen, src, t, dur, s, info, split, gpu, tmp)

    def run(self):
        gen, src, t, dur, s, info, split, gpu, tmp = self.a
        dst = os.path.join(tmp, f"live_{gen}.mp4")
        cmd = E.live_clip_command(src, dst, t, dur, s, info, split, gpu)
        r = E.run_quiet(cmd, cwd=str(E.LUT_DIR), timeout=300)
        if r.returncode != 0 and gpu:
            cmd = E.live_clip_command(src, dst, t, dur, s, info, split, False)
            r = E.run_quiet(cmd, cwd=str(E.LUT_DIR), timeout=300)
        self.done.emit(gen, dst if r.returncode == 0 else "", (r.stderr or "")[-600:])


class ExportWorker(QThread):
    progress = Signal(int, float, str)
    item_done = Signal(int, bool, str)
    finished_all = Signal(int, int)

    def __init__(self, jobs, settings: E.Settings, use_gpu: bool):
        super().__init__()
        self.jobs = jobs
        self.s = settings
        self.use_gpu = use_gpu
        self._cancel = False
        self._proc: subprocess.Popen | None = None

    def cancel(self):
        self._cancel = True
        p = self._proc
        if p and p.poll() is None:
            try:
                p.stdin.write(b"q")
                p.stdin.flush()
            except Exception:  # noqa
                pass
            threading.Timer(2.0, lambda: p.poll() is None and p.kill()).start()

    def _run_one(self, row, src, info, s, use_gpu):
        dst = E.output_path(src, s)
        cmd, length = E.export_command(src, dst, s, info, use_gpu)
        return self._run_cmd(row, cmd, length, dst)

    def _run_cmd(self, row, cmd, length, dst):
        errf = tempfile.TemporaryFile()
        self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, stdin=subprocess.PIPE,
                                      cwd=str(E.LUT_DIR), creationflags=E.NO_WINDOW)
        t0 = time.time()
        for raw in self._proc.stdout:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                try:
                    us = int(line.split("=", 1)[1])
                except ValueError:
                    continue
                frac = min(1.0, (us / 1e6) / length) if length > 0 else 0.0
                el = time.time() - t0
                eta = ""
                if frac > 0.02:
                    rem = el / frac - el
                    eta = f"متبقي ~{int(rem // 60)}:{int(rem % 60):02d}"
                self.progress.emit(row, frac, eta)
        rc = self._proc.wait()
        errf.seek(0)
        err = errf.read().decode("utf-8", "replace")[-2500:]
        errf.close()
        if rc != 0 and os.path.exists(dst):
            try:
                os.remove(dst)
            except OSError:
                pass
        return rc == 0, dst, err

    def run(self):
        ok_count = 0
        for row, src, info, ts, te in self.jobs:
            if self._cancel:
                break
            s = E.Settings.from_dict(self.s.to_dict())
            s.trim_start, s.trim_end = ts, te
            s.text_pngs = getattr(self, "texts", {}).get(row, [])
            s.cap_stream = getattr(self, "caps", {}).get(row, [])
            ok, dst, err = self._run_one(row, src, info, s, self.use_gpu)
            if not ok and self.use_gpu and not self._cancel:
                self.progress.emit(row, 0.0, "كرت الشاشة ما زبط، أعيد بالمعالج…")
                ok, dst, err = self._run_one(row, src, info, s, False)
            if self._cancel:
                self.item_done.emit(row, False, "أُلغي")
                break
            ok_count += ok
            self.item_done.emit(row, ok, dst if ok else err)
        self.finished_all.emit(ok_count, len(self.jobs))


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------
class CaptionWorker(QThread):
    log = Signal(str)
    prog = Signal(float)
    done = Signal(object)

    def __init__(self, jobs, lang, quality, track, settings, tmp):
        super().__init__()
        self.jobs, self.lang, self.quality, self.track, self.s, self.tmp = jobs, lang, quality, track, settings, tmp

    def run(self):
        res = {}
        n = len(self.jobs)
        try:
            for k, (path, info) in enumerate(self.jobs):
                self.log.emit(f"🎙️ ({k + 1}/{n}) {Path(path).name}")
                res[path] = CAP.transcribe(path, info, self.lang, self.quality, self.track, self.s, self.tmp,
                                           log=self.log.emit,
                                           progress=lambda f, k=k: self.prog.emit((k + f) / n))
            self.done.emit(res)
        except Exception as ex:  # noqa
            self.done.emit(ex)


class MontageWorker(ExportWorker):
    """Renders all montage cuts into ONE video."""

    def __init__(self, segments, settings: E.Settings, use_gpu: bool):
        super().__init__([], settings, use_gpu)
        self.segments = segments

    def run(self):
        dst = E.montage_path(self.s, self.segments[0]["path"])
        cmd, length = E.montage_command(self.segments, self.s, dst, self.use_gpu)
        ok, dst, err = self._run_cmd(-1, cmd, length, dst)
        if not ok and self.use_gpu and not self._cancel:
            self.progress.emit(-1, 0.0, "كرت الشاشة ما زبط، أعيد بالمعالج…")
            cmd, length = E.montage_command(self.segments, self.s, dst, False)
            ok, dst, err = self._run_cmd(-1, cmd, length, dst)
        if self._cancel:
            self.item_done.emit(-1, False, "أُلغي")
        else:
            self.item_done.emit(-1, ok, dst if ok else err)
        self.finished_all.emit(int(ok), 1)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}  —  {APP_LATIN} {VERSION}")
        self.resize(1600, 960)
        self.setMinimumSize(1240, 780)
        self.setAcceptDrops(True)
        self.tmp = tempfile.mkdtemp(prefix="saql_")
        self.gen = 0
        self.live_gen = 0
        self.preview_running = False
        self.preview_pending = False
        self.live_running = False
        self.live_pending = False
        self.frame_cache: dict = {}
        self.export_worker: ExportWorker | None = None
        self.gpu_ok = False
        self._workers = []
        self._loading = False
        self.facecam_rect = [0.72, 0.05, 0.25, 0.25]
        self.cut_in = None
        self.cut_out = None
        self.cam_overlay = {"name": "", "size": [0, 0], "hole": [], "codec": ""}
        self.audio_vols: list = []
        self.text_layers: list = []
        self.transcripts: dict = self._load_json("transcripts.json", {})
        self.cap_style: dict = dict(CAP_DEFAULT)
        self.cap_worker = None
        self._txt_loading = False
        self.tour = None
        self.audio_rows: list = []
        self.user_presets: dict = self._load_json("presets.json", {})

        root = Backdrop()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(18, 14, 18, 16)
        outer.setSpacing(14)
        body = QHBoxLayout()
        body.setSpacing(14)
        outer.addLayout(body, 1)
        body.addWidget(self._sidebar())
        main_col = QVBoxLayout()
        main_col.setSpacing(12)
        body.addLayout(main_col, 1)
        main_col.addLayout(self._header())

        self.page = 0
        split = QSplitter(Qt.Horizontal)
        split.setHandleWidth(12)
        self.left_stack = QStackedWidget()
        self.left_stack.addWidget(self._queue_panel())
        self.left_stack.addWidget(self._library_panel())
        self.left_stack.addWidget(self._caption_panel())
        self.left_stack.addWidget(self._summary_panel())
        split.addWidget(self.left_stack)
        mid = QSplitter(Qt.Vertical)
        mid.setHandleWidth(10)
        mid.addWidget(self._preview_panel())
        self.montage_panel_w = self._montage_panel()
        mid.addWidget(self.montage_panel_w)
        mid.setStretchFactor(0, 1)
        mid.setSizes([700, 150])
        split.addWidget(mid)
        self._settings_panel()
        self.right_stack = QStackedWidget()
        self.right_stack.addWidget(self._montage_side_panel())
        self.right_stack.addWidget(self.filters_panel)
        self.right_stack.addWidget(self.text_panel)
        self.right_stack.addWidget(self.audio_panel)
        self.right_stack.addWidget(self.export_panel)
        split.addWidget(self.right_stack)
        split.setStretchFactor(1, 1)
        split.setSizes([320, 820, 420])
        main_col.addWidget(split, 1)
        outer.addWidget(self._bottom_bar())

        self.preview_timer = QTimer(self, singleShot=True, interval=120)
        self.preview_timer.timeout.connect(self.refresh_preview)
        self.live_timer = QTimer(self, singleShot=True, interval=650)
        self.live_timer.timeout.connect(self.refresh_live)

        self.apply_settings(E.Settings.from_dict(self._load_json("settings.json", {})))
        self.set_page(0)
        self._check_tools()
        ui = self._load_json("ui.json", {})
        if not ui.get("tour_offered"):
            QTimer.singleShot(1200, self._offer_tour)

    # ---------------- persistence ----------------
    def _load_json(self, name, default):
        try:
            return json.loads((data_dir() / name).read_text(encoding="utf-8"))
        except Exception:  # noqa
            return default

    def _save_json(self, name, obj):
        try:
            (data_dir() / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
        except OSError:
            pass

    # ---------------- header ----------------
    PAGES = [("✂️", "المونتاج", "قص لقطاتك من مقاطعك ورتبها"),
             ("🎨", "الفلاتر", "الألوان والواقعية والفيس كام والشكل"),
             ("✍️", "النصوص", "الكابشن التلقائي والنصوص والشعارات"),
             ("🔊", "الصوت", "تراكات OBS والموسيقى الخلفية"),
             ("🚀", "التصدير", "راجع وطلّع مقطعك")]

    def _header(self):
        h = QHBoxLayout()
        h.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.page_title = QLabel("", objectName="PageTitle")
        self.page_sub = QLabel("", objectName="Muted")
        col.addWidget(self.page_title)
        col.addWidget(self.page_sub)
        h.addLayout(col)
        h.addStretch(1)
        self.ff_badge = QLabel("FFmpeg …", objectName="Badge")
        self.gpu_badge = QLabel("فحص كرت الشاشة…", objectName="Badge")
        self.cv_badge = QLabel("", objectName="Badge")
        self.cap_badge = QLabel("", objectName="Badge")
        for b in (self.cap_badge, self.cv_badge, self.ff_badge, self.gpu_badge):
            b.setStyleSheet("background:rgba(255,255,255,0.05);color:#8F8F98;")
            h.addWidget(b)
        self._set_badge(self.cv_badge, "كشف الفيس كام ✓" if FC.HAVE_CV else "كشف الفيس كام ✕", FC.HAVE_CV)
        ok = CAP.available()
        self._set_badge(self.cap_badge, "الكابشن التلقائي ✓" if ok else "الكابشن غير مثبت", ok)
        return h

    def _sidebar(self):
        f = QFrame(objectName="Sidebar")
        f.setFixedWidth(108)
        v = QVBoxLayout(f)
        v.setContentsMargins(10, 14, 10, 14)
        v.setSpacing(8)
        logo = QLabel()
        logo.setPixmap(make_logo(58))
        logo.setAlignment(Qt.AlignCenter)
        glow(logo, ACCENT, 34, 170)
        v.addWidget(logo)
        name = QLabel("VIBORY")
        name.setAlignment(Qt.AlignCenter)
        name.setStyleSheet(f"color:{ACCENT};font-weight:900;font-size:15px;letter-spacing:2px;")
        v.addWidget(name)
        stu = QLabel("STUDIO")
        stu.setAlignment(Qt.AlignCenter)
        stu.setStyleSheet("color:#8F8F98;font-weight:800;font-size:9px;letter-spacing:3px;")
        v.addWidget(stu)
        v.addSpacing(14)
        self.page_group = QButtonGroup(self)
        for i, (ic, txt, _sub) in enumerate(self.PAGES):
            b = QToolButton(objectName="Nav")
            b.setText(f"{txt}")
            b.setIcon(emoji_icon(ic, 26))
            b.setIconSize(QSize(34, 34))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedSize(86, 78)
            self.page_group.addButton(b, i)
            v.addWidget(b, 0, Qt.AlignHCenter)
        self.page_group.idClicked.connect(self.set_page)
        v.addStretch(1)
        hb = QToolButton(objectName="Nav")
        hb.setText("شرح")
        hb.setIcon(emoji_icon("❔", 22))
        hb.setIconSize(QSize(28, 28))
        hb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        hb.setFixedSize(86, 66)
        hb.setCursor(Qt.PointingHandCursor)
        hb.clicked.connect(self.start_tour)
        self.help_btn = hb
        v.addWidget(hb, 0, Qt.AlignHCenter)
        return f

    def _set_badge(self, b, text, good):
        b.setText(text)
        b.setStyleSheet("background:rgba(52,211,153,0.12);color:#34D399;border:1px solid rgba(52,211,153,0.3);"
                        if good else
                        "background:rgba(251,113,133,0.12);color:#FB7185;border:1px solid rgba(251,113,133,0.3);")

    def _check_tools(self):
        def check():
            ok = E.tools_ok()
            return ok, (E.gpu_available() if ok else False)
        w = FuncWorker(check)
        w.result.connect(self._tools_checked)
        self._workers.append(w)
        w.start()

    def _tools_checked(self, res):
        if isinstance(res, Exception):
            res = (False, False)
        ff, gpu = res
        self.gpu_ok = gpu
        self._set_badge(self.ff_badge, "FFmpeg ✓" if ff else "FFmpeg غير موجود", ff)
        self._set_badge(self.gpu_badge, "⚡ NVIDIA NVENC" if gpu else "التصدير بالمعالج (CPU)", gpu)
        if not gpu:
            self.gpu_chk.set_now(False)
            self.gpu_chk.setEnabled(False)
            self.gpu_chk.setToolTip("ما لقيت NVENC — حدّث تعريف كرت NVIDIA")
        if not ff:
            QMessageBox.warning(self, APP_NAME,
                                "ما لقيت FFmpeg.\nشغّل البرنامج من ملف Run.bat عشان ينزّله تلقائيًا.")

    # ---------------- queue ----------------
    def _queue_panel(self):
        p = QFrame(objectName="Panel")
        p.setMinimumWidth(290)
        lay = QVBoxLayout(p)
        lay.setContentsMargins(14, 16, 14, 14)
        lay.setSpacing(10)
        head = QHBoxLayout()
        ic = QLabel("🎞️", objectName="CardIcon")
        ic.setAlignment(Qt.AlignCenter)
        head.addWidget(ic)
        head.addWidget(QLabel("المقاطع", objectName="CardTitle"))
        head.addStretch(1)
        self.count_lbl = QLabel("0", objectName="Badge")
        self.count_lbl.setStyleSheet("background:rgba(229,16,30,0.18);color:#FF8F97;")
        head.addWidget(self.count_lbl)
        lay.addLayout(head)
        add = QPushButton("＋  إضافة مقاطع", objectName="Accent")
        add.setCursor(Qt.PointingHandCursor)
        add.clicked.connect(self.add_dialog)
        lay.addWidget(add)
        self.listw = QListWidget()
        self.listw.setItemDelegate(ClipDelegate())
        self.listw.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.listw.setMouseTracking(True)
        self.listw.currentRowChanged.connect(self._on_select)
        lay.addWidget(self.listw, 1)
        row = QHBoxLayout()
        rm = QPushButton("حذف المحدد", objectName="Chip")
        rm.clicked.connect(self.remove_selected)
        clr = QPushButton("مسح الكل", objectName="Chip")
        clr.clicked.connect(self.clear_all)
        row.addWidget(rm)
        row.addWidget(clr)
        row.addStretch(1)
        lay.addLayout(row)

        f, c = card("✂️", "قص المقطع", "لهذا المقطع فقط")
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        self.trim_s = QDoubleSpinBox(suffix=" ث", decimals=1, maximum=99999, singleStep=0.5)
        self.trim_e = QDoubleSpinBox(suffix=" ث", decimals=1, maximum=99999, singleStep=0.5)
        self.trim_e.setSpecialValueText("للنهاية")
        g.addWidget(QLabel("من"), 0, 0)
        g.addWidget(self.trim_s, 0, 1)
        b1 = QPushButton("الوقت الحالي", objectName="Chip")
        b1.clicked.connect(lambda: self.trim_s.setValue(self.cur_time()))
        g.addWidget(b1, 0, 2)
        g.addWidget(QLabel("إلى"), 1, 0)
        g.addWidget(self.trim_e, 1, 1)
        b2 = QPushButton("الوقت الحالي", objectName="Chip")
        b2.clicked.connect(lambda: self.trim_e.setValue(self.cur_time()))
        g.addWidget(b2, 1, 2)
        c.addLayout(g)
        self.trim_s.valueChanged.connect(self._trim_changed)
        self.trim_e.valueChanged.connect(self._trim_changed)
        lay.addWidget(f)
        return p

    def add_files(self, paths):
        added = 0
        for path in paths:
            if Path(path).suffix.lower() not in VIDEO_EXT:
                continue
            info = E.probe(path)
            d = {"path": str(Path(path).resolve()), "info": info, "ts": 0.0, "te": 0.0,
                 "status": "", "prog": 0.0, "thumb": None}
            it = QListWidgetItem()
            it.setData(Qt.UserRole, d)
            it.setToolTip(d["path"])
            self.listw.addItem(it)
            self._make_thumb(it, d)
            added += 1
        self.count_lbl.setText(str(self.listw.count()))
        if added and self.listw.currentRow() < 0:
            self.listw.setCurrentRow(0)
        self._update_export_btn()

    def _make_thumb(self, it, d):
        png = os.path.join(self.tmp, f"thumb_{abs(hash(d['path']))}_{self.listw.count()}.png")

        def job():
            cmd = [E.FFMPEG, "-y", "-v", "error", "-ss", str(min(1.0, d["info"].duration / 3)),
                   "-i", d["path"], "-frames:v", "1", "-vf", "scale=240:-2", png]
            E.run_quiet(cmd, timeout=30)
            return png

        w = FuncWorker(job)

        def got(res, it=it):
            if isinstance(res, str) and os.path.exists(res):
                dd = it.data(Qt.UserRole)
                if dd is not None:
                    dd["thumb"] = QPixmap(res)
                    it.setData(Qt.UserRole, dd)
        w.result.connect(got)
        w.finished.connect(lambda w=w: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()

    def add_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "اختر المقاطع", "", "Videos (*.mp4 *.mkv *.mov *.avi *.webm *.flv *.m4v *.ts)")
        self.add_files(files)

    def remove_selected(self):
        r = self.listw.currentRow()
        if r >= 0 and not self.export_worker:
            self.listw.takeItem(r)
            self.count_lbl.setText(str(self.listw.count()))
            if self.listw.count() == 0:
                self._clear_preview()
            self._update_export_btn()

    def clear_all(self):
        if self.export_worker:
            return
        self.listw.clear()
        self.count_lbl.setText("0")
        self._clear_preview()
        self._update_export_btn()

    def current(self):
        it = self.listw.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _on_select(self, _row):
        d = self.current()
        if not d:
            return
        self.cut_in = self.cut_out = None
        self._sync_marks()
        self._build_audio_ui(d)
        self._loading = True
        self.trim_s.setValue(d["ts"])
        self.trim_e.setValue(d["te"])
        dur = d["info"].duration
        self.tl.set_duration(dur)
        start = 0.0 if self._in_cut_view() else min(dur * 0.3, 10)
        self.tl.set_pos(start)
        self._loading = False
        self._tl_label()
        self._load_strip(d)
        if self.cut_player:
            self.cut_player.stop()
            self._pending_seek = start
            self.cut_player.setSource(QUrl.fromLocalFile(d["path"]))
        if self._in_cut_view():
            self.preview_stale = True
        else:
            self.refresh_preview()
            self.schedule_live()

    def _trim_changed(self):
        if self._loading:
            return
        it = self.listw.currentItem()
        if not it:
            return
        d = it.data(Qt.UserRole)
        d["ts"], d["te"] = self.trim_s.value(), self.trim_e.value()
        it.setData(Qt.UserRole, d)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = []
        for u in e.mimeData().urls():
            p = Path(u.toLocalFile())
            if p.is_dir():
                paths += [str(x) for x in sorted(p.iterdir()) if x.suffix.lower() in VIDEO_EXT]
            else:
                paths.append(str(p))
        self.add_files(paths)

    # ---------------- preview ----------------
    def _preview_panel(self):
        p = QFrame(objectName="Panel")
        lay = QVBoxLayout(p)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        seg = QFrame()
        seg.setStyleSheet("QFrame{background:rgba(0,0,0,0.28);border-radius:12px;}")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(4, 4, 4, 4)
        sl.setSpacing(2)
        self.view_group = QButtonGroup(self)
        for i, t in [(3, "✂️  قص"), (0, "قبل / بعد"), (1, "الشكل النهائي"), (2, "●  لايف")]:
            b = QPushButton(t, objectName="Seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.view_group.addButton(b, i)
            sl.addWidget(b)
        self.view_group.button(3).setChecked(True)
        self.view_group.idClicked.connect(self._set_view)
        top.addWidget(seg)
        top.addStretch(1)
        self.live_state = QLabel("", objectName="Badge")
        self.live_state.hide()
        top.addWidget(self.live_state)
        lay.addLayout(top)

        self.stack = QStackedWidget()
        self.compare = CompareView()
        self.final_view = CompareView()
        self.final_view.compare = False
        self.final_view.title = "الشكل النهائي يظهر هنا"
        self.final_view.sub = "أضف مقطع عشان تشوف النتيجة"
        self.stack.addWidget(self.compare)
        self.stack.addWidget(self.final_view)
        self.stack.addWidget(self._live_widget())
        self.stack.addWidget(self._cut_widget())
        self.stack.setCurrentIndex(3)
        lay.addWidget(self.stack, 1)

        self.err_lbl = QLabel(objectName="Muted")
        self.err_lbl.setStyleSheet(f"color:{BAD};")
        self.err_lbl.setWordWrap(True)
        self.err_lbl.hide()
        lay.addWidget(self.err_lbl)

        tl = QHBoxLayout()
        tl.setSpacing(10)
        self.tl = Timeline()
        self.tl.scrubbed.connect(self._on_scrub)
        self.tl.released.connect(self._on_scrub_release)
        self.tl_lbl = QLabel("0:00.0", objectName="Value")
        self.tl_lbl.setMinimumWidth(64)
        self.seq_tl = Timeline()
        self.seq_tl.scrubbed.connect(self._on_seq_scrub)
        self.seq_tl.released.connect(self.schedule_live)
        self.seq_tl.hide()
        tl.addWidget(self.tl, 1)
        tl.addWidget(self.seq_tl, 1)
        tl.addWidget(self.tl_lbl)
        lay.addLayout(tl)

        # cut marks
        self.marks_row = QWidget()
        mk = QHBoxLayout(self.marks_row)
        mk.setContentsMargins(0, 0, 0, 0)
        mk.setSpacing(8)
        bi = QPushButton("⟦  بداية اللقطة  (I)", objectName="Chip")
        bi.clicked.connect(self.mark_in)
        bo = QPushButton("نهاية اللقطة  (O)  ⟧", objectName="Chip")
        bo.clicked.connect(self.mark_out)
        self.mark_lbl = QLabel("حدد بداية ونهاية اللقطة، بعدين أضفها للمونتاج", objectName="Muted")
        ba = QPushButton("➕  أضف للمونتاج  (A)", objectName="Accent")
        ba.clicked.connect(self.add_segment)
        mk.addWidget(bi)
        mk.addWidget(bo)
        mk.addWidget(self.mark_lbl, 1)
        mk.addWidget(ba)
        lay.addWidget(self.marks_row)
        # keyboard: English + the same physical keys on an Arabic layout
        keys = [("I", "ه", self.mark_in), ("O", "خ", self.mark_out), ("A", "ش", self.add_segment),
                ("N", "ى", self.next_clip), ("P", "ح", self.prev_clip),
                ("Space", None, self.toggle_play),
                ("Right", None, lambda: self.step(1.0)), ("Left", None, lambda: self.step(-1.0)),
                ("Shift+Right", None, lambda: self.step(5.0)), ("Shift+Left", None, lambda: self.step(-5.0)),
                (".", "ز", lambda: self.step_frame(1)), (",", "و", lambda: self.step_frame(-1))]
        for k1, k2, fn in keys:
            for k in (k1, k2):
                if k:
                    QShortcut(QKeySequence(k), self, activated=fn)
        return p

    # ---- fast cut view (real video player, no rendering)
    def _cut_widget(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        if HAVE_MM:
            self.cut_video = QVideoWidget()
            self.cut_video.setStyleSheet("background:#000;")
            self.cut_player = QMediaPlayer(self)
            self.cut_audio = QAudioOutput(self)
            self.cut_player.setAudioOutput(self.cut_audio)
            self.cut_player.setVideoOutput(self.cut_video)
            self.cut_player.positionChanged.connect(self._cut_pos)
            self.cut_player.mediaStatusChanged.connect(self._cut_status)
            self.cut_player.playbackStateChanged.connect(self._cut_state)
            self._pending_seek = None
            lay.addWidget(self.cut_video, 1)
        else:
            self.cut_player = None
            lbl = QLabel("وضع القص يحتاج مكتبة QtMultimedia", objectName="Muted")
            lbl.setAlignment(Qt.AlignCenter)
            lay.addWidget(lbl, 1)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.prev_btn = QPushButton("⏮ المقطع السابق (P)", objectName="Chip")
        self.prev_btn.clicked.connect(self.prev_clip)
        b5b = QPushButton("−5ث", objectName="Chip")
        b5b.clicked.connect(lambda: self.step(-5))
        bfb = QPushButton("◀ فريم", objectName="Chip")
        bfb.clicked.connect(lambda: self.step_frame(-1))
        self.play_btn = QPushButton("▶  تشغيل", objectName="Accent")
        self.play_btn.setMinimumWidth(110)
        self.play_btn.clicked.connect(self.toggle_play)
        bff = QPushButton("فريم ▶", objectName="Chip")
        bff.clicked.connect(lambda: self.step_frame(1))
        b5f = QPushButton("+5ث", objectName="Chip")
        b5f.clicked.connect(lambda: self.step(5))
        self.next_btn = QPushButton("المقطع التالي (N) ⏭", objectName="Chip")
        self.next_btn.clicked.connect(self.next_clip)
        self.cut_sound = Toggle("🔈")
        self.cut_sound.set_now(True)
        self.cut_sound.toggled.connect(lambda on: self.cut_player and self.cut_audio.setMuted(not on))
        bar.addWidget(self.next_btn)
        bar.addStretch(1)
        for b in (b5f, bff, self.play_btn, bfb, b5b):
            bar.addWidget(b)
        bar.addStretch(1)
        bar.addWidget(self.cut_sound)
        bar.addWidget(self.prev_btn)
        lay.addLayout(bar)
        hint = QLabel("مسافة: تشغيل/إيقاف  •  ← →: ثانية  •  Shift: ‏5 ثواني  •  , .: فريم  •  "
                      "I بداية  •  O نهاية  •  A أضف  •  N التالي", objectName="Hint")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignCenter)
        lay.addWidget(hint)
        return w

    def _in_cut_view(self):
        return self.stack.currentIndex() == 3 and self.cut_player is not None

    def _seek(self, sec, from_player=False):
        d = self.current()
        if not d:
            return
        sec = min(max(0.0, sec), d["info"].duration)
        self.tl.set_pos(sec)
        self._tl_label()
        if self.cut_player and not from_player:
            if self.cut_player.mediaStatus() in (QMediaPlayer.MediaStatus.LoadingMedia,
                                                 QMediaPlayer.MediaStatus.NoMedia):
                self._pending_seek = sec
            else:
                self.cut_player.setPosition(int(sec * 1000))
        if not self._in_cut_view():
            self.schedule_preview()

    def _on_scrub(self, sec):
        self._seek(sec)

    def _on_scrub_release(self):
        if self._in_cut_view():
            self.preview_stale = True
        else:
            self.schedule_live()

    def _cut_pos(self, ms):
        if self.cut_player and self.cut_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState \
                and not self.tl._drag:
            self.tl.set_pos(ms / 1000)
            self._tl_label()

    def _cut_status(self, st):
        if st in (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia) \
                and self._pending_seek is not None:
            self.cut_player.setPosition(int(self._pending_seek * 1000))
            self._pending_seek = None

    def _cut_state(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.play_btn.setText("⏸  إيقاف" if playing else "▶  تشغيل")
        if not playing:
            self.preview_stale = True

    def toggle_play(self):
        if not self.cut_player or not self.current():
            return
        if not self._in_cut_view():
            self.view_group.button(3).setChecked(True)
            self._set_view(3)
        if self.cut_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.cut_player.pause()
            self._seek(self.cut_player.position() / 1000, from_player=True)
        else:
            self.cut_player.play()

    def step(self, sec):
        if self.cut_player and self.cut_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.cut_player.pause()
        self._seek(self.cur_time() + sec)

    def step_frame(self, n):
        d = self.current()
        if d:
            self.step(n / max(1.0, d["info"].fps))

    def next_clip(self):
        r = self.listw.currentRow()
        if r < self.listw.count() - 1:
            self.listw.setCurrentRow(r + 1)

    def prev_clip(self):
        r = self.listw.currentRow()
        if r > 0:
            self.listw.setCurrentRow(r - 1)

    def _load_strip(self, d):
        if d.get("strip"):
            self.tl.set_strip(d["strip"])
            return
        self.tl.set_strip(None)
        dur = max(0.5, d["info"].duration)
        n = 24
        png = os.path.join(self.tmp, f"strip_{abs(hash(d['path']))}.png")
        fast = ["-skip_frame", "nokey"] if dur > 60 else []

        def job():
            E.run_quiet([E.FFMPEG, "-y", "-v", "error", *fast, "-i", d["path"], "-an",
                         "-vf", f"fps={n / dur:.5f},scale=-2:72,tile={n}x1", "-frames:v", "1", png],
                        timeout=180)
            return png
        w = FuncWorker(job)

        def got(res, path=d["path"]):
            if isinstance(res, str) and os.path.exists(res):
                pm = QPixmap(res)
                for i in range(self.listw.count()):
                    dd = self.listw.item(i).data(Qt.UserRole)
                    if dd["path"] == path:
                        dd["strip"] = pm
                        self.listw.item(i).setData(Qt.UserRole, dd)
                cur = self.current()
                if cur and cur["path"] == path:
                    self.tl.set_strip(pm)
        w.result.connect(got)
        w.finished.connect(lambda w=w: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()

    def _montage_panel(self):
        p = QFrame(objectName="Panel")
        lay = QVBoxLayout(p)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(6)
        head = QHBoxLayout()
        ic = QLabel("🎬", objectName="CardIcon")
        ic.setAlignment(Qt.AlignCenter)
        head.addWidget(ic)
        head.addWidget(QLabel("المونتاج", objectName="CardTitle"))
        self.mont_info = QLabel("ما فيه لقطات — اسحب اللقطات لترتيبها", objectName="Muted")
        head.addWidget(self.mont_info)
        head.addStretch(1)
        head.addWidget(QLabel("الانتقال"))
        self.trans_cb = QComboBox()
        for tt, v in [("قص مباشر", "none"), ("تلاشي", "fade"), ("فلاش أبيض", "fadewhite"),
                      ("زووم", "zoomin"), ("سحب", "slideleft"), ("دائرة", "circleopen")]:
            self.trans_cb.addItem(tt, v)
        head.addWidget(self.trans_cb)
        self.trans_dur = QComboBox()
        for tt, v in [("سريع 0.25ث", 0.25), ("عادي 0.35ث", 0.35), ("بطيء 0.6ث", 0.6)]:
            self.trans_dur.addItem(tt, v)
        self.trans_dur.setCurrentIndex(1)
        head.addWidget(self.trans_dur)
        dl = QPushButton("حذف اللقطة", objectName="Chip")
        dl.clicked.connect(self.remove_segment)
        cl = QPushButton("مسح", objectName="Chip")
        cl.clicked.connect(self.clear_segments)
        head.addWidget(dl)
        head.addWidget(cl)
        lay.addLayout(head)
        self.seglist = QListWidget()
        self.seglist.setItemDelegate(SegDelegate())
        self.seglist.setFlow(QListView.LeftToRight)
        self.seglist.setWrapping(False)
        self.seglist.setDragDropMode(QAbstractItemView.InternalMove)
        self.seglist.setDefaultDropAction(Qt.MoveAction)
        self.seglist.setFixedHeight(SegDelegate.H + 22)
        self.seglist.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.seglist.itemDoubleClicked.connect(self._jump_segment)
        self.seglist.model().rowsMoved.connect(lambda *_: (self.seglist.viewport().update(),
                                                           self._update_montage_info()))
        lay.addWidget(self.seglist)
        return p

    # ---- montage logic
    def _mark_text(self):
        a, b = self.cut_in, self.cut_out
        if a is None and b is None:
            self.mark_lbl.setText("حدد بداية ونهاية اللقطة، بعدين أضفها للمونتاج")
            return
        sa = fmt_time(a) if a is not None else "البداية"
        sb = fmt_time(b) if b is not None else "النهاية"
        d = self.current()
        dur = ((b if b is not None else (d["info"].duration if d else 0)) - (a or 0))
        self.mark_lbl.setText(f"اللقطة: من {sa} إلى {sb}  ({max(0, dur):.1f} ث)")

    def _sync_marks(self):
        self.tl.mark_in = self.cut_in
        self.tl.mark_out = self.cut_out
        self.tl.update()
        self._mark_text()

    def _sync_player_time(self):
        if self.cut_player and self.cut_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.tl.set_pos(self.cut_player.position() / 1000)

    def mark_in(self):
        if not self.current():
            return
        self._sync_player_time()
        self.cut_in = self.cur_time()
        if self.cut_out is not None and self.cut_out <= self.cut_in:
            self.cut_out = None
        self._sync_marks()

    def mark_out(self):
        if not self.current():
            return
        self._sync_player_time()
        self.cut_out = self.cur_time()
        if self.cut_in is not None and self.cut_in >= self.cut_out:
            self.cut_in = None
        self._sync_marks()

    def add_segment(self):
        d = self.current()
        if not d:
            return
        a = self.cut_in or 0.0
        b = self.cut_out if self.cut_out is not None else d["info"].duration
        if b - a < 0.3:
            QMessageBox.information(self, APP_NAME, "اللقطة قصيرة مرة — حدد بداية ونهاية أبعد.")
            return
        seg = {"path": d["path"], "info": d["info"], "start": round(a, 2), "end": round(b, 2),
               "thumb": None}
        it = QListWidgetItem()
        it.setData(Qt.UserRole, seg)
        it.setToolTip(f"{Path(d['path']).name}\n{fmt_time(a)} → {fmt_time(b)}\nدبل كليك للانتقال")
        self.seglist.addItem(it)
        self.seglist.scrollToItem(it)
        png = os.path.join(self.tmp, f"seg_{self.seglist.count()}_{int(time.time() * 1000)}.png")

        def job():
            E.run_quiet([E.FFMPEG, "-y", "-v", "error", "-ss", str(a + min(0.5, (b - a) / 2)),
                         "-i", d["path"], "-frames:v", "1", "-vf", "scale=240:-2", png], timeout=30)
            return png
        w = FuncWorker(job)

        def got(res, it=it):
            if isinstance(res, str) and os.path.exists(res):
                dd = it.data(Qt.UserRole)
                if dd is not None:
                    dd["thumb"] = QPixmap(res)
                    it.setData(Qt.UserRole, dd)
                    self._rebuild_seq()
        w.result.connect(got)
        w.finished.connect(lambda w=w: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()
        self.cut_in = self.cut_out = None
        self._sync_marks()
        self._update_montage_info()

    def remove_segment(self):
        r = self.seglist.currentRow()
        if r >= 0 and not self.export_worker:
            self.seglist.takeItem(r)
            self._update_montage_info()

    def clear_segments(self):
        if not self.export_worker:
            self.seglist.clear()
            self._update_montage_info()

    def segments(self):
        return [self.seglist.item(i).data(Qt.UserRole) for i in range(self.seglist.count())]

    def _update_montage_info(self):
        segs = self.segments()
        if not segs:
            self.mont_info.setText("ما فيه لقطات — حدد I و O وأضف")
        else:
            tot = sum(s["end"] - s["start"] for s in segs)
            self.mont_info.setText(f"{len(segs)} لقطات • {fmt_time(tot)}  —  اسحب اللقطات لترتيبها")
        had = getattr(self, "_seg_count", 0)
        self._seg_count = len(segs)
        self.mont_toggle.setEnabled(bool(segs))
        self.mont_toggle.setText(f"صدّر المونتاج كمقطع واحد ({len(segs)} لقطات)" if segs
                                 else "صدّر المونتاج كمقطع واحد (ما فيه لقطات)")
        self.mont_toggle.updateGeometry()
        if not segs:
            self.mont_toggle.set_now(False)
        elif had == 0:
            self.mont_toggle.set_now(True)
        self._rebuild_seq()
        self._update_export_btn()
        if getattr(self, "page", 0) == 2:
            self._cap_refresh_table()

    def _jump_segment(self, it):
        seg = it.data(Qt.UserRole)
        for i in range(self.listw.count()):
            if self.listw.item(i).data(Qt.UserRole)["path"] == seg["path"]:
                self.listw.setCurrentRow(i)
                break
        self._seek(seg["start"])
        self.cut_in, self.cut_out = seg["start"], seg["end"]
        self._sync_marks()

    def _live_widget(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.live_split = Toggle("نص قبل / نص بعد")
        self.live_split.set_now(True)
        self.live_split.toggled.connect(self.schedule_live)
        bar.addWidget(self.live_split)
        bar.addSpacing(12)
        bar.addWidget(QLabel("المدة"))
        self.live_dur = QComboBox()
        for t, v in [("3 ثواني", 3), ("5 ثواني", 5), ("8 ثواني", 8)]:
            self.live_dur.addItem(t, v)
        self.live_dur.setCurrentIndex(1)
        self.live_dur.currentIndexChanged.connect(self.schedule_live)
        bar.addWidget(self.live_dur)
        bar.addStretch(1)
        self.live_sound = Toggle("🔈 الصوت")
        self.live_sound.set_now(True)
        self.live_sound.toggled.connect(lambda on: hasattr(self, "audio_out") and
                                        self.audio_out.setMuted(not on))
        bar.addWidget(self.live_sound)
        rb = QPushButton("⟳ رندر الحين", objectName="Chip")
        rb.clicked.connect(self.refresh_live)
        bar.addWidget(rb)
        lay.addLayout(bar)
        hint = QLabel("المعاينة اللايف تشتغل وتعيد نفسها، وكل ما تغيّر إعداد يرندرها من جديد تلقائيًا "
                      "(بجودة معاينة أخف عشان تكون سريعة — التصدير النهائي بالجودة الكاملة).",
                      objectName="Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        if HAVE_MM:
            self.video = QVideoWidget()
            self.video.setStyleSheet("background:#000;border-radius:12px;")
            self.player = QMediaPlayer(self)
            self.player.setVideoOutput(self.video)
            self.audio_out = QAudioOutput(self)
            self.player.setAudioOutput(self.audio_out)
            try:
                self.player.setLoops(QMediaPlayer.Loops.Infinite)
            except AttributeError:
                self.player.setLoops(-1)
            lay.addWidget(self.video, 1)
        else:
            self.player = None
            lbl = QLabel("المعاينة اللايف تحتاج مكتبة QtMultimedia", objectName="Muted")
            lbl.setAlignment(Qt.AlignCenter)
            lay.addWidget(lbl, 1)
        self.live_files: list[str] = []
        return w

    # ---------------- pages ----------------
    PAGE_VIEWS = {0: [3], 1: [0, 1, 2], 2: [1, 2], 3: [2, 1], 4: [1, 2]}
    PAGE_DEFAULT = {0: 3, 1: 0, 2: 1, 3: 2, 4: 1}
    LEFT_OF = {0: 0, 1: 1, 2: 2, 3: 3, 4: 3}

    def set_page(self, i):
        self.page = i
        self.page_group.button(i).setChecked(True)
        self.left_stack.setCurrentIndex(self.LEFT_OF[i])
        self.right_stack.setCurrentIndex(i)
        ic, ttl, sub = self.PAGES[i]
        self.page_title.setText(f"{ic}  {ttl}")
        self.page_sub.setText(sub)
        self.montage_panel_w.setVisible(i == 0)
        self.marks_row.setVisible(i == 0)
        allowed = self.PAGE_VIEWS[i]
        for vid in (0, 1, 2, 3):
            self.view_group.button(vid).setVisible(vid in allowed)
        seq = i != 0 and self.seglist.count() > 0
        self.tl.setVisible(not seq)
        self.seq_tl.setVisible(seq)
        if seq:
            self._rebuild_seq()
        view = self.stack.currentIndex() if self.stack.currentIndex() in allowed else self.PAGE_DEFAULT[i]
        self.view_group.button(view).setChecked(True)
        self.preview_stale = True
        self._set_view(view)
        self._tl_label()
        if i == 1:
            self._refresh_library()
        if i == 2:
            self._cap_fill_tracks()
            self._cap_refresh_table()
        if i in (3, 4):
            # show the audio tracks of the clip that has the most tracks (montage or list)
            pool = [sg for sg in self.segments()] or \
                [self.listw.item(k).data(Qt.UserRole) for k in range(self.listw.count())]
            if pool:
                best = max(pool, key=lambda x: len(x["info"].audio_tracks))
                full = next((self.listw.item(k).data(Qt.UserRole) for k in range(self.listw.count())
                             if self.listw.item(k).data(Qt.UserRole)["path"] == best["path"]), best)
                self._build_audio_ui(full)
            self._update_summary()

    def _seq_durs(self):
        return [max(0.2, sg["end"] - sg["start"]) for sg in self.segments()]

    def _rebuild_seq(self):
        segs = self.segments()
        if not segs:
            self.seq_tl.blocks = []
            self.seq_tl.update()
            if self.page != 0:
                self.tl.show()
                self.seq_tl.hide()
            return
        durs = self._seq_durs()
        total = sum(durs)
        self.seq_tl.set_duration(total)
        blocks, acc = [], 0.0
        for sg, d in zip(segs, durs):
            blocks.append((acc, acc + d, sg.get("thumb")))
            acc += d
        self.seq_tl.blocks = blocks
        self.seq_tl.set_pos(min(self.seq_tl.pos, total))
        if self.page != 0:
            self.tl.hide()
            self.seq_tl.show()

    def _seq_mode(self):
        return self.page != 0 and self.seglist.count() > 0

    def preview_target(self):
        """(clip-dict, time) the preview should show: a montage position on pages 2/3."""
        if self._seq_mode():
            segs, durs = self.segments(), self._seq_durs()
            t, acc = self.seq_tl.pos, 0.0
            for k, (sg, d) in enumerate(zip(segs, durs)):
                if t < acc + d or k == len(segs) - 1:
                    return sg, sg["start"] + min(d - 0.05, max(0.0, t - acc))
                acc += d
        d = self.current()
        return d, self.tl.pos

    def _on_seq_scrub(self, sec):
        self._tl_label()
        self.preview_timer.start()

    def _set_view(self, i):
        self.stack.setCurrentIndex(i)
        if i != 3 and self.cut_player:
            self.cut_player.pause()
        if i == 2:
            self.refresh_live()
        elif self.player:
            self.player.pause()
        if i in (0, 1) and getattr(self, "preview_stale", True):
            self.preview_stale = False
            self.refresh_preview()

    def cur_time(self):
        return self.tl.pos

    def _tl_label(self, *_):
        if self._seq_mode():
            self.tl_lbl.setText(fmt_time(self.seq_tl.pos))
        else:
            self.tl_lbl.setText(fmt_time(self.cur_time()))

    def _clear_preview(self):
        self.compare.set_images(None, None)
        self.final_view.set_images(None, None)
        if getattr(self, "cut_player", None):
            self.cut_player.stop()
            self.cut_player.setSource(QUrl())
        self.tl.set_strip(None)
        if self.player:
            self.player.stop()

    def schedule_preview(self):
        if not self._loading:
            self.preview_timer.start()
            self.schedule_live()

    def refresh_preview(self):
        d, tt = self.preview_target()
        if not d:
            return
        if self.preview_running:
            self.preview_pending = True
            return
        self.preview_running = True
        self.gen += 1
        self.compare.busy = self.final_view.busy = True
        self.compare.update()
        self.final_view.update()
        ps = self.read_settings()
        t_out = self.seq_tl.pos if self._seq_mode() else max(0.0, tt - (d.get("ts") or 0))
        W, H = E.out_dims(ps, d["info"])
        ps.text_pngs = render_texts(ps.text_layers, W, H, self.tmp, at=t_out)
        if ps.cap_on:
            cp = caption_still(self.cap_lines_ctx(), self.cap_style, W, H, t_out, self.tmp)
            if cp:
                ps.text_pngs.append([cp, 0, 0])
        w = PreviewWorker(self.gen, d["path"], tt, ps, d["info"], self.tmp, self.frame_cache)
        w.done.connect(self._preview_done)
        w.finished.connect(lambda w=w: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()

    def _preview_done(self, gen, before, enh, final, err):
        self.preview_running = False
        self.compare.busy = self.final_view.busy = False
        if gen == self.gen:
            b, a, f = QPixmap(before), QPixmap(enh), QPixmap(final)
            s = self.read_settings()
            self.compare.guard = list(self.facecam_rect) if s.protect_face else None
            self.final_view.guard = (list(self.facecam_rect)
                                     if s.protect_face and s.layout == "landscape" else None)
            self.compare.set_images(b if not b.isNull() else None, a if not a.isNull() else None)
            self.final_view.set_images(None, f if not f.isNull() else None)
            self.err_lbl.setVisible(bool(err))
            self.err_lbl.setText(("خطأ في المعاينة: " + err.strip().splitlines()[-1]) if err.strip() else "")
        keep = {f"enh_{gen}.png", f"final_{gen}.png"}
        for old in Path(self.tmp).glob("*_*.png"):
            if (old.name.startswith("enh_") or old.name.startswith("final_")) and old.name not in keep:
                try:
                    old.unlink()
                except OSError:
                    pass
        if self.preview_pending:
            self.preview_pending = False
            self.refresh_preview()

    # ---- live ----
    def schedule_live(self, *_):
        if not self._loading and self.stack.currentIndex() == 2:
            self.live_timer.start()

    def refresh_live(self):
        d, tt = self.preview_target()
        if not d or not self.player or self.export_worker:
            return
        if self.live_running:
            self.live_pending = True
            return
        self.live_running = True
        self.live_gen += 1
        self._live_badge("⏺ يرندر…", ACCENT2)
        dur = float(self.live_dur.currentData())
        t = min(tt, max(0.0, d["info"].duration - dur))
        s = self.read_settings()
        t_out = self.seq_tl.pos if self._seq_mode() else max(0.0, t - (d.get("ts") or 0))
        W, H = E.out_dims(s, d["info"])
        items = []
        for it in render_texts(s.text_layers, W, H, self.tmp):
            a, b = it[1] - t_out, (it[2] - t_out if it[2] else 0)
            if it[2] and b <= 0:
                continue
            anim = it[3] if a >= 0 else "none"
            items.append([it[0], max(0.0, a), max(0.0, b) if it[2] else 0, anim, it[4], it[5]])
        s.text_pngs = items
        if s.cap_on:
            lines = []
            for ln in self.cap_lines_ctx():
                if ln["e"] > t_out and ln["s"] < t_out + dur:
                    lines.append(dict(ln, s=ln["s"] - t_out, e=ln["e"] - t_out,
                                      words=[dict(w, s=w["s"] - t_out, e=w["e"] - t_out) for w in ln["words"]]))
            s.cap_stream = build_caption_stream(lines, self.cap_style, W, H, dur, self.tmp,
                                                f"live{self.live_gen}") if lines else []
        w = LiveWorker(self.live_gen, d["path"], t, dur, s, d["info"],
                       self.live_split.isChecked() and True, self.gpu_ok and s.use_gpu, self.tmp)
        w.done.connect(self._live_done)
        w.finished.connect(lambda w=w: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()

    def _live_badge(self, text, color):
        self.live_state.show()
        self.live_state.setText(text)
        c = QColor(color)
        self.live_state.setStyleSheet(
            f"background:rgba({c.red()},{c.green()},{c.blue()},0.15);color:{color};"
            f"border:1px solid rgba({c.red()},{c.green()},{c.blue()},0.4);")

    def _live_done(self, gen, path, err):
        self.live_running = False
        if path and gen == self.live_gen:
            self.player.setSource(QUrl.fromLocalFile(path))
            if self.stack.currentIndex() == 2:
                self.player.play()
            self.live_files.append(path)
            self._live_badge("● LIVE", BAD)
            while len(self.live_files) > 2:
                old = self.live_files.pop(0)
                try:
                    os.remove(old)
                except OSError:
                    pass
        elif not path:
            self._live_badge("خطأ في الرندر", BAD)
            self.err_lbl.setVisible(True)
            self.err_lbl.setText("خطأ في المعاينة اللايف: " + (err.strip().splitlines() or [""])[-1])
        if self.live_pending:
            self.live_pending = False
            self.refresh_live()

    # ---------------- settings ----------------
    def _scroll_panel(self):
        p = QFrame(objectName="Panel")
        p.setMinimumWidth(390)
        outer = QVBoxLayout(p)
        outer.setContentsMargins(8, 10, 8, 10)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(12)
        sc.setWidget(inner)
        outer.addWidget(sc)
        p.scroll = sc
        return p, lay

    def _settings_panel(self):
        self.filters_panel, lay = self._scroll_panel()
        self.text_panel, lay_t = self._scroll_panel()
        self.audio_panel, lay_a = self._scroll_panel()
        self.export_panel, lay_e = self._scroll_panel()

        # style
        f, c = card("🎨", "الستايل", "اختر ستايل جاهز، بعدين عدّل على ذوقك")
        self.preset = QComboBox()
        self._fill_presets()
        self.preset.activated.connect(self._apply_preset)
        c.addWidget(self.preset)
        r = QHBoxLayout()
        sv = QPushButton("💾 حفظ ستايلي", objectName="Chip")
        sv.clicked.connect(self._save_preset)
        dl = QPushButton("حذف", objectName="Chip")
        dl.clicked.connect(self._delete_preset)
        r.addWidget(sv)
        r.addWidget(dl)
        r.addStretch(1)
        c.addLayout(r)
        lay.addWidget(f)

        # facecam protection
        f, c = card("🎥", "الفيس كام", "خلّ وجهك مثل ما هو — بدون أي فلتر أو تعديل")
        self.protect = Toggle("احمِ الفيس كام (يبقى أصلي 100%)")
        self.protect.toggled.connect(self.schedule_preview)
        c.addWidget(self.protect)
        r = QHBoxLayout()
        self.detect_btn = QPushButton("🔍 تحديد تلقائي", objectName="Accent")
        self.detect_btn.clicked.connect(self._auto_detect)
        man = QPushButton("✏️ تعديل يدوي", objectName="Chip")
        man.clicked.connect(self._pick_facecam)
        r.addWidget(self.detect_btn, 1)
        r.addWidget(man)
        c.addLayout(r)
        self.face_msg = QLabel("اضغط «تحديد تلقائي» وأنا ألقى مكان الكاميرا", objectName="Muted")
        self.face_msg.setWordWrap(True)
        c.addWidget(self.face_msg)
        self.face_pad = LabeledSlider("وسّع التحديد (يشمل إطارك واسمك)", 0, 0.4, 0.0, fmt=pct,
                                      tip="لو إطار OBS حقك أو اسمك طالع برا المربع، كبّر هذا")
        c.addWidget(self.face_pad)
        lay.addWidget(f)

        # colour
        f, c = card("🌈", "الألوان")
        self.lut = QComboBox()
        c.addWidget(QLabel("الفلتر (LUT)"))
        lr = QHBoxLayout()
        lr.addWidget(self.lut, 1)
        imp = QPushButton("استيراد…", objectName="Chip")
        imp.setToolTip("أضف أي فلتر .cube عندك")
        imp.clicked.connect(self._import_lut)
        lr.addWidget(imp)
        c.addLayout(lr)
        self.lut_str = LabeledSlider("قوة الفلتر", 0, 2, 1.0, fmt=pct,
                                     tip="100% = الفلتر كامل. فوق 100% = أقوى من الفلتر الأصلي")
        self.contrast = LabeledSlider("التباين", 0.7, 1.4, 1.0)
        self.bright = LabeledSlider("السطوع", -0.15, 0.15, 0.0, fmt=signed)
        self.sat = LabeledSlider("التشبّع", 0.5, 1.6, 1.0)
        self.vib = LabeledSlider("الحيوية (Vibrance)", 0, 1, 0.0, fmt=pct,
                                 tip="يقوّي الألوان الباهتة بدون ما يحرق الألوان القوية")
        self.gamma = LabeledSlider("الظلال (Gamma)", 0.7, 1.4, 1.0, tip="أعلى = يفتح المناطق الغامقة")
        for w in (self.lut_str, self.contrast, self.bright, self.sat, self.vib, self.gamma):
            c.addWidget(w)
        lay.addWidget(f)

        # audio
        f, c = card("🔊", "الصوت", "تراكات OBS — ارفع ونزّل كل تراك لحاله (ينطبق على كل المقاطع)")
        self.audio_wrap = QWidget()
        self.audio_lay = QVBoxLayout(self.audio_wrap)
        self.audio_lay.setContentsMargins(0, 0, 0, 0)
        self.audio_lay.setSpacing(8)
        self.audio_empty = QLabel("أضف مقطع عشان أعرض تراكات الصوت", objectName="Muted")
        self.audio_lay.addWidget(self.audio_empty)
        c.addWidget(self.audio_wrap)
        lay_a.addWidget(f)

        # background music
        f, c = card("🎵", "موسيقى خلفية", "حط أغنية ورا المقطع أو المونتاج كامل")
        mrow = QHBoxLayout()
        self.music_lbl = QLabel("ما فيه موسيقى", objectName="Muted")
        self.music_lbl.setWordWrap(True)
        self.music_lbl.setMinimumWidth(60)
        mrow.addWidget(self.music_lbl, 1)
        mb = QPushButton("📥 اختر أغنية", objectName="Accent")
        mb.clicked.connect(self._import_music)
        mx = QPushButton("✕", objectName="Chip")
        mx.clicked.connect(self._clear_music)
        mrow.addWidget(mb)
        mrow.addWidget(mx)
        c.addLayout(mrow)
        self.music_box = QWidget()
        ml = QVBoxLayout(self.music_box)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(8)
        self.music_vol = LabeledSlider("صوت الموسيقى", 0, 1.5, 0.35, fmt=pct)
        self.music_start = LabeledSlider("تبدأ من (داخل الأغنية)", 0, 1, 0.0, scale=10, fmt=fmt_time)
        self.music_fin = LabeledSlider("دخول تدريجي", 0, 5, 1.0, scale=10, fmt=lambda v: f"{v:.1f} ث")
        self.music_fout = LabeledSlider("خروج تدريجي", 0, 8, 2.0, scale=10, fmt=lambda v: f"{v:.1f} ث")
        self.music_loop = Toggle("كرر الأغنية لو المقطع أطول")
        self.music_loop.set_now(True)
        self.music_duck = Toggle("نزّل الموسيقى تلقائيًا لما تتكلم / يصير أكشن")
        for w in (self.music_vol, self.music_start, self.music_fin, self.music_fout,
                  self.music_loop, self.music_duck):
            ml.addWidget(w)
        for w in (self.music_vol, self.music_start, self.music_fin, self.music_fout):
            w.changed.connect(self.schedule_live)
        self.music_loop.toggled.connect(self.schedule_live)
        self.music_duck.toggled.connect(self.schedule_live)
        mh = QLabel("اسمعها في «● لايف» قبل التصدير", objectName="Hint")
        mh.setWordWrap(True)
        ml.addWidget(mh)
        c.addWidget(self.music_box)
        self.music_box.hide()
        self.music_name = ""
        lay_a.addWidget(f)
        nx3 = QPushButton("التالي: التصدير  ←", objectName="Accent")
        nx3.clicked.connect(lambda: self.set_page(4))
        lay_a.addWidget(nx3)
        lay_a.addStretch(1)

        # realism
        f, c = card("✨", "وضع الواقعية", "إضاءة سينمائية، عمق، توهج خفيف للإضاءات، وحبيبات فيلم")
        self.realism = LabeledSlider("قوة الواقعية", 0, 1, 0.0, fmt=pct,
                                     tip="يعطي إحساس واقعي سينمائي للمقطع.\n"
                                         "(مو DLSS 5 — هذا تأثير على الفيديو نفسه)")
        c.addWidget(self.realism)
        lay.addWidget(f)

        # clarity
        f, c = card("🔎", "الوضوح والحدة")
        self.denoise = LabeledSlider("إزالة التشويش", 0, 3, 1, scale=1,
                                     fmt=lambda v: ["إيقاف", "خفيف", "متوسط", "قوي"][int(v)],
                                     tip="يشيل البكسلة والتشويش الخفيف من التسجيل")
        self.sharp = LabeledSlider("الحدة الذكية (CAS)", 0, 1, 0.45, fmt=pct,
                                   tip="نفس فكرة FidelityFX CAS — تحدّد التفاصيل بدون هالات")
        c.addWidget(self.denoise)
        c.addWidget(self.sharp)
        lay.addWidget(f)

        # layout
        f, c = card("📐", "الشكل")
        self.layout_cb = QComboBox()
        for t, v in [("تحسين فقط — نفس شكل المقطع", "landscape"),
                     ("تحويل لعمودي — ستايل الستريم (ضبابي + كام + لعب)", "vertical_stream"),
                     ("تحويل لعمودي — اللعب بالنص وخلفه ضبابي", "vertical_game"),
                     ("تحويل لعمودي — خلفية ضبابية", "vertical_blur"),
                     ("تحويل لعمودي — فيس كام + اللعب", "vertical_facecam"),
                     ("تحويل لعمودي — قص للوسط", "vertical_crop")]:
            self.layout_cb.addItem(t, v)
        c.addWidget(self.layout_cb)
        self.res_box = QWidget()
        rl = QVBoxLayout(self.res_box)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(QLabel("الدقة"))
        self.res_cb = QComboBox()
        for t, v in [("نفس المقطع (ننصح فيها للتيك توك)", "source"), ("1080p", "1080"),
                     ("1440p (2K) — ليوتيوب", "1440"), ("2160p (4K) — ليوتيوب", "2160")]:
            self.res_cb.addItem(t, v)
        rl.addWidget(self.res_cb)
        c.addWidget(self.res_box)
        self.zoom = LabeledSlider("تكبير اللعب", 1.0, 2.0, 1.0, fmt=pct)
        self.crop_c = LabeledSlider("مكان القص (يسار ← → يمين)", 0, 1, 0.5, fmt=pct)
        c.addWidget(self.zoom)
        c.addWidget(self.crop_c)
        self.face_box = QWidget()
        fl = QVBoxLayout(self.face_box)
        fl.setContentsMargins(0, 4, 0, 0)
        fl.setSpacing(10)
        fh_ = QLabel("مكان الكاميرا يتحدد من بطاقة «الفيس كام» فوق", objectName="Hint")
        fh_.setWordWrap(True)
        fl.addWidget(fh_)
        self.face_ratio = LabeledSlider("حجم الكاميرا من الشاشة", 0.25, 0.55, 0.4, fmt=pct)
        fl.addWidget(self.face_ratio)
        self.face_pos = QComboBox()
        self.face_pos.addItem("الكاميرا فوق", True)
        self.face_pos.addItem("الكاميرا تحت", False)
        fl.addWidget(self.face_pos)
        c.addWidget(self.face_box)

        # stream layout
        self.stream_box = QWidget()
        stl = QVBoxLayout(self.stream_box)
        stl.setContentsMargins(0, 4, 0, 0)
        stl.setSpacing(10)
        sh = QLabel("", objectName="Hint")
        sh.setWordWrap(True)
        self.stream_hint = sh
        stl.addWidget(sh)
        self.game_h = LabeledSlider("طول اللعب", 0.4, 0.95, 0.80, fmt=pct)
        self.game_y = LabeledSlider("مكان اللعب (فوق ← → تحت)", 0.2, 0.8, 0.56, fmt=pct)
        self.cam_w = LabeledSlider("حجم الكام", 0.2, 1.0, 0.5, fmt=pct)
        self.cam_x = LabeledSlider("مكان الكام (يسار ← → يمين)", 0, 1, 0.5, fmt=pct)
        self.cam_y = LabeledSlider("ارتفاع الكام (فوق ← → تحت)", 0, 0.8, 0.09, fmt=pct)
        stl.addWidget(self.game_h)
        stl.addWidget(self.game_y)
        self.cam_place_box = QWidget()
        cpl = QVBoxLayout(self.cam_place_box)
        cpl.setContentsMargins(0, 0, 0, 0)
        cpl.setSpacing(10)
        stl.addWidget(self.cam_place_box)
        stl = cpl
        for w in (self.cam_w, self.cam_x, self.cam_y):
            stl.addWidget(w)
        stl.addWidget(QLabel("إطار الكام"))
        orow2 = QHBoxLayout()
        self.ov_lbl = QLabel("بدون إطار", objectName="Muted")
        self.ov_lbl.setWordWrap(True)
        self.ov_lbl.setMinimumWidth(60)
        orow2.addWidget(self.ov_lbl, 1)
        ovb = QPushButton("📥 إضافة إطار (PNG / WEBM)", objectName="Accent")
        ovb.setToolTip("ارفع إطار الفيس كام حقك (نفس اللي تستخدمه في OBS).\n"
                       "لو فيه فتحة شفافة بالنص، أحط الكام داخلها تلقائيًا.")
        ovb.clicked.connect(self._import_overlay)
        ovx = QPushButton("✕", objectName="Chip")
        ovx.clicked.connect(self._clear_overlay)
        orow2.addWidget(ovb)
        orow2.addWidget(ovx)
        stl.addLayout(orow2)
        self.border_box = QWidget()
        bl = QHBoxLayout(self.border_box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(QLabel("أو حد بسيط:"))
        self.cam_border = QComboBox()
        for tt, v in [("بدون", "none"), ("أبيض", "white"), ("أسود", "black"), ("أحمر", "accent")]:
            self.cam_border.addItem(tt, v)
        bl.addWidget(self.cam_border, 1)
        stl.addWidget(self.border_box)
        c.addWidget(self.stream_box)

        # camera colour (shared by facecam layouts)
        self.cam_color_box = QWidget()
        ccl = QVBoxLayout(self.cam_color_box)
        ccl.setContentsMargins(0, 4, 0, 0)
        ccl.setSpacing(8)
        self.face_lut_lbl = QLabel("فلتر الكاميرا")
        ccl.addWidget(self.face_lut_lbl)
        self.face_lut = QComboBox()
        ccl.addWidget(self.face_lut)
        self.face_str = LabeledSlider("قوة فلتر الكاميرا", 0, 2, 0.7, fmt=pct)
        ccl.addWidget(self.face_str)
        c.addWidget(self.cam_color_box)
        lay.addWidget(f)

        # text & logos
        self._build_caption_style_card(lay_t)
        self._build_text_card(lay_t)
        nx2 = QPushButton("التالي: الصوت  ←", objectName="Accent")
        nx2.clicked.connect(lambda: self.set_page(3))
        lay_t.addWidget(nx2)
        lay_t.addStretch(1)

        # export
        f, c = card("🚀", "التصدير")
        self.codec = QComboBox()
        for t, v in [("H.264 — الأفضل لتيك توك وانستقرام", "h264"),
                     ("HEVC (H.265) — جودة أعلى بحجم أقل", "hevc"),
                     ("AV1 — الأحدث (يوتيوب)", "av1")]:
            self.codec.addItem(t, v)
        c.addWidget(self.codec)
        self.quality = QComboBox()
        for t, v in [("الجودة: قصوى", 15), ("الجودة: عالية جدًا (ننصح فيها)", 17),
                     ("الجودة: عالية", 20), ("الجودة: متوسطة — حجم صغير", 23)]:
            self.quality.addItem(t, v)
        c.addWidget(self.quality)
        self.fps = QComboBox()
        for t, v in [("الفريمات: نفس المقطع", "source"), ("60 فريم", "60"), ("30 فريم", "30")]:
            self.fps.addItem(t, v)
        c.addWidget(self.fps)
        self.gpu_chk = Toggle("استخدم كرت NVIDIA (أسرع بكثير)")
        self.gpu_chk.set_now(True)
        c.addWidget(self.gpu_chk)
        c.addWidget(QLabel("مجلد الحفظ"))
        orow = QHBoxLayout()
        self.out_dir = QLineEdit(readOnly=True, placeholderText="بجانب المقطع الأصلي")
        orow.addWidget(self.out_dir, 1)
        ob = QPushButton("…", objectName="Chip")
        ob.clicked.connect(self._choose_out)
        oc = QPushButton("✕", objectName="Chip")
        oc.clicked.connect(lambda: self.out_dir.setText(""))
        orow.addWidget(ob)
        orow.addWidget(oc)
        c.addLayout(orow)
        self.mont_toggle = Toggle("صدّر المونتاج كمقطع واحد (ما فيه لقطات)")
        self.mont_toggle.setEnabled(False)
        self.mont_toggle.toggled.connect(lambda *_: (self._update_export_btn(), self._update_summary()))
        c.insertWidget(0, self.mont_toggle)
        lay_e.addWidget(f)
        lay_e.addStretch(1)
        nxt = QPushButton("التالي: النصوص والكابشن  ←", objectName="Accent")
        nxt.clicked.connect(lambda: self.set_page(2))
        lay.addWidget(nxt)
        lay.addStretch(1)

        for w in (self.lut_str, self.contrast, self.bright, self.sat, self.vib, self.gamma,
                  self.realism, self.denoise, self.sharp, self.zoom, self.crop_c,
                  self.face_ratio, self.face_str, self.face_pad, self.game_h, self.game_y,
                  self.cam_w, self.cam_x, self.cam_y):
            w.changed.connect(self.schedule_preview)
        for cb in (self.lut, self.layout_cb, self.res_cb, self.face_pos, self.face_lut, self.fps,
                   self.cam_border):
            cb.currentIndexChanged.connect(self.schedule_preview)
        self.layout_cb.currentIndexChanged.connect(self._update_visibility)
        self.protect.toggled.connect(self._update_visibility)
        self.lut.currentIndexChanged.connect(self._sync_library_selection)
        self._fill_luts()

    def _fill_luts(self, select=None, face_select=None):
        cur = select if select is not None else self.lut.currentData()
        fcur = face_select if face_select is not None else self.face_lut.currentData()
        for cb, sel in ((self.lut, cur), (self.face_lut, fcur)):
            cb.blockSignals(True)
            cb.clear()
            cb.addItem("بدون فلتر", "")
            for n in E.list_luts():
                cb.addItem(LUT_NAMES.get(n, n.rsplit(".", 1)[0]), n)
            i = cb.findData(sel or "")
            cb.setCurrentIndex(max(0, i))
            cb.blockSignals(False)

    def _fill_presets(self):
        self.preset.blockSignals(True)
        self.preset.clear()
        self.preset.addItem("— اختر ستايل —", None)
        for k in E.BUILTIN_PRESETS:
            self.preset.addItem("★ " + k, ("b", k))
        for k in self.user_presets:
            self.preset.addItem("● " + k, ("u", k))
        self.preset.blockSignals(False)

    def _apply_preset(self, _i):
        d = self.preset.currentData()
        if not d:
            return
        src, name = d
        vals = (E.BUILTIN_PRESETS if src == "b" else self.user_presets).get(name, {})
        s = self.read_settings()
        base = E.Settings()
        for k in COLOR_KEYS:
            setattr(s, k, vals.get(k, getattr(base, k)))
        self.apply_settings(s)
        self.schedule_preview()

    def _save_preset(self):
        name, ok = QInputDialog.getText(self, "حفظ ستايل", "اسم الستايل:")
        if ok and name.strip():
            s = self.read_settings()
            self.user_presets[name.strip()] = {k: getattr(s, k) for k in COLOR_KEYS}
            self._save_json("presets.json", self.user_presets)
            self._fill_presets()
            self.preset.setCurrentIndex(self.preset.findData(("u", name.strip())))

    def _delete_preset(self):
        d = self.preset.currentData()
        if d and d[0] == "u":
            self.user_presets.pop(d[1], None)
            self._save_json("presets.json", self.user_presets)
            self._fill_presets()
        elif d:
            QMessageBox.information(self, APP_NAME, "الستايلات الجاهزة (★) ما تنحذف.")

    def _import_lut(self):
        files, _ = QFileDialog.getOpenFileNames(self, "اختر فلاتر LUT (تقدر تختار أكثر من واحد)", "",
                                                "LUT (*.cube *.3dl *.dat *.m3d *.csp)")
        self._import_lut_files(files)

    def _import_lut_folder(self):
        d = QFileDialog.getExistingDirectory(self, "اختر مجلد الفلاتر")
        if d:
            files = [str(x) for x in Path(d).rglob("*") if x.suffix.lower() in E.LUT_EXT]
            if not files:
                QMessageBox.information(self, APP_NAME, "ما لقيت فلاتر (.cube / .3dl) في هذا المجلد.")
                return
            self._import_lut_files(files)

    def _import_lut_files(self, files):
        if not files:
            return
        names, bad = [], 0
        for f in files:
            try:
                names.append(E.import_lut(f))
            except OSError:
                bad += 1
        if not names:
            QMessageBox.warning(self, APP_NAME, "ما قدرت أستورد الفلاتر.")
            return
        self._fill_luts(select=names[-1])
        self.lib_cache.clear() if hasattr(self, "lib_cache") else None
        self._refresh_library()
        self.schedule_preview()
        self.status.setText(f"تم استيراد {len(names)} فلتر ✓" + (f" — {bad} ما زبطت" if bad else ""))

    # ---- filter library (page 2, left)
    def _library_panel(self):
        p = QFrame(objectName="Panel")
        p.setMinimumWidth(300)
        lay = QVBoxLayout(p)
        lay.setContentsMargins(14, 16, 14, 14)
        lay.setSpacing(10)
        head = QHBoxLayout()
        ic = QLabel("🎨", objectName="CardIcon")
        ic.setAlignment(Qt.AlignCenter)
        head.addWidget(ic)
        head.addWidget(QLabel("مكتبة الفلاتر", objectName="CardTitle"))
        head.addStretch(1)
        rf = QPushButton("⟳", objectName="Chip")
        rf.setToolTip("حدّث الصور على اللقطة الحالية")
        rf.clicked.connect(lambda: (self.lib_cache.clear(), self._refresh_library()))
        head.addWidget(rf)
        lay.addLayout(head)
        row = QHBoxLayout()
        b1 = QPushButton("＋ استيراد فلاتر", objectName="Accent")
        b1.clicked.connect(self._import_lut)
        b2 = QPushButton("📁 من مجلد", objectName="Chip")
        b2.clicked.connect(self._import_lut_folder)
        row.addWidget(b1, 1)
        row.addWidget(b2)
        lay.addLayout(row)
        hint = QLabel("يقبل .cube و .3dl (من دافنشي، Premiere، أو أي باك فلاتر). اضغط على أي فلتر عشان تجربه.",
                      objectName="Muted")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.lib = QListWidget(objectName="Library")
        self.lib.setViewMode(QListView.IconMode)
        self.lib.setIconSize(QSize(132, 74))
        self.lib.setGridSize(QSize(146, 120))
        self.lib.setResizeMode(QListView.Adjust)
        self.lib.setMovement(QListView.Static)
        self.lib.setWordWrap(True)
        self.lib.setSpacing(4)
        self.lib.itemClicked.connect(self._lib_clicked)
        lay.addWidget(self.lib, 1)
        self.lib_cache: dict = {}
        self.lib_gen = 0
        return p

    def _lib_clicked(self, it):
        name = it.data(Qt.UserRole)
        i = self.lut.findData(name)
        if i >= 0:
            self.lut.setCurrentIndex(i)
            if name and self.lut_str.value() < 0.999:
                self.lut_str.setValue(1.0)

    def _sync_library_selection(self, *_):
        if not hasattr(self, "lib"):
            return
        cur = self.lut.currentData() or ""
        for i in range(self.lib.count()):
            if (self.lib.item(i).data(Qt.UserRole) or "") == cur:
                self.lib.blockSignals(True)
                self.lib.setCurrentRow(i)
                self.lib.blockSignals(False)
                break

    def _refresh_library(self):
        names = [""] + E.list_luts()
        self.lib.clear()
        for n in names:
            it = QListWidgetItem(LUT_NAMES.get(n, n.rsplit(".", 1)[0]) if n else "بدون فلتر")
            it.setData(Qt.UserRole, n)
            it.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            if n in self.lib_cache:
                it.setIcon(QIcon(self.lib_cache[n]))
            self.lib.addItem(it)
        self._sync_library_selection()
        d, tt = self.preview_target()
        if not d:
            return
        todo = [n for n in names if n not in self.lib_cache]
        if not todo:
            return
        self.lib_gen += 1
        gen, tmp, cache = self.lib_gen, self.tmp, self.frame_cache

        def job():
            key = (d["path"], round(tt, 1))
            src = cache.get(key)
            if not src or not os.path.exists(src):
                src = os.path.join(tmp, f"src_{abs(hash(key))}.png")
                ok, _ = E.run_frame(E.frame_command(d["path"], src, tt, None, d["info"]))
                if not ok:
                    return gen, {}
                cache[key] = src
            out = {}
            for n in todo:
                dst = os.path.join(tmp, f"lib_{gen}_{abs(hash(n))}.png")
                vf = "scale=264:-2" + (f",lut3d=file={n}:interp=tetrahedral" if n else "")
                r = E.run_quiet([E.FFMPEG, "-y", "-v", "error", "-i", src, "-vf", vf,
                                 "-frames:v", "1", dst], cwd=str(E.LUT_DIR), timeout=30)
                if r.returncode == 0:
                    out[n] = dst
            return gen, out
        w = FuncWorker(job)
        w.result.connect(self._library_ready)
        w.finished.connect(lambda w=w: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()

    def _library_ready(self, res):
        if isinstance(res, Exception):
            return
        gen, out = res
        for n, path in out.items():
            pm = QPixmap(path)
            if not pm.isNull():
                self.lib_cache[n] = pm
        for i in range(self.lib.count()):
            n = self.lib.item(i).data(Qt.UserRole) or ""
            if n in self.lib_cache:
                self.lib.item(i).setIcon(QIcon(self.lib_cache[n]))

    # ---- summary (page 3, left)
    def _summary_panel(self):
        p = QFrame(objectName="Panel")
        p.setMinimumWidth(280)
        lay = QVBoxLayout(p)
        lay.setContentsMargins(14, 16, 14, 14)
        lay.setSpacing(10)
        f, c = card("📦", "المنتج النهائي", "ملخص اللي بيطلع لك")
        self.summary_lbl = QLabel("", objectName="Muted")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setTextFormat(Qt.RichText)
        self.summary_lbl.setStyleSheet("font-size:13px;color:#D0D0D6;line-height:150%;")
        c.addWidget(self.summary_lbl)
        lay.addWidget(f)
        back = QPushButton("→  رجوع للفلاتر", objectName="Chip")
        back.clicked.connect(lambda: self.set_page(1))
        back.hide()
        lay.addWidget(back)
        lay.addStretch(1)
        return p

    def _update_summary(self, *_):
        if not hasattr(self, "summary_lbl"):
            return
        s = self.read_settings()
        segs = self.segments()
        lines = []
        if self.mont_toggle.isChecked() and segs:
            tot = sum(self._seq_durs())
            lines.append(f"🎬 <b>مونتاج واحد</b> — {len(segs)} لقطات • {fmt_time(tot)}")
            tr = self.trans_cb.currentText()
            lines.append(f"✨ الانتقال: {tr}")
        else:
            lines.append(f"🎞️ <b>كل مقطع لحاله</b> — {self.listw.count()} مقاطع")
        lay_name = self.layout_cb.currentText().split("(")[0].strip()
        lines.append(f"📐 الشكل: {lay_name}")
        lname = LUT_NAMES.get(s.lut, s.lut.rsplit('.', 1)[0]) if s.lut else "بدون"
        lines.append(f"🎨 الفلتر: {lname} ({pct(s.lut_strength)})")
        if s.realism > 0.01:
            lines.append(f"✨ الواقعية: {pct(s.realism)}")
        if s.protect_face:
            lines.append("🎥 الفيس كام محمي")
        if s.text_layers:
            lines.append(f"✍️ نصوص وشعارات: {len(s.text_layers)}")
        ncap = len(self.cap_lines_ctx()) if s.cap_on else 0
        lines.append(f"💬 كابشن: {ncap} سطر" if ncap else "💬 بدون كابشن")
        if s.cam_overlay and s.layout == "vertical_stream":
            lines.append(f"🖼️ إطار الكام: {s.cam_overlay}")
        on = [str(i + 1) for i, v in enumerate(s.audio_vols) if v > 0.001]
        lines.append(f"🔊 التراكات: {', '.join(on) if on else 'كلها'}")
        lines.append(f"🎵 الموسيقى: {s.music} ({pct(s.music_vol)})" if s.music else "🎵 بدون موسيقى")
        lines.append(f"💾 {self.codec.currentText().split('—')[0].strip()} • {self.quality.currentText()}")
        self.summary_lbl.setText("<br><br>".join(lines))

    # ---- montage side (page 1, right)
    def _montage_side_panel(self):
        p = QFrame(objectName="Panel")
        p.setMinimumWidth(300)
        lay = QVBoxLayout(p)
        lay.setContentsMargins(14, 16, 14, 14)
        lay.setSpacing(12)
        f, c = card("🎬", "طريقة المونتاج")
        steps = QLabel("1) اختر مقطع من القائمة\n"
                       "2) شغّل بالمسافة أو اسحب الشريط\n"
                       "3) اضغط I عند بداية اللقطة\n"
                       "4) اضغط O عند نهايتها\n"
                       "5) اضغط A تنضاف للمونتاج\n"
                       "6) N للمقطع اللي بعده وكرر\n"
                       "7) رتّب اللقطات بالسحب تحت", objectName="Muted")
        steps.setStyleSheet("font-size:13px;color:#D0D0D6;line-height:160%;")
        c.addWidget(steps)
        lay.addWidget(f)
        f, c = card("⌨️", "الاختصارات")
        keys = QLabel("• المسافة: تشغيل / إيقاف\n• الأسهم: ثانية لورا / لقدام\n"
                      "• Shift مع الأسهم: 5 ثواني\n• الفاصلة والنقطة: فريم فريم\n"
                      "• I و O: بداية ونهاية اللقطة\n• A: أضف للمونتاج\n• N و P: المقطع التالي / السابق",
                      objectName="Muted")
        keys.setStyleSheet("font-size:13px;color:#D0D0D6;line-height:160%;")
        c.addWidget(keys)
        lay.addWidget(f)
        tip = QLabel("ما تبي مونتاج؟ عادي — روح للفلاتر على طول وصدّر كل مقطع لحاله.", objectName="Hint")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        lay.addStretch(1)
        nxt = QPushButton("التالي: الفلاتر  ←", objectName="Primary")
        nxt.clicked.connect(lambda: self.set_page(1))
        lay.addWidget(nxt)
        return p

    # ---- text & logo layers
    def _color_btn(self, on_pick):
        b = QPushButton("  ")
        b.setFixedSize(44, 30)
        b.setCursor(Qt.PointingHandCursor)
        b.color = "#FFFFFF"

        def pick():
            c = QColorDialog.getColor(QColor(b.color), self, "اختر اللون")
            if c.isValid():
                self._set_btn_color(b, c.name())
                on_pick()
        b.clicked.connect(pick)
        return b

    def _set_btn_color(self, b, color):
        b.color = color
        b.setStyleSheet(f"background:{color};border:2px solid rgba(255,255,255,0.35);border-radius:8px;")

    def _build_text_card(self, lay):
        f, c = card("✍️", "النصوص والشعارات", "اكتب اسمك أو عنوان بخطوط عربية كثيرة، وحط شعار جنبه")
        tpl = QHBoxLayout()
        for txt, kind in [("@ اسم الحساب", "handle"), ("عنوان كبير", "title"), ("كابشن تحت", "caption")]:
            b = QPushButton(txt, objectName="Chip")
            b.clicked.connect(lambda _=False, k=kind: self._add_text(k))
            tpl.addWidget(b)
        c.addLayout(tpl)
        row = QHBoxLayout()
        b1 = QPushButton("＋ نص", objectName="Accent")
        b1.clicked.connect(lambda: self._add_text("plain"))
        b2 = QPushButton("🖼️ ＋ صورة / ملصق", objectName="Chip")
        b2.clicked.connect(self._add_image_layer)
        b3 = QPushButton("⧉", objectName="Chip")
        b3.setToolTip("نسخ الطبقة")
        b3.clicked.connect(self._dup_text)
        b4 = QPushButton("🗑", objectName="Chip")
        b4.setToolTip("حذف الطبقة")
        b4.clicked.connect(self._del_text)
        for b in (b1, b2, b3, b4):
            row.addWidget(b)
        c.addLayout(row)
        self.txt_list = QListWidget()
        self.txt_list.setFixedHeight(96)
        self.txt_list.setStyleSheet("QListWidget::item{padding:6px;border-radius:8px;}"
                                    "QListWidget::item:selected{background:rgba(229,16,30,0.25);}")
        self.txt_list.currentRowChanged.connect(self._txt_select)
        c.addWidget(self.txt_list)

        ed = QWidget()
        el = QVBoxLayout(ed)
        el.setContentsMargins(0, 0, 0, 0)
        el.setSpacing(8)
        self.txt_text_box = QWidget()
        tl_ = QVBoxLayout(self.txt_text_box)
        tl_.setContentsMargins(0, 0, 0, 0)
        tl_.setSpacing(8)
        self.txt_edit = QPlainTextEdit()
        self.txt_edit.setFixedHeight(62)
        self.txt_edit.setPlaceholderText("اكتب النص هنا…")
        self.txt_edit.setStyleSheet("QPlainTextEdit{background:rgba(0,0,0,0.28);border:1px solid "
                                    "rgba(255,255,255,0.08);border-radius:9px;padding:6px;font-size:14px;}")
        self.txt_edit.textChanged.connect(self._txt_changed)
        tl_.addWidget(self.txt_edit)
        tl_.addWidget(QLabel("الخط"))
        self.txt_font = QComboBox()
        self.txt_font.setMaxVisibleItems(14)
        for fam in BUNDLED_FONTS + SYSTEM_AR_FONTS:
            self.txt_font.addItem(f"أبجد هوز  —  {fam}", fam)
            self.txt_font.setItemData(self.txt_font.count() - 1, QFont(fam, 13), Qt.FontRole)
        self.txt_font.currentIndexChanged.connect(self._txt_changed)
        tl_.addWidget(self.txt_font)
        r1 = QHBoxLayout()
        self.txt_bold = Toggle("عريض")
        self.txt_bold.toggled.connect(self._txt_changed)
        r1.addWidget(self.txt_bold)
        r1.addStretch(1)
        r1.addWidget(QLabel("اللون"))
        self.txt_color = self._color_btn(self._txt_changed)
        r1.addWidget(self.txt_color)
        tl_.addLayout(r1)
        r2 = QHBoxLayout()
        self.txt_outline = Toggle("حدود")
        self.txt_outline.toggled.connect(self._txt_changed)
        r2.addWidget(self.txt_outline)
        self.txt_ocolor = self._color_btn(self._txt_changed)
        r2.addWidget(self.txt_ocolor)
        r2.addStretch(1)
        self.txt_shadow = Toggle("ظل")
        self.txt_shadow.toggled.connect(self._txt_changed)
        r2.addWidget(self.txt_shadow)
        tl_.addLayout(r2)
        self.txt_ow = LabeledSlider("سماكة الحدود", 1, 20, 6, scale=1, fmt=lambda v: f"{int(v)}")
        tl_.addWidget(self.txt_ow)
        r3 = QHBoxLayout()
        self.txt_box = Toggle("خلفية خلف النص")
        self.txt_box.toggled.connect(self._txt_changed)
        r3.addWidget(self.txt_box)
        r3.addStretch(1)
        self.txt_bcolor = self._color_btn(self._txt_changed)
        r3.addWidget(self.txt_bcolor)
        tl_.addLayout(r3)
        self.txt_bop = LabeledSlider("قوة الخلفية", 0.1, 1, 0.85, fmt=pct)
        tl_.addWidget(self.txt_bop)
        r4 = QHBoxLayout()
        self.txt_icon_lbl = QLabel("بدون أيقونة", objectName="Muted")
        self.txt_icon_lbl.setWordWrap(True)
        self.txt_icon_lbl.setMinimumWidth(50)
        r4.addWidget(self.txt_icon_lbl, 1)
        ib = QPushButton("🖼️ أيقونة جنب النص", objectName="Chip")
        ib.setToolTip("مثلًا شعار Kick أو Twitch أو TikTok (ملف PNG عندك)")
        ib.clicked.connect(self._pick_icon)
        ix = QPushButton("✕", objectName="Chip")
        ix.clicked.connect(lambda: self._set_icon(""))
        self.txt_icon_side = QComboBox()
        self.txt_icon_side.addItem("يمين", "right")
        self.txt_icon_side.addItem("يسار", "left")
        self.txt_icon_side.currentIndexChanged.connect(self._txt_changed)
        r4.addWidget(ib)
        r4.addWidget(self.txt_icon_side)
        r4.addWidget(ix)
        tl_.addLayout(r4)
        r5 = QHBoxLayout()
        self.txt_glow = Toggle("توهج")
        self.txt_glow.toggled.connect(self._txt_changed)
        r5.addWidget(self.txt_glow)
        self.txt_gcolor = self._color_btn(self._txt_changed)
        r5.addWidget(self.txt_gcolor)
        r5.addStretch(1)
        self.txt_grad = Toggle("لمعان معدني")
        self.txt_grad.setToolTip("تدرج بلونين مع خط لمعان أبيض بالنص")
        self.txt_grad.toggled.connect(self._txt_changed)
        r5.addWidget(self.txt_grad)
        self.txt_color2 = self._color_btn(self._txt_changed)
        r5.addWidget(self.txt_color2)
        tl_.addLayout(r5)
        self.txt_gsize = LabeledSlider("قوة التوهج", 4, 60, 18, scale=1, fmt=lambda v: f"{int(v)}")
        self.txt_gsize.changed.connect(self._txt_changed)
        tl_.addWidget(self.txt_gsize)
        el.addWidget(self.txt_text_box)
        self.txt_img_box = QWidget()
        il = QHBoxLayout(self.txt_img_box)
        il.setContentsMargins(0, 0, 0, 0)
        self.txt_img_lbl = QLabel("", objectName="Muted")
        il.addWidget(self.txt_img_lbl, 1)
        cb = QPushButton("تغيير الصورة", objectName="Chip")
        cb.clicked.connect(self._change_image)
        il.addWidget(cb)
        el.addWidget(self.txt_img_box)
        self.txt_size = LabeledSlider("الحجم", 12, 400, 72, scale=1, fmt=lambda v: f"{int(v)}")
        self.txt_op = LabeledSlider("الشفافية", 0.1, 1, 1.0, fmt=pct)
        self.txt_x = LabeledSlider("المكان (يسار ← → يمين)", 0, 1, 0.5, fmt=pct)
        self.txt_y = LabeledSlider("الارتفاع (فوق ← → تحت)", 0, 1, 0.5, fmt=pct)
        for w in (self.txt_size, self.txt_op, self.txt_x, self.txt_y, self.txt_ow, self.txt_bop):
            w.changed.connect(self._txt_changed)
        el.addWidget(self.txt_size)
        el.addWidget(self.txt_op)
        el.addWidget(self.txt_x)
        el.addWidget(self.txt_y)
        qp = QHBoxLayout()
        for txt, y in [("فوق", 0.1), ("النص", 0.5), ("تحت", 0.86)]:
            b = QPushButton(txt, objectName="Chip")
            b.clicked.connect(lambda _=False, y=y: (self.txt_x.setValue(0.5), self.txt_y.setValue(y)))
            qp.addWidget(b)
        el.addLayout(qp)
        ar = QGridLayout()
        ar.addWidget(QLabel("دخول"), 0, 0)
        self.txt_in = QComboBox()
        for tt, v in [("بدون", "none"), ("تلاشي", "fade"), ("طلوع من تحت", "slide_up"),
                      ("نزول من فوق", "slide_down"), ("دخول من اليمين", "slide_left"),
                      ("دخول من اليسار", "slide_right")]:
            self.txt_in.addItem(tt, v)
        ar.addWidget(self.txt_in, 0, 1)
        ar.addWidget(QLabel("خروج"), 0, 2)
        self.txt_out = QComboBox()
        for tt, v in [("بدون", "none"), ("تلاشي", "fade")]:
            self.txt_out.addItem(tt, v)
        ar.addWidget(self.txt_out, 0, 3)
        self.txt_in.currentIndexChanged.connect(self._txt_changed)
        self.txt_out.currentIndexChanged.connect(self._txt_changed)
        el.addLayout(ar)
        self.txt_adur = LabeledSlider("سرعة الحركة", 0.15, 1.5, 0.4, fmt=lambda v: f"{v:.2f} ث")
        self.txt_adur.changed.connect(self._txt_changed)
        el.addWidget(self.txt_adur)
        tr = QGridLayout()
        self.txt_from = QDoubleSpinBox(suffix=" ث", decimals=1, maximum=99999, singleStep=0.5)
        self.txt_to = QDoubleSpinBox(suffix=" ث", decimals=1, maximum=99999, singleStep=0.5)
        self.txt_from.setSpecialValueText("من البداية")
        self.txt_to.setSpecialValueText("للنهاية")
        self.txt_from.valueChanged.connect(self._txt_changed)
        self.txt_to.valueChanged.connect(self._txt_changed)
        tr.addWidget(QLabel("يظهر من"), 0, 0)
        tr.addWidget(self.txt_from, 0, 1)
        tr.addWidget(QLabel("إلى"), 0, 2)
        tr.addWidget(self.txt_to, 0, 3)
        el.addLayout(tr)
        self.txt_editor = ed
        ed.hide()
        c.addWidget(ed)
        self.txt_empty = QLabel("ما فيه نصوص — اختر قالب فوق أو «＋ نص»", objectName="Muted")
        c.addWidget(self.txt_empty)
        lay.addWidget(f)

    def _layer_label(self, L):
        if L.get("type") == "image":
            return f"🖼️  {L.get('image') or 'صورة'}"
        t0 = (L.get("text") or "").replace("\n", " ")
        return f"✍️  {t0[:28] or '(فاضي)'}   •   {L.get('font')}"

    def _txt_refresh_list(self, select=None):
        self.txt_list.blockSignals(True)
        self.txt_list.clear()
        for L in self.text_layers:
            self.txt_list.addItem(self._layer_label(L))
        self.txt_list.blockSignals(False)
        has = bool(self.text_layers)
        self.txt_empty.setVisible(not has)
        if has:
            r = len(self.text_layers) - 1 if select is None else select
            self.txt_list.setCurrentRow(max(0, min(r, len(self.text_layers) - 1)))
            self._txt_select(self.txt_list.currentRow())
        else:
            self.txt_editor.hide()

    def _add_text(self, kind):
        L = new_text_layer(kind)
        if L["font"] not in BUNDLED_FONTS + SYSTEM_AR_FONTS and BUNDLED_FONTS:
            L["font"] = BUNDLED_FONTS[0]
        if self.layout_cb.currentData() == "landscape" and kind == "handle":
            L["y"] = 0.08
        self.text_layers.append(L)
        self._txt_refresh_list()
        self._after_text_change()
        self.txt_edit.setFocus()
        self.txt_edit.selectAll()

    def _add_image_layer(self):
        f, _ = QFileDialog.getOpenFileName(self, "اختر صورة / شعار", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if not f:
            return
        L = new_text_layer("plain")
        L.update(type="image", image=import_sticker(f), size=180, y=0.5, text="")
        self.text_layers.append(L)
        self._txt_refresh_list()
        self._after_text_change()

    def _change_image(self):
        r = self.txt_list.currentRow()
        if r < 0:
            return
        f, _ = QFileDialog.getOpenFileName(self, "اختر صورة / شعار", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if f:
            self.text_layers[r]["image"] = import_sticker(f)
            self._txt_refresh_list(select=r)
            self._after_text_change()

    def _dup_text(self):
        r = self.txt_list.currentRow()
        if r >= 0:
            L = dict(self.text_layers[r])
            L["y"] = min(0.95, float(L.get("y", 0.5)) + 0.06)
            self.text_layers.insert(r + 1, L)
            self._txt_refresh_list(select=r + 1)
            self._after_text_change()

    def _del_text(self):
        r = self.txt_list.currentRow()
        if r >= 0:
            self.text_layers.pop(r)
            self._txt_refresh_list(select=r - 1 if r > 0 else 0)
            self._after_text_change()

    def _pick_icon(self):
        f, _ = QFileDialog.getOpenFileName(self, "اختر أيقونة (PNG)", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if f:
            self._set_icon(import_sticker(f))

    def _set_icon(self, name):
        r = self.txt_list.currentRow()
        if r < 0:
            return
        self.text_layers[r]["icon"] = name
        self.txt_icon_lbl.setText(f"🖼️ {name}" if name else "بدون أيقونة")
        self._after_text_change()

    def _txt_select(self, r):
        if r < 0 or r >= len(self.text_layers):
            self.txt_editor.hide()
            return
        L = self.text_layers[r]
        self._txt_loading = True
        img = L.get("type") == "image"
        self.txt_text_box.setVisible(not img)
        self.txt_img_box.setVisible(img)
        self.txt_op.setVisible(img)
        self.txt_img_lbl.setText(f"🖼️ {L.get('image')}")
        self.txt_edit.setPlainText(L.get("text", ""))
        i = self.txt_font.findData(L.get("font"))
        self.txt_font.setCurrentIndex(max(0, i))
        self.txt_bold.set_now(bool(L.get("bold")))
        self.txt_outline.set_now(bool(L.get("outline")))
        self.txt_shadow.set_now(bool(L.get("shadow")))
        self.txt_box.set_now(bool(L.get("box")))
        self._set_btn_color(self.txt_color, L.get("color", "#FFFFFF"))
        self._set_btn_color(self.txt_ocolor, L.get("outline_color", "#000000"))
        self._set_btn_color(self.txt_bcolor, L.get("box_color", "#000000"))
        for w, k, d in ((self.txt_size, "size", 72), (self.txt_x, "x", 0.5), (self.txt_y, "y", 0.5),
                        (self.txt_ow, "outline_w", 6), (self.txt_bop, "box_opacity", 0.85),
                        (self.txt_op, "opacity", 1.0)):
            w.setValue(float(L.get(k, d)), silent=True)
        self.txt_icon_side.setCurrentIndex(max(0, self.txt_icon_side.findData(L.get("icon_side", "right"))))
        self.txt_glow.set_now(bool(L.get("glow")))
        self.txt_grad.set_now(bool(L.get("gradient")))
        self._set_btn_color(self.txt_gcolor, L.get("glow_color", "#E5101E"))
        self._set_btn_color(self.txt_color2, L.get("color2", "#E5101E"))
        self.txt_gsize.setValue(float(L.get("glow_size", 18)), silent=True)
        self.txt_in.setCurrentIndex(max(0, self.txt_in.findData(L.get("anim_in", "fade"))))
        self.txt_out.setCurrentIndex(max(0, self.txt_out.findData(L.get("anim_out", "none"))))
        self.txt_adur.setValue(float(L.get("anim_dur", 0.4)), silent=True)
        self.txt_icon_lbl.setText(f"🖼️ {L['icon']}" if L.get("icon") else "بدون أيقونة")
        self.txt_from.setValue(float(L.get("start") or 0))
        self.txt_to.setValue(float(L.get("end") or 0))
        self.txt_editor.show()
        self._txt_loading = False

    def _txt_changed(self, *_):
        if self._txt_loading:
            return
        r = self.txt_list.currentRow()
        if r < 0 or r >= len(self.text_layers):
            return
        L = self.text_layers[r]
        L.update(
            text=self.txt_edit.toPlainText(), font=self.txt_font.currentData() or L.get("font"),
            bold=self.txt_bold.isChecked(), color=self.txt_color.color,
            outline=self.txt_outline.isChecked(), outline_color=self.txt_ocolor.color,
            outline_w=self.txt_ow.value(), shadow=self.txt_shadow.isChecked(),
            box=self.txt_box.isChecked(), box_color=self.txt_bcolor.color, box_opacity=self.txt_bop.value(),
            icon_side=self.txt_icon_side.currentData(), size=self.txt_size.value(),
            x=self.txt_x.value(), y=self.txt_y.value(), opacity=self.txt_op.value(),
            start=self.txt_from.value(), end=self.txt_to.value(),
            glow=self.txt_glow.isChecked(), glow_color=self.txt_gcolor.color, glow_size=self.txt_gsize.value(),
            gradient=self.txt_grad.isChecked(), color2=self.txt_color2.color,
            anim_in=self.txt_in.currentData(), anim_out=self.txt_out.currentData(),
            anim_dur=self.txt_adur.value())
        it = self.txt_list.item(r)
        if it:
            it.setText(self._layer_label(L))
        self._after_text_change()

    def _after_text_change(self):
        if self.page != 0 and self.stack.currentIndex() == 0:
            # text shows on the final picture
            self.view_group.button(1).setChecked(True)
            self._set_view(1)
        self.schedule_preview()

    # ---- auto captions
    def _caption_panel(self):
        p = QFrame(objectName="Panel")
        p.setMinimumWidth(320)
        lay = QVBoxLayout(p)
        lay.setContentsMargins(14, 16, 14, 14)
        lay.setSpacing(10)
        f, c = card("🎙️", "الكابشن التلقائي", "البرنامج يسمع كلامك ويكتبه على المقطع (عربي و English)")
        if not CAP.available():
            w = QLabel("ميزة الكابشن تحتاج مكتبة إضافية — سكّر البرنامج وشغّل Run.bat مرة ثانية "
                       "عشان تتثبت تلقائيًا.", objectName="Hint")
            w.setWordWrap(True)
            c.addWidget(w)
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(8)
        self.cap_lang = QComboBox()
        for tt, v in [("عربي", "ar"), ("English", "en"), ("تلقائي (يكتشف اللغة)", "")]:
            self.cap_lang.addItem(tt, v)
        self.cap_quality = QComboBox()
        self.cap_quality.addItem("سريع", "fast")
        self.cap_quality.addItem("دقيق — أحسن للهجة (أبطأ)", "accurate")
        self.cap_track = QComboBox()
        self.cap_track.addItem("كل الصوت (حسب الميكس)", -1)
        g.addWidget(QLabel("لغة الكلام"), 0, 0)
        g.addWidget(self.cap_lang, 0, 1)
        g.addWidget(QLabel("الدقة"), 1, 0)
        g.addWidget(self.cap_quality, 1, 1)
        g.addWidget(QLabel("اسمع من"), 2, 0)
        g.addWidget(self.cap_track, 2, 1)
        c.addLayout(g)
        tip = QLabel("💡 لو صوت المايك على تراك لحاله في OBS، اختره هنا — الدقة تطلع أعلى بكثير.",
                     objectName="Muted")
        tip.setWordWrap(True)
        c.addWidget(tip)
        self.cap_btn = QPushButton("✨  سوّ الكابشن تلقائيًا", objectName="Primary")
        self.cap_btn.setStyleSheet("font-size:14px;padding:11px;")
        self.cap_btn.clicked.connect(self._cap_generate)
        self.cap_btn.setEnabled(CAP.available())
        c.addWidget(self.cap_btn)
        self.cap_status = QLabel("", objectName="Muted")
        self.cap_status.setWordWrap(True)
        c.addWidget(self.cap_status)
        self.cap_bar = GradientBar()
        self.cap_bar.hide()
        c.addWidget(self.cap_bar)
        self.cap_show = Toggle("اعرض الكابشن على المقطع")
        self.cap_show.set_now(True)
        self.cap_show.toggled.connect(self.schedule_preview)
        c.addWidget(self.cap_show)
        for cb in (self.cap_lang, self.cap_quality, self.cap_track):
            cb.currentIndexChanged.connect(self._cap_changed)
        lay.addWidget(f)
        f, c = card("📝", "الكلام", "دبل كليك على أي سطر عشان تصحح الكلام")
        self.cap_table = QTableWidget(0, 2)
        self.cap_table.setHorizontalHeaderLabels(["الوقت", "الكلام"])
        self.cap_table.verticalHeader().hide()
        self.cap_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.cap_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.cap_table.setMinimumHeight(230)
        self.cap_table.itemChanged.connect(self._cap_edit)
        self.cap_table.cellClicked.connect(self._cap_jump)
        c.addWidget(self.cap_table)
        rb = QHBoxLayout()
        clr = QPushButton("🗑 امسح الكابشن", objectName="Chip")
        clr.clicked.connect(self._cap_clear)
        rb.addWidget(clr)
        rb.addStretch(1)
        c.addLayout(rb)
        lay.addWidget(f, 1)
        return p

    def _build_caption_style_card(self, lay):
        f, c = card("💬", "شكل الكابشن", "كيف يطلع كلامك على المقطع")
        pr = QHBoxLayout()
        looks = {
            "تيك توك": dict(mode="word", anim="pop", hl="#E5101E", stroke=True, glow=False, box=False, size=84),
            "مربع": dict(mode="box", anim="pop", hl="#E5101E", stroke=False, glow=False, box=False, size=80),
            "نيون": dict(mode="line", anim="fade", stroke=False, glow=True, glow_color="#E5101E", size=80),
            "كلمة كبيرة": dict(mode="single", anim="pop", stroke=True, glow=True, size=130),
        }
        for name, vals in looks.items():
            b = QPushButton(name, objectName="Chip")
            b.clicked.connect(lambda _=False, v=vals: (self.cap_style.update(v), self._cap_style_to_ui(),
                                                       self._cap_changed()))
            pr.addWidget(b)
        c.addLayout(pr)
        g = QGridLayout()
        self.cap_mode = QComboBox()
        for tt, v in [("كلمة كلمة — تتلوّن", "word"), ("كلمة كلمة — مربع ملوّن", "box"),
                      ("سطر كامل", "line"), ("كلمة وحدة كبيرة", "single")]:
            self.cap_mode.addItem(tt, v)
        self.cap_anim = QComboBox()
        for tt, v in [("نطّة (Pop)", "pop"), ("تلاشي", "fade"), ("بدون", "none")]:
            self.cap_anim.addItem(tt, v)
        g.addWidget(QLabel("الطريقة"), 0, 0)
        g.addWidget(self.cap_mode, 0, 1)
        g.addWidget(QLabel("الحركة"), 1, 0)
        g.addWidget(self.cap_anim, 1, 1)
        c.addLayout(g)
        c.addWidget(QLabel("الخط"))
        self.cap_font = QComboBox()
        self.cap_font.setMaxVisibleItems(14)
        for fam in BUNDLED_FONTS + SYSTEM_AR_FONTS:
            self.cap_font.addItem(f"أبجد هوز  —  {fam}", fam)
            self.cap_font.setItemData(self.cap_font.count() - 1, QFont(fam, 13), Qt.FontRole)
        c.addWidget(self.cap_font)
        self.cap_size = LabeledSlider("حجم الخط", 30, 200, 84, scale=1, fmt=lambda v: f"{int(v)}")
        c.addWidget(self.cap_size)
        r1 = QHBoxLayout()
        self.cap_bold = Toggle("عريض")
        r1.addWidget(self.cap_bold)
        r1.addStretch(1)
        r1.addWidget(QLabel("اللون"))
        self.cap_color = self._color_btn(self._cap_changed)
        r1.addWidget(self.cap_color)
        r1.addWidget(QLabel("الكلمة الحالية"))
        self.cap_hl = self._color_btn(self._cap_changed)
        r1.addWidget(self.cap_hl)
        c.addLayout(r1)
        r2 = QHBoxLayout()
        self.cap_stroke = Toggle("ستروك")
        r2.addWidget(self.cap_stroke)
        self.cap_scolor = self._color_btn(self._cap_changed)
        r2.addWidget(self.cap_scolor)
        r2.addStretch(1)
        self.cap_glow = Toggle("توهج")
        r2.addWidget(self.cap_glow)
        self.cap_gcolor = self._color_btn(self._cap_changed)
        r2.addWidget(self.cap_gcolor)
        c.addLayout(r2)
        self.cap_sw = LabeledSlider("سماكة الستروك", 1, 20, 7, scale=1, fmt=lambda v: f"{int(v)}")
        c.addWidget(self.cap_sw)
        r3 = QHBoxLayout()
        self.cap_box = Toggle("خلفية خلف الكابشن")
        r3.addWidget(self.cap_box)
        r3.addStretch(1)
        self.cap_bcolor = self._color_btn(self._cap_changed)
        r3.addWidget(self.cap_bcolor)
        c.addLayout(r3)
        self.cap_y = LabeledSlider("مكان الكابشن (فوق ← → تحت)", 0.1, 0.92, 0.74, fmt=pct)
        self.cap_words = LabeledSlider("كلمات بالسطر", 1, 7, 4, scale=1, fmt=lambda v: f"{int(v)}")
        c.addWidget(self.cap_y)
        c.addWidget(self.cap_words)
        self.cap_upper = Toggle("حروف كبيرة للإنجليزي")
        c.addWidget(self.cap_upper)
        for w in (self.cap_size, self.cap_sw, self.cap_y, self.cap_words):
            w.changed.connect(self._cap_changed)
        for tg in (self.cap_bold, self.cap_stroke, self.cap_glow, self.cap_box, self.cap_upper):
            tg.toggled.connect(self._cap_changed)
        for cb in (self.cap_mode, self.cap_anim, self.cap_font):
            cb.currentIndexChanged.connect(self._cap_changed)
        self._cap_loading = False
        lay.addWidget(f)

    def _cap_style_to_ui(self):
        st = self.cap_style
        self._cap_loading = True
        for cb, k in ((self.cap_mode, "mode"), (self.cap_anim, "anim"), (self.cap_font, "font"),
                      (self.cap_lang, "lang"), (self.cap_quality, "quality"), (self.cap_track, "track")):
            i = cb.findData(st.get(k))
            if i >= 0:
                cb.setCurrentIndex(i)
        self.cap_size.setValue(float(st.get("size", 84)), silent=True)
        self.cap_sw.setValue(float(st.get("stroke_w", 7)), silent=True)
        self.cap_y.setValue(float(st.get("y", 0.74)), silent=True)
        self.cap_words.setValue(float(st.get("words", 4)), silent=True)
        for tg, k in ((self.cap_bold, "bold"), (self.cap_stroke, "stroke"), (self.cap_glow, "glow"),
                      (self.cap_box, "box"), (self.cap_upper, "upper")):
            tg.set_now(bool(st.get(k)))
        for b, k in ((self.cap_color, "color"), (self.cap_hl, "hl"), (self.cap_scolor, "stroke_color"),
                     (self.cap_gcolor, "glow_color"), (self.cap_bcolor, "box_color")):
            self._set_btn_color(b, st.get(k, "#FFFFFF"))
        self._cap_loading = False

    def _cap_changed(self, *_):
        if getattr(self, "_cap_loading", True):
            return
        old_words = int(self.cap_style.get("words", 4))
        self.cap_style.update(
            mode=self.cap_mode.currentData(), anim=self.cap_anim.currentData(),
            font=self.cap_font.currentData() or "Cairo", size=self.cap_size.value(),
            bold=self.cap_bold.isChecked(), color=self.cap_color.color, hl=self.cap_hl.color,
            stroke=self.cap_stroke.isChecked(), stroke_color=self.cap_scolor.color,
            stroke_w=self.cap_sw.value(), glow=self.cap_glow.isChecked(), glow_color=self.cap_gcolor.color,
            box=self.cap_box.isChecked(), box_color=self.cap_bcolor.color, y=self.cap_y.value(),
            words=int(self.cap_words.value()), upper=self.cap_upper.isChecked(),
            lang=self.cap_lang.currentData(), quality=self.cap_quality.currentData(),
            track=self.cap_track.currentData())
        if old_words != int(self.cap_style["words"]):
            self._cap_refresh_table()
        if self.page != 0 and self.stack.currentIndex() == 0:
            self.view_group.button(1).setChecked(True)
            self._set_view(1)
        self.schedule_preview()

    def _cap_fill_tracks(self):
        pool = [self.listw.item(k).data(Qt.UserRole) for k in range(self.listw.count())]
        n = max([len(d["info"].audio_tracks) for d in pool] or [0])
        cur = self.cap_track.currentData()
        self.cap_track.blockSignals(True)
        self.cap_track.clear()
        self.cap_track.addItem("كل الصوت (حسب الميكس)", -1)
        best = next((d for d in pool if len(d["info"].audio_tracks) == n), None)
        for i in range(n):
            title = best["info"].audio_tracks[i]["title"] if best else ""
            self.cap_track.addItem(f"تراك {i + 1}" + (f" — {title}" if title else ""), i)
        i = self.cap_track.findData(cur if cur is not None else self.cap_style.get("track", -1))
        self.cap_track.setCurrentIndex(max(0, i))
        self.cap_track.blockSignals(False)

    # mapping transcript words (clip time) -> output time
    def _cap_words_clip(self, d, ts=0.0, te=0.0):
        if not d:
            return []
        ts = ts or 0.0
        te = te or d["info"].duration
        out = []
        for i, w in enumerate(self.transcripts.get(d["path"]) or []):
            if w["e"] > ts and w["s"] < te:
                out.append({"s": max(0.0, w["s"] - ts), "e": min(te, w["e"]) - ts, "w": w["w"],
                            "p": d["path"], "i": i})
        return out

    def _montage_td(self, durs):
        n = len(durs)
        tr = self.trans_cb.currentData()
        if n < 2 or tr not in E.TRANSITIONS[1:]:
            return 0.0
        td = min(float(self.trans_dur.currentData()), min(durs) / 2.5)
        return td if td >= 0.05 else 0.0

    def _cap_words_montage(self):
        segs, durs = self.segments(), self._seq_durs()
        td = self._montage_td(durs)
        out, off = [], 0.0
        for sg, d in zip(segs, durs):
            for i, w in enumerate(self.transcripts.get(sg["path"]) or []):
                if w["e"] > sg["start"] and w["s"] < sg["end"]:
                    out.append({"s": max(0.0, w["s"] - sg["start"]) + off,
                                "e": min(sg["end"], w["e"]) - sg["start"] + off, "w": w["w"],
                                "p": sg["path"], "i": i})
            off += d - td
        return out, off + td

    def cap_lines_ctx(self):
        n = int(self.cap_style.get("words", 4))
        if self.seglist.count() and (self._seq_mode() or (self.page in (2, 3, 4) and self.mont_toggle.isChecked())):
            return CAP.chunk(self._cap_words_montage()[0], n)
        d = self.current()
        return CAP.chunk(self._cap_words_clip(d, d["ts"], d["te"]) if d else [], n)

    def _cap_refresh_table(self):
        if not hasattr(self, "cap_table"):
            return
        self._cap_lines_cache = self.cap_lines_ctx()
        self.cap_table.blockSignals(True)
        self.cap_table.setRowCount(len(self._cap_lines_cache))
        for r, ln in enumerate(self._cap_lines_cache):
            ti = QTableWidgetItem(fmt_time(ln["s"]))
            ti.setFlags(ti.flags() & ~Qt.ItemIsEditable)
            ti.setForeground(QColor("#8F8F98"))
            self.cap_table.setItem(r, 0, ti)
            self.cap_table.setItem(r, 1, QTableWidgetItem(" ".join(w["w"] for w in ln["words"])))
        self.cap_table.blockSignals(False)
        if not self._cap_lines_cache:
            have = any(self.transcripts.get(p) for p in self._cap_paths())
            self.cap_status.setText("" if have else "ما فيه كابشن للحين — اضغط «سوّ الكابشن تلقائيًا».")

    def _cap_paths(self):
        if self.seglist.count():
            seen = []
            for sg in self.segments():
                if sg["path"] not in seen:
                    seen.append(sg["path"])
            return seen
        return [self.listw.item(k).data(Qt.UserRole)["path"] for k in range(self.listw.count())]

    def _cap_jump(self, r, _c):
        lines = getattr(self, "_cap_lines_cache", [])
        if 0 <= r < len(lines):
            t0 = lines[r]["s"] + 0.05
            if self._seq_mode():
                self.seq_tl.set_pos(t0)
                self._on_seq_scrub(t0)
            else:
                d = self.current()
                if d:
                    self._seek(t0 + (d["ts"] or 0))

    def _cap_edit(self, item):
        if item.column() != 1:
            return
        lines = getattr(self, "_cap_lines_cache", [])
        r = item.row()
        if not (0 <= r < len(lines)):
            return
        ws = lines[r]["words"]
        path = ws[0]["p"]
        idx = sorted({w["i"] for w in ws if w["p"] == path})
        src = self.transcripts.get(path) or []
        if not idx or idx[-1] >= len(src):
            return
        i0, i1 = idx[0], idx[-1]
        s0, e0 = src[i0]["s"], src[i1]["e"]
        toks = item.text().split()
        new = []
        if toks:
            step = (e0 - s0) / len(toks)
            new = [{"s": round(s0 + j * step, 3), "e": round(s0 + (j + 1) * step, 3), "w": tk}
                   for j, tk in enumerate(toks)]
        self.transcripts[path] = src[:i0] + new + src[i1 + 1:]
        self._save_json("transcripts.json", self.transcripts)
        QTimer.singleShot(0, self._cap_refresh_table)
        self.schedule_preview()

    def _cap_clear(self):
        for pth in self._cap_paths():
            self.transcripts.pop(pth, None)
        self._save_json("transcripts.json", self.transcripts)
        self._cap_refresh_table()
        self.schedule_preview()

    def _cap_generate(self):
        if self.cap_worker or not CAP.available():
            return
        jobs = []
        for pth in self._cap_paths():
            for k in range(self.listw.count()):
                d = self.listw.item(k).data(Qt.UserRole)
                if d["path"] == pth and d["info"].audio_tracks:
                    jobs.append((pth, d["info"]))
                    break
        if not jobs:
            QMessageBox.information(self, APP_NAME, "أضف مقاطع فيها صوت أول.")
            return
        self.cap_btn.setEnabled(False)
        self.cap_bar.show()
        self.cap_bar.setValue(0)
        self.cap_worker = CaptionWorker(jobs, self.cap_style.get("lang", "ar"),
                                        self.cap_style.get("quality", "fast"),
                                        int(self.cap_style.get("track", -1)), self.read_settings(), self.tmp)
        self.cap_worker.log.connect(self.cap_status.setText)
        self.cap_worker.prog.connect(self.cap_bar.setValue)
        self.cap_worker.done.connect(self._cap_done)
        self.cap_worker.start()

    def _cap_done(self, res):
        self.cap_worker = None
        self.cap_btn.setEnabled(True)
        self.cap_bar.hide()
        if isinstance(res, Exception):
            self.cap_status.setText(f"❌ صار خطأ: {res}")
            QMessageBox.warning(self, APP_NAME, "ما قدرت أسوي الكابشن:\n\n" + str(res)[-800:] +
                                "\n\nتأكد إن النت شغال أول مرة (عشان ينزّل نموذج الكلام).")
            return
        n = 0
        for pth, words in res.items():
            self.transcripts[pth] = words
            n += len(words)
        self._save_json("transcripts.json", self.transcripts)
        self.cap_status.setText(f"✅ خلصت — {n} كلمة. صحح أي سطر بالدبل كليك.")
        self._cap_refresh_table()
        self.view_group.button(1).setChecked(True)
        self._set_view(1)
        self.schedule_preview()

    # ---- guided tour
    def _offer_tour(self):
        ui = self._load_json("ui.json", {})
        ui["tour_offered"] = True
        self._save_json("ui.json", ui)
        r = QMessageBox.question(self, APP_NAME, "هلا فيك في VIBORY Studio 👋\n\n"
                                 "تبي جولة سريعة تشرح لك البرنامج خطوة خطوة؟\n"
                                 "(تقدر تشوفها بعدين من زر «❔ شرح البرنامج»)")
        if r == QMessageBox.Yes:
            self.start_tour()

    def start_tour(self):
        if self.tour:
            return
        S = []

        def add(page, w, title, text):
            S.append({"page": page, "w": w, "title": title, "text": text})
        add(0, lambda: self.page_group.button(0).parentWidget(), "5 مراحل",
            "على اليمين مراحل البرنامج بالترتيب:\n✂️ المونتاج • 🎨 الفلاتر • ✍️ النصوص والكابشن • "
            "🔊 الصوت • 🚀 التصدير.\nاضغط على أي مرحلة تنتقل لها.")
        add(0, lambda: self.left_stack.widget(0), "مقاطعك",
            "اضغط «إضافة مقاطع» أو اسحب مقاطعك على البرنامج. وتحت تقدر تقص المقطع لو بتصدّره لحاله.")
        add(0, lambda: self.stack, "مشغّل القص",
            "يشغّل المقطع بسرعة بدون انتظار. المسافة تشغّل وتوقف، والأسهم تقدّم وترجّع.")
        add(0, lambda: self.tl, "شريط المقطع",
            "اسحب عليه عشان تتنقل. اللقطة اللي تحددها تتلوّن بالأخضر.")
        add(0, lambda: self.marks_row, "حدد اللقطة",
            "I = بداية • O = نهاية • A = أضفها للمونتاج • N = المقطع اللي بعده.")
        add(0, lambda: self.montage_panel_w, "المونتاج",
            "لقطاتك تتجمع هنا. اسحبها لترتيبها، واختر الانتقال بينها.")
        add(1, lambda: self.left_stack.widget(1), "مكتبة الفلاتر",
            "اضغط أي فلتر وجرّبه على لقطتك. «＋ استيراد فلاتر» يضيف فلاترك (.cube / .3dl).")
        add(1, lambda: self.view_group.button(0).parentWidget(), "طرق المعاينة",
            "«قبل / بعد» للمقارنة • «الشكل النهائي» • «● لايف» فيديو بالصوت يتحدث مع كل تعديل.")
        add(1, lambda: card_of(self.lut), "الألوان",
            "قوة الفلتر توصل لـ 200%، ومعها التباين والسطوع والتشبع والحيوية.")
        add(1, lambda: card_of(self.protect), "الفيس كام",
            "«تحديد تلقائي» يلقى الكام بنفسه، و«احمِ الفيس كام» يخلي وجهك بدون فلاتر.")
        add(1, lambda: card_of(self.layout_cb), "الشكل",
            "تحسين فقط، أو تحويل لعمودي: ستريم (كام + لعب)، أو اللعب بالنص وخلفه ضبابي، وغيرها.")
        add(2, lambda: self.left_stack.widget(2), "الكابشن التلقائي",
            "اختر اللغة واضغط «سوّ الكابشن» — البرنامج يسمع كلامك ويكتبه. وتقدر تصحح أي سطر.")
        add(2, lambda: card_of(self.cap_mode), "شكل الكابشن",
            "كلمة كلمة تتلوّن، مربع ملوّن، سطر كامل، أو كلمة كبيرة — مع ستروك وتوهج وحركة.")
        add(2, lambda: card_of(self.txt_list), "النصوص والشعارات",
            "اسمك أو عنوان بـ 45 خط عربي، مع ستروك وتوهج ولمعان وحركة دخول وخروج، وشعار جنبه.")
        add(3, lambda: card_of(self.audio_wrap), "الصوت",
            "كل تراكات OBS هنا — شغّل أو طفّ أي تراك وتحكم بصوته.")
        add(3, lambda: card_of(self.music_lbl), "موسيقى خلفية",
            "حط أغنية ورا المقطع، وخلها تنخفض لحالها لما تتكلم.")
        add(4, lambda: self.left_stack.widget(3), "الملخص",
            "قبل التصدير شوف ملخص كل شي بيطلع في المقطع.")
        add(4, lambda: card_of(self.codec), "إعدادات التصدير",
            "مونتاج واحد أو كل مقطع لحاله، والجودة، وكرت NVIDIA يسرّع.")
        add(4, lambda: self.export_btn, "صدّر! 🚀",
            "اضغط هنا ويطلع مقطعك. وتقدر تعيد الشرح أي وقت من زر «❔ شرح» تحت القائمة.")
        self.tour = TourOverlay(self, S)

    # ---- music
    def _import_music(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "اختر أغنية", "", "Audio (*.mp3 *.wav *.m4a *.aac *.ogg *.opus *.flac *.wma *.mp4 *.mkv *.mov *.webm)")
        if not f:
            return
        try:
            name = E.import_music(f)
        except OSError as ex:
            QMessageBox.warning(self, APP_NAME, f"ما قدرت أضيف الأغنية:\n{ex}")
            return
        self._set_music(name)
        self.schedule_live()
        self._update_summary()

    def _set_music(self, name, start=None):
        self.music_name = name if E.music_exists(name) else ""
        if not self.music_name:
            self.music_lbl.setText("ما فيه موسيقى")
            self.music_box.hide()
            return
        dur = E.music_duration(self.music_name)
        self.music_start.s.setRange(0, max(1, int(dur * 10)))
        if start is not None:
            self.music_start.setValue(start, silent=True)
        self.music_lbl.setText(f"🎵 {self.music_name}  ({fmt_time(dur)})")
        self.music_box.show()

    def _clear_music(self):
        self._set_music("")
        self.schedule_live()
        self._update_summary()

    def _choose_out(self):
        d = QFileDialog.getExistingDirectory(self, "اختر مجلد الحفظ", self.out_dir.text())
        if d:
            self.out_dir.setText(d)

    # ---- audio tracks
    def _build_audio_ui(self, d):
        for w in self.audio_rows:
            w.setParent(None)
            w.deleteLater()
        self.audio_rows = []
        tracks = d["info"].audio_tracks
        self.audio_empty.setVisible(not tracks)
        if not tracks:
            self.audio_empty.setText("هذا المقطع ما فيه صوت")
            return
        while len(self.audio_vols) < len(tracks):
            self.audio_vols.append(1.0)
        for i, tr in enumerate(tracks):
            row = QFrame()
            row.setStyleSheet("QFrame{background:rgba(0,0,0,0.18);border-radius:10px;}")
            rl = QVBoxLayout(row)
            rl.setContentsMargins(10, 8, 10, 8)
            rl.setSpacing(4)
            top = QHBoxLayout()
            on = Toggle(f"تراك {i + 1}" + (f" — {tr['title']}" if tr["title"] else ""))
            v = self.audio_vols[i]
            on.set_now(v > 0.001)
            top.addWidget(on, 1)
            lvl = QLabel("…", objectName="Badge")
            lvl.setStyleSheet("background:rgba(255,255,255,0.06);color:#8F8F98;padding:2px 8px;")
            top.addWidget(lvl)
            rl.addLayout(top)
            sl = LabeledSlider("مستوى الصوت", 0, 2, 1.0, fmt=pct)
            sl.setValue(v if v > 0.001 else 1.0, silent=True)
            sl.setEnabled(v > 0.001)
            rl.addWidget(sl)
            row.lvl, row.toggle, row.slider = lvl, on, sl

            def changed(*_, i=i, on=on, sl=sl):
                self.audio_vols[i] = sl.value() if on.isChecked() else 0.0
                sl.setEnabled(on.isChecked())
                self.schedule_live()
            on.toggled.connect(changed)
            sl.changed.connect(changed)
            self.audio_lay.addWidget(row)
            self.audio_rows.append(row)
        if "levels" in d:
            self._show_levels(d["levels"])
        else:
            w = FuncWorker(lambda d=d: (d["path"], E.track_levels(d["path"], d["info"])))
            w.result.connect(self._levels_ready)
            w.finished.connect(lambda w=w: self._workers.remove(w) if w in self._workers else None)
            self._workers.append(w)
            w.start()

    def _levels_ready(self, res):
        if isinstance(res, Exception):
            return
        path, levels = res
        for i in range(self.listw.count()):
            dd = self.listw.item(i).data(Qt.UserRole)
            if dd["path"] == path:
                dd["levels"] = levels
                self.listw.item(i).setData(Qt.UserRole, dd)
        cur = self.current()
        if cur and cur["path"] == path:
            self._show_levels(levels)

    def _show_levels(self, levels):
        for row, db in zip(self.audio_rows, levels):
            if db <= -60:
                row.lvl.setText("صامت")
                row.lvl.setStyleSheet(f"background:rgba(251,113,133,0.15);color:{BAD};padding:2px 8px;")
                row.lvl.setToolTip("هذا التراك ما فيه صوت في أول المقطع")
            else:
                row.lvl.setText(f"{db:.0f} dB")
                row.lvl.setStyleSheet(f"background:rgba(52,211,153,0.12);color:{GOOD};padding:2px 8px;")
                row.lvl.setToolTip("أعلى مستوى صوت في التراك")

    def _import_overlay(self):
        f, _ = QFileDialog.getOpenFileName(self, "اختر إطار الكام", "",
                                           "Frames (*.png *.webm *.mov *.gif *.webp *.jpg *.jpeg)")
        if not f:
            return
        try:
            name = E.import_overlay(f)
        except OSError as ex:
            QMessageBox.warning(self, APP_NAME, f"ما قدرت أضيف الإطار:\n{ex}")
            return
        codec = E.overlay_codec(name)
        probe_png = str(E.OVERLAY_DIR / name)
        if codec:
            probe_png = os.path.join(self.tmp, "overlay_first.png")
            if not E.overlay_first_frame(name, codec, probe_png):
                QMessageBox.warning(self, APP_NAME, "ما قدرت أقرأ ملف الإطار.")
                return
        size, hole = FC.overlay_info(probe_png)
        if not size:
            QMessageBox.warning(self, APP_NAME, "ما قدرت أقرأ الإطار.")
            return
        self.cam_overlay = {"name": name, "size": size, "hole": hole, "codec": codec}
        full = hole == [0, 0, 1, 1]
        self.ov_lbl.setText(f"الإطار{' المتحرك' if codec else ''}: {name}" +
                            ("" if full else "  ✓ لقيت الفتحة"))
        if full:
            QMessageBox.information(self, APP_NAME,
                                    "ما لقيت فتحة شفافة بالنص، فبحط الإطار فوق الكام كامل.\n"
                                    "الأفضل يكون الإطار (PNG أو WEBM شفاف) وفيه مكان الكام شفاف.")
        if self.layout_cb.currentData() != "vertical_stream":
            self.layout_cb.setCurrentIndex(self.layout_cb.findData("vertical_stream"))
        self._update_visibility()
        self.view_group.button(1).setChecked(True)
        self._set_view(1)
        self.schedule_preview()

    def _clear_overlay(self):
        self.cam_overlay = {"name": "", "size": [0, 0], "hole": [], "codec": ""}
        self.ov_lbl.setText("بدون إطار")
        self._update_visibility()
        self.schedule_preview()

    def _auto_detect(self):
        d, _t = self.preview_target()
        if not d:
            QMessageBox.information(self, APP_NAME, "أضف مقطع أول.")
            return
        self.detect_btn.setEnabled(False)
        self.detect_btn.setText("⏳ أدوّر على الكاميرا…")
        w = FuncWorker(lambda: FC.detect(d["path"], d["info"]))
        w.result.connect(self._detected)
        w.finished.connect(lambda w=w: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()

    def _detected(self, res):
        self.detect_btn.setEnabled(True)
        self.detect_btn.setText("🔍 تحديد تلقائي")
        if isinstance(res, Exception):
            self.face_msg.setText(f"صار خطأ: {res}")
            return
        rect, msg = res
        self.face_msg.setText(msg)
        if rect:
            self.facecam_rect = rect
            if not self.protect.isChecked() and self.layout_cb.currentData() != "vertical_facecam":
                self.protect.setChecked(True)
            v = 1 if self.layout_cb.currentData() in ("vertical_stream", "vertical_facecam") else 0
            self.view_group.button(v).setChecked(True)
            self._set_view(v)
            self.schedule_preview()

    def _pick_facecam(self):
        d, tt = self.preview_target()
        if not d:
            QMessageBox.information(self, APP_NAME, "أضف مقطع أول.")
            return
        png = os.path.join(self.tmp, "pick.png")
        ok, err = E.run_frame(E.frame_command(d["path"], png, tt, None, d["info"]))
        if not ok:
            QMessageBox.warning(self, APP_NAME, "ما قدرت أطلع صورة من المقطع.\n" + err[-400:])
            return
        dlg = FacecamDialog(self, QPixmap(png), self.facecam_rect)
        if dlg.exec() == QDialog.Accepted:
            self.facecam_rect = dlg.rect()
            self.face_msg.setText("تم تحديد الفيس كام يدويًا ✓")
            self.schedule_preview()

    def _update_visibility(self, *_):
        lay = self.layout_cb.currentData()
        self.res_box.setVisible(lay == "landscape")
        self.zoom.setVisible(lay in ("vertical_blur", "vertical_stream", "vertical_game"))
        self.crop_c.setVisible(lay in ("vertical_crop", "vertical_facecam", "vertical_blur", "vertical_game",
                                       "vertical_stream"))
        self.face_box.setVisible(lay == "vertical_facecam")
        self.stream_box.setVisible(lay in ("vertical_stream", "vertical_game"))
        self.cam_place_box.setVisible(lay == "vertical_stream")
        self.stream_hint.setText(
            "خلفية ضبابية، واللعب بالنص، والكام فوقه بإطارك — مكان الكام يتحدد من بطاقة «الفيس كام» فوق"
            if lay == "vertical_stream" else
            "اللعب بالنص وفوقه وتحته نسخة ضبابية من اللعبة — تحكم بطول اللعب ومكانه وتكبيره. "
            "وتقدر تكتب اسمك في المساحة الضبابية من بطاقة «النصوص»")
        self.border_box.setVisible(not self.cam_overlay["name"])
        prot = self.protect.isChecked()
        self.cam_color_box.setVisible(lay in ("vertical_facecam", "vertical_stream") and not prot)

    def read_settings(self) -> E.Settings:
        return E.Settings(
            lut=self.lut.currentData() or "", lut_strength=self.lut_str.value(),
            contrast=self.contrast.value(), brightness=self.bright.value(),
            saturation=self.sat.value(), gamma=self.gamma.value(), vibrance=self.vib.value(),
            realism=self.realism.value(),
            denoise=int(self.denoise.value()), sharpen=self.sharp.value(),
            layout=self.layout_cb.currentData(), resolution=self.res_cb.currentData(),
            crop_center=self.crop_c.value(), game_zoom=self.zoom.value(),
            protect_face=self.protect.isChecked(),
            facecam_rect=list(self.facecam_rect), facecam_ratio=self.face_ratio.value(),
            facecam_top=bool(self.face_pos.currentData()),
            facecam_lut=self.face_lut.currentData() or "", facecam_lut_strength=self.face_str.value(),
            facecam_pad=self.face_pad.value(), game_h=self.game_h.value(), game_y=self.game_y.value(),
            cam_w=self.cam_w.value(), cam_x=self.cam_x.value(), cam_y=self.cam_y.value(),
            cam_border=self.cam_border.currentData(), cam_overlay=self.cam_overlay["name"],
            cam_overlay_size=list(self.cam_overlay["size"]), cam_overlay_hole=list(self.cam_overlay["hole"]),
            cam_overlay_codec=self.cam_overlay.get("codec", ""), audio_vols=list(self.audio_vols),
            transition=self.trans_cb.currentData(), transition_dur=float(self.trans_dur.currentData()),
            music=self.music_name, music_vol=self.music_vol.value(), music_start=self.music_start.value(),
            music_fade_in=self.music_fin.value(), music_fade_out=self.music_fout.value(),
            music_loop=self.music_loop.isChecked(), music_duck=self.music_duck.isChecked(),
            text_layers=[dict(L) for L in self.text_layers],
            cap_on=self.cap_show.isChecked(), cap_style=dict(self.cap_style),
            codec=self.codec.currentData(), quality=int(self.quality.currentData()),
            use_gpu=self.gpu_chk.isChecked(), fps=self.fps.currentData(),
            output_dir=self.out_dir.text(),
        )

    def apply_settings(self, s: E.Settings):
        self._loading = True
        self._fill_luts(select=s.lut, face_select=s.facecam_lut)
        for w, v in ((self.lut_str, s.lut_strength), (self.contrast, s.contrast),
                     (self.bright, s.brightness), (self.sat, s.saturation), (self.vib, s.vibrance),
                     (self.gamma, s.gamma), (self.realism, s.realism), (self.denoise, s.denoise),
                     (self.sharp, s.sharpen), (self.zoom, s.game_zoom), (self.crop_c, s.crop_center),
                     (self.face_ratio, s.facecam_ratio), (self.face_str, s.facecam_lut_strength),
                     (self.face_pad, s.facecam_pad), (self.game_h, s.game_h), (self.game_y, s.game_y),
                     (self.cam_w, s.cam_w), (self.cam_x, s.cam_x), (self.cam_y, s.cam_y)):
            w.setValue(v, silent=True)
        for cb, v in ((self.layout_cb, s.layout), (self.res_cb, s.resolution),
                      (self.face_pos, bool(s.facecam_top)), (self.codec, s.codec),
                      (self.quality, int(s.quality)), (self.fps, s.fps), (self.cam_border, s.cam_border)):
            cb.blockSignals(True)
            i = cb.findData(v)
            cb.setCurrentIndex(max(0, i))
            cb.blockSignals(False)
        self.facecam_rect = list(s.facecam_rect)
        name = s.cam_overlay if E.overlay_exists(s.cam_overlay) else ""
        self.cam_overlay = {"name": name, "size": list(s.cam_overlay_size) if name else [0, 0],
                            "hole": list(s.cam_overlay_hole) if name else [],
                            "codec": s.cam_overlay_codec if name else ""}
        self.ov_lbl.setText(f"الإطار: {name}" if name else "بدون إطار")
        self.audio_vols = [float(v) for v in (s.audio_vols or [])]
        for w, v in ((self.music_vol, s.music_vol), (self.music_fin, s.music_fade_in),
                     (self.music_fout, s.music_fade_out)):
            w.setValue(v, silent=True)
        self.music_loop.set_now(bool(s.music_loop))
        self.music_duck.set_now(bool(s.music_duck))
        self._set_music(s.music, s.music_start)
        self.text_layers = [dict(new_text_layer(), **L) for L in (s.text_layers or [])]
        self.cap_style = dict(CAP_DEFAULT, **(s.cap_style or {}))
        self.cap_show.set_now(bool(s.cap_on))
        self._cap_style_to_ui()
        self._txt_refresh_list()
        for cb, v in ((self.trans_cb, s.transition), (self.trans_dur, float(s.transition_dur))):
            i = cb.findData(v)
            if i >= 0:
                cb.setCurrentIndex(i)
        self.protect.set_now(bool(s.protect_face))
        self.gpu_chk.set_now(bool(s.use_gpu))
        self.out_dir.setText(s.output_dir or "")
        self._loading = False
        self._update_visibility()

    # ---------------- bottom / export ----------------
    def _bottom_bar(self):
        p = QFrame(objectName="Panel")
        lay = QHBoxLayout(p)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(6)
        self.status = QLabel("جاهز — اسحب مقاطعك وابدأ", objectName="Muted")
        self.pbar = GradientBar()
        col.addWidget(self.status)
        col.addWidget(self.pbar)
        lay.addLayout(col, 1)
        self.open_btn = QPushButton("📂  فتح مجلد الحفظ")
        self.open_btn.clicked.connect(self._open_out)
        self.open_btn.setEnabled(False)
        self.cancel_btn = QPushButton("إيقاف", objectName="Danger")
        self.cancel_btn.clicked.connect(self.cancel_export)
        self.cancel_btn.hide()
        self.export_btn = QPushButton("🚀  ابدأ التصدير", objectName="Primary")
        self.export_btn.setCursor(Qt.PointingHandCursor)
        self.export_btn.clicked.connect(self.start_export)
        self.export_btn.setEnabled(False)
        glow(self.export_btn, ACCENT, 36, 170)
        lay.addWidget(self.open_btn)
        lay.addWidget(self.cancel_btn)
        lay.addWidget(self.export_btn)
        self.last_out = ""
        return p

    def _update_export_btn(self):
        if not hasattr(self, "export_btn"):
            return
        if hasattr(self, "mont_toggle") and self.mont_toggle.isChecked() and self.seglist.count():
            self.export_btn.setEnabled(self.export_worker is None)
            self.export_btn.setText(f"🎬  صدّر المونتاج ({self.seglist.count()} لقطات)")
            return
        n = self.listw.count()
        self.export_btn.setEnabled(n > 0 and self.export_worker is None)
        self.export_btn.setText(f"🚀  ابدأ التصدير ({n})" if n > 1 else "🚀  ابدأ التصدير")

    def _set_item(self, row, **kw):
        it = self.listw.item(row)
        if it:
            d = it.data(Qt.UserRole)
            d.update(kw)
            it.setData(Qt.UserRole, d)

    def start_export(self):
        if self.export_worker:
            return
        if self.mont_toggle.isChecked() and self.seglist.count():
            return self.start_montage()
        if self.listw.count() == 0:
            return
        if self.player:
            self.player.pause()
        s = self.read_settings()
        jobs = []
        for i in range(self.listw.count()):
            d = self.listw.item(i).data(Qt.UserRole)
            self._set_item(i, status="wait", prog=0.0)
            jobs.append((i, d["path"], d["info"], d["ts"], d["te"]))
        self.jobs_total = len(jobs)
        self.jobs_done = 0
        use_gpu = s.use_gpu and self.gpu_ok
        self.export_worker = ExportWorker(jobs, s, use_gpu)
        self.export_worker.texts = {}
        self.export_worker.caps = {}
        for row, _src, info, _a, _b in jobs:
            W, H = E.out_dims(s, info)
            self.export_worker.texts[row] = render_texts(s.text_layers, W, H, self.tmp)
            if s.cap_on:
                d = self.listw.item(row).data(Qt.UserRole)
                lines = CAP.chunk(self._cap_words_clip(d, d["ts"], d["te"]), int(self.cap_style.get("words", 4)))
                if lines:
                    self.status.setText("✍️ أجهّز الكابشن…")
                    QApplication.processEvents()
                    total = (d["te"] or info.duration) - (d["ts"] or 0)
                    self.export_worker.caps[row] = build_caption_stream(
                        lines, self.cap_style, W, H, total, self.tmp, f"exp{row}_{int(time.time())}")
        self.export_worker.progress.connect(self._on_progress)
        self.export_worker.item_done.connect(self._on_item_done)
        self.export_worker.finished_all.connect(self._on_all_done)
        self.export_btn.setEnabled(False)
        self.cancel_btn.show()
        self.export_worker.start()
        self._save_json("settings.json", s.to_dict())

    def start_montage(self):
        if self.player:
            self.player.pause()
        s = self.read_settings()
        segs = [{k: v for k, v in sg.items() if k != "thumb"} for sg in self.segments()]
        W, H = E.out_dims(s, segs[0]["info"])
        s.text_pngs = render_texts(s.text_layers, W, H, self.tmp)
        if s.cap_on:
            words, total = self._cap_words_montage()
            lines = CAP.chunk(words, int(self.cap_style.get("words", 4)))
            if lines:
                self.status.setText("✍️ أجهّز الكابشن…")
                QApplication.processEvents()
                s.cap_stream = build_caption_stream(lines, self.cap_style, W, H, total, self.tmp,
                                                    f"mont_{int(time.time())}")
        self.jobs_total, self.jobs_done = 1, 0
        self.export_worker = MontageWorker(segs, s, s.use_gpu and self.gpu_ok)
        self.export_worker.progress.connect(self._on_progress)
        self.export_worker.item_done.connect(self._on_item_done)
        self.export_worker.finished_all.connect(self._on_all_done)
        self.export_btn.setEnabled(False)
        self.cancel_btn.show()
        self.export_worker.start()
        self._save_json("settings.json", s.to_dict())

    def _on_progress(self, row, frac, eta):
        if row < 0:
            self.pbar.setValue(frac)
            self.status.setText(f"🎬 جاري تصدير المونتاج — {int(frac * 100)}%   {eta}")
            return
        self._set_item(row, status="run", prog=frac)
        total = (self.jobs_done + frac) / max(1, self.jobs_total)
        self.pbar.setValue(total)
        name = Path(self.listw.item(row).data(Qt.UserRole)["path"]).name
        self.status.setText(f"جاري تصدير {row + 1}/{self.jobs_total}: {name}  —  "
                            f"{int(frac * 100)}%   {eta}")

    def _on_item_done(self, row, ok, msg):
        self.jobs_done += 1
        if row >= 0:
            self._set_item(row, status="ok" if ok else "err", prog=1.0 if ok else 0.0)
        if ok:
            self.last_out = msg
            self.open_btn.setEnabled(True)
        elif msg != "أُلغي":
            QMessageBox.warning(self, APP_NAME, "صار خطأ في التصدير:\n\n" + msg[-1200:])

    def _on_all_done(self, ok, total):
        self.export_worker = None
        self.cancel_btn.hide()
        self._update_export_btn()
        if ok == total:
            self.pbar.setValue(1.0)
        self.status.setText(f"خلصنا ✅  تم تصدير {ok} من {total}" if ok else "ما تم تصدير شي")
        QApplication.alert(self)

    def cancel_export(self):
        if self.export_worker:
            self.export_worker.cancel()
            self.status.setText("جاري الإيقاف…")

    def _open_out(self):
        if self.last_out:
            if os.name == "nt":
                subprocess.Popen(["explorer", "/select,", os.path.normpath(self.last_out)])
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.last_out).parent)))

    def closeEvent(self, e):
        if self.export_worker:
            r = QMessageBox.question(self, APP_NAME, "فيه تصدير شغال. توقفه وتطلع؟")
            if r != QMessageBox.Yes:
                e.ignore()
                return
            self.export_worker.cancel()
            self.export_worker.wait(5000)
        if self.player:
            self.player.stop()
        if self.cut_player:
            self.cut_player.stop()
        self._save_json("settings.json", self.read_settings().to_dict())
        super().closeEvent(e)


class GradientBar(QWidget):
    def __init__(self):
        super().__init__()
        self.v = 0.0
        self.setFixedHeight(10)

    def setValue(self, v):
        self.v = max(0.0, min(1.0, v))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawRoundedRect(r, 5, 5)
        if self.v > 0:
            w = r.width() * self.v
            fr = QRectF(r.right() - w, r.top(), w, r.height())  # RTL fill
            g = QLinearGradient(fr.topLeft(), fr.topRight())
            g.setColorAt(0, QColor(ACCENT2))
            g.setColorAt(1, QColor(ACCENT))
            p.setBrush(QBrush(g))
            p.drawRoundedRect(fr, 5, 5)


# --------------------------------------------------------------------------
_AVATAR = None


def make_logo(size=64) -> QPixmap:
    """VIBORY avatar (avatar.png next to the app); falls back to a drawn red smiley."""
    global _AVATAR
    if _AVATAR is None:
        path = E.base_dir() / "avatar.png"
        _AVATAR = QPixmap(str(path)) if path.exists() else QPixmap()
    if not _AVATAR.isNull():
        return _AVATAR.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#0B0B0D"))
    p.drawEllipse(QRectF(0, 0, size, size))
    pen = QPen(QColor(ACCENT), size * 0.08)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QRectF(size * 0.2, size * 0.2, size * 0.6, size * 0.6))
    p.drawLine(QPointF(size * 0.4, size * 0.38), QPointF(size * 0.4, size * 0.47))
    p.drawLine(QPointF(size * 0.6, size * 0.38), QPointF(size * 0.61, size * 0.47))
    p.drawArc(QRectF(size * 0.34, size * 0.4, size * 0.32, size * 0.22), 200 * 16, 140 * 16)
    p.end()
    return pm


def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VIBORY.Studio")
        except Exception:  # noqa
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(DATA_NAME)
    app.setApplicationDisplayName(APP_LATIN)
    app.setOrganizationName("Saql")
    app.setLayoutDirection(Qt.RightToLeft)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    load_fonts()
    app.setStyleSheet(QSS)
    ico = QIcon()
    for s in (16, 32, 48, 64, 128, 256):
        ico.addPixmap(make_logo(s))
    app.setWindowIcon(ico)
    w = MainWindow()
    w.show()
    if len(sys.argv) > 1:
        w.add_files(sys.argv[1:])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
