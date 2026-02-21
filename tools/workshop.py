"""
Sculptor's Workshop - Tools for lesson creation.

The Workshop provides the Sculptor (Claude) with precision tools for:
1. Assembling context (all materials needed to create a lesson)
2. Deploying lessons (writing files to correct locations)

NOTE: Validation has been moved to the Inspector module (tools/inspector.py).
      Workshop focuses on CREATION, Inspector handles ENFORCEMENT.

Philosophy: Code handles PRECISION. Claude handles CREATIVITY.
- Workshop gathers materials and deploys lessons
- Inspector enforces rules (called by deploy before writing)
- Claude designs and sculpts the lesson

All workshop tools use the Librarian as their data layer.
"""

import sys
import json
from pathlib import Path
from typing import Optional
from datetime import datetime

# Add parent to path for librarian import
sys.path.insert(0, str(Path(__file__).parent.parent))
from librarian.core.librarian import Librarian
from librarian.core.config import GATE_TYPES, GAP_RESOLUTION_THRESHOLD


class Workshop:
    """
    The Sculptor's Workshop - 2 precision tools.

    1. assemble_context() - Gather all materials for lesson creation
    2. deploy_lesson() - Write files to correct locations (Inspector validates first)

    Validation is handled by Inspector (tools/inspector.py), not Workshop.
    """

    # Paths
    LESSONS_DIR = Path(__file__).parent.parent / "lessons"
    DATA_DIR = LESSONS_DIR / "data"
    MANIFEST_PATH = DATA_DIR / "manifest.json"

    def __init__(self, librarian: Optional[Librarian] = None):
        """
        Initialize with a Librarian instance.
        If none provided, creates one with default paths.
        """
        self.librarian = librarian or Librarian()

    # =========================================================================
    # TOOL 1: Context Assembler
    # =========================================================================

    def assemble_context(self, concept_id: str, sub_topic_id: str = None,
                         creation_type: str = "lesson", gap_id: str = None) -> dict:
        """
        Gather all materials needed to create a lesson.

        This is the Sculptor's "palette" - everything needed before creating.

        Args:
            concept_id: The concept to create lesson for
            sub_topic_id: Specific sub-topic (if None, returns full concept context)
            creation_type: "lesson" | "review" | "remediation" | "exam"
            gap_id: For remediation, the specific gap to target

        Returns:
            dict with all materials:
            - concept: Full concept data (name, layer, description)
            - sub_topic: Sub-topic data if specified
            - fragments: Teaching fragments (sub-topic's or all) organized by type
            - prerequisites: What student should already know
            - dependents: What this unlocks (next sub-topics or dependent concepts)
            - student_context: Current mastery, gaps, patterns
            - creation_rules: Relevant rules from COMMISSION.md
        """
        # Validate concept exists
        concept = self.librarian.get_node(concept_id)
        if not concept:
            return {
                "success": False,
                "concept_id": concept_id,
                "error": "Concept not found in knowledge graph"
            }

        # If sub_topic_id provided, validate it exists
        sub_topic = None
        if sub_topic_id:
            sub_topic = self.librarian.get_sub_topic(concept_id, sub_topic_id)
            if not sub_topic:
                return {
                    "success": False,
                    "concept_id": concept_id,
                    "sub_topic_id": sub_topic_id,
                    "error": "Sub-topic not found"
                }

        # Get fragments - either for sub-topic or full concept
        if sub_topic_id:
            all_fragments = self.librarian.get_sub_topic_fragments(concept_id, sub_topic_id)
        else:
            all_fragments = self.librarian.get_fragments(concept_id)
        fragments_by_type = {
            "intuition": [],
            "definition": [],
            "equation": [],
            "derivation": [],
            "example": [],
            "other": []
        }
        for frag in all_fragments:
            ftype = frag.get("type", "other")
            if ftype in fragments_by_type:
                fragments_by_type[ftype].append(frag)
            else:
                fragments_by_type["other"].append(frag)

        # Get prerequisites
        prereq_ids = self.librarian.get_direct_prerequisites(concept_id)
        prerequisites = []
        for pid in prereq_ids:
            node = self.librarian.get_node(pid)
            if node:
                prerequisites.append({
                    "id": pid,
                    "name": node.get("title", pid),
                    "layer": node.get("layer")
                })

        # Get dependents (what this unlocks)
        dependent_ids = self.librarian.get_direct_dependents(concept_id)
        dependents = []
        for did in dependent_ids:
            node = self.librarian.get_node(did)
            if node:
                dependents.append({
                    "id": did,
                    "name": node.get("title", did),
                    "layer": node.get("layer")
                })

        # Get student context
        mastery = self.librarian.get_mastery(concept_id)
        active_gaps = self.librarian.get_active_gaps(concept_id)
        remediation_history = self.librarian.get_remediation_history(concept_id)
        cognition = self.librarian.get_primary_patterns()

        # Determine score type for this concept
        reasoning_scores = mastery.get("reasoning_scores", {}) if mastery else {}
        legacy_dim_scores = mastery.get("legacy_dimension_scores", mastery.get("dimensions", {})) if mastery else {}
        has_reasoning = any(v is not None for v in reasoning_scores.values()) if reasoning_scores else False

        student_context = {
            "mastery": mastery,
            "state": mastery.get("state") if mastery else "LOCKED",
            "score_type": "reasoning_moves" if has_reasoning else "legacy_dimensions",
            "reasoning_scores": reasoning_scores,
            "legacy_dimension_scores": legacy_dim_scores,
            "active_gaps": active_gaps,
            "remediation_history": remediation_history,
            "cognition_patterns": cognition
        }

        # Creation rules based on type
        creation_rules = self._get_creation_rules(creation_type, student_context)

        # If remediation with gap_id, find the specific gap
        target_gap = None
        if creation_type == "remediation" and gap_id:
            for gap in active_gaps:
                if gap.get("id") == gap_id:
                    target_gap = gap
                    break

        # Build result
        result = {
            "success": True,
            "concept_id": concept_id,
            "creation_type": creation_type,
            "concept": {
                "id": concept_id,
                "name": concept.get("title", concept_id),
                "title": concept.get("title", concept_id),
                "layer": concept.get("layer"),
                "description": concept.get("description", "")
            },
            "fragments": fragments_by_type,
            "fragment_counts": {k: len(v) for k, v in fragments_by_type.items()},
            "total_fragments": len(all_fragments),
            "prerequisites": prerequisites,
            "prerequisite_count": len(prerequisites),
            "dependents": dependents,
            "dependent_count": len(dependents),
            "student_context": student_context,
            "creation_rules": creation_rules
        }

        # Add sub-topic info if specified
        if sub_topic:
            result["sub_topic"] = {
                "id": sub_topic["id"],
                "title": sub_topic["title"],
                "order": sub_topic.get("order", 1),
                "reasoning_moves_targeted": sub_topic.get("reasoning_moves_targeted", []),
                "dimensions_targeted": sub_topic.get("dimensions_targeted", [])
            }

            # Override prerequisites with sub-topic prerequisites
            st_prereqs = sub_topic.get("prerequisites", [])
            result["sub_topic_prerequisites"] = st_prereqs

            # Get next sub-topics as dependents within concept
            all_sub_topics = self.librarian.get_sub_topics(concept_id)
            next_subs = [st for st in all_sub_topics
                        if sub_topic_id in st.get("prerequisites", [])]
            result["next_sub_topics"] = [{"id": st["id"], "title": st["title"]} for st in next_subs]

        # Add all sub-topics for reference
        if self.librarian.has_sub_topics(concept_id):
            all_subs = self.librarian.get_sub_topics(concept_id)
            result["all_sub_topics"] = [
                {"id": st["id"], "title": st["title"], "order": st.get("order", 1)}
                for st in all_subs
            ]

        # Add target gap info for remediation
        if target_gap:
            # Gap may target a reasoning_move or legacy dimension
            gap_target = target_gap.get("reasoning_move") or target_gap.get("dimension")
            gap_target_type = "reasoning_move" if target_gap.get("reasoning_move") else "dimension"
            result["target_gap"] = {
                "gap_id": target_gap.get("id"),
                "target_type": gap_target_type,
                "reasoning_move": target_gap.get("reasoning_move"),
                "dimension": target_gap.get("dimension"),
                "score": target_gap.get("score"),
                "evidence": target_gap.get("evidence"),
                "recommended_intervention": target_gap.get("recommended_intervention"),
                "detected": target_gap.get("detected")
            }
            result["remediation_focus"] = {
                "target": gap_target,
                "target_type": gap_target_type,
                "current_score": target_gap.get("score"),
                "goal": f"Raise {gap_target_type} score above {GAP_RESOLUTION_THRESHOLD} threshold",
                "approach": target_gap.get("recommended_intervention", "Targeted practice")
            }

            # Add remediation attempt history and escalation tier
            gap_attempts = target_gap.get("remediation_attempts", [])
            attempt_number = len(gap_attempts) + 1
            escalation = self._determine_escalation_tier(attempt_number)
            result["remediation_history"] = {
                "attempt_number": attempt_number,
                "prior_attempts": gap_attempts,
                "escalation": escalation
            }

        return result

    def _get_creation_rules(self, creation_type: str, student_context: dict) -> dict:
        """Get relevant rules for the creation type."""
        # Import from config for single source of truth
        from librarian.core.config import (
            REQUIRED_PHASES, GATE_TYPES, MIN_GATES, MAX_GATES,
            REQUIRED_PHASES_BY_TYPE, GATE_COUNT_BY_TYPE
        )

        base_rules = {
            "required_phases": REQUIRED_PHASES,
            "gate_types": GATE_TYPES,
            "gates_per_lesson": f"{MIN_GATES}-{MAX_GATES}",
            "visualization": {
                "type": "2D Canvas only",
                "max_elements": "5-7",
                "must_have_purpose": True
            },
            "math_rendering": "KaTeX",
            "layout": "stepped/paginated",
            "device": "desktop only"
        }

        if creation_type == "lesson":
            return {
                **base_rules,
                "focus": "New concept introduction",
                "include_all_phases": True
            }
        elif creation_type == "review":
            return {
                **base_rules,
                "focus": "Reinforcement and retention",
                "include_all_phases": False,
                "skip_phases": ["HOOK"],
                "emphasis": "GATE and VISUALIZE"
            }
        elif creation_type == "remediation":
            gaps = student_context.get("active_gaps", [])
            return {
                **base_rules,
                "focus": "Address specific gaps",
                "gaps_to_address": gaps,
                "include_all_phases": False,
                "emphasis": "MECHANISM (trace what's broken)"
            }
        elif creation_type == "exam":
            return {
                **base_rules,
                "focus": "Mastery assessment — pure gates, no teaching",
                "required_phases": REQUIRED_PHASES_BY_TYPE.get("exam", ["GATE", "CONNECT"]),
                "gates_per_lesson": f"{GATE_COUNT_BY_TYPE.get('exam', (3,5))[0]}-{GATE_COUNT_BY_TYPE.get('exam', (3,5))[1]}",
                "include_all_phases": False,
                "no_teaching": True,
                "coverage": "Must test every reasoning move the concept covers (min 3 distinct)",
                "threshold": "All moves must score >= 0.95 to pass"
            }
        else:
            return base_rules

    # =========================================================================
    # TOOL 2: Lesson Deployer
    # =========================================================================

    def deploy_lesson(self, html_content: str, concept_id: str,
                      sub_topic_id: str = None,
                      creation_type: str = "lesson",
                      gap_id: str = None) -> dict:
        """
        Deploy a lesson to the filesystem.

        NOTE: This method now requires Inspector validation to pass before
        deployment. Call Inspector.validate() first, or use the CLI which
        handles this automatically.

        Writes:
        1. lessons/{concept_id}/{sub_topic_id}.html - The lesson file
        2. Updates manifest.json - Adds lesson entry
        3. Updates student.json via Librarian - Marks concept as AVAILABLE
        4. For remediation: Updates gap status to "in_remediation"

        Args:
            html_content: The validated lesson HTML
            concept_id: The concept ID
            sub_topic_id: The sub-topic ID (if applicable)
            creation_type: "lesson" | "review" | "remediation" | "exam"
            gap_id: For remediation, the gap being addressed

        Returns:
            dict with deployment result and file paths
        """
        # Ensure directories exist
        self.LESSONS_DIR.mkdir(exist_ok=True)
        self.DATA_DIR.mkdir(exist_ok=True)

        # Create concept subdirectory if using sub-topics
        if sub_topic_id:
            concept_dir = self.LESSONS_DIR / concept_id
            concept_dir.mkdir(exist_ok=True)

        # Determine filename based on type and sub-topic
        if sub_topic_id:
            if creation_type == "lesson":
                filename = f"{concept_id}/{sub_topic_id}.html"
            elif creation_type == "review":
                filename = f"{concept_id}/{sub_topic_id}_review.html"
            elif creation_type == "remediation":
                version = self._get_next_remediation_version(concept_id, sub_topic_id)
                filename = f"{concept_id}/{sub_topic_id}_remediation_v{version}.html"
            else:
                filename = f"{concept_id}/{sub_topic_id}.html"
        elif creation_type == "lesson":
            filename = f"{concept_id}.html"
        elif creation_type == "review":
            filename = f"{concept_id}_review.html"
        elif creation_type == "remediation":
            version = self._get_next_remediation_version(concept_id, concept_id)
            filename = f"{concept_id}_remediation_v{version}.html"
        else:
            filename = f"{concept_id}.html"

        lesson_path = self.LESSONS_DIR / filename

        try:
            # Write lesson file
            lesson_path.write_text(html_content, encoding="utf-8")

            # Update manifest
            self._update_manifest(concept_id, sub_topic_id, filename, creation_type, gap_id)

            # Update student mastery via Librarian (single source of truth)
            self._update_student_state(concept_id, creation_type, gap_id)

            result = {
                "success": True,
                "concept_id": concept_id,
                "creation_type": creation_type,
                "files_written": {
                    "lesson": str(lesson_path),
                    "manifest": str(self.MANIFEST_PATH)
                },
                "student_updated": True,
                "message": f"Lesson deployed successfully: {filename}"
            }
            if sub_topic_id:
                result["sub_topic_id"] = sub_topic_id
            if gap_id:
                result["gap_id"] = gap_id
                result["message"] += f" (Remediation for gap: {gap_id})"
            return result

        except Exception as e:
            return {
                "success": False,
                "concept_id": concept_id,
                "error": f"Deployment failed: {str(e)}"
            }

    def _update_manifest(self, concept_id: str, sub_topic_id: str, filename: str,
                         creation_type: str, gap_id: str = None):
        """Update manifest.json with new lesson entry."""
        manifest = {}
        if self.MANIFEST_PATH.exists():
            try:
                manifest = json.loads(self.MANIFEST_PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                manifest = {}

        if "lessons" not in manifest:
            manifest["lessons"] = {}

        # Build lesson entry
        lesson_entry = {
            "file": filename,
            "type": creation_type,
            "created": datetime.now().isoformat()
        }

        # Add gap_id for remediation lessons
        if creation_type == "remediation" and gap_id:
            lesson_entry["targets_gap"] = gap_id

        # For sub-topics, nest under concept
        if sub_topic_id:
            if concept_id not in manifest["lessons"]:
                manifest["lessons"][concept_id] = {
                    "concept_id": concept_id,
                    "sub_topics": {}
                }
            elif "sub_topics" not in manifest["lessons"][concept_id]:
                manifest["lessons"][concept_id]["sub_topics"] = {}

            # Use suffixed key for remediation/review to avoid overwriting original lesson
            manifest_key = sub_topic_id
            if creation_type == "remediation":
                version = self._get_next_remediation_version(concept_id, sub_topic_id)
                manifest_key = f"{sub_topic_id}_remediation_v{version}"
            elif creation_type == "review":
                manifest_key = f"{sub_topic_id}_review"

            manifest["lessons"][concept_id]["sub_topics"][manifest_key] = lesson_entry
        else:
            # Legacy: single lesson per concept
            lesson_entry["concept_id"] = concept_id
            manifest["lessons"][concept_id] = lesson_entry

        # Track remediations separately for easy lookup
        if creation_type == "remediation":
            if "remediations" not in manifest:
                manifest["remediations"] = []
            manifest["remediations"].append({
                "concept_id": concept_id,
                "sub_topic_id": sub_topic_id,
                "gap_id": gap_id,
                "file": filename,
                "created": datetime.now().isoformat()
            })

        manifest["version"] = manifest.get("version", "2.0")
        manifest["last_updated"] = datetime.now().isoformat()

        self.MANIFEST_PATH.write_text(
            json.dumps(manifest, indent=2),
            encoding="utf-8"
        )

    def _update_student_state(self, concept_id: str, creation_type: str, gap_id: str = None):
        """Update student mastery via Librarian when lesson is deployed."""
        # For new lessons, mark concept as AVAILABLE if not already in progress
        if creation_type == "lesson":
            mastery = self.librarian.get_mastery(concept_id)
            if not mastery or mastery.get("state") == "LOCKED":
                self.librarian.update_mastery(concept_id, {
                    "state": "AVAILABLE",
                    "lesson_deployed": datetime.now().isoformat()
                })
        elif creation_type == "remediation" and gap_id:
            # Mark the gap as in_remediation
            self.librarian.update_gap_status(gap_id, "in_remediation")

    # =========================================================================
    # VERSIONING HELPERS
    # =========================================================================

    def _get_next_remediation_version(self, concept_id: str, sub_topic_id: str) -> int:
        """
        Determine the next remediation version number by counting existing
        remediation entries in the manifest for this sub-topic.

        Handles legacy unversioned entries (treated as v0).
        Returns the next version number (1-indexed).
        """
        if not self.MANIFEST_PATH.exists():
            return 1

        try:
            manifest = json.loads(self.MANIFEST_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return 1

        sub_topics = manifest.get("lessons", {}).get(concept_id, {}).get("sub_topics", {})

        count = 0
        prefix = f"{sub_topic_id}_remediation"
        for key in sub_topics:
            if key == prefix or key.startswith(f"{prefix}_v"):
                count += 1

        return count + 1

    @staticmethod
    def _determine_escalation_tier(attempt_number: int) -> dict:
        """Determine the escalation strategy based on attempt number."""
        if attempt_number <= 1:
            return {
                "tier": "standard",
                "label": "Different Approach",
                "instructions": "Use different examples and analogies than the original lesson. Same depth."
            }
        elif attempt_number == 2:
            return {
                "tier": "deeper_scaffolding",
                "label": "Deeper Scaffolding",
                "instructions": "Break the reasoning move into sub-steps. Start with concrete physical intuition before any abstraction. Use the student's detected patterns to find new anchors."
            }
        else:
            return {
                "tier": "sensei_dialogue",
                "label": "Sensei Dialogue Recommended",
                "instructions": "DO NOT create a lesson yet. SENSEI tutoring dialogue should happen first to identify the specific confusion. Then create a targeted lesson based on what Sensei discovers."
            }

    # =========================================================================
    # CONVENIENCE METHODS
    # =========================================================================

    def get_deployed_lessons(self) -> list[dict]:
        """Get list of all deployed lessons."""
        if not self.MANIFEST_PATH.exists():
            return []

        try:
            manifest = json.loads(self.MANIFEST_PATH.read_text(encoding="utf-8"))
            lessons = manifest.get("lessons", {})
            return [
                {"concept_id": cid, **data}
                for cid, data in lessons.items()
            ]
        except (json.JSONDecodeError, KeyError):
            return []

    def lesson_exists(self, concept_id: str) -> bool:
        """Check if a lesson already exists for this concept."""
        lesson_path = self.LESSONS_DIR / f"{concept_id}.html"
        return lesson_path.exists()

    def get_lesson_template(self) -> str:
        """
        Return the correct HTML template structure that matches base.css.

        This is the authoritative template - use this when creating lessons.
        """
        return '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} | SENSEI</title>
    <link rel="stylesheet" href="../styles/base.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16/dist/katex.min.css">
    <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16/dist/katex.min.js"></script>
    <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16/dist/contrib/auto-render.min.js"></script>
</head>
<body data-lesson-id="{concept_id}" data-sub-topic-id="{sub_topic_id}">

    <!-- Ambient Background (required by base.css) -->
    <div class="grid-layer"></div>
    <div class="corner-glow"></div>
    <div class="corner-glow-2"></div>

    <!-- Phase Indicator (Header) -->
    <header class="phase-indicator">
        <a href="../../hub/worlds/journey/index.html" class="phase-back">← JOURNEY</a>
        <span class="phase-name">HOOK</span>
        <span class="phase-progress"></span>
    </header>

    <!-- Main Content -->
    <main class="lesson-content">
        <div class="phase-container">

            <!-- HOOK Phase -->
            <section class="phase active" data-phase="hook">
                <div class="phase-content">
                    <h1>{title}</h1>
                    <!-- Hook content -->
                </div>
            </section>

            <!-- MECHANISM Phase -->
            <section class="phase" data-phase="mechanism">
                <div class="phase-content">
                    <h2>How It Works</h2>
                    <!-- Mechanism content -->
                </div>
            </section>

            <!-- FORMALIZE Phase -->
            <section class="phase" data-phase="formalize">
                <div class="phase-content">
                    <h2>The Formal Definition</h2>
                    <!-- Formalize content -->
                </div>
            </section>

            <!-- VISUALIZE Phase -->
            <section class="phase" data-phase="visualize">
                <div class="phase-content">
                    <h2>See It In Action</h2>
                    <canvas id="visualization" width="600" height="400"></canvas>
                    <!-- Visualization content -->
                </div>
            </section>

            <!-- GATE-1 Phase -->
            <section class="phase gate" data-phase="gate-1" data-gate-id="gate_{concept_id}_01" data-gate-type="ARTICULATE">
                <div class="phase-content">
                    <h2>Check Your Understanding</h2>

                    <script type="application/json" class="gate-metadata">
                    {
                        "reasoning_move": "parametric_reasoning",
                        "rubric": {
                            "1.0": "Full understanding with clear explanation",
                            "0.7": "Good understanding with minor gaps",
                            "0.4": "Partial understanding, missing key elements",
                            "0.0": "No demonstrated understanding"
                        }
                    }
                    </script>

                    <div class="gate-prompt">
                        <!-- Gate question -->
                    </div>

                    <div class="gate-response">
                        <textarea id="response-gate_{concept_id}_01" placeholder="Your response..."></textarea>
                    </div>

                    <button class="gate-submit">Submit Response</button>

                    <div class="gate-acknowledge" hidden>
                        Response recorded. Continue to next phase.
                    </div>
                </div>
            </section>

            <!-- GATE-2 Phase -->
            <section class="phase gate" data-phase="gate-2" data-gate-id="gate_{concept_id}_02" data-gate-type="TRANSFER">
                <div class="phase-content">
                    <h2>Apply Your Knowledge</h2>

                    <script type="application/json" class="gate-metadata">
                    {
                        "reasoning_move": "parametric_reasoning",
                        "rubric": {
                            "1.0": "Correctly applies concept to new context",
                            "0.7": "Mostly correct application with minor errors",
                            "0.4": "Attempted application but significant gaps",
                            "0.0": "Unable to apply concept"
                        }
                    }
                    </script>

                    <div class="gate-prompt">
                        <!-- Gate question -->
                    </div>

                    <div class="gate-response">
                        <textarea id="response-gate_{concept_id}_02" placeholder="Your response..."></textarea>
                    </div>

                    <button class="gate-submit">Submit Response</button>

                    <div class="gate-acknowledge" hidden>
                        Response recorded. Continue to next phase.
                    </div>
                </div>
            </section>

            <!-- CONNECT Phase -->
            <section class="phase" data-phase="connect">
                <div class="phase-content">
                    <h2>Connections</h2>
                    <!-- Connect content showing how this links to other concepts -->
                </div>
            </section>

            <!-- COMPLETE Phase -->
            <section class="phase" data-phase="complete">
                <div class="phase-content completion-screen">
                    <h1>Sub-Topic Complete</h1>

                    <div class="summary-card">
                        <h3>{title}</h3>
                        <p>Summary of what was learned.</p>
                    </div>

                    <p id="complete-feedback">Click <strong>Complete</strong> below to copy the protocol.</p>
                </div>
            </section>

        </div>
    </main>

    <!-- Bottom Navigation (OUTSIDE main.lesson-content) -->
    <nav class="lesson-nav">
        <button id="btn-back" disabled>Back</button>
        <button id="btn-next">Next</button>
    </nav>

    <!-- Scripts -->
    <script src="../scripts/lesson.js"></script>
    <script src="../scripts/gates.js"></script>
    <script src="../scripts/sync.js"></script>

    <script>
        // Initialize KaTeX
        document.addEventListener('DOMContentLoaded', function() {
            if (typeof renderMathInElement !== 'undefined') {
                renderMathInElement(document.body, {
                    delimiters: [
                        {left: '$$', right: '$$', display: true},
                        {left: '$', right: '$', display: false}
                    ]
                });
            }
        });
    </script>

</body>
</html>'''
