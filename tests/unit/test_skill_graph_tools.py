# tests/unit/test_skill_graph_tools.py
"""Guard the generator skill against code-review-graph API drift.

The skill prompts tell Claude which code-review-graph MCP tools to call. When the
tool's API moved from a symbol-based to a file-based impact API (and renamed
several tools), the prompts silently rotted — they referenced tools that no
longer existed (`get_caller_tree`, `codegraph_files`) and passed dead arguments.
This test pins every tool name and query pattern the prompts reference to the
real surface, so the next rename fails loudly here instead of at quiz time.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skill" / "examen"

# ponytail: pinned to code-review-graph 2.3.x MCP surface. If crg renames/adds a
# tool, update this set (source of truth: `@mcp.tool()` defs in
# code_review_graph/main.py) — that is the whole point of this guard.
REAL_TOOLS = frozenset({
    "build_or_update_graph_tool", "run_postprocess_tool", "get_minimal_context_tool",
    "get_impact_radius_tool", "query_graph_tool", "get_review_context_tool",
    "semantic_search_nodes_tool", "embed_graph_tool", "list_graph_stats_tool",
    "get_docs_section_tool", "find_large_functions_tool", "list_flows_tool",
    "get_flow_tool", "get_affected_flows_tool", "list_communities_tool",
    "get_community_tool", "get_architecture_overview_tool", "detect_changes_tool",
    "refactor_tool", "apply_refactor_tool", "generate_wiki_tool", "get_wiki_page_tool",
    "get_hub_nodes_tool", "get_bridge_nodes_tool", "get_knowledge_gaps_tool",
    "get_surprising_connections_tool", "get_suggested_questions_tool",
    "traverse_graph_tool", "list_repos_tool", "cross_repo_search_tool",
})

# query_graph_tool's predefined patterns (main.py query_graph_tool docstring).
REAL_PATTERNS = frozenset({
    "callers_of", "callees_of", "imports_of", "importers_of",
    "children_of", "tests_for", "inheritors_of", "file_summary",
})

_TOOL_RE = re.compile(r"\b([a-z][a-z0-9_]*_tool)\b")
_PATTERN_RE = re.compile(r'pattern\s*=\s*"([a-z_]+)"')


def _skill_text() -> str:
    parts = [p.read_text(encoding="utf-8") for p in SKILL_DIR.rglob("*.md")]
    # tool names also live in the worked example's verification.queries.
    example = json.loads(
        (SKILL_DIR / "examples" / "example_quiz.json").read_text(encoding="utf-8")
    )
    for q in _all_questions(example):
        for query in q.get("verification", {}).get("queries", []):
            parts.append(query.get("tool", ""))
    return "\n".join(parts)


def _all_questions(artifact: dict) -> list[dict]:
    qs = list(artifact.get("questions", []))
    for drills in artifact.get("drill_questions", {}).values():
        qs.extend(drills)
    return qs


def test_skill_references_only_real_graph_tools() -> None:
    referenced = set(_TOOL_RE.findall(_skill_text()))
    assert referenced, "expected the skill to reference at least one *_tool"
    phantom = referenced - REAL_TOOLS
    assert not phantom, (
        f"skill references code-review-graph tools that do not exist: {sorted(phantom)}"
    )


def test_skill_uses_only_valid_query_patterns() -> None:
    referenced = set(_PATTERN_RE.findall(_skill_text()))
    bad = referenced - REAL_PATTERNS
    assert not bad, f"skill uses invalid query_graph patterns: {sorted(bad)}"


def test_skill_question_defaults_match_mode_prompts() -> None:
    """Shared guidance and mode prompts must agree on total runner budgets."""
    skill = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert re.search(
        r"The default is 10\s+for `generate-diff` and `generate-path`, "
        r"and 15 for `generate-repo`",
        skill,
    )
    assert "drills can replace remaining" in skill
    assert "do not extend the budget" in skill

    expected_defaults = {
        "generate_diff.md": 10,
        "generate_path.md": 10,
        "generate_repo.md": 15,
    }
    for prompt_name, expected_default in expected_defaults.items():
        prompt = (SKILL_DIR / "prompts" / prompt_name).read_text(encoding="utf-8")
        match = re.search(r"`--questions N` \(default (\d+)", prompt)
        assert match, f"{prompt_name}: missing an explicit --questions default"
        assert int(match.group(1)) == expected_default


def test_bundled_skill_version_and_drill_contract_match_release() -> None:
    """Bundled generator metadata and example stay aligned with the package."""
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    package_version = pyproject["project"]["version"]
    skill = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert f"`generator.skill_version` = `{package_version}`" in skill

    example = json.loads(
        (SKILL_DIR / "examples" / "example_quiz.json").read_text(encoding="utf-8")
    )
    assert example["generator"]["skill_version"] == package_version
    topic_ids = {topic["id"] for topic in example["topics"]}
    drill_questions = example["drill_questions"]
    assert set(drill_questions) == topic_ids
    assert all(len(drill_questions[topic_id]) >= 2 for topic_id in topic_ids)
    for question in _all_questions(example):
        if question["type"] == "mc":
            explanation = question["answer"].get("explanation", "")
            assert re.search(r"\bline \d+\b", explanation), question["id"]


def test_example_blast_radius_uses_file_based_impact() -> None:
    """The impact tool is file-based; a baked `symbol` arg would be a TypeError."""
    example = json.loads(
        (SKILL_DIR / "examples" / "example_quiz.json").read_text(encoding="utf-8")
    )
    for q in _all_questions(example):
        for query in q.get("verification", {}).get("queries", []):
            if query.get("tool") == "get_impact_radius_tool":
                args = query.get("args", {})
                assert "symbol" not in args, f"{q['id']}: dead symbol-based impact arg"
                assert "changed_files" in args, f"{q['id']}: impact needs changed_files"
