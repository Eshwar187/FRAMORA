"""
FRAMORA Highlight Detector & Heuristic Ranker
Transforms transcription segments into ranked candidate clips for vertical short rendering.
Replicates the logic from the Colab video-processing pipeline with transparent heuristic scoring.
"""

from typing import List, Dict, Any, Optional
import re


HOOK_STARTERS = [
    "you", "your", "if", "why", "how", "stop", "never", "the secret", 
    "in order to", "once you", "what if", "imagine", "the truth", "nobody",
    "the biggest", "don't", "do not", "most people", "here is"
]


def clean_text(text: str) -> str:
    """Normalize whitespace and strip extraneous quotes."""
    return re.sub(r"\s+", " ", text).strip()


def calculate_heuristic_score(
    text: str,
    duration: float,
    word_count: int
) -> tuple[float, str]:
    """
    Computes honest acoustic velocity and narrative hook scores without claiming ML models.
    Returns (score, rationale).
    """
    if duration <= 0:
        return 0.0, "Invalid clip duration."
        
    # 1. Speech velocity (words per second)
    wps = word_count / duration
    velocity_score = wps * 5.0
    
    rationale_parts = [f"Acoustic velocity: {wps:.1f} words/sec"]
    hook_bonus = 0.0
    
    # 2. Opening hook detection
    lower_text = text.lower().strip()
    words = lower_text.split()
    first_few = " ".join(words[:4]) if len(words) >= 4 else lower_text
    
    matched_starter = None
    for starter in HOOK_STARTERS:
        if first_few.startswith(starter):
            matched_starter = starter
            break
            
    if matched_starter:
        hook_bonus += 5.0
        rationale_parts.append(f"High-energy hook opener ('{matched_starter}')")
        
    # 3. Question hook
    if "?" in text:
        hook_bonus += 4.5
        rationale_parts.append("Contains provocative question hook")
        
    # 4. Sentence completion bonus
    if text.endswith((".", "!", "?")):
        hook_bonus += 2.0
        rationale_parts.append("Clean sentence termination")
        
    # 5. Penalize excessive length or extreme brevity
    if duration < 10.0:
        penalty = (10.0 - duration) * 1.5
        hook_bonus -= penalty
    elif duration > 30.0:
        penalty = (duration - 30.0) * 0.8
        hook_bonus -= penalty
        
    total_score = max(5.0, round(velocity_score + hook_bonus, 2))
    rationale = "; ".join(rationale_parts) + f". Heuristic score: {total_score}."
    return total_score, rationale


def generate_candidate_clips_from_segments(
    segments: List[Dict[str, Any]],
    source_duration: float,
    min_clip_duration: float = 12.0,
    max_clip_duration: float = 28.0
) -> List[Dict[str, Any]]:
    """
    Applies sliding window over transcription segments to build natural sentence-aligned candidate clips.
    Groups segments until target duration is reached, then evaluates score.
    """
    if not segments:
        return []
        
    raw_candidates: List[Dict[str, Any]] = []
    
    n = len(segments)
    for i in range(n):
        seg_start = float(segments[i].get("start", 0.0))
        collected_text_parts = []
        collected_words = 0
        
        for j in range(i, n):
            seg_end = float(segments[j].get("end", seg_start))
            seg_text = clean_text(str(segments[j].get("text", "")))
            if seg_text:
                collected_text_parts.append(seg_text)
                collected_words += len(seg_text.split())
                
            cur_duration = round(seg_end - seg_start, 2)
            
            # If within acceptable window, add as candidate
            if min_clip_duration <= cur_duration <= max_clip_duration:
                full_text = " ".join(collected_text_parts)
                score, rationale = calculate_heuristic_score(full_text, cur_duration, collected_words)
                
                # Derive hook text (first sentence or first 12 words)
                sentences = re.split(r'(?<=[.!?]) +', full_text)
                hook_text = sentences[0] if sentences else " ".join(full_text.split()[:10])
                
                raw_candidates.append({
                    "start": round(seg_start, 2),
                    "end": round(seg_end, 2),
                    "duration": cur_duration,
                    "text": full_text,
                    "score": score,
                    "rationale": rationale,
                    "word_count": collected_words,
                    "hookText": hook_text
                })
                
            if cur_duration > max_clip_duration:
                break
                
    if not raw_candidates:
        # Fallback: create single candidate from available segments
        full_text = " ".join([clean_text(s.get("text", "")) for s in segments if s.get("text")])
        dur = round(min(source_duration, 20.0), 2)
        score, rationale = calculate_heuristic_score(full_text, dur, len(full_text.split()))
        raw_candidates.append({
            "start": 0.0,
            "end": dur,
            "duration": dur,
            "text": full_text,
            "score": score,
            "rationale": rationale,
            "word_count": len(full_text.split()),
            "hookText": full_text[:80]
        })
        
    # Sort candidates by score descending
    raw_candidates.sort(key=lambda c: c["score"], reverse=True)
    
    # Assign unique IDs and titles
    candidates: List[Dict[str, Any]] = []
    for idx, c in enumerate(raw_candidates[:12]):
        clip_id = f"hl-colab-{idx+1:02d}"
        
        # Derive catchy title from hook
        hook_words = c["hookText"].replace(",", "").replace(".", "").split()
        title_core = " ".join(hook_words[:4]).title() if hook_words else f"Highlight Segment {idx+1}"
        title = f"{title_core}"
        
        candidates.append({
            "id": clip_id,
            "title": title,
            "start": c["start"],
            "end": c["end"],
            "originalStart": c["start"],
            "originalEnd": c["end"],
            "duration": c["duration"],
            "viralScore": c["score"],
            "rankingMethod": "sentence_window_velocity_heuristic",
            "rankingRationale": c["rationale"],
            "transcriptExcerpt": c["text"],
            "originalTranscript": c["text"],
            "hookText": c["hookText"],
            "thumbnailUrl": None,
            "isSelected": idx == 0,
            "isAdjusted": False,
            "overlapWithIds": []
        })
        
    # Compute overlaps
    for i, a in enumerate(candidates):
        for j, b in enumerate(candidates):
            if i != j:
                overlap_start = max(a["start"], b["start"])
                overlap_end = min(a["end"], b["end"])
                if (overlap_end - overlap_start) > 2.0:
                    a["overlapWithIds"].append(b["id"])
                    
    return candidates
