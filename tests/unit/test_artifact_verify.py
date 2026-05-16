# tests/unit/test_artifact_verify.py
"""Tests for artifact re-verification against codegraph."""

from unittest.mock import MagicMock

from examen.artifact.verify import verify_question


def test_verify_mc_question_always_ok() -> None:
    # MC questions are LLM-authored; verifier passes them through.
    question = {
        "id": "q1", "type": "mc",
        "verification": {"source": "codegraph", "queries": []},
        "answer": {"correct": "a"},
    }
    result = verify_question(question, codegraph=MagicMock())
    assert result.ok is True
    assert "mc" in result.note.lower()


def test_verify_blast_radius_matches() -> None:
    question = {
        "id": "q1", "type": "blast_radius",
        "verification": {
            "source": "codegraph",
            "queries": [
                {"tool": "get_impact_radius_tool", "args": {"symbol": "Foo.bar"}}
            ],
        },
        "answer": {
            "candidates": ["a.py", "b.py", "c.py"],
            "correct_set": ["a.py", "b.py"],
            "scoring": "jaccard",
        },
    }
    cg = MagicMock()
    cg.get_impact_radius.return_value = {"a.py", "b.py"}
    result = verify_question(question, codegraph=cg)
    assert result.ok is True


def test_verify_blast_radius_drift_detected() -> None:
    question = {
        "id": "q1", "type": "blast_radius",
        "verification": {
            "source": "codegraph",
            "queries": [
                {"tool": "get_impact_radius_tool", "args": {"symbol": "Foo.bar"}}
            ],
        },
        "answer": {
            "candidates": ["a.py", "b.py", "c.py"],
            "correct_set": ["a.py", "b.py"],
            "scoring": "jaccard",
        },
    }
    cg = MagicMock()
    cg.get_impact_radius.return_value = {"a.py", "c.py"}  # drifted
    result = verify_question(question, codegraph=cg)
    assert result.ok is False
    assert "drift" in result.note.lower()


def test_verify_llm_projected_returns_unverifiable() -> None:
    question = {
        "id": "q1", "type": "predict_output",
        "verification": {"source": "llm_projected", "queries": []},
        "answer": {},
    }
    result = verify_question(question, codegraph=MagicMock())
    assert result.ok is True
    assert "llm_projected" in result.note.lower()
