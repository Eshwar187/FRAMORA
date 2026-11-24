"""
FRAMORA Intelligent Editing Workflows REST API (Phase 2F).
Endpoints for automatic Shorts generation, silence removal, hook optimization,
B-roll cutaway suggestion, and timeline FFmpeg exporting.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select

try:
    from db.session import get_session, transactional_session
    from db.models import RenderJob, MediaAsset, TranscriptWord, Project
    from db.repository import TimelineRepository
    from .schemas import (
        HighlightCriteria, HighlightCandidate, ShortsGenerationRequest,
        ShortsGenerationResponse, MaterializeShortRequest, MaterializeShortResponse,
        SilenceDetectionRequest, SilenceDetectionResponse,
        HookEvaluationRequest, HookEvaluationResponse,
        BRollSuggestionRequest, BRollSuggestionResponse, ApplyBRollRequest,
        BRollCoverageAnalysisRequest, BRollCoverageReport,
        BatchApplyBRollRequest, BatchApplyBRollResponse, BRollOperationRequest,
        WorkflowExportRequest, WorkflowExportResponse,
        AudioDiagnosisRequest, AudioDiagnosisResponse,
        DialogueEnhanceRequest, DialogueEnhanceResponse,
        MusicDuckingRequest, MusicDuckingResponse,
        CaptionRefineAndValidateRequest, CaptionRefineAndValidateResponse,
        CaptionAutoFixRequest, CaptionAutoFixResponse,
        ExportQAAuditRequest, ExportQAAuditResponse
    )
    from .highlight_engine import highlight_engine
    from .shorts_generator import shorts_generator
    from .silence_remover import silence_remover
    from .hook_optimizer import hook_optimizer
    from .broll_suggester import broll_suggester
    from .render_service import render_service
    from .audio_enhancer import dialogue_enhancer, DialogueEnhancementConfig
    from .audio_mixer import audio_mixer, MusicDuckingConfig
    from .caption_engine import caption_engine
    from .export_qa import export_qa_analyzer
    from intelligence.audio_quality import audio_quality_analyzer
except ImportError:
    from ..db.session import get_session, transactional_session
    from ..db.models import RenderJob, MediaAsset, TranscriptWord, Project
    from ..db.repository import TimelineRepository
    from .schemas import (
        HighlightCriteria, HighlightCandidate, ShortsGenerationRequest,
        ShortsGenerationResponse, MaterializeShortRequest, MaterializeShortResponse,
        SilenceDetectionRequest, SilenceDetectionResponse,
        HookEvaluationRequest, HookEvaluationResponse,
        BRollSuggestionRequest, BRollSuggestionResponse, ApplyBRollRequest,
        BRollCoverageAnalysisRequest, BRollCoverageReport,
        BatchApplyBRollRequest, BatchApplyBRollResponse, BRollOperationRequest,
        WorkflowExportRequest, WorkflowExportResponse,
        AudioDiagnosisRequest, AudioDiagnosisResponse,
        DialogueEnhanceRequest, DialogueEnhanceResponse,
        MusicDuckingRequest, MusicDuckingResponse,
        CaptionRefineAndValidateRequest, CaptionRefineAndValidateResponse,
        CaptionAutoFixRequest, CaptionAutoFixResponse,
        ExportQAAuditRequest, ExportQAAuditResponse
    )
    from .highlight_engine import highlight_engine
    from .shorts_generator import shorts_generator
    from .silence_remover import silence_remover
    from .hook_optimizer import hook_optimizer
    from .broll_suggester import broll_suggester
    from .render_service import render_service
    from .audio_enhancer import dialogue_enhancer, DialogueEnhancementConfig
    from .audio_mixer import audio_mixer, MusicDuckingConfig
    from .caption_engine import caption_engine
    from .export_qa import export_qa_analyzer
    from ..intelligence.audio_quality import audio_quality_analyzer


router = APIRouter(
    prefix="/api/v2/projects/{project_id}/workflows",
    tags=["Phase 2F: Intelligent Editing Workflows"]
)


@router.post("/shorts/generate", response_model=ShortsGenerationResponse)
def generate_shorts(
    project_id: str,
    request: ShortsGenerationRequest,
    session: Session = Depends(get_session)
):
    """
    Discovers multi-factor highlight candidates and crafts 3 distinct,
    editable Short timeline plans (9:16 vertical, 1:1 square, or 16:9 landscape).
    """
    try:
        return shorts_generator.generate_shorts(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/shorts/materialize", response_model=MaterializeShortResponse)
def materialize_short_sequence(
    project_id: str,
    request: MaterializeShortRequest,
    session: Session = Depends(get_session)
):
    """
    Atomically saves an approved Short as an independent, editable Project or Sequence in PostgreSQL.
    Leaves the original long-form project completely immutable.
    """
    with transactional_session() as s:
        # Fetch highlight from shorts generation run
        res = shorts_generator.generate_shorts(
            s, project_id, ShortsGenerationRequest(aspect_ratio=request.aspect_ratio)
        )
        cand = next((s.candidate for s in res.shorts if s.candidate.candidate_id == request.candidate_id), None)
        if not cand and res.shorts:
            cand = res.shorts[0].candidate
        if not cand:
            raise HTTPException(status_code=404, detail="Candidate highlight not found")

        return shorts_generator.materialize_short_sequence(
            session=s,
            project_id=project_id,
            candidate=cand,
            sequence_name=request.sequence_name,
            aspect_ratio=request.aspect_ratio,
            include_captions=request.include_captions,
            caption_style=request.caption_style,
            create_as_new_project=request.create_as_new_project,
            adjusted_start_seconds=request.adjusted_start_seconds,
            adjusted_end_seconds=request.adjusted_end_seconds,
            custom_hook_title=request.custom_hook_title
        )


@router.post("/silence/detect", response_model=SilenceDetectionResponse)
def detect_silence(
    project_id: str,
    request: SilenceDetectionRequest,
    session: Session = Depends(get_session)
):
    """
    Detects dead air and conversational pauses. Returns list of safe cut intervals
    and an editable non-destructive ripple-trim EditPlan.
    """
    try:
        return silence_remover.detect_silence(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/hooks/evaluate", response_model=HookEvaluationResponse)
def evaluate_hooks(
    project_id: str,
    request: HookEvaluationRequest,
    session: Session = Depends(get_session)
):
    """
    Evaluates opening dialogue against retention metrics and synthesizes
    3 alternative hook timeline structures (Cold Open, Question Lead, Direct Problem).
    """
    try:
        return hook_optimizer.evaluate_hooks(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/suggest", response_model=BRollSuggestionResponse)
def suggest_broll(
    project_id: str,
    request: BRollSuggestionRequest,
    session: Session = Depends(get_session)
):
    """
    Matches project footage visual scenes with spoken transcript phrases
    to suggest relevant B-roll cutaway inserts.
    """
    try:
        return broll_suggester.suggest_broll(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/apply")
def apply_broll(
    project_id: str,
    request: ApplyBRollRequest,
    session: Session = Depends(get_session)
):
    """
    Generates an atomic EditPlan inserting the chosen B-roll scene onto Track V2.
    """
    try:
        return broll_suggester.create_apply_plan(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/coverage", response_model=BRollCoverageReport)
def analyze_broll_coverage(
    project_id: str,
    request: BRollCoverageAnalysisRequest,
    session: Session = Depends(get_session)
):
    """
    Scans sequence timeline tracks to detect uninterrupted talking heads and coverage gaps.
    Returns actionable recommendations with pre-matched candidate B-roll.
    """
    try:
        return broll_suggester.analyze_coverage(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/batch-apply", response_model=BatchApplyBRollResponse)
def batch_apply_broll(
    project_id: str,
    request: BatchApplyBRollRequest,
    session: Session = Depends(get_session)
):
    """
    Applies multiple accepted B-roll recommendations in a single atomic update.
    """
    try:
        return broll_suggester.batch_apply_broll(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/operate")
def operate_broll(
    project_id: str,
    request: BRollOperationRequest,
    session: Session = Depends(get_session)
):
    """
    Executes visual B-roll operations: insert, replace, trim, adjust_transform, remove.
    """
    try:
        return broll_suggester.execute_broll_operation(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/export", response_model=WorkflowExportResponse)
def export_timeline(
    project_id: str,
    request: WorkflowExportRequest,
    session: Session = Depends(get_session)
):
    """
    Renders approved timeline to deliverable MP4 via FFmpeg with preset dimensions,
    audio sync, and optional ASS subtitle burn-in.
    """
    try:
        return render_service.initiate_export(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/export/{job_id}")
def get_export_status(
    project_id: str,
    job_id: str,
    session: Session = Depends(get_session)
):
    """Retrieves status and download URI for a render job."""
    job = session.execute(
        select(RenderJob).where(RenderJob.id == job_id)
    ).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Render job not found")
    return {
        "job_id": job.id,
        "project_id": job.project_id,
        "status": job.status,
        "progress_percent": job.progress_percent,
        "current_stage": job.current_stage,
        "output_uri": job.output_uri,
        "actual_size_bytes": job.actual_size_bytes,
        "error_message": job.error_message
    }


# ============================================================================
# Phase 2J.5: Audio Intelligence, Caption Engine & Finishing Endpoints
# ============================================================================

def _resolve_project_media(session: Session, project_id: str):
    """Locates audio media file, duration, and transcript words for a project."""
    asset = session.execute(
        select(MediaAsset).where(MediaAsset.project_id == project_id, MediaAsset.deleted_at.is_(None))
    ).scalars().first()

    duration = asset.duration_seconds if asset else 30.0
    words: List[Dict[str, Any]] = []

    if asset:
        words_db = session.execute(
            select(TranscriptWord).where(TranscriptWord.asset_id == asset.id).order_by(TranscriptWord.start_audio_pts.asc())
        ).scalars().all()
        for w in words_db:
            tb = w.audio_timebase_den or 48000
            st = (w.start_audio_pts * (w.audio_timebase_num or 1)) / tb
            en = (w.end_audio_pts * (w.audio_timebase_num or 1)) / tb
            words.append({
                "word": w.word,
                "start": st,
                "end": en,
                "confidence": 0.95
            })

    audio_path = None
    if asset:
        import os
        from pathlib import Path
        uploads_dir = Path(__file__).resolve().parent.parent / "uploads"
        candidates = [
            uploads_dir / asset.original_filename,
            uploads_dir / f"{asset.id}.mp4",
            uploads_dir / f"{asset.id}.wav",
            uploads_dir / f"{asset.id}_{asset.original_filename}"
        ]
        for c in candidates:
            if c.exists() and c.stat().st_size > 1024:
                audio_path = str(c)
                break

    return asset, audio_path, duration, words


@router.post("/audio/diagnose", response_model=AudioDiagnosisResponse)
def diagnose_project_audio(
    project_id: str,
    request: AudioDiagnosisRequest,
    session: Session = Depends(get_session)
):
    """
    Performs comprehensive acoustic intelligence analysis and EBU R128 loudness diagnostics.
    """
    asset, audio_path, duration, words = _resolve_project_media(session, project_id)
    report = audio_quality_analyzer.diagnose_audio(
        audio_path=audio_path,
        duration_seconds=duration,
        words_data=words,
        target_platform=request.target_platform
    )
    return AudioDiagnosisResponse(
        project_id=project_id,
        health_status=report["health_status"],
        summary=report["summary"],
        target_platform=report["target_platform"],
        target_platform_name=report["target_platform_name"],
        target_lufs=report["target_lufs"],
        max_true_peak_dbtp=report["max_true_peak_dbtp"],
        measured_metrics=report["measured_metrics"],
        evidence_disclosure=report["evidence_disclosure"],
        issues=report["issues"],
        recommendations=report["recommendations"],
        compliance_pass=report["compliance_pass"]
    )


@router.post("/audio/enhance", response_model=DialogueEnhanceResponse)
def enhance_project_dialogue(
    project_id: str,
    request: DialogueEnhanceRequest,
    session: Session = Depends(get_session)
):
    """
    Applies conservative, non-destructive dialogue enhancement using local FFmpeg filters.
    """
    asset, audio_path, duration, words = _resolve_project_media(session, project_id)
    cfg = DialogueEnhancementConfig(
        denoise_enabled=request.denoise_enabled,
        denoise_strength_db=request.denoise_strength_db,
        dehum_enabled=request.dehum_enabled,
        dehum_frequency_hz=request.dehum_frequency_hz,
        highpass_enabled=request.highpass_enabled,
        highpass_cutoff_hz=request.highpass_cutoff_hz,
        lowpass_enabled=request.lowpass_enabled,
        lowpass_cutoff_hz=request.lowpass_cutoff_hz,
        clarity_eq_enabled=request.clarity_eq_enabled,
        clarity_boost_db=request.clarity_boost_db,
        compressor_enabled=request.compressor_enabled,
        compressor_ratio=request.compressor_ratio,
        compressor_threshold_db=request.compressor_threshold_db,
        limiter_enabled=request.limiter_enabled,
        limiter_ceiling_dbtp=request.limiter_ceiling_dbtp,
        loudness_norm_enabled=request.loudness_norm_enabled,
        target_lufs=request.target_lufs
    )

    from pathlib import Path
    stems_dir = Path(__file__).resolve().parent.parent / "audio_stems"
    stems_dir.mkdir(parents=True, exist_ok=True)
    output_stem = str(stems_dir / f"enhanced_{project_id[:8]}.wav")

    input_src = audio_path or output_stem
    success, msg, meta = dialogue_enhancer.process_dialogue(input_src, output_stem, cfg)

    return DialogueEnhanceResponse(
        project_id=project_id,
        success=success,
        message=msg,
        filter_chain=meta.get("filter_chain", ""),
        target_lufs=cfg.target_lufs,
        stem_path=meta.get("stem_path", None)
    )


@router.post("/audio/duck", response_model=MusicDuckingResponse)
def calculate_music_ducking(
    project_id: str,
    request: MusicDuckingRequest,
    session: Session = Depends(get_session)
):
    """
    Calculates dynamic background music ducking envelope and sidechain filter.
    """
    asset, audio_path, duration, words = _resolve_project_media(session, project_id)

    speech_intervals = []
    for w in words:
        st = w.get("start", 0.0)
        en = w.get("end", st + 0.2)
        speech_intervals.append((st, en))

    cfg = MusicDuckingConfig(
        ducking_enabled=request.ducking_enabled,
        ducking_depth_db=request.ducking_depth_db,
        ducking_threshold_db=request.ducking_threshold_db,
        attack_ms=request.attack_ms,
        release_ms=request.release_ms,
        fade_in_sec=request.fade_in_sec,
        fade_out_sec=request.fade_out_sec,
        master_dialogue_gain_db=request.master_dialogue_gain_db,
        master_music_gain_db=request.master_music_gain_db,
        peak_protection=request.peak_protection
    )

    keyframes = audio_mixer.calculate_ducking_envelope(speech_intervals, duration, cfg)
    sidechain = audio_mixer.build_ffmpeg_sidechain_filter(cfg)

    return MusicDuckingResponse(
        project_id=project_id,
        ducking_enabled=cfg.ducking_enabled,
        speech_intervals_count=len(speech_intervals),
        keyframes_count=len(keyframes),
        keyframes=keyframes,
        sidechain_filter=sidechain,
        summary=f"Calculated {len(keyframes)} music volume automation points with {cfg.ducking_depth_db:.1f} dB ducking depth."
    )


@router.post("/captions/refine-and-validate", response_model=CaptionRefineAndValidateResponse)
def refine_and_validate_captions(
    project_id: str,
    request: CaptionRefineAndValidateRequest,
    session: Session = Depends(get_session)
):
    """
    Groups word tokens into sentence-aware caption segments and runs quality assurance validation.
    """
    asset, audio_path, duration, words = _resolve_project_media(session, project_id)

    segments = caption_engine.refine_and_group_words(
        words_data=words,
        max_words_per_group=request.max_words_per_group,
        max_line_chars=request.max_line_chars
    )

    report = caption_engine.validate_captions(
        segments=segments,
        max_cps=request.max_cps,
        total_media_duration=duration
    )

    return CaptionRefineAndValidateResponse(
        project_id=project_id,
        total_segments=report.total_segments,
        total_words=report.total_words,
        duration_seconds=report.duration_seconds,
        average_cps=report.average_cps,
        max_cps=report.max_cps,
        issues_count=report.issues_count,
        errors_count=report.errors_count,
        warnings_count=report.warnings_count,
        passed_audit=report.passed_audit,
        preset=request.preset,
        issues=[issue.model_dump() for issue in report.issues],
        segments=[seg.model_dump() for seg in report.segments]
    )


@router.post("/captions/auto-fix", response_model=CaptionAutoFixResponse)
def auto_fix_captions(
    project_id: str,
    request: CaptionAutoFixRequest,
    session: Session = Depends(get_session)
):
    """
    Automatically resolves caption overlaps, short durations, and boundary limits non-destructively.
    """
    asset, audio_path, duration, words = _resolve_project_media(session, project_id)

    segments = caption_engine.refine_and_group_words(words_data=words)
    fixed = caption_engine.auto_fix_captions(
        segments=segments,
        min_duration_sec=request.min_duration_sec,
        total_media_duration=duration
    )

    return CaptionAutoFixResponse(
        project_id=project_id,
        fixed_count=len(fixed),
        segments=[seg.model_dump() for seg in fixed],
        message=f"Automatically synchronized and formatted {len(fixed)} caption segments."
    )


@router.post("/finishing/qa-check", response_model=ExportQAAuditResponse)
def run_finishing_qa_check(
    project_id: str,
    request: ExportQAAuditRequest,
    session: Session = Depends(get_session)
):
    """
    Runs multi-point pre-delivery or post-render export QA audit (black frames, freezes, clipping, LUFS, sync).
    """
    # Locate target file
    target_file = request.file_path
    if not target_file:
        # Check latest completed render job for project
        latest_job = session.execute(
            select(RenderJob).where(
                RenderJob.project_id == project_id,
                RenderJob.status == "completed"
            ).order_by(RenderJob.created_at.desc())
        ).scalars().first()

        if latest_job and latest_job.output_uri:
            from pathlib import Path
            filename = os.path.basename(latest_job.output_uri)
            renders_dir = Path(__file__).resolve().parent.parent / "renders"
            cand = renders_dir / filename
            if cand.exists():
                target_file = str(cand)

    report = export_qa_analyzer.run_qa_audit(
        file_path=target_file or "",
        expected_resolution=request.expected_resolution,
        expected_aspect_ratio=request.expected_aspect_ratio,
        expected_fps=request.expected_fps,
        target_platform=request.target_platform
    )

    return ExportQAAuditResponse(
        project_id=project_id,
        export_id=report.export_id,
        file_path=report.file_path,
        overall_status=report.overall_status,
        checks_passed_count=report.checks_passed_count,
        checks_warning_count=report.checks_warning_count,
        checks_failed_count=report.checks_failed_count,
        total_checks_count=report.total_checks_count,
        readiness_percentage=report.readiness_percentage,
        target_platform=report.target_platform,
        is_ready_for_delivery=report.is_ready_for_delivery,
        checks=[c.model_dump() for c in report.checks],
        summary=report.summary
    )
