"""Tests for PewPew's skill registry: built-in skills plus YAML skills in ai_skills/."""
import json
import logging
from pathlib import Path

import pytest
import yaml

from app.ai import skills as skills_module
from app.ai.skills import (
    AISkill,
    BUILTIN_SKILLS,
    DEFAULT_SKILLS_DIR,
    SkillValidationError,
    build_skills_registry,
    get_all_skills,
    load_yaml_skills,
    select_relevant_skills,
    skill_from_yaml_data,
)

REPO_SKILLS_DIR = Path(__file__).resolve().parents[2] / "ai_skills"
YAML_FILES = sorted(REPO_SKILLS_DIR.rglob("*.yaml"))
NEW_SKILL_IDS = {"accessibility_reviewer", "subject_line_writer", "deliverability_guard"}
ORIGINAL_YAML_IDS = {"email_architect", "visual_hierarchy_expert", "brand_consistency_checker"}

VALID_SKILL = """
name: "demo_skill"
description: "A demo skill."
version: "1.0"
instructions: |
  1. Do the thing.
keywords:
  - "demo"
"""


def test_default_skills_dir_points_at_repo_ai_skills():
    assert DEFAULT_SKILLS_DIR == REPO_SKILLS_DIR
    assert YAML_FILES, "expected YAML skill files in ai_skills/"


@pytest.mark.parametrize("path", YAML_FILES, ids=lambda p: p.relative_to(REPO_SKILLS_DIR).as_posix())
def test_every_yaml_skill_parses_and_validates(path):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    skill = skill_from_yaml_data(data)
    assert isinstance(skill, AISkill)
    assert skill.skill_id == path.stem
    assert skill.category == path.parent.name
    assert skill.instructions and skill.use_cases and skill.constraints and skill.tools
    assert skill.keywords, "YAML skills need keywords so select_relevant_skills can pick them"


def test_registry_json_matches_yaml_files():
    registry = json.loads((REPO_SKILLS_DIR / "registry.json").read_text(encoding="utf-8"))
    entries = {entry["name"]: entry for entry in registry["skills"]}
    on_disk = {p.relative_to(REPO_SKILLS_DIR).as_posix() for p in YAML_FILES}
    assert {entry["file"] for entry in entries.values()} == on_disk
    for name, entry in entries.items():
        data = yaml.safe_load((REPO_SKILLS_DIR / entry["file"]).read_text(encoding="utf-8"))
        assert data["name"] == name
        assert data["category"] == entry["category"]
        assert str(data["version"]) == entry["version"]


def test_load_yaml_skills_loads_every_repo_file():
    loaded = load_yaml_skills(REPO_SKILLS_DIR)
    assert set(loaded) == {p.stem for p in YAML_FILES}
    assert NEW_SKILL_IDS | ORIGINAL_YAML_IDS <= set(loaded)
    assert all(skill.source.startswith("yaml:") for skill in loaded.values())


def test_registry_includes_builtin_and_yaml_skills():
    registry = get_all_skills()
    assert set(BUILTIN_SKILLS) <= set(registry)
    assert NEW_SKILL_IDS | ORIGINAL_YAML_IDS <= set(registry)
    # The API serialises every skill with to_dict()
    for skill_id, skill in registry.items():
        as_dict = skill.to_dict()
        assert as_dict["id"] == skill_id
        assert as_dict["name"] and as_dict["description"]


def test_broken_yaml_is_skipped_without_raising(tmp_path, caplog):
    (tmp_path / "good").mkdir()
    (tmp_path / "good" / "demo_skill.yaml").write_text(VALID_SKILL, encoding="utf-8")
    (tmp_path / "broken_syntax.yaml").write_text("name: [unclosed\n  - : :", encoding="utf-8")
    (tmp_path / "two_docs.yaml").write_text(VALID_SKILL + "\n---\nname: other\n", encoding="utf-8")
    (tmp_path / "missing_fields.yaml").write_text('name: "no_instructions"\n', encoding="utf-8")
    (tmp_path / "bad_name.yaml").write_text(VALID_SKILL.replace("demo_skill", "Bad Name"), encoding="utf-8")
    (tmp_path / "not_a_mapping.yaml").write_text("- just\n- a list\n", encoding="utf-8")
    (tmp_path / "bad_list.yaml").write_text(
        VALID_SKILL.replace("demo_skill", "bad_list") + "use_cases: 42\n", encoding="utf-8"
    )
    (tmp_path / "not_utf8.yaml").write_bytes(b"\xff\xfe\x00bad")

    with caplog.at_level(logging.WARNING, logger="app.ai.skills"):
        loaded = load_yaml_skills(tmp_path)
        registry = build_skills_registry(tmp_path)

    assert set(loaded) == {"demo_skill"}
    assert loaded["demo_skill"].category == "good"
    assert loaded["demo_skill"].name == "Demo Skill"
    assert set(BUILTIN_SKILLS) | {"demo_skill"} == set(registry)
    skipped = [r for r in caplog.records if "Skipping AI skill file" in r.getMessage()]
    assert len(skipped) >= 7


def test_missing_skills_dir_falls_back_to_builtins(tmp_path):
    registry = build_skills_registry(tmp_path / "does_not_exist")
    assert set(registry) == set(BUILTIN_SKILLS)


def test_skills_dir_can_be_set_with_env_var(tmp_path, monkeypatch):
    (tmp_path / "demo_skill.yaml").write_text(VALID_SKILL, encoding="utf-8")
    monkeypatch.setenv("AI_SKILLS_DIR", str(tmp_path))
    assert set(load_yaml_skills()) == {"demo_skill"}


def test_yaml_skill_overrides_builtin_with_same_id(tmp_path):
    (tmp_path / "brand_consistency.yaml").write_text(
        'name: "brand_consistency"\ndescription: "Custom."\ninstructions: "Use the brand."\n',
        encoding="utf-8",
    )
    registry = build_skills_registry(tmp_path)
    assert registry["brand_consistency"].description == "Custom."
    assert registry["brand_consistency"].source.startswith("yaml:")
    # Without its own keywords, the override keeps the built-in keywords
    selected = select_relevant_skills("check the brand colours", {}, registry=registry)
    assert registry["brand_consistency"] in selected
    # The built-in object itself is untouched
    assert BUILTIN_SKILLS["brand_consistency"].source == "builtin"


def test_duplicate_yaml_ids_keep_first_file(tmp_path):
    (tmp_path / "a.yaml").write_text(VALID_SKILL, encoding="utf-8")
    (tmp_path / "b.yaml").write_text(VALID_SKILL.replace("A demo skill.", "Second."), encoding="utf-8")
    loaded = load_yaml_skills(tmp_path)
    assert loaded["demo_skill"].description == "A demo skill."


def test_skill_from_yaml_data_rejects_invalid_documents():
    with pytest.raises(SkillValidationError):
        skill_from_yaml_data(None)
    with pytest.raises(SkillValidationError):
        skill_from_yaml_data({"name": "x_skill", "description": "", "instructions": "do"})
    with pytest.raises(SkillValidationError):
        skill_from_yaml_data({"name": "x_skill", "description": "d", "instructions": "i", "tools": "one"})


def _ids(skills):
    return [s.skill_id for s in skills]


def test_subject_line_request_selects_subject_line_writer():
    selected = _ids(select_relevant_skills("write a subject line for our newsletter", {}))
    assert "subject_line_writer" in selected
    # Built-in matches keep working alongside YAML skills
    assert "newsletter_design" in selected
    assert "professional_email_writing" in selected
    assert "email_design_fundamentals" in selected


@pytest.mark.parametrize(
    "request_text, expected",
    [
        ("Is this email accessible? Please add alt text", "accessibility_reviewer"),
        ("Will this campaign land in spam?", "deliverability_guard"),
        ("Why is Gmail clipping my newsletter", "deliverability_guard"),
        ("Give me A/B test subject lines", "subject_line_writer"),
        ("My email looks cluttered and hard to read", "visual_hierarchy_expert"),
        ("Flag any brand deviations", "brand_consistency_checker"),
        ("Create an email inviting students to our hackathon", "email_architect"),
    ],
)
def test_yaml_skills_are_selected_by_keywords(request_text, expected):
    assert expected in _ids(select_relevant_skills(request_text, {}))


def test_yaml_keywords_match_at_word_start_only():
    selected = _ids(select_relevant_skills("the firebrand speaker", {}))
    assert "brand_consistency_checker" not in selected


def test_fundamentals_always_included_once():
    selected = _ids(select_relevant_skills("hello", {}))
    assert selected == ["email_design_fundamentals"]
    design = _ids(select_relevant_skills("improve the design layout", {}))
    assert design.count("email_design_fundamentals") == 1
    assert "responsive_email_design" in design


def test_reload_skills_keeps_registry_object(tmp_path):
    registry = get_all_skills()
    try:
        (tmp_path / "demo_skill.yaml").write_text(VALID_SKILL, encoding="utf-8")
        reloaded = skills_module.reload_skills(tmp_path)
        assert reloaded is registry
        assert "demo_skill" in registry
        assert "subject_line_writer" not in registry
    finally:
        skills_module.reload_skills()
    assert "subject_line_writer" in get_all_skills()
