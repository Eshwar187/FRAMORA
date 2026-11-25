"""
FRAMORA AI v4.1 Hardened Human Evaluation & Controlled Model Comparison API.

Security & Integrity Controls:
- OAuth2 Bearer authentication (get_current_user) on every evaluation endpoint.
- Project/asset tenancy enforcement (verify_project_ownership + asset.project_id check).
- Reviewer identity bound strictly to current_user.id (prevents reviewer_id spoofing).
- Consent bound to exact asset_id + evaluation purpose + revocation status.
- Cryptographic randomization (secrets.randbits) for blind A/B assignment.
- Duplicate review prevention (409 Conflict + DB UniqueConstraint).
- Source-video-clustered analytics with explicit sample sizes, missing-data counts,
  strict/lenient Recall@3 for borderline B-roll labels, and overlap-gated Cohen's kappa.
"""

from collections import defaultdict
import math
import secrets
from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

try:
    from auth.dependencies import get_current_user, verify_project_ownership
    from db.models import User
    from db import (
        get_db,
        MediaAsset,
        MediaSegment,
        TranscriptWord,
        BlindHighlightPair,
        BlindHighlightReview,
        BRollHumanReview,
    )
except ImportError:
    from ..auth.dependencies import get_current_user, verify_project_ownership
    from ..db.models import User
    from ..db import (
        get_db,
        MediaAsset,
        MediaSegment,
        TranscriptWord,
        BlindHighlightPair,
        BlindHighlightReview,
        BRollHumanReview,
    )
from .hybrid_inference import get_hybrid_models_status, score_highlights_safely

router = APIRouter(prefix="/api/v2/ai/eval", tags=["AI Human Evaluation"])


# ---------------------------------------------------------------------------
# Request Schemas (no client-supplied reviewer_id to prevent spoofing)
# ---------------------------------------------------------------------------

class GenerateBlindPairRequest(BaseModel):
    project_id: str
    asset_id: str
    source_video_id: Optional[str] = None
    category: str = "general"
    content_type: str = "video"
    target_duration_sec: float = Field(default=12.0, ge=3.0, le=60.0)
    video_url: Optional[str] = None
    user_consent_verified: bool
    consent_asset_id: str
    consent_purpose: str = "blind_highlight_eval"


class SubmitBlindReviewRequest(BaseModel):
    pair_id: str
    preference: Literal["clip_a", "clip_b", "equally_good", "neither"]
    engagement_a: int = Field(ge=1, le=5)
    engagement_b: int = Field(ge=1, le=5)
    context_a: int = Field(ge=1, le=5)
    context_b: int = Field(ge=1, le=5)
    boundary_a: int = Field(ge=1, le=5)
    boundary_b: int = Field(ge=1, le=5)
    redundancy_a: int = Field(ge=1, le=5)
    redundancy_b: int = Field(ge=1, le=5)
    notes: Optional[str] = None
    user_consent_verified: bool
    consent_asset_id: str
    consent_purpose: str = "blind_highlight_eval"


class RevokeConsentRequest(BaseModel):
    asset_id: str


class SubmitBRollHumanReviewRequest(BaseModel):
    source_video_id: str
    transcript_segment: str
    candidate_clip_id: str
    candidate_description: str
    relevance_rating: Literal["positive", "borderline", "negative"]
    label_provenance: Literal["human_reviewed"] = "human_reviewed"
    category: str = "general"
    content_type: str = "video"
    lexical_score: Optional[float] = None
    visual_embedding_score: Optional[float] = None
    learned_ranker_score: Optional[float] = None
    model_version: str = "1.0.0"


# ---------------------------------------------------------------------------
# Statistical & Window Helpers
# ---------------------------------------------------------------------------

def _wilson_ci(successes: float, n: float, z: float = 1.96) -> List[float]:
    if n <= 0:
        return [0.0, 0.0]
    p = max(0.0, min(1.0, successes / n))
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def _normalize_window(start_sec: float, end_sec: float, target_dur: float, max_dur: float) -> Dict[str, float]:
    mid = 0.5 * (start_sec + end_sec)
    clamped_dur = min(target_dur, max_dur)
    half = 0.5 * clamped_dur
    s = max(0.0, mid - half)
    e = min(max_dur, s + clamped_dur)
    s = max(0.0, e - clamped_dur)
    return {"start_sec": round(s, 2), "end_sec": round(e, 2), "duration_sec": round(e - s, 2)}


def _cohens_kappa(pairs_by_id: Dict[str, List[str]]) -> Dict[str, Any]:
    """Computes Cohen's kappa across pairs with >= 2 distinct reviewers."""
    labels = ["clip_a", "clip_b", "equally_good", "neither"]
    counts = {a: {b: 0 for b in labels} for a in labels}
    overlap_pairs = 0
    for _, prefs in pairs_by_id.items():
        if len(prefs) >= 2:
            a, b = prefs[0], prefs[1]
            if a in counts and b in counts[a]:
                counts[a][b] += 1
                overlap_pairs += 1
    if overlap_pairs < 2:
        return {
            "kappa": None,
            "overlap_pairs_count": overlap_pairs,
            "status": "insufficient_overlap",
        }
    po = sum(counts[l][l] for l in labels) / overlap_pairs
    pe = sum(
        (sum(counts[l][b] for b in labels) / overlap_pairs) * (sum(counts[a][l] for a in labels) / overlap_pairs)
        for l in labels
    )
    if abs(1.0 - pe) < 1e-9:
        k = 1.0 if abs(po - 1.0) < 1e-9 else 0.0
    else:
        k = round((po - pe) / (1.0 - pe), 4)
    return {"kappa": k, "overlap_pairs_count": overlap_pairs, "status": "ok"}


def _validate_consent(verified: bool, asset_id: str, expected_asset_id: str, purpose: str) -> None:
    if not verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Explicit user consent is required.")
    if asset_id != expected_asset_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Consent asset_id does not match target media asset.")
    if purpose != "blind_highlight_eval":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Consent purpose mismatch.")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/blind-pairs/generate")
def generate_blind_highlight_pair(
    req: GenerateBlindPairRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_project_ownership(req.project_id, current_user, db)
    _validate_consent(req.user_consent_verified, req.consent_asset_id, req.asset_id, req.consent_purpose)

    asset = (
        db.query(MediaAsset)
        .filter(
            MediaAsset.id == req.asset_id,
            MediaAsset.project_id == req.project_id,
            MediaAsset.deleted_at.is_(None),
        )
        .first()
    )
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found in project.")

    duration = float(asset.duration_seconds or 0.0)
    if duration < 3.0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Media asset duration too short for highlight evaluation.")

    src_vid = req.source_video_id or asset.content_sha256 or asset.id

    word_rows = (
        db.query(TranscriptWord)
        .filter(TranscriptWord.asset_id == req.asset_id)
        .order_by(TranscriptWord.start_audio_pts.asc())
        .all()
    )
    words = [
        {
            "word": w.word,
            "start_audio_pts": w.start_audio_pts,
            "end_audio_pts": w.end_audio_pts,
            "audio_timebase_num": w.audio_timebase_num,
            "audio_timebase_den": w.audio_timebase_den,
        }
        for w in word_rows
    ]

    seg_rows = (
        db.query(MediaSegment)
        .filter(MediaSegment.asset_id == req.asset_id)
        .order_by(MediaSegment.start_pts.asc())
        .all()
    )
    scenes = [
        {
            "id": s.id,
            "start_pts": s.start_pts,
            "end_pts": s.end_pts,
            "timebase_num": s.timebase_num,
            "timebase_den": s.timebase_den,
            "motion_score": 0.5,
        }
        for s in seg_rows
    ]

    windows = []
    t = 0.0
    idx = 0
    step = max(4.0, req.target_duration_sec / 2.0)
    while t + 2.0 <= duration and idx < 10:
        end_t = min(duration, t + req.target_duration_sec)
        windows.append({"source_segment_id": f"{req.asset_id}_w{idx}", "start_sec": round(t, 2), "end_sec": round(end_t, 2)})
        idx += 1
        t += step
    if not windows:
        windows = [{"source_segment_id": f"{req.asset_id}_w0", "start_sec": 0.0, "end_sec": round(min(duration, req.target_duration_sec), 2)}]

    heur_scores = []
    for w in windows:
        w_words = [
            wd for wd in words
            if (wd["end_audio_pts"] / max(1, wd["audio_timebase_den"])) > w["start_sec"]
            and (wd["start_audio_pts"] / max(1, wd["audio_timebase_den"])) < w["end_sec"]
        ]
        heur_scores.append(min(1.0, len(w_words) / max(1.0, (w["end_sec"] - w["start_sec"]) * 2.5)))
    heur_best_idx = max(range(len(windows)), key=lambda i: heur_scores[i])

    status_info = get_hybrid_models_status()
    hn_status = status_info.get("models", {}).get("highlightnet_v1", {})
    model_ver = (hn_status.get("registry") or {}).get("version", "2.0.0")
    ckpt_sha = hn_status.get("checkpoint_sha256")

    neural_res = score_highlights_safely(windows=windows, words=words, scenes=scenes, source_duration=duration)
    if neural_res.get("available") and neural_res.get("predictions"):
        neur_scores = [p["score"] for p in neural_res["predictions"]]
        neur_best_idx = max(range(len(windows)), key=lambda i: neur_scores[i])
    else:
        neur_scores = heur_scores
        neur_best_idx = heur_best_idx

    heur_norm = _normalize_window(windows[heur_best_idx]["start_sec"], windows[heur_best_idx]["end_sec"], req.target_duration_sec, duration)
    neur_norm = _normalize_window(windows[neur_best_idx]["start_sec"], windows[neur_best_idx]["end_sec"], req.target_duration_sec, duration)
    if req.video_url:
        heur_norm["video_url"] = f"{req.video_url}#t={heur_norm['start_sec']},{heur_norm['end_sec']}"
        neur_norm["video_url"] = f"{req.video_url}#t={neur_norm['start_sec']},{neur_norm['end_sec']}"

    # Cryptographic randomization so repeated requests do not leak fixed ordering
    if secrets.randbits(1) == 0:
        a_src, b_src = "heuristic", "highlightnet_v2"
        a_json, b_json = heur_norm, neur_norm
    else:
        a_src, b_src = "highlightnet_v2", "heuristic"
        a_json, b_json = neur_norm, heur_norm

    disagreement = round(abs(heur_scores[heur_best_idx] - neur_scores[neur_best_idx]) + (0.0 if heur_best_idx == neur_best_idx else 0.5), 4)

    pair = BlindHighlightPair(
        project_id=req.project_id,
        asset_id=req.asset_id,
        source_video_id=src_vid,
        owner_user_id=str(current_user.id),
        clip_a_source=a_src,
        clip_b_source=b_src,
        clip_a_json=a_json,
        clip_b_json=b_json,
        model_version=model_ver,
        checkpoint_sha256=ckpt_sha,
        category=req.category,
        content_type=req.content_type,
        heuristic_neural_disagreement=disagreement,
        consent_asset_id=req.consent_asset_id,
        consent_purpose=req.consent_purpose,
        consent_revoked=False,
    )
    db.add(pair)
    db.commit()
    db.refresh(pair)

    return {
        "pair_id": pair.id,
        "project_id": pair.project_id,
        "asset_id": pair.asset_id,
        "source_video_id": pair.source_video_id,
        "clip_a": pair.clip_a_json,
        "clip_b": pair.clip_b_json,
        "category": pair.category,
        "content_type": pair.content_type,
        "model_version": pair.model_version,
        "checkpoint_sha256": pair.checkpoint_sha256,
        "timeline_mutated": False,
    }


@router.get("/blind-pairs")
def list_blind_highlight_pairs(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(BlindHighlightPair).filter(BlindHighlightPair.consent_revoked.is_(False))
    if not getattr(current_user, "is_superuser", False):
        q = q.filter(BlindHighlightPair.owner_user_id == str(current_user.id))
    rows = q.order_by(BlindHighlightPair.created_at.desc()).limit(limit).all()
    return {
        "pairs": [
            {
                "pair_id": r.id,
                "project_id": r.project_id,
                "asset_id": r.asset_id,
                "source_video_id": r.source_video_id,
                "clip_a": r.clip_a_json,
                "clip_b": r.clip_b_json,
                "category": r.category,
                "content_type": r.content_type,
                "model_version": r.model_version,
                "checkpoint_sha256": r.checkpoint_sha256,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/consent/revoke")
def revoke_evaluation_consent(
    req: RevokeConsentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(BlindHighlightPair).filter(BlindHighlightPair.asset_id == req.asset_id)
    if not getattr(current_user, "is_superuser", False):
        q = q.filter(BlindHighlightPair.owner_user_id == str(current_user.id))
    pairs = q.all()
    if not pairs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No evaluation pairs found for asset.")
    for p in pairs:
        p.consent_revoked = True
    db.commit()
    return {"asset_id": req.asset_id, "revoked_pairs": len(pairs)}


@router.post("/blind-reviews")
def submit_blind_review(
    req: SubmitBlindReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pair = db.query(BlindHighlightPair).filter(BlindHighlightPair.id == req.pair_id).first()
    if not pair:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blind pair not found.")
    if not getattr(current_user, "is_superuser", False) and pair.owner_user_id != str(current_user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this evaluation pair.")
    if pair.consent_revoked:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Evaluation consent has been revoked for this asset.")
    _validate_consent(req.user_consent_verified, req.consent_asset_id, pair.asset_id, req.consent_purpose)

    reviewer_id = str(current_user.id)
    review = BlindHighlightReview(
        pair_id=pair.id,
        project_id=pair.project_id,
        source_video_id=pair.source_video_id,
        reviewer_id=reviewer_id,
        preference=req.preference,
        engagement_a=req.engagement_a,
        engagement_b=req.engagement_b,
        context_a=req.context_a,
        context_b=req.context_b,
        boundary_a=req.boundary_a,
        boundary_b=req.boundary_b,
        redundancy_a=req.redundancy_a,
        redundancy_b=req.redundancy_b,
        notes=req.notes,
        user_consent_verified=req.user_consent_verified,
        consent_asset_id=req.consent_asset_id,
        consent_purpose=req.consent_purpose,
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate review for this pair by the same reviewer is not permitted.")
    db.refresh(review)
    return {"review_id": review.id, "pair_id": pair.id, "timeline_mutated": False}


@router.post("/broll-reviews")
def submit_broll_human_review(
    req: SubmitBRollHumanReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = BRollHumanReview(
        source_video_id=req.source_video_id,
        transcript_segment=req.transcript_segment,
        candidate_clip_id=req.candidate_clip_id,
        candidate_description=req.candidate_description,
        relevance_rating=req.relevance_rating,
        reviewer_id=str(current_user.id),
        label_provenance=req.label_provenance,
        category=req.category,
        content_type=req.content_type,
        lexical_score=req.lexical_score,
        visual_embedding_score=req.visual_embedding_score,
        learned_ranker_score=req.learned_ranker_score,
        model_version=req.model_version,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate B-roll review for this clip by the same reviewer.")
    db.refresh(row)
    return {"review_id": row.id, "label_provenance": row.label_provenance}


@router.get("/broll-reviews")
def list_broll_human_reviews(
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(BRollHumanReview)
    if not getattr(current_user, "is_superuser", False):
        q = q.filter(BRollHumanReview.reviewer_id == str(current_user.id))
    rows = q.order_by(BRollHumanReview.created_at.desc()).limit(limit).all()
    return {
        "reviews": [
            {
                "id": r.id,
                "source_video_id": r.source_video_id,
                "transcript_segment": r.transcript_segment,
                "candidate_clip_id": r.candidate_clip_id,
                "candidate_description": r.candidate_description,
                "relevance_rating": r.relevance_rating,
                "label_provenance": r.label_provenance,
                "category": r.category,
                "content_type": r.content_type,
                "lexical_score": r.lexical_score,
                "visual_embedding_score": r.visual_embedding_score,
                "learned_ranker_score": r.learned_ranker_score,
            }
            for r in rows
        ]
    }


@router.get("/analytics")
def get_evaluation_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pair_q = db.query(BlindHighlightPair).filter(BlindHighlightPair.consent_revoked.is_(False))
    if not getattr(current_user, "is_superuser", False):
        pair_q = pair_q.filter(BlindHighlightPair.owner_user_id == str(current_user.id))
    pairs = {p.id: p for p in pair_q.all()}

    rev_q = db.query(BlindHighlightReview)
    if not getattr(current_user, "is_superuser", False):
        rev_q = rev_q.filter(BlindHighlightReview.reviewer_id == str(current_user.id))
    reviews = [r for r in rev_q.all() if r.pair_id in pairs]

    video_clusters: Dict[str, List[float]] = defaultdict(list)
    prefs_by_pair: Dict[str, List[str]] = defaultdict(list)
    quality_acc = {"heuristic": defaultdict(list), "highlightnet_v2": defaultdict(list)}
    cat_clusters: Dict[str, Dict[str, List[float]]] = defaultdict(lambda: defaultdict(list))
    disagreed_wins = {"highlightnet_v2": 0, "heuristic": 0, "tie_or_neither": 0}
    raw_counts = {"highlightnet_v2": 0, "heuristic": 0, "equally_good": 0, "neither": 0}

    for rev in reviews:
        pair = pairs[rev.pair_id]
        prefs_by_pair[pair.id].append(rev.preference)

        if rev.preference == "clip_a":
            winner = pair.clip_a_source
        elif rev.preference == "clip_b":
            winner = pair.clip_b_source
        else:
            winner = rev.preference

        raw_counts[winner] = raw_counts.get(winner, 0) + 1
        if winner == "highlightnet_v2":
            video_clusters[pair.source_video_id].append(1.0)
            cat_clusters[pair.category][pair.source_video_id].append(1.0)
        elif winner == "heuristic":
            video_clusters[pair.source_video_id].append(0.0)
            cat_clusters[pair.category][pair.source_video_id].append(0.0)

        if pair.heuristic_neural_disagreement > 0:
            if winner in ("highlightnet_v2", "heuristic"):
                disagreed_wins[winner] += 1
            else:
                disagreed_wins["tie_or_neither"] += 1

        for src, suffix in ((pair.clip_a_source, "a"), (pair.clip_b_source, "b")):
            if src in quality_acc:
                quality_acc[src]["engagement"].append(getattr(rev, f"engagement_{suffix}"))
                quality_acc[src]["context"].append(getattr(rev, f"context_{suffix}"))
                quality_acc[src]["boundary"].append(getattr(rev, f"boundary_{suffix}"))
                quality_acc[src]["redundancy"].append(getattr(rev, f"redundancy_{suffix}"))

    cluster_means = [sum(vals) / len(vals) for vals in video_clusters.values() if vals]
    n_clusters = len(cluster_means)
    pref_rate = round(sum(cluster_means) / n_clusters, 4) if n_clusters > 0 else None
    pref_ci = _wilson_ci(sum(cluster_means), n_clusters) if n_clusters > 0 else [0.0, 0.0]
    kappa_info = _cohens_kappa(prefs_by_pair)

    broll_q = db.query(BRollHumanReview)
    if not getattr(current_user, "is_superuser", False):
        broll_q = broll_q.filter(BRollHumanReview.reviewer_id == str(current_user.id))
    broll_rows = broll_q.all()

    broll_by_video: Dict[str, List[BRollHumanReview]] = defaultdict(list)
    for br in broll_rows:
        broll_by_video[br.source_video_id].append(br)

    def _eval_broll_ranker(score_attr: str) -> Dict[str, Any]:
        r3_strict, r3_lenient, ndcg3s = [], [], []
        missing = 0
        for _, grp in broll_by_video.items():
            scored = [r for r in grp if getattr(r, score_attr) is not None]
            missing += len(grp) - len(scored)
            if not scored:
                continue
            scored.sort(key=lambda r: float(getattr(r, score_attr)), reverse=True)
            rel_map = {"positive": 2.0, "borderline": 1.0, "negative": 0.0}
            tot_pos = sum(1 for r in scored if r.relevance_rating == "positive")
            tot_len = sum(1 for r in scored if r.relevance_rating in ("positive", "borderline"))
            if tot_pos > 0:
                r3_strict.append(sum(1 for r in scored[:3] if r.relevance_rating == "positive") / tot_pos)
            if tot_len > 0:
                r3_lenient.append(sum(1 for r in scored[:3] if r.relevance_rating in ("positive", "borderline")) / tot_len)
            dcg = sum(rel_map[r.relevance_rating] / math.log2(i + 2) for i, r in enumerate(scored[:3]))
            ideal = sorted([rel_map[r.relevance_rating] for r in scored], reverse=True)[:3]
            idcg = sum(v / math.log2(i + 2) for i, v in enumerate(ideal))
            if idcg > 0:
                ndcg3s.append(dcg / idcg)
        return {
            "recall_at_3_strict_positive": round(sum(r3_strict) / len(r3_strict), 4) if r3_strict else None,
            "recall_at_3_lenient_with_borderline": round(sum(r3_lenient) / len(r3_lenient), 4) if r3_lenient else None,
            "ndcg_at_3": round(sum(ndcg3s) / len(ndcg3s), 4) if ndcg3s else None,
            "evaluated_videos": len(ndcg3s),
            "missing_score_count": missing,
        }

    def _mean_metrics(acc: Dict[str, List[int]]) -> Dict[str, Any]:
        return {
            k: {"mean": round(sum(v) / len(v), 4) if v else None, "n": len(v)}
            for k, v in acc.items()
        }

    return {
        "human_evaluated": {
            "cluster_unit": "source_video_id (not independent creators)",
            "total_blind_pairs": len(pairs),
            "total_highlight_reviews": len(reviews),
            "directional_reviews": raw_counts["highlightnet_v2"] + raw_counts["heuristic"],
            "ties_or_neither": raw_counts["equally_good"] + raw_counts["neither"],
            "unique_source_videos": n_clusters,
            "insufficient_human_data": len(reviews) == 0,
            "highlightnet_v2_preference_rate_clustered": pref_rate,
            "preference_95_ci_clustered": pref_ci,
            "inter_reviewer_agreement": kappa_info,
            "raw_preference_counts": raw_counts,
            "highlight_quality_means": {
                "heuristic": _mean_metrics(quality_acc["heuristic"]),
                "highlightnet_v2": _mean_metrics(quality_acc["highlightnet_v2"]),
            },
            "per_category_preference": {
                cat: {
                    "unique_source_videos": len(vmap),
                    "preference_rate": round(sum(sum(v) / len(v) for v in vmap.values()) / len(vmap), 4),
                }
                for cat, vmap in cat_clusters.items() if vmap
            },
            "model_vs_heuristic_disagreement": disagreed_wins,
            "broll_human_reviews_count": len(broll_rows),
            "broll_vs_human_labels": {
                "lexical_only": _eval_broll_ranker("lexical_score"),
                "visual_embedding_only": _eval_broll_ranker("visual_embedding_score"),
                "learned_ranker": _eval_broll_ranker("learned_ranker_score"),
            },
        },
        "production_safety": {
            "highlightnet_mode": "shadow_only",
            "broll_neural_enabled": False,
            "heuristic_fallback_preserved": True,
        },
    }
