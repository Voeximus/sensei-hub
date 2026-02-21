"""
Scientist's Instruments - Measurement tools for understanding assessment.

These instruments observe and measure student learning, providing the Scientist
(Claude) with structured data for judgment calls.

Philosophy: Code handles PRECISION. Claude handles JUDGMENT.
- Instruments gather and calculate
- Claude interprets and decides

All instruments use the Librarian as their data layer.
"""

import sys
import re
import json
from pathlib import Path
from typing import Optional
from datetime import datetime

# Add parent to path for librarian import
sys.path.insert(0, str(Path(__file__).parent.parent))
from librarian.core.librarian import Librarian
from librarian.core.config import (
    MASTERY_THRESHOLD,
    DIMENSIONS,
    REASONING_MOVES,
    REASONING_MOVE_DISPLAY,
    REASONING_MOVE_TIERS,
    MIN_REASONING_MOVES_PER_CONCEPT,
    DEFAULT_REVIEW_INTERVAL,
    INITIAL_EASE_FACTOR
)


class Instruments:
    """
    The Scientist's measurement instruments.

    1. observe_session() - Extract and structure session data
    2. measure_reasoning_moves() - Get reasoning move scores and state (primary)
    3. measure_dimensions() - Legacy dimension scores (backward compat)
    4. find_root_weakness() - Find deepest weak prerequisite
    5. calculate_retention() - Get SM-2 scheduling info
    6. transition_state() - Apply state machine rules

    Constants imported from librarian.core.config:
    - MASTERY_THRESHOLD (0.95)
    - REASONING_MOVES (5 reasoning moves in 3 tiers)
    - DIMENSIONS (6 legacy measurement axes)
    """

    def __init__(self, librarian: Optional[Librarian] = None):
        """
        Initialize with a Librarian instance.
        If none provided, creates one with default paths.
        """
        self.librarian = librarian or Librarian()

    # =========================================================================
    # INSTRUMENT 1: Observer
    # =========================================================================

    def observe_session(self, lesson_id: str) -> dict:
        """
        Extract and structure all data from a completed lesson session.

        The Observer captures:
        - Gate responses (what student articulated)
        - Attempt counts (how many tries per gate)
        - Navigation patterns (back-tracking, skipping)
        - Flags (confusion markers, help requests)

        Returns structured data ready for Scientist interpretation.

        Args:
            lesson_id: The lesson identifier (e.g., "scaling_laws")

        Returns:
            dict with session data or empty dict if not found
        """
        session = self.librarian.get_session_by_lesson(lesson_id)

        if not session:
            return {
                "found": False,
                "lesson_id": lesson_id,
                "message": "No session found for this lesson"
            }

        # Extract gate responses
        concept_id = (session.get("concepts") or [None])[0]
        gate_responses = []
        for response in session.get("gate_responses", []):
            gate_responses.append({
                "gate_id": response.get("gate_id"),
                "gate_type": response.get("gate_type"),
                "concept_id": concept_id,
                "response_text": response.get("response"),
                "attempt_number": response.get("attempt", 1),
                "submitted_at": response.get("submitted_at")
            })

        # Extract navigation data
        navigation = session.get("navigation", {})

        # Extract flags
        flags = session.get("flags", [])

        # Compile observation
        return {
            "found": True,
            "lesson_id": lesson_id,
            "session_id": session.get("session_id"),
            "timestamp": session.get("started_at"),
            "concepts_covered": session.get("concepts", []),
            "gate_responses": gate_responses,
            "total_gates": len(gate_responses),
            "navigation": {
                "back_count": navigation.get("back_count", 0),
                "revisits": navigation.get("revisits", []),
                "completion_order": navigation.get("completion_order", [])
            },
            "flags": flags,
            "flag_count": len(flags)
        }

    # =========================================================================
    # INSTRUMENT 2: Reasoning Move Scorer
    # =========================================================================

    def measure_reasoning_moves(self, concept_id: str) -> dict:
        """
        Get reasoning move scores and mastery state for a concept.

        Reports:
        - All tested reasoning move scores (0.0 to 1.0)
        - Which moves are blocking (tested but < 0.95)
        - Untested moves
        - Current mastery state
        - Whether concept is operational

        Args:
            concept_id: The concept to measure

        Returns:
            dict with reasoning move scores and analysis
        """
        mastery = self.librarian.get_mastery(concept_id)

        if not mastery:
            return {
                "found": False,
                "concept_id": concept_id,
                "message": "No mastery record for this concept"
            }

        # Check which scoring system this concept uses
        uses_reasoning = self.librarian._has_reasoning_scores(concept_id)

        if uses_reasoning:
            scores = self.librarian.get_reasoning_scores(concept_id)
            blocking = self.librarian.get_blocking_dimensions(concept_id)
            tested = {k: v for k, v in scores.items() if v is not None}
            untested = [m for m in REASONING_MOVES if scores.get(m) is None]
            avg_score = sum(tested.values()) / len(tested) if tested else 0.0

            return {
                "found": True,
                "concept_id": concept_id,
                "score_type": "reasoning_moves",
                "state": mastery.get("state", "LOCKED"),
                "scores": scores,
                "blocking": blocking,
                "blocking_count": len(blocking),
                "tested_count": len(tested),
                "untested": untested,
                "untested_count": len(untested),
                "average_score": round(avg_score, 3),
                "min_moves_required": MIN_REASONING_MOVES_PER_CONCEPT,
                "is_operational": len(blocking) == 0 and len(tested) >= MIN_REASONING_MOVES_PER_CONCEPT and mastery.get("state") == "OPERATIONAL",
                "threshold": MASTERY_THRESHOLD
            }
        else:
            # Fall back to legacy dimensions
            return self.measure_dimensions(concept_id)

    def measure_dimensions(self, concept_id: str) -> dict:
        """
        Legacy: Get dimension scores and mastery state for a concept.

        For concepts still using the 6-dimension system. New concepts
        should use measure_reasoning_moves() instead.

        Args:
            concept_id: The concept to measure

        Returns:
            dict with dimension scores and analysis
        """
        scores = self.librarian.get_dimension_scores(concept_id)
        blocking = self.librarian.get_blocking_dimensions(concept_id)
        mastery = self.librarian.get_mastery(concept_id)

        if not mastery:
            return {
                "found": False,
                "concept_id": concept_id,
                "message": "No mastery record for this concept"
            }

        scored_dimensions = {k: v for k, v in scores.items() if v is not None}
        avg_score = sum(scored_dimensions.values()) / len(scored_dimensions) if scored_dimensions else 0.0

        return {
            "found": True,
            "concept_id": concept_id,
            "score_type": "legacy_dimensions",
            "state": mastery.get("state", "LOCKED"),
            "dimensions": scores,
            "blocking_dimensions": blocking,
            "blocking_count": len(blocking),
            "average_score": round(avg_score, 3),
            "is_operational": len(blocking) == 0 and mastery.get("state") == "OPERATIONAL",
            "threshold": MASTERY_THRESHOLD
        }

    # =========================================================================
    # INSTRUMENT 3: Gap Diagnoser
    # =========================================================================

    def find_root_weakness(self, concept_id: str, depth_limit: int = 5) -> dict:
        """
        Trace back through prerequisites to find the deepest weak concept.

        The Gap Diagnoser doesn't just find what's weak - it finds WHY.
        Uses reasoning moves (preferred) or legacy dimensions depending
        on the concept's scoring system.

        Args:
            concept_id: The concept showing weakness
            depth_limit: How far back to trace (default 5 levels)

        Returns:
            dict with root weakness analysis
        """
        concept = self.librarian.get_node(concept_id)
        if not concept:
            return {
                "found": False,
                "concept_id": concept_id,
                "message": "Concept not found in knowledge graph"
            }

        # Use reasoning moves if available, else legacy dimensions
        current_scores = self.measure_reasoning_moves(concept_id)

        if current_scores.get("is_operational"):
            return {
                "found": True,
                "concept_id": concept_id,
                "has_weakness": False,
                "message": "Concept is operational, no weakness found"
            }

        # Trace back through prerequisites
        weak_chain = []
        visited = set()

        def trace_weakness(cid: str, depth: int) -> Optional[str]:
            """Recursively find deepest weak prerequisite."""
            if depth > depth_limit or cid in visited:
                return None
            visited.add(cid)

            prereqs = self.librarian.get_direct_prerequisites(cid)

            weakest_prereq = None
            for prereq_id in prereqs:
                prereq_scores = self.measure_reasoning_moves(prereq_id)

                if prereq_scores.get("blocking_count", 0) > 0:
                    # Use the right field name depending on score type
                    blocking_key = "blocking" if prereq_scores.get("score_type") == "reasoning_moves" else "blocking_dimensions"
                    weak_chain.append({
                        "concept_id": prereq_id,
                        "depth": depth,
                        "score_type": prereq_scores.get("score_type"),
                        "blocking": prereq_scores.get(blocking_key, prereq_scores.get("blocking", [])),
                        "average_score": prereq_scores.get("average_score", 0)
                    })

                    deeper = trace_weakness(prereq_id, depth + 1)
                    if deeper:
                        weakest_prereq = deeper
                    elif weakest_prereq is None:
                        weakest_prereq = prereq_id

            return weakest_prereq

        root_id = trace_weakness(concept_id, 1)

        # Determine blocking field for current concept
        score_type = current_scores.get("score_type", "legacy_dimensions")
        blocking_key = "blocking" if score_type == "reasoning_moves" else "blocking_dimensions"
        current_blocking = current_scores.get(blocking_key, current_scores.get("blocking", []))

        if not root_id:
            return {
                "found": True,
                "concept_id": concept_id,
                "has_weakness": True,
                "root_cause": concept_id,
                "root_is_self": True,
                "score_type": score_type,
                "blocking": current_blocking,
                "weak_chain": [],
                "diagnosis": f"Weakness is in {concept_id} itself, not prerequisites"
            }

        root_scores = self.measure_reasoning_moves(root_id)
        root_score_type = root_scores.get("score_type", "legacy_dimensions")
        root_blocking_key = "blocking" if root_score_type == "reasoning_moves" else "blocking_dimensions"

        return {
            "found": True,
            "concept_id": concept_id,
            "has_weakness": True,
            "root_cause": root_id,
            "root_is_self": False,
            "score_type": root_score_type,
            "root_blocking": root_scores.get(root_blocking_key, root_scores.get("blocking", [])),
            "root_average_score": root_scores.get("average_score", 0),
            "weak_chain": weak_chain,
            "chain_length": len(weak_chain),
            "diagnosis": f"Root weakness is {root_id}, {len(weak_chain)} concepts deep"
        }

    # =========================================================================
    # INSTRUMENT 4: Retention Scheduler
    # =========================================================================

    def calculate_retention(self, concept_id: str) -> dict:
        """
        Get retention/review scheduling information for a concept.

        The Retention Scheduler uses SM-2 algorithm data to report:
        - Current interval and ease factor
        - When review is due
        - Review history summary
        - Streak information

        Args:
            concept_id: The concept to check

        Returns:
            dict with retention scheduling data
        """
        retention = self.librarian.get_retention(concept_id)

        if not retention:
            return {
                "found": False,
                "concept_id": concept_id,
                "message": "No retention record for this concept"
            }

        # Parse dates
        next_review = retention.get("next_review")
        last_review = retention.get("last_review")

        # Calculate if due
        is_due = False
        days_until_due = None
        if next_review:
            try:
                next_date = datetime.fromisoformat(next_review.replace("Z", "+00:00"))
                now = datetime.now(next_date.tzinfo) if next_date.tzinfo else datetime.now()
                delta = next_date - now
                days_until_due = delta.days
                is_due = days_until_due <= 0
            except (ValueError, TypeError):
                pass

        return {
            "found": True,
            "concept_id": concept_id,
            "interval_days": retention.get("interval", DEFAULT_REVIEW_INTERVAL),
            "ease_factor": retention.get("ease", INITIAL_EASE_FACTOR),
            "streak": retention.get("streak", 0),
            "review_count": retention.get("review_count", 0),
            "next_review": next_review,
            "last_review": last_review,
            "is_due": is_due,
            "days_until_due": days_until_due
        }

    # =========================================================================
    # INSTRUMENT 5: State Transitioner
    # =========================================================================

    def transition_state(self, concept_id: str) -> dict:
        """
        Check and apply state machine transitions.

        This is a thin wrapper around the Librarian's check_and_transition_state(),
        providing the Scientist with state change information.

        State Machine:
            LEARNING -> TESTING: (manual, when lesson complete)
            TESTING -> OPERATIONAL: Mastery Exam passed, all reasoning moves >= 0.95
            OPERATIONAL -> UNSTABLE: review due or gap detected
            UNSTABLE -> TESTING: after review completed

        Args:
            concept_id: The concept to check

        Returns:
            dict with transition result
        """
        return self.librarian.check_and_transition_state(concept_id)

    # =========================================================================
    # INSTRUMENT 6: Lesson Reader
    # =========================================================================

    LESSONS_DIR = Path(__file__).parent.parent / "lessons"

    def extract_gate_metadata(self, concept_id: str, sub_topic_id: str = None) -> dict:
        """
        Extract gate metadata (rubrics, dimensions) from a lesson HTML file.

        This provides the Scientist with structured rubric data without
        needing to parse HTML manually.

        Args:
            concept_id: The concept (e.g., "scaling_laws")
            sub_topic_id: The sub-topic (e.g., "geometric"). If None, uses concept_id.

        Returns:
            dict with:
            - found: bool
            - lesson_file: path to the lesson
            - lesson_type: "lesson" or "remediation"
            - gates: list of gate metadata with rubrics
        """
        sub_topic_id = sub_topic_id or concept_id

        # Try to find the lesson file
        possible_paths = [
            self.LESSONS_DIR / concept_id / f"{sub_topic_id}.html",
            self.LESSONS_DIR / f"{concept_id}.html",
            self.LESSONS_DIR / f"{sub_topic_id}.html",
        ]

        lesson_path = None
        for path in possible_paths:
            if path.exists():
                lesson_path = path
                break

        if not lesson_path:
            return {
                "found": False,
                "concept_id": concept_id,
                "sub_topic_id": sub_topic_id,
                "message": f"Lesson file not found. Tried: {[str(p) for p in possible_paths]}"
            }

        # Read and parse the lesson
        try:
            html_content = lesson_path.read_text(encoding='utf-8')
        except Exception as e:
            return {
                "found": False,
                "lesson_file": str(lesson_path),
                "message": f"Failed to read lesson: {e}"
            }

        # Extract lesson type
        lesson_type = "lesson"
        if 'data-lesson-type="remediation"' in html_content:
            lesson_type = "remediation"

        # Extract gap ID if remediation
        gap_id = None
        gap_match = re.search(r'data-gap-id=["\']([^"\']+)["\']', html_content)
        if gap_match:
            gap_id = gap_match.group(1)

        # Extract target dimension/reasoning move if remediation
        target_dimension = None
        target_reasoning_move = None
        dim_match = re.search(r'data-target-dimension=["\']([^"\']+)["\']', html_content)
        if dim_match:
            target_dimension = dim_match.group(1)
        move_match = re.search(r'data-target-reasoning-move=["\']([^"\']+)["\']', html_content)
        if move_match:
            target_reasoning_move = move_match.group(1)

        # Find all gate sections
        gates = []

        # Pattern to find gate sections with their metadata
        gate_pattern = r'<section[^>]*data-gate-id=["\']([^"\']+)["\'][^>]*data-gate-type=["\']([^"\']+)["\'][^>]*>(.*?)</section>'
        gate_matches = re.findall(gate_pattern, html_content, re.DOTALL | re.IGNORECASE)

        for gate_id, gate_type, gate_content in gate_matches:
            gate_data = {
                "gate_id": gate_id,
                "gate_type": gate_type,
                "reasoning_move": None,
                "dimensions_tested": [],
                "rubric": {}
            }

            # Try to find gate-metadata JSON block
            metadata_pattern = r'<script[^>]*class=["\']gate-metadata["\'][^>]*>(.*?)</script>'
            metadata_match = re.search(metadata_pattern, gate_content, re.DOTALL)

            if metadata_match:
                try:
                    metadata = json.loads(metadata_match.group(1))
                    gate_data["reasoning_move"] = metadata.get("reasoning_move", None)
                    gate_data["dimensions_tested"] = metadata.get("dimensions_tested", [])
                    gate_data["rubric"] = metadata.get("rubric", {})
                except json.JSONDecodeError:
                    gate_data["parse_error"] = "Failed to parse gate-metadata JSON"

            gates.append(gate_data)

        return {
            "found": True,
            "concept_id": concept_id,
            "sub_topic_id": sub_topic_id,
            "lesson_file": str(lesson_path.relative_to(self.LESSONS_DIR.parent)),
            "lesson_type": lesson_type,
            "gap_id": gap_id,
            "target_dimension": target_dimension,
            "target_reasoning_move": target_reasoning_move,
            "gates": gates,
            "gate_count": len(gates)
        }

    def get_rubric_for_gate(self, concept_id: str, gate_id: str,
                            sub_topic_id: str = None) -> dict:
        """
        Get the rubric for a specific gate.

        Convenience method for the Scientist to quickly get scoring criteria.

        Args:
            concept_id: The concept
            gate_id: The specific gate ID
            sub_topic_id: The sub-topic (optional)

        Returns:
            dict with rubric or error message
        """
        metadata = self.extract_gate_metadata(concept_id, sub_topic_id)

        if not metadata.get("found"):
            return metadata

        for gate in metadata.get("gates", []):
            if gate["gate_id"] == gate_id:
                return {
                    "found": True,
                    "gate_id": gate_id,
                    "gate_type": gate["gate_type"],
                    "reasoning_move": gate.get("reasoning_move"),
                    "dimensions_tested": gate["dimensions_tested"],
                    "rubric": gate["rubric"]
                }

        return {
            "found": False,
            "gate_id": gate_id,
            "message": f"Gate {gate_id} not found in lesson"
        }

    # =========================================================================
    # CONVENIENCE METHODS
    # =========================================================================

    def full_assessment(self, concept_id: str, sub_topic_id: str = None) -> dict:
        """
        Run all instruments on a concept and compile results.

        This gives the Scientist a complete picture in one call.
        Uses reasoning moves if available, falls back to legacy dimensions.

        Args:
            concept_id: The concept to assess
            sub_topic_id: Optional sub-topic for lesson metadata

        Returns:
            dict with all instrument outputs
        """
        return {
            "concept_id": concept_id,
            "sub_topic_id": sub_topic_id,
            "scores": self.measure_reasoning_moves(concept_id),
            "root_weakness": self.find_root_weakness(concept_id),
            "retention": self.calculate_retention(concept_id),
            "state_check": self.transition_state(concept_id),
            "lesson_metadata": self.extract_gate_metadata(concept_id, sub_topic_id)
        }

    def get_review_queue(self) -> list[dict]:
        """
        Get all concepts due for review, ordered by urgency.

        Returns:
            list of concepts due for review with retention info
        """
        due = self.librarian.get_due_reviews()

        # Enrich with retention details
        queue = []
        for review in due:
            concept_id = review["concept"] if isinstance(review, dict) else review
            retention = self.calculate_retention(concept_id)
            queue.append({
                "concept_id": concept_id,
                "days_overdue": abs(retention.get("days_until_due", 0)) if retention.get("is_due") else 0,
                "streak": retention.get("streak", 0),
                "interval": retention.get("interval_days", 3)
            })

        # Sort by days overdue (most urgent first)
        queue.sort(key=lambda x: x["days_overdue"], reverse=True)

        return queue
