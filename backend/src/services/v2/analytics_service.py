"""Deterministic speech & transcript analytics (zero external dependencies)."""

from collections import Counter
import difflib
import re
import string
from typing import Any

# Multi-word phrases checked before single-word fillers to avoid double counting.
_MULTI_WORD_FILLERS = ("you know", "sort of", "kind of", "i mean")
_SINGLE_WORD_FILLERS = ("um", "uh", "er", "ah", "like", "actually", "basically", "literally")

_WORD_RE = re.compile(r"[a-zA-Z]+(?:'[a-zA-Z]+)?")
_SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")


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


def analyze_transcript(transcript: str, duration_seconds: float | None = None) -> dict[str, Any]:
    text = (transcript or "").strip()
    if not text:
        return {
            "word_count": 0,
            "sentence_count": 0,
            "avg_words_per_sentence": 0.0,
            "lexical_diversity": 0.0,
            "filler_count": 0,
            "filler_rate_pct": 0.0,
            "fillers": {},
            "duration_sec": round(duration_seconds, 1) if duration_seconds and duration_seconds > 0 else None,
            "wpm": None,
            "pace_label": None,
        }

    words = _WORD_RE.findall(text.lower())
    word_count = len(words)

    raw_sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    sentence_count = max(len(raw_sentences), 1)
    avg_words_per_sentence = round(word_count / sentence_count, 1) if word_count else 0.0
    lexical_diversity = round(len(set(words)) / word_count, 2) if word_count else 0.0

    # Count multi-word fillers first and strip them from a working copy so sub-words aren't double-counted.
    lower_normalized = " ".join(words)
    filler_counts: Counter[str] = Counter()

    working = lower_normalized
    for phrase in _MULTI_WORD_FILLERS:
        pattern = re.compile(rf"\b{re.escape(phrase)}\b")
        matches = pattern.findall(working)
        if matches:
            filler_counts[phrase] += len(matches)
            working = pattern.sub(" ", working)

    remaining_words = working.split()
    for token in remaining_words:
        if token in _SINGLE_WORD_FILLERS:
            filler_counts[token] += 1

    filler_count = sum(filler_counts.values())
    filler_rate_pct = round((filler_count / word_count) * 100, 1) if word_count else 0.0

    valid_duration = round(duration_seconds, 1) if duration_seconds and duration_seconds > 0 else None
    wpm = round((word_count / duration_seconds) * 60, 1) if (valid_duration and word_count) else None

    return {
        "word_count": word_count,
        "sentence_count": sentence_count,
        "avg_words_per_sentence": avg_words_per_sentence,
        "lexical_diversity": lexical_diversity,
        "filler_count": filler_count,
        "filler_rate_pct": filler_rate_pct,
        "fillers": dict(filler_counts),
        "duration_sec": valid_duration,
        "wpm": wpm,
        "pace_label": classify_pace(wpm),
    }


def score_pronunciation_detail(target_sentence: str, spoken_transcript: str) -> dict[str, Any]:
    translator = str.maketrans("", "", string.punctuation)
    clean_target = (target_sentence or "").lower().translate(translator).strip()
    clean_spoken = (spoken_transcript or "").lower().translate(translator).strip()

    similarity = difflib.SequenceMatcher(None, clean_target, clean_spoken).ratio()
    similarity_pct = round(similarity * 100, 2)

    target_words = clean_target.split()
    spoken_words = clean_spoken.split()
    matcher = difflib.SequenceMatcher(None, target_words, spoken_words)

    missed_words: list[str] = []
    extra_words: list[str] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("delete", "replace"):
            missed_words.extend(target_words[i1:i2])
        if tag in ("insert", "replace"):
            extra_words.extend(spoken_words[j1:j2])

    return {
        "accuracy": f"{similarity_pct:.2f}%",
        "similarity_score": similarity_pct,
        "missed_words": missed_words,
        "extra_words": extra_words,
    }
