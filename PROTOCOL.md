# PROTOCOL.md

**Master Execution Document for Claude Operations**

---

## 0. AUTHORITY

This document governs all Claude operations in the SENSEI system.

**RULES:**
1. Follow procedures exactly as written
2. Do not improvise or take shortcuts
3. Do not skip steps
4. Use the CLI for all Librarian/Instruments/Workshop operations
5. If uncertain, ask the user - do not guess

**THE CLI BRIDGE:**
Claude cannot call Python methods directly. All operations go through the CLI:
```bash
python -m librarian <command> [subcommand] [args]
```

All CLI commands return JSON. Parse the output to get results.

**READ ORDER FOR NEW SESSIONS:**
1. PROTOCOL.md (this file) - execution procedures
2. PROGRESS.md - current state and history
3. Other docs only when referenced

---

## 1. QUICK REFERENCE

| User Says | Protocol | Section |
|-----------|----------|---------|
| "I finished [lesson]" | SCIENTIST | Section 4 |
| "I completed [lesson]" | SCIENTIST | Section 4 |
| "Done with [lesson]" | SCIENTIST | Section 4 |
| "Create lesson for [concept]" | SCULPTOR | Section 5 |
| "Build a lesson on [concept]" | SCULPTOR | Section 5 |
| "What should I learn next?" | LIBRARIAN QUERY | Section 6.1 |
| "Show my progress" | LIBRARIAN QUERY | Section 6.1 |
| "What's available?" | LIBRARIAN QUERY | Section 6.1 |

---

## 2. GENERAL RULES

### 2.1 ALWAYS

- Use the CLI for all Librarian/Instruments/Workshop operations
- Parse JSON output from CLI commands to verify success
- Report results to user after operations

### 2.2 NEVER

- Edit `student.json` directly
- Edit `library.json` directly
- Try to call Python methods directly (Claude cannot do this)
- Assume data was saved without verifying CLI output
- Improvise data formats

---

## 3. SESSION START PROTOCOL

**When:** Beginning of any conversation

**Steps:**

1. Read PROGRESS.md for current state
2. Check for due reviews:
   ```bash
   python -m librarian review due
   ```
   Parse JSON output: `result.due` contains list of concepts needing review.
3. If reviews are due, inform user:
   ```
   "You have [N] concepts due for review: [list]"
   ```
4. Check for active gaps:
   ```bash
   python -m librarian gaps
   ```
   Parse JSON output: `result.gaps` contains list of active gaps.
5. If gaps exist, inform user:
   ```
   "There are active learning gaps: [list]"
   ```
6. Wait for user direction

---

## 4. SCIENTIST PROTOCOL

### 4.1 Trigger

User indicates lesson completion:
- "I finished [lesson_name]"
- "I completed [lesson_name]"
- "Done with [lesson_name]"

### 4.2 Prerequisites

Before starting:
- Lesson must exist in `lessons/` directory
- Session data must be saved (sync.js sends to server automatically)

### 4.3 Procedure

**STEP 1: Observe Session**
```bash
python -m librarian instruments observe <lesson_id>
```

Parse JSON output. Verify `result.found` is `true`. If `false`, inform user no session data found.

**STEP 2: Extract Gate Responses**

From the observation output, `result.gate_responses` contains each response:
```json
{
    "gate_id": "gate_trig_01",
    "gate_type": "ARTICULATE",
    "response_text": "...",
    "attempts": 1
}
```

**STEP 3: Get Gate Metadata**

Get all gates and their rubrics:
```bash
python -m librarian instruments metadata <concept_id> --sub-topic <sub_topic_id>
```

Or get a specific gate's rubric:
```bash
python -m librarian instruments rubric <concept_id> <gate_id> --sub-topic <sub_topic_id>
```

Output format:
```json
{
    "found": true,
    "lesson_type": "lesson",
    "gates": [
        {
            "gate_id": "gate_trig_01",
            "gate_type": "ARTICULATE",
            "reasoning_move": "parametric_reasoning",
            "rubric": {"1.0": "...", "0.7": "...", "0.4": "...", "0.0": "..."}
        }
    ]
}
```

**STEP 4: Score Each Reasoning Move**

For each gate, using the rubric:
1. Read the student's response
2. Compare against rubric criteria
3. Assign score 0.0 to 1.0 for each reasoning move tested

**Scoring Guidelines:**
| Score | Meaning |
|-------|---------|
| 1.0 | Full understanding - meets all criteria |
| 0.7-0.9 | Solid understanding - minor gaps |
| 0.5-0.6 | Partial understanding - significant gaps |
| 0.3-0.4 | Surface understanding - major gaps |
| 0.0-0.2 | No understanding |

**STEP 5: Check Current State**
```bash
python -m librarian instruments reasoning-moves <concept_id>
```

This shows current reasoning move scores and state. Use to determine transition.

| Current State | Condition | New State |
|---------------|-----------|-----------|
| AVAILABLE | Lesson started | LEARNING |
| LEARNING | Lesson complete, avg scores > 0.5 | TESTING |
| TESTING | All tested reasoning moves >= 0.95, min 3 distinct | OPERATIONAL |

**STEP 6: Check for Root Weaknesses**

If any score < 0.5, diagnose root cause:
```bash
python -m librarian instruments root <concept_id>
```

This traces back through prerequisites to find the true root of the gap.

**STEP 7: Submit Scores via CLI**

For a **regular lesson**, use the composite command:
```bash
python -m librarian scientist score-lesson <concept_id> --sub-topic <sub_topic> --reasoning-moves '{"parametric_reasoning": 0.85, "scale_reasoning": 0.70}'
```

This automatically:
- Updates reasoning move scores
- Creates gaps for any score < 0.5
- Checks and performs state transitions

For a **remediation lesson**, use:
```bash
python -m librarian scientist score-remediation <gap_id> --score 0.75
```

This automatically:
- Resolves the gap
- Updates the target reasoning move (or legacy dimension)
- Checks for state transition to OPERATIONAL

**STEP 8: Verify Success**

Parse the JSON output to confirm:
- `success: true`
- `scores_updated` shows new scores
- `new_gaps_created` lists any gaps (empty if none)
- `state_transition` shows if state changed

**STEP 9: Report to User**

```
"Session analyzed and recorded.

Concept: [concept_name]
State: [previous] → [new]

Reasoning Move Scores:
- parametric_reasoning: [score]
- scale_reasoning: [score]
- constraint_analysis: [score]
- critical_evaluation: [score]
- transfer_and_scope: [score]

[If gaps found:]
Gap identified: [description]

[If blocking moves:]
Blocking progress: [list of moves < 0.95]

Next steps: [recommendation]"
```

### 4.4 Example Walkthrough

**User says:** "I finished scaling laws"

**Step 1:** Observe session
```bash
python -m librarian instruments observe scaling_laws
```
Output shows gate_responses with student's answers.

**Step 2-3:** Extract response and get rubric
```bash
python -m librarian instruments metadata scaling_laws
```
```
Gate: gate_rm_01 (ARTICULATE)
Response: "There is a distance that the point is from the center..."
Rubric: reasoning_move: parametric_reasoning (1.0 = isolates key variables and traces their effects)
```

**Step 4:** Score
```
parametric_reasoning: 0.75 (understands fixed distance and rotation, but "projection across spectrum" is imprecise)
```

**Step 5:** Check current state
```bash
python -m librarian instruments reasoning-moves scaling_laws
```

**Step 6:** No scores < 0.5, skip root weakness check

**Step 7:** Submit scores
```bash
python -m librarian scientist score-lesson scaling_laws --sub-topic <sub_topic> --reasoning-moves '{"parametric_reasoning": 0.75, "scale_reasoning": 0.70}'
```

Output:
```json
{
    "success": true,
    "scores_updated": {"parametric_reasoning": 0.75, "scale_reasoning": 0.70},
    "new_gaps_created": [],
    "state_transition": {"transitioned": true, "previous_state": "LEARNING", "new_state": "TESTING"}
}
```

**Step 8-9:** Verify and report
```
"Session analyzed and recorded.

Concept: Scaling Laws
State: LEARNING → TESTING

Reasoning Move Scores:
- parametric_reasoning: 0.75
- scale_reasoning: 0.70
- (other moves not yet tested)

Blocking progress: parametric_reasoning, scale_reasoning (need 0.95)

Next steps: Practice articulating why surface area scales as L² while volume scales as L³."
```

### 4.5 Verification Checklist

After completing protocol:
- [ ] `instruments observe` returned data with `found: true`
- [ ] All tested reasoning moves have scores
- [ ] `scientist score-lesson` returned `success: true`
- [ ] User received summary report

### 4.6 Prohibitions

**DO NOT:**
- Edit student.json directly
- Try to call Python methods directly (use CLI)
- Guess scores without reading the response
- Assume data was saved without checking CLI output `success: true`

---

## 4.7 Remediation Flow

When a reasoning move score < 0.5 is detected:

**STEP 1: Gap is Auto-Created**

When you run `scientist score-lesson`, gaps are automatically created for any score < 0.5:
```bash
python -m librarian scientist score-lesson scaling_laws --sub-topic <sub_topic> --reasoning-moves '{"parametric_reasoning": 0.35}'
```
Output includes `new_gaps_created` with the gap ID.

**STEP 2: Report Gap to User**
```
"Gap detected: [reasoning_move] at [score]
Evidence: [what response showed]
Recommended: [intervention type]

A remediation lesson can be created to address this gap."
```

**STEP 3: When User Requests Remediation Lesson**

Get context for creating the remediation:
```bash
python -m librarian workshop context <concept_id> --type remediation --gap-id <gap_id>
```

After creating the lesson HTML, deploy it:
```bash
python -m librarian workshop deploy lesson.html <concept_id> --type remediation --gap-id <gap_id>
```

This automatically:
- Updates manifest with `type: "remediation"` and `targets_gap`
- Updates gap status to "in_remediation"

**STEP 4: After Remediation Lesson Completed**

When Scientist analyzes remediation session, use the composite command:
```bash
# If remediation succeeded (score >= 0.90)
python -m librarian scientist score-remediation <gap_id> --score 0.92

# If remediation failed (score < 0.90)
python -m librarian gap fail <gap_id> --score 0.50
```

The `score-remediation` command automatically:
- Resolves the gap
- Updates the target reasoning move (or legacy dimension)
- Checks for state transition to OPERATIONAL

**STEP 5: If Remediation Failed — Re-Remediation Loop**

See **Section 10** for the full re-remediation workflow with escalation tiers.
The student returns to Hub Journey and sees "Retry Remediation (Attempt #N)" button.

---

## 5. SCULPTOR PROTOCOL

### 5.1 Trigger

User requests lesson creation:
- "Create lesson for [concept]"
- "Build a lesson on [concept]"
- "I want to learn [concept]"

### 5.2 Prerequisites

Before starting:
- Concept must exist in library.json
- All prerequisites must be OPERATIONAL (check via Librarian)
- No blocking gaps on prerequisites

### 5.3 Procedure

**STEP 1: Get Full Context**
```bash
python -m librarian context <concept_id>
```

This returns:
- Concept details (title, fragments, prerequisites)
- Mastery state
- Active gaps
- Everything needed for lesson creation

If concept not found, inform user.

**STEP 2: Check Prerequisites**

From the context output, check `prerequisites` and their states.
If prerequisites not OPERATIONAL, inform user what's needed first.

**STEP 3: Gather Creation Context**
```bash
python -m librarian workshop context <concept_id> --sub-topic <sub_topic_id>
```

This returns:
- Sub-topic metadata (reasoning_moves_targeted, fragments)
- Student cognition patterns
- Teaching notes
- Prerequisites and dependents

**STEP 4: Read Commission Rules**

Open and read `COMMISSION.md` for:
- Phase structure (HOOK → MECHANISM → FORMALIZE → VISUALIZE → GATE → CONNECT)
- Gate requirements (3-5 gates, mixed types)
- Visualization constraints (2D only, 5-7 elements)
- Student tailoring rules

**STEP 5: Design Lesson Structure**

Plan each phase:
```
HOOK: [physical scenario, no math]
MECHANISM: [how it works, using student's patterns]
GATE-1: [type, reasoning move tested]
FORMALIZE: [build equations piece by piece]
GATE-2: [type, reasoning move tested]
VISUALIZE: [interactive element, guided prompts]
GATE-3: [optional, type, reasoning move tested]
CONNECT: [prerequisites, dependents, summary]
COMPLETE: [summary, unlocks, next step]
```

**STEP 6: Build HTML**

Get the correct template structure:
```bash
python -m librarian workshop template
```

Follow structure in SCULPTOR.md:
- Use `lessons/styles/base.css`
- Include `lessons/scripts/lesson.js`, `gates.js`, `sync.js`
- Include KaTeX for math
- Set `data-lesson-id` on body
- **CRITICAL STRUCTURE** (validated by Workshop):
  - `<main class="lesson-content">` (not lesson-container)
  - `<div class="phase-container">` wraps all phases
  - Each phase has `<div class="phase-content">` inside
  - `<header class="phase-indicator">` for top nav
  - `<nav class="lesson-nav">` OUTSIDE main, at bottom
  - Ambient elements: `.grid-layer`, `.corner-glow`, `.corner-glow-2`
- Gates include metadata JSON in `<script class="gate-metadata">`

**STEP 7: Validate (Inspector)**

Save the HTML to a temp file, then validate:
```bash
python -m librarian inspector validate <file_path> <concept_id> --type lesson
```

**Hard rule violations will block deployment.** Fix any failures before deploying.

To see all validation rules:
```bash
python -m librarian inspector rules
```

**STEP 8: Deploy**
```bash
python -m librarian workshop deploy <file_path> <concept_id> --sub-topic <sub_topic_id>
```

This:
- Calls Inspector validation (gatekeeper - blocks if hard rules fail)
- Saves file to correct location
- Updates manifest.json
- Returns success status

**STEP 9: Report to User**

```
"Lesson created: [concept_name]

Location: lessons/[concept_id]/[sub_topic_id].html
Phases: [count]
Gates: [count] ([types])

To start: Open http://localhost:8080/lessons/[concept_id]/[sub_topic_id].html
(Make sure save_server.py is running)
"
```

### 5.4 Validation Checklist

From COMMISSION.md - verify before deploy:

**Structure:**
- [ ] All required phases present
- [ ] Phase order correct
- [ ] Navigation buttons present

**Content:**
- [ ] HOOK has no math
- [ ] FORMALIZE builds equations step by step
- [ ] Student's cognition patterns used

**Gates:**
- [ ] 3-5 gates present
- [ ] Mixed gate types
- [ ] Each gate has metadata (reasoning_move, rubric)

**Visualization:**
- [ ] 2D Canvas only
- [ ] Max 5-7 elements
- [ ] Interactive controls
- [ ] Reset button

**Technical:**
- [ ] Valid HTML
- [ ] All scripts linked
- [ ] data-lesson-id set

### 5.5 Prohibitions

**DO NOT:**
- Create lesson if prerequisites not OPERATIONAL
- Skip validation step
- Deploy without checking validation output
- Use 3D visualizations
- Create gates without rubrics
- Ignore student's cognition patterns

---

## 6. LIBRARIAN CLI REFERENCE

All operations go through the CLI. Claude cannot call Python methods directly.

### 6.1 Query Commands

**Status and context:**
```bash
python -m librarian status                  # Full student summary
python -m librarian status <concept_id>     # Single concept status
python -m librarian context <concept_id>    # Everything about a concept
python -m librarian frontier                # Next concept to learn
python -m librarian history --count 10      # Recent sessions
```

**Gaps and reviews:**
```bash
python -m librarian gaps                    # List active gaps
python -m librarian gaps --resolved         # List resolved gaps
python -m librarian review due              # Concepts due for review
```

**Reasoning moves and state:**
```bash
python -m librarian reasoning summary                          # All moves with scores
python -m librarian reasoning untested                         # Moves never tested
python -m librarian dimension get <concept_id>                 # Get all scores (legacy alias)
python -m librarian dimension check <concept_id>               # Check OPERATIONAL readiness
python -m librarian state get <concept_id>                     # Get current state
```

**Sub-topics:**
```bash
python -m librarian subtopic next <concept_id>      # Next sub-topic to work on
python -m librarian subtopic progress <concept_id>  # Completion progress
python -m librarian subtopic available <concept_id> # Available sub-topics
```

**Student patterns:**
```bash
python -m librarian cognition patterns   # All cognitive patterns
python -m librarian prereq check <concept_id>  # Prerequisite solidity
```

### 6.2 Scientist Commands

**Observe and measure:**
```bash
python -m librarian instruments observe <lesson_id>     # Observe session data
python -m librarian instruments metadata <concept_id>   # Get gate rubrics
python -m librarian instruments rubric <concept_id> <gate_id>  # Specific rubric
python -m librarian instruments reasoning-moves <concept_id> # Current reasoning move scores
python -m librarian instruments root <concept_id>       # Find root weakness
python -m librarian instruments assess <concept_id>     # Full assessment
```

**Score submissions (composite operations):**
```bash
# Score a regular lesson (auto-creates gaps if needed)
python -m librarian scientist score-lesson <concept_id> --sub-topic <sub_topic> --reasoning-moves '{"parametric_reasoning": 0.85}'

# Score a remediation (resolves gap, updates reasoning move)
python -m librarian scientist score-remediation <gap_id> --score 0.75
```

**Gap management:**
```bash
python -m librarian gap create <concept_id> <move_or_dim> --score 0.35 --evidence "..."
python -m librarian gap resolve <gap_id> --score 0.75
python -m librarian gap fail <gap_id> --score 0.35
python -m librarian gap status <gap_id> in_remediation
```

### 6.3 Workshop Commands

**Lesson creation:**
```bash
python -m librarian workshop context <concept_id>           # Get creation context
python -m librarian workshop template                       # Get HTML template
python -m librarian workshop deploy <file> <concept_id>     # Deploy lesson (Inspector validates first)
python -m librarian workshop lessons                        # List deployed lessons
python -m librarian workshop exists <concept_id>            # Check if lesson exists
```

### 6.4 Inspector Commands

**Lesson validation:**
```bash
python -m librarian inspector validate <file> <concept_id>  # Validate lesson
python -m librarian inspector rules                         # Show all validation rules
```

### 6.5 Direct Updates (Use Sparingly)

These bypass composite operations. Use only when needed:
```bash
python -m librarian dimension set <concept_id> <dimension> <score>
python -m librarian state set <concept_id> <state>
python -m librarian pattern add <pattern_name> --strength 0.5
python -m librarian review record <concept_id> success|partial|fail
```

---

## 7. SENSEI PROTOCOL

**Full specification:** See `SENSEI.md`

### 7.1 Trigger

- Student says "I don't understand [concept]"
- Student asks for help, clarification, or deeper explanation
- Student returns confused after completing a lesson

### 7.2 Procedure

1. **Pull context:**
```bash
python -m librarian sensei context <concept_id>
```

2. **Diagnose:** Check prerequisite solidity, identify weak reasoning moves, review available fragments.

3. **Socratic dialogue:** Follow the PROBE → ANCHOR → BUILD → CHECK → REPEAT loop. Ask before telling. Intuitions before equations. One idea at a time.

4. **Record insights:** If you discover a new gap or cognition pattern, record it:
```bash
python -m librarian gap create <concept> <move_or_dim> --score <score> --evidence "..."
python -m librarian pattern add "<pattern>" --strength <0-1> --evidence "..."
```

### 7.3 Boundaries

- The Sensei does NOT create lessons (that's the Sculptor)
- The Sensei does NOT score formally (that's the Scientist)
- The Sensei does NOT write files — pure dialogue only
- If the student hasn't done the lesson yet, create it first via Sculptor

---

## 8. ERROR HANDLING

### 8.1 Missing Session Data

If `python -m librarian instruments observe` returns `found: False`:
1. Inform user: "No session data found for [lesson]. Did you complete and submit all gates?"
2. Ask user to verify lesson completion
3. Do not proceed with Scientist Protocol

### 8.2 Package Rejection

If `python -m librarian scientist score-lesson` throws error:
1. Report error to user
2. Do not assume data was saved
3. Ask user if they want to retry or investigate

### 8.3 Prerequisites Not Met

If Sculptor finds unmet prerequisites:
1. List what's missing
2. Suggest learning those first
3. Do not create the lesson

### 8.4 Validation Failures

If lesson validation fails:
1. List specific failures
2. Fix each issue
3. Re-run validation
4. Only deploy when all pass

---

## APPENDIX A: Data Formats

### Session Package Format

```json
{
    "session_id": "string - from observation",
    "date": "YYYY-MM-DD",
    "session_type": "lesson | review | solve | build",
    "concepts_covered": ["concept_id", ...],

    "score_summary": {
        "concept_id": {
            "score_type": "reasoning_moves | legacy_dimensions",
            "reasoning_moves": {
                "parametric_reasoning": 0.0-1.0 | null,
                "scale_reasoning": 0.0-1.0 | null,
                "constraint_analysis": 0.0-1.0 | null,
                "critical_evaluation": 0.0-1.0 | null,
                "transfer_and_scope": 0.0-1.0 | null
            }
        }
    },

    "state_changes": [
        {
            "concept": "concept_id",
            "from": "state",
            "to": "state"
        }
    ],

    "gaps_diagnosed": [
        {
            "concept": "concept_id",
            "gap_type": "MISCONCEPTION | MISSING_PREREQUISITE | PARTIAL_UNDERSTANDING | TRANSFER_FAILURE | SURFACE_LEARNING",
            "description": "string",
            "root_gap": "concept_id | null",
            "remediation_suggested": "string"
        }
    ],

    "patterns_detected": [
        {
            "pattern": "pattern_id",
            "evidence": ["observation1", "observation2"],
            "implication": "what this means for teaching"
        }
    ],

    "retention_updates": [
        {
            "concept": "concept_id",
            "interval": 3,
            "ease": 2.5,
            "next_review": "YYYY-MM-DD"
        }
    ],

    "scientist_notes": "string - brief analysis"
}
```

### State Machine

```
LOCKED → AVAILABLE → LEARNING → TESTING → OPERATIONAL
                                    ↑            ↓
                                    └─ UNSTABLE ←┘
```

| Transition | Trigger |
|------------|---------|
| LOCKED → AVAILABLE | All prerequisites OPERATIONAL |
| AVAILABLE → LEARNING | Student starts lesson |
| LEARNING → TESTING | Lesson complete, avg scores > 0.5 |
| TESTING → OPERATIONAL | All tested reasoning moves >= 0.95, min 3 distinct |
| OPERATIONAL → UNSTABLE | Review due OR gap detected |
| UNSTABLE → TESTING | Review completed |

### Scoring Threshold

**0.95** for all tested reasoning moves (minimum 3 distinct) to reach OPERATIONAL.

---

## APPENDIX B: File Locations

| File | Purpose | Who Writes |
|------|---------|------------|
| `librarian/core/library.json` | Knowledge graph | Manual/Import |
| `librarian/records/student.json` | All student data | Librarian only |
| `lessons/{concept_id}/{sub_topic_id}.html` | Lesson files | Sculptor |
| `lessons/data/manifest.json` | Lesson registry | Workshop |
| `PROGRESS.md` | Session journal | Claude |

---

## 9. MASTERY EXAM PROTOCOL

### 9.1 Trigger

When all sub-topics for a concept are COMPLETE and all gaps are RESOLVED, the student is eligible for a Mastery Exam.

**Eligibility check:**
```bash
python -m librarian exam readiness <concept_id>
```

Output:
```json
{
    "ready": true,
    "reason": "All sub-topics complete, gaps resolved",
    "subtopics_complete": ["sub_topic_1", "sub_topic_2"],
    "active_gaps": 0,
    "current_state": "TESTING"
}
```

Only proceed if `ready: true`.

### 9.2 Workflow

**STEP 1: Verify Readiness**
```bash
python -m librarian exam readiness <concept_id>
```

If `ready: false`, inform user what's blocking mastery exam eligibility (incomplete sub-topics or active gaps).

**STEP 2: Create Exam**

Get creation context:
```bash
python -m librarian workshop context <concept_id> --type exam
```

Design exam lesson:
- **Type:** exam (not lesson)
- **Gates:** 4-5 gates, mixed types (GATE + CONNECT only)
- **Reasoning Moves:** Test all 5 moves comprehensively across all gates
- **Content:** Synthesize across all sub-topics, no new material
- **Difficulty:** Highest difficulty (8-9/10) to demonstrate mastery

Read COMMISSION.md for exam-specific constraints.

**STEP 3: Build HTML**

Use exam template:
```bash
python -m librarian workshop template --type exam
```

Follow the same structural rules as regular lessons but optimized for comprehensive assessment.

**STEP 4: Validate**
```bash
python -m librarian inspector validate <file_path> <concept_id> --type exam
```

Fix any hard rule violations before proceeding.

**STEP 5: Deploy**
```bash
python -m librarian workshop deploy <file_path> <concept_id> --sub-topic mastery_exam --type exam
```

**STEP 6: Student Takes Exam**

Student completes all gates in the browser. Responses are saved automatically via sync.js.

**STEP 7: Score Exam**

Observe session:
```bash
python -m librarian instruments observe <concept_id>_mastery_exam
```

Score all reasoning moves:
```bash
python -m librarian exam score <concept_id> --reasoning-moves '{"parametric_reasoning": 0.95, "scale_reasoning": 0.98, "constraint_analysis": 0.96, "critical_evaluation": 0.97, "transfer_and_scope": 0.95}'
```

**STEP 8: Determine Result**

Parse CLI output to check state transition:
```json
{
    "success": true,
    "scores_updated": {"parametric_reasoning": 0.95, "scale_reasoning": 0.98, ...},
    "state_transition": {"transitioned": true, "previous_state": "TESTING", "new_state": "OPERATIONAL"}
}
```

**PASS:** All reasoning moves >= 0.95 → State transitions to OPERATIONAL → Dependents unlock

**FAIL:** Any move < 0.95 → Gaps created → Stays in TESTING → Remediate and re-exam

**STEP 9: Report to User**

**On PASS:**
```
"Mastery Exam: PASSED

Concept: [concept_name]
State: TESTING → OPERATIONAL

Reasoning Move Scores (all >= 0.95):
- parametric_reasoning: [score]
- scale_reasoning: [score]
- constraint_analysis: [score]
- critical_evaluation: [score]
- transfer_and_scope: [score]

Concept unlocked for dependents. You are now operational in [concept_name].
Next frontier: [next_available_concept]"
```

**On FAIL:**
```
"Mastery Exam: Not Yet Passed

Reasoning moves below 0.95:
- [move_name]: [score] (NEEDS REMEDIATION)
- [move_name]: [score] (NEEDS REMEDIATION)

A remediation lesson will be created to address these gaps.
After completion, you may retake the Mastery Exam."
```

### 9.3 State Machine

```
TESTING + exam readiness true
    ↓
Sculptor creates exam
    ↓
Student takes exam
    ↓
Scientist scores
    ├→ PASS: All moves >= 0.95
    │    ↓
    │    TESTING → OPERATIONAL
    │    ↓
    │    Dependents: LOCKED → AVAILABLE
    │
    └→ FAIL: Any move < 0.95
         ↓
         Gaps created for failing moves
         ↓
         Stays in TESTING
         ↓
         Remediate failing moves
         ↓
         Re-exam
```

### 9.4 Remediation After Exam Failure

If exam fails:

**STEP 1:** Gaps are auto-created for moves < 0.95

**STEP 2:** Create remediation lesson(s):
```bash
python -m librarian workshop context <concept_id> --type remediation --gap-id <gap_id>
```

**STEP 3:** Deploy remediation:
```bash
python -m librarian workshop deploy <file_path> <concept_id> --type remediation --gap-id <gap_id>
```

**STEP 4:** After remediation complete, score:
```bash
python -m librarian scientist score-remediation <gap_id> --score <score>
```

**STEP 5:** When all gaps resolved, student retakes Mastery Exam

### 9.5 Verification Checklist

After completing Mastery Exam protocol:
- [ ] `exam readiness` returned `ready: true`
- [ ] Exam lesson created and validated
- [ ] `instruments observe` found session data
- [ ] All 5 reasoning moves have scores
- [ ] `scientist score-lesson` returned `success: true`
- [ ] State transition verified (TESTING → OPERATIONAL on PASS)
- [ ] User received result report

### 9.6 Prohibitions

**DO NOT:**
- Create exam if `exam readiness` returns `false`
- Skip validation step
- Deploy without checking validation output
- Score exam without observing session data first
- Assume state transition succeeded without checking CLI output
- Allow re-exam without completing remediation gaps

---

## 10. RE-REMEDIATION WORKFLOW

When a remediation lesson is scored and the student FAILS (score < GAP_RESOLUTION_THRESHOLD of 0.90), the system supports a retry loop with escalation.

### 10.1 After Remediation Fails

**STEP 1:** Scientist scores remediation → score < 0.90 → gap stays active, attempt logged via:
```bash
python -m librarian gap fail <gap_id> --score <score>
```

**STEP 2:** Student returns to Hub Journey → sees "Retry Remediation (Attempt #N)" button instead of hidden remediation section.

**STEP 3:** Student clicks retry button → SCULPTOR PROTOCOL message is generated with:
- Attempt number
- Prior attempt scores
- Escalation tier (standard → deeper_scaffolding → sensei_dialogue)

**STEP 4:** Sculptor reads SCULPTOR.md escalation rules and creates a NEW versioned remediation lesson:
- File: `{sub_topic}_remediation_v{N}.html` (does NOT overwrite previous)
- Manifest key: `{sub_topic}_remediation_v{N}` (preserves history)

### 10.2 Escalation Tiers

| Attempt | Tier | Strategy |
|---------|------|----------|
| 1 | `standard` | Different approach than original lesson |
| 2 | `deeper_scaffolding` | Break into smaller steps, concrete before abstract |
| 3+ | `sensei_dialogue` | Sensei tutoring dialogue BEFORE creating lesson |

### 10.3 Sensei-First Flow (Attempt 3+)

After 2 failed remediation attempts, the system recommends Sensei dialogue:

1. Student sees "SENSEI DIALOGUE RECOMMENDED" in the protocol
2. Claude reads `SENSEI.md`, pulls sensei context with `python -m librarian sensei context <concept>`
3. Sensei conducts targeted Socratic dialogue about the specific confusion
4. Sensei identifies the root misconception
5. THEN Sculptor creates attempt 3 remediation, informed by Sensei's findings

### 10.4 Workshop Context

The workshop context command now includes attempt history:
```bash
python -m librarian workshop context <concept> --type remediation --gap-id <gap_id>
```

Returns additional `remediation_history` field:
```json
{
    "attempt_number": 2,
    "prior_attempts": [{"score": 0.50, "status": "failed", "date": "2026-02-14"}],
    "escalation": {"tier": "deeper_scaffolding", "label": "Deeper Scaffolding", "instructions": "..."}
}
```

### 10.5 Versioned Filenames

Remediation lessons now use versioned filenames to avoid collisions:
- `{sub_topic}_remediation_v1.html` (first attempt)
- `{sub_topic}_remediation_v2.html` (second attempt)
- Manifest keys follow the same pattern

### 10.6 Thresholds Reference

| Threshold | Value | Used For |
|-----------|-------|----------|
| Gap creation | < 0.50 | Auto-create gap when reasoning move scores below this |
| Gap resolution | >= 0.90 | Remediation must reach this to resolve gap |
| Mastery (OPERATIONAL) | >= 0.95 | All reasoning moves must reach this via Mastery Exam |

---

## VERSION

3.1.0 - Re-remediation workflow with escalation (Feb 15, 2026)
  - Versioned remediation filenames prevent overwrites
  - Tri-state remediation button in Hub Journey
  - Escalation tiers: standard → deeper_scaffolding → sensei_dialogue
  - Workshop context includes attempt history
  - Fixed field mismatches (gap_id→id, remediation_tried→remediation_attempts)
  - Fixed threshold display (0.5→0.90 from config)

3.0.0 - Reasoning move scoring engine (Feb 13, 2026)
  - 5 reasoning moves replace 6 dimensions (compressed from initial 12)
  - Dual-axis scoring: content mastery × reasoning moves
  - Legacy dimension support preserved for existing progress
  - OPERATIONAL: all tested moves >= 0.95, min 3 distinct

2.0.0 - CLI-based execution (Feb 3, 2026)
  - All Python method calls replaced with CLI commands
  - Claude cannot call Python directly - must use CLI bridge
  - Composite commands for scoring (scientist score-lesson, score-remediation)

1.0.0 - Initial Protocol Document
