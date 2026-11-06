"""
Unit and integration tests for the Colab video-processing pipeline integrated into FRAMORA.
Tests:
1. ASS caption generator (karaoke tags, color hex conversions, timestamp formatting)
2. Highlight detection & heuristic scoring (speech velocity, hook bonus, sliding windows)
3. Transcription service & waveform generator
4. FFmpeg render engine (filter complex, path escaping, render packaging)
5. FastAPI route handlers & schema contracts
"""

import os
import sys
import unittest
from unittest.mock import patch
import tempfile
import shutil

# Ensure backend module is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ass_generator import (
    hex_to_ass_color,
    seconds_to_ass_timestamp,
    generate_ass_content,
    write_ass_file
)
from highlight_detector import (
    calculate_heuristic_score,
    generate_candidate_clips_from_segments
)
from transcription import (
    compute_waveform_from_words,
    load_colab_pipeline_transcript,
    transcribe_video
)
from render_engine import (
    escape_ffmpeg_path,
    build_filter_complex,
    execute_ffmpeg_render
)
from main import (
    read_system_capabilities,
    get_default_candidates,
    get_candidates_for_job,
    submit_render_export,
    get_render_job,
    RenderExportRequest,
    BackgroundTasks
)


class TestAssGenerator(unittest.TestCase):
    def test_hex_to_ass_color(self):
        # Acid lime #D4FF00 -> &H0000FFD4
        self.assertEqual(hex_to_ass_color("#D4FF00"), "&H0000FFD4")
        # Pure White #FFFFFF -> &H00FFFFFF
        self.assertEqual(hex_to_ass_color("#FFFFFF"), "&H00FFFFFF")
        # Black #000000 -> &H00000000
        self.assertEqual(hex_to_ass_color("#000000"), "&H00000000")
        # Empty fallback
        self.assertEqual(hex_to_ass_color("", "&H00FFFFFF"), "&H00FFFFFF")

    def test_seconds_to_ass_timestamp(self):
        self.assertEqual(seconds_to_ass_timestamp(0.0), "0:00:00.00")
        self.assertEqual(seconds_to_ass_timestamp(1.5), "0:00:01.50")
        self.assertEqual(seconds_to_ass_timestamp(65.25), "0:01:05.25")
        self.assertEqual(seconds_to_ass_timestamp(3661.1), "1:01:01.10")

    def test_generate_ass_content(self):
        tokens = [
            {"word": "If", "start": 0.0, "end": 0.20},
            {"word": "I", "start": 0.20, "end": 0.30},
            {"word": "only", "start": 0.30, "end": 0.54},
            {"word": "had", "start": 0.54, "end": 0.72},
            {"word": "three", "start": 0.72, "end": 1.02}
        ]
        content = generate_ass_content(tokens, {"fontFamily": "Arial", "fontSize": 68, "maxWordsPerGroup": 5})
        self.assertIn("[Script Info]", content)
        self.assertIn("Style: WordCaption", content)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:01.02", content)
        self.assertIn(r"{\kf20}", content)
        self.assertIn(r"{\kf10}", content)

    def test_write_ass_file(self):
        tokens = [{"word": "Test", "start": 0.0, "end": 0.5}]
        with tempfile.TemporaryDirectory(dir=os.path.dirname(__file__)) as tmpdir:
            out_file = os.path.join(tmpdir, "test.ass")
            written = write_ass_file(out_file, tokens)
            self.assertTrue(os.path.exists(written))
            with open(written, "r", encoding="utf-8") as f:
                data = f.read()
            self.assertIn("Dialogue:", data)
            self.assertIn("Test", data)


class TestHighlightDetector(unittest.TestCase):
    def test_calculate_heuristic_score(self):
        text = "Your whole life changes the minute you decide that there is nothing in your way."
        words = len(text.split())
        score, rationale = calculate_heuristic_score(text, duration=15.0, word_count=words)
        self.assertGreater(score, 10.0)
        self.assertIn("Acoustic velocity", rationale)
        # Verify hook opener bonus was applied for "your"
        self.assertIn("hook opener", rationale.lower())

    def test_question_hook_score(self):
        text = "Why do most people fail to achieve their dream life?"
        words = len(text.split())
        score, rationale = calculate_heuristic_score(text, duration=10.0, word_count=words)
        self.assertIn("question hook", rationale.lower())

    def test_generate_candidate_clips_from_segments(self):
        segments = [
            {"start": 0.0, "end": 5.0, "text": "If you want to achieve your goals in life,"},
            {"start": 5.0, "end": 10.0, "text": "you have to stop listening to excuses."},
            {"start": 10.0, "end": 16.0, "text": "Why do people let their habits destroy their future?"},
            {"start": 16.0, "end": 22.0, "text": "Change your environment starting today."}
        ]
        candidates = generate_candidate_clips_from_segments(segments, source_duration=22.0, min_clip_duration=10.0, max_clip_duration=20.0)
        self.assertGreater(len(candidates), 0)
        first = candidates[0]
        self.assertIn("id", first)
        self.assertIn("viralScore", first)
        self.assertIn("hookText", first)
        self.assertEqual(first["rankingMethod"], "sentence_window_velocity_heuristic")


class TestTranscriptionService(unittest.TestCase):
    def test_load_colab_pipeline_transcript(self):
        data = load_colab_pipeline_transcript()
        self.assertIn("segments", data)
        self.assertIn("text", data)
        self.assertGreater(len(data["segments"]), 0)

    def test_compute_waveform_from_words(self):
        words = [
            {"word": "Hello", "start": 0.0, "end": 0.5},
            {"word": "World", "start": 0.5, "end": 1.0}
        ]
        bars = compute_waveform_from_words(words, duration=2.0, num_bars=60)
        self.assertEqual(len(bars), 60)
        self.assertTrue(all(14 <= b <= 98 for b in bars))

    def test_transcribe_video_fallback(self):
        res = transcribe_video("non_existent_video.mp4", allow_reference_fallback=True)
        self.assertIn("engine", res)
        self.assertIn("segments", res)
        self.assertIn("waveform", res)
        self.assertGreater(len(res["segments"]), 0)
        self.assertEqual(len(res["waveform"]), 60)


class TestRenderEngine(unittest.TestCase):
    def test_escape_ffmpeg_path(self):
        p = r"C:\Users\eshwar\Desktop\video.ass"
        escaped = escape_ffmpeg_path(p)
        self.assertEqual(escaped, "C\\:/Users/eshwar/Desktop/video.ass")

    def test_build_filter_complex_vertical(self):
        filt = build_filter_complex("9:16", "1080x1920", None)
        self.assertIn("scale=1080:1920:force_original_aspect_ratio=increase", filt)
        self.assertIn("boxblur=25:5", filt)
        self.assertIn("overlay=(W-w)/2:(H-h)/2", filt)

    @patch("shutil.which", return_value=None)
    def test_execute_ffmpeg_render_container_fallback(self, mock_which):
        with tempfile.TemporaryDirectory(dir=os.path.dirname(__file__)) as tmpdir:
            out_mp4 = os.path.join(tmpdir, "render_test.mp4")
            success, msg = execute_ffmpeg_render(
                input_video="dummy.mp4",
                output_path=out_mp4,
                start_time=0.0,
                end_time=5.0,
                aspect_ratio="9:16"
            )
            self.assertTrue(success, msg)
            self.assertTrue(os.path.exists(out_mp4))

    def test_execute_ffmpeg_render_real_video(self):
        real_video = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "new_validation_video.mp4"))
        if not os.path.exists(real_video) or not shutil.which("ffmpeg"):
            self.skipTest("Real validation video or FFmpeg binary not available")
        with tempfile.TemporaryDirectory(dir=os.path.dirname(__file__)) as tmpdir:
            out_mp4 = os.path.join(tmpdir, "real_render_test.mp4")
            success, msg = execute_ffmpeg_render(
                input_video=real_video,
                output_path=out_mp4,
                start_time=0.0,
                end_time=1.0,
                aspect_ratio="9:16"
            )
            self.assertTrue(success, msg)
            self.assertTrue(os.path.exists(out_mp4))
            self.assertGreater(os.path.getsize(out_mp4), 1000)


class TestFastApiIntegration(unittest.TestCase):
    def test_capabilities_endpoint(self):
        data = read_system_capabilities()
        self.assertIsNotNone(data.cpu)
        self.assertIsNotNone(data.gpu)
        self.assertIsNotNone(data.whisper)
        self.assertIn(data.active_encoding_method, [
            "NVENC (Hardware GPU)",
            "CPU (libx264 Software)",
            "CPU (Generic FFmpeg)",
            "CLIENT / BROWSER PROXY"
        ])

    def test_highlights_candidates_endpoint(self):
        data = get_default_candidates()
        self.assertGreater(len(data.candidates), 0)
        c0 = data.candidates[0]
        self.assertIsNotNone(c0.viralScore)
        self.assertEqual(c0.rankingMethod, "sentence_window_velocity_heuristic")
        self.assertGreater(c0.duration, 0.0)

    def test_render_export_submission(self):
        bg_tasks = BackgroundTasks()
        req = RenderExportRequest(
            clip_id="hl-colab-01",
            clip_title="TEST_COLAB_VERTICAL",
            aspect_ratio="9:16",
            resolution="1080x1920",
            fps=60,
            format="mp4",
            burn_captions=True,
            start_time=4.1,
            end_time=20.08
        )
        res = submit_render_export(req, bg_tasks)
        self.assertTrue(res.job_id.startswith("rnd-"))
        self.assertEqual(res.aspect_ratio, "9:16")
        self.assertEqual(res.burn_captions, True)

        # Check job status retrieval
        status_res = get_render_job(res.job_id)
        self.assertEqual(status_res.job_id, res.job_id)
        self.assertIn(status_res.status, ["queued", "processing", "completed"])


if __name__ == "__main__":
    unittest.main()
