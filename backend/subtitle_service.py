"""
FRAMORA Subtitle Export, Validation & Render Verification Service.
Supports SRT, WebVTT, and ASS v4.00+ generation from edited captionSegments,
round-trip syntax/timestamp validation, and FFprobe output verification.
"""

import json
import os
import re
import shutil
import subprocess
from typing import Any, Dict, List, Optional, Tuple

try:
    from ass_generator import hex_to_ass_color, seconds_to_ass_timestamp
except ImportError:
    from .ass_generator import hex_to_ass_color, seconds_to_ass_timestamp


def seconds_to_srt_timestamp(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000))
    hours = total_ms // 3_600_000
    rem = total_ms % 3_600_000
    minutes = rem // 60_000
    rem %= 60_000
    secs = rem // 1000
    ms = rem % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def seconds_to_vtt_timestamp(seconds: float) -> str:
    return seconds_to_srt_timestamp(seconds).replace(",", ".")


def _escape_ass_text(text: str) -> str:
    # Escape braces that aren't ASS override tags and normalize newlines to \N
    escaped = text.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}")
    return escaped.replace("\r\n", "\n").replace("\r", "\n").replace("\n", r"\N")


def _escape_vtt_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def validate_caption_segments_payload(segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Validates and normalizes caption segments; raises ValueError on invalid timestamps."""
    normalized: List[Dict[str, Any]] = []
    for idx, seg in enumerate(segments):
        if not isinstance(seg, dict):
            raise ValueError(f"Caption segment at index {idx} must be an object.")
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", 0.0))
        text = str(seg.get("text", "")).strip()
        if start < 0:
            raise ValueError(f"Caption segment {idx + 1} has negative start time ({start}).")
        if end <= start:
            raise ValueError(f"Caption segment {idx + 1} end time ({end}) must be greater than start ({start}).")
        if not text:
            raise ValueError(f"Caption segment {idx + 1} has empty text.")

        words_clean: List[Dict[str, Any]] = []
        for w in seg.get("words") or []:
            if not isinstance(w, dict):
                continue
            w_text = str(w.get("word", "")).strip()
            if not w_text:
                continue
            w_st = float(w.get("start", start))
            w_en = float(w.get("end", max(w_st + 0.05, end)))
            if w_en <= w_st:
                w_en = w_st + 0.05
            words_clean.append({
                "word": w_text,
                "start": round(w_st, 3),
                "end": round(w_en, 3),
                "emphasis": bool(w.get("emphasis", False)),
            })

        item: Dict[str, Any] = {
            "id": str(seg.get("id") or f"cap-{idx + 1:03d}"),
            "start": round(start, 3),
            "end": round(end, 3),
            "text": text,
            "words": words_clean,
        }
        if seg.get("speaker"):
            item["speaker"] = str(seg["speaker"])
        normalized.append(item)

    normalized.sort(key=lambda s: (s["start"], s["end"]))
    for idx in range(1, len(normalized)):
        if normalized[idx]["start"] < normalized[idx - 1]["end"] - 0.001:
            raise ValueError(
                f"Caption segment '{normalized[idx]['id']}' ({normalized[idx]['start']}s) "
                f"overlaps previous segment '{normalized[idx - 1]['id']}' ({normalized[idx - 1]['end']}s)."
            )
    return normalized


def generate_srt_from_segments(segments: List[Dict[str, Any]], style_config: Optional[Dict[str, Any]] = None) -> str:
    style = style_config or {}
    uppercase = style.get("textTransform") == "uppercase"
    lines: List[str] = []
    for idx, seg in enumerate(segments, start=1):
        text = str(seg.get("text", "")).strip()
        if not text:
            continue
        if uppercase:
            text = text.upper()
        st = seconds_to_srt_timestamp(float(seg.get("start", 0.0)))
        en = seconds_to_srt_timestamp(float(seg.get("end", 0.0)))
        lines.append(str(idx))
        lines.append(f"{st} --> {en}")
        lines.append(text.replace("\r\n", "\n").replace("\r", "\n"))
        lines.append("")
    return "\n".join(lines).strip() + ("\n" if lines else "")


def generate_vtt_from_segments(segments: List[Dict[str, Any]], style_config: Optional[Dict[str, Any]] = None) -> str:
    style = style_config or {}
    uppercase = style.get("textTransform") == "uppercase"
    align = str(style.get("textAlign", "center"))
    pos_y = max(10, min(90, int(round(float(style.get("positionY", 78))))))
    color = str(style.get("color", "#FFFFFF"))
    bg_color = str(style.get("boxBackground", "rgba(0,0,0,0.65)"))

    lines: List[str] = [
        "WEBVTT",
        "",
        "STYLE",
        "::cue {",
        f"  color: {color};",
        f"  background-color: {bg_color};",
        "}",
        "",
    ]
    for idx, seg in enumerate(segments, start=1):
        text = str(seg.get("text", "")).strip()
        if not text:
            continue
        if uppercase:
            text = text.upper()
        st = seconds_to_vtt_timestamp(float(seg.get("start", 0.0)))
        en = seconds_to_vtt_timestamp(float(seg.get("end", 0.0)))
        lines.append(str(idx))
        lines.append(f"{st} --> {en} align:{align} line:{pos_y}%")
        lines.append(_escape_vtt_text(text).replace("\r\n", "\n").replace("\r", "\n"))
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def _compute_ass_alignment_and_margin(text_align: str, position_y: float, play_res_y: int) -> Tuple[int, int]:
    # ASS numpad alignment: 1-3 bottom, 4-6 middle, 7-9 top
    col = {"left": 1, "center": 2, "right": 3}.get(text_align, 2)
    if position_y <= 33:
        row_offset = 6  # top (7,8,9)
        margin_v = int(round((position_y / 100.0) * play_res_y))
    elif position_y <= 66:
        row_offset = 3  # middle (4,5,6)
        margin_v = int(round(abs(position_y - 50.0) / 100.0 * play_res_y))
    else:
        row_offset = 0  # bottom (1,2,3)
        margin_v = int(round(((100.0 - position_y) / 100.0) * play_res_y))
    return row_offset + col, max(24, margin_v)


def _parse_letter_spacing_px(val: Any) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val or "0").strip().lower()
    if s.endswith("em"):
        try:
            return round(float(s[:-2]) * 16.0, 2)
        except ValueError:
            return 0.0
    if s.endswith("px"):
        try:
            return float(s[:-2])
        except ValueError:
            return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def generate_ass_from_segments(
    segments: List[Dict[str, Any]],
    style_config: Optional[Dict[str, Any]] = None,
    script_title: str = "FRAMORA Caption Studio",
    play_res_x: int = 1080,
    play_res_y: int = 1920,
) -> str:
    style = style_config or {}
    font_name = str(style.get("fontFamily", "Arial"))
    if "," in font_name:
        font_name = font_name.split(",")[0].strip().strip("'\"")
    if not font_name:
        font_name = "Arial"

    raw_size = float(style.get("fontSize", 54))
    font_size = int(round(raw_size * 1.45)) if raw_size < 45 else int(round(raw_size))
    bold = -1 if int(style.get("fontWeight", 700)) >= 600 else 0
    uppercase = style.get("textTransform") == "uppercase"

    primary_color = hex_to_ass_color(str(style.get("color", "#FFFFFF")), "&H00FFFFFF")
    highlight_color = hex_to_ass_color(str(style.get("highlightColor", "#D4FF00")), "&H0000FFD4")
    outline_color = hex_to_ass_color(str(style.get("strokeColor", "#000000")), "&H00000000")

    box_bg = str(style.get("boxBackground") or "").strip()
    box_opacity = style.get("backgroundOpacity")
    has_box = bool(box_bg and box_bg.lower() not in ("none", "transparent"))
    border_style = 3 if has_box else 1
    if has_box:
        back_color = hex_to_ass_color(box_bg, "&H66000000")
        if box_opacity is not None and len(box_bg.lstrip("#")) == 6:
            alpha = max(0, min(255, 255 - int(round(float(box_opacity) * 255))))
            back_color = f"&H{alpha:02X}" + back_color[4:]
    else:
        back_color = hex_to_ass_color(str(style.get("shadowColor", "#000000")), "&H80000000")

    outline_width = float(style.get("strokeWidth", 3))
    shadow_depth = float(style.get("shadowDistance", 2)) if style.get("textShadow", True) else 0.0
    text_align = str(style.get("textAlign", "center"))
    position_y = float(style.get("positionY", 78))
    alignment, margin_v = _compute_ass_alignment_and_margin(text_align, position_y, play_res_y)
    spacing = _parse_letter_spacing_px(style.get("letterSpacing", 0))
    margin_lr = max(48, int(round(play_res_x * 0.06)))

    preset = str(style.get("animationPreset", "word-highlight"))
    use_karaoke = preset in ("word-highlight", "karaoke", "kinetic-word")

    lines = [
        "[Script Info]",
        f"Title: {script_title}",
        "ScriptType: v4.00+",
        f"PlayResX: {play_res_x}",
        f"PlayResY: {play_res_y}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{font_name},{font_size},{highlight_color if use_karaoke else primary_color},{primary_color},{outline_color},{back_color},{bold},0,0,0,100,100,{spacing},0,{border_style},{outline_width},{shadow_depth},{alignment},{margin_lr},{margin_lr},{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for seg in segments:
        text = str(seg.get("text", "")).strip()
        if not text:
            continue
        st = seconds_to_ass_timestamp(float(seg.get("start", 0.0)))
        en = seconds_to_ass_timestamp(float(seg.get("end", 0.0)))
        words = seg.get("words") or []
        if use_karaoke and words:
            parts: List[str] = []
            for i, w in enumerate(words):
                w_txt = str(w.get("word", "")).strip()
                if not w_txt:
                    continue
                if uppercase:
                    w_txt = w_txt.upper()
                dur_cs = max(5, int(round((float(w.get("end", 0.0)) - float(w.get("start", 0.0))) * 100)))
                prefix = " " if i > 0 else ""
                parts.append(f"{{\\kf{dur_cs}}}{prefix}{_escape_ass_text(w_txt)}")
            dialogue_body = "".join(parts) if parts else _escape_ass_text(text.upper() if uppercase else text)
        else:
            dialogue_body = _escape_ass_text(text.upper() if uppercase else text)
        lines.append(f"Dialogue: 0,{st},{en},Default,,0,0,0,,{dialogue_body}")

    return "\n".join(lines) + "\n"


def validate_subtitle_content(content: str, fmt: str) -> Dict[str, Any]:
    """Parses generated SRT, WebVTT, or ASS content and raises ValueError if malformed."""
    fmt = fmt.lower().strip()
    if not content or not content.strip():
        raise ValueError(f"Generated {fmt.upper()} subtitle file is empty.")

    if fmt == "srt":
        ts_re = re.compile(r"^(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})$")
        cues = [line for line in content.splitlines() if ts_re.match(line.strip())]
        if not cues:
            raise ValueError("SRT validation failed: no valid cue timestamp lines found.")
        return {"format": "srt", "cue_count": len(cues), "valid": True}

    if fmt == "vtt":
        lines = content.splitlines()
        if not lines or not lines[0].strip().startswith("WEBVTT"):
            raise ValueError("WebVTT validation failed: missing WEBVTT header.")
        ts_re = re.compile(r"^(\d{2}:\d{2}:\d{2}\.\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2}\.\d{3})")
        cues = [line for line in lines if ts_re.match(line.strip())]
        if not cues:
            raise ValueError("WebVTT validation failed: no valid cue timestamp lines found.")
        return {"format": "vtt", "cue_count": len(cues), "valid": True}

    if fmt == "ass":
        if "[Script Info]" not in content or "[V4+ Styles]" not in content or "[Events]" not in content:
            raise ValueError("ASS validation failed: missing required ASS sections.")
        dialogues = [line for line in content.splitlines() if line.startswith("Dialogue:")]
        if not dialogues:
            raise ValueError("ASS validation failed: no Dialogue events found.")
        return {"format": "ass", "cue_count": len(dialogues), "valid": True}

    raise ValueError(f"Unsupported subtitle format '{fmt}'. Expected srt, vtt, or ass.")


def validate_rendered_video_ffprobe(video_path: str, require_audio: bool = False) -> Dict[str, Any]:
    """Runs FFprobe on a rendered MP4 to verify video stream, duration, resolution, and optional audio."""
    if not os.path.exists(video_path) or os.path.getsize(video_path) == 0:
        raise RuntimeError("Rendered output file is missing or empty.")

    ffprobe_cmd = shutil.which("ffprobe")
    if not ffprobe_cmd:
        return {"validated": False, "reason": "ffprobe_unavailable", "size_bytes": os.path.getsize(video_path)}

    cmd = [
        ffprobe_cmd,
        "-v", "error",
        "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height",
        "-of", "json",
        video_path,
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
    if res.returncode != 0:
        raise RuntimeError(f"FFprobe validation failed: {res.stderr.strip()[:250]}")

    data = json.loads(res.stdout or "{}")
    streams = data.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float((data.get("format") or {}).get("duration") or 0.0)

    if not v_stream:
        raise RuntimeError("FFprobe validation failed: rendered file has no video stream.")
    if duration <= 0.1:
        raise RuntimeError(f"FFprobe validation failed: invalid duration {duration}s.")
    if require_audio and not a_stream:
        raise RuntimeError("FFprobe validation failed: rendered file lost its audio stream.")

    return {
        "validated": True,
        "duration_seconds": round(duration, 3),
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "video_codec": v_stream.get("codec_name"),
        "has_audio": a_stream is not None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "size_bytes": os.path.getsize(video_path),
    }
