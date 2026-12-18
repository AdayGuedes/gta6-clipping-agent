from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from src.models import Moment, ReferenceClip
from src.timeparse import hhmmss_to_seconds, seconds_to_hhmmss

TOLERANCE_S = 60
MOMENT_GAP_S = 60


class ClipResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clip: ReferenceClip
    detected: bool


class EvaluationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int
    detected: int
    clips: list[ClipResult]


def window_matches(start_s: float, end_s: float, clip: ReferenceClip) -> bool:
    return start_s <= clip.end_s + TOLERANCE_S and end_s >= clip.start_s - TOLERANCE_S


def merge_reference(reference: Sequence[ReferenceClip]) -> list[ReferenceClip]:
    merged: list[ReferenceClip] = []
    for clip in sorted(reference, key=lambda c: (c.start_s, c.end_s)):
        if merged and clip.start_s - merged[-1].end_s < MOMENT_GAP_S:
            last = merged[-1]
            merged[-1] = ReferenceClip(
                start_s=last.start_s, end_s=max(last.end_s, clip.end_s)
            )
        else:
            merged.append(clip)
    return merged


def _matches(moment: Moment, clip: ReferenceClip) -> bool:
    return window_matches(
        hhmmss_to_seconds(moment.inicio), hhmmss_to_seconds(moment.fin), clip
    )


def evaluate(
    moments: Sequence[Moment], reference: Sequence[ReferenceClip]
) -> EvaluationReport:
    clips = [
        ClipResult(clip=clip, detected=any(_matches(m, clip) for m in moments))
        for clip in reference
    ]
    return EvaluationReport(
        total=len(clips),
        detected=sum(result.detected for result in clips),
        clips=clips,
    )


def _format_lines(summary: str, report: EvaluationReport) -> list[str]:
    lines = [summary]
    for result in report.clips:
        status = "detected" if result.detected else "missed"
        lines.append(
            f"  - {seconds_to_hhmmss(result.clip.start_s)}-"
            f"{seconds_to_hhmmss(result.clip.end_s)}: {status}"
        )
    return lines


def format_report(report: EvaluationReport) -> list[str]:
    summary = (
        f"Evaluation: {report.detected}/{report.total} reference clips detected "
        f"(tolerance +/-{TOLERANCE_S} s)"
    )
    return _format_lines(summary, report)


def evaluate_by_moment(
    moments: Sequence[Moment], reference: Sequence[ReferenceClip]
) -> EvaluationReport:
    return evaluate(moments, merge_reference(reference))


def format_moment_report(report: EvaluationReport) -> list[str]:
    summary = (
        f"Evaluation by moment: {report.detected}/{report.total} reference moments "
        f"detected (clips less than {MOMENT_GAP_S} s apart merged, "
        f"tolerance +/-{TOLERANCE_S} s)"
    )
    return _format_lines(summary, report)
