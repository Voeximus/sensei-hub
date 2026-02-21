"""
Inspector - Lesson Validation Engine

The Inspector enforces COMMISSION.md rules as executable code.
It validates lessons before deployment, ensuring structural integrity.

Philosophy:
- Workshop CREATES (gathering materials, deploying files)
- Inspector ENFORCES (validating rules, blocking bad lessons)
- Separation of concerns: builder doesn't grade their own homework

Rule Categories:
- HARD RULES: Component requirements. Violation blocks deployment.
- SOFT RULES: Visual/aesthetic. Warning only, doesn't block.

All rules are defined in librarian/core/config.py (single source of truth).
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# Import rules from single source of truth
from librarian.core.config import (
    REQUIRED_PHASES,
    REQUIRED_PHASES_BY_TYPE,
    CONTENT_PHASE_ORDER,
    MIN_GATES,
    MAX_GATES,
    GATE_COUNT_BY_TYPE,
    GATE_TYPES,
    REQUIRED_SCRIPTS,
    REQUIRED_BODY_ATTRIBUTES,
    REQUIRED_STRUCTURE,
    FORBIDDEN_VISUALIZATION,
    REASONING_MOVES
)


@dataclass
class Violation:
    """A single rule violation."""
    rule: str           # Rule identifier (e.g., "phases.presence")
    message: str        # Human-readable description
    severity: str       # "hard" or "soft"
    details: dict = field(default_factory=dict)  # Additional context


@dataclass
class ValidationResult:
    """Complete validation result."""
    deployable: bool                          # True if no hard violations
    hard_violations: list[Violation]          # Blocks deployment
    soft_warnings: list[Violation]            # Advisory only
    checks_passed: list[str]                  # Rules that passed
    lesson_type: str                          # "lesson", "remediation", "review", "exam"
    concept_id: str                           # Concept being validated

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "deployable": self.deployable,
            "hard_violations": [
                {"rule": v.rule, "message": v.message, "severity": v.severity, "details": v.details}
                for v in self.hard_violations
            ],
            "soft_warnings": [
                {"rule": v.rule, "message": v.message, "severity": v.severity, "details": v.details}
                for v in self.soft_warnings
            ],
            "checks_passed": self.checks_passed,
            "lesson_type": self.lesson_type,
            "concept_id": self.concept_id,
            "summary": self._summary()
        }

    def _summary(self) -> str:
        """Generate human-readable summary."""
        if self.deployable:
            if self.soft_warnings:
                return f"DEPLOYABLE with {len(self.soft_warnings)} warning(s)"
            return "DEPLOYABLE - all checks passed"
        return f"BLOCKED - {len(self.hard_violations)} hard violation(s)"


class Inspector:
    """
    Lesson Validation Engine.

    Validates HTML lessons against COMMISSION.md rules.
    Returns structured result with hard violations (block) and soft warnings (advisory).

    Usage:
        inspector = Inspector()
        result = inspector.validate(html_content, "trigonometry", "lesson")
        if result.deployable:
            # Safe to deploy
        else:
            # Fix hard violations first
    """

    def __init__(self):
        """Initialize Inspector with rules from config."""
        # All rules come from config.py - no local definitions
        self.required_phases = REQUIRED_PHASES
        self.required_phases_by_type = REQUIRED_PHASES_BY_TYPE
        self.gate_count_by_type = GATE_COUNT_BY_TYPE
        self.gate_types = GATE_TYPES
        self.required_scripts = REQUIRED_SCRIPTS
        self.required_attributes = REQUIRED_BODY_ATTRIBUTES
        self.required_structure = REQUIRED_STRUCTURE
        self.forbidden_viz = FORBIDDEN_VISUALIZATION

    def validate(self, html_content: str, concept_id: str,
                 lesson_type: str = "lesson") -> ValidationResult:
        """
        Validate lesson HTML against all rules.

        Args:
            html_content: The HTML string to validate
            concept_id: The concept this lesson is for
            lesson_type: "lesson" | "remediation" | "review" | "exam"

        Returns:
            ValidationResult with deployable status and any violations
        """
        hard_violations = []
        soft_warnings = []
        checks_passed = []

        # Auto-detect lesson type from HTML if present
        if 'data-lesson-type="remediation"' in html_content:
            lesson_type = "remediation"
        elif 'data-lesson-type="review"' in html_content:
            lesson_type = "review"
        elif 'data-lesson-type="exam"' in html_content:
            lesson_type = "exam"

        # =====================================================================
        # HARD RULES (Component Requirements)
        # =====================================================================

        # 1. Check phases are present
        phase_violations = self._check_phases_present(html_content, lesson_type)
        if phase_violations:
            hard_violations.extend(phase_violations)
        else:
            checks_passed.append("phases.presence")

        # 2. Check phase order
        order_violations = self._check_phase_order(html_content, lesson_type)
        if order_violations:
            hard_violations.extend(order_violations)
        else:
            checks_passed.append("phases.order")

        # 3. Check gate count
        gate_count_violations = self._check_gate_count(html_content, lesson_type)
        if gate_count_violations:
            hard_violations.extend(gate_count_violations)
        else:
            checks_passed.append("gates.count")

        # 4. Check gate type diversity
        diversity_violations = self._check_gate_diversity(html_content, lesson_type)
        if diversity_violations:
            hard_violations.extend(diversity_violations)
        else:
            checks_passed.append("gates.diversity")

        # 5. Check gate rubrics exist
        rubric_violations = self._check_gate_rubrics(html_content)
        if rubric_violations:
            hard_violations.extend(rubric_violations)
        else:
            checks_passed.append("gates.rubrics")

        # 6. Check required scripts
        script_violations = self._check_required_scripts(html_content)
        if script_violations:
            hard_violations.extend(script_violations)
        else:
            checks_passed.append("scripts.required")

        # 7. Check required body attributes
        attr_violations = self._check_body_attributes(html_content, concept_id)
        if attr_violations:
            hard_violations.extend(attr_violations)
        else:
            checks_passed.append("attributes.body")

        # 8. Check HTML structure
        structure_violations = self._check_html_structure(html_content)
        if structure_violations:
            hard_violations.extend(structure_violations)
        else:
            checks_passed.append("structure.html")

        # 9. Check no forbidden visualization
        viz_violations = self._check_forbidden_visualization(html_content)
        if viz_violations:
            hard_violations.extend(viz_violations)
        else:
            checks_passed.append("visualization.allowed")

        # =====================================================================
        # SOFT RULES (Visual/Aesthetic)
        # =====================================================================

        # 10. Check visualization element count (soft)
        viz_warnings = self._check_visualization_count(html_content)
        if viz_warnings:
            soft_warnings.extend(viz_warnings)
        else:
            checks_passed.append("visualization.count")

        # 11. Check for ambient elements (soft)
        ambient_warnings = self._check_ambient_elements(html_content)
        if ambient_warnings:
            soft_warnings.extend(ambient_warnings)
        else:
            checks_passed.append("ambient.elements")

        # 12. Check rubric philosophy (soft)
        rubric_warnings = self._check_rubric_philosophy(html_content)
        if rubric_warnings:
            soft_warnings.extend(rubric_warnings)
        else:
            checks_passed.append("rubric.philosophy")

        # Build result
        return ValidationResult(
            deployable=len(hard_violations) == 0,
            hard_violations=hard_violations,
            soft_warnings=soft_warnings,
            checks_passed=checks_passed,
            lesson_type=lesson_type,
            concept_id=concept_id
        )

    # =========================================================================
    # HARD RULE VALIDATORS
    # =========================================================================

    def _check_phases_present(self, html: str, lesson_type: str) -> list[Violation]:
        """Check that all required phases are present."""
        violations = []

        # Get required phases for this lesson type
        required = self.required_phases_by_type.get(lesson_type, self.required_phases)

        # Find all phases in HTML
        found_phases = self._extract_phases(html)

        # Check for missing phases
        missing = []
        for phase in required:
            # Check if phase exists (case-insensitive, handle gate-1, gate-2 etc)
            phase_lower = phase.lower()
            found = False
            for fp in found_phases:
                fp_lower = fp.lower()
                if fp_lower == phase_lower or fp_lower.startswith(phase_lower):
                    found = True
                    break
            if not found:
                missing.append(phase)

        if missing:
            violations.append(Violation(
                rule="phases.presence",
                message=f"Missing required phases: {', '.join(missing)}",
                severity="hard",
                details={"missing": missing, "required": required, "found": found_phases}
            ))

        return violations

    def _check_phase_order(self, html: str, lesson_type: str) -> list[Violation]:
        """Check that content phases appear in correct relative order.

        Gates are free-floating — they can appear anywhere between content phases
        (per SCULPTOR.md: HOOK → MECHANISM → GATE-1 → FORMALIZE → GATE-2 → ...).
        Only the relative order of content phases (HOOK, MECHANISM, FORMALIZE,
        VISUALIZE, CONNECT) is enforced here. Gate presence is checked separately
        by _check_gate_count.
        """
        violations = []

        # Find phases in order of appearance
        found_phases = self._extract_phases(html)

        # Build content-only order list for this lesson type
        # (remove GATE from required phases, keep only content phases)
        required_order = self.required_phases_by_type.get(lesson_type, self.required_phases)
        content_order = [p.upper() for p in required_order if p.upper() != "GATE"]

        # Extract only content phases from found phases (skip gates, COMPLETE, GROUND)
        found_content = []
        for fp in found_phases:
            upper = fp.upper()
            if upper.startswith("GATE"):
                continue  # Gates can appear anywhere
            if upper in content_order:
                if not found_content or found_content[-1] != upper:
                    found_content.append(upper)

        # Check relative order of content phases
        expected_idx = 0
        for found in found_content:
            try:
                found_idx = content_order.index(found)
                if found_idx < expected_idx:
                    violations.append(Violation(
                        rule="phases.order",
                        message=f"Phase '{found}' appears out of order",
                        severity="hard",
                        details={"expected_order": content_order, "found_order": found_content}
                    ))
                    break
                expected_idx = found_idx + 1
            except ValueError:
                pass  # Phase not in content order list, skip

        return violations

    def _check_gate_count(self, html: str, lesson_type: str) -> list[Violation]:
        """Check that gate count is within required range."""
        violations = []

        # Get gate count requirements
        min_gates, max_gates = self.gate_count_by_type.get(lesson_type, (MIN_GATES, MAX_GATES))

        # Count gates
        gate_count = self._count_gates(html)

        if gate_count < min_gates:
            violations.append(Violation(
                rule="gates.count",
                message=f"Too few gates: found {gate_count}, minimum {min_gates} required for {lesson_type}",
                severity="hard",
                details={"found": gate_count, "minimum": min_gates, "maximum": max_gates}
            ))

        return violations

    def _check_gate_diversity(self, html: str, lesson_type: str) -> list[Violation]:
        """Check that gates use diverse types (not all the same)."""
        violations = []

        # Get gate types used
        gate_types = self._extract_gate_types(html)

        # Only check diversity for full lessons with 2+ gates
        if lesson_type == "lesson" and len(gate_types) >= 2:
            unique_types = set(gate_types)
            if len(unique_types) == 1:
                violations.append(Violation(
                    rule="gates.diversity",
                    message=f"All gates are same type ({gate_types[0]}). Use diverse gate types.",
                    severity="hard",
                    details={"types_found": gate_types, "available_types": self.gate_types}
                ))

        # Check gate types are valid
        for gt in gate_types:
            if gt.upper() not in [t.upper() for t in self.gate_types]:
                violations.append(Violation(
                    rule="gates.type_valid",
                    message=f"Invalid gate type: {gt}",
                    severity="hard",
                    details={"invalid_type": gt, "valid_types": self.gate_types}
                ))

        return violations

    def _check_gate_rubrics(self, html: str) -> list[Violation]:
        """Check that each gate has metadata with rubric and reasoning_move or dimensions_tested."""
        violations = []

        # Find all gates
        gate_pattern = r'data-gate-id=["\']([^"\']+)["\']'
        gate_ids = re.findall(gate_pattern, html, re.IGNORECASE)

        for gate_id in gate_ids:
            # Find the section containing this gate
            section_pattern = rf'<section[^>]*data-gate-id=["\']?{re.escape(gate_id)}["\']?[^>]*>.*?</section>'
            section_match = re.search(section_pattern, html, re.DOTALL | re.IGNORECASE)

            if section_match:
                section_html = section_match.group()
                # Check for gate-metadata
                if 'class="gate-metadata"' not in section_html and "class='gate-metadata'" not in section_html:
                    violations.append(Violation(
                        rule="gates.rubric",
                        message=f"Gate '{gate_id}' missing rubric metadata",
                        severity="hard",
                        details={"gate_id": gate_id}
                    ))
                else:
                    # Check metadata has rubric key
                    if '"rubric"' not in section_html and "'rubric'" not in section_html:
                        violations.append(Violation(
                            rule="gates.rubric",
                            message=f"Gate '{gate_id}' metadata missing 'rubric' key",
                            severity="hard",
                            details={"gate_id": gate_id}
                        ))

                    # Check for reasoning_move or dimensions_tested (accept either)
                    has_reasoning_move = '"reasoning_move"' in section_html or "'reasoning_move'" in section_html
                    has_dimensions = '"dimensions_tested"' in section_html or "'dimensions_tested'" in section_html
                    if not has_reasoning_move and not has_dimensions:
                        violations.append(Violation(
                            rule="gates.scoring_target",
                            message=f"Gate '{gate_id}' metadata missing 'reasoning_move' (or legacy 'dimensions_tested')",
                            severity="hard",
                            details={"gate_id": gate_id}
                        ))

        return violations

    def _check_required_scripts(self, html: str) -> list[Violation]:
        """Check that all required scripts are loaded."""
        violations = []

        for script in self.required_scripts:
            pattern = rf'<script[^>]*src=["\'][^"\']*{re.escape(script)}["\']'
            if not re.search(pattern, html, re.IGNORECASE):
                violations.append(Violation(
                    rule="scripts.required",
                    message=f"Missing required script: {script}",
                    severity="hard",
                    details={"script": script}
                ))

        return violations

    def _check_body_attributes(self, html: str, concept_id: str) -> list[Violation]:
        """Check that body has required data attributes."""
        violations = []

        # Check data-lesson-id
        if 'data-lesson-id=' not in html:
            violations.append(Violation(
                rule="attributes.lesson_id",
                message="Missing data-lesson-id attribute on body",
                severity="hard",
                details={"expected": concept_id}
            ))

        # Check data-sub-topic-id (required for sub-topic lessons)
        if 'data-sub-topic-id=' not in html:
            violations.append(Violation(
                rule="attributes.sub_topic_id",
                message="Missing data-sub-topic-id attribute on body",
                severity="hard",
                details={}
            ))

        return violations

    def _check_html_structure(self, html: str) -> list[Violation]:
        """Check that HTML structure matches base.css requirements."""
        violations = []

        # Check main.lesson-content
        if 'class="lesson-content"' not in html and "class='lesson-content'" not in html:
            if 'lesson-container' in html:
                violations.append(Violation(
                    rule="structure.main",
                    message="Wrong main class: 'lesson-container' should be 'lesson-content'",
                    severity="hard",
                    details={}
                ))
            else:
                violations.append(Violation(
                    rule="structure.main",
                    message="Missing main.lesson-content container",
                    severity="hard",
                    details={}
                ))

        # Check phase-container
        if 'class="phase-container"' not in html and "class='phase-container'" not in html:
            violations.append(Violation(
                rule="structure.phase_container",
                message="Missing div.phase-container wrapper",
                severity="hard",
                details={}
            ))

        # Check phase-indicator header
        if 'class="phase-indicator"' not in html and "class='phase-indicator'" not in html:
            violations.append(Violation(
                rule="structure.header",
                message="Missing header.phase-indicator",
                severity="hard",
                details={}
            ))

        # Check lesson-nav
        if 'class="lesson-nav"' not in html and "class='lesson-nav'" not in html:
            violations.append(Violation(
                rule="structure.nav",
                message="Missing nav.lesson-nav for bottom navigation",
                severity="hard",
                details={}
            ))

        return violations

    def _check_forbidden_visualization(self, html: str) -> list[Violation]:
        """Check for forbidden 3D visualization technologies."""
        violations = []

        for forbidden in self.forbidden_viz:
            if forbidden.lower() in html.lower():
                violations.append(Violation(
                    rule="visualization.forbidden",
                    message=f"Forbidden visualization technology: {forbidden}. Use 2D Canvas only.",
                    severity="hard",
                    details={"detected": forbidden}
                ))

        return violations

    # =========================================================================
    # SOFT RULE VALIDATORS
    # =========================================================================

    def _check_visualization_count(self, html: str) -> list[Violation]:
        """Check visualization element count (5-7 recommended)."""
        warnings = []

        # Count canvas elements
        canvas_count = len(re.findall(r'<canvas', html, re.IGNORECASE))

        # Count SVG elements
        svg_count = len(re.findall(r'<svg', html, re.IGNORECASE))

        total_viz = canvas_count + svg_count

        if total_viz == 0:
            warnings.append(Violation(
                rule="visualization.count",
                message="No visualization elements found. Consider adding <canvas> for VISUALIZE phase.",
                severity="soft",
                details={"canvas_count": canvas_count, "svg_count": svg_count}
            ))

        return warnings

    def _check_ambient_elements(self, html: str) -> list[Violation]:
        """Check for ambient background elements (grid, glow)."""
        warnings = []

        missing = []
        if 'class="grid-layer"' not in html and "class='grid-layer'" not in html:
            missing.append("grid-layer")
        if 'class="corner-glow"' not in html and "class='corner-glow'" not in html:
            missing.append("corner-glow")

        if missing:
            warnings.append(Violation(
                rule="ambient.elements",
                message=f"Missing ambient elements: {', '.join(missing)}",
                severity="soft",
                details={"missing": missing}
            ))

        return warnings

    def _check_rubric_philosophy(self, html: str) -> list[Violation]:
        """Check that rubrics follow reasoning-first philosophy (soft warning)."""
        warnings = []

        computation_phrases = [
            "correctly computes",
            "correct values",
            "computes all",
            "no errors",
            "no arithmetic errors",
            "correct computation",
            "correctly calculates",
        ]

        for phrase in computation_phrases:
            # Check in rubric sections (inside gate-metadata blocks)
            metadata_blocks = re.findall(
                r'class="gate-metadata"[^>]*>(.*?)</script>',
                html, re.DOTALL | re.IGNORECASE
            )
            for block in metadata_blocks:
                if phrase.lower() in block.lower():
                    warnings.append(Violation(
                        rule="rubric.philosophy",
                        message=f"Rubric uses computation-focused phrase: '{phrase}'. "
                                f"Rubrics should describe reasoning quality, not computation accuracy.",
                        severity="soft",
                        details={"phrase": phrase}
                    ))
                    break  # One warning per phrase is enough

        return warnings

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _extract_phases(self, html: str) -> list[str]:
        """Extract all phase names from HTML."""
        pattern = r'data-phase=["\']([^"\']+)["\']'
        return re.findall(pattern, html, re.IGNORECASE)

    def _count_gates(self, html: str) -> int:
        """Count number of gates in HTML."""
        # Count by data-gate-type (authoritative)
        pattern = r'data-gate-type=["\'](\w+)["\']'
        return len(re.findall(pattern, html, re.IGNORECASE))

    def _extract_gate_types(self, html: str) -> list[str]:
        """Extract gate types from HTML."""
        pattern = r'data-gate-type=["\'](\w+)["\']'
        return re.findall(pattern, html, re.IGNORECASE)

    def get_rules_summary(self) -> dict:
        """Get summary of all rules being enforced."""
        return {
            "hard_rules": {
                "phases.presence": {
                    "description": "All required phases must be present",
                    "requirements": self.required_phases_by_type
                },
                "phases.order": {
                    "description": "Phases must appear in correct order",
                    "order": self.required_phases
                },
                "gates.count": {
                    "description": "Gate count must be within range",
                    "requirements": self.gate_count_by_type
                },
                "gates.diversity": {
                    "description": "Gates must use diverse types (not all same)",
                    "available_types": self.gate_types
                },
                "gates.rubrics": {
                    "description": "Each gate must have rubric metadata with reasoning_move or dimensions_tested"
                },
                "scripts.required": {
                    "description": "Required scripts must be loaded",
                    "scripts": self.required_scripts
                },
                "attributes.body": {
                    "description": "Body must have required data attributes",
                    "attributes": self.required_attributes
                },
                "structure.html": {
                    "description": "HTML structure must match base.css requirements",
                    "requirements": self.required_structure
                },
                "visualization.forbidden": {
                    "description": "3D visualization technologies are not allowed",
                    "forbidden": self.forbidden_viz
                }
            },
            "soft_rules": {
                "visualization.count": {
                    "description": "Should have visualization elements (canvas/svg)"
                },
                "ambient.elements": {
                    "description": "Should have ambient background elements"
                },
                "rubric.philosophy": {
                    "description": "Rubrics should describe reasoning quality, not computation accuracy"
                }
            }
        }
