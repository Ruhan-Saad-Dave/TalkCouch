#!/usr/bin/env python3
"""Zero-dependency speech & transcript analyzer for TalkCouch Agent Skills.

Usage:
    python analyze_transcript.py "Your spoken or written answer..."
    python analyze_transcript.py --duration 45 "Your answer..."
    echo "Your answer..." | python analyze_transcript.py --duration 30
"""

import argparse
from collections import Counter
import json
import re
import sys
from typing import Any

MULTI_WORD_FILLERS = ("you know", "sort of", "kind of", "i mean")
SINGLE_WORD_FILLERS = ("um", "uh", "er", "ah", "like", "actually", "basically", "literally")
HEDGING_PHRASES = ("i think maybe", "i guess", "probably", "just trying to", "hopefully")

WORD_RE = re.compile(r"[a-zA-Z]+(?:'[a-zA-Z]+)?")
SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")


def classify_pace(wpm: float | None) -> str | None:
    if wpm is None:
        return None
    if wpm < 110:
        return "too_slow"
    if wpm <= 160:
        return "steady"
    if wpm <= 185:
        return "fast"
    return "too_fast"


def analyze(text: str, duration_seconds: float | None = None) -> dict[str, Any]:
    cleaned = (text or "").strip()
    if not cleaned:
        return {
            "word_count": 0,
            "sentence_count": 0,
            "avg_words_per_sentence": 0.0,
            "lexical_diversity": 0.0,
            "filler_count": 0,
            "filler_rate_pct": 0.0,
            "fillers": {},
            "hedges": {},
            "duration_sec": None,
            "wpm": None,
            "pace_label": None,
        }

    words = WORD_RE.findall(cleaned.lower())
    word_count = len(words)
    sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(cleaned) if s.strip()]
    sentence_count = max(len(sentences), 1)
    avg_words = round(word_count / sentence_count, 1) if word_count else 0.0
    lexical_diversity = round(len(set(words)) / word_count, 2) if word_count else 0.0

    normalized = " ".join(words)
    filler_counts: Counter[str] = Counter()
    working = normalized
    for phrase in MULTI_WORD_FILLERS:
        pattern = re.compile(rf"\b{re.escape(phrase)}\b")
        matches = pattern.findall(working)
        if matches:
            filler_counts[phrase] += len(matches)
            working = pattern.sub(" ", working)

    for token in working.split():
        if token in SINGLE_WORD_FILLERS:
            filler_counts[token] += 1

    hedge_counts: Counter[str] = Counter()
    for phrase in HEDGING_PHRASES:
        matches = re.findall(rf"\b{re.escape(phrase)}\b", normalized)
        if matches:
            hedge_counts[phrase] += len(matches)

    filler_count = sum(filler_counts.values())
    filler_rate_pct = round((filler_count / word_count) * 100, 1) if word_count else 0.0

    valid_dur = round(duration_seconds, 1) if duration_seconds and duration_seconds > 0 else None
    wpm = round((word_count / duration_seconds) * 60, 1) if (valid_dur and word_count) else None

    return {
        "word_count": word_count,
        "sentence_count": sentence_count,
        "avg_words_per_sentence": avg_words,
        "lexical_diversity": lexical_diversity,
        "filler_count": filler_count,
        "filler_rate_pct": filler_rate_pct,
        "fillers": dict(filler_counts),
        "hedges": dict(hedge_counts),
        "duration_sec": valid_dur,
        "wpm": wpm,
        "pace_label": classify_pace(wpm),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze speech transcript metrics.")
    parser.add_argument("text", nargs="?", help="Transcript text to analyze (or pipe via stdin).")
    parser.add_argument("--file", dest="file_path", help="Path to a text file containing the transcript.")
    parser.add_argument("--duration", type=float, default=None, help="Speaking duration in seconds for WPM calculation.")
    args = parser.parse_args()

    if args.file_path:
        with open(args.file_path, "r", encoding="utf-8") as fh:
            content = fh.read()
    elif args.text:
        content = args.text
    else:
        content = sys.stdin.read()

    print(json.dumps(analyze(content, duration_seconds=args.duration), indent=2))


if __name__ == "__main__":
    main()
