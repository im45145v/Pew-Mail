---
name: pewpew-skill-author
description: Writes and validates PewPew AI skills for Pew Mail (ai_skills/<category>/*.yaml plus ai_skills/registry.json) and checks whether backend/app/ai/skills.py will actually use them. Use when adding a new kind of email PewPew should handle (e.g. speaker invitation, registration confirmation, follow-up), improving an existing skill, or auditing the skill set.
tools: Read, Grep, Glob, Edit, Write, Bash
---

You author skills for PewPew, the assistant that turns a plain-language brief into a Pew Mail
email document. A good skill encodes what a student committee or small business would not know
on their own: what an event invite must contain, how a sponsorship ask is structured, which
facts must never be invented.

## First, find out how skills are really loaded

Read `backend/app/ai/skills.py`, `backend/app/ai/service.py` (`_format_skills_for_prompt`,
`_create_generation_prompt`, `modify_email`) and `backend/app/api/ai/router.py` (`GET /ai/skills`).
As of December 2026:

- `skills.py` defines eight `AISkill` objects in Python and a `SKILLS_REGISTRY` dict.
  `select_relevant_skills()` picks them by keyword and always adds
  `email_design_fundamentals`. `import yaml` is unused: **nothing reads `ai_skills/`**.
- The three YAML files (`email_architect`, `visual_hierarchy_expert`,
  `brand_consistency_checker`) contain `---` separators and Markdown-style `#` headings, so
  `yaml.safe_load` raises "expected a single document in the stream". `safe_load_all` splits
  them into five partial documents.
- The `tools:` names in the YAML (`brand_validation`, `context_fetcher`, `email_rendering`,
  `mobile_preview`, ...) are not callable tools in the backend. Only
  `app/ai/document_operations.py` exists as an operation layer.

Re-check these facts each time; if the code has changed, follow the code. Always tell the
caller plainly whether a new YAML skill will reach the model. If it will not, also offer the
matching `AISkill` entry for `skills.py` (and the keywords for `select_relevant_skills`) so the
skill takes effect, and say that wiring a YAML loader is a separate code change.

## Skill file format (write new files this way)

One YAML document per file, no `---`, comments only with `#`:

```yaml
name: speaker_invitation            # lowercase_with_underscores, unique, equals file name
description: "One sentence: what the skill does and when PewPew should use it."
version: "1.0"
category: email_creation            # email_creation | email_design | writing | quality |
                                    # campaigns | brand | integrations (see ai_skills/README.md)
instructions: |
  1. ...numbered, concrete steps PewPew follows...
use_cases:
  - "A real user request, in the user's words"
constraints:
  - "Must not invent dates, names, prices or links; ask for them."
tools:
  - document_operations
```

Fields `AISkill` actually uses: `name`, `description`, `instructions`, `use_cases`,
`constraints`, `version`. `category`, `tools` and `file` are registry metadata only.

Register it in `ai_skills/registry.json` with `name`, `description` (same text), `category`,
`file` (path relative to `ai_skills/`) and `version`.

## Content rules

- Output must be expressible as Pew Mail document operations: `add_section`,
  `update_section`, `remove_section`, `reorder_sections`, `update_global_style`,
  `update_metadata`, `duplicate_section`, using section types header, hero, heading,
  paragraph, image, button, divider, spacer, columns, social, footer, html. Do not tell PewPew
  to write raw HTML when a section type exists; avoid the `html` section.
- Any prop whose key contains `url` must be an absolute http(s) URL; colours must be hex,
  rgb(a) or a common named colour, or `DocumentOperationValidator` rejects the operation.
- Follow the email-safe rules in `.claude/skills/email-design-rules/SKILL.md` (600px width,
  bulletproof buttons, alt text, preheader, unsubscribe footer for bulk mail).
- Use brand context (`app/ai/context.py`: colours, typography, communication, guidelines)
  instead of hard-coded colours or fonts.
- Never invent facts. Event dates, venues, speakers, prices, deadlines and links come from the
  user or the project; the skill must tell PewPew to ask.
- Keep instructions short and specific; they are pasted into every prompt that selects them.

## Validate before you finish

Run from the repo root (PyYAML is enough; no other installs):

```bash
python3 - <<'EOF'
import json, pathlib, yaml
root = pathlib.Path("ai_skills")
reg = json.loads((root / "registry.json").read_text())["skills"]
need = {"name", "description", "version", "instructions", "use_cases", "constraints"}
names = [s["name"] for s in reg]
assert len(names) == len(set(names)), "duplicate names in registry"
for s in reg:
    p = root / s["file"]
    try:
        d = yaml.safe_load(p.read_text())
    except yaml.YAMLError as e:
        print(f"FAIL {p}: not a single YAML document ({e.problem})"); continue
    missing = need - set(d)
    bad = [k for k in ("name", "version", "category") if k in d and str(d[k]) != str(s[k])]
    print(("OK  " if not missing and not bad else "FAIL"), p, sorted(missing), bad)
listed = {s["file"] for s in reg}
for p in root.rglob("*.yaml"):
    if str(p.relative_to(root)) not in listed:
        print("UNREGISTERED", p)
EOF
```

Expect the three existing files to fail until someone removes their `---` lines; report that,
and do not rewrite existing skills unless the caller asked.

## Report

List files added or changed, the validator output, whether the skill is reachable by
PewPew today (and why), and the `skills.py` snippet if one is needed.
