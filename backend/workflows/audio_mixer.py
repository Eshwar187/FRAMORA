"""
FRAMORA Intelligent Audio Mixer & Music Ducking Engine (Phase 2J.5).
Provides automated background music ducking during spoken dialogue,
speech/music volume balancing, configurable attack/release times,
fade-in/fade-out automation, and true-peak protection.
Integrates with timeline operations and non-destructive FFmpeg sidechain filters.
"""

import math
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field


class MusicDuckingConfig(BaseModel):
    """Configuration for speech-activated background music ducking."""
    ducking_enabled: bool = Field(default=True, description="Enable automatic music ducking during speech")
    ducking_depth_db: float = Field(default=-14.0, ge=-30.0, le=-3.0, description="Music attenuation depth during speech in dB")
    ducking_threshold_db: float = Field(default=-22.0, ge=-40.0, le=-10.0, description="Speech detection sensitivity threshold in dB")
    attack_ms: int = Field(default=120, ge=20, le=500, description="Time to lower music volume when speech starts (ms)")
    release_ms: int = Field(default=600, ge=100, le=2000, description="Time to restore music volume after speech stops (ms)")
    fade_in_sec: float = Field(default=1.2, ge=0.0, le=5.0, description="Music introduction fade-in time (seconds)")
    fade_out_sec: float = Field(default=1.8, ge=0.0, le=8.0, description="Music concluding fade-out time (seconds)")
    master_dialogue_gain_db: float = Field(default=0.0, ge=-12.0, le=6.0, description="Dialogue track master trim in dB")
    master_music_gain_db: float = Field(default=-8.0, ge=-30.0, le=0.0, description="Music track baseline volume trim in dB")
    peak_protection: bool = Field(default=True, description="Apply brickwall limiter to combined mix")


class AudioMixer:
    """
    Computes ducking envelopes, timeline volume keyframes, and FFmpeg filtergraphs
    for composite dialogue + music mixing.
    """

    def calculate_ducking_envelope(
        self,
        speech_intervals: List[Tuple[float, float]],
        total_duration: float,
        config: Optional[MusicDuckingConfig] = None
    ) -> List[Dict[str, Any]]:
        """
        Calculates time-indexed volume automation keyframes for the music track.
        Returns a list of keyframe nodes:
        [{"time_seconds": t, "gain_db": g, "volume_multiplier": v}]
        """
        cfg = config or MusicDuckingConfig()
        if not cfg.ducking_enabled or not speech_intervals:
            # Baseline constant music volume with intro fade-in and outro fade-out
            return [
                {"time_seconds": 0.0, "gain_db": -60.0, "volume_multiplier": 0.0},
                {"time_seconds": cfg.fade_in_sec, "gain_db": cfg.master_music_gain_db, "volume_multiplier": self._db_to_linear(cfg.master_music_gain_db)},
                {"time_seconds": max(cfg.fade_in_sec, total_duration - cfg.fade_out_sec), "gain_db": cfg.master_music_gain_db, "volume_multiplier": self._db_to_linear(cfg.master_music_gain_db)},
                {"time_seconds": total_duration, "gain_db": -60.0, "volume_multiplier": 0.0}
            ]

        keyframes: List[Dict[str, Any]] = []
        base_db = cfg.master_music_gain_db
        ducked_db = base_db + cfg.ducking_depth_db
        attack_sec = cfg.attack_ms / 1000.0
        release_sec = cfg.release_ms / 1000.0

        # Initial fade-in
        keyframes.append({"time_seconds": 0.0, "gain_db": -60.0, "volume_multiplier": 0.0})
        if cfg.fade_in_sec > 0:
            keyframes.append({"time_seconds": cfg.fade_in_sec, "gain_db": base_db, "volume_multiplier": self._db_to_linear(base_db)})

        # Merge close speech intervals (< release_sec apart) to avoid rapid pumping
        merged_intervals: List[Tuple[float, float]] = []
        for start, end in sorted(speech_intervals, key=lambda x: x[0]):
            if not merged_intervals:
                merged_intervals.append((start, end))
            else:
                last_start, last_end = merged_intervals[-1]
                if start <= last_end + release_sec:
                    merged_intervals[-1] = (last_start, max(last_end, end))
                else:
                    merged_intervals.append((start, end))

        # Generate ducking keyframes for each speech segment
        for start, end in merged_intervals:
            duck_start = max(0.0, start - 0.05)
            duck_full = duck_start + attack_sec
            restore_start = max(duck_full, end)
            restore_full = restore_start + release_sec

            # Ramp down
            keyframes.append({
                "time_seconds": round(duck_start, 3),
                "gain_db": base_db,
                "volume_multiplier": self._db_to_linear(base_db)
            })
            keyframes.append({
                "time_seconds": round(duck_full, 3),
                "gain_db": ducked_db,
                "volume_multiplier": self._db_to_linear(ducked_db)
            })
            # Hold at ducked level through speech
            keyframes.append({
                "time_seconds": round(restore_start, 3),
                "gain_db": ducked_db,
                "volume_multiplier": self._db_to_linear(ducked_db)
            })
            # Ramp back up to base music volume
            keyframes.append({
                "time_seconds": round(restore_full, 3),
                "gain_db": base_db,
                "volume_multiplier": self._db_to_linear(base_db)
            })

        # Outro fade-out
        outro_start = max(0.0, total_duration - cfg.fade_out_sec)
        keyframes.append({
            "time_seconds": round(outro_start, 3),
            "gain_db": base_db,
            "volume_multiplier": self._db_to_linear(base_db)
        })
        keyframes.append({
            "time_seconds": round(total_duration, 3),
            "gain_db": -60.0,
            "volume_multiplier": 0.0
        })

        # Sort and deduplicate by time
        keyframes.sort(key=lambda k: k["time_seconds"])
        deduped: List[Dict[str, Any]] = []
        for k in keyframes:
            if not deduped or abs(k["time_seconds"] - deduped[-1]["time_seconds"]) > 0.02:
                deduped.append(k)

        return deduped

    def build_ffmpeg_sidechain_filter(
        self,
        config: Optional[MusicDuckingConfig] = None,
        speech_input_label: str = "[0:a]",
        music_input_label: str = "[1:a]"
    ) -> str:
        """
        Builds FFmpeg sidechaincompress filter complex string to dynamically duck music under dialogue:
        [1:a]volume=...[music]; [0:a]volume=...[speech]; [music][speech]sidechaincompress=...[ducked]
        """
        cfg = config or MusicDuckingConfig()
        thresh = self._db_to_linear(cfg.ducking_threshold_db)
        ratio = max(2.0, abs(cfg.ducking_depth_db) / 3.0)

        music_vol = cfg.master_music_gain_db
        speech_vol = cfg.master_dialogue_gain_db

        parts = [
            f"{speech_input_label}volume={speech_vol:.1f}dB[speech_proc]",
            f"{music_input_label}volume={music_vol:.1f}dB,afade=t=in:ss=0:d={cfg.fade_in_sec}[music_proc]",
            f"[music_proc][speech_proc]sidechaincompress=threshold={thresh:.3f}:ratio={ratio:.1f}:attack={cfg.attack_ms}:release={cfg.release_ms}[music_ducked]",
            "[speech_proc][music_ducked]amix=inputs=2:duration=first:dropout_transition=2[mixed_audio]"
        ]

        if cfg.peak_protection:
            parts.append("[mixed_audio]alimiter=limit=-1.0dB:attack=5:release=50[aout]")
        else:
            parts.append("[mixed_audio]anull[aout]")

        return "; ".join(parts)

    @staticmethod
    def _db_to_linear(db: float) -> float:
        """Converts dB to linear amplitude factor."""
        if db <= -59.0:
            return 0.0
        return round(10.0 ** (db / 20.0), 4)


audio_mixer = AudioMixer()
