"""
Saql Studio - processing engine.
Builds FFmpeg filter graphs for enhancing gameplay clips and exporting them
for TikTok / Instagram / YouTube, using NVIDIA NVENC when available.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path


# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
def base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


LUT_DIR = base_dir() / "luts"
OVERLAY_DIR = base_dir() / "overlays"   # ffmpeg runs with cwd=LUT_DIR -> "../overlays/x.png"
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW


def _find_tool(name: str) -> str:
    exe = name + (".exe" if os.name == "nt" else "")
    local = base_dir() / "ffmpeg" / "bin" / exe
    if local.exists():
        return str(local)
    found = shutil.which(name)
    return found or name


FFMPEG = _find_tool("ffmpeg")
FFPROBE = _find_tool("ffprobe")


def run_quiet(args, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(
        args, capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=NO_WINDOW, **kw
    )


def tools_ok() -> bool:
    try:
        return run_quiet([FFMPEG, "-version"]).returncode == 0
    except OSError:
        return False


# --------------------------------------------------------------------------
# Probing
# --------------------------------------------------------------------------
@dataclass
class MediaInfo:
    width: int = 1920
    height: int = 1080
    fps: float = 60.0
    duration: float = 0.0
    has_audio: bool = True
    audio_tracks: list = field(default_factory=list)   # [{"title":..., "channels":..}]


def probe(path: str) -> MediaInfo:
    r = run_quiet([
        FFPROBE, "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height,r_frame_rate,channels:stream_tags=title,handler_name"
        ":format=duration",
        "-of", "json", path,
    ])
    info = MediaInfo()
    try:
        data = json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        return info
    streams = data.get("streams", [])
    vids = [s for s in streams if s.get("codec_type") == "video"]
    auds = [s for s in streams if s.get("codec_type") == "audio"]
    info.has_audio = bool(auds)
    for i, a in enumerate(auds):
        tags = a.get("tags") or {}
        title = tags.get("title") or tags.get("handler_name") or ""
        if title.lower() in ("soundhandler", "sound handler", "audiohandler"):
            title = ""
        info.audio_tracks.append({"title": title, "channels": int(a.get("channels") or 2)})
    if vids:
        v = vids[0]
        info.width = int(v.get("width") or info.width)
        info.height = int(v.get("height") or info.height)
        fr = v.get("r_frame_rate", "60/1")
        try:
            n, d = fr.split("/")
            info.fps = float(n) / float(d) if float(d) else 60.0
        except ValueError:
            pass
    try:
        info.duration = float(data.get("format", {}).get("duration") or 0)
    except ValueError:
        pass
    return info


def track_levels(path: str, info: MediaInfo, seconds: float = 45) -> list[float]:
    """Peak level (dB) of each audio track over the first seconds. <= -70 means silent."""
    out = []
    for i in range(len(info.audio_tracks)):
        r = run_quiet([FFMPEG, "-hide_banner", "-nostats", "-t", _f(seconds), "-i", path,
                       "-map", f"0:a:{i}", "-af", "volumedetect", "-f", "null", "-"], timeout=120)
        m = re.search(r"max_volume:\s*(-?[\d.]+|-inf) dB", r.stderr or "")
        if not m or m.group(1) == "-inf":
            out.append(-91.0)
        else:
            out.append(float(m.group(1)))
    return out


# --------------------------------------------------------------------------
# Encoders
# --------------------------------------------------------------------------
_encoder_cache: dict[str, bool] = {}


def encoder_works(name: str) -> bool:
    """Actually try a tiny encode - listing in -encoders isn't enough for NVENC."""
    if name in _encoder_cache:
        return _encoder_cache[name]
    try:
        r = run_quiet([
            FFMPEG, "-hide_banner", "-v", "error", "-f", "lavfi",
            "-i", "color=black:s=320x240:d=0.2", "-c:v", name, "-f", "null", "-",
        ], timeout=30)
        ok = r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    _encoder_cache[name] = ok
    return ok


def gpu_available() -> bool:
    return encoder_works("h264_nvenc")


CODECS = {
    "h264": {"gpu": "h264_nvenc", "cpu": "libx264"},
    "hevc": {"gpu": "hevc_nvenc", "cpu": "libx265"},
    "av1": {"gpu": "av1_nvenc", "cpu": "libsvtav1"},
}


def encoder_args(codec: str, quality: int, use_gpu: bool) -> list[str]:
    c = CODECS.get(codec, CODECS["h264"])
    q = str(quality)
    if use_gpu:
        enc = c["gpu"]
        args = ["-c:v", enc, "-preset", "p7", "-tune", "hq", "-rc", "vbr",
                "-cq", q, "-b:v", "0", "-maxrate", "80M", "-bufsize", "160M",
                "-spatial-aq", "1", "-rc-lookahead", "32"]
        if codec == "h264":
            args += ["-temporal-aq", "1", "-profile:v", "high"]
        elif codec == "hevc":
            args += ["-temporal-aq", "1", "-profile:v", "main", "-tag:v", "hvc1"]
        return args
    enc = c["cpu"]
    if codec == "h264":
        return ["-c:v", enc, "-preset", "slow", "-crf", q, "-profile:v", "high"]
    if codec == "hevc":
        return ["-c:v", enc, "-preset", "medium", "-crf", q, "-tag:v", "hvc1"]
    return ["-c:v", enc, "-preset", "6", "-crf", str(min(63, quality + 8))]


# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------
@dataclass
class Settings:
    # colour
    lut: str = "WZ_Punch_TealOrange.cube"
    lut_strength: float = 1.0
    contrast: float = 1.0
    brightness: float = 0.0
    saturation: float = 1.0
    gamma: float = 1.0
    vibrance: float = 0.0
    realism: float = 0.0      # 0..1 cinematic "realism" look
    # clarity
    denoise: int = 1          # 0..3
    sharpen: float = 0.45     # 0..1 (CAS)
    # layout
    layout: str = "landscape"       # landscape (= enhance only, keep shape) | vertical_blur | vertical_crop | vertical_facecam
    resolution: str = "source"      # landscape only: source | 1080 | 1440 | 2160
    crop_center: float = 0.5        # vertical crop / game part horizontal position
    game_zoom: float = 1.0          # vertical_blur foreground zoom (1 = fit width)
    protect_face: bool = False      # keep facecam pixels 100% original
    facecam_rect: list = field(default_factory=lambda: [0.72, 0.05, 0.25, 0.25])  # x,y,w,h normalized
    facecam_ratio: float = 0.40     # share of the vertical frame height
    facecam_top: bool = True
    facecam_lut: str = "FaceCam_Warm_Skin.cube"
    facecam_lut_strength: float = 0.7
    facecam_pad: float = 0.0        # grow the facecam box (to include your OBS frame / name tag)
    # "stream" layout: blurred background + gameplay + floating facecam
    game_h: float = 0.80            # gameplay height share of the vertical frame
    game_y: float = 0.56            # gameplay vertical centre (0 top .. 1 bottom)
    cam_w: float = 0.50             # facecam width share of the frame
    cam_x: float = 0.50             # facecam horizontal centre
    cam_y: float = 0.09             # facecam top edge
    cam_border: str = "none"        # none | white | black | accent
    cam_overlay: str = ""           # PNG frame file name in /overlays
    cam_overlay_size: list = field(default_factory=lambda: [0, 0])
    cam_overlay_hole: list = field(default_factory=list)   # [x,y,w,h] normalized transparent window
    cam_overlay_codec: str = ""     # "" image | vp9 | vp8 | other video
    # audio: volume per track (index = OBS track order). Missing -> 100%. 0 = muted
    audio_vols: list = field(default_factory=list)
    # montage
    transition: str = "none"        # none | fade | fadewhite | zoomin | slideleft | circleopen
    transition_dur: float = 0.35
    # background music
    music: str = ""                 # file name in /music
    music_vol: float = 0.35
    music_start: float = 0.0        # where to start inside the song (s)
    music_fade_in: float = 1.0
    music_fade_out: float = 2.0
    music_loop: bool = True
    music_duck: bool = False        # lower the music automatically under your voice / game
    # text / logo layers (edited in the app; rendered to PNG by the app with Qt)
    text_layers: list = field(default_factory=list)
    text_pngs: list = field(default_factory=list)   # runtime: [[png, start, end, in, out, dur], ...]
    # auto captions
    cap_on: bool = True
    cap_style: dict = field(default_factory=dict)
    cap_stream: list = field(default_factory=list)  # runtime: [ffconcat_path, y]
    # export
    codec: str = "h264"
    quality: int = 17
    use_gpu: bool = True
    fps: str = "source"             # source | 30 | 60
    trim_start: float = 0.0
    trim_end: float = 0.0           # 0 = till the end
    audio_kbps: int = 320
    output_dir: str = ""            # empty = next to source

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        s = cls()
        for k, v in (d or {}).items():
            if hasattr(s, k):
                setattr(s, k, v)
        return s


# --------------------------------------------------------------------------
# Filter graph
# --------------------------------------------------------------------------
DENOISE = {1: "hqdn3d=1.5:1.5:3:3", 2: "hqdn3d=3:2.5:6:5", 3: "hqdn3d=5:4:9:8"}
SAFE_NAME = re.compile(r"^[A-Za-z0-9_.\-]+$")


def lut_exists(name: str) -> bool:
    return bool(name) and SAFE_NAME.match(name) is not None and (LUT_DIR / name).exists()


LUT_EXT = (".cube", ".3dl", ".dat", ".m3d", ".csp")


def list_luts() -> list[str]:
    if not LUT_DIR.exists():
        return []
    return sorted(p.name for p in LUT_DIR.iterdir() if p.suffix.lower() in LUT_EXT)


def import_lut(src: str) -> str:
    """Copy a user LUT into the luts folder with an FFmpeg-safe name."""
    p = Path(src)
    ext = p.suffix.lower() if p.suffix.lower() in LUT_EXT else ".cube"
    stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", p.stem).strip("_") or "Custom"
    name = f"{stem}{ext}"
    LUT_DIR.mkdir(parents=True, exist_ok=True)
    i = 2
    while (LUT_DIR / name).exists() and (LUT_DIR / name).read_bytes() != p.read_bytes():
        name = f"{stem}_{i}{ext}"
        i += 1
    shutil.copyfile(p, LUT_DIR / name)
    return name


def overlay_exists(name: str) -> bool:
    return bool(name) and SAFE_NAME.match(name) is not None and (OVERLAY_DIR / name).exists()


def import_overlay(src: str) -> str:
    """Copy a facecam frame (PNG, or animated WEBM/MOV/GIF) into /overlays with a safe name."""
    p = Path(src)
    stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", p.stem).strip("_") or "Frame"
    OVERLAY_DIR.mkdir(parents=True, exist_ok=True)
    src_ext = p.suffix.lower()
    keep = src_ext in VIDEO_OVERLAY_EXT or src_ext == ".png"
    ext = src_ext if keep else ".png"
    name = f"{stem}{ext}"
    i = 2
    while (OVERLAY_DIR / name).exists() and (OVERLAY_DIR / name).read_bytes() != p.read_bytes():
        name = f"{stem}_{i}{ext}"
        i += 1
    if keep:
        shutil.copyfile(p, OVERLAY_DIR / name)
    else:  # jpg/webp still -> png
        run_quiet([FFMPEG, "-y", "-v", "error", "-i", str(p), str(OVERLAY_DIR / name)])
    return name


VIDEO_OVERLAY_EXT = (".webm", ".mov", ".gif", ".apng")


def overlay_codec(name: str) -> str:
    """'' for still images; otherwise the video codec (vp9/vp8/...) of an animated frame."""
    if Path(name).suffix.lower() not in VIDEO_OVERLAY_EXT:
        return ""
    r = run_quiet([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                   "stream=codec_name", "-of", "csv=p=0", str(OVERLAY_DIR / name)])
    return (r.stdout or "").strip().splitlines()[0] if (r.stdout or "").strip() else "video"


def overlay_first_frame(name: str, codec: str, dst_png: str) -> bool:
    """Decode one frame WITH transparency (VP8/VP9 alpha needs libvpx)."""
    dec = {"vp9": ["-c:v", "libvpx-vp9"], "vp8": ["-c:v", "libvpx"]}.get(codec, [])
    r = run_quiet([FFMPEG, "-y", "-v", "error", *dec, "-i", str(OVERLAY_DIR / name),
                   "-frames:v", "1", "-pix_fmt", "rgba", dst_png])
    return r.returncode == 0


def _f(x: float) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".") or "0"


def _even(x: float) -> int:
    return max(2, int(round(x / 2.0)) * 2)


class _Graph:
    def __init__(self, prefix: str = ""):
        self.parts: list[str] = []
        self.n = 0
        self.p = prefix

    def label(self, p="t") -> str:
        self.n += 1
        return f"{self.p}{p}{self.n}"

    def fx(self, name: str) -> str:
        return f"{self.p}{name}"

    def add(self, inp: str, filt: str, out: str | None = None) -> str:
        out = out or self.label()
        self.parts.append(f"[{inp}]{filt}[{out}]")
        return out

    def raw(self, s: str):
        self.parts.append(s)

    def text(self) -> str:
        return ";".join(self.parts)


def _realism(g: _Graph, cur: str, r: float, w: int, h: int) -> str:
    """'Realism' look: local contrast (clarity), soft bloom on highlights,
    filmic contrast, subtle vignette and fine grain. Not AI - a cinematic grade."""
    r = min(1.0, max(0.0, r))
    # clarity / local contrast (luma only)
    cur = g.add(cur, f"unsharp=lx=13:ly=13:la={_f(0.6 * r)}:cx=5:cy=5:ca=0")
    # filmic punch
    cur = g.add(cur, f"eq=contrast={_f(1 + 0.07 * r)}:saturation={_f(1 + 0.06 * r)}")
    # bloom
    cur = g.add(cur, "format=gbrp")
    a, b, bl, o = g.label("ra"), g.label("rb"), g.label("rbl"), g.label("ro")
    qw, qh = _even(w / 4), _even(h / 4)
    g.raw(f"[{cur}]split[{a}][{b}]")
    g.raw(f"[{b}]scale={qw}:{qh}:flags=bilinear,curves=all='0/0 0.6/0 1/1',"
          f"gblur=sigma=7,scale={w}:{h}:flags=bicubic[{bl}]")
    g.raw(f"[{a}][{bl}]blend=all_mode=screen:all_opacity={_f(0.5 * r)}[{o}]")
    cur = o
    # vignette + grain
    cur = g.add(cur, f"vignette=angle={_f(0.12 + 0.33 * r)}")
    if r > 0.2:
        cur = g.add(cur, f"noise=alls={int(1 + 4 * r)}:allf=t")
    return cur


def _enhance(g: _Graph, inp: str, s: Settings, lut: str, lut_strength: float,
             color: bool = True, w: int = 1920, h: int = 1080) -> str:
    cur = inp
    if s.denoise in DENOISE:
        cur = g.add(cur, DENOISE[s.denoise])
    if lut_exists(lut) and lut_strength > 0.001:
        cur = g.add(cur, "format=gbrp")
        lut_f = f"lut3d=file={lut}:interp=tetrahedral"
        if abs(lut_strength - 1.0) < 0.005:
            cur = g.add(cur, lut_f)
        else:
            a, b, l, o = g.label("a"), g.label("b"), g.label("l"), g.label("m")
            g.raw(f"[{cur}]split[{a}][{b}]")
            g.raw(f"[{b}]{lut_f}[{l}]")
            if lut_strength < 1.0:
                # blend: the TOP input wins in "normal" mode -> the filtered picture goes on top
                g.raw(f"[{l}][{a}]blend=all_mode=normal:all_opacity={_f(lut_strength)}[{o}]")
            else:
                # more than 100%: push past the LUT (orig + (lut - orig) * k)
                g.raw(f"[{a}][{l}]blend=all_expr='clip(A+(B-A)*{_f(lut_strength)},0,255)'[{o}]")
            cur = o
    if color:
        eq = []
        if abs(s.contrast - 1) > 1e-3:
            eq.append(f"contrast={_f(s.contrast)}")
        if abs(s.brightness) > 1e-3:
            eq.append(f"brightness={_f(s.brightness)}")
        if abs(s.saturation - 1) > 1e-3:
            eq.append(f"saturation={_f(s.saturation)}")
        if abs(s.gamma - 1) > 1e-3:
            eq.append(f"gamma={_f(s.gamma)}")
        if eq:
            cur = g.add(cur, "eq=" + ":".join(eq))
        if s.vibrance > 0.001:
            cur = g.add(cur, f"vibrance=intensity={_f(s.vibrance)}")
        if s.realism > 0.001:
            cur = _realism(g, cur, s.realism, w, h)
    if s.sharpen > 0.001:
        cur = g.add(cur, f"cas=strength={_f(min(1.0, s.sharpen))}")
    return cur


def face_box(s: Settings, info: MediaInfo) -> tuple[int, int, int, int]:
    fx, fy, fw, fh = [float(v) for v in s.facecam_rect]
    pad = max(0.0, float(getattr(s, "facecam_pad", 0.0) or 0.0))
    if pad:
        px, py = fw * pad, fh * pad
        fx, fy, fw, fh = fx - px, fy - py, fw + 2 * px, fh + 2 * py
        fx2, fy2 = min(1.0, fx + fw), min(1.0, fy + fh)
        fx, fy = max(0.0, fx), max(0.0, fy)
        fw, fh = fx2 - fx, fy2 - fy
    fx, fy = max(0.0, min(0.98, fx)), max(0.0, min(0.98, fy))
    fw, fh = max(0.02, min(1 - fx, fw)), max(0.02, min(1 - fy, fh))
    X = int(fx * info.width) // 2 * 2
    Y = int(fy * info.height) // 2 * 2
    FW = min(_even(fw * info.width), (info.width - X) // 2 * 2)
    FH = min(_even(fh * info.height), (info.height - Y) // 2 * 2)
    return X, Y, FW, FH


def _base(g: _Graph, src: str, s: Settings, info: MediaInfo) -> str:
    """Enhanced full frame. If 'protect_face' is on, the facecam area is put back
    exactly as recorded (no colour, no sharpening, nothing)."""
    if not s.protect_face:
        return _enhance(g, src, s, s.lut, s.lut_strength, w=info.width, h=info.height)
    X, Y, FW, FH = face_box(s, info)
    mn, pf = g.label("mn"), g.label("pf")
    g.raw(f"[{src}]split[{mn}][{pf}]")
    cur = _enhance(g, mn, s, s.lut, s.lut_strength, w=info.width, h=info.height)
    cur = g.add(cur, "format=yuv420p")
    face = g.add(pf, f"crop={FW}:{FH}:{X}:{Y}")
    out = g.label("pr")
    g.raw(f"[{cur}][{face}]overlay={X}:{Y}[{out}]")
    return out


def _blur_bg(g: _Graph, inp: str, W: int, H: int) -> str:
    return g.add(inp, f"scale=270:480:force_original_aspect_ratio=increase,crop=270:480,"
                      f"gblur=sigma=12,eq=brightness=-0.06:saturation=1.1,"
                      f"scale={W}:{H}:flags=bicubic,setsar=1")


def uses_overlay(s: Settings, layout: str | None = None) -> bool:
    return ((layout or s.layout) == "vertical_stream" and overlay_exists(s.cam_overlay)
            and bool(s.cam_overlay_size) and s.cam_overlay_size[0] > 0)


def overlay_input_args(s: Settings) -> list[str]:
    """Extra ffmpeg input for the facecam frame (looped forever; graph uses shortest=1)."""
    path = str(OVERLAY_DIR / s.cam_overlay)
    if not s.cam_overlay_codec:
        return ["-loop", "1", "-i", path]
    dec = {"vp9": ["-c:v", "libvpx-vp9"], "vp8": ["-c:v", "libvpx"]}.get(s.cam_overlay_codec, [])
    return [*dec, "-stream_loop", "-1", "-i", path]


def _stream_layout(g: _Graph, src: str, s: Settings, info: MediaInfo, W: int, H: int,
                   ov_label: str = "1:v", with_cam: bool = True) -> str:
    """Blurred background, gameplay band, and the facecam floating on top
    (with the streamer's own frame: either cropped from the recording or a PNG overlay)."""
    ssg, ssf, ssb, ssm = g.fx("ssg"), g.fx("ssf"), g.fx("ssb"), g.fx("ssm")
    if with_cam:
        g.raw(f"[{src}]split[{ssg}][{ssf}]")
    else:
        ssg = src
    base = _enhance(g, ssg, s, s.lut, s.lut_strength, w=info.width, h=info.height)
    g.raw(f"[{base}]split[{ssb}][{ssm}]")
    bg = _blur_bg(g, ssb, W, H)

    # gameplay band
    GH = _even(H * min(0.95, max(0.3, s.game_h)))
    zoom = min(2.5, max(1.0, s.game_zoom))
    cw = min(info.width, info.height * W / GH) / zoom
    ch = cw * GH / W
    cw, ch = _even(min(info.width, cw)), _even(min(info.height, ch))
    cx = int((info.width - cw) * min(1, max(0, s.crop_center)))
    cy = int((info.height - ch) / 2)
    game = g.add(ssm, f"crop={cw}:{ch}:{cx}:{cy},scale={W}:{GH}:flags=lanczos,setsar=1")
    gy = int(min(H - GH, max(0, s.game_y * H - GH / 2)))
    cur = g.label("sg")
    g.raw(f"[{bg}][{game}]overlay=0:{gy}[{cur}]")

    if not with_cam:
        return cur

    # facecam
    X0, Y0, CW, CH = face_box(s, info)
    cam = g.add(ssf, f"crop={CW}:{CH}:{X0}:{Y0}")
    if not s.protect_face:
        cam = _enhance(g, cam, s, s.facecam_lut, s.facecam_lut_strength, color=False, w=CW, h=CH)
    Wc = _even(W * min(1.0, max(0.15, s.cam_w)))
    if uses_overlay(s, "vertical_stream"):
        pw, ph = s.cam_overlay_size
        Hc = _even(Wc * ph / pw)
        hole = s.cam_overlay_hole if len(s.cam_overlay_hole or []) == 4 else [0, 0, 1, 1]
        hx, hy, hw, hh = [float(v) for v in hole]
        cam_w, cam_h = _even(Wc * hw), _even(Hc * hh)
        X = int(min(W - Wc, max(0, s.cam_x * W - Wc / 2)))
        Y = int(min(H - Hc, max(0, s.cam_y * H)))
        cam = g.add(cam, f"scale={cam_w}:{cam_h}:force_original_aspect_ratio=increase:flags=lanczos,"
                         f"crop={cam_w}:{cam_h},setsar=1")
        c2 = g.label("sc")
        g.raw(f"[{cur}][{cam}]overlay={X + int(Wc * hx)}:{Y + int(Hc * hy)}[{c2}]")
        fr = g.label("fr")
        g.raw(f"[{ov_label}]format=rgba,scale={Wc}:{Hc}:flags=lanczos[{fr}]")
        c3 = g.label("so")
        g.raw(f"[{c2}][{fr}]overlay={X}:{Y}:format=auto:shortest=1[{c3}]")
        return c3
    Hc = _even(Wc * CH / CW)
    cam = g.add(cam, f"scale={Wc}:{Hc}:flags=lanczos,setsar=1")
    border = {"white": "white", "black": "black", "accent": "0xE5101E"}.get(s.cam_border)
    if border:
        th = max(4, Wc // 90)
        cam = g.add(cam, f"drawbox=x=0:y=0:w=iw:h=ih:color={border}:t={th}")
    X = int(min(W - Wc, max(0, s.cam_x * W - Wc / 2)))
    Y = int(min(H - Hc, max(0, s.cam_y * H)))
    c2 = g.label("sc")
    g.raw(f"[{cur}][{cam}]overlay={X}:{Y}[{c2}]")
    return c2


def build_graph(s: Settings, info: MediaInfo, layout: str | None = None,
                src: str = "0:v", out: str = "vout", ov_label: str = "1:v",
                prefix: str = "") -> str:
    layout = layout or s.layout
    g = _Graph(prefix)
    W, H = 1080, 1920

    if layout == "landscape":
        # "Enhance only": keep the clip's own shape (horizontal OR vertical).
        # Resolution targets the SHORT side, so a 1080x1920 clip stays 1080x1920 at "1080".
        cur = _base(g, src, s, info)
        if s.resolution in ("1080", "1440", "2160"):
            target = int(s.resolution)
            if info.height > info.width:      # vertical clip
                if target != info.width:
                    cur = g.add(cur, f"scale={target}:-2:flags=lanczos")
            elif target != info.height:       # horizontal clip
                cur = g.add(cur, f"scale=-2:{target}:flags=lanczos")

    elif layout == "vertical_crop":
        cur = _base(g, src, s, info)
        cw = _even(min(info.width, info.height * 9 / 16))
        x = int((info.width - cw) * min(1, max(0, s.crop_center)))
        cur = g.add(cur, f"crop={cw}:{_even(info.height)}:{x}:0,scale={W}:{H}:flags=lanczos,setsar=1")

    elif layout == "vertical_facecam":
        X, Y, CW, CH = face_box(s, info)
        FH = _even(H * min(0.7, max(0.2, s.facecam_ratio)))
        GH = H - FH
        gsrc, fsrc = g.fx("gsrc"), g.fx("fsrc")
        g.raw(f"[{src}]split[{gsrc}][{fsrc}]")
        # face
        face = g.add(fsrc, f"crop={CW}:{CH}:{X}:{Y}")
        if not s.protect_face:
            face = _enhance(g, face, s, s.facecam_lut, s.facecam_lut_strength, color=False)
        face = g.add(face, f"scale={W}:{FH}:force_original_aspect_ratio=increase:flags=lanczos,"
                           f"crop={W}:{FH},setsar=1")
        # game
        gw = _even(min(info.width, info.height * W / GH))
        gh = _even(min(info.height, gw * GH / W))
        gx = int((info.width - gw) * min(1, max(0, s.crop_center)))
        gy = int((info.height - gh) / 2)
        game = g.add(gsrc, f"crop={gw}:{gh}:{gx}:{gy}")
        game = _enhance(g, game, s, s.lut, s.lut_strength, w=gw, h=gh)
        game = g.add(game, f"scale={W}:{GH}:flags=lanczos,setsar=1")
        top, bottom = (face, game) if s.facecam_top else (game, face)
        cur = g.label("st")
        g.raw(f"[{top}][{bottom}]vstack=inputs=2[{cur}]")

    elif layout == "vertical_game":
        cur = _stream_layout(g, src, s, info, W, H, ov_label, with_cam=False)

    elif layout == "vertical_stream":
        cur = _stream_layout(g, src, s, info, W, H, ov_label)

    else:  # vertical_blur
        cur = _base(g, src, s, info)
        bgs, fgs = g.fx("bgs"), g.fx("fgs")
        g.raw(f"[{cur}]split[{bgs}][{fgs}]")
        bg = g.add(bgs, f"scale=270:480:force_original_aspect_ratio=increase,crop=270:480,"
                          f"gblur=sigma=12,eq=brightness=-0.06:saturation=1.1,"
                          f"scale={W}:{H}:flags=bicubic,setsar=1")
        zoom = min(2.5, max(1.0, s.game_zoom))
        fw = _even(W * zoom)
        fg = g.add(fgs, f"scale={fw}:-2:flags=lanczos")
        if zoom > 1.001:
            fg = g.add(fg, f"crop={W}:min(ih\\,{H}):(iw-{W})*{_f(s.crop_center)}:(ih-oh)/2")
        fg = g.add(fg, "setsar=1")
        cur = g.label("ov")
        g.raw(f"[{bg}][{fg}]overlay=(W-w)/2:(H-h)/2[{cur}]")

    tail = []
    if s.fps in ("30", "60"):
        tail.append(f"fps={s.fps}")
    tail.append("format=yuv420p")
    g.add(cur, ",".join(tail), out)
    return g.text()


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------
def _trim_args(s: Settings, info: MediaInfo) -> tuple[list[str], list[str], float]:
    pre, post = [], []
    start = max(0.0, s.trim_start or 0.0)
    end = s.trim_end or 0.0
    total = info.duration or 0.0
    if start > 0:
        pre = ["-ss", _f(start)]
    if end and end > start:
        post = ["-t", _f(end - start)]
        length = end - start
    else:
        length = max(0.0, total - start)
    return pre, post, length


def audio_graph(s: Settings, info: MediaInfo, inp: int, out: str, dur: float | None = None,
                prefix: str = "") -> str:
    """Mix the clip's audio tracks with the user's per-track volumes -> [out] (48k stereo)."""
    fmt = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    parts, labels = [], []
    for i in range(len(info.audio_tracks)):
        v = s.audio_vols[i] if i < len(s.audio_vols) else 1.0
        if v <= 0.001:
            continue
        lb = f"{prefix}ax{i}"
        parts.append(f"[{inp}:a:{i}]volume={_f(v)},{fmt}[{lb}]")
        labels.append(lb)
    tail = f",apad,atrim=duration={_f(dur)}" if dur else ""
    if not labels:
        d = _f(dur) if dur else "1"
        parts.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={d},{fmt}[{out}]")
    elif len(labels) == 1:
        parts.append(f"[{labels[0]}]asetpts=PTS-STARTPTS{tail}[{out}]")
    else:
        ins = "".join(f"[{x}]" for x in labels)
        parts.append(f"{ins}amix=inputs={len(labels)}:normalize=0:dropout_transition=0,"
                     f"alimiter=limit=0.97:level=disabled,asetpts=PTS-STARTPTS{tail}[{out}]")
    return ";".join(parts)


def _audio_wanted(s: Settings, info: MediaInfo) -> bool:
    return any((s.audio_vols[i] if i < len(s.audio_vols) else 1.0) > 0.001
               for i in range(len(info.audio_tracks)))


MUSIC_DIR = base_dir() / "music"
MUSIC_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma",
             ".mp4", ".mkv", ".mov", ".webm")


def music_exists(name: str) -> bool:
    return bool(name) and SAFE_NAME.match(name) is not None and (MUSIC_DIR / name).exists()


def import_music(src: str) -> str:
    p = Path(src)
    ext = p.suffix.lower() if p.suffix.lower() in MUSIC_EXT else ".mp3"
    stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", p.stem).strip("_") or "Song"
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{stem}{ext}"
    i = 2
    while (MUSIC_DIR / name).exists() and (MUSIC_DIR / name).stat().st_size != p.stat().st_size:
        name = f"{stem}_{i}{ext}"
        i += 1
    if not (MUSIC_DIR / name).exists():
        shutil.copyfile(p, MUSIC_DIR / name)
    return name


def music_duration(name: str) -> float:
    r = run_quiet([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                   str(MUSIC_DIR / name)])
    try:
        return float((r.stdout or "0").strip().splitlines()[0])
    except (ValueError, IndexError):
        return 0.0


def uses_music(s: Settings) -> bool:
    return music_exists(s.music) and s.music_vol > 0.001


def music_input_args(s: Settings) -> list[str]:
    args = ["-ss", _f(max(0.0, s.music_start))] if s.music_start > 0 else []
    if s.music_loop:
        args += ["-stream_loop", "-1"]
    return args + ["-i", str(MUSIC_DIR / s.music)]


def music_mix(s: Settings, in_idx: int, base: str, out: str, total: float) -> str:
    """Mix background music under [base] -> [out]. Optional ducking (sidechain)."""
    fmt = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    total = max(0.2, total)
    chain = [fmt, f"volume={_f(s.music_vol)}", f"atrim=duration={_f(total)}", "asetpts=PTS-STARTPTS"]
    fi, fo = max(0.0, s.music_fade_in), max(0.0, s.music_fade_out)
    if fi > 0.01:
        chain.append(f"afade=t=in:st=0:d={_f(min(fi, total / 2))}")
    if fo > 0.01:
        d = min(fo, total / 2)
        chain.append(f"afade=t=out:st={_f(total - d)}:d={_f(d)}")
    parts = [f"[{in_idx}:a]" + ",".join(chain) + "[mus]"]
    lim = "alimiter=limit=0.97:level=disabled"
    if s.music_duck:
        parts.append(f"[{base}]asplit=2[mb1][mb2]")
        parts.append("[mus][mb2]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[mdk]")
        parts.append(f"[mb1][mdk]amix=inputs=2:normalize=0:duration=first,{lim}[{out}]")
    else:
        parts.append(f"[{base}][mus]amix=inputs=2:normalize=0:duration=first,{lim}[{out}]")
    return ";".join(parts)


def _video_tail_args() -> list[str]:
    return ["-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
            "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart"]


def _texts(s: Settings) -> list:
    return [x for x in (s.text_pngs or []) if x and os.path.exists(x[0])]


def text_input_args(s: Settings) -> list[str]:
    args = []
    for item in _texts(s):
        args += ["-loop", "1", "-i", item[0]]
    return args


def text_chain(s: Settings, graph: str, first_idx: int, W: int, H: int) -> str:
    """Put the text/logo PNG layers over the finished picture: [vout] -> [vout]."""
    items = _texts(s)
    if not items:
        return graph
    graph = graph.replace("[vout]", "[vtx0]")
    parts = [graph]
    cur = "vtx0"
    for k, item in enumerate(items):
        a, b = float(item[1] or 0), float(item[2] or 0)
        anim_in = item[3] if len(item) > 3 else "none"
        anim_out = item[4] if len(item) > 4 else "none"
        d = max(0.1, float(item[5])) if len(item) > 5 else 0.4
        lbl = f"tx{k}"
        chain = f"[{first_idx + k}:v]format=rgba,scale={W}:{H}"
        if anim_in and anim_in != "none":
            chain += f",fade=t=in:st={_f(a)}:d={_f(d)}:alpha=1"
        if anim_out == "fade" and b > a + d:
            chain += f",fade=t=out:st={_f(b - d)}:d={_f(d)}:alpha=1"
        parts.append(chain + f"[{lbl}]")
        nxt = "vout" if k == len(items) - 1 else f"vtx{k + 1}"
        en = ""
        if b > a:
            en = f":enable='between(t,{_f(a)},{_f(b)})'"
        elif a > 0:
            en = f":enable='gte(t,{_f(a)})'"
        ox, oy = "0", "0"
        prog = f"if(lt(t,{_f(a + d)}),pow(1-(t-{_f(a)})/{_f(d)},2),0)"
        if anim_in == "slide_up":
            oy = f"'{_f(H * 0.07)}*{prog}'"
        elif anim_in == "slide_down":
            oy = f"'-{_f(H * 0.07)}*{prog}'"
        elif anim_in == "slide_right":
            ox = f"'-{_f(W * 0.12)}*{prog}'"
        elif anim_in == "slide_left":
            ox = f"'{_f(W * 0.12)}*{prog}'"
        tail = ",format=yuv420p" if k == len(items) - 1 else ""
        parts.append(f"[{cur}][{lbl}]overlay=x={ox}:y={oy}:shortest=1{en}{tail}[{nxt}]")
        cur = nxt
    return ";".join(parts)


def _cap_ok(s: Settings) -> bool:
    return bool(s.cap_on and s.cap_stream and os.path.exists(s.cap_stream[0]))


def caption_input_args(s: Settings) -> list[str]:
    return ["-f", "concat", "-safe", "0", "-i", s.cap_stream[0]] if _cap_ok(s) else []


def caption_chain(s: Settings, graph: str, idx: int) -> str:
    """Overlay the pre-drawn caption band (an image sequence with timings) on top of everything."""
    if not _cap_ok(s):
        return graph
    graph = graph.replace("[vout]", "[vcp]")
    y = int(s.cap_stream[1])
    return graph + (f";[{idx}:v]format=rgba[capv];[vcp][capv]overlay=0:{y}:eof_action=pass:"
                    f"repeatlast=0,format=yuv420p[vout]")


def export_command(src: str, dst: str, s: Settings, info: MediaInfo,
                   use_gpu: bool) -> tuple[list[str], float]:
    pre, post, length = _trim_args(s, info)
    graph = build_graph(s, info)
    # -ss / -t as INPUT options of the clip (an overlay input may follow)
    cmd = [FFMPEG, "-y", "-hide_banner", "-nostats", *pre, *post, "-i", src]
    if uses_overlay(s):
        cmd += overlay_input_args(s)
    maps = ["-map", "[vout]"]
    aac = ["-c:a", "aac", "-b:a", f"{s.audio_kbps}k", "-ar", "48000"]
    if uses_music(s):
        mi = 1 + (1 if uses_overlay(s) else 0)
        cmd += music_input_args(s)
        graph += ";" + audio_graph(s, info, 0, "abase", dur=length)
        graph += ";" + music_mix(s, mi, "abase", "aout", length)
        maps += ["-map", "[aout]", *aac]
    elif _audio_wanted(s, info):
        graph += ";" + audio_graph(s, info, 0, "aout")
        maps += ["-map", "[aout]", *aac]
    if _texts(s):
        ti = 1 + (1 if uses_overlay(s) else 0) + (1 if uses_music(s) else 0)
        W, H = out_dims(s, info)
        graph = text_chain(s, graph, ti, W, H)
        cmd += text_input_args(s)
    if _cap_ok(s):
        graph = caption_chain(s, graph, cmd.count("-i"))
        cmd += caption_input_args(s)
    cmd += ["-filter_complex", graph, *maps]
    cmd += encoder_args(s.codec, int(s.quality), use_gpu)
    cmd += [*_video_tail_args(), "-progress", "pipe:1", dst]
    return cmd, length


def frame_command(src: str, dst_png: str, t: float, s: Settings | None,
                  info: MediaInfo, layout: str | None = None) -> list[str]:
    cmd = [FFMPEG, "-y", "-hide_banner", "-v", "error", "-ss", _f(max(0, t)), "-i", src]
    if s is not None:
        graph = build_graph(s, info, layout)
        if uses_overlay(s, layout):
            cmd += overlay_input_args(s)
        if _texts(s) and (layout or s.layout) == s.layout:
            ti = 1 + (1 if uses_overlay(s, layout) else 0)
            W, H = out_dims(s, info)
            graph = text_chain(s, graph, ti, W, H)
            cmd += text_input_args(s)
        cmd += ["-filter_complex", graph, "-map", "[vout]"]
    cmd += ["-frames:v", "1", "-update", "1", dst_png]
    return cmd


def live_clip_command(src: str, dst: str, t: float, dur: float, s: Settings,
                      info: MediaInfo, split: bool, use_gpu: bool) -> list[str]:
    """Short looping preview clip (with mixed audio). split=True -> half original / half enhanced."""
    short = min(info.width, info.height)
    k = min(1.0, 720 / short) if short else 1.0
    pi = MediaInfo(width=_even(info.width * k), height=_even(info.height * k),
                   fps=30, duration=info.duration, has_audio=False)
    pre = f"[0:v]fps=30,scale={pi.width}:{pi.height}:flags=bicubic,setsar=1[ps];"
    ls = Settings.from_dict(s.to_dict())
    ls.resolution, ls.fps = "source", "source"
    extra = []
    if split:
        graph = (pre + "[ps]split[os][es];" + build_graph(ls, pi, "landscape", src="es", out="enh") +
                 ";[os]crop=trunc(iw/4)*2:ih:0:0[lh];[enh]crop=trunc(iw/4)*2:ih:trunc(iw/4)*2:0[rh];"
                 "[lh][rh]hstack=inputs=2,drawbox=x=iw/2-2:y=0:w=4:h=ih:color=white@0.85:t=fill,"
                 "format=yuv420p[vout]")
    else:
        graph = pre + build_graph(ls, pi, src="ps")
        if uses_overlay(ls):
            extra = overlay_input_args(ls)
    maps = ["-map", "[vout]"]
    if uses_music(s):
        mi = 1 + (1 if extra else 0)
        extra = extra + music_input_args(s)
        graph += ";" + audio_graph(s, info, 0, "abase", dur=dur)
        graph += ";" + music_mix(s, mi, "abase", "aout", dur)
        maps += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    elif _audio_wanted(s, info):
        graph += ";" + audio_graph(s, info, 0, "aout")
        maps += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    if not split and _texts(ls):
        ti = 1 + extra.count("-i")
        W, H = out_dims(ls, pi)
        graph = text_chain(ls, graph, ti, W, H)
        extra = extra + text_input_args(ls)
    if not split and _cap_ok(ls):
        graph = caption_chain(ls, graph, 1 + extra.count("-i"))
        extra = extra + caption_input_args(ls)
    enc = (["-c:v", "h264_nvenc", "-preset", "p2", "-cq", "21", "-b:v", "0"] if use_gpu
           else ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "20"])
    return [FFMPEG, "-y", "-hide_banner", "-v", "error", "-ss", _f(max(0, t)), "-t", _f(dur),
            "-i", src, *extra, "-filter_complex", graph, *maps, *enc,
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst]


# --------------------------------------------------------------------------
# Montage: many cuts from many clips -> one video
# --------------------------------------------------------------------------
TRANSITIONS = ["none", "fade", "fadewhite", "zoomin", "slideleft", "circleopen"]


def out_dims(s: Settings, info: MediaInfo) -> tuple[int, int]:
    if s.layout != "landscape":
        return 1080, 1920
    w, h = info.width, info.height
    if s.resolution in ("1080", "1440", "2160"):
        t = int(s.resolution)
        if h > w:
            return t, _even(h * t / w)
        return _even(w * t / h), t
    return _even(w), _even(h)


def montage_command(segments: list[dict], s: Settings, dst: str,
                    use_gpu: bool) -> tuple[list[str], float]:
    """segments: [{"path", "info", "start", "end"}] in order."""
    n = len(segments)
    TW, TH = out_dims(s, segments[0]["info"])
    if s.fps in ("30", "60"):
        F = int(s.fps)
    else:
        F = int(round(min(60, max(sg["info"].fps for sg in segments)))) or 60
    ls = Settings.from_dict(s.to_dict())
    ls.fps = "source"
    cmd = [FFMPEG, "-y", "-hide_banner", "-nostats"]
    durs = []
    for sg in segments:
        d = max(0.2, float(sg["end"]) - float(sg["start"]))
        durs.append(d)
        cmd += ["-ss", _f(sg["start"]), "-t", _f(d), "-i", sg["path"]]
    ov = uses_overlay(ls)
    if ov:
        for _ in segments:
            cmd += overlay_input_args(ls)
    parts = []
    for i, sg in enumerate(segments):
        info = sg["info"]
        parts.append(build_graph(ls, info, src=f"{i}:v", out=f"g{i}", ov_label=f"{n + i}:v",
                                 prefix=f"s{i}_"))
        parts.append(f"[g{i}]scale={TW}:{TH}:force_original_aspect_ratio=decrease:flags=lanczos,"
                     f"pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={F},setpts=PTS-STARTPTS,"
                     f"trim=duration={_f(durs[i])},setpts=PTS-STARTPTS,format=yuv420p[v{i}]")
        parts.append(audio_graph(ls, info, i, f"a{i}", durs[i], prefix=f"s{i}_"))
    td = min(float(s.transition_dur), min(durs) / 2.5) if n > 1 else 0
    if n == 1:
        parts.append("[v0]null[vout];[a0]anull[amain]")
        total = durs[0]
    elif s.transition in TRANSITIONS[1:] and td >= 0.05:
        vprev, aprev, acc = "v0", "a0", durs[0]
        for i in range(1, n):
            off = acc - td
            vo, ao = ("vout", "amain") if i == n - 1 else (f"xv{i}", f"xa{i}")
            parts.append(f"[{vprev}][v{i}]xfade=transition={s.transition}:duration={_f(td)}:"
                         f"offset={_f(off)}[{vo}]")
            parts.append(f"[{aprev}][a{i}]acrossfade=d={_f(td)}[{ao}]")
            vprev, aprev, acc = vo, ao, acc + durs[i] - td
        total = acc
    else:
        ins = "".join(f"[v{i}][a{i}]" for i in range(n))
        parts.append(f"{ins}concat=n={n}:v=1:a=1[vout][amain]")
        total = sum(durs)
    if uses_music(s):
        mi = n * (2 if ov else 1)
        cmd += music_input_args(s)
        parts.append(music_mix(s, mi, "amain", "aout", total))
    else:
        parts.append("[amain]anull[aout]")
    graph = ";".join(parts)
    if _texts(s):
        ti = n * (2 if ov else 1) + (1 if uses_music(s) else 0)
        graph = text_chain(s, graph, ti, TW, TH)
        cmd += text_input_args(s)
    if _cap_ok(s):
        graph = caption_chain(s, graph, cmd.count("-i"))
        cmd += caption_input_args(s)
    parts = [graph]
    cmd += ["-filter_complex", ";".join(parts), "-map", "[vout]", "-map", "[aout]",
            "-c:a", "aac", "-b:a", f"{s.audio_kbps}k", "-ar", "48000"]
    cmd += encoder_args(s.codec, int(s.quality), use_gpu)
    cmd += [*_video_tail_args(), "-progress", "pipe:1", dst]
    return cmd, total


def montage_path(s: Settings, first_src: str) -> str:
    folder = Path(s.output_dir) if s.output_dir else Path(first_src).parent
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M")
    out = folder / f"VIBORY_Montage_{stamp}.mp4"
    i = 2
    while out.exists():
        out = folder / f"VIBORY_Montage_{stamp}_{i}.mp4"
        i += 1
    return str(out)


def run_frame(cmd: list[str]) -> tuple[bool, str]:
    r = run_quiet(cmd, cwd=str(LUT_DIR) if LUT_DIR.exists() else None, timeout=60)
    return r.returncode == 0, (r.stderr or "")[-1500:]


def output_path(src: str, s: Settings, ext: str = ".mp4") -> str:
    p = Path(src)
    folder = Path(s.output_dir) if s.output_dir else p.parent
    folder.mkdir(parents=True, exist_ok=True)
    tag = {"landscape": "Enhanced", "vertical_blur": "TikTok", "vertical_crop": "TikTok",
           "vertical_facecam": "TikTok_Cam", "vertical_stream": "TikTok_Stream",
           "vertical_game": "TikTok_Game"}.get(s.layout, "HQ")
    out = folder / f"{p.stem}_VIBORY_{tag}{ext}"
    i = 2
    while out.exists():
        out = folder / f"{p.stem}_VIBORY_{tag}_{i}{ext}"
        i += 1
    return str(out)


# --------------------------------------------------------------------------
# Built-in presets
# --------------------------------------------------------------------------
BUILTIN_PRESETS: dict[str, dict] = {
    "وورزون حاد (سينمائي)": dict(lut="WZ_Punch_TealOrange.cube", lut_strength=1.0,
                               contrast=1.04, saturation=1.0, vibrance=0.15,
                               denoise=1, sharpen=0.5),
    "زاهي ونظيف": dict(lut="WZ_Vivid_Clean.cube", lut_strength=1.0, contrast=1.0,
                      saturation=1.05, vibrance=0.2, denoise=1, sharpen=0.45),
    "بارد تكتيكي": dict(lut="WZ_Tactical_Cold.cube", lut_strength=1.0, contrast=1.05,
                       saturation=0.95, vibrance=0.0, denoise=1, sharpen=0.55),
    "ليلي نيون": dict(lut="WZ_Night_Neon.cube", lut_strength=1.0, contrast=1.02,
                     brightness=0.02, saturation=1.05, vibrance=0.25, denoise=2, sharpen=0.4),
    "واقعي سينمائي": dict(lut="WZ_Punch_TealOrange.cube", lut_strength=0.45, contrast=1.0,
                         saturation=0.98, vibrance=0.15, realism=0.7, denoise=1, sharpen=0.5),
    "طبيعي محسّن (بدون فلتر)": dict(lut="", lut_strength=0.0, contrast=1.06,
                                   saturation=1.08, vibrance=0.25, denoise=1, sharpen=0.5),
}
