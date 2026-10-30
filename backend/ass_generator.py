r"""
FRAMORA ASS Subtitle Generator
Generates Advanced SubStation Alpha (.ass) subtitle files with word-level karaoke timing ({\kf<centiseconds>}).
Replicates and extends the Google Colab video-processing pipeline.
"""

import os
from typing import List, Optional, Dict, Any


def hex_to_ass_color(hex_str: str, default: str = "&H00FFFFFF") -> str:
    """
    Converts CSS hex color (#RRGGBB or #RRGGBBAA) to ASS color (&HAABBGGRR).
    ASS colors are in BGR order with alpha first (00 = opaque, FF = fully transparent).
    """
    if not hex_str or not isinstance(hex_str, str):
        return default
    
    clean = hex_str.strip().lstrip("#")
    
    if len(clean) == 6:
        r, g, b = clean[0:2], clean[2:4], clean[4:6]
        return f"&H00{b}{g}{r}".upper()
    elif len(clean) == 8:
        r, g, b, a = clean[0:2], clean[2:4], clean[4:6], clean[6:8]
        # In CSS, FF is opaque, 00 is transparent. In ASS, 00 is opaque, FF is transparent.
        try:
            css_alpha = int(a, 16)
            ass_alpha = 255 - css_alpha
            return f"&H{ass_alpha:02X}{b}{g}{r}".upper()
        except ValueError:
            return f"&H00{b}{g}{r}".upper()
    elif len(clean) == 3:
        r = clean[0] * 2
        g = clean[1] * 2
        b = clean[2] * 2
        return f"&H00{b}{g}{r}".upper()
    
    return default


def seconds_to_ass_timestamp(seconds: float) -> str:
    """
    Formats seconds float to ASS timestamp format: H:MM:SS.cs
    Example: 63.456 -> 0:01:03.46
    """
    if seconds < 0:
        seconds = 0.0
    
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    centiseconds = int(round((secs - int(secs)) * 100))
    int_secs = int(secs)
    
    if centiseconds >= 100:
        int_secs += 1
        centiseconds = 0
        if int_secs >= 60:
            minutes += 1
            int_secs = 0
            if minutes >= 60:
                hours += 1
                minutes = 0
                
    return f"{hours}:{minutes:02d}:{int_secs:02d}.{centiseconds:02d}"


def generate_ass_content(
    word_tokens: List[Dict[str, Any]],
    style_config: Optional[Dict[str, Any]] = None,
    script_title: str = "FRAMORA Animated Word Captions",
    play_res_x: int = 1080,
    play_res_y: int = 1920
) -> str:
    r"""
    Builds the full ASS v4.00+ string from word tokens with karaoke fill ({\kf<cs>}).
    
    Each word token should have:
    - 'word': str
    - 'start': float (seconds)
    - 'end': float (seconds)
    """
    style = style_config or {}
    
    font_name = style.get("fontFamily", "Arial")
    # Clean up CSS font fallbacks if passed like "'Barlow Condensed', sans-serif"
    if "," in font_name:
        font_name = font_name.split(",")[0].strip().strip("'\"")
    if not font_name:
        font_name = "Arial"
        
    font_size = style.get("fontSize", 68)
    # Scale font size appropriately if mobile/smaller preview sizes were passed
    if font_size < 40:
        font_size = int(font_size * 1.6)
        
    primary_color = hex_to_ass_color(style.get("color", "#FFFFFF"), "&H00FFFFFF")
    # Active karaoke fill color (e.g. FRAMORA acid lime #D4FF00 -> &H0000FFD4)
    highlight_color = hex_to_ass_color(style.get("highlightColor", "#D4FF00"), "&H0000FFD4")
    outline_color = hex_to_ass_color(style.get("strokeColor", "#000000"), "&H00000000")
    back_color = hex_to_ass_color(style.get("shadowColor", "#000000"), "&H80000000")
    
    bold = -1 if style.get("fontWeight", 800) >= 600 else 0
    outline_width = style.get("strokeWidth", 4)
    shadow_depth = style.get("shadowDistance", 2)
    margin_v = style.get("marginV", 250)
    
    # 1. Header and Script Info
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
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: WordCaption,{font_name},{font_size},{highlight_color},{primary_color},{outline_color},{back_color},{bold},0,1,{outline_width},{shadow_depth},2,70,70,{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    ]
    
    if not word_tokens:
        return "\n".join(lines) + "\n"
    
    # 2. Group words into natural caption lines (3-5 words per line)
    max_words_per_line = style.get("maxWordsPerGroup", 4)
    if max_words_per_line < 1:
        max_words_per_line = 4
        
    line_groups: List[List[Dict[str, Any]]] = []
    current_group: List[Dict[str, Any]] = []
    
    for token in word_tokens:
        word = str(token.get("word", "")).strip()
        if not word:
            continue
            
        start = float(token.get("start", 0.0))
        end = float(token.get("end", start + 0.1))
        
        # Split on significant pauses (>0.7s) or sentence-ending punctuation
        pause_split = False
        if current_group:
            prev_end = float(current_group[-1].get("end", 0.0))
            if start - prev_end > 0.7:
                pause_split = True
                
        if len(current_group) >= max_words_per_line or pause_split or (current_group and current_group[-1]["word"].endswith((".", "!", "?"))):
            if current_group:
                line_groups.append(current_group)
                current_group = []
                
        current_group.append({
            "word": word,
            "start": start,
            "end": end
        })
        
    if current_group:
        line_groups.append(current_group)
        
    # 3. Format each group as an ASS Dialogue line with {\kf<cs>} tags
    for group in line_groups:
        if not group:
            continue
            
        line_start = group[0]["start"]
        line_end = group[-1]["end"]
        if line_end <= line_start:
            line_end = line_start + 0.5
            
        start_str = seconds_to_ass_timestamp(line_start)
        end_str = seconds_to_ass_timestamp(line_end)
        
        dialogue_text_parts = []
        for i, item in enumerate(group):
            w = item["word"]
            dur_sec = max(0.05, item["end"] - item["start"])
            dur_cs = int(round(dur_sec * 100))
            
            # Prefix space if not first word
            prefix = " " if i > 0 else " "
            dialogue_text_parts.append(f"{{\\kf{dur_cs}}}{prefix}{w}")
            
        text_content = "".join(dialogue_text_parts)
        lines.append(f"Dialogue: 0,{start_str},{end_str},WordCaption,,0,0,0,,{text_content}")
        
    return "\n".join(lines) + "\n"


def write_ass_file(
    output_path: str,
    word_tokens: List[Dict[str, Any]],
    style_config: Optional[Dict[str, Any]] = None,
    script_title: str = "FRAMORA Animated Word Captions"
) -> str:
    """
    Generates ASS content and writes to file with UTF-8 encoding.
    Returns the absolute path to the generated file.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    content = generate_ass_content(word_tokens, style_config, script_title=script_title)
    
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    return os.path.abspath(output_path)
