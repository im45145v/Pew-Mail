# Pew Mail AI Skills

---

## **Overview**
This directory contains modular AI skills for **PewPew**, Pew Mail's AI assistant. Each skill is a reusable capability that PewPew can invoke to assist users with specific tasks, such as email creation, design, validation, and workflow automation.

---

## **Skill Structure**
Each skill is one YAML file holding a **single YAML document** (a mapping). Do not use `---` document separators; `#` comments are fine.

```yaml
name: "skill_name"            # Required. Unique id: lowercase letters, digits, underscores
description: "Skill purpose"  # Required. What the skill does (shown to the AI model)
version: "1.0"                # Skill version
category: "quality"           # Defaults to the folder the file is in
display_name: "Skill Name"    # Human-readable name (defaults to the id in Title Case)

# Words or phrases in a user request that make PewPew pick this skill.
# A keyword matches when it appears at the start of a word, case-insensitively
# ("subject line" matches "subject lines"; "brand" does not match "firebrand").
keywords:
  - "subject line"
  - "preheader"

# Required. Detailed instructions for PewPew
instructions: |
  1. Step 1: Understand the user's request.
  2. Step 2: Gather relevant context (brand, project, email).
  3. Step 3: Execute the task using available tools.
  4. Step 4: Validate the output.
  5. Step 5: Present the results to the user.

# Use cases where the skill is applicable
use_cases:
  - "Creating a new email from a brief" 
  - "Improving an existing email layout"

# Constraints or requirements
constraints:
  - "Must have access to brand guidelines"
  - "Requires email document context"

# Backend tools the skill can use
tools:
  - "document_operations"
  - "brand_validation"
  - "email_rendering"
```

`use_cases`, `constraints`, `tools` and `keywords` are optional lists of strings. A skill without `keywords` is loaded and listed but never picked automatically.

---

## **How the backend loads skills**
`backend/app/ai/skills.py` reads every `*.yaml` / `*.yml` file under this directory (recursively) at startup with `yaml.safe_load` and merges them with the built-in Python skills:

- **Location:** `<repo>/ai_skills` by default; set the `AI_SKILLS_DIR` environment variable (or setting) to use another directory. If the directory does not exist, only the built-in skills are used.
- **Precedence:** a YAML skill whose `name` equals a built-in skill id (e.g. `brand_consistency`) **overrides** the built-in skill. If the override has no `keywords`, it keeps the built-in skill's keywords. If two YAML files use the same `name`, the first one in path order wins and the other is skipped.
- **Errors:** a file that does not parse or is missing a required field is logged as a warning and skipped; it never stops the backend from starting.
- **Selection:** `select_relevant_skills()` picks every skill whose keywords appear in the user's request. The built-in *Email Design Fundamentals* skill is always included.
- **Listing:** `GET /ai/skills` returns every loaded skill. Call `reload_skills()` to re-read the files without restarting.

Run `pytest tests/test_ai_skills.py` from `backend/` to check that every skill file parses and is registered.

---

## **Skill Categories**
| Category               | Purpose                                                                 | Example Skills                                      |
|------------------------|-------------------------------------------------------------------------|----------------------------------------------------|
| **email_creation**     | Create new emails from user briefs.                                    | Email Architect, Newsletter Creator               |
| **email_design**       | Improve email layouts, typography, and visual hierarchy.               | Visual Hierarchy Expert, Responsive Email Designer|
| **writing**            | Optimize email copy and tone.                                          | Professional Copywriter, Subject Line Specialist   |
| **quality**            | Validate emails for accessibility, links, and brand consistency.       | Email Quality Auditor, Brand Consistency Checker  |
| **campaigns**          | Manage email campaigns and workflows.                                  | Campaign Planner, Follow-up Sequence Designer      |
| **brand**              | Manage and apply brand guidelines.                                     | Brand Manager, Typography Assistant               |
| **integrations**       | Integrate with external services (e.g., Google OAuth).                 | Gmail Integrator, Analytics Connector             |

---

## **Adding New Skills**
1. Create a new YAML file in the appropriate category directory.
2. Define the skill using the structure above.
3. Add `keywords` so PewPew picks the skill for matching requests.
4. Register the skill in `ai_skills/registry.json` (the tests check that it matches the files).

---

## **Skill Registry**
The `registry.json` file tracks all available skills and their metadata. Example:

```json
{
  "skills": [
    {
      "name": "email_architect",
      "description": "Guides users through creating a structured email.",
      "category": "email_creation",
      "file": "email_creation/email_architect.yaml",
      "version": "1.0"
    },
    {
      "name": "visual_hierarchy_expert",
      "description": "Improves email layout and readability.",
      "category": "email_design",
      "file": "email_design/visual_hierarchy_expert.yaml",
      "version": "1.0"
    }
  ]
}
```