import json
from pathlib import Path
import subprocess
import sys

from src.services.v2.analytics_service import (
    analyze_transcript,
    classify_pace,
    score_pronunciation_detail,
)


def test_analyze_transcript_counts_multi_and_single_fillers_without_double_count():
    text = "Um, I like, you know, basically built a fast API and, uh, kind of reduced latency."
    result = analyze_transcript(text, duration_seconds=6.0)

    assert result["word_count"] == 16
    assert result["fillers"]["um"] == 1
    assert result["fillers"]["uh"] == 1
    assert result["fillers"]["like"] == 1
    assert result["fillers"]["basically"] == 1
    assert result["fillers"]["you know"] == 1
    assert result["fillers"]["kind of"] == 1
    assert result["filler_count"] == 6
    assert result["wpm"] == 160.0
    assert result["pace_label"] == "steady"


def test_analyze_transcript_empty_input():
    result = analyze_transcript("   ", duration_seconds=10.0)
    assert result["word_count"] == 0
    assert result["filler_count"] == 0
    assert result["wpm"] is None
    assert result["pace_label"] is None


def test_classify_pace_ranges():
    assert classify_pace(None) is None
    assert classify_pace(95.0) == "too_slow"
    assert classify_pace(135.0) == "steady"
    assert classify_pace(175.0) == "fast"
    assert classify_pace(205.0) == "too_fast"


def test_score_pronunciation_detail_detects_missed_and_extra_words():
    detail = score_pronunciation_detail(
        "The quick brown fox jumps over the lazy dog.",
        "the quick fox leaps over the lazy dog",
    )
    assert detail["missed_words"] == ["brown", "jumps"]
    assert detail["extra_words"] == ["leaps"]
    assert 70 < detail["similarity_score"] < 95


def test_standalone_skill_analyzer_script_cli():
    repo_root = Path(__file__).resolve().parents[2]
    script_path = repo_root / "skills" / "talkcouch-interview-coach" / "scripts" / "analyze_transcript.py"
    proc = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--duration",
            "10",
            "Um, I guess I basically migrated the service and cut errors by half.",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    assert payload["word_count"] == 13
    assert payload["fillers"]["um"] == 1
    assert payload["fillers"]["basically"] == 1
    assert payload["hedges"]["i guess"] == 1
    assert payload["wpm"] == 78.0
    assert payload["pace_label"] == "too_slow"
