"""
Generates a brand new, authentic test video with real synthetic spoken English speech.
Muxes audio speech with 1080p video test stream via FFmpeg.
"""

import os
import subprocess
import shutil

# 1. Ensure FFmpeg is on PATH
kdenlive_bin = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Kdenlive", "bin")
if os.path.exists(kdenlive_bin) and kdenlive_bin not in os.environ["PATH"]:
    os.environ["PATH"] = kdenlive_bin + os.pathsep + os.environ["PATH"]

ffmpeg_bin = shutil.which("ffmpeg")
print("Using FFmpeg at:", ffmpeg_bin)

# 2. Synthesize clean speech audio using Windows SAPI through PowerShell script
wav_path = os.path.abspath("new_validation_speech.wav")
ps_script = f"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Rate = 0
$s.SetOutputToWaveFile('{wav_path.replace(os.sep, "/")}')
$s.Speak('Welcome to Framora AI video validator. This is a brand new test recording created to verify our Whisper speech recognition and FFmpeg rendering pipeline. Why do most creators struggle with vertical shorts? Because editing manually takes too much time. Stop making excuses and start creating today.')
$s.Dispose()
"""

ps_path = os.path.abspath("synth.ps1")
with open(ps_path, "w", encoding="utf-8") as f:
    f.write(ps_script)

res = subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", ps_path], capture_output=True, text=True)
print("Speech synthesis output:", res.stdout, res.stderr)
if os.path.exists(ps_path):
    os.remove(ps_path)

if not os.path.exists(wav_path):
    raise RuntimeError("Failed to generate new_validation_speech.wav")

wav_size = os.path.getsize(wav_path)
print(f"Generated {wav_path} ({wav_size} bytes)")

# 3. Get audio duration using ffprobe or wave module
import wave
with wave.open(wav_path, "r") as w:
    frames = w.getnframes()
    rate = w.getframerate()
    duration = frames / float(rate)
print(f"Speech duration: {duration:.2f} seconds")

# 4. Generate high quality 1080p MP4 video with real audio track
mp4_path = os.path.abspath("new_validation_video.mp4")
cmd = [
    ffmpeg_bin, "-y",
    "-f", "lavfi",
    "-i", f"testsrc=duration={duration:.2f}:size=1920x1080:rate=30",
    "-i", wav_path,
    "-c:v", "libx264",
    "-preset", "ultrafast",
    "-pix_fmt", "yuv420p",
    "-c:a", "aac",
    "-b:a", "192k",
    "-shortest",
    mp4_path
]

print("Rendering video with FFmpeg...")
res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode != 0:
    print("FFmpeg error:", res.stderr)
    raise RuntimeError("FFmpeg video creation failed.")

print(f"Successfully generated new validation video: {mp4_path} ({os.path.getsize(mp4_path)} bytes)")
