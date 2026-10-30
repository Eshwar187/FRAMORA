"""
FRAMORA Backend & API Capability Integration Test Suite.
Verifies system hardware probing, capability contracts, and live FastAPI endpoints.
"""

import sys
import os
import unittest
import urllib.request
import urllib.error
import json

# Ensure backend module is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from capabilities import (
    get_system_capabilities,
    SystemCapabilities,
    STATUS_AVAILABLE,
    STATUS_UNAVAILABLE,
    STATUS_DEGRADED
)

BASE_URL = "http://127.0.0.1:8000"

def http_get(path: str) -> tuple[int, dict]:
    url = f"{BASE_URL}{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "FRAMORA-TestSuite/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            status_code = response.getcode()
            body = response.read().decode("utf-8")
            return status_code, json.loads(body)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"error": body}
        return e.code, parsed

def http_post(path: str, data: dict = None) -> tuple[int, dict]:
    url = f"{BASE_URL}{path}"
    payload = json.dumps(data or {}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "FRAMORA-TestSuite/1.0"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            status_code = response.getcode()
            body = response.read().decode("utf-8")
            return status_code, json.loads(body)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"error": body}
        return e.code, parsed


class TestCapabilitiesService(unittest.TestCase):
    def test_capabilities_structure(self):
        """Verifies get_system_capabilities returns a valid, typed Pydantic model."""
        caps = get_system_capabilities()
        self.assertIsInstance(caps, SystemCapabilities)
        self.assertIsInstance(caps.timestamp, float)
        self.assertTrue(len(caps.hostname) > 0)
        self.assertIn(caps.os_name, ["Windows", "Linux", "Darwin"])

    def test_cpu_memory_detection(self):
        """Verifies real CPU cores and system RAM are detected."""
        caps = get_system_capabilities()
        self.assertGreater(caps.cpu.logical_cores, 0)
        self.assertGreater(caps.cpu.physical_cores, 0)
        self.assertGreater(caps.memory.total_mb, 1024)
        self.assertGreater(caps.memory.available_mb, 0)
        self.assertIn(caps.cpu.status, [STATUS_AVAILABLE, STATUS_DEGRADED])

    def test_encoders_honesty(self):
        """Verifies encoder states are strictly honest (no fake AVAILABLE without binaries)."""
        caps = get_system_capabilities()
        if not caps.ffmpeg_available:
            self.assertEqual(caps.ffmpeg_status, STATUS_UNAVAILABLE)
            for enc_name, detail in caps.encoders.items():
                self.assertEqual(detail.status, STATUS_UNAVAILABLE, f"Encoder {enc_name} should be UNAVAILABLE without ffmpeg")
            self.assertEqual(caps.nvenc_hardware_acceleration, STATUS_UNAVAILABLE)

    def test_whisper_honesty(self):
        """Verifies whisper status is not faked."""
        caps = get_system_capabilities()
        if not caps.whisper.installed:
            self.assertEqual(caps.whisper.status, STATUS_UNAVAILABLE)
            self.assertEqual(len(caps.whisper.available_models), 0)


class TestLiveFastAPIEndpoints(unittest.TestCase):
    def test_get_capabilities_endpoint(self):
        """Tests GET /api/system/capabilities over HTTP."""
        status_code, data = http_get("/api/system/capabilities")
        self.assertEqual(status_code, 200)
        self.assertIn("active_encoding_method", data)
        self.assertIn("cpu", data)
        self.assertIn("memory", data)
        self.assertIn("encoders", data)

    def test_refresh_capabilities_endpoint(self):
        """Tests POST /api/system/capabilities/refresh over HTTP."""
        status_code, data = http_post("/api/system/capabilities/refresh")
        self.assertEqual(status_code, 200)
        self.assertIn("timestamp", data)

    def test_render_export_lifecycle(self):
        """Tests render export dispatch, status polling, and cancellation over HTTP."""
        payload = {
            "clip_id": "test_clip_qa",
            "clip_title": "QA_INTEGRATION_RENDER",
            "aspect_ratio": "9:16",
            "resolution": "1080x1920",
            "fps": 60,
            "bitrate": "14mbps",
            "format": "mp4",
            "burn_captions": True,
            "preserve_original_audio": True,
            "start_time": 0.0,
            "end_time": 10.0,
            "duration": 10.0
        }
        create_code, job = http_post("/api/render/export", payload)
        self.assertEqual(create_code, 200)
        job_id = job["job_id"]
        self.assertTrue(job_id.startswith("rnd-"))

        # Poll status
        poll_code, poll_data = http_get(f"/api/render/jobs/{job_id}")
        self.assertEqual(poll_code, 200)
        self.assertEqual(poll_data["job_id"], job_id)

        # Cancel job
        cancel_code, cancel_data = http_post(f"/api/render/jobs/{job_id}/cancel")
        self.assertEqual(cancel_code, 200)
        self.assertEqual(cancel_data["status"], "cancelled")

    def test_invalid_upload_rejected(self):
        """Tests that invalid upload requests without files are rejected."""
        status_code, data = http_post("/api/ingest/upload", {})
        self.assertIn(status_code, [400, 422])


if __name__ == "__main__":
    unittest.main()
