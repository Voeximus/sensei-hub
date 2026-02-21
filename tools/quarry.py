"""
Quarry - Content Extraction Pipeline

The Quarry extracts educational content from source materials and converts it
into library.json fragment candidates. The ContentInspector validates
candidates before they can be admitted to the library.

Architecture:
    Source Material → Quarry (extract) → ContentInspector (validate) → Builder (write)

This mirrors:
    Claude (create HTML) → Inspector (validate) → Workshop (deploy)

Philosophy:
    This is a COMPILER, not a creator. Semantic equivalence must be maintained
    between source material and output fragments. Nothing added, nothing removed.
    Originals are preserved so conversions can be verified.

Rule Categories:
    HARD RULES: Schema/integrity requirements. Violation blocks library admission.
    SOFT RULES: Quality/traceability. Warning only, doesn't block.

All rules are defined in librarian/core/config.py (single source of truth).
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime
from typing import Optional

from librarian.core.config import (
    FRAGMENT_TYPES,
    FRAGMENT_FORMATS,
    EXTRACTION_METHODS,
    SOURCE_TYPES,
    CONTENT_HARD_RULES,
    CONTENT_SOFT_RULES,
    LATEX_ARTIFACTS,
    DIMENSIONS,
    REASONING_MOVES,
    EXTRACTION_TEMPLATES,
    COLLECTION_HARD_RULES,
    ACCESS_METHODS,
    URL_ACCESS_RULES,
    NODE_COMPLETENESS_REQUIREMENTS,
)


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class ContentViolation:
    """A single content validation violation."""
    rule: str           # Rule identifier (e.g., "fragment.id_format")
    message: str        # Human-readable description
    severity: str       # "hard" or "soft"
    target: str         # What was validated (fragment ID, node ID, sub-topic ID)
    details: dict = field(default_factory=dict)


@dataclass
class ContentValidationResult:
    """Complete content validation result."""
    admissible: bool                              # True if no hard violations
    hard_violations: list                         # ContentViolation list, blocks admission
    soft_warnings: list                           # ContentViolation list, advisory only
    checks_passed: list                           # Rule identifiers that passed
    node_id: str                                  # Node being validated
    fragment_count: int                           # Fragments validated

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "admissible": self.admissible,
            "hard_violations": [
                {"rule": v.rule, "message": v.message, "severity": v.severity,
                 "target": v.target, "details": v.details}
                for v in self.hard_violations
            ],
            "soft_warnings": [
                {"rule": v.rule, "message": v.message, "severity": v.severity,
                 "target": v.target, "details": v.details}
                for v in self.soft_warnings
            ],
            "checks_passed": self.checks_passed,
            "node_id": self.node_id,
            "fragment_count": self.fragment_count,
            "summary": self._summary()
        }

    def _summary(self) -> str:
        """Generate human-readable summary."""
        if self.admissible:
            if self.soft_warnings:
                return f"ADMISSIBLE with {len(self.soft_warnings)} warning(s)"
            return "ADMISSIBLE - all checks passed"
        return f"BLOCKED - {len(self.hard_violations)} hard violation(s)"


@dataclass
class CollectionValidationResult:
    """Complete collection validation result."""
    valid: bool                               # True if no hard violations
    hard_violations: list                     # ContentViolation list, blocks storage
    checks_passed: list                       # Rule identifiers that passed
    source_id: str                            # Source being validated
    source_type: str                          # Source type (textbook_chapter, paper, etc.)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "valid": self.valid,
            "hard_violations": [
                {"rule": v.rule, "message": v.message, "severity": v.severity,
                 "target": v.target, "details": v.details}
                for v in self.hard_violations
            ],
            "checks_passed": self.checks_passed,
            "source_id": self.source_id,
            "source_type": self.source_type,
            "summary": self._summary()
        }

    def _summary(self) -> str:
        if self.valid:
            return f"VALID - all {len(self.checks_passed)} collection checks passed"
        return f"BLOCKED - {len(self.hard_violations)} collection violation(s)"


# =============================================================================
# COLLECTION VALIDATOR
# =============================================================================

class CollectionValidator:
    """
    Collection Record Validation Engine.

    Validates collection records (structured output from reading source material)
    against EXTRACTION_TEMPLATES and COLLECTION_HARD_RULES from config.py.

    The CollectionValidator enforces that:
    - Sources are registered before collection
    - Access methods match source format (no WebFetch on PDFs)
    - All required sections for the source type are present
    - Minimum item counts are met per section
    - Equation and definition entries have actual content

    This is the first gate: raw material must pass collection validation
    before it can be processed into fragment candidates.

    Usage:
        validator = CollectionValidator()
        result = validator.validate_collection(record, "textbook_chapter")
        if result.valid:
            # safe to store collection record
    """

    def __init__(self, quarry: 'Quarry' = None):
        self._quarry = quarry

    @property
    def quarry(self):
        if self._quarry is None:
            self._quarry = Quarry()
        return self._quarry

    def validate_collection(self, record: dict, source_type: str) -> CollectionValidationResult:
        """
        Validate a collection record against the source type's template.

        Args:
            record: The collection record dict (matches COLLECTION_RECORD_SCHEMA)
            source_type: One of SOURCE_TYPES (textbook_chapter, paper, etc.)

        Returns:
            CollectionValidationResult with valid flag and violations
        """
        violations = []
        passed = []
        source_id = record.get("source_id", "unknown")

        # 1. collection.source_registered
        sources = self.quarry.get_sources()
        registered_ids = {s["id"] for s in sources}
        if source_id not in registered_ids:
            violations.append(ContentViolation(
                rule="collection.source_registered",
                message=f"Source '{source_id}' not registered in sources.json",
                severity="hard",
                target=source_id
            ))
        else:
            passed.append("collection.source_registered")

        # 2. collection.access_method_valid
        access = record.get("access_method")
        if access not in ACCESS_METHODS:
            violations.append(ContentViolation(
                rule="collection.access_method_valid",
                message=f"Invalid access method '{access}'. Valid: {list(ACCESS_METHODS.keys())}",
                severity="hard",
                target=source_id,
                details={"access_method": access, "valid": list(ACCESS_METHODS.keys())}
            ))
        else:
            # Check URL routing rules — if source has a URL, verify method matches
            source_entry = next((s for s in sources if s["id"] == source_id), None)
            url = source_entry.get("url", "") if source_entry else ""
            if url:
                for pattern, required_method in URL_ACCESS_RULES.items():
                    if re.search(pattern, url, re.IGNORECASE):
                        if access != required_method:
                            violations.append(ContentViolation(
                                rule="collection.access_method_valid",
                                message=f"URL pattern '{pattern}' requires '{required_method}', got '{access}'",
                                severity="hard",
                                target=source_id,
                                details={"url": url, "required": required_method, "actual": access}
                            ))
                            break
                else:
                    passed.append("collection.access_method_valid")
            else:
                passed.append("collection.access_method_valid")

        # 3. collection.pages_read
        pages = record.get("pages_read", [])
        if not pages:
            violations.append(ContentViolation(
                rule="collection.pages_read",
                message="No page ranges recorded in collection",
                severity="hard",
                target=source_id
            ))
        else:
            passed.append("collection.pages_read")

        # 4. collection.required_sections
        template = EXTRACTION_TEMPLATES.get(source_type, {})
        required_sections = template.get("required_sections", [])
        missing_sections = []
        for section in required_sections:
            items = record.get(section, [])
            if not items:
                missing_sections.append(section)

        if missing_sections:
            violations.append(ContentViolation(
                rule="collection.required_sections",
                message=f"Missing required sections for '{source_type}': {missing_sections}",
                severity="hard",
                target=source_id,
                details={"missing": missing_sections, "required": required_sections}
            ))
        else:
            passed.append("collection.required_sections")

        # 5. collection.minimum_counts
        min_counts = template.get("minimum_counts", {})
        count_failures = []
        for section, min_count in min_counts.items():
            items = record.get(section, [])
            actual_count = len(items) if isinstance(items, list) else 0
            if actual_count < min_count:
                count_failures.append({
                    "section": section,
                    "required": min_count,
                    "actual": actual_count
                })

        if count_failures:
            violations.append(ContentViolation(
                rule="collection.minimum_counts",
                message=f"Sections below minimum counts: {[f['section'] for f in count_failures]}",
                severity="hard",
                target=source_id,
                details={"failures": count_failures}
            ))
        else:
            passed.append("collection.minimum_counts")

        # 6. collection.equations_have_content
        empty_equations = []
        for i, eq in enumerate(record.get("equations", [])):
            content = eq.get("content", "")
            if not content or not str(content).strip():
                empty_equations.append({"index": i, "id": eq.get("id", f"eq_{i}")})

        if empty_equations:
            violations.append(ContentViolation(
                rule="collection.equations_have_content",
                message=f"{len(empty_equations)} equation(s) have empty content",
                severity="hard",
                target=source_id,
                details={"empty_equations": empty_equations}
            ))
        else:
            passed.append("collection.equations_have_content")

        # 7. collection.definitions_have_content
        empty_defs = []
        for i, defn in enumerate(record.get("definitions", [])):
            content = defn.get("content", "")
            if not content or not str(content).strip():
                empty_defs.append({"index": i, "term": defn.get("term", f"def_{i}")})

        if empty_defs:
            violations.append(ContentViolation(
                rule="collection.definitions_have_content",
                message=f"{len(empty_defs)} definition(s) have empty content",
                severity="hard",
                target=source_id,
                details={"empty_definitions": empty_defs}
            ))
        else:
            passed.append("collection.definitions_have_content")

        return CollectionValidationResult(
            valid=len(violations) == 0,
            hard_violations=violations,
            checks_passed=passed,
            source_id=source_id,
            source_type=source_type
        )

    def get_rules_summary(self) -> dict:
        """Return all collection validation rules for display."""
        return {
            "collection_hard_rules": COLLECTION_HARD_RULES,
            "extraction_templates": EXTRACTION_TEMPLATES,
            "access_methods": ACCESS_METHODS,
            "url_access_rules": URL_ACCESS_RULES,
            "completeness_requirements": NODE_COMPLETENESS_REQUIREMENTS
        }


# =============================================================================
# CONTENT INSPECTOR
# =============================================================================

class ContentInspector:
    """
    Content Validation Engine.

    Validates fragment candidates and node structures against
    CONTENT_HARD_RULES and CONTENT_SOFT_RULES from config.py.

    The ContentInspector is the gatekeeper: no content enters library.json
    without passing validation. This mirrors how the lesson Inspector
    blocks deployment of invalid lessons.

    Usage:
        inspector = ContentInspector()
        result = inspector.validate_node(node_data)
        if result.admissible:
            # safe to write to library via Builder
    """

    # Fragment ID pattern: lowercase prefix + underscore + 3 digits
    FRAGMENT_ID_PATTERN = re.compile(r'^[a-z][a-z0-9_]*_\d{3}$')

    # Node ID pattern: snake_case only
    NODE_ID_PATTERN = re.compile(r'^[a-z][a-z0-9_]*$')

    # Compiled LaTeX artifact patterns
    _artifact_patterns = None

    @classmethod
    def _get_artifact_patterns(cls):
        if cls._artifact_patterns is None:
            cls._artifact_patterns = [re.compile(p) for p in LATEX_ARTIFACTS]
        return cls._artifact_patterns

    def validate_node(self, node_data: dict) -> ContentValidationResult:
        """
        Validate a complete node (metadata + pool + sub_topics).

        Args:
            node_data: Dict with keys: node_id, title, layer, candidates, sub_topics
                       (the candidate file format from Quarry)

        Returns:
            ContentValidationResult with admissible flag and violations
        """
        hard = []
        soft = []
        passed = []
        node_id = node_data.get("node_id", node_data.get("id", "unknown"))
        candidates = node_data.get("candidates", node_data.get("pool", []))
        sub_topics = node_data.get("sub_topics", [])

        # --- Node-level checks ---
        hard.extend(self._check_node_id(node_id))
        hard.extend(self._check_node_layer(node_data))
        hard.extend(self._check_node_has_intuition(node_id, candidates))
        hard.extend(self._check_node_intuition_first(node_id, candidates))

        if not any(v.rule == "node.id_format" for v in hard):
            passed.append("node.id_format")
        if not any(v.rule == "node.layer_valid" for v in hard):
            passed.append("node.layer_valid")
        if not any(v.rule == "node.has_intuition" for v in hard):
            passed.append("node.has_intuition")
        if not any(v.rule == "node.intuition_first" for v in hard):
            passed.append("node.intuition_first")

        # --- Fragment-level checks ---
        seen_ids = set()
        for frag in candidates:
            frag_violations = self._validate_fragment(frag, node_id, seen_ids)
            for v in frag_violations:
                if v.severity == "hard":
                    hard.append(v)
                else:
                    soft.append(v)
            seen_ids.add(frag.get("id", ""))

        # Track passed fragment rules (if no violations of that rule exist)
        frag_hard_rules = {"fragment.id_format", "fragment.type_valid", "fragment.format_valid",
                           "fragment.content_nonempty", "fragment.source_reference",
                           "fragment.latex_valid", "fragment.id_unique", "fragment.type_format_match"}
        frag_soft_rules = {"fragment.source_page", "fragment.source_quote", "fragment.verified"}
        for rule in frag_hard_rules:
            if not any(v.rule == rule for v in hard):
                passed.append(rule)
        for rule in frag_soft_rules:
            if not any(v.rule == rule for v in soft):
                passed.append(rule)

        # --- Sub-topic checks ---
        pool_ids = {f.get("id") for f in candidates}
        if sub_topics:
            st_violations = self._validate_subtopics(sub_topics, pool_ids, node_id)
            for v in st_violations:
                if v.severity == "hard":
                    hard.append(v)
                else:
                    soft.append(v)

            st_hard_rules = {"subtopic.fragments_exist", "subtopic.dimensions_valid",
                             "subtopic.order_sequential", "subtopic.prereqs_valid"}
            for rule in st_hard_rules:
                if not any(v.rule == rule for v in hard):
                    passed.append(rule)

            # Soft: dimension coverage
            soft.extend(self._check_dimension_coverage(sub_topics, node_id))
            if not any(v.rule == "subtopic.dimension_coverage" for v in soft):
                passed.append("subtopic.dimension_coverage")

        # Soft: example count
        soft.extend(self._check_example_count(node_id, candidates))
        if not any(v.rule == "node.example_count" for v in soft):
            passed.append("node.example_count")

        # Soft: equation locations
        soft.extend(self._check_equation_locations(node_id, candidates))
        if not any(v.rule == "node.equation_location" for v in soft):
            passed.append("node.equation_location")

        return ContentValidationResult(
            admissible=len(hard) == 0,
            hard_violations=hard,
            soft_warnings=soft,
            checks_passed=passed,
            node_id=node_id,
            fragment_count=len(candidates)
        )

    def _validate_fragment(self, frag: dict, node_id: str, seen_ids: set) -> list:
        """Validate a single fragment. Returns list of ContentViolation."""
        violations = []
        frag_id = frag.get("id", "<missing>")
        target = f"{node_id}/{frag_id}"

        # HARD: id format
        if not frag.get("id") or not self.FRAGMENT_ID_PATTERN.match(frag["id"]):
            violations.append(ContentViolation(
                rule="fragment.id_format",
                message=f"Fragment ID '{frag_id}' doesn't match pattern {{prefix}}_{{NNN}}",
                severity="hard",
                target=target,
                details={"id": frag_id, "expected_pattern": "{prefix}_{NNN}"}
            ))

        # HARD: id unique
        if frag.get("id") in seen_ids:
            violations.append(ContentViolation(
                rule="fragment.id_unique",
                message=f"Duplicate fragment ID: '{frag_id}'",
                severity="hard",
                target=target,
                details={"duplicate_id": frag_id}
            ))

        # HARD: type valid
        frag_type = frag.get("type")
        if frag_type not in FRAGMENT_TYPES:
            violations.append(ContentViolation(
                rule="fragment.type_valid",
                message=f"Invalid fragment type: '{frag_type}'",
                severity="hard",
                target=target,
                details={"type": frag_type, "valid_types": FRAGMENT_TYPES}
            ))

        # HARD: format valid
        frag_format = frag.get("format")
        if frag_format not in FRAGMENT_FORMATS:
            violations.append(ContentViolation(
                rule="fragment.format_valid",
                message=f"Invalid format: '{frag_format}'",
                severity="hard",
                target=target,
                details={"format": frag_format, "valid_formats": FRAGMENT_FORMATS}
            ))

        # HARD: content non-empty
        content = frag.get("content", "")
        if not content or not content.strip():
            violations.append(ContentViolation(
                rule="fragment.content_nonempty",
                message=f"Fragment '{frag_id}' has empty content",
                severity="hard",
                target=target
            ))

        # HARD: source reference
        if not frag.get("file"):
            violations.append(ContentViolation(
                rule="fragment.source_reference",
                message=f"Fragment '{frag_id}' missing 'file' source reference",
                severity="hard",
                target=target
            ))

        # HARD: type/format match (equations and derivations must be latex)
        if frag_type in ("equation", "derivation") and frag_format == "text":
            violations.append(ContentViolation(
                rule="fragment.type_format_match",
                message=f"Fragment '{frag_id}' is type '{frag_type}' but format is 'text' (should be 'latex')",
                severity="hard",
                target=target,
                details={"type": frag_type, "format": frag_format}
            ))

        # HARD: LaTeX artifact check (only for latex format)
        if frag_format == "latex" and content:
            artifacts = self._check_latex_artifacts(content)
            if artifacts:
                violations.append(ContentViolation(
                    rule="fragment.latex_valid",
                    message=f"Fragment '{frag_id}' contains PDF extraction artifacts",
                    severity="hard",
                    target=target,
                    details={"artifacts_found": artifacts}
                ))

        # SOFT: source page
        if not frag.get("source_page"):
            violations.append(ContentViolation(
                rule="fragment.source_page",
                message=f"Fragment '{frag_id}' missing source_page for traceability",
                severity="soft",
                target=target
            ))

        # SOFT: source quote
        if not frag.get("source_quote"):
            violations.append(ContentViolation(
                rule="fragment.source_quote",
                message=f"Fragment '{frag_id}' missing source_quote for verification",
                severity="soft",
                target=target
            ))

        # SOFT: verified flag
        if not frag.get("verified"):
            violations.append(ContentViolation(
                rule="fragment.verified",
                message=f"Fragment '{frag_id}' not marked as verified",
                severity="soft",
                target=target
            ))

        return violations

    def _validate_subtopics(self, sub_topics: list, pool_ids: set, node_id: str) -> list:
        """Validate sub-topic structure. Returns list of ContentViolation."""
        violations = []
        st_ids = {st.get("id") for st in sub_topics}

        for i, st in enumerate(sub_topics):
            st_id = st.get("id", f"<index_{i}>")
            target = f"{node_id}/{st_id}"

            # HARD: fragments exist in pool
            for frag_ref in st.get("fragment_refs", []):
                if frag_ref not in pool_ids:
                    violations.append(ContentViolation(
                        rule="subtopic.fragments_exist",
                        message=f"Sub-topic '{st_id}' references fragment '{frag_ref}' not in pool",
                        severity="hard",
                        target=target,
                        details={"missing_fragment": frag_ref}
                    ))

            # HARD: reasoning moves / dimensions valid
            for move in st.get("reasoning_moves_targeted", []):
                if move not in REASONING_MOVES:
                    violations.append(ContentViolation(
                        rule="subtopic.dimensions_valid",
                        message=f"Sub-topic '{st_id}' targets invalid reasoning move: '{move}'",
                        severity="hard",
                        target=target,
                        details={"invalid_move": move, "valid": REASONING_MOVES}
                    ))
            for dim in st.get("dimensions_targeted", []):
                if dim not in DIMENSIONS:
                    violations.append(ContentViolation(
                        rule="subtopic.dimensions_valid",
                        message=f"Sub-topic '{st_id}' targets invalid dimension: '{dim}'",
                        severity="hard",
                        target=target,
                        details={"invalid_dimension": dim, "valid": DIMENSIONS}
                    ))

            # HARD: order sequential
            expected_order = i + 1
            actual_order = st.get("order")
            if actual_order != expected_order:
                violations.append(ContentViolation(
                    rule="subtopic.order_sequential",
                    message=f"Sub-topic '{st_id}' has order {actual_order}, expected {expected_order}",
                    severity="hard",
                    target=target,
                    details={"expected": expected_order, "actual": actual_order}
                ))

            # HARD: prerequisites reference existing sub-topics
            for prereq in st.get("prerequisites", []):
                if prereq not in st_ids:
                    violations.append(ContentViolation(
                        rule="subtopic.prereqs_valid",
                        message=f"Sub-topic '{st_id}' has prerequisite '{prereq}' not in sub-topic list",
                        severity="hard",
                        target=target,
                        details={"missing_prereq": prereq}
                    ))

        return violations

    def _check_node_id(self, node_id: str) -> list:
        """Check node ID is valid snake_case."""
        if not node_id or not self.NODE_ID_PATTERN.match(node_id):
            return [ContentViolation(
                rule="node.id_format",
                message=f"Node ID '{node_id}' is not valid snake_case",
                severity="hard",
                target=node_id
            )]
        return []

    def _check_node_layer(self, node_data: dict) -> list:
        """Check node layer is a non-negative integer."""
        layer = node_data.get("layer")
        if layer is None or not isinstance(layer, int) or layer < 0:
            return [ContentViolation(
                rule="node.layer_valid",
                message=f"Node layer must be a non-negative integer, got: {layer}",
                severity="hard",
                target=node_data.get("node_id", node_data.get("id", "unknown")),
                details={"layer": layer}
            )]
        return []

    def _check_node_has_intuition(self, node_id: str, candidates: list) -> list:
        """Check node has at least one intuition fragment."""
        has_intuition = any(f.get("type") == "intuition" for f in candidates)
        if not has_intuition and len(candidates) > 0:
            return [ContentViolation(
                rule="node.has_intuition",
                message=f"Node '{node_id}' has no 'intuition' fragments",
                severity="hard",
                target=node_id,
                details={"types_found": list(set(f.get("type") for f in candidates))}
            )]
        return []

    def _check_node_intuition_first(self, node_id: str, candidates: list) -> list:
        """Check first fragment is an intuition fragment."""
        if candidates and candidates[0].get("type") != "intuition":
            return [ContentViolation(
                rule="node.intuition_first",
                message=f"First fragment in '{node_id}' is '{candidates[0].get('type')}', must be 'intuition'",
                severity="hard",
                target=node_id,
                details={"first_type": candidates[0].get("type")}
            )]
        return []

    def _check_latex_artifacts(self, content: str) -> list:
        """Check for PDF extraction artifacts in LaTeX content."""
        found = []
        for pattern in self._get_artifact_patterns():
            matches = pattern.findall(content)
            if matches:
                found.extend(matches[:3])  # Cap at 3 examples per pattern
        return found

    def _check_example_count(self, node_id: str, candidates: list) -> list:
        """Soft: check node has at least 2 example fragments."""
        example_count = sum(1 for f in candidates if f.get("type") == "example")
        if example_count < 2 and len(candidates) > 0:
            return [ContentViolation(
                rule="node.example_count",
                message=f"Node '{node_id}' has {example_count} example fragments (recommend >= 2)",
                severity="soft",
                target=node_id,
                details={"example_count": example_count}
            )]
        return []

    def _check_equation_locations(self, node_id: str, candidates: list) -> list:
        """Soft: check equation fragments have location references."""
        violations = []
        for frag in candidates:
            if frag.get("type") == "equation" and not frag.get("location"):
                violations.append(ContentViolation(
                    rule="node.equation_location",
                    message=f"Equation fragment '{frag.get('id')}' missing 'location' reference",
                    severity="soft",
                    target=f"{node_id}/{frag.get('id')}",
                    details={"fragment_id": frag.get("id")}
                ))
        return violations

    def _check_dimension_coverage(self, sub_topics: list, node_id: str) -> list:
        """Soft: check sub-topics collectively cover reasoning moves (or legacy dimensions)."""
        # Check reasoning moves first (new system)
        moves_covered = set()
        for st in sub_topics:
            for move in st.get("reasoning_moves_targeted", []):
                moves_covered.add(move)

        # If any sub-topic has reasoning_moves_targeted, check that system
        if moves_covered:
            # Soft check: at least 3 distinct reasoning moves across sub-topics
            from librarian.core.config import MIN_REASONING_MOVES_PER_CONCEPT
            if len(moves_covered) < MIN_REASONING_MOVES_PER_CONCEPT:
                return [ContentViolation(
                    rule="subtopic.dimension_coverage",
                    message=f"Node '{node_id}' sub-topics cover only {len(moves_covered)} reasoning moves (recommend >= {MIN_REASONING_MOVES_PER_CONCEPT})",
                    severity="soft",
                    target=node_id,
                    details={"covered_moves": sorted(moves_covered), "min_recommended": MIN_REASONING_MOVES_PER_CONCEPT}
                )]
            return []

        # Fall back to legacy dimension coverage check
        dim_covered = set()
        for st in sub_topics:
            for dim in st.get("dimensions_targeted", []):
                dim_covered.add(dim)

        missing = set(DIMENSIONS) - dim_covered
        if missing:
            return [ContentViolation(
                rule="subtopic.dimension_coverage",
                message=f"Node '{node_id}' sub-topics don't cover dimensions: {sorted(missing)}",
                severity="soft",
                target=node_id,
                details={"missing_dimensions": sorted(missing), "covered": sorted(dim_covered)}
            )]
        return []

    def get_rules_summary(self) -> dict:
        """Return all content validation rules for display."""
        return {
            "hard_rules": CONTENT_HARD_RULES,
            "soft_rules": CONTENT_SOFT_RULES,
            "fragment_types": FRAGMENT_TYPES,
            "fragment_formats": FRAGMENT_FORMATS,
            "latex_artifact_patterns": LATEX_ARTIFACTS,
            "reasoning_moves": REASONING_MOVES,
            "dimensions": DIMENSIONS
        }


# =============================================================================
# QUARRY
# =============================================================================

class Quarry:
    """
    The Content Quarry - extraction pipeline operations.

    The Quarry manages the flow of content from source materials to
    library-ready fragments. It handles:
    - Source registration (cataloging where content comes from)
    - Raw content storage (preserving originals)
    - Candidate extraction (storing fragment candidates)
    - Candidate retrieval (for review and validation)

    The Quarry does NOT validate content — that is the ContentInspector's job.
    The Quarry does NOT write to library.json — that is the Builder's job.
    """

    def __init__(self, base_path: str = None):
        if base_path is None:
            base_path = Path(__file__).parent.parent
        self.base_path = Path(base_path)
        self.sources_path = self.base_path / "librarian" / "core" / "sources.json"
        self.raw_dir = self.base_path / "sources" / "raw"
        self.candidates_dir = self.base_path / "sources" / "candidates"
        self.collections_dir = self.base_path / "sources" / "collections"

    def _ensure_dirs(self):
        """Create directories if they don't exist."""
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.candidates_dir.mkdir(parents=True, exist_ok=True)
        self.collections_dir.mkdir(parents=True, exist_ok=True)

    def _load_sources(self) -> dict:
        """Load sources registry."""
        if self.sources_path.exists():
            with open(self.sources_path, encoding='utf-8') as f:
                return json.load(f)
        return {"schema_version": "1.0", "sources": []}

    def _save_sources(self, data: dict):
        """Save sources registry."""
        with open(self.sources_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    # ==================== SOURCE OPERATIONS ====================

    def register_source(self, source_data: dict) -> dict:
        """
        Register a new content source.

        Required: id, title, type
        Optional: url, covers_nodes, authors, notes

        Returns: {"success": True, "source_id": "..."} or error
        """
        source_id = source_data.get("id")
        if not source_id:
            return {"success": False, "error": "Source must have an 'id'"}

        source_type = source_data.get("type", "textbook_chapter")
        if source_type not in SOURCE_TYPES:
            return {"success": False, "error": f"Invalid type '{source_type}'. Valid: {SOURCE_TYPES}"}

        registry = self._load_sources()

        # Check for duplicates
        if any(s["id"] == source_id for s in registry["sources"]):
            return {"success": False, "error": f"Source '{source_id}' already registered"}

        entry = {
            "id": source_id,
            "type": source_type,
            "title": source_data.get("title", ""),
            "authors": source_data.get("authors", []),
            "url": source_data.get("url"),
            "local_path": None,
            "fetched": None,
            "status": "registered",
            "covers_nodes": source_data.get("covers_nodes", source_data.get("covers", [])),
            "notes": source_data.get("notes", "")
        }

        registry["sources"].append(entry)
        self._save_sources(registry)

        return {"success": True, "source_id": source_id, "status": "registered"}

    def store_raw(self, source_id: str, content: str) -> dict:
        """
        Store raw fetched content for a source.

        The content is written to sources/raw/{source_id}.md and NEVER modified after.
        Updates source status to 'fetched' in registry.

        Returns: {"success": True, "path": "...", "size": N}
        """
        self._ensure_dirs()
        registry = self._load_sources()

        source = next((s for s in registry["sources"] if s["id"] == source_id), None)
        if source is None:
            return {"success": False, "error": f"Source '{source_id}' not registered. Register first."}

        raw_path = self.raw_dir / f"{source_id}.md"
        with open(raw_path, 'w', encoding='utf-8') as f:
            f.write(content)

        source["local_path"] = str(raw_path.relative_to(self.base_path))
        source["fetched"] = datetime.now().isoformat()
        source["status"] = "fetched"
        self._save_sources(registry)

        return {"success": True, "path": str(raw_path), "size": len(content)}

    def store_raw_from_file(self, source_id: str, file_path: str) -> dict:
        """
        Store raw content from an existing file.

        Reads the file and stores it via store_raw().
        """
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"File not found: {file_path}"}

        with open(path, encoding='utf-8') as f:
            content = f.read()

        return self.store_raw(source_id, content)

    # ==================== CANDIDATE OPERATIONS ====================

    def extract_candidates(self, node_id: str, candidates_data: dict) -> dict:
        """
        Store extracted fragment candidates for a node.

        candidates_data should contain:
            node_id, title, layer, chapter, candidates (list of fragments), sub_topics

        Writes to sources/candidates/{node_id}.json.

        Returns: {"success": True, "candidate_count": N}
        """
        self._ensure_dirs()

        if not candidates_data.get("candidates") and not candidates_data.get("pool"):
            return {"success": False, "error": "No candidates provided"}

        # Stamp metadata
        candidates_data["node_id"] = node_id
        candidates_data["extracted_at"] = datetime.now().isoformat()

        candidates_path = self.candidates_dir / f"{node_id}.json"
        with open(candidates_path, 'w', encoding='utf-8') as f:
            json.dump(candidates_data, f, indent=2, ensure_ascii=False)

        # Update source status if source_id provided
        source_id = candidates_data.get("source_id")
        if source_id:
            registry = self._load_sources()
            source = next((s for s in registry["sources"] if s["id"] == source_id), None)
            if source:
                source["status"] = "extracted"
                self._save_sources(registry)

        candidate_list = candidates_data.get("candidates", candidates_data.get("pool", []))
        return {"success": True, "candidate_count": len(candidate_list), "path": str(candidates_path)}

    def extract_candidates_from_file(self, node_id: str, file_path: str) -> dict:
        """
        Store candidates from an existing JSON file.
        """
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"File not found: {file_path}"}

        with open(path, encoding='utf-8') as f:
            data = json.load(f)

        return self.extract_candidates(node_id, data)

    def get_candidates(self, node_id: str) -> Optional[dict]:
        """
        Retrieve candidates for a node.

        Returns: The candidates data dict, or None if no candidates exist.
        """
        candidates_path = self.candidates_dir / f"{node_id}.json"
        if not candidates_path.exists():
            return None

        with open(candidates_path, encoding='utf-8') as f:
            return json.load(f)

    # ==================== COLLECTION OPERATIONS ====================

    def store_collection(self, source_id: str, record: dict) -> dict:
        """
        Validate and store a collection record.

        The collection record is the structured output from reading source material.
        It must pass CollectionValidator before storage.

        Args:
            source_id: The registered source ID
            record: Collection record matching COLLECTION_RECORD_SCHEMA

        Returns: {"success": True, "path": "...", "checks_passed": N} or error with violations
        """
        self._ensure_dirs()

        # Look up source type
        registry = self._load_sources()
        source = next((s for s in registry["sources"] if s["id"] == source_id), None)
        if source is None:
            return {"success": False, "error": f"Source '{source_id}' not registered"}

        source_type = source.get("type", "textbook_chapter")

        # Ensure source_id is in the record
        record["source_id"] = source_id

        # Validate via CollectionValidator
        validator = CollectionValidator(quarry=self)
        result = validator.validate_collection(record, source_type)

        if not result.valid:
            return {
                "success": False,
                "error": "Collection validation failed",
                "validation": result.to_dict()
            }

        # Stamp metadata
        record["validated_at"] = datetime.now().isoformat()
        record["source_type"] = source_type

        # Store collection record
        collection_path = self.collections_dir / f"{source_id}.json"
        with open(collection_path, 'w', encoding='utf-8') as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        # Update source status
        source["status"] = "collected"
        self._save_sources(registry)

        return {
            "success": True,
            "path": str(collection_path),
            "checks_passed": len(result.checks_passed),
            "source_type": source_type
        }

    def store_collection_from_file(self, source_id: str, file_path: str) -> dict:
        """Store a collection record from an existing JSON file."""
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"File not found: {file_path}"}

        with open(path, encoding='utf-8') as f:
            record = json.load(f)

        return self.store_collection(source_id, record)

    def get_collection(self, source_id: str) -> Optional[dict]:
        """
        Retrieve a stored collection record.

        Returns: The collection record dict, or None if no collection exists.
        """
        collection_path = self.collections_dir / f"{source_id}.json"
        if not collection_path.exists():
            return None

        with open(collection_path, encoding='utf-8') as f:
            return json.load(f)

    def check_completeness(self, node_id: str) -> dict:
        """
        Check if a node's candidates meet NODE_COMPLETENESS_REQUIREMENTS.

        Evaluates:
        - Minimum fragment types present (e.g., need 3 of 5 types)
        - Required types present (e.g., must have intuition + equation)
        - Minimum total fragment count
        - Minimum distinct source count

        Returns: Dict with complete flag, counts, and list of deficiencies
        """
        candidates = self.get_candidates(node_id)
        if not candidates:
            return {
                "complete": False,
                "node_id": node_id,
                "error": "No candidates found",
                "deficiencies": ["No candidate file exists for this node"]
            }

        cands = candidates.get("candidates", candidates.get("pool", []))
        reqs = NODE_COMPLETENESS_REQUIREMENTS

        # Gather metrics
        types_found = set(c.get("type") for c in cands if c.get("type"))
        sources_found = set(c.get("file") for c in cands if c.get("file"))
        type_counts = {}
        for c in cands:
            t = c.get("type", "unknown")
            type_counts[t] = type_counts.get(t, 0) + 1

        # Check each requirement
        deficiencies = []

        # Min fragment types
        if len(types_found) < reqs["min_fragment_types"]:
            deficiencies.append(
                f"Only {len(types_found)} fragment types ({sorted(types_found)}), "
                f"need {reqs['min_fragment_types']}"
            )

        # Required types
        missing_required = [t for t in reqs["required_types"] if t not in types_found]
        if missing_required:
            deficiencies.append(f"Missing required fragment types: {missing_required}")

        # Min total fragments
        if len(cands) < reqs["min_total_fragments"]:
            deficiencies.append(
                f"Only {len(cands)} fragments, need {reqs['min_total_fragments']}"
            )

        # Min sources
        if len(sources_found) < reqs["min_sources"]:
            deficiencies.append(
                f"Only {len(sources_found)} source(s), need {reqs['min_sources']}"
            )

        return {
            "complete": len(deficiencies) == 0,
            "node_id": node_id,
            "fragment_count": len(cands),
            "min_required": reqs["min_total_fragments"],
            "types_found": sorted(types_found),
            "type_counts": type_counts,
            "min_types_required": reqs["min_fragment_types"],
            "required_types_present": len(missing_required) == 0,
            "missing_required_types": missing_required,
            "source_count": len(sources_found),
            "sources": sorted(sources_found),
            "min_sources_required": reqs["min_sources"],
            "deficiencies": deficiencies,
            "requirements": reqs
        }

    # ==================== QUERY OPERATIONS ====================

    def get_sources(self) -> list:
        """Return all registered sources."""
        registry = self._load_sources()
        return registry["sources"]

    def get_pending_extractions(self) -> list:
        """
        Find unrefined hides: nodes declared in collections but not yet extracted.

        Cross-references collection node_targets with existing candidate files.
        Returns list of {source_id, node_id, source_type} for each pending extraction.
        """
        pending = []

        if not self.collections_dir.exists():
            return pending

        # What's already been extracted?
        extracted_nodes = set()
        if self.candidates_dir.exists():
            for cfile in self.candidates_dir.glob("*.json"):
                extracted_nodes.add(cfile.stem)

        # Check each collection's node_targets
        for cfile in self.collections_dir.glob("*.json"):
            with open(cfile, encoding='utf-8') as f:
                data = json.load(f)
            source_id = data.get("source_id", cfile.stem)
            source_type = data.get("source_type", "unknown")
            targets = data.get("node_targets", [])

            for node_id in targets:
                if node_id not in extracted_nodes:
                    pending.append({
                        "source_id": source_id,
                        "node_id": node_id,
                        "source_type": source_type
                    })

        return pending

    def get_status(self) -> dict:
        """
        Return extraction progress overview.

        Shows: registered sources, fetched count, extracted count,
               candidates per node, total fragments pending.
        """
        registry = self._load_sources()
        sources = registry["sources"]

        status_counts = {"registered": 0, "fetched": 0, "collected": 0, "extracted": 0, "integrated": 0}
        for s in sources:
            st = s.get("status", "registered")
            if st in status_counts:
                status_counts[st] += 1

        # Check collections
        collections_info = {}
        if self.collections_dir.exists():
            for cfile in self.collections_dir.glob("*.json"):
                with open(cfile, encoding='utf-8') as f:
                    data = json.load(f)
                sid = data.get("source_id", cfile.stem)
                eq_count = len(data.get("equations", []))
                def_count = len(data.get("definitions", []))
                collections_info[sid] = {"equations": eq_count, "definitions": def_count}

        # Check candidates
        candidates_info = {}
        if self.candidates_dir.exists():
            for cfile in self.candidates_dir.glob("*.json"):
                with open(cfile, encoding='utf-8') as f:
                    data = json.load(f)
                node_id = data.get("node_id", cfile.stem)
                cands = data.get("candidates", data.get("pool", []))
                candidates_info[node_id] = len(cands)

        # Check pending extractions (unrefined hides)
        pending = self.get_pending_extractions()

        return {
            "sources": status_counts,
            "total_sources": len(sources),
            "collections": collections_info,
            "candidates": candidates_info,
            "total_pending_fragments": sum(candidates_info.values()),
            "pending_extractions": pending,
            "unrefined_count": len(pending)
        }
