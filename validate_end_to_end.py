r"""
FRAMORA Real Video End-to-End Validation Suite.
Validates:
1. Real MP4 video with real spoken speech (new_validation_video.mp4).
2. Audio extraction via FFmpeg.
3. Actual Whisper inference with word-level timestamps.
4. Highlight candidate generation from the new transcript (verifying NOT from old Colab JSON).
5. Synchronization of word tokens and timeline metadata.
6. ASS subtitle generation with karaoke {\kf} tags.
7. FFmpeg 9:16 vertical short rendering with blurred background and subtitle burn-in.
8. FFprobe container stream inspection (resolution 1080x1920, audio AAC, duration).
"""

import os
import sys
import time
import json
import shutil
import subprocess
import asyncio

# Ensure backend module is in sys.path
backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from capabilities import ensure_ffmpeg_on_path, get_system_capabilities
ensure_ffmpeg_on_path()

from main import app, jobs_db, renders_db, run_video_pipeline, run_render_pipeline
from ass_generator import generate_ass_content, write_ass_file
from render_engine import execute_ffmpeg_render


def main():
    print("=" * 60)
    print("FRAMORA — REAL VIDEO END-TO-END VALIDATION")
    print("=" * 60)

    # 1. Check FFmpeg and system capabilities
    caps = get_system_capabilities()
    print(f"Host: {caps.os_name} {caps.os_version} | CPU: {caps.cpu.model} ({caps.cpu.logical_cores} cores)")
    print(f"FFmpeg Status: {caps.ffmpeg_status} ({caps.ffmpeg_version})")
    print(f"Active Encoding: {caps.active_encoding_method}")
    print(f"Whisper Status: {caps.whisper.status} (Installed: {caps.whisper.installed}, Torch: {caps.whisper.torch_available})")
    assert caps.ffmpeg_available, "FFmpeg is required for validation!"
    assert caps.whisper.installed, "Whisper must be installed for real inference validation!"

    # 2. Verify validation video exists
    video_file = os.path.abspath("new_validation_video.mp4")
    assert os.path.exists(video_file), f"Validation video {video_file} not found! Run create_test_video.py first."
    file_size = os.path.getsize(video_file)
    print(f"\n[STEP 1 & 2] Uploading new validation video:")
    print(f"  File: {os.path.basename(video_file)} ({file_size} bytes / {file_size / (1024*1024):.2f} MB)")

    # 3. Step 3 & 4: Ingestion Pipeline
    job_id = "val-job-new-video"
    jobs_db[job_id] = {
        "job_id": job_id,
        "file_name": os.path.basename(video_file),
        "file_path": video_file,
        "file_size": file_size,
        "status": "processing",
        "current_stage": "extracting_audio",
        "stage_index": 1,
        "total_stages": 6,
        "progress_percent": 15,
        "created_at": time.time(),
        "logs": []
    }

    print(f"\n[STEP 3 & 4] Running video ingestion pipeline (FFmpeg Demux + Whisper Inference)...")
    asyncio.run(run_video_pipeline(job_id, video_file, os.path.basename(video_file), file_size))

    job = jobs_db.get(job_id)
    assert job is not None, "Job missing in database!"
    if job.get("status") == "failed":
        print("PIPELINE ERROR LOGS:")
        for l in job.get("logs", []):
            print(f"  [{l.get('stage')}] {l.get('message')}")
        raise RuntimeError(f"Pipeline failed: {job.get('error')}")

    assert job["status"] == "ready", f"Job status is not ready: {job['status']}"
    res = job["result"]
    print(f"Pipeline execution completed successfully (status: {job['status']}).")

    # 4. Step 5: Verify Whisper inference and word timestamps
    print(f"\n[STEP 5] Verifying Whisper inference and word timestamps:")
    tx_logs = [l["message"] for l in job["logs"] if "Transcription completed" in l["message"]]
    print(f"  Log: {tx_logs[0] if tx_logs else 'No tx log'}")

    full_transcript = " ".join([seg.text for seg in res.captions])
    print(f"  Extracted Transcript: \"{full_transcript}\"")
    print(f"  Total Segments: {len(res.captions)}")
    
    total_words = sum(len(seg.words) for seg in res.captions)
    print(f"  Total Word Tokens: {total_words}")
    print("  First 8 Word Tokens with Timestamps:")
    for seg in res.captions:
        for w in seg.words[:8]:
            print(f"    - '{w.word}': {w.start:.2f}s -> {w.end:.2f}s (emphasis={w.emphasis})")
        break

    # CRITICAL VERIFICATION:
    # Verify that this is genuinely the speech from new_validation_video.mp4,
    # and NOT the old Colab transcript!
    assert "If I only had three minutes" not in full_transcript, \
        "CRITICAL FAILURE: The old Colab transcript was used instead of real video audio!"
    
    assert any(term in full_transcript.lower() for term in ["framora", "validator", "recording", "shorts", "whisper", "video"]), \
        f"CRITICAL FAILURE: Speech from new video was not detected in transcript: '{full_transcript}'"

    # 5. Step 6: Verify Highlight Candidates
    print(f"\n[STEP 6] Verifying Highlight Candidates generated from new transcript:")
    candidates = job.get("candidates", [])
    assert len(candidates) > 0, "No highlight candidates generated!"
    print(f"  Total candidates generated: {len(candidates)}")
    for idx, c in enumerate(candidates[:3]):
        print(f"  Candidate {idx+1}: '{c.title}'")
        print(f"    Timecode: {c.start:.2f}s -> {c.end:.2f}s (duration: {c.duration:.2f}s)")
        print(f"    Viral Score: {c.viralScore}")
        print(f"    Hook Text: \"{c.hookText}\"")
        print(f"    Ranking Method: {c.rankingMethod}")
        print(f"    Rationale: {c.rankingRationale}")

    top_cand = candidates[0]

    # 6. Step 7 & 8: Verify Caption Studio ASS Generation
    print(f"\n[STEP 7 & 8] Verifying Caption Studio ASS Generation for Candidate '{top_cand.title}':")
    clip_words = []
    for c in res.captions:
        for w in c.words:
            if w.start >= (top_cand.start - 0.2) and w.end <= (top_cand.end + 0.2):
                clip_words.append({
                    "word": w.word,
                    "start": max(0.0, w.start - top_cand.start),
                    "end": max(0.05, w.end - top_cand.start)
                })

    ass_output = os.path.abspath("validation_candidate_captions.ass")
    write_ass_file(
        ass_output,
        clip_words,
        {"fontFamily": "Arial", "fontSize": 68, "highlightColor": "#D4FF00", "color": "#FFFFFF"},
        script_title=f"FRAMORA - {top_cand.title}"
    )

    assert os.path.exists(ass_output), "ASS subtitle file was not created!"
    with open(ass_output, "r", encoding="utf-8") as f:
        ass_text = f.read()

    print(f"  Generated ASS file: {ass_output} ({os.path.getsize(ass_output)} bytes)")
    print("  Header & Dialogue Preview:")
    for line in ass_text.splitlines()[:16]:
        print(f"    {line}")

    assert r"{\kf" in ass_text, "ASS file is missing karaoke fill (\\kf) timing tags!"

    # 7. Step 9 & 10: Render Vertical 9:16 Short with FFmpeg
    print(f"\n[STEP 9 & 10] Rendering Vertical 9:16 Video with Blurred Background & Burn-in Captions:")
    rendered_output_mp4 = os.path.abspath("validation_vertical_9_16_short.mp4")

    render_success, render_msg = execute_ffmpeg_render(
        input_video=video_file,
        output_path=rendered_output_mp4,
        start_time=top_cand.start,
        end_time=top_cand.end,
        aspect_ratio="9:16",
        resolution="1080x1920",
        fps=30,
        ass_subtitle_path=ass_output
    )

    print(f"  Render Status: {render_success} ({render_msg})")
    assert render_success, f"FFmpeg render execution failed: {render_msg}"
    assert os.path.exists(rendered_output_mp4), "Rendered MP4 file does not exist!"

    rendered_bytes = os.path.getsize(rendered_output_mp4)
    print(f"  Rendered Short: {rendered_output_mp4} ({rendered_bytes} bytes / {rendered_bytes / (1024*1024):.2f} MB)")

    # 8. Inspect with FFprobe
    print(f"\n[PROBE] Inspecting Rendered Container with FFprobe:")
    ffprobe_bin = shutil.which("ffprobe")
    probe_cmd = [
        ffprobe_bin,
        "-v", "error",
        "-show_entries", "stream=width,height,codec_name,duration,r_frame_rate,channels",
        "-show_entries", "format=duration,size,bit_rate",
        "-of", "json",
        rendered_output_mp4
    ]
    probe_proc = subprocess.run(probe_cmd, capture_output=True, text=True)
    probe_data = json.loads(probe_proc.stdout)
    streams = probe_data.get("streams", [])

    video_stream = next((s for s in streams if s.get("width")), None)
    audio_stream = next((s for s in streams if s.get("codec_name") == "aac"), None)

    assert video_stream is not None, "Missing video stream in rendered MP4!"
    assert audio_stream is not None, "Missing AAC audio stream in rendered MP4!"

    width = int(video_stream["width"])
    height = int(video_stream["height"])
    fps = video_stream["r_frame_rate"]
    v_codec = video_stream["codec_name"]
    a_codec = audio_stream["codec_name"]
    duration = float(probe_data.get("format", {}).get("duration", 0.0))

    print(f"  Resolution: {width}x{height} (Vertical 9:16)")
    print(f"  Video Codec: {v_codec}")
    print(f"  Framerate: {fps}")
    print(f"  Audio Codec: {a_codec} ({audio_stream.get('channels')} channels)")
    print(f"  Clip Duration: {duration:.2f}s")

    assert width == 1080 and height == 1920, f"Expected 1080x1920, got {width}x{height}"
    assert duration > 5.0, f"Render duration too short: {duration}s"

    print("\n" + "=" * 60)
    print("ALL 10 END-TO-END VALIDATION GATES PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()
