"""
SENSEI System Configuration - Single Source of Truth

All system-wide constants live here. Import from this file
rather than defining constants locally.
"""

# =============================================================================
# MASTERY CONFIGURATION
# =============================================================================

# The threshold score required across all dimensions for OPERATIONAL status
# Achieved via Mastery Exam at the end of a concept node
MASTERY_THRESHOLD = 0.95

# =============================================================================
# LEGACY DIMENSIONS (kept for backward compatibility with algebra_fundamentals)
# =============================================================================

# The original 6 dimensions — superseded by REASONING_MOVES
LEGACY_DIMENSIONS = [
    "mechanism_trace",
    "component_role",
    "transfer",
    "misconception_resistance",
    "solve",
    "build"
]

# Legacy display metadata (still needed for rendering old data)
LEGACY_DIMENSION_DISPLAY = {
    "mechanism_trace": {
        "label": "Mechanism Trace",
        "short": "Mech",
        "icon": "\U0001f52c",   # 🔬
        "key": "mechanism"
    },
    "component_role": {
        "label": "Component Role",
        "short": "Comp",
        "icon": "\U0001f9e9",   # 🧩
        "key": "component"
    },
    "transfer": {
        "label": "Transfer",
        "short": "Trans",
        "icon": "\U0001f504",   # 🔄
        "key": "transfer"
    },
    "misconception_resistance": {
        "label": "Misconception Resistance",
        "short": "Misc",
        "icon": "\U0001f6e1\ufe0f",   # 🛡️
        "key": "misconception"
    },
    "solve": {
        "label": "Solve",
        "short": "Solve",
        "icon": "\U0001f3af",   # 🎯
        "key": "solve"
    },
    "build": {
        "label": "Build",
        "short": "Build",
        "icon": "\U0001f527",   # 🔧
        "key": "build"
    }
}

# Backward-compat aliases
DIMENSIONS = LEGACY_DIMENSIONS
DIMENSION_DISPLAY = LEGACY_DIMENSION_DISPLAY

# =============================================================================
# REASONING MOVES — The primary measurement axis
# =============================================================================

# The 3 tiers of reasoning moves
REASONING_MOVE_TIERS = {
    "foundation": {
        "label": "Foundation",
        "description": "Understand how variables relate",
        "order": 1
    },
    "analysis": {
        "label": "Analysis",
        "description": "Reason about scale and constraints",
        "order": 2
    },
    "engineering": {
        "label": "Engineering",
        "description": "Evaluate models and transfer knowledge",
        "order": 3
    }
}

# The 5 reasoning moves (compressed from original 12)
REASONING_MOVES = [
    # Foundation tier
    "parametric_reasoning",
    # Analysis tier
    "scale_reasoning",
    "constraint_analysis",
    # Engineering tier
    "critical_evaluation",
    "transfer_and_scope",
]

# Migration map: old 12 move IDs → new 5 move IDs
# Used for migrating student records and library references
OLD_TO_NEW_MOVE_MAP = {
    # Foundation → parametric_reasoning
    "variable_isolation": "parametric_reasoning",
    "relationship_classification": "parametric_reasoning",
    "proportional_reasoning": "parametric_reasoning",
    # Analysis → scale_reasoning
    "oom_estimation": "scale_reasoning",
    "dominance": "scale_reasoning",
    # Analysis → constraint_analysis
    "binding_constraint": "constraint_analysis",
    "capacity_threshold": "constraint_analysis",
    # Engineering → critical_evaluation
    "tradeoff_analysis": "critical_evaluation",
    "anomaly_detection": "critical_evaluation",
    "falsification": "critical_evaluation",
    # Engineering → transfer_and_scope
    "analogical_transfer": "transfer_and_scope",
    "system_boundary": "transfer_and_scope",
}

# Display metadata for each reasoning move — frontend reads from /api/config
REASONING_MOVE_DISPLAY = {
    "parametric_reasoning": {
        "label": "Parametric Reasoning",
        "short": "Param",
        "icon": "\U0001f9ea",   # 🧪
        "tier": "foundation",
        "description": "Change X — what happens to Y, and by how much?"
    },
    "scale_reasoning": {
        "label": "Scale Reasoning",
        "short": "Scale",
        "icon": "\U0001f4cf",   # 📏
        "tier": "analysis",
        "description": "What dominates at this scale? Can I ignore small terms?"
    },
    "constraint_analysis": {
        "label": "Constraint Analysis",
        "short": "Constraint",
        "icon": "\u26d3\ufe0f",   # ⛓️
        "tier": "analysis",
        "description": "What's the tightest constraint? Where does behavior change?"
    },
    "critical_evaluation": {
        "label": "Critical Evaluation",
        "short": "Evaluate",
        "icon": "\U0001f50d",   # 🔍
        "tier": "engineering",
        "description": "Is this model right? What would break it? What's the cost?"
    },
    "transfer_and_scope": {
        "label": "Transfer & Scope",
        "short": "Transfer",
        "icon": "\U0001f310",   # 🌐
        "tier": "engineering",
        "description": "Where else does this apply? What am I modeling vs ignoring?"
    },
}

# Minimum distinct reasoning moves required per concept for OPERATIONAL
MIN_REASONING_MOVES_PER_CONCEPT = 3

# =============================================================================
# STATE MACHINE CONFIGURATION
# =============================================================================

# Valid states in order of progression
STATES = [
    "LOCKED",      # Prerequisites not met
    "AVAILABLE",   # Ready to learn
    "LEARNING",    # In progress
    "TESTING",     # All sub-topics done, validating reasoning moves
    "OPERATIONAL", # Fully mastered (all dims >= threshold)
    "UNSTABLE"     # Was operational but decay/gap detected
]

# State transition rules (current_state -> allowed_next_states)
STATE_TRANSITIONS = {
    "LOCKED": ["AVAILABLE"],
    "AVAILABLE": ["LEARNING"],
    "LEARNING": ["TESTING"],
    "TESTING": ["OPERATIONAL", "LEARNING"],  # Can go back if fails
    "OPERATIONAL": ["UNSTABLE"],
    "UNSTABLE": ["TESTING"]
}

# Display metadata for each state — frontend reads from /api/config
# All frontend state labels, icons, and CSS classes come from HERE.
STATE_DISPLAY = {
    "LOCKED":      {"label": "Locked",       "icon": "\U0001f512", "css": "locked"},       # 🔒
    "AVAILABLE":   {"label": "Available",    "icon": "\u25cb",     "css": "available"},     # ○
    "LEARNING":    {"label": "In Progress",  "icon": "\u25cf",     "css": "learning"},      # ●
    "TESTING":     {"label": "Testing",      "icon": "\u25c8",     "css": "testing"},       # ◈
    "OPERATIONAL": {"label": "Mastered",     "icon": "\u2713",     "css": "operational"},   # ✓
    "UNSTABLE":    {"label": "Needs Review", "icon": "\u26a0",     "css": "unstable"}       # ⚠
}

# =============================================================================
# GATE TYPES CONFIGURATION
# =============================================================================

# The 4 types of learning gates (checkpoints)
GATE_TYPES = [
    "ARTICULATE",   # Explain in your own words
    "TRANSFER",     # Apply to new context
    "BREAK_IT",     # What would make this fail?
    "TRACE"         # Walk through step by step
]

# =============================================================================
# RETENTION CONFIGURATION (SM-2 Algorithm)
# =============================================================================

# Initial ease factor for SM-2
INITIAL_EASE_FACTOR = 2.5

# Minimum ease factor (prevents intervals from getting too short)
MIN_EASE_FACTOR = 1.3

# Default review interval in days (first review)
DEFAULT_REVIEW_INTERVAL = 3

# Initial intervals in days [first review, second review]
INITIAL_INTERVALS = [1, 6]

# =============================================================================
# GAP DETECTION CONFIGURATION
# =============================================================================

# Gap severity thresholds
GAP_THRESHOLDS = {
    "critical": 0.40,   # Below this = critical gap
    "moderate": 0.60,   # Below this = moderate gap
    "minor": 0.95       # Below this = minor gap (same as mastery threshold)
}

# Gap resolution threshold — gaps are NOT resolved until score reaches this
# Lower than MASTERY_THRESHOLD (0.95): resolving a gap ≠ achieving mastery
GAP_RESOLUTION_THRESHOLD = 0.90

# =============================================================================
# INSPECTOR RULES CONFIGURATION (Validation)
# =============================================================================

# Required phases for a complete lesson
# Content phases are order-checked; GATE is presence-checked only (gates float between phases)
REQUIRED_PHASES = ["HOOK", "MECHANISM", "FORMALIZE", "VISUALIZE", "GATE", "CONNECT"]
CONTENT_PHASE_ORDER = ["HOOK", "MECHANISM", "FORMALIZE", "VISUALIZE", "CONNECT"]  # Order-enforced (no GATE)

# Required phases by lesson type
REQUIRED_PHASES_BY_TYPE = {
    "lesson": ["HOOK", "MECHANISM", "FORMALIZE", "VISUALIZE", "GATE", "CONNECT"],
    "remediation": ["MECHANISM", "GATE"],  # Focus on fixing understanding
    "review": ["GATE"],  # Just testing retention
    "exam": ["GATE", "CONNECT"]  # Mastery Exam: all gates, no teaching
}

# Gate count requirements
MIN_GATES = 3
MAX_GATES = 5

# Gate count by lesson type (min, max)
GATE_COUNT_BY_TYPE = {
    "lesson": (3, 5),
    "remediation": (1, 2),
    "review": (1, 2),
    "exam": (3, 5)  # Mastery Exam: tests all reasoning moves for the concept
}

# Required scripts for lesson functionality
REQUIRED_SCRIPTS = [
    "lesson.js",   # Phase navigation
    "gates.js",    # Gate response collection
    "sync.js"      # Server synchronization
]

# Required body attributes for tracking
REQUIRED_BODY_ATTRIBUTES = [
    "data-lesson-id",
    "data-sub-topic-id"
]

# Required HTML structure elements
REQUIRED_STRUCTURE = {
    "main_class": "lesson-content",
    "phase_container": "phase-container",
    "phase_content": "phase-content",
    "header_class": "phase-indicator",
    "nav_class": "lesson-nav"
}

# Forbidden visualization technologies (3D not allowed)
FORBIDDEN_VISUALIZATION = [
    "three.js",
    "THREE.",
    "WebGLRenderer",
    "webgl"
]

# =============================================================================
# CONTENT EXTRACTION RULES (Quarry + ContentInspector)
# =============================================================================

# Valid fragment types in the knowledge graph
FRAGMENT_TYPES = [
    "intuition",    # Conceptual understanding, big-picture
    "definition",   # Formal definitions and terminology
    "equation",     # Mathematical formulas (LaTeX)
    "derivation",   # Step-by-step proofs/reasoning
    "example"       # Concrete worked examples
]

# Valid fragment content formats
FRAGMENT_FORMATS = ["text", "latex"]

# Valid extraction methods (how a fragment was created from source)
EXTRACTION_METHODS = [
    "manual",           # Human wrote content from reading source
    "manual_rewrite",   # Human re-typed equation from visual inspection
    "auto_ocr",         # OCR extraction, not verified
    "auto_parse"        # Programmatic extraction from structured source
]

# Valid source types
SOURCE_TYPES = [
    "textbook_chapter",
    "paper",
    "lecture_notes",
    "online_course"
]

# Hard rules — BLOCK library admission if violated
CONTENT_HARD_RULES = {
    "fragment.id_format":        "Fragment ID must match pattern: {prefix}_{NNN} (e.g., scale_001)",
    "fragment.type_valid":       "Fragment type must be one of FRAGMENT_TYPES",
    "fragment.format_valid":     "Fragment format must be 'text' or 'latex'",
    "fragment.content_nonempty": "Fragment content must not be empty or whitespace",
    "fragment.source_reference": "Fragment must have a 'file' field referencing its source",
    "fragment.latex_valid":      "LaTeX fragments must not contain PDF extraction artifacts",
    "fragment.id_unique":        "Fragment ID must be unique within the node pool",
    "fragment.type_format_match":"Equation/derivation fragments must use 'latex' format",
    "subtopic.fragments_exist":  "All fragment IDs in sub-topic must exist in the node pool",
    "subtopic.dimensions_valid": "reasoning_moves_targeted (or legacy dimensions_targeted) must reference valid moves/dimensions",
    "subtopic.order_sequential": "Sub-topic order values must be sequential starting from 1",
    "subtopic.prereqs_valid":    "Sub-topic prerequisites must reference existing sub-topic IDs",
    "node.has_intuition":        "Node must have at least one 'intuition' fragment",
    "node.intuition_first":      "First fragment in pool must be type 'intuition'",
    "node.id_format":            "Node ID must be snake_case (lowercase, underscores only)",
    "node.layer_valid":          "Node layer must be a non-negative integer",
}

# Soft rules — WARN but allow admission
CONTENT_SOFT_RULES = {
    "fragment.source_page":      "Fragment should have source_page for traceability",
    "fragment.source_quote":     "Fragment should have source_quote for verification",
    "fragment.verified":         "Fragment should be marked as verified before admission",
    "node.example_count":        "Node should have at least 2 'example' fragments",
    "node.equation_location":    "Equation fragments should have a 'location' reference",
    "subtopic.reasoning_move_coverage": "Concept sub-topics should collectively target at least 3 distinct reasoning moves",
}

# Regex patterns that indicate mangled PDF/OCR extraction in LaTeX
LATEX_ARTIFACTS = [
    r"\\x[0-9a-f]{2}",           # Hex escape sequences
    r"\ufffd",                     # Unicode replacement character
    r"[^\x00-\x7f]{3,}",         # Long runs of non-ASCII (likely mojibake)
    r"\\[A-Z]{5,}",              # Overly long command names (OCR errors)
    r"\xc3[\x80-\xbf]{2,}",          # Common UTF-8 mojibake byte sequences
]

# =============================================================================
# COLLECTION RULES (Quarry Collection Tools)
# =============================================================================

# Access method routing: source format → how to access it
# The CollectionValidator enforces these — no trying WebFetch on a PDF, etc.
ACCESS_METHODS = {
    "local_pdf": {
        "tool": "Read",
        "chunk_size": 20,           # Max pages per read
        "description": "Read local PDF in page chunks via Read tool"
    },
    "web_page": {
        "tool": "WebFetch",
        "description": "Fetch web page content via WebFetch"
    },
    "local_text": {
        "tool": "Read",
        "description": "Read local text/markdown file"
    }
}

# URL pattern → access method routing (coded enforcement)
# If URL matches pattern, ONLY the specified method is allowed
URL_ACCESS_RULES = {
    r"\.pdf$": "local_pdf",         # PDFs must be local — WebFetch can't read binary
    r"\.pdf\?": "local_pdf",        # PDFs with query params too
    r"\.tex$": "local_text",        # LaTeX source files
    r"\.md$": "local_text",         # Markdown files
}

# Extraction templates: what MUST be collected per source type
# After collection, the CollectionValidator checks all required fields are filled
EXTRACTION_TEMPLATES = {
    "textbook_chapter": {
        "required_sections": [
            "sections",             # Chapter structure (headings found)
            "equations",            # Numbered equations with content
            "definitions",          # Key terms defined
            "examples",             # Worked examples
        ],
        "optional_sections": [
            "figures",              # Figure descriptions
            "tables",               # Table data
            "numerical_values",     # Specific measurements/constants
        ],
        "minimum_counts": {
            "equations": 3,
            "definitions": 2,
            "examples": 1,
        }
    },
    "paper": {
        "required_sections": [
            "methods",              # How they did it
            "key_results",          # What they found
            "equations",            # Mathematical relationships
            "design_parameters",    # Specific values used
        ],
        "optional_sections": [
            "figures",
            "tables",
            "comparisons",          # Comparisons to other work
        ],
        "minimum_counts": {
            "equations": 1,
            "key_results": 2,
            "design_parameters": 1,
        }
    },
    "lecture_notes": {
        "required_sections": [
            "concepts",             # Main ideas presented
            "equations",            # Key equations
            "relationships",        # Scaling relationships, comparisons
        ],
        "optional_sections": [
            "examples",
            "figures",
            "references",
        ],
        "minimum_counts": {
            "equations": 2,
            "concepts": 2,
        }
    },
    "online_course": {
        "required_sections": [
            "concepts",
            "equations",
        ],
        "optional_sections": [
            "examples",
            "exercises",
        ],
        "minimum_counts": {
            "concepts": 2,
        }
    }
}

# Collection record schema: the structured output format for a collection run
# Every collection MUST produce a record matching this structure
COLLECTION_RECORD_SCHEMA = {
    "source_id": "str (required)",
    "node_targets": "list[str] (required) — which nodes this collection feeds",
    "access_method": "str (required) — from ACCESS_METHODS",
    "pages_read": "list[str] (required) — page ranges read e.g. ['1-20', '21-30']",
    "sections": "list[{title, page}] (required)",
    "equations": "list[{id, content, page, context}] (required)",
    "definitions": "list[{term, content, page}] (required)",
    "examples": "list[{description, page}] (optional)",
    "figures": "list[{description, page}] (optional)",
    "tables": "list[{description, page}] (optional)",
    "numerical_values": "list[{quantity, value, unit, page}] (optional)",
    "key_results": "list[{finding, page}] (optional)",
    "design_parameters": "list[{parameter, value, unit, page}] (optional)",
    "methods": "list[{description, page}] (optional)",
    "relationships": "list[{description, page}] (optional)",
    "concepts": "list[{name, description, page}] (optional)",
    "raw_notes": "str (optional) — freeform notes during collection",
}

# Completeness requirements: minimum fragment types per node
# After candidates are built, the completeness checker enforces these
NODE_COMPLETENESS_REQUIREMENTS = {
    "min_fragment_types": 3,        # Must have at least 3 of 5 types
    "required_types": ["intuition", "equation"],  # These types are always required
    "min_total_fragments": 8,       # Minimum fragments per node
    "min_sources": 1,               # Minimum distinct sources referenced
}

# Hard rules for collection validation (block storage of collection record)
COLLECTION_HARD_RULES = {
    "collection.source_registered":  "Source must be registered in sources.json before collection",
    "collection.access_method_valid":"Access method must match source format (no WebFetch on PDFs)",
    "collection.pages_read":         "At least one page range must be recorded",
    "collection.required_sections":  "All required sections for source type must be present",
    "collection.minimum_counts":     "Required sections must meet minimum item counts",
    "collection.equations_have_content": "Every equation entry must have non-empty content",
    "collection.definitions_have_content":"Every definition entry must have non-empty content",
}

# =============================================================================
# LAYER CONFIGURATION (Single source of truth for layer names)
# =============================================================================

# Layer names and descriptions — ALL frontend code reads from /api/config
# To change layers: edit HERE, restart server. Frontend adapts automatically.
LAYER_NAMES = {
    # Empty by default — populated when the student builds their knowledge graph.
    # Example for a music theory curriculum:
    #   0: {"name": "Foundations", "description": "Pitch, rhythm, sound waves"},
    #   1: {"name": "Building Blocks", "description": "Intervals, scales, time signatures"},
    #   2: {"name": "Harmony", "description": "Chords, progressions, melody"},
    #   3: {"name": "Advanced", "description": "Counterpoint, orchestration"},
}

# =============================================================================
# API CONFIGURATION
# =============================================================================

# API route definitions (single source for Python server and JS clients)
API_ROUTES = {
    "student": "/api/student",
    "library": "/api/library",
    "concepts": "/api/concepts",
    "mastery": "/api/mastery",
    "save": "/api/save",
    "config": "/api/config"
}

# Default server port
DEFAULT_PORT = 8080

# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def get_dimension_template() -> dict:
    """
    Returns a fresh dimension score template (legacy).
    Used when initializing mastery records for old-format concepts.
    """
    return {dim: {"score": None, "history": []} for dim in LEGACY_DIMENSIONS}


def get_reasoning_move_template() -> dict:
    """
    Returns a fresh reasoning move score template.
    Used when initializing mastery records.
    """
    return {move: None for move in REASONING_MOVES}


def get_blocking_moves(scores: dict, threshold: float = None) -> list:
    """
    Get list of reasoning moves below threshold.
    Only checks moves that have been tested (non-None scores).
    Untested moves are not blocking — they simply haven't been exercised yet.

    Args:
        scores: Dict of {move_id: score} where score is float or None
        threshold: Override threshold (defaults to MASTERY_THRESHOLD)

    Returns:
        List of reasoning move IDs that have been tested but are below threshold
    """
    if threshold is None:
        threshold = MASTERY_THRESHOLD

    blocking = []
    for move in REASONING_MOVES:
        score = scores.get(move)
        # Handle both flat scores and nested {"score": X} format
        if isinstance(score, dict):
            score = score.get("score")
        # Only block if tested AND below threshold (None = untested, not blocking)
        if score is not None and score < threshold:
            blocking.append(move)
    return blocking


def get_blocking_dimensions(scores: dict, threshold: float = None) -> list:
    """
    Legacy: Get list of dimensions below threshold.
    Used for concepts still tracked with old 6-dimension system.
    """
    if threshold is None:
        threshold = MASTERY_THRESHOLD

    blocking = []
    for dim in LEGACY_DIMENSIONS:
        score = scores.get(dim)
        if isinstance(score, dict):
            score = score.get("score")
        if score is None or score < threshold:
            blocking.append(dim)
    return blocking


def get_client_config() -> dict:
    """
    Returns config values needed by JavaScript clients.
    Served via /api/config endpoint.
    """
    return {
        "mastery_threshold": MASTERY_THRESHOLD,
        # Reasoning moves — the primary measurement axis
        "reasoning_moves": REASONING_MOVES,
        "reasoning_move_display": REASONING_MOVE_DISPLAY,
        "reasoning_move_tiers": REASONING_MOVE_TIERS,
        "min_reasoning_moves_per_concept": MIN_REASONING_MOVES_PER_CONCEPT,
        "old_to_new_move_map": OLD_TO_NEW_MOVE_MAP,
        # Legacy dimensions (for rendering old data)
        "legacy_dimensions": LEGACY_DIMENSIONS,
        "legacy_dimension_display": LEGACY_DIMENSION_DISPLAY,
        # Backward compat aliases
        "dimensions": LEGACY_DIMENSIONS,
        "dimension_display": LEGACY_DIMENSION_DISPLAY,
        # Gate types, states, etc.
        "gate_types": GATE_TYPES,
        "states": STATES,
        "state_display": STATE_DISPLAY,
        "state_transitions": STATE_TRANSITIONS,
        "api_routes": API_ROUTES,
        "gap_thresholds": GAP_THRESHOLDS,
        "gap_resolution_threshold": GAP_RESOLUTION_THRESHOLD,
        "lesson_types": list(REQUIRED_PHASES_BY_TYPE.keys()),
        "default_review_interval": DEFAULT_REVIEW_INTERVAL,
        # Layer names — frontend reads these, never hardcodes its own
        "layer_names": {str(k): v for k, v in LAYER_NAMES.items()},
        # Inspector rules (for client-side awareness)
        "inspector": {
            "required_phases": REQUIRED_PHASES,
            "required_phases_by_type": REQUIRED_PHASES_BY_TYPE,
            "gate_count_by_type": GATE_COUNT_BY_TYPE,
            "required_scripts": REQUIRED_SCRIPTS,
            "required_body_attributes": REQUIRED_BODY_ATTRIBUTES,
            "required_structure": REQUIRED_STRUCTURE,
            "forbidden_visualization": FORBIDDEN_VISUALIZATION
        }
    }


def get_retention_defaults() -> dict:
    """
    Returns default retention/SM-2 values for initializing records.
    """
    return {
        "interval": DEFAULT_REVIEW_INTERVAL,
        "ease": INITIAL_EASE_FACTOR,
        "next_review": None,
        "review_count": 0,
        "streak": 0,
        "history": []
    }
