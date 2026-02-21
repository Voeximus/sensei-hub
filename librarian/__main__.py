"""
Librarian CLI - Command-line interface for all Librarian operations.

Usage:
    python -m librarian <command> [subcommand] [args]

Commands:
    gap         Manage learning gaps
    dimension   Manage dimension scores
    exam        Mastery Exam operations
    state       Manage concept states
    status      Query student/concept status
    gaps        List gaps
    frontier    Show frontier node
    context     Get full context for a concept
    history     Show session history
    scientist   Composite scoring operations
    subtopic    Sub-topic progression
    cognition   Student cognition patterns
    session     Session data operations
    review      Spaced repetition scheduling
    pattern     Learning pattern detection
    prereq      Prerequisite analysis
    instruments Scientist measurement tools
    workshop    Sculptor lesson tools
    inspector   Lesson validation tools
    quarry      Content extraction pipeline
    sensei      Socratic tutoring tools
"""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime
from .core.librarian import Librarian
from .core.config import STATES, GAP_THRESHOLDS, DIMENSION_DISPLAY

# Add tools to path
sys.path.insert(0, str(Path(__file__).parent.parent))
from tools.instruments import Instruments
from tools.workshop import Workshop
from tools.inspector import Inspector
from tools.quarry import Quarry, ContentInspector, CollectionValidator
from librarian.core.builder import Builder


def output(success: bool, command: str, result=None, error=None):
    """Standard JSON output format."""
    data = {
        "success": success,
        "command": command,
        "timestamp": datetime.now().isoformat()
    }
    if result is not None:
        data["result"] = result
    if error is not None:
        data["error"] = error
    print(json.dumps(data, indent=2, default=str))
    return 0 if success else 1


def _sync_dimension_score(lib: Librarian, concept: str, dimension: str, score: float):
    """Update dimension score in both 'dimensions' and 'dimension_scores' fields.

    update_mastery_dimensions handles syncing both fields and saves once.
    """
    lib.update_mastery_dimensions(concept, {dimension: score})


# ==================== GAP COMMANDS ====================

def cmd_gap_list(args):
    """List active gaps."""
    lib = Librarian()
    gaps = lib.get_active_gaps(args.concept if hasattr(args, 'concept') else None)
    return output(True, "gap list", {
        "count": len(gaps),
        "gaps": gaps
    })


def cmd_gap_resolve(args):
    """Resolve a gap. Enforces GAP_RESOLUTION_THRESHOLD — score must be >= 0.90."""
    from librarian.core.config import GAP_RESOLUTION_THRESHOLD

    lib = Librarian()

    # Find the gap first to get concept and dimension
    all_gaps = lib.records.get("gaps", {}).get("active", [])
    gap = next((g for g in all_gaps if g.get("id") == args.gap_id), None)

    if not gap:
        return output(False, "gap resolve", error=f"Gap not found: {args.gap_id}")

    concept = gap.get("concept")
    score_key = gap.get("reasoning_move") or gap.get("dimension")

    # Enforce resolution threshold
    if args.score < GAP_RESOLUTION_THRESHOLD:
        # Score too low — update score but keep gap active
        gap["score"] = args.score
        if concept and score_key:
            _sync_dimension_score(lib, concept, score_key, args.score)
        lib._save_records()
        return output(False, "gap resolve",
                       error=f"Score {args.score} below resolution threshold {GAP_RESOLUTION_THRESHOLD}. Gap remains active.")

    # Score passes threshold — resolve
    success = lib.complete_remediation(args.gap_id, success=True, new_score=args.score)
    if not success:
        return output(False, "gap resolve", error=f"Failed to resolve gap: {args.gap_id}")

    # Update the score in mastery
    if concept and score_key:
        _sync_dimension_score(lib, concept, score_key, args.score)

    # Check if concept should transition to OPERATIONAL
    state_result = None
    if concept:
        state_result = check_operational_transition(lib, concept)

    return output(True, "gap resolve", {
        "gap_id": args.gap_id,
        "concept": concept,
        "score_key": score_key,
        "new_score": args.score,
        "threshold": GAP_RESOLUTION_THRESHOLD,
        "status": "resolved",
        "state_transition": state_result
    })


def cmd_gap_fail(args):
    """Fail a gap remediation."""
    lib = Librarian()

    # Find the gap
    all_gaps = lib.records.get("gaps", {}).get("active", [])
    gap = next((g for g in all_gaps if g.get("id") == args.gap_id), None)

    if not gap:
        return output(False, "gap fail", error=f"Gap not found: {args.gap_id}")

    score = args.score if hasattr(args, 'score') and args.score else None
    success = lib.complete_remediation(args.gap_id, success=False, new_score=score)

    if not success:
        return output(False, "gap fail", error=f"Failed to update gap: {args.gap_id}")

    return output(True, "gap fail", {
        "gap_id": args.gap_id,
        "status": "active",
        "new_score": score,
        "message": "Remediation marked as failed, gap remains active"
    })


def cmd_gap_create(args):
    """Create a new gap. The 'dimension' arg accepts both reasoning moves and legacy dimensions."""
    lib = Librarian()
    from librarian.core.config import REASONING_MOVES as _RM

    gap_data = {
        "concept": args.concept,
        "score": args.score,
        "evidence": args.evidence,
        "status": "active",
        "recommended_intervention": args.intervention if hasattr(args, 'intervention') and args.intervention else None
    }

    # Tag with reasoning_move or dimension based on the key
    if args.dimension in _RM:
        gap_data["reasoning_move"] = args.dimension
    else:
        gap_data["dimension"] = args.dimension

    gap_id = lib.add_gap(gap_data)

    return output(True, "gap create", {
        "gap_id": gap_id,
        "concept": args.concept,
        "key": args.dimension,
        "score": args.score
    })


def cmd_gap_status(args):
    """Update gap status."""
    lib = Librarian()

    success = lib.update_gap_status(args.gap_id, args.status)

    if not success:
        return output(False, "gap status", error=f"Gap not found: {args.gap_id}")

    return output(True, "gap status", {
        "gap_id": args.gap_id,
        "new_status": args.status
    })


# ==================== DIMENSION COMMANDS ====================

def cmd_dimension_set(args):
    """Set a score (reasoning move or legacy dimension)."""
    lib = Librarian()

    _sync_dimension_score(lib, args.concept, args.dimension, args.score)

    return output(True, "dimension set", {
        "concept": args.concept,
        "key": args.dimension,
        "score": args.score
    })


def cmd_dimension_get(args):
    """Get scores (reasoning moves if available, legacy dimensions otherwise)."""
    lib = Librarian()

    # Try reasoning scores first, fall back to legacy
    reasoning = lib.get_reasoning_scores(args.concept)
    legacy = lib.get_legacy_dimension_scores(args.concept)
    scores = reasoning if reasoning else legacy
    score_type = "reasoning_moves" if reasoning else "legacy_dimensions"

    if scores is None:
        return output(False, "dimension get", error=f"No mastery record for: {args.concept}")

    if hasattr(args, 'dimension') and args.dimension:
        score = scores.get(args.dimension)
        return output(True, "dimension get", {
            "concept": args.concept,
            "key": args.dimension,
            "score": score,
            "type": score_type
        })

    return output(True, "dimension get", {
        "concept": args.concept,
        "scores": scores,
        "type": score_type,
        "reasoning_scores": reasoning or {},
        "legacy_dimension_scores": legacy or {}
    })


def cmd_dimension_check(args):
    """Check if concept is ready for OPERATIONAL."""
    lib = Librarian()

    result = lib.check_concept_operational(args.concept)

    return output(True, "dimension check", {
        "concept": args.concept,
        "ready": result["ready"],
        "reason": result.get("reason", "ready" if result["ready"] else "unknown"),
        "scores": result.get("scores", {}),
        "details": result
    })


# ==================== MASTERY COMMANDS ====================

def cmd_mastery_fix_subtopics(args):
    """
    Migrate existing mastery data to include sub-topic tracking.

    For concepts marked OPERATIONAL but with multiple sub-topics,
    this assumes only the first sub-topic was actually completed and:
    - Creates sub_topics structure
    - Marks first sub-topic as COMPLETE with existing dimension scores
    - Resets concept state to LEARNING
    - Updates progress
    """
    lib = Librarian()
    migrated = []
    skipped = []

    for concept_id, mastery in list(lib.records.get('mastery', {}).items()):
        # Skip if already has sub-topic tracking with data
        existing_subs = mastery.get('sub_topics', {})
        has_completed_subs = any(s.get('state') == 'COMPLETE' for s in existing_subs.values())
        if has_completed_subs:
            skipped.append({"concept": concept_id, "reason": "already_has_subtopic_data"})
            continue

        # Get sub-topics from library
        sub_topics = lib.get_sub_topics(concept_id)
        if not sub_topics:
            skipped.append({"concept": concept_id, "reason": "no_subtopics_in_library"})
            continue

        # Only migrate if there are multiple sub-topics and concept was marked OPERATIONAL
        old_state = mastery.get('state')
        dims = mastery.get('dimension_scores', {})

        if len(sub_topics) > 1 and old_state == 'OPERATIONAL':
            # Assume first sub-topic was completed
            first_st = sub_topics[0]['id']

            mastery['sub_topics'] = {
                first_st: {
                    'state': 'COMPLETE',
                    'dimension_scores': dims.copy(),
                    'migrated': True,
                    'migrated_at': datetime.now().isoformat()
                }
            }

            # Reset state to LEARNING since not all parts done
            mastery['state'] = 'LEARNING'
            mastery['progress'] = 1 / len(sub_topics)

            migrated.append({
                "concept": concept_id,
                "old_state": old_state,
                "new_state": "LEARNING",
                "sub_topics_total": len(sub_topics),
                "marked_complete": first_st,
                "progress": mastery['progress']
            })

        elif len(sub_topics) == 1:
            # Single sub-topic - just add sub_topics structure
            first_st = sub_topics[0]['id']
            mastery['sub_topics'] = {
                first_st: {
                    'state': 'COMPLETE' if old_state == 'OPERATIONAL' else 'AVAILABLE',
                    'dimension_scores': dims.copy() if old_state == 'OPERATIONAL' else {},
                    'migrated': True
                }
            }
            mastery['progress'] = 1.0 if old_state == 'OPERATIONAL' else 0.0
            skipped.append({"concept": concept_id, "reason": "single_subtopic_no_change_needed"})

    lib._save_records()

    return output(True, "mastery fix-subtopics", {
        "migrated_count": len(migrated),
        "migrated": migrated,
        "skipped_count": len(skipped),
        "skipped": skipped
    })


# ==================== REASONING MOVE COMMANDS ====================

def cmd_reasoning_summary(args):
    """Show all reasoning moves with aggregate scores across concepts."""
    lib = Librarian()
    from librarian.core.config import REASONING_MOVES, REASONING_MOVE_DISPLAY, REASONING_MOVE_TIERS

    # Collect scores across all concepts
    move_data = {}
    for move in REASONING_MOVES:
        display = REASONING_MOVE_DISPLAY[move]
        move_data[move] = {
            "label": display["label"],
            "tier": display["tier"],
            "scores": [],
            "contexts": []
        }

    for concept_id, mastery in lib.records.get("mastery", {}).items():
        if not isinstance(mastery, dict):
            continue
        reasoning = mastery.get("reasoning_scores", {})
        for move, score in reasoning.items():
            if move in move_data and score is not None:
                move_data[move]["scores"].append(score)
                move_data[move]["contexts"].append(concept_id)

    # Compute aggregate
    summary = {}
    for move, data in move_data.items():
        if data["scores"]:
            avg = sum(data["scores"]) / len(data["scores"])
            summary[move] = {
                "label": data["label"],
                "tier": data["tier"],
                "average": round(avg, 2),
                "tested_in": data["contexts"],
                "test_count": len(data["scores"])
            }
        else:
            summary[move] = {
                "label": data["label"],
                "tier": data["tier"],
                "average": None,
                "tested_in": [],
                "test_count": 0
            }

    # Organize by tier
    by_tier = {}
    for tier_id, tier_info in REASONING_MOVE_TIERS.items():
        tier_moves = {k: v for k, v in summary.items()
                     if v["tier"] == tier_id}
        by_tier[tier_id] = {
            "label": tier_info["label"],
            "moves": tier_moves
        }

    tested = sum(1 for m in summary.values() if m["test_count"] > 0)
    untested = len(REASONING_MOVES) - tested

    return output(True, "reasoning summary", {
        "total_moves": len(REASONING_MOVES),
        "tested": tested,
        "untested": untested,
        "by_tier": by_tier
    })


def cmd_reasoning_untested(args):
    """Show reasoning moves that have never been tested."""
    lib = Librarian()
    from librarian.core.config import REASONING_MOVES, REASONING_MOVE_DISPLAY

    tested = set()
    for concept_id, mastery in lib.records.get("mastery", {}).items():
        if not isinstance(mastery, dict):
            continue
        for move, score in mastery.get("reasoning_scores", {}).items():
            if score is not None:
                tested.add(move)

    untested = []
    for move in REASONING_MOVES:
        if move not in tested:
            display = REASONING_MOVE_DISPLAY[move]
            untested.append({
                "move": move,
                "label": display["label"],
                "tier": display["tier"],
                "description": display["description"]
            })

    return output(True, "reasoning untested", {
        "untested_count": len(untested),
        "untested": untested
    })


def cmd_migrate_reasoning(args):
    """Migrate student records from dimensions to reasoning moves."""
    lib = Librarian()
    result = lib.migrate_to_reasoning_moves()
    if result.get("already_migrated"):
        return output(True, "migrate reasoning", {"status": "already at schema 3.0"})
    return output(True, "migrate reasoning", result)


# ==================== STATE COMMANDS ====================

def cmd_state_set(args):
    """Set concept state."""
    lib = Librarian()

    # Valid settable states — excludes LOCKED (only set by prerequisite system)
    valid_states = [s for s in STATES if s != "LOCKED"]
    state_upper = args.state.upper()

    if state_upper not in valid_states:
        return output(False, "state set", error=f"Invalid state: {args.state}. Valid: {valid_states}")

    success = lib.update_mastery(args.concept, {"state": state_upper})

    if not success:
        return output(False, "state set", error=f"Concept not found: {args.concept}")

    return output(True, "state set", {
        "concept": args.concept,
        "state": state_upper
    })


def cmd_state_get(args):
    """Get concept state."""
    lib = Librarian()

    mastery = lib.get_mastery(args.concept)
    if mastery is None:
        return output(True, "state get", {
            "concept": args.concept,
            "state": "AVAILABLE",
            "has_mastery_record": False
        })

    return output(True, "state get", {
        "concept": args.concept,
        "state": mastery.get("state", "AVAILABLE"),
        "has_mastery_record": True
    })


def cmd_state_check(args):
    """Auto-check and transition state if conditions met."""
    lib = Librarian()

    result = lib.check_and_transition_state(args.concept)

    return output(True, "state check", result)


# ==================== QUERY COMMANDS ====================

def cmd_status(args):
    """Get status summary."""
    lib = Librarian()

    if hasattr(args, 'concept') and args.concept:
        # Single concept status
        mastery = lib.get_mastery(args.concept)
        gaps = lib.get_active_gaps(args.concept)
        dimensions = lib.get_dimension_scores(args.concept)

        return output(True, "status", {
            "concept": args.concept,
            "state": mastery.get("state") if mastery else "AVAILABLE",
            "dimensions": dimensions or {},
            "dimension_scores": mastery.get("dimension_scores", {}) if mastery else {},
            "active_gaps": len(gaps),
            "gaps": gaps,
            "blocking": mastery.get("blocking", []) if mastery else []
        })

    # Full student summary
    summary = lib.get_student_summary()
    gaps = lib.get_active_gaps()

    return output(True, "status", {
        "student": summary,
        "active_gaps": len(gaps),
        "gaps_summary": [{"id": g.get("id"), "concept": g.get("concept"), "dimension": g.get("dimension")} for g in gaps]
    })


def cmd_gaps(args):
    """List gaps."""
    lib = Librarian()

    if hasattr(args, 'resolved') and args.resolved:
        gaps = lib.records.get("gaps", {}).get("resolved", [])
        gap_type = "resolved"
    else:
        gaps = lib.get_active_gaps()
        gap_type = "active"

    return output(True, "gaps", {
        "type": gap_type,
        "count": len(gaps),
        "gaps": gaps
    })


def cmd_frontier(args):
    """Get the frontier node (next concept to learn)."""
    lib = Librarian()

    # Get topological order
    all_nodes = list(lib.nodes.keys())
    sorted_nodes = lib.topological_sort(all_nodes)

    mastery = lib.get_all_mastery()

    # Find first workable non-OPERATIONAL node (skip LOCKED concepts)
    mastered = set(lib.get_mastered_concepts())
    for node_id in sorted_nodes:
        state = mastery.get(node_id, {}).get("state", "AVAILABLE")
        if state == "OPERATIONAL":
            continue
        # Skip LOCKED concepts whose prerequisites aren't met
        if state == "LOCKED":
            prereqs = lib.prerequisites.get(node_id, [])
            if not all(p in mastered for p in prereqs):
                continue
        node = lib.get_node(node_id)
        return output(True, "frontier", {
            "concept": node_id,
            "title": node.get("title") if node else node_id,
            "state": state,
            "layer": node.get("layer") if node else None
        })

    return output(True, "frontier", {
        "concept": None,
        "message": "All concepts are OPERATIONAL"
    })


def cmd_context(args):
    """Get full context for a concept (for Sculptor)."""
    lib = Librarian()

    context = lib.get_full_context(args.concept)

    if "error" in context:
        return output(False, "context", error=context["error"])

    return output(True, "context", context)


def cmd_history(args):
    """Get session history."""
    lib = Librarian()

    count = args.count if hasattr(args, 'count') and args.count else 10
    sessions = lib.get_recent_sessions(count)

    return output(True, "history", {
        "count": len(sessions),
        "sessions": sessions
    })


# ==================== EXAM COMMANDS ====================

def cmd_exam_readiness(args):
    """Check if concept is ready for Mastery Exam."""
    lib = Librarian()

    result = lib.is_exam_ready(args.concept)

    return output(True, "exam readiness", result)


def cmd_exam_score(args):
    """
    Score a Mastery Exam — the ONLY path to OPERATIONAL.

    1. Verify exam readiness
    2. Score all reasoning moves against MASTERY_THRESHOLD (0.95)
    3. If ALL pass: transition to OPERATIONAL, cascade unlock dependents
    4. If ANY fail: stay TESTING, create gaps for failing moves
    """
    from librarian.core.config import MASTERY_THRESHOLD, GAP_THRESHOLDS

    lib = Librarian()

    # 1. Verify exam readiness
    readiness = lib.is_exam_ready(args.concept)
    if not readiness["ready"]:
        return output(False, "exam score",
                      error=f"Concept not ready for exam: {readiness.get('reason')}",
                      result=readiness)

    # 2. Parse scores
    try:
        scores = json.loads(args.reasoning_moves)
    except json.JSONDecodeError as e:
        return output(False, "exam score", error=f"Invalid JSON: {e}")

    concept = args.concept

    # 3. Store scores at concept level
    mastery = lib.get_mastery(concept) or {}
    reasoning = mastery.get("reasoning_scores", {})
    reasoning.update(scores)
    lib.update_mastery(concept, {"reasoning_scores": reasoning})

    # 4. Check each move against MASTERY_THRESHOLD
    failing_moves = {k: v for k, v in scores.items() if v < MASTERY_THRESHOLD}
    passing_moves = {k: v for k, v in scores.items() if v >= MASTERY_THRESHOLD}

    if not failing_moves:
        # ALL PASS — transition to OPERATIONAL
        state_result = check_operational_transition(lib, concept)

        return output(True, "exam score", {
            "concept": concept,
            "result": "PASSED",
            "scores": scores,
            "threshold": MASTERY_THRESHOLD,
            "state_transition": state_result
        })
    else:
        # FAIL — create gaps for failing moves, stay TESTING
        new_gaps = []
        for move, score in failing_moves.items():
            existing_gaps = lib.get_active_gaps(concept)
            already_has_gap = any(g.get("reasoning_move") == move for g in existing_gaps)

            if not already_has_gap:
                gap_data = {
                    "concept": concept,
                    "reasoning_move": move,
                    "score": score,
                    "status": "active",
                    "evidence": f"Mastery Exam: '{move}' scored {score} (threshold {MASTERY_THRESHOLD})"
                }
                gap_id = lib.add_gap(gap_data)
                new_gaps.append({"gap_id": gap_id, "move": move, "score": score})

        return output(True, "exam score", {
            "concept": concept,
            "result": "FAILED",
            "scores": scores,
            "threshold": MASTERY_THRESHOLD,
            "passing_moves": passing_moves,
            "failing_moves": failing_moves,
            "new_gaps_created": new_gaps,
            "next_step": "Remediate failing moves, then re-take exam"
        })


# ==================== SCIENTIST COMMANDS ====================

def check_operational_transition(lib: Librarian, concept: str) -> dict:
    """Check if concept should transition to OPERATIONAL and do it if ready.

    Delegates to lib.check_concept_operational() — single source of truth.
    OPERATIONAL requires: all sub-topics complete, no active gaps,
    all reasoning moves >= MASTERY_THRESHOLD (0.95), min 3 distinct moves.
    """
    from librarian.core.config import MASTERY_THRESHOLD

    mastery = lib.get_mastery(concept)
    if not mastery:
        return {"transitioned": False, "reason": "no_mastery_record"}

    current_state = mastery.get("state", "AVAILABLE")

    # Delegate to the single comprehensive checker
    op_check = lib.check_concept_operational(concept)

    if op_check["ready"] and current_state != "OPERATIONAL":
        lib.update_mastery(concept, {"state": "OPERATIONAL"})

        # Cascade: check if any dependents should unlock
        unlocked = _cascade_unlock_dependents(lib, concept)

        return {
            "transitioned": True,
            "previous_state": current_state,
            "new_state": "OPERATIONAL",
            "reason": "all_moves_above_mastery_threshold",
            "threshold": MASTERY_THRESHOLD,
            "unlocked_dependents": unlocked
        }

    return {
        "transitioned": False,
        "previous_state": current_state,
        "reason": op_check.get("reason", "already_operational") if not op_check["ready"] else "already_operational"
    }


def _cascade_unlock_dependents(lib: Librarian, concept: str) -> list:
    """After concept becomes OPERATIONAL, unlock any dependents whose prereqs are all met."""
    mastered = set(lib.get_mastered_concepts())
    dependents = lib.dependents.get(concept, [])
    unlocked = []

    for dep_id in dependents:
        dep_mastery = lib.get_mastery(dep_id)
        dep_state = dep_mastery.get("state", "LOCKED") if dep_mastery else "LOCKED"

        # Only unlock LOCKED concepts
        if dep_state != "LOCKED":
            continue

        prereqs = lib.prerequisites.get(dep_id, [])
        if all(p in mastered for p in prereqs):
            lib.update_mastery(dep_id, {"state": "AVAILABLE"})
            unlocked.append(dep_id)

    return unlocked


def cmd_scientist_score_remediation(args):
    """
    Composite operation: Score a remediation.

    Handles gaps tagged with either 'reasoning_move' or 'dimension' (legacy).

    Enforces GAP_RESOLUTION_THRESHOLD: gap only resolves if score >= threshold.
    Otherwise the gap stays active with updated score.

    1. Update scores
    2. Check against GAP_RESOLUTION_THRESHOLD
    3. Resolve the gap if passing, keep active if not
    4. Check for state transition
    """
    from librarian.core.config import GAP_RESOLUTION_THRESHOLD

    lib = Librarian()

    # Find the gap
    all_gaps = lib.records.get("gaps", {}).get("active", [])
    gap = next((g for g in all_gaps if g.get("id") == args.gap_id), None)

    if not gap:
        return output(False, "scientist score-remediation", error=f"Gap not found: {args.gap_id}")

    concept = gap.get("concept")
    # Support both reasoning_move and legacy dimension gaps
    score_key = gap.get("reasoning_move") or gap.get("dimension")
    old_score = gap.get("score")

    # 1. Update scores
    if concept and score_key:
        _sync_dimension_score(lib, concept, score_key, args.score)

        # Update blocking list
        mastery = lib.records.get("mastery", {}).get(concept, {})
        if mastery:
            from librarian.core.config import REASONING_MOVES as _RM
            reasoning = mastery.get("reasoning_scores", {})
            if reasoning:
                blocking = [k for k, s in reasoning.items() if s is not None and s < GAP_THRESHOLDS["critical"]]
            else:
                all_dims = mastery.get("dimension_scores", {})
                blocking = [d for d, s in all_dims.items() if s is not None and s < GAP_THRESHOLDS["critical"]]
            mastery["blocking"] = blocking

    # 2. Check against resolution threshold
    passed = args.score >= GAP_RESOLUTION_THRESHOLD

    if passed:
        # Resolve the gap (move from active to resolved)
        gap["status"] = "resolved"
        gap["resolved"] = True
        gap["resolved_date"] = datetime.now().isoformat()
        gap["resolution_type"] = "remediation"
        gap["final_score"] = args.score

        # Update remediation attempt
        attempts = gap.get("remediation_attempts", [])
        if attempts:
            attempts[-1]["completed"] = datetime.now().isoformat()
            attempts[-1]["status"] = "success"
            attempts[-1]["new_score"] = args.score

        # Move to resolved list
        lib.records["gaps"]["resolved"].append(gap)
        lib.records["gaps"]["active"].remove(gap)
        gap_status = "resolved"
    else:
        # Gap persists — update score but keep active
        gap["score"] = args.score
        gap["status"] = "active"

        # Update remediation attempt
        attempts = gap.get("remediation_attempts", [])
        if attempts:
            attempts[-1]["completed"] = datetime.now().isoformat()
            attempts[-1]["status"] = "failed"
            attempts[-1]["new_score"] = args.score

        gap_status = "active"

    # 3. Save all changes at once
    lib._save_records()

    # 4. Check for state transition
    state_result = check_operational_transition(lib, concept) if concept else None

    return output(True, "scientist score-remediation", {
        "gap_id": args.gap_id,
        "concept": concept,
        "score_key": score_key,
        "old_score": old_score,
        "new_score": args.score,
        "threshold": GAP_RESOLUTION_THRESHOLD,
        "passed": passed,
        "gap_status": gap_status,
        "state_transition": state_result
    })


def cmd_scientist_score_lesson(args):
    """
    Composite operation: Score a sub-topic lesson.

    Accepts either --reasoning-moves or --dimensions (legacy).
    Auto-detects reasoning moves vs legacy dimensions from key names.

    1. Validate sub-topic exists
    2. Store scores for this sub-topic
    3. Aggregate to concept level
    4. Detect new gaps (scores below critical threshold)
    5. Check for state transition (OPERATIONAL only if ALL sub-topics complete)
    """
    lib = Librarian()

    # Accept either --reasoning-moves or --dimensions
    scores_json = getattr(args, 'reasoning_moves', None) or getattr(args, 'dimensions', None)
    if not scores_json:
        return output(False, "scientist score-lesson", error="Must provide --reasoning-moves or --dimensions")

    try:
        scores = json.loads(scores_json)
    except json.JSONDecodeError as e:
        return output(False, "scientist score-lesson", error=f"Invalid JSON: {e}")

    concept = args.concept
    sub_topic = getattr(args, 'sub_topic', None)
    gap_threshold = GAP_THRESHOLDS["critical"]

    # 1. Validate sub-topic exists
    st_info = lib.get_sub_topic(concept, sub_topic)
    if not st_info:
        return output(False, "scientist score-lesson",
                      error=f"Sub-topic '{sub_topic}' not found in concept '{concept}'")

    # 2. Mark sub-topic scored (auto-detects reasoning moves vs legacy dims)
    updated_mastery = lib.mark_subtopic_scored(concept, sub_topic, scores)

    # 3. Detect gaps (scores below threshold)
    # Determine if these are reasoning moves or legacy dimensions
    from librarian.core.config import REASONING_MOVES as _RM
    new_gaps = []
    for key, score in scores.items():
        if score < gap_threshold:
            existing_gaps = lib.get_active_gaps(concept)
            # Check for existing gap on same key (reasoning_move or dimension)
            already_has_gap = any(
                g.get("reasoning_move") == key or g.get("dimension") == key
                for g in existing_gaps
            )

            if not already_has_gap:
                gap_data = {
                    "concept": concept,
                    "sub_topic": sub_topic,
                    "score": score,
                    "status": "active"
                }
                # Tag gap with reasoning_move or dimension based on key type
                if key in _RM:
                    gap_data["reasoning_move"] = key
                    gap_data["evidence"] = f"Reasoning move '{key}' scored {score} in {sub_topic or concept} (below {gap_threshold})"
                else:
                    gap_data["dimension"] = key
                    gap_data["evidence"] = f"Dimension '{key}' scored {score} in {sub_topic or concept} (below {gap_threshold})"
                gap_id = lib.add_gap(gap_data)
                new_gaps.append({"gap_id": gap_id, "key": key, "score": score})

    # 4. Check for state transition
    state_result = {"transitioned": False, "previous_state": updated_mastery.get("state")}

    if lib.is_concept_complete(concept):
        # All sub-topics complete → transition to TESTING
        # OPERATIONAL requires Mastery Exam (separate flow via `exam score`)
        current_state = updated_mastery.get("state", "LEARNING")
        if current_state != "TESTING" and current_state != "OPERATIONAL":
            lib.update_mastery(concept, {"state": "TESTING"})
            state_result = {
                "transitioned": True,
                "previous_state": current_state,
                "new_state": "TESTING",
                "reason": "all_sub_topics_complete_ready_for_mastery_exam"
            }
        else:
            state_result["reason"] = f"already_{current_state}"
    else:
        progress = lib.get_concept_progress(concept)
        state_result["reason"] = "sub_topics_incomplete"
        state_result["progress"] = progress

    return output(True, "scientist score-lesson", {
        "concept": concept,
        "sub_topic": sub_topic,
        "scores_updated": scores,
        "concept_progress": lib.get_concept_progress(concept),
        "new_gaps_created": new_gaps,
        "state_transition": state_result
    })


# ==================== SUBTOPIC COMMANDS ====================

def cmd_subtopic_next(args):
    """Get the next sub-topic to work on."""
    lib = Librarian()

    next_st = lib.get_next_sub_topic(args.concept)

    if not next_st:
        return output(True, "subtopic next", {
            "concept": args.concept,
            "next_sub_topic": None,
            "message": "No available sub-topics (all complete or none defined)"
        })

    return output(True, "subtopic next", {
        "concept": args.concept,
        "next_sub_topic": next_st
    })


def cmd_subtopic_progress(args):
    """Get completion progress for a concept."""
    lib = Librarian()

    progress = lib.get_concept_progress(args.concept)
    is_complete = lib.is_concept_complete(args.concept)

    return output(True, "subtopic progress", {
        "concept": args.concept,
        "progress": progress,
        "percent": round(progress * 100, 1),
        "is_complete": is_complete
    })


def cmd_subtopic_available(args):
    """Get available sub-topics (prerequisites complete)."""
    lib = Librarian()

    available = lib.get_available_sub_topics(args.concept)
    all_subs = lib.get_sub_topics(args.concept)

    return output(True, "subtopic available", {
        "concept": args.concept,
        "available": available,
        "total_sub_topics": len(all_subs),
        "all_sub_topics": [{"id": st["id"], "title": st["title"]} for st in all_subs]
    })


def cmd_subtopic_reset(args):
    """Reset a sub-topic's scores so it can be re-done."""
    lib = Librarian()
    result = lib.reset_subtopic(args.concept, args.sub_topic)
    if "error" in result:
        return output(False, "subtopic reset", error=result["error"])
    return output(True, "subtopic reset", result)


# ==================== COGNITION COMMANDS ====================

def cmd_profile_set_name(args):
    """Set the student's name."""
    lib = Librarian()
    lib.set_student_name(args.name)
    return output(True, "profile set-name", {
        "name": args.name
    })


def cmd_profile_add_pattern(args):
    """Add a cognition pattern to the student profile."""
    lib = Librarian()
    lib.add_cognition_pattern(args.pattern)
    return output(True, "profile add-pattern", {
        "pattern": args.pattern,
        "all_patterns": lib.get_cognition_patterns()
    })


def cmd_profile_add_note(args):
    """Add a teaching note to the student profile."""
    lib = Librarian()
    lib.add_teaching_note(args.note)
    return output(True, "profile add-note", {
        "note": args.note,
        "all_notes": lib.get_teaching_notes()
    })


def cmd_profile_show(args):
    """Show the student profile."""
    lib = Librarian()
    profile = lib.get_student_profile()
    return output(True, "profile show", {
        "name": profile.get("name", ""),
        "cognition_patterns": lib.get_cognition_patterns(),
        "teaching_notes": lib.get_teaching_notes()
    })


def cmd_cognition_patterns(args):
    """Get all cognitive patterns."""
    lib = Librarian()

    patterns = lib.get_cognition_patterns()
    primary = lib.get_primary_patterns()
    notes = lib.get_teaching_notes()

    return output(True, "cognition patterns", {
        "primary_patterns": primary,
        "all_patterns": patterns,
        "teaching_notes": notes
    })


def cmd_cognition_pattern(args):
    """Get a specific cognitive pattern."""
    lib = Librarian()

    pattern = lib.get_cognition_pattern(args.pattern_id)

    if not pattern:
        return output(False, "cognition pattern", error=f"Pattern not found: {args.pattern_id}")

    return output(True, "cognition pattern", {
        "pattern_id": args.pattern_id,
        "pattern": pattern
    })


# ==================== SESSION COMMANDS ====================

def cmd_session_get(args):
    """Get session by lesson ID."""
    lib = Librarian()

    session = lib.get_session_by_lesson(args.lesson_id)

    if not session:
        return output(False, "session get", error=f"No session found for lesson: {args.lesson_id}")

    return output(True, "session get", {
        "lesson_id": args.lesson_id,
        "session": session
    })


def cmd_session_responses(args):
    """Get gate responses for a concept."""
    lib = Librarian()

    limit = args.limit if hasattr(args, 'limit') and args.limit else 10
    responses = lib.get_responses_for_concept(args.concept, limit)

    return output(True, "session responses", {
        "concept": args.concept,
        "count": len(responses),
        "responses": responses
    })


# ==================== SESSION MANAGEMENT COMMANDS ====================

def cmd_session_purge_gates(args):
    """Remove stale gate responses from a session by prefix."""
    lib = Librarian()

    result = lib.purge_session_gates(
        args.session_id,
        keep_prefix=args.keep_prefix if hasattr(args, 'keep_prefix') else None,
        remove_prefix=args.remove_prefix if hasattr(args, 'remove_prefix') else None
    )

    if "error" in result:
        return output(False, "session purge-gates", error=result["error"])

    return output(True, "session purge-gates", {
        "session_id": args.session_id,
        **result
    })


def cmd_session_complete(args):
    """Mark a session as completed using its last gate response timestamp."""
    lib = Librarian()

    result = lib.complete_session(args.session_id)

    if "error" in result:
        return output(False, "session complete", error=result["error"])

    return output(True, "session complete", {
        "session_id": args.session_id,
        **result
    })


def cmd_session_delete(args):
    """Delete an entire session from history."""
    lib = Librarian()

    success = lib.delete_session(args.session_id)

    if not success:
        return output(False, "session delete", error=f"Session not found: {args.session_id}")

    return output(True, "session delete", {
        "session_id": args.session_id,
        "deleted": True
    })


# ==================== REVIEW COMMANDS ====================

def cmd_review_record(args):
    """Record a review result and update SM-2 schedule."""
    lib = Librarian()

    result = lib.record_review_result(args.concept, args.result)

    return output(True, "review record", result)


def cmd_review_due(args):
    """Get concepts due for review."""
    lib = Librarian()

    due = lib.get_due_reviews()

    return output(True, "review due", {
        "count": len(due),
        "due": due
    })


# ==================== PATTERN COMMANDS ====================

def cmd_pattern_add(args):
    """Add a detected learning pattern."""
    lib = Librarian()

    pattern_data = {
        "pattern": args.pattern,
        "strength": args.strength if hasattr(args, 'strength') else 0.5,
        "evidence": args.evidence if hasattr(args, 'evidence') else None
    }

    success = lib.add_pattern(pattern_data)

    return output(success, "pattern add", {
        "pattern": args.pattern,
        "added": success
    })


def cmd_pattern_list(args):
    """List all detected patterns."""
    lib = Librarian()

    patterns = lib.get_patterns()

    return output(True, "pattern list", {
        "count": len(patterns),
        "patterns": patterns
    })


# ==================== PREREQ COMMANDS ====================

def cmd_prereq_check(args):
    """Check prerequisite solidity."""
    lib = Librarian()

    result = lib.get_prerequisite_solidity(args.concept)

    return output(True, "prereq check", {
        "concept": args.concept,
        **result
    })


# ==================== SENSEI COMMANDS ====================

def cmd_sensei_context(args):
    """Assemble everything the Sensei needs for a tutoring session."""
    lib = Librarian()

    concept_id = args.concept

    # Validate concept exists
    node = lib.get_node(concept_id)
    if not node:
        return output(False, "sensei context", error=f"Unknown concept: {concept_id}")

    # 1. Full student context for this concept
    full_ctx = lib.get_full_context(concept_id)

    # 2. Prerequisite solidity
    prereq_solidity = lib.get_prerequisite_solidity(concept_id)

    # 3. Fragments organized by type for teaching
    fragments_by_type = {}
    for frag in node.get('pool', []):
        ftype = frag.get('type', 'other')
        if ftype not in fragments_by_type:
            fragments_by_type[ftype] = []
        fragments_by_type[ftype].append({
            "id": frag.get("id"),
            "content": frag.get("content", ""),
            "format": frag.get("format", "text")
        })

    # 4. Sub-topic progress
    sub_topics = lib.get_sub_topics(concept_id)
    progress = lib.get_concept_progress(concept_id)
    next_st = lib.get_next_sub_topic(concept_id)

    # 5. Cognition patterns
    cognition = lib.get_cognition_patterns()
    teaching_notes = lib.get_teaching_notes()

    # 6. Recent gate responses (for understanding what they struggled with)
    recent_responses = lib.get_responses_for_concept(concept_id, limit=5)

    # 7. Dependent concepts (to answer "why do I need this?")
    dependents = lib.get_direct_dependents(concept_id)

    return output(True, "sensei context", {
        "concept": {
            "id": concept_id,
            "title": node.get("title"),
            "layer": node.get("layer"),
            "chapter": node.get("chapter", "")
        },
        "student": {
            "state": (full_ctx.get("mastery") or {}).get("state", "AVAILABLE"),
            "dimensions": full_ctx.get("dimensions") or {},
            "active_gaps": full_ctx.get("gaps") or [],
            "blocking": full_ctx.get("blocking") or []
        },
        "prerequisites": {
            "solidity": prereq_solidity,
            "direct": lib.get_direct_prerequisites(concept_id)
        },
        "fragments": fragments_by_type,
        "sub_topics": {
            "list": [{"id": st["id"], "title": st["title"]} for st in sub_topics],
            "progress": progress,
            "next": next_st
        },
        "cognition": {
            "patterns": cognition,
            "teaching_notes": teaching_notes
        },
        "recent_responses": recent_responses,
        "unlocks": dependents
    })


# ==================== INSTRUMENTS COMMANDS ====================

def cmd_instruments_observe(args):
    """Observe session data for a lesson."""
    lib = Librarian()
    instruments = Instruments(lib)

    result = instruments.observe_session(args.lesson_id)

    return output(result.get("found", False), "instruments observe", result)


def cmd_instruments_rubric(args):
    """Get rubric for a specific gate."""
    lib = Librarian()
    instruments = Instruments(lib)

    sub_topic = args.sub_topic if hasattr(args, 'sub_topic') else None
    result = instruments.get_rubric_for_gate(args.concept, args.gate_id, sub_topic)

    return output(result.get("found", False), "instruments rubric", result)


def cmd_instruments_assess(args):
    """Run full assessment on a concept."""
    lib = Librarian()
    instruments = Instruments(lib)

    sub_topic = args.sub_topic if hasattr(args, 'sub_topic') else None
    result = instruments.full_assessment(args.concept, sub_topic)

    return output(True, "instruments assess", result)


def cmd_instruments_dimensions(args):
    """Measure reasoning moves (or legacy dimensions) for a concept."""
    lib = Librarian()
    instruments = Instruments(lib)

    result = instruments.measure_reasoning_moves(args.concept)

    return output(result.get("found", False), "instruments reasoning-moves", result)


def cmd_instruments_root(args):
    """Find root weakness for a concept."""
    lib = Librarian()
    instruments = Instruments(lib)

    result = instruments.find_root_weakness(args.concept)

    return output(result.get("found", False), "instruments root", result)


def cmd_instruments_retention(args):
    """Calculate retention for a concept."""
    lib = Librarian()
    instruments = Instruments(lib)

    result = instruments.calculate_retention(args.concept)

    return output(result.get("found", False), "instruments retention", result)


def cmd_instruments_metadata(args):
    """Extract gate metadata from a lesson."""
    lib = Librarian()
    instruments = Instruments(lib)

    sub_topic = args.sub_topic if hasattr(args, 'sub_topic') else None
    result = instruments.extract_gate_metadata(args.concept, sub_topic)

    return output(result.get("found", False), "instruments metadata", result)


def cmd_instruments_review_queue(args):
    """Get the review queue."""
    lib = Librarian()
    instruments = Instruments(lib)

    queue = instruments.get_review_queue()

    return output(True, "instruments review-queue", {
        "count": len(queue),
        "queue": queue
    })


# ==================== WORKSHOP COMMANDS ====================
# NOTE: Validation commands moved to Inspector (inspector validate, inspector scan)

def cmd_workshop_template(args):
    """Get the lesson HTML template."""
    lib = Librarian()
    workshop = Workshop(lib)

    template = workshop.get_lesson_template()

    return output(True, "workshop template", {
        "template": template
    })


def cmd_workshop_context(args):
    """Assemble context for lesson creation."""
    lib = Librarian()
    workshop = Workshop(lib)

    sub_topic = args.sub_topic if hasattr(args, 'sub_topic') else None
    creation_type = args.type if hasattr(args, 'type') else "lesson"
    gap_id = args.gap_id if hasattr(args, 'gap_id') else None

    result = workshop.assemble_context(args.concept, sub_topic, creation_type, gap_id)

    return output(result.get("success", False), "workshop context", result)


def cmd_workshop_lessons(args):
    """Get list of deployed lessons."""
    lib = Librarian()
    workshop = Workshop(lib)

    lessons = workshop.get_deployed_lessons()

    return output(True, "workshop lessons", {
        "count": len(lessons),
        "lessons": lessons
    })


def cmd_workshop_exists(args):
    """Check if a lesson exists."""
    lib = Librarian()
    workshop = Workshop(lib)

    exists = workshop.lesson_exists(args.concept)

    return output(True, "workshop exists", {
        "concept": args.concept,
        "exists": exists
    })


def cmd_workshop_deploy(args):
    """Deploy a lesson from HTML file.

    Validation is handled by Inspector BEFORE deployment.
    Hard violations block deployment. Soft warnings are shown but allowed.
    """
    lib = Librarian()
    workshop = Workshop(lib)
    inspector = Inspector()

    # Read HTML from file
    try:
        html_content = Path(args.file).read_text(encoding='utf-8')
    except Exception as e:
        return output(False, "workshop deploy", error=f"Failed to read file: {e}")

    sub_topic = args.sub_topic if hasattr(args, 'sub_topic') else None
    creation_type = args.type if hasattr(args, 'type') else "lesson"
    gap_id = args.gap_id if hasattr(args, 'gap_id') else None

    # INSPECTOR GATEKEEPER: Validate before deploy
    validation = inspector.validate(html_content, args.concept, creation_type)

    if not validation.deployable:
        return output(False, "workshop deploy", error="Inspector blocked deployment", result={
            "blocked_by": "inspector",
            "validation": validation.to_dict()
        })

    # Validation passed (or only soft warnings) - proceed with deployment
    result = workshop.deploy_lesson(
        html_content=html_content,
        concept_id=args.concept,
        sub_topic_id=sub_topic,
        creation_type=creation_type,
        gap_id=gap_id
    )

    # Include any soft warnings in result
    if validation.soft_warnings:
        result["warnings"] = [
            {"rule": w.rule, "message": w.message}
            for w in validation.soft_warnings
        ]

    return output(result.get("success", False), "workshop deploy", result)


# ==================== INSPECTOR COMMANDS ====================

def cmd_inspector_validate(args):
    """Validate a lesson HTML file against COMMISSION.md rules."""
    inspector = Inspector()

    # Read HTML from file
    try:
        html_content = Path(args.file).read_text(encoding='utf-8')
    except Exception as e:
        return output(False, "inspector validate", error=f"Failed to read file: {e}")

    lesson_type = args.type if hasattr(args, 'type') else "lesson"

    result = inspector.validate(html_content, args.concept, lesson_type)

    return output(result.deployable, "inspector validate", result.to_dict())


def cmd_inspector_rules(args):
    """Show all validation rules being enforced."""
    inspector = Inspector()

    rules = inspector.get_rules_summary()

    return output(True, "inspector rules", rules)


# ==================== QUARRY COMMANDS ====================

def cmd_quarry_register(args):
    """Register a new content source."""
    quarry = Quarry()
    source_data = {
        "id": args.source_id,
        "type": args.type,
        "title": args.title,
        "url": getattr(args, 'url', None),
        "covers": getattr(args, 'covers', []) or []
    }
    result = quarry.register_source(source_data)
    return output(result.get("success", False), "quarry register", result)


def cmd_quarry_store(args):
    """Store raw fetched content for a source."""
    quarry = Quarry()
    result = quarry.store_raw_from_file(args.source_id, args.file)
    return output(result.get("success", False), "quarry store", result)


def cmd_quarry_extract(args):
    """Store extracted fragment candidates for a node."""
    quarry = Quarry()
    result = quarry.extract_candidates_from_file(args.node_id, args.file)
    return output(result.get("success", False), "quarry extract", result)


def cmd_quarry_candidates(args):
    """View candidates for a node."""
    quarry = Quarry()
    candidates = quarry.get_candidates(args.node_id)
    if candidates is None:
        return output(False, "quarry candidates", error=f"No candidates for: {args.node_id}")
    # Summarize (don't dump full content)
    cands = candidates.get("candidates", candidates.get("pool", []))
    summary = {
        "node_id": candidates.get("node_id"),
        "extracted_at": candidates.get("extracted_at"),
        "candidate_count": len(cands),
        "types": {},
        "sub_topic_count": len(candidates.get("sub_topics", [])),
        "fragments": [{"id": c.get("id"), "type": c.get("type"), "format": c.get("format")} for c in cands]
    }
    for c in cands:
        t = c.get("type", "unknown")
        summary["types"][t] = summary["types"].get(t, 0) + 1
    return output(True, "quarry candidates", summary)


def cmd_quarry_validate(args):
    """Validate fragment candidates for a node."""
    quarry = Quarry()
    content_inspector = ContentInspector()

    candidates = quarry.get_candidates(args.node_id)
    if candidates is None:
        return output(False, "quarry validate", error=f"No candidates for: {args.node_id}")

    result = content_inspector.validate_node(candidates)
    return output(result.admissible, "quarry validate", result.to_dict())


def cmd_quarry_admit(args):
    """Validate and write candidates into library.json."""
    quarry = Quarry()
    content_inspector = ContentInspector()
    builder = Builder()

    # 1. Get candidates
    candidates = quarry.get_candidates(args.node_id)
    if candidates is None:
        return output(False, "quarry admit", error=f"No candidates for: {args.node_id}")

    # 2. CONTENT INSPECTOR GATEKEEPER
    validation = content_inspector.validate_node(candidates)
    if not validation.admissible:
        return output(False, "quarry admit", error="Content Inspector blocked admission", result={
            "blocked_by": "content_inspector",
            "validation": validation.to_dict()
        })

    # 3. Build node data (strip traceability fields that don't enter library)
    cands = candidates.get("candidates", candidates.get("pool", []))
    library_fragments = []
    for c in cands:
        frag = {
            "id": c["id"],
            "type": c["type"],
            "content": c["content"],
            "format": c["format"],
            "file": c["file"]
        }
        if c.get("location"):
            frag["location"] = c["location"]
        library_fragments.append(frag)

    sub_topics = candidates.get("sub_topics", [])

    # 4. Add or update node
    node_id = candidates.get("node_id", args.node_id)
    existing = builder.get_node(node_id)

    if existing:
        builder.update_node_pool(node_id, library_fragments, mode="replace")
        if sub_topics:
            builder.update_sub_topics(node_id, sub_topics)
        action = "updated"
    else:
        node_data = {
            "id": node_id,
            "title": candidates.get("title", node_id),
            "layer": candidates.get("layer", 0),
            "chapter": candidates.get("chapter", ""),
            "pool": library_fragments,
            "sub_topics": sub_topics
        }
        result = builder.add_node(node_data)
        if not result.get("success"):
            return output(False, "quarry admit", error=result.get("error"))
        action = "added"

    # 5. Save
    save_result = builder.save()

    admit_result = {
        "node_id": node_id,
        "action": action,
        "fragments_admitted": len(library_fragments),
        "sub_topics": len(sub_topics),
        "save": save_result
    }

    if validation.soft_warnings:
        admit_result["warnings"] = [
            {"rule": w.rule, "message": w.message, "target": w.target}
            for w in validation.soft_warnings
        ]

    return output(True, "quarry admit", admit_result)


def cmd_quarry_sources(args):
    """List all registered sources."""
    quarry = Quarry()
    sources = quarry.get_sources()
    return output(True, "quarry sources", {
        "count": len(sources),
        "sources": sources
    })


def cmd_quarry_rules(args):
    """Show content validation rules."""
    content_inspector = ContentInspector()
    rules = content_inspector.get_rules_summary()
    return output(True, "quarry rules", rules)


def cmd_quarry_status(args):
    """Show extraction pipeline progress."""
    quarry = Quarry()
    status = quarry.get_status()
    return output(True, "quarry status", status)


def cmd_quarry_collect(args):
    """Validate and store a collection record for a source."""
    quarry = Quarry()

    # Load from file
    try:
        record = json.loads(Path(args.file).read_text(encoding='utf-8'))
    except Exception as e:
        return output(False, "quarry collect", error=f"Failed to read file: {e}")

    result = quarry.store_collection(args.source_id, record)
    return output(result.get("success", False), "quarry collect", result)


def cmd_quarry_completeness(args):
    """Check if a node's candidates meet completeness requirements."""
    quarry = Quarry()
    result = quarry.check_completeness(args.node_id)
    return output(result.get("complete", False), "quarry completeness", result)


def cmd_quarry_collection(args):
    """View a stored collection record for a source."""
    quarry = Quarry()
    collection = quarry.get_collection(args.source_id)
    if collection is None:
        return output(False, "quarry collection", error=f"No collection for: {args.source_id}")

    # Summarize (don't dump full content for equations/definitions)
    summary = {
        "source_id": collection.get("source_id"),
        "source_type": collection.get("source_type"),
        "access_method": collection.get("access_method"),
        "validated_at": collection.get("validated_at"),
        "pages_read": collection.get("pages_read"),
        "node_targets": collection.get("node_targets"),
        "sections": len(collection.get("sections", [])),
        "equations": len(collection.get("equations", [])),
        "definitions": len(collection.get("definitions", [])),
        "examples": len(collection.get("examples", [])),
    }
    return output(True, "quarry collection", summary)


def cmd_quarry_collection_rules(args):
    """Show collection validation rules and templates."""
    validator = CollectionValidator()
    rules = validator.get_rules_summary()
    return output(True, "quarry collection-rules", rules)


def cmd_quarry_pending(args):
    """Show unrefined hides: nodes in collections not yet extracted."""
    quarry = Quarry()
    pending = quarry.get_pending_extractions()

    if not pending:
        return output(True, "quarry pending", {"pending": [], "message": "All collection targets have been extracted"})

    # Group by source
    by_source = {}
    for p in pending:
        sid = p["source_id"]
        if sid not in by_source:
            by_source[sid] = {"source_id": sid, "source_type": p["source_type"], "nodes": []}
        by_source[sid]["nodes"].append(p["node_id"])

    return output(True, "quarry pending", {
        "pending_count": len(pending),
        "by_source": list(by_source.values())
    })


# ==================== BUILDER COMMANDS ====================

def cmd_builder_add_edge(args):
    """Add a prerequisite edge between two concepts."""
    builder = Builder()
    result = builder.add_edge(args.from_concept, args.to_concept)
    if not result.get("success"):
        return output(False, "builder add-edge", error=result.get("error", "Unknown error"))
    builder.save()
    return output(True, "builder add-edge", {
        "from": args.from_concept,
        "to": args.to_concept,
        "message": f"{args.from_concept} must be learned before {args.to_concept}"
    })


def cmd_builder_remove_edge(args):
    """Remove a prerequisite edge between two concepts."""
    builder = Builder()
    edges = builder.library["graph"]["edges"]
    original_count = len(edges)
    builder.library["graph"]["edges"] = [
        e for e in edges
        if not (e["from"] == args.from_concept and e["to"] == args.to_concept)
    ]
    if len(builder.library["graph"]["edges"]) == original_count:
        return output(False, "builder remove-edge", error=f"Edge {args.from_concept} → {args.to_concept} not found")
    builder._dirty = True
    builder.save()
    return output(True, "builder remove-edge", {
        "from": args.from_concept,
        "to": args.to_concept,
        "message": "Edge removed"
    })


def cmd_builder_list_edges(args):
    """List all edges in the knowledge graph."""
    builder = Builder()
    edges = builder.library["graph"]["edges"]
    return output(True, "builder list-edges", {
        "count": len(edges),
        "edges": edges
    })


# ==================== MAIN ====================

def main():
    parser = argparse.ArgumentParser(
        description="Librarian CLI - Command-line interface for student records",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # ---- GAP commands ----
    gap_parser = subparsers.add_parser("gap", help="Manage learning gaps")
    gap_sub = gap_parser.add_subparsers(dest="gap_command")

    # gap list
    gap_list = gap_sub.add_parser("list", help="List active gaps")
    gap_list.add_argument("--concept", help="Filter by concept")
    gap_list.set_defaults(func=cmd_gap_list)

    # gap resolve
    gap_resolve = gap_sub.add_parser("resolve", help="Resolve gap (remediation success)")
    gap_resolve.add_argument("gap_id", help="Gap ID to resolve")
    gap_resolve.add_argument("--score", type=float, required=True, help="New dimension score")
    gap_resolve.set_defaults(func=cmd_gap_resolve)

    # gap fail
    gap_fail = gap_sub.add_parser("fail", help="Fail gap remediation")
    gap_fail.add_argument("gap_id", help="Gap ID")
    gap_fail.add_argument("--score", type=float, help="New score (optional)")
    gap_fail.set_defaults(func=cmd_gap_fail)

    # gap create
    gap_create = gap_sub.add_parser("create", help="Create new gap")
    gap_create.add_argument("concept", help="Concept ID")
    gap_create.add_argument("dimension", help="Reasoning move or legacy dimension name")
    gap_create.add_argument("--score", type=float, required=True, help="Current score")
    gap_create.add_argument("--evidence", required=True, help="Evidence for gap")
    gap_create.add_argument("--intervention", help="Recommended intervention")
    gap_create.set_defaults(func=cmd_gap_create)

    # gap status
    gap_status = gap_sub.add_parser("status", help="Update gap status")
    gap_status.add_argument("gap_id", help="Gap ID")
    gap_status.add_argument("status", choices=["active", "in_remediation", "resolved"])
    gap_status.set_defaults(func=cmd_gap_status)

    # ---- DIMENSION commands ----
    dim_parser = subparsers.add_parser("dimension", help="Manage dimension scores")
    dim_sub = dim_parser.add_subparsers(dest="dim_command")

    # dimension set
    dim_set = dim_sub.add_parser("set", help="Set dimension score")
    dim_set.add_argument("concept", help="Concept ID")
    dim_set.add_argument("dimension", help="Dimension name")
    dim_set.add_argument("score", type=float, help="Score (0.0-1.0)")
    dim_set.set_defaults(func=cmd_dimension_set)

    # dimension get
    dim_get = dim_sub.add_parser("get", help="Get dimension scores")
    dim_get.add_argument("concept", help="Concept ID")
    dim_get.add_argument("dimension", nargs="?", help="Specific dimension (optional)")
    dim_get.set_defaults(func=cmd_dimension_get)

    # dimension check
    dim_check = dim_sub.add_parser("check", help="Check OPERATIONAL readiness")
    dim_check.add_argument("concept", help="Concept ID")
    dim_check.set_defaults(func=cmd_dimension_check)

    # ---- REASONING commands ----
    reasoning_parser = subparsers.add_parser("reasoning", help="Reasoning move queries")
    reasoning_sub = reasoning_parser.add_subparsers(dest="reasoning_command")

    # reasoning summary
    reasoning_summary = reasoning_sub.add_parser("summary", help="Show all reasoning moves with scores")
    reasoning_summary.set_defaults(func=cmd_reasoning_summary)

    # reasoning untested
    reasoning_untested = reasoning_sub.add_parser("untested", help="Show untested reasoning moves")
    reasoning_untested.set_defaults(func=cmd_reasoning_untested)

    # ---- MASTERY commands ----
    mastery_parser = subparsers.add_parser("mastery", help="Manage mastery records")
    mastery_sub = mastery_parser.add_subparsers(dest="mastery_command")

    # mastery fix-subtopics
    mastery_fix = mastery_sub.add_parser("fix-subtopics", help="Migrate to sub-topic tracking")
    mastery_fix.set_defaults(func=cmd_mastery_fix_subtopics)

    # mastery migrate-reasoning
    mastery_migrate = mastery_sub.add_parser("migrate-reasoning", help="Migrate from dimensions to reasoning moves")
    mastery_migrate.set_defaults(func=cmd_migrate_reasoning)

    # ---- EXAM commands ----
    exam_parser = subparsers.add_parser("exam", help="Mastery Exam operations")
    exam_sub = exam_parser.add_subparsers(dest="exam_command")

    # exam readiness
    exam_ready = exam_sub.add_parser("readiness", help="Check if concept is ready for Mastery Exam")
    exam_ready.add_argument("concept", help="Concept ID")
    exam_ready.set_defaults(func=cmd_exam_readiness)

    # exam score
    exam_score = exam_sub.add_parser("score", help="Score a Mastery Exam (ONLY path to OPERATIONAL)")
    exam_score.add_argument("concept", help="Concept ID")
    exam_score.add_argument("--reasoning-moves", required=True, help="JSON dict of {move: score}")
    exam_score.set_defaults(func=cmd_exam_score)

    # ---- STATE commands ----
    state_parser = subparsers.add_parser("state", help="Manage concept states")
    state_sub = state_parser.add_subparsers(dest="state_command")

    # state set
    state_set = state_sub.add_parser("set", help="Set concept state")
    state_set.add_argument("concept", help="Concept ID")
    state_set.add_argument("state", help="New state")
    state_set.set_defaults(func=cmd_state_set)

    # state get
    state_get = state_sub.add_parser("get", help="Get concept state")
    state_get.add_argument("concept", help="Concept ID")
    state_get.set_defaults(func=cmd_state_get)

    # state check
    state_check = state_sub.add_parser("check", help="Auto-transition state")
    state_check.add_argument("concept", help="Concept ID")
    state_check.set_defaults(func=cmd_state_check)

    # ---- QUERY commands (top-level) ----

    # status
    status_parser = subparsers.add_parser("status", help="Get status summary")
    status_parser.add_argument("concept", nargs="?", help="Concept ID (optional)")
    status_parser.set_defaults(func=cmd_status)

    # gaps
    gaps_parser = subparsers.add_parser("gaps", help="List gaps")
    gaps_parser.add_argument("--resolved", action="store_true", help="Show resolved gaps")
    gaps_parser.set_defaults(func=cmd_gaps)

    # frontier
    frontier_parser = subparsers.add_parser("frontier", help="Show frontier node")
    frontier_parser.set_defaults(func=cmd_frontier)

    # context
    context_parser = subparsers.add_parser("context", help="Get full context")
    context_parser.add_argument("concept", help="Concept ID")
    context_parser.set_defaults(func=cmd_context)

    # history
    history_parser = subparsers.add_parser("history", help="Show session history")
    history_parser.add_argument("--count", type=int, default=10, help="Number of sessions")
    history_parser.set_defaults(func=cmd_history)

    # ---- SCIENTIST commands ----
    sci_parser = subparsers.add_parser("scientist", help="Scientist composite operations")
    sci_sub = sci_parser.add_subparsers(dest="sci_command")

    # scientist score-remediation
    sci_rem = sci_sub.add_parser("score-remediation", help="Score a remediation")
    sci_rem.add_argument("gap_id", help="Gap ID being remediated")
    sci_rem.add_argument("--score", type=float, required=True, help="New dimension score")
    sci_rem.set_defaults(func=cmd_scientist_score_remediation)

    # scientist score-lesson
    sci_lesson = sci_sub.add_parser("score-lesson", help="Score a lesson")
    sci_lesson.add_argument("concept", help="Concept ID")
    sci_lesson.add_argument("--sub-topic", required=True, help="Sub-topic ID that was completed")
    sci_lesson.add_argument("--reasoning-moves", dest="reasoning_moves", help="JSON of reasoning move scores (preferred)")
    sci_lesson.add_argument("--dimensions", help="JSON of legacy dimension scores (backward compat)")
    sci_lesson.set_defaults(func=cmd_scientist_score_lesson)

    # ---- SUBTOPIC commands ----
    st_parser = subparsers.add_parser("subtopic", help="Sub-topic progression")
    st_sub = st_parser.add_subparsers(dest="st_command")

    # subtopic next
    st_next = st_sub.add_parser("next", help="Get next sub-topic")
    st_next.add_argument("concept", help="Concept ID")
    st_next.set_defaults(func=cmd_subtopic_next)

    # subtopic progress
    st_progress = st_sub.add_parser("progress", help="Get concept progress")
    st_progress.add_argument("concept", help="Concept ID")
    st_progress.set_defaults(func=cmd_subtopic_progress)

    # subtopic available
    st_avail = st_sub.add_parser("available", help="Get available sub-topics")
    st_avail.add_argument("concept", help="Concept ID")
    st_avail.set_defaults(func=cmd_subtopic_available)

    # subtopic reset
    st_reset = st_sub.add_parser("reset", help="Reset sub-topic scores for redo")
    st_reset.add_argument("concept", help="Concept ID")
    st_reset.add_argument("sub_topic", help="Sub-topic ID")
    st_reset.set_defaults(func=cmd_subtopic_reset)

    # ---- COGNITION commands ----
    # ---- PROFILE commands ----
    profile_parser = subparsers.add_parser("profile", help="Student profile management")
    profile_sub = profile_parser.add_subparsers(dest="profile_command")

    # profile show
    profile_show = profile_sub.add_parser("show", help="Show student profile")
    profile_show.set_defaults(func=cmd_profile_show)

    # profile set-name
    profile_set_name = profile_sub.add_parser("set-name", help="Set student name")
    profile_set_name.add_argument("name", help="Student name")
    profile_set_name.set_defaults(func=cmd_profile_set_name)

    # profile add-pattern
    profile_add_pattern = profile_sub.add_parser("add-pattern", help="Add cognition pattern")
    profile_add_pattern.add_argument("pattern", help="Pattern description")
    profile_add_pattern.set_defaults(func=cmd_profile_add_pattern)

    # profile add-note
    profile_add_note = profile_sub.add_parser("add-note", help="Add teaching note")
    profile_add_note.add_argument("note", help="Teaching note")
    profile_add_note.set_defaults(func=cmd_profile_add_note)

    cog_parser = subparsers.add_parser("cognition", help="Student cognition patterns")
    cog_sub = cog_parser.add_subparsers(dest="cog_command")

    # cognition patterns
    cog_patterns = cog_sub.add_parser("patterns", help="Get all patterns")
    cog_patterns.set_defaults(func=cmd_cognition_patterns)

    # cognition pattern
    cog_pattern = cog_sub.add_parser("pattern", help="Get specific pattern")
    cog_pattern.add_argument("pattern_id", help="Pattern ID")
    cog_pattern.set_defaults(func=cmd_cognition_pattern)

    # ---- SESSION commands ----
    sess_parser = subparsers.add_parser("session", help="Session data operations")
    sess_sub = sess_parser.add_subparsers(dest="sess_command")

    # session get
    sess_get = sess_sub.add_parser("get", help="Get session by lesson")
    sess_get.add_argument("lesson_id", help="Lesson ID")
    sess_get.set_defaults(func=cmd_session_get)

    # session responses
    sess_resp = sess_sub.add_parser("responses", help="Get gate responses")
    sess_resp.add_argument("concept", help="Concept ID")
    sess_resp.add_argument("--limit", type=int, default=10, help="Max responses")
    sess_resp.set_defaults(func=cmd_session_responses)

    # session purge-gates
    sess_purge = sess_sub.add_parser("purge-gates", help="Remove stale gate responses by prefix")
    sess_purge.add_argument("session_id", help="Session ID")
    sess_purge_group = sess_purge.add_mutually_exclusive_group(required=True)
    sess_purge_group.add_argument("--keep-prefix", dest="keep_prefix", help="Only keep gates with this ID prefix")
    sess_purge_group.add_argument("--remove-prefix", dest="remove_prefix", help="Remove gates with this ID prefix")
    sess_purge.set_defaults(func=cmd_session_purge_gates)

    # session complete
    sess_complete = sess_sub.add_parser("complete", help="Mark session as completed")
    sess_complete.add_argument("session_id", help="Session ID")
    sess_complete.set_defaults(func=cmd_session_complete)

    # session delete
    sess_del = sess_sub.add_parser("delete", help="Delete entire session")
    sess_del.add_argument("session_id", help="Session ID")
    sess_del.set_defaults(func=cmd_session_delete)

    # ---- REVIEW commands ----
    rev_parser = subparsers.add_parser("review", help="Spaced repetition scheduling")
    rev_sub = rev_parser.add_subparsers(dest="rev_command")

    # review record
    rev_record = rev_sub.add_parser("record", help="Record review result")
    rev_record.add_argument("concept", help="Concept ID")
    rev_record.add_argument("result", choices=["success", "partial", "fail"], help="Review result")
    rev_record.set_defaults(func=cmd_review_record)

    # review due
    rev_due = rev_sub.add_parser("due", help="Get due reviews")
    rev_due.set_defaults(func=cmd_review_due)

    # ---- PATTERN commands ----
    pat_parser = subparsers.add_parser("pattern", help="Learning pattern detection")
    pat_sub = pat_parser.add_subparsers(dest="pat_command")

    # pattern add
    pat_add = pat_sub.add_parser("add", help="Add a pattern")
    pat_add.add_argument("pattern", help="Pattern name")
    pat_add.add_argument("--strength", type=float, default=0.5, help="Pattern strength")
    pat_add.add_argument("--evidence", help="Evidence for pattern")
    pat_add.set_defaults(func=cmd_pattern_add)

    # pattern list
    pat_list = pat_sub.add_parser("list", help="List patterns")
    pat_list.set_defaults(func=cmd_pattern_list)

    # ---- PREREQ commands ----
    prereq_parser = subparsers.add_parser("prereq", help="Prerequisite analysis")
    prereq_sub = prereq_parser.add_subparsers(dest="prereq_command")

    # prereq check
    prereq_check = prereq_sub.add_parser("check", help="Check prerequisite solidity")
    prereq_check.add_argument("concept", help="Concept ID")
    prereq_check.set_defaults(func=cmd_prereq_check)

    # ---- INSTRUMENTS commands ----
    inst_parser = subparsers.add_parser("instruments", help="Scientist measurement tools")
    inst_sub = inst_parser.add_subparsers(dest="inst_command")

    # instruments observe
    inst_observe = inst_sub.add_parser("observe", help="Observe session data")
    inst_observe.add_argument("lesson_id", help="Lesson ID")
    inst_observe.set_defaults(func=cmd_instruments_observe)

    # instruments rubric
    inst_rubric = inst_sub.add_parser("rubric", help="Get gate rubric")
    inst_rubric.add_argument("concept", help="Concept ID")
    inst_rubric.add_argument("gate_id", help="Gate ID")
    inst_rubric.add_argument("--sub-topic", help="Sub-topic ID")
    inst_rubric.set_defaults(func=cmd_instruments_rubric)

    # instruments assess
    inst_assess = inst_sub.add_parser("assess", help="Full assessment")
    inst_assess.add_argument("concept", help="Concept ID")
    inst_assess.add_argument("--sub-topic", help="Sub-topic ID")
    inst_assess.set_defaults(func=cmd_instruments_assess)

    # instruments reasoning-moves (also aliased as 'dimensions')
    inst_moves = inst_sub.add_parser("reasoning-moves", help="Measure reasoning moves")
    inst_moves.add_argument("concept", help="Concept ID")
    inst_moves.set_defaults(func=cmd_instruments_dimensions)

    inst_dims = inst_sub.add_parser("dimensions", help="Measure dimensions (legacy alias)")
    inst_dims.add_argument("concept", help="Concept ID")
    inst_dims.set_defaults(func=cmd_instruments_dimensions)

    # instruments root
    inst_root = inst_sub.add_parser("root", help="Find root weakness")
    inst_root.add_argument("concept", help="Concept ID")
    inst_root.set_defaults(func=cmd_instruments_root)

    # instruments retention
    inst_ret = inst_sub.add_parser("retention", help="Calculate retention")
    inst_ret.add_argument("concept", help="Concept ID")
    inst_ret.set_defaults(func=cmd_instruments_retention)

    # instruments metadata
    inst_meta = inst_sub.add_parser("metadata", help="Extract gate metadata")
    inst_meta.add_argument("concept", help="Concept ID")
    inst_meta.add_argument("--sub-topic", help="Sub-topic ID")
    inst_meta.set_defaults(func=cmd_instruments_metadata)

    # instruments review-queue
    inst_queue = inst_sub.add_parser("review-queue", help="Get review queue")
    inst_queue.set_defaults(func=cmd_instruments_review_queue)

    # ---- WORKSHOP commands ----
    # NOTE: Validation commands (scan, validate) moved to Inspector
    ws_parser = subparsers.add_parser("workshop", help="Sculptor lesson tools")
    ws_sub = ws_parser.add_subparsers(dest="ws_command")

    # workshop template
    ws_template = ws_sub.add_parser("template", help="Get lesson template")
    ws_template.set_defaults(func=cmd_workshop_template)

    # workshop context
    ws_context = ws_sub.add_parser("context", help="Assemble creation context")
    ws_context.add_argument("concept", help="Concept ID")
    ws_context.add_argument("--sub-topic", help="Sub-topic ID")
    ws_context.add_argument("--type", choices=["lesson", "remediation", "review", "exam"], default="lesson")
    ws_context.add_argument("--gap-id", help="Gap ID (for remediation)")
    ws_context.set_defaults(func=cmd_workshop_context)

    # workshop lessons
    ws_lessons = ws_sub.add_parser("lessons", help="List deployed lessons")
    ws_lessons.set_defaults(func=cmd_workshop_lessons)

    # workshop exists
    ws_exists = ws_sub.add_parser("exists", help="Check if lesson exists")
    ws_exists.add_argument("concept", help="Concept ID")
    ws_exists.set_defaults(func=cmd_workshop_exists)

    # workshop deploy
    ws_deploy = ws_sub.add_parser("deploy", help="Deploy lesson from file")
    ws_deploy.add_argument("file", help="Path to HTML file")
    ws_deploy.add_argument("concept", help="Concept ID")
    ws_deploy.add_argument("--sub-topic", help="Sub-topic ID")
    ws_deploy.add_argument("--type", choices=["lesson", "remediation", "review", "exam"], default="lesson")
    ws_deploy.add_argument("--gap-id", help="Gap ID (for remediation)")
    ws_deploy.set_defaults(func=cmd_workshop_deploy)

    # ---- INSPECTOR commands ----
    insp_parser = subparsers.add_parser("inspector", help="Lesson validation tools")
    insp_sub = insp_parser.add_subparsers(dest="insp_command")

    # inspector validate
    insp_validate = insp_sub.add_parser("validate", help="Validate lesson HTML")
    insp_validate.add_argument("file", help="Path to HTML file")
    insp_validate.add_argument("concept", help="Concept ID")
    insp_validate.add_argument("--type", choices=["lesson", "remediation", "review", "exam"], default="lesson")
    insp_validate.set_defaults(func=cmd_inspector_validate)

    # inspector rules
    insp_rules = insp_sub.add_parser("rules", help="Show validation rules")
    insp_rules.set_defaults(func=cmd_inspector_rules)

    # ---- QUARRY commands ----
    quarry_parser = subparsers.add_parser("quarry", help="Content extraction pipeline")
    quarry_sub = quarry_parser.add_subparsers(dest="quarry_command")

    # quarry register
    q_register = quarry_sub.add_parser("register", help="Register a content source")
    q_register.add_argument("source_id", help="Source identifier")
    q_register.add_argument("--title", required=True, help="Source title")
    q_register.add_argument("--url", help="Source URL")
    q_register.add_argument("--type", default="textbook_chapter",
                            choices=["textbook_chapter", "paper", "lecture_notes", "online_course"])
    q_register.add_argument("--covers", nargs="+", help="Node IDs this source covers")
    q_register.set_defaults(func=cmd_quarry_register)

    # quarry store
    q_store = quarry_sub.add_parser("store", help="Store raw fetched content")
    q_store.add_argument("source_id", help="Source identifier")
    q_store.add_argument("--file", required=True, help="Path to raw content file")
    q_store.set_defaults(func=cmd_quarry_store)

    # quarry extract
    q_extract = quarry_sub.add_parser("extract", help="Store extracted candidates")
    q_extract.add_argument("node_id", help="Target node ID")
    q_extract.add_argument("--file", required=True, help="Path to candidates JSON")
    q_extract.set_defaults(func=cmd_quarry_extract)

    # quarry candidates
    q_candidates = quarry_sub.add_parser("candidates", help="View candidates for a node")
    q_candidates.add_argument("node_id", help="Node ID")
    q_candidates.set_defaults(func=cmd_quarry_candidates)

    # quarry validate
    q_validate = quarry_sub.add_parser("validate", help="Validate candidates")
    q_validate.add_argument("node_id", help="Node to validate")
    q_validate.set_defaults(func=cmd_quarry_validate)

    # quarry admit
    q_admit = quarry_sub.add_parser("admit", help="Validate + write to library")
    q_admit.add_argument("node_id", help="Node to admit")
    q_admit.set_defaults(func=cmd_quarry_admit)

    # quarry sources
    q_sources = quarry_sub.add_parser("sources", help="List registered sources")
    q_sources.set_defaults(func=cmd_quarry_sources)

    # quarry rules
    q_rules = quarry_sub.add_parser("rules", help="Show content validation rules")
    q_rules.set_defaults(func=cmd_quarry_rules)

    # quarry status
    q_status = quarry_sub.add_parser("status", help="Extraction progress")
    q_status.set_defaults(func=cmd_quarry_status)

    # quarry collect
    q_collect = quarry_sub.add_parser("collect", help="Validate + store collection record")
    q_collect.add_argument("source_id", help="Source identifier")
    q_collect.add_argument("--file", required=True, help="Path to collection record JSON")
    q_collect.set_defaults(func=cmd_quarry_collect)

    # quarry completeness
    q_complete = quarry_sub.add_parser("completeness", help="Check node candidate completeness")
    q_complete.add_argument("node_id", help="Node to check")
    q_complete.set_defaults(func=cmd_quarry_completeness)

    # quarry collection (view stored collection)
    q_coll_view = quarry_sub.add_parser("collection", help="View stored collection record")
    q_coll_view.add_argument("source_id", help="Source identifier")
    q_coll_view.set_defaults(func=cmd_quarry_collection)

    # quarry collection-rules
    q_coll_rules = quarry_sub.add_parser("collection-rules", help="Show collection validation rules")
    q_coll_rules.set_defaults(func=cmd_quarry_collection_rules)

    # quarry pending (unrefined hides)
    q_pending = quarry_sub.add_parser("pending", help="Show unrefined hides from collections")
    q_pending.set_defaults(func=cmd_quarry_pending)

    # ---- BUILDER commands ----
    builder_parser = subparsers.add_parser("builder", help="Knowledge graph builder operations")
    builder_sub = builder_parser.add_subparsers(dest="builder_command")

    # builder add-edge
    b_add_edge = builder_sub.add_parser("add-edge", help="Add prerequisite edge between concepts")
    b_add_edge.add_argument("from_concept", help="Source concept (must be learned first)")
    b_add_edge.add_argument("to_concept", help="Target concept (depends on source)")
    b_add_edge.set_defaults(func=cmd_builder_add_edge)

    # builder remove-edge
    b_rm_edge = builder_sub.add_parser("remove-edge", help="Remove prerequisite edge")
    b_rm_edge.add_argument("from_concept", help="Source concept")
    b_rm_edge.add_argument("to_concept", help="Target concept")
    b_rm_edge.set_defaults(func=cmd_builder_remove_edge)

    # builder list-edges
    b_list_edges = builder_sub.add_parser("list-edges", help="List all prerequisite edges")
    b_list_edges.set_defaults(func=cmd_builder_list_edges)

    # ---- SENSEI commands ----
    sensei_parser = subparsers.add_parser("sensei", help="Sensei tutoring tools")
    sensei_sub = sensei_parser.add_subparsers(dest="sensei_command")

    # sensei context
    sensei_ctx = sensei_sub.add_parser("context", help="Assemble tutoring context")
    sensei_ctx.add_argument("concept", help="Concept ID the student needs help with")
    sensei_ctx.set_defaults(func=cmd_sensei_context)

    # Parse and execute
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    # Handle subcommand-less commands
    if hasattr(args, 'func'):
        return args.func(args)

    # Handle commands that need subcommands
    subcommand_map = {
        ("gap", "gap_command"): gap_parser,
        ("dimension", "dim_command"): dim_parser,
        ("state", "state_command"): state_parser,
        ("scientist", "sci_command"): sci_parser,
        ("subtopic", "st_command"): st_parser,
        ("cognition", "cog_command"): cog_parser,
        ("session", "sess_command"): sess_parser,
        ("review", "rev_command"): rev_parser,
        ("pattern", "pat_command"): pat_parser,
        ("prereq", "prereq_command"): prereq_parser,
        ("instruments", "inst_command"): inst_parser,
        ("workshop", "ws_command"): ws_parser,
        ("inspector", "insp_command"): insp_parser,
        ("quarry", "quarry_command"): quarry_parser,
        ("sensei", "sensei_command"): sensei_parser,
        ("exam", "exam_command"): exam_parser,
        ("reasoning", "reasoning_command"): reasoning_parser,
        ("mastery", "mastery_command"): mastery_parser,
        ("profile", "profile_command"): profile_parser,
        ("builder", "builder_command"): builder_parser,
    }

    for (cmd, subcmd_attr), sub_parser in subcommand_map.items():
        if args.command == cmd and not getattr(args, subcmd_attr, None):
            sub_parser.print_help()
            return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
