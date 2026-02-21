# The Scientist

**Observation and Measurement System for Learning Assessment**

---

## What is the Scientist?

The Scientist observes student interactions during lessons, measures understanding across multiple dimensions, diagnoses learning gaps, tracks mastery progression, and schedules spaced retention reviews.

**Key insight:** The Scientist is not a separate AI service. It's Claude wearing a different hat - using the same intelligence but focused on measurement rather than teaching.

```
SCIENTIST = Observer + Reasoning Move Scorer + Gap Diagnoser + Mastery Tracker + Retention Scheduler
```

**IMPORTANT:** All Scientist operations go through the CLI:
```bash
python -m librarian instruments <command>   # Observation and measurement
python -m librarian scientist <command>     # Scoring submissions
```

---

## Data Flow

```
LESSON / SOLVE / BUILD
        │
        ▼
   ┌─────────┐
   │ OBSERVER │ ──► Captures raw responses, attempts, navigation, flags
   └────┬────┘
        │
        ▼
   ┌───────────────────────┐
   │ REASONING MOVE SCORER │ ──► Scores each response on targeted reasoning moves
   └──────────┬────────────┘
            │
            ▼
   ┌──────────────┐
   │ GAP DIAGNOSER │ ──► Identifies gaps, traces to root cause
   └───────┬──────┘
           │
           ▼
   ┌────────────────┐
   │ MASTERY TRACKER │ ──► Updates state machine, checks thresholds
   └───────┬────────┘
           │
           ▼
   ┌─────────────────────┐
   │ RETENTION SCHEDULER │ ──► Schedules reviews for operational concepts
   └──────────┬──────────┘
              │
              ▼
        SESSION PACKAGE ──► Librarian Records
```

---

## Tool 1: Observer

### Purpose
Captures raw data from lesson interactions. Does NOT interpret - just records.

### What It Captures

| Data | Description |
|------|-------------|
| **Gate Responses** | Exact student answers at each gate |
| **Attempt Counts** | How many tries per gate |
| **Navigation Path** | Which phases visited, in what order |
| **Flags** | Back-tracks, hint requests, skipped visualizations |
| **Source Context** | Where the response came from (lesson/solve/build) |

### What It Does NOT Capture

**Time.** Time is a noisy metric that introduces false data. A slow response could mean deep thinking or a phone call. We measure quality of response, not speed.

### Output Format

```json
{
  "session_id": "ses_20260130_001",
  "concept": "scaling_laws",
  "source": "lesson",
  "responses": [
    {
      "gate_id": "gate_rm_01",
      "response": "The conservation law means the total quantity stays constant even as it transforms between forms...",
      "attempts": 1,
      "reasoning_move": "parametric_reasoning"
    }
  ],
  "navigation": ["hook", "mechanism", "formalize", "visualize", "gate_1", "back_to_visualize", "gate_1"],
  "flags": ["backtrack_after_gate"]
}
```

---

## Tool 2: Reasoning Move Scorer

### Purpose
Scores responses across the 5 reasoning moves organized in 3 tiers.

### The 5 Reasoning Moves

| Tier | Move | What It Measures |
|------|------|------------------|
| Foundation | `parametric_reasoning` | Change X — what happens to Y, and by how much? |
| Analysis | `scale_reasoning` | What dominates at this scale? Can I ignore small terms? |
| Analysis | `constraint_analysis` | What's the tightest constraint? Where does behavior change? |
| Engineering | `critical_evaluation` | Is this model right? What would break it? What's the cost? |
| Engineering | `transfer_and_scope` | Where else does this apply? What am I modeling vs ignoring? |

### The Prism Metaphor

A student response is like white light. The Scorer is a prism that separates it into component colors - each reasoning move scored independently (0.0 to 1.0).

### How Gates Target Reasoning Moves

1. Observer tags every response with its source context
2. Each gate declares which reasoning move it tests (in metadata)
3. Scorer scores the targeted reasoning move based on the rubric
4. Untested moves stay `null` until exercised by a gate

A concept can reach TESTING with good scores, but needs all tested moves >= 0.95 (min 3 distinct) for OPERATIONAL.

### Reasoning-First Scoring Protocol

When scoring a gate response, the Scientist follows this procedure:

**Step 1: Map the reasoning chain.** Read the student's response and extract the causal chain: A → B because C → therefore D. What variables did they identify? What relationships did they reason about? What conclusions did they reach?

**Step 2: Evaluate chain quality.** Judge the chain on: logical connections between steps, correct identification of key variables, quality of relationship reasoning (not just naming factors but explaining WHY), completeness (are there missing links?).

**Step 3: Check computation accuracy SEPARATELY.** Note any arithmetic errors as a secondary signal. Do NOT let computation errors override sound reasoning.

**Step 4: Apply rubric to the CHAIN, not the answer.** Match the reasoning chain quality to the rubric level. A complete, logical chain with arithmetic errors maps to 0.7+. A correct numerical answer with no visible reasoning maps to 0.4 or below.

### Scoring Decision Matrix

| Reasoning Chain | Computation | Score Range | Example |
|----------------|-------------|-------------|---------|
| Sound and complete | Correct | 0.85–1.0 | "Volume uses 3 copies of L, so halving gives (1/2)³ = 1/8" |
| Sound and complete | Errors | 0.70–0.85 | "Volume uses 3 copies of L, so halving gives (1/2)³ = 1/6" (arithmetic error, reasoning correct) |
| Partial (missing links) | Correct | 0.50–0.65 | "1/8" (correct but no reasoning shown) |
| Partial (missing links) | Errors | 0.40–0.55 | "Volume shrinks more" (vague direction, no chain) |
| Absent or wrong | Any | 0.00–0.35 | "Everything halves" (wrong reasoning) |

### Updated Evidence Format

When recording scores, include both reasoning chain and computation accuracy:

```json
{
  "concept": "geometry_fundamentals",
  "gate_id": "gate_gf_sd_05",
  "score_type": "reasoning_moves",
  "scores": {
    "parametric_reasoning": 0.75
  },
  "evidence": "Student correctly reasoned that 3D quantities shrink faster than 2D, creating an energy deficit. Arithmetic error: wrote 1/6 instead of 1/8 for volume scaling.",
  "reasoning_chain": "Identified dimension types → connected to exponents → reasoned about differential shrinking → applied to energy problem",
  "computation_accuracy": "2/3 computations correct, volume scaling arithmetic error"
}
```

### Gate Metadata

Each gate includes scoring guidance for a single reasoning move:

```json
{
  "gate_id": "gate_rm_01",
  "type": "ARTICULATE",
  "reasoning_move": "parametric_reasoning",
  "rubric": {
    "1.0": "Correctly isolates parameters, traces how changing one affects others quantitatively",
    "0.7": "Identifies parameters but imprecise about quantitative relationships",
    "0.4": "Vague about which parameters matter or how they relate",
    "0.0": "Cannot identify or reason about parameter relationships"
  }
}
```

### Scoring Output

```json
{
  "concept": "scaling_laws",
  "gate_id": "gate_rm_01",
  "score_type": "reasoning_moves",
  "scores": {
    "parametric_reasoning": 0.85,
    "scale_reasoning": 0.70
  },
  "evidence": "Student isolated L correctly but was imprecise about how surface area and volume scale independently"
}
```

---

## Tool 3: Gap Diagnoser

### Purpose
Finds the ROOT CAUSE of understanding failures, not just surface symptoms.

### Gap Types

| Type | Description | Example |
|------|-------------|---------|
| `MISCONCEPTION` | Wrong mental model | "Rotation matrices add angles" |
| `MISSING_PREREQUISITE` | Foundation not learned | Never learned trig functions |
| `PARTIAL_UNDERSTANDING` | Incomplete grasp | Knows formula but not why |
| `TRANSFER_FAILURE` | Can't apply to new context | Works on 2D, fails on 3D |
| `SURFACE_LEARNING` | Memorized without understanding | Can recite but can't explain |

### Root Cause vs Graph Traversal

**Critical distinction:** Graph traversal tells us WHERE to look. Mastery data tells us WHAT we find.

The Diagnoser doesn't blindly trace prerequisites. It checks mastery scores at each level.

### The Algorithm

```
1. Failure detected at concept X
2. Get all prerequisites of X from graph
3. For each prerequisite, check mastery scores in Records
4. Find the DEEPEST WEAK LINK (score < 0.95)
5. If no weak prerequisites found → problem is at X itself (classify gap type)
6. If prerequisites untested → flag as MISSING_PREREQUISITE
```

### Example: Failure at scaling_laws

Graph path:
```
scaling_laws → surface_forces → scaling_laws
```

**Scenario A: Trig is the root**
```
scaling_laws:      { parametric_reasoning: 0.60 }  ← WEAK
surface_forces:      { parametric_reasoning: 0.85 }  ← SOLID
scaling_laws: FAILED gate
```
Diagnosis: Root gap is `scaling_laws` (trace_depth: 2)

**Scenario B: Advanced topic is the root**
```
scaling_laws:      { parametric_reasoning: 0.90 }  ← SOLID
surface_forces:      { parametric_reasoning: 0.55 }  ← WEAK
scaling_laws: FAILED gate
```
Diagnosis: Root gap is `surface_forces` (trace_depth: 1)

**Scenario C: Problem is AT scaling_laws**
```
scaling_laws:      { parametric_reasoning: 0.90 }  ← SOLID
surface_forces:      { parametric_reasoning: 0.88 }  ← SOLID
scaling_laws: FAILED gate
```
Diagnosis: Gap type is `TRANSFER_FAILURE` at `scaling_laws` itself. Prerequisites are solid but application isn't connecting.

**Scenario D: Prerequisites never tested**
```
scaling_laws:      { state: "available", dimensions: null }  ← NEVER TESTED
surface_forces:      { state: "available", dimensions: null }  ← NEVER TESTED
scaling_laws: FAILED gate
```
Diagnosis: `MISSING_PREREQUISITE` - recommend diagnostic probing before continuing.

### Remediation Suggestions

The Diagnoser suggests remediation tailored to:
1. The gap type
2. The student's cognition patterns (from Records)

Use the student's cognition patterns (from their profile in Records) to choose the best remediation approach:
- Match their preferred learning style
- Use analogies from domains they're comfortable with
- Build on their documented strengths

### Output Format

```json
{
  "id": "gap_001",
  "concept": "scaling_laws",
  "gap_type": "MISSING_PREREQUISITE",
  "description": "Failed to trace rotation mechanism",
  "root_gap": "scaling_laws",
  "trace_depth": 2,
  "trace_path": ["scaling_laws", "surface_forces", "scaling_laws"],
  "evidence": "Could not explain sin/cos relationship to rotation",
  "remediation_suggested": "Review foundational concept with concrete examples before re-attempting application"
}
```

---

## Tool 4: Mastery Tracker

### Purpose
Manages concept state transitions based on dimension scores.

### State Machine

```
LOCKED → AVAILABLE → LEARNING → TESTING → OPERATIONAL → UNSTABLE
                                    ↑                        │
                                    └────────────────────────┘
                                         (review or gap)
```

### Transitions

| From | To | Trigger |
|------|----|---------|
| LOCKED | AVAILABLE | All prerequisites reach OPERATIONAL |
| AVAILABLE | LEARNING | Student starts lesson |
| LEARNING | TESTING | Lesson complete, avg scores > 0.5 |
| TESTING | OPERATIONAL | All tested reasoning moves ≥ 0.95, min 3 distinct |
| OPERATIONAL | UNSTABLE | Failed review OR new gap detected |
| UNSTABLE | TESTING | Remediation complete |

### Operational Threshold

**0.95** across **all tested reasoning moves**, with a minimum of **3 distinct moves** tested. No shortcuts.

```
parametric_reasoning:     ≥ 0.95  ✓
scale_reasoning:          ≥ 0.95  ✓
constraint_analysis:      ≥ 0.95  ✓
(other moves: not yet tested)
──────────────────────────────────
Result: OPERATIONAL (3 moves tested, all ≥ 0.95)
```

If even ONE tested move is below 0.95, concept stays in TESTING.

### Blocking Moves

The Tracker maintains a list of which reasoning moves are blocking operational status:

```json
{
  "concept": "scaling_laws",
  "state": "testing",
  "score_type": "reasoning_moves",
  "scores": {
    "parametric_reasoning": 0.85,
    "scale_reasoning": 0.90,
    "constraint_analysis": 0.75,
    "critical_evaluation": 0.82
  },
  "blocking": ["constraint_analysis"]
}
```

This tells the system exactly what to focus on next.

---

## Tool 5: Retention Scheduler

### Purpose
Schedules spaced repetition reviews to prevent knowledge decay.

### When is a Review Scheduled?

A concept gets a retention entry when it reaches **OPERATIONAL** status.

Initial values:
```json
{
  "scaling_laws": {
    "interval": 3,
    "ease": 2.5,
    "next_review": "2026-02-02",
    "review_count": 0,
    "streak": 0,
    "history": []
  }
}
```

### Core Formula (SM-2 Inspired)

```
new_interval = old_interval × ease
```

- **ease**: Multiplier ranging 1.3 to 3.0 (default 2.5)
- **interval**: Days until next review
- **Starting interval**: 3 days (cement learning early)

### What Triggers a Review?

The Scientist queries `librarian.get_due_reviews()` at session start. Returns concepts where `next_review <= today`.

### What IS a Review?

A mini-assessment, not a full lesson:

| Review Type | What It Tests | When Used |
|-------------|---------------|-----------|
| **Quick probe** | 1-2 targeted gates | Default |
| **Solve check** | One problem | If solve was weakest |
| **Articulation** | "Explain in your words" | If foundation tier moves were weakest |

The Scientist chooses based on:
- Which reasoning moves were historically weakest
- How long since last review
- Whether concept is foundational

### Recording Results

**SUCCESS** (all tested moves still ≥ 0.95):
```python
ease = min(ease * 1.1, 3.0)    # cap at 3.0
interval = interval * ease
streak += 1
next_review = today + interval
state = OPERATIONAL
```

**PARTIAL** (some moves 0.60-0.79):
```python
ease = ease                     # unchanged
interval = interval * 0.8       # shorter interval
streak = 0
next_review = today + interval
state = OPERATIONAL             # flagged for attention
```

**FAIL** (any move < 0.60):
```python
ease = max(ease * 0.85, 1.3)   # floor at 1.3
interval = 3                    # reset to 3 days
streak = 0
next_review = today + 3
state = UNSTABLE               # drops from operational
```

### Interval Progression (All Successes)

| Review # | Interval | Ease | Next Review |
|----------|----------|------|-------------|
| 0 (initial) | 3 days | 2.5 | Day 3 |
| 1 | 8 days | 2.75 | Day 11 |
| 2 | 22 days | 3.0 | Day 33 |
| 3 | 66 days | 3.0 | Day 99 |
| 4 | 198 days | 3.0 | Day 297 |

### Unified Decay Model

Reasoning moves tested together decay together. When a review is due, we test a sample of moves (not all every time).

**Assumption:** If foundation moves decay, analysis moves likely did too.

**Future:** If evidence shows moves decay independently, we can add per-move intervals.

---

## Tool 6: Lesson Reader

### Purpose
Extracts gate metadata (rubrics, reasoning moves tested) from lesson HTML without manual parsing.

### CLI Commands

```bash
# Get all gates and their rubrics for a lesson
python -m librarian instruments metadata scaling_laws --sub-topic geometric
```

Returns:
```json
{
    "found": true,
    "lesson_file": "lessons/scaling_laws/geometric.html",
    "lesson_type": "lesson",
    "gap_id": null,
    "target_reasoning_move": null,
    "gates": [
        {
            "gate_id": "gate_trig_01",
            "gate_type": "ARTICULATE",
            "reasoning_move": "parametric_reasoning",
            "rubric": {
                "1.0": "Full understanding criteria",
                "0.7": "Partial understanding criteria",
                "0.4": "Surface understanding criteria",
                "0.0": "No understanding criteria"
            }
        }
    ],
    "gate_count": 2
}
```

```bash
# Get rubric for a specific gate
python -m librarian instruments rubric scaling_laws gate_trig_01 --sub-topic geometric
```

### Why This Exists

The Scientist needs rubrics to score responses. Previously this required manually reading lesson HTML and finding `.gate-metadata` blocks. This instrument:
- Decouples Scientist from knowing HTML structure
- Ensures consistent metadata extraction
- Works with both lessons and remediation lessons

---

## Session Package

After a session, the Scientist packages all findings for the Librarian:

```json
{
  "session_id": "session_20260130_143000_a1b2",
  "date": "2026-01-30",
  "session_type": "lesson",
  "concepts_covered": ["scaling_laws"],

  "score_summary": {
    "scaling_laws": {
      "score_type": "reasoning_moves",
      "parametric_reasoning": 0.85,
      "scale_reasoning": 0.70,
      "constraint_analysis": 0.75,
      "critical_evaluation": 0.95
    }
  },

  "gaps_diagnosed": [
    {
      "concept": "scaling_laws",
      "gap_type": "PARTIAL_UNDERSTANDING",
      "root_gap": null,
      "description": "Weak on component roles",
      "remediation_suggested": "Focus on explaining what each matrix element does"
    }
  ],

  "state_changes": [
    { "concept": "scaling_laws", "from": "learning", "to": "testing" }
  ],

  "patterns_detected": [],

  "retention_updates": [],

  "scientist_notes": "Good mechanism understanding but component roles need work"
}
```

**Field Names (must match exactly):**
- `session_id` - From the observed session (same ID as raw session)
- `session_type` - "lesson" | "review" | "solve" | "build"
- `concepts_covered` - List of concept IDs
- `score_summary` - Nested dict of concept → reasoning move → score (with score_type field)
- `gaps_diagnosed` - List of gap objects
- `state_changes` - List of {concept, from, to}
- `patterns_detected` - List of pattern objects
- `retention_updates` - List of retention objects
- `scientist_notes` - Brief analysis text

The data is submitted via CLI commands (see below).

---

## Integration via CLI

### Scientist Scoring Commands

**Score a regular lesson:**
```bash
python -m librarian scientist score-lesson <concept_id> --sub-topic <sub_topic> --reasoning-moves '{"parametric_reasoning": 0.85, "scale_reasoning": 0.70}'
```
This automatically: updates reasoning move scores, creates gaps for < 0.5, checks state transition.

**Score a remediation:**
```bash
python -m librarian scientist score-remediation <gap_id> --score 0.75
```
This automatically: resolves gap, updates reasoning move, checks for OPERATIONAL transition.

### Gap Management Commands

```bash
python -m librarian gap create <concept_id> <move_or_dim> --score 0.35 --evidence "..."
python -m librarian gap resolve <gap_id> --score 0.75
python -m librarian gap fail <gap_id> --score 0.35
python -m librarian gap status <gap_id> in_remediation
python -m librarian gaps                        # List active gaps
python -m librarian gaps --resolved             # List resolved gaps
```

### Query Commands

```bash
python -m librarian context <concept_id>        # Everything about a concept
python -m librarian instruments reasoning-moves <concept_id>  # Current scores
python -m librarian prereq check <concept_id>   # Are foundations solid?
```

### Instruments Commands

```bash
python -m librarian instruments observe <lesson_id>      # Observe session data
python -m librarian instruments metadata <concept_id>    # Get gates and rubrics
python -m librarian instruments rubric <concept_id> <gate_id>  # Specific rubric
python -m librarian instruments root <concept_id>        # Find root weakness
python -m librarian instruments assess <concept_id>      # Full assessment
python -m librarian instruments retention <concept_id>   # Calculate retention
python -m librarian instruments review-queue             # Get due reviews
```

### Gates System

The Scientist uses the Gates System as its primary measurement tool. Gates are embedded in lessons and provide structured moments for assessment.

Gate types:
- **ARTICULATE** - Explain in your own words
- **TRANSFER** - Apply to new context
- **BREAK_IT** - What happens if X changes?
- **TRACE** - Walk through the mechanism

---

## Design Decisions

| Decision | Rationale |
|----------|-----------|
| No time-based measurements | Time is noisy and unreliable |
| 0.0-1.0 scoring scale | More granular than 3-level (weak/moderate/strong) |
| All tested reasoning moves for operational (min 3) | No shortcuts to mastery |
| 0.95 threshold | High bar ensures solid understanding |
| 3-day starting interval | Cement learning early |
| Unified decay model | Start simple, add complexity if needed |
| Deep prerequisite tracing | Find root cause, not surface symptoms |
| Scientist = Claude with different hat | No separate AI service needed |

---

## Tool 7: Mastery Exam Scoring

### Purpose

Scores comprehensive mastery exams that test ALL reasoning moves required for a concept. A mastery exam is the final validation gate: if student passes, the concept becomes OPERATIONAL and unlocks dependent concepts.

### When is this Tool Used?

**TRIGGER:** Student completes a mastery exam and says "I finished the exam" or "Score the mastery exam for [concept]"

A mastery exam is distinct from regular lessons:
- Regular lesson: tests 3-5 gates, typically 1-3 reasoning moves
- Mastery exam: tests 3-5 gates, covers ALL reasoning moves relevant to the concept

### Steps

**Step 1: Observe session data**

```bash
python -m librarian instruments observe <concept_id>
```

Retrieves the raw exam responses, attempts, and navigation flags.

**Step 2: Score each gate response**

For each gate in the exam:
1. Identify the reasoning move it tests (from gate metadata)
2. Read the student response
3. Apply the Reasoning-First Scoring Protocol (from Tool 2):
   - Map the reasoning chain
   - Evaluate chain quality
   - Check computation accuracy separately
   - Apply rubric to the chain
4. Record score (0.0-1.0)

Use the same rubric rigor as lesson scoring. Mastery is not a lower bar - it's a comprehensive bar.

**Step 3: Aggregate reasoning move scores**

Collect all scores by reasoning move. Example:

```json
{
  "parametric_reasoning": 0.97,
  "scale_reasoning": 0.96,
  "constraint_analysis": 0.88,
  "critical_evaluation": 0.95,
  "transfer_and_scope": 0.96
}
```

**Step 4: Check mastery threshold**

ALL reasoning moves tested in the exam must score >= **0.95**

If even ONE move scores < 0.95, the exam FAILS. No rounding, no partial credit.

**Step 5: Execute exam scoring**

```bash
python -m librarian exam score <concept_id> --reasoning-moves '{"parametric_reasoning": 0.97, "scale_reasoning": 0.96, ...}'
```

This command:
- Records all reasoning move scores
- Checks if all >= 0.95
- Handles state transition and gap creation (see below)

### Handling Results

#### PASS (all reasoning moves >= 0.95)

- Concept transitions from TESTING → OPERATIONAL
- Student record updated: state change recorded
- Dependent concepts unlock (query graph for dependents)
- Retention scheduler: concept gets first review scheduled (3 days out)
- Report to student: concept mastered, next frontier available

Example state transition:

```json
{
  "concept": "scaling_laws",
  "from_state": "testing",
  "to_state": "operational",
  "reasoning_moves_scored": 6,
  "all_above_threshold": true,
  "date_mastered": "2026-02-15"
}
```

#### FAIL (any reasoning move < 0.95)

- Concept stays in TESTING
- For each reasoning move scoring < 0.95: auto-create a gap
- Gap includes evidence from failed exam gate
- Student remediates the gap (Sculptor creates remediation lesson targeting the move)
- After remediation, student re-takes the exam
- Only on re-take pass does concept reach OPERATIONAL

Example gap creation:

```json
{
  "gap_id": "gap_exam_001",
  "concept": "scaling_laws",
  "gap_type": "PARTIAL_UNDERSTANDING",
  "reasoning_move_blocked": "constraint_analysis",
  "score": 0.72,
  "evidence": "Student identified constraints but could not explain why tightest constraint wins",
  "gate_that_failed": "gate_sl_04",
  "remediation_suggested": "Focus on constraint hierarchy: when multiple constraints compete, the one with smallest margin determines system limit"
}
```

### Confirmation Checklist

After scoring an exam, verify:

- [ ] All gate responses observed and mapped to reasoning moves
- [ ] Each response scored 0.0-1.0 using Reasoning-First Protocol
- [ ] All reasoning move scores recorded (no nulls)
- [ ] Threshold check complete: all >= 0.95?
- [ ] CLI command executed: `python -m librarian exam score <concept>`
- [ ] Result confirmed: PASS or FAIL
- [ ] If PASS: state transition TESTING → OPERATIONAL logged in student.json
- [ ] If FAIL: gaps auto-created for blocking moves (check student.json)
- [ ] Dependent concepts checked (if PASS)
- [ ] Report delivered to student with next steps

---

## Version

4.0.0 - Reasoning-first scoring protocol (Feb 14, 2026)
  - Reasoning-First Scoring Protocol: 4-step procedure (map chain → evaluate → check computation → apply rubric)
  - Scoring Decision Matrix: reasoning chain quality × computation accuracy → score range
  - Updated evidence format with `reasoning_chain` and `computation_accuracy` fields
  - Sound reasoning + arithmetic errors = 0.70-0.85 (not penalized to 0.40)

3.0.0 - Reasoning move scoring engine (Feb 13, 2026)
  - 5 reasoning moves in 3 tiers replace 6 dimensions
  - Gate metadata uses `reasoning_move` instead of `dimensions_tested`
  - OPERATIONAL: all tested moves >= 0.95, min 3 distinct
  - Legacy dimension support preserved

2.0.0 - CLI-based execution (Feb 3, 2026)
  - All Python method calls replaced with CLI commands
  - Scoring via `scientist score-lesson` and `scientist score-remediation`
  - Observation via `instruments observe/metadata/rubric`

1.0.0 - Initial specification
