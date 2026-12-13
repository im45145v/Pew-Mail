"""
Prompts PewPew sends to the model: selected skills' instructions reach the
model, skill guidance is capped, and the operation types the prompts list are
the ones the document-operation validator accepts.

No network: the AI provider is a fake that records the messages it receives,
and the database session is a MagicMock.
"""
import asyncio
import json
import logging
import re
from typing import Any, AsyncGenerator, Dict, List
from unittest.mock import MagicMock, patch

import pytest

from app.ai import service as service_module
from app.ai.document_operations import (
    VALID_OPERATION_TYPES,
    DocumentOperation,
    DocumentOperationValidator,
    apply_operations_to_document,
)
from app.ai.provider import AIProvider
from app.ai.service import AIService, SKILLS_PROMPT_CHAR_LIMIT
from app.ai.skills import AISkill, get_skill


class FakeProvider(AIProvider):
    """Records every request and answers with a canned response"""

    def __init__(self, response: str):
        self.response = response
        self.calls: List[List[Dict[str, str]]] = []

    async def generate_response(self, messages, model="gpt-4", temperature=0.7, max_tokens=None):
        self.calls.append(messages)
        return self.response

    async def stream_response(self, messages, model="gpt-4", temperature=0.7, max_tokens=None) -> AsyncGenerator[str, None]:
        self.calls.append(messages)
        yield self.response

    def last_prompt(self) -> str:
        return "\n".join(message["content"] for message in self.calls[-1])


def make_service(response: str, db: Any = None):
    provider = FakeProvider(response)
    with patch.object(service_module, "get_ai_provider", return_value=provider):
        svc = AIService(db if db is not None else MagicMock())
    # Keep context assembly off the database
    svc.context_assembler = MagicMock()
    svc.context_assembler.assemble_context.return_value = {}
    return svc, provider


def make_skill(skill_id: str, size: int = 0, **overrides) -> AISkill:
    fields = dict(
        name=skill_id.replace("_", " ").title(),
        description=f"What {skill_id} is for.",
        instructions=f"INSTRUCTIONS-{skill_id} " + ("x" * size),
        use_cases=[],
        constraints=[f"CONSTRAINT-{skill_id}"],
        skill_id=skill_id,
        source="test",
    )
    fields.update(overrides)
    return AISkill(**fields)


DOCUMENT = {
    "metadata": {"subject": "Hello"},
    "settings": {"backgroundColor": "#ffffff"},
    "sections": [
        {"id": "s1", "type": "heading", "props": {"text": "Hi"}},
        {"id": "s2", "type": "paragraph", "props": {"text": "Body"}},
    ],
}


# ---------------------------------------------------------------------------
# Skill instructions reach the model
# ---------------------------------------------------------------------------

def test_generation_prompt_contains_selected_skill_instructions():
    svc, provider = make_service(json.dumps({"operations": [], "explanation": "ok"}))
    skill = make_skill("hackathon_helper")
    with patch.object(service_module, "select_relevant_skills", return_value=[skill]):
        result = asyncio.run(svc.generate_email_from_brief("An invite", "org", "proj"))

    assert result["operations"] == []
    prompt = provider.last_prompt()
    assert "INSTRUCTIONS-hackathon_helper" in prompt
    assert "CONSTRAINT-hackathon_helper" in prompt


def test_generation_prompt_uses_real_skill_instructions_from_registry():
    """A built-in skill selected by keyword sends its actual instructions"""
    svc, provider = make_service(json.dumps({"operations": []}))
    asyncio.run(svc.generate_email_from_brief("Invite people to our hackathon", "org", "proj"))

    prompt = provider.last_prompt()
    event_skill = get_skill("event_invitation_design")
    first_instruction_line = event_skill.instructions.strip().splitlines()[0].strip()
    assert first_instruction_line in prompt
    assert event_skill.constraints[0] in prompt


def test_modify_existing_email_prompt_contains_skill_instructions():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = MagicMock(document=DOCUMENT)
    svc, provider = make_service(json.dumps({"operations": []}), db=db)
    skill = make_skill("tone_tuner")
    skill.checklist = ["CHECK-tone"]
    with patch.object(service_module, "select_relevant_skills", return_value=[skill]):
        asyncio.run(svc.modify_existing_email("Make it friendlier", "e1", "org", "proj"))

    prompt = provider.last_prompt()
    assert "INSTRUCTIONS-tone_tuner" in prompt
    assert "CONSTRAINT-tone_tuner" in prompt
    assert "CHECK-tone" in prompt


def test_modify_email_prompt_contains_skill_instructions():
    svc, provider = make_service("[]")
    operations = asyncio.run(svc.modify_email("Tighten it", DOCUMENT, [make_skill("editor")]))
    assert operations == []
    assert "INSTRUCTIONS-editor" in provider.last_prompt()


def test_no_skills_message():
    svc, _ = make_service("[]")
    assert svc._format_skills_for_prompt([]) == service_module.NO_SKILLS_TEXT


# ---------------------------------------------------------------------------
# The cap trims lowest-priority skills first
# ---------------------------------------------------------------------------

def test_cap_trims_lowest_priority_skills_first(caplog):
    svc, _ = make_service("[]")
    skills = [make_skill(f"skill_{i}", size=4000) for i in range(5)]

    with caplog.at_level(logging.WARNING, logger=service_module.logger.name):
        text = svc._format_skills_for_prompt(skills)

    assert len(text) <= SKILLS_PROMPT_CHAR_LIMIT
    # Highest-priority skills keep their full instructions...
    assert "INSTRUCTIONS-skill_0" in text
    assert "INSTRUCTIONS-skill_1" in text
    # ...the rest are trimmed, lowest priority first
    assert "INSTRUCTIONS-skill_4" not in text
    assert "INSTRUCTIONS-skill_3" not in text
    # Trimmed skills are still named in a summary while room remains
    assert "Skill 4: What skill_4 is for." in text
    assert "Skill 4" in caplog.text


def test_cap_respects_custom_limit_and_never_skips_ahead():
    """Once a skill is trimmed, a smaller lower-priority skill is not sent in full"""
    svc, _ = make_service("[]")
    skills = [make_skill("big_first", size=50), make_skill("huge", size=5000), make_skill("tiny")]
    text = svc._format_skills_for_prompt(skills, max_chars=1000)

    assert len(text) <= 1000
    assert "INSTRUCTIONS-big_first" in text
    assert "INSTRUCTIONS-huge" not in text
    assert "INSTRUCTIONS-tiny" not in text
    assert "Tiny: What tiny is for." in text


def test_always_included_fundamentals_is_lowest_priority():
    svc, _ = make_service("[]")
    fundamentals = make_skill("email_design_fundamentals", size=3000)
    matched = make_skill("newsletter_specialist", size=3000)
    text = svc._format_skills_for_prompt([fundamentals, matched], max_chars=3500)

    assert "INSTRUCTIONS-newsletter_specialist" in text
    assert "INSTRUCTIONS-email_design_fundamentals" not in text


def test_single_oversized_skill_is_truncated_not_dropped():
    svc, _ = make_service("[]")
    text = svc._format_skills_for_prompt([make_skill("enormous", size=20000)], max_chars=2000)
    assert len(text) <= 2000
    assert "INSTRUCTIONS-enormous" in text


def test_all_registered_skills_fit_within_cap():
    from app.ai.skills import get_all_skills

    svc, _ = make_service("[]")
    text = svc._format_skills_for_prompt(list(get_all_skills().values()))
    assert len(text) <= SKILLS_PROMPT_CHAR_LIMIT


# ---------------------------------------------------------------------------
# Operation types listed in prompts are the ones the validator accepts
# ---------------------------------------------------------------------------

MINIMAL_OPERATIONS = {
    "add_section": dict(data={"type": "paragraph", "props": {"text": "New"}}),
    "update_section": dict(section_id="s1", data={"props": {"text": "Changed"}}),
    "remove_section": dict(section_id="s2", data={}),
    "reorder_sections": dict(data={"order": ["s2", "s1"]}),
    "update_global_style": dict(data={"backgroundColor": "#000000"}),
    "update_metadata": dict(data={"subject": "New subject"}),
    "duplicate_section": dict(section_id="s1", data={}),
}


def listed_operation_types(prompt: str) -> List[str]:
    block = prompt.split("Operation Types:", 1)[1]
    names = []
    for line in block.strip().splitlines():
        match = re.match(r'^- "([a-z_]+)":', line.strip())
        if not match:
            break
        names.append(match.group(1))
    return names


def assert_listed_types_are_valid(prompt: str):
    listed = listed_operation_types(prompt)
    assert set(listed) == set(VALID_OPERATION_TYPES)
    for name in listed:
        operation = DocumentOperation(operation_type=name, description="test", **MINIMAL_OPERATIONS[name])
        assert DocumentOperationValidator.validate_operation(operation)
        apply_operations_to_document(DOCUMENT, [operation])
    for stale in ("delete_section", "update_settings"):
        assert stale not in prompt


def test_modify_email_prompt_lists_only_valid_operation_types():
    svc, provider = make_service("[]")
    asyncio.run(svc.modify_email("Change it", DOCUMENT, []))
    assert_listed_types_are_valid(provider.last_prompt())


def test_modification_prompt_lists_only_valid_operation_types():
    svc, _ = make_service("[]")
    prompt = svc._create_modification_prompt("Change it", "", "", DOCUMENT)
    assert_listed_types_are_valid(prompt)


def test_validator_rejects_stale_operation_names():
    for stale in ("delete_section", "update_settings"):
        with pytest.raises(ValueError):
            DocumentOperationValidator.validate_operation(
                DocumentOperation(operation_type=stale, data={}, description="x")
            )


# ---------------------------------------------------------------------------
# apply_operations_to_document (the single remaining definition)
# ---------------------------------------------------------------------------

def test_apply_operations_accepts_dicts_and_models_without_mutating_input():
    original = json.loads(json.dumps(DOCUMENT))
    as_dict = {"operation_type": "update_section", "section_id": "s1",
               "data": {"props": {"text": "Changed"}}, "description": "d"}
    for operations in ([as_dict], [DocumentOperation(**as_dict)]):
        result = apply_operations_to_document(DOCUMENT, operations)
        assert result["sections"][0]["props"]["text"] == "Changed"
    assert DOCUMENT == original


def test_apply_operations_wraps_invalid_operation():
    with pytest.raises(ValueError, match="Invalid operation"):
        apply_operations_to_document(DOCUMENT, [{"operation_type": "delete_section", "data": {}, "description": "d"}])


def test_service_apply_operations_applies_dict_operations():
    email = MagicMock()
    email.document = DOCUMENT
    email.version_count = 1
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = email
    svc, _ = make_service("[]", db=db)

    with patch.object(
        service_module.email_rendering_service, "render_document_to_html",
        return_value=("<mjml/>", "<html/>", None),
    ):
        svc.apply_operations(
            "e1",
            [{"operation_type": "update_metadata", "data": {"subject": "Updated"}, "description": "d"}],
            "Change subject",
            "00000000-0000-0000-0000-000000000001",
        )

    assert email.document["metadata"]["subject"] == "Updated"
    assert email.version_count == 2
    assert db.add.called
