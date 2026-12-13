"""PewPew's AI skills.

Skills come from two places:

* Built-in skills defined in this module (``BUILTIN_SKILLS``).
* YAML skill files under the repository's ``ai_skills/`` directory (see
  ``ai_skills/README.md`` for the schema). The directory can be moved with
  the ``AI_SKILLS_DIR`` setting / environment variable.

Precedence: a YAML skill whose ``name`` equals a built-in skill id
**overrides** the built-in skill, so skills can be tuned by editing YAML
without touching code. A YAML file that cannot be read, does not parse or is
missing required fields is logged as a warning and skipped; it never stops
the application from starting.
"""
from typing import Dict, Any, List, Optional
import logging
import os
import re
import yaml
from pathlib import Path

logger = logging.getLogger(__name__)


class AISkill:
    """Represents an AI skill with instructions and capabilities"""
    
    def __init__(
        self, 
        name: str, 
        description: str, 
        instructions: str, 
        use_cases: List[str],
        constraints: List[str],
        version: str = "1.0",
        category: Optional[str] = None,
        tools: Optional[List[str]] = None,
        keywords: Optional[List[str]] = None,
        skill_id: Optional[str] = None,
        source: str = "builtin",
    ):
        self.name = name
        self.description = description
        self.instructions = instructions
        self.use_cases = use_cases
        self.constraints = constraints
        self.version = version
        self.category = category
        self.tools = list(tools or [])
        self.keywords = list(keywords or [])
        self.skill_id = skill_id
        self.source = source
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the skill to a dictionary"""
        return {
            "name": self.name,
            "description": self.description,
            "instructions": self.instructions,
            "use_cases": self.use_cases,
            "constraints": self.constraints,
            "version": self.version,
            "id": self.skill_id,
            "category": self.category,
            "tools": self.tools,
            "keywords": self.keywords,
            "source": self.source,
        }

# Initial skills as defined in the requirements
EMAIL_DESIGN_FUNDAMENTALS = AISkill(
    name="Email Design Fundamentals",
    description="Core principles of email layout design, typography, visual hierarchy, spacing, color balance, alignment, and layout composition.",
    instructions="""
1. Prioritize visual hierarchy with clear headings and section separation
2. Use consistent spacing and padding between elements
3. Apply appropriate typography with readable fonts and sizes
4. Maintain color balance using the brand palette effectively
5. Ensure proper alignment of all elements for a clean, professional appearance
6. Create balanced layouts with appropriate white space
7. Focus on readability and scannability for email content
""",
    use_cases=[
        "Improving overall email layout",
        "Enhancing visual appeal",
        "Creating balanced compositions",
        "Applying consistent spacing"
    ],
    constraints=[
        "Must follow brand color guidelines",
        "Must maintain responsive design principles",
        "Should not exceed recommended email width (600px)",
        "Must be compatible with major email clients"
    ]
)

RESPONSIVE_EMAIL_DESIGN = AISkill(
    name="Responsive Email Design",
    description="Techniques for creating mobile-friendly email layouts with responsive images, appropriate button sizing, and stacking columns.",
    instructions="""
1. Design for mobile-first experience
2. Use appropriate button sizes (minimum 44px touch targets)
3. Implement responsive image sizing
4. Stack columns on mobile devices
5. Ensure proper spacing and padding on all devices
6. Test across different screen sizes and email clients
7. Use fluid layouts that adapt to container width
8. Optimize for touch interactions
""",
    use_cases=[
        "Making emails mobile-friendly",
        "Improving responsive layouts",
        "Optimizing touch interactions",
        "Adapting designs for different screen sizes"
    ],
    constraints=[
        "Must be compatible with major email clients",
        "Should use standard responsive techniques",
        "Must maintain brand consistency",
        "Should not compromise desktop experience"
    ]
)

EVENT_INVITATION_DESIGN = AISkill(
    name="Event Invitation Design",
    description="Specialized design principles for event-focused emails with hero sections, date presentation, registration CTAs, and sponsor placement.",
    instructions="""
1. Create compelling hero sections with event branding
2. Clearly present event dates, times, and venues
3. Design prominent registration call-to-action buttons
4. Effectively showcase speakers or special guests
5. Strategically place sponsor logos and information
6. Include essential event details in a scannable format
7. Use excitement-inducing visuals and copy
8. Create urgency with early bird deadlines or limited capacity
""",
    use_cases=[
        "Creating event announcements",
        "Designing registration pages",
        "Showcasing event details",
        "Placing sponsor information"
    ],
    constraints=[
        "Must include all essential event information",
        "Should prioritize registration conversion",
        "Must be accessible to all users",
        "Should follow brand guidelines"
    ]
)

NEWSLETTER_DESIGN = AISkill(
    name="Newsletter Design",
    description="Design principles for newsletters with proper content hierarchy, multiple sections, readability, and article presentation.",
    instructions="""
1. Structure content with clear hierarchy
2. Organize multiple content sections logically
3. Enhance readability with appropriate typography
4. Present articles with featured images and teasers
5. Include clear section headers and dividers
6. Balance text and visual elements
7. Create scannable content with bullet points and lists
8. Design effective newsletter headers and footers
""",
    use_cases=[
        "Creating regular newsletters",
        "Organizing content sections",
        "Improving content readability",
        "Presenting multiple articles"
    ],
    constraints=[
        "Must maintain consistent branding",
        "Should be easy to scan quickly",
        "Must be accessible to all users",
        "Should encourage engagement with content"
    ]
)

SPONSORSHIP_OUTREACH = AISkill(
    name="Sponsorship Outreach",
    description="Professional communication techniques for sponsorship emails with value propositions, clear CTAs, and appropriate information hierarchy.",
    instructions="""
1. Communicate value proposition clearly and concisely
2. Design professional tone and presentation
3. Create clear call-to-action pathways
4. Structure information with appropriate hierarchy
5. Highlight benefits and return on investment
6. Include relevant statistics and credibility markers
7. Make contact information prominent and accessible
8. Follow industry-standard sponsorship outreach practices
""",
    use_cases=[
        "Creating sponsorship proposals",
        "Crafting professional outreach emails",
        "Presenting value propositions",
        "Designing clear CTAs"
    ],
    constraints=[
        "Must maintain professional tone",
        "Should be persuasive but not pushy",
        "Must include clear contact information",
        "Should highlight concrete benefits"
    ]
)

PROFESSIONAL_EMAIL_WRITING = AISkill(
    name="Professional Email Writing",
    description="Techniques for professional email copywriting, including subject lines, preheaders, concise copy, tone adjustment, and clear communication.",
    instructions="""
1. Craft compelling subject lines that increase open rates
2. Write informative preheaders that entice readers
3. Create concise copy that communicates effectively
4. Adjust tone to match audience and purpose
5. Ensure clear communication of key messages
6. Use action-oriented language
7. Minimize jargon and complex terminology
8. Proofread for grammar and spelling errors
""",
    use_cases=[
        "Writing subject lines",
        "Creating engaging preheaders",
        "Crafting concise copy",
        "Adjusting communication tone"
    ],
    constraints=[
        "Must be clear and actionable",
        "Should avoid excessive promotional language",
        "Must be proofread for errors",
        "Should be appropriate for the target audience"
    ]
)

BRAND_CONSISTENCY = AISkill(
    name="Brand Consistency",
    description="Principles for maintaining brand identity in emails, including color usage, typography, logo placement, tone, and footer standards.",
    instructions="""
1. Apply brand colors consistently throughout the email
2. Use brand-approved typography and font pairings
3. Place logos according to brand guidelines
4. Maintain consistent tone of voice
5. Follow footer standards with required information
6. Ensure all visual elements align with brand identity
7. Apply branded button styles and interactive elements
8. Maintain brand personality in copywriting
""",
    use_cases=[
        "Ensuring brand-aligned designs",
        "Applying brand colors and fonts",
        "Placing logos appropriately",
        "Maintaining tone consistency"
    ],
    constraints=[
        "Must strictly follow brand guidelines",
        "Should not deviate from established brand identity",
        "Must include required legal/compliance information",
        "Should reflect brand personality accurately"
    ]
)

EMAIL_ACCESSIBILITY = AISkill(
    name="Email Accessibility",
    description="Accessibility best practices for emails, including alt text, semantic structure, readability, contrast, and accessible links/buttons.",
    instructions="""
1. Provide descriptive alt text for all images
2. Create semantic structure with proper heading hierarchy
3. Maintain high contrast ratios for text and backgrounds
4. Ensure readable font sizes and line heights
5. Design accessible links and buttons with clear labels
6. Use ARIA attributes where appropriate
7. Provide text alternatives for visual content
8. Test with screen readers and accessibility tools
""",
    use_cases=[
        "Improving email accessibility",
        "Adding alt text to images",
        "Structuring content semantically",
        "Ensuring adequate contrast"
    ],
    constraints=[
        "Must meet WCAG accessibility standards",
        "Should be compatible with assistive technologies",
        "Must not compromise visual design",
        "Should follow email accessibility best practices"
    ]
)

# Built-in skills, keyed by skill id
BUILTIN_SKILLS: Dict[str, AISkill] = {
    "email_design_fundamentals": EMAIL_DESIGN_FUNDAMENTALS,
    "responsive_email_design": RESPONSIVE_EMAIL_DESIGN,
    "event_invitation_design": EVENT_INVITATION_DESIGN,
    "newsletter_design": NEWSLETTER_DESIGN,
    "sponsorship_outreach": SPONSORSHIP_OUTREACH,
    "professional_email_writing": PROFESSIONAL_EMAIL_WRITING,
    "brand_consistency": BRAND_CONSISTENCY,
    "email_accessibility": EMAIL_ACCESSIBILITY
}

# Words that select each built-in skill. Built-in keywords match anywhere in
# the request (plain substring match), exactly as the original selector did.
BUILTIN_SKILL_KEYWORDS: Dict[str, List[str]] = {
    "email_design_fundamentals": ["design", "layout", "visual", "aesthetic"],
    "responsive_email_design": ["design", "layout", "visual", "aesthetic"],
    "event_invitation_design": ["event", "hackathon", "conference", "workshop"],
    "newsletter_design": ["newsletter"],
    "sponsorship_outreach": ["sponsor", "partnership", "collaboration"],
    "professional_email_writing": ["write", "copy", "text", "content"],
    "brand_consistency": ["brand"],
    "email_accessibility": ["accessibility", "accessible", "screen reader"],
}

for _skill_id, _skill in BUILTIN_SKILLS.items():
    _skill.skill_id = _skill_id
    _skill.keywords = list(BUILTIN_SKILL_KEYWORDS.get(_skill_id, []))

# This skill is always part of the selection
ALWAYS_INCLUDED_SKILL_ID = "email_design_fundamentals"

# ---------------------------------------------------------------------------
# YAML skills
# ---------------------------------------------------------------------------

# backend/app/ai/skills.py -> repository root is three levels above app/ai
DEFAULT_SKILLS_DIR = Path(__file__).resolve().parents[3] / "ai_skills"
SKILLS_DIR_ENV_VAR = "AI_SKILLS_DIR"

REQUIRED_FIELDS = ("name", "description", "instructions")
LIST_FIELDS = ("use_cases", "constraints", "tools", "keywords")
SKILL_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


class SkillValidationError(ValueError):
    """Raised when a YAML skill file does not match the skill schema"""


def resolve_skills_dir() -> Path:
    """Where to look for YAML skills: AI_SKILLS_DIR if set, else ai_skills/ in the repo"""
    configured = os.environ.get(SKILLS_DIR_ENV_VAR)
    if not configured:
        try:
            from app.core.config import settings
            configured = getattr(settings, SKILLS_DIR_ENV_VAR, None)
        except Exception:  # pragma: no cover - settings are optional here
            configured = None
    return Path(configured).expanduser() if configured else DEFAULT_SKILLS_DIR


def _as_string_list(value: Any, field: str) -> List[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise SkillValidationError(f"'{field}' must be a list of strings")
    return [v.strip() for v in value if v.strip()]


def skill_from_yaml_data(
    data: Any,
    source: str = "yaml",
    default_category: Optional[str] = None,
) -> AISkill:
    """Validate one parsed YAML document and turn it into an AISkill"""
    if not isinstance(data, dict):
        raise SkillValidationError("a skill file must be a single YAML mapping")

    missing = [f for f in REQUIRED_FIELDS if not isinstance(data.get(f), str) or not data[f].strip()]
    if missing:
        raise SkillValidationError(f"missing or empty required field(s): {', '.join(missing)}")

    skill_id = data["name"].strip()
    if not SKILL_ID_PATTERN.match(skill_id):
        raise SkillValidationError(
            f"'name' must be lowercase letters, digits and underscores, got {skill_id!r}"
        )

    lists = {field: _as_string_list(data.get(field), field) for field in LIST_FIELDS}

    display_name = data.get("display_name")
    if display_name is not None and not isinstance(display_name, str):
        raise SkillValidationError("'display_name' must be a string")
    category = data.get("category", default_category)
    if category is not None and not isinstance(category, str):
        raise SkillValidationError("'category' must be a string")

    return AISkill(
        name=(display_name or skill_id.replace("_", " ").title()).strip(),
        description=data["description"].strip(),
        instructions=data["instructions"].strip(),
        use_cases=lists["use_cases"],
        constraints=lists["constraints"],
        version=str(data.get("version", "1.0")),
        category=category,
        tools=lists["tools"],
        keywords=[k.lower() for k in lists["keywords"]],
        skill_id=skill_id,
        source=source,
    )


def load_yaml_skills(skills_dir: Optional[Path] = None) -> Dict[str, AISkill]:
    """
    Load every ``*.yaml`` / ``*.yml`` skill under ``skills_dir`` (recursively).

    Files that fail to read, parse or validate are logged and skipped. When two
    files declare the same ``name``, the first one in path order wins.
    """
    explicit = skills_dir is not None or bool(os.environ.get(SKILLS_DIR_ENV_VAR))
    root = Path(skills_dir) if skills_dir is not None else resolve_skills_dir()
    if not root.is_dir():
        log = logger.warning if explicit else logger.info
        log("AI skills directory %s not found; using built-in skills only", root)
        return {}

    skills: Dict[str, AISkill] = {}
    paths = sorted(set(root.rglob("*.yaml")) | set(root.rglob("*.yml")))
    for path in paths:
        try:
            relative = path.relative_to(root)
            default_category = relative.parts[0] if len(relative.parts) > 1 else None
            with path.open("r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh)
            skill = skill_from_yaml_data(
                data, source=f"yaml:{relative.as_posix()}", default_category=default_category
            )
        except Exception as exc:  # never let one bad file break startup
            logger.warning("Skipping AI skill file %s: %s", path, exc)
            continue

        if skill.skill_id in skills:
            logger.warning(
                "Skipping AI skill file %s: skill %r is already defined in %s",
                path, skill.skill_id, skills[skill.skill_id].source,
            )
            continue
        skills[skill.skill_id] = skill
    return skills


def build_skills_registry(skills_dir: Optional[Path] = None) -> Dict[str, AISkill]:
    """Built-in skills merged with YAML skills (YAML overrides a built-in with the same id)"""
    registry: Dict[str, AISkill] = dict(BUILTIN_SKILLS)
    for skill_id, skill in load_yaml_skills(skills_dir).items():
        if skill_id in registry:
            logger.info("YAML skill %r (%s) overrides the built-in skill", skill_id, skill.source)
            if not skill.keywords:
                skill.keywords = list(registry[skill_id].keywords)
        registry[skill_id] = skill
    return registry


# Registry of all available skills
SKILLS_REGISTRY: Dict[str, AISkill] = build_skills_registry()


def reload_skills(skills_dir: Optional[Path] = None) -> Dict[str, AISkill]:
    """Re-read the YAML skills (e.g. after editing them) and return the registry"""
    fresh = build_skills_registry(skills_dir)
    SKILLS_REGISTRY.clear()
    SKILLS_REGISTRY.update(fresh)
    return SKILLS_REGISTRY


def get_skill(skill_id: str) -> Optional[AISkill]:
    """Get a skill by its ID"""
    return SKILLS_REGISTRY.get(skill_id)

def get_all_skills() -> Dict[str, AISkill]:
    """Get all available skills"""
    return SKILLS_REGISTRY


def _skill_matches(skill: AISkill, request_lower: str) -> bool:
    if skill.source == "builtin":
        return any(keyword in request_lower for keyword in skill.keywords)
    # YAML keywords must start at a word boundary so "subject" matches
    # "subject lines" but "brand" does not match "firebrand".
    return any(
        re.search(r"(?<![a-z0-9])" + re.escape(keyword), request_lower)
        for keyword in skill.keywords
    )


def select_relevant_skills(
    user_request: str,
    project_context: Dict[str, Any],
    registry: Optional[Dict[str, AISkill]] = None,
) -> List[AISkill]:
    """
    Select relevant skills based on user request and project context.
    
    Each skill (built-in or YAML) is selected when one of its keywords appears
    in the request. The design fundamentals skill is always included.
    """
    skills = SKILLS_REGISTRY if registry is None else registry
    request_lower = (user_request or "").lower()

    relevant_skills = [
        skill for skill in skills.values() if skill.keywords and _skill_matches(skill, request_lower)
    ]

    # Always include fundamentals
    fundamentals = skills.get(ALWAYS_INCLUDED_SKILL_ID)
    if fundamentals is not None and fundamentals not in relevant_skills:
        relevant_skills.append(fundamentals)
    
    return relevant_skills
