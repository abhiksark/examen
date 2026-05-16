# src/examen/artifact/verify.py
"""Re-verify question answer keys against current codegraph state."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from examen.codegraph.client import CodegraphClient


@dataclass
class VerificationResult:
    ok: bool
    note: str


def verify_question(
    question: dict[str, Any],
    *,
    codegraph: CodegraphClient,
) -> VerificationResult:
    """Re-verify a single question's answer key against current codegraph.

    Returns ok=True for questions whose verification source is not graph-backed
    (MC, predict_output, llm_projected). For blast_radius, compares baked
    correct_set to fresh codegraph result and flags drift.
    """
    source = question.get("verification", {}).get("source")
    qtype = question.get("type")

    if source == "llm_projected":
        return VerificationResult(ok=True, note="llm_projected — not graph-verifiable")

    if qtype == "mc":
        return VerificationResult(ok=True, note="mc not verifiable against graph")

    if qtype == "blast_radius":
        queries = question["verification"].get("queries", [])
        for q in queries:
            if q.get("tool") == "get_impact_radius_tool":
                symbol = q.get("args", {}).get("symbol")
                if symbol is None:
                    continue
                current = codegraph.get_impact_radius(symbol)
                baked = set(question["answer"].get("correct_set", []))
                if current != baked:
                    return VerificationResult(
                        ok=False,
                        note=f"drift: baked={sorted(baked)} current={sorted(current)}",
                    )
        return VerificationResult(ok=True, note="blast_radius matches graph")

    return VerificationResult(ok=True, note=f"no verifier for type={qtype}")
