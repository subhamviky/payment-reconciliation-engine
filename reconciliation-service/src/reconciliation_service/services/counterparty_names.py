"""Similarity of two counterparty names, for a reviewer comparing a bank line's payer with an
open item's customer (for example "ACME Corp." and "Acme Corporation"). Advisory only: matching
still keys on the counterparty account, and nothing here changes a match."""
from rapidfuzz import fuzz


def name_similarity(left: str, right: str) -> float:
    """0.0 to 1.0, insensitive to case, punctuation and word order."""
    return fuzz.token_sort_ratio(left or "", right or "", processor=_normalise) / 100.0


def _normalise(name: str) -> str:
    return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in name).split())
