# Commission Contract

**The static rules governing lesson creation. The Sculptor reads this before creating any artifact.**

---

## Deployment

### File Locations

| Artifact | Path | Example |
|----------|------|---------|
| Lessons | `lessons/{concept_id}/{sub_topic_id}.html` | `lessons/scaling_laws/geometric.html` |
| Reviews | `lessons/{concept_id}/{sub_topic_id}_review.html` | `lessons/scaling_laws/geometric_review.html` |
| Remediation | `lessons/{concept_id}/{sub_topic_id}_remediation.html` | `lessons/scaling_laws/geometric_remediation.html` |
| Manifest | `lessons/data/manifest.json` | Updated by Workshop |
| Student Data | `librarian/records/student.json` | Via Librarian API |

**Note:** All lessons for a concept go in the same directory. The manifest tracks:
- `type`: "lesson" | "remediation" | "review"
- `targets_gap`: Gap ID for remediation lessons

### Naming Conventions

- Use concept_id from library.json (snake_case)
- Reviews are numbered sequentially: `_review_001`, `_review_002`
- Remediation lessons target root gap, not surface concept

### After Creation

1. Update `manifest.json` with new lesson entry
2. Update student mastery state via Librarian (marks concept AVAILABLE)
3. Lesson is now visible in Hub

### Enforcement: Inspector

**The Inspector module (`tools/inspector.py`) enforces these rules as executable code.**

Deployment is blocked if any hard rule fails:
```bash
python -m librarian inspector validate lesson.html concept_id --type lesson
python -m librarian inspector rules  # See all rules being enforced
```

| Hard Rules (Block Deploy) | Soft Rules (Warnings) |
|---------------------------|----------------------|
| All required phases present | Visualization elements present |
| Phases in correct order | Ambient background elements |
| 3-5 gates with mixed types (lessons) | |
| Each gate has rubric metadata | |
| Required scripts loaded | |
| Required body attributes | |
| Correct HTML structure | |
| No forbidden 3D tech | |

**Note:** `workshop deploy` automatically calls Inspector. There is no bypass.

---

## Scope Constraints: The Fragment-Only Rule

**CRITICAL: A lesson may ONLY teach content that appears in the fragments provided by Workshop context.**

The fragments are the complete scope boundary. They define:
- What concepts can be explained
- What equations can be introduced
- What vocabulary can be used

### What This Means

| Allowed | NOT Allowed |
|---------|-------------|
| Explaining fragment content in depth | Introducing concepts from future lessons |
| Using analogies to illuminate fragments | Teaching content that "unlocks" from this lesson |
| Building intuition for fragment equations | Adding equations not in the fragments |
| Connecting fragments to prerequisites already learned | Demonstrating applications from dependent concepts |

### CONNECT Phase Specifically

The CONNECT phase names what unlocks but does NOT teach it:
- "This unlocks rotation matrices" ✓
- "Here's how rotation matrices work..." ✗
- "You'll use this when solving problems in the next chapter" ✓
- [Interactive 3D simulation] ✗

### Why This Rule Exists

Without scope boundaries, lessons balloon. The Sculptor sees "this unlocks X" and pulls X into the lesson. But X belongs in its own lesson with its own fragments, gates, and mastery tracking.

**If it's not in the fragments, it's out of scope. Period.**

---

## Knowledge Assumption Rules

The following rules ensure no lesson assumes the student already understands something that has not been explicitly taught. These are the most important content rules in the system.

### Rule 1: No Orphan Concepts

**Every concept, symbol, term, or notation used in a lesson must be either:**
1. Introduced and explained FROM SCRATCH within THAT SAME lesson, OR
2. Established in a prerequisite lesson that the student has already completed

There are no exceptions. If the Sculptor writes "the sine of theta" but theta has not been defined in this lesson or a verified prerequisite, that is an orphan concept and the lesson is invalid.

**Verification method:** For every symbol or term that appears, the Sculptor must be able to point to either (a) the line in the current lesson where it was first introduced, or (b) the specific prerequisite lesson and sub-topic where the student learned it.

### Rule 2: Math From Zero

**Every equation must be built from elements the student already has.** Specifically:

- Every variable must be named and physically defined before it appears in an equation
- Every operation (multiplication, exponentiation, function application) must be motivated — "we need to measure how much surface there is, which means length times length"
- Every symbol must carry physical meaning before it carries mathematical meaning
- No equation may be presented fully-formed — it must be assembled piece by piece
- Even basic notation (superscripts for exponents, the proportionality symbol, fractions) must be explained if the student has not encountered them in a completed prerequisite

**Correct:** "We call the length of one side L. The area of one face is L times L. We write this as L² — that little raised 2 means 'multiplied by itself.' So area scales as L²."

**Incorrect:** "Surface area scales as L²" (L, exponent notation, and "scales as" all appear without introduction)

### Rule 3: Prerequisite Recall

**When a lesson depends on knowledge from a prerequisite, it must BRIEFLY recall that knowledge at the point of use.** Do not assume the student remembers.

- Include a 1-2 sentence recall: "In [prerequisite], we learned that [key concept]. We now build on that."
- This is not re-teaching — it is a signpost that reconnects the student to prior knowledge
- The recall must name the specific concept, not just reference the lesson title

**Example:** "Earlier, we established that [prior concept]. Now we'll see what that means for [current topic application]."

---

## Lesson Structure

Every full lesson follows this phase order. Phases cannot be skipped (except as noted for reviews/remediation).

```
HOOK → MECHANISM → FORMALIZE → VISUALIZE → GATE → CONNECT
```

### HOOK Phase

**Purpose:** Create curiosity through physical scenario. Ground the abstract in reality.

**Rules:**
- Start with a physical, tangible scenario
- NO math yet - pure intuition
- Ask a question that creates tension ("What would happen if...?")
- Connect to something the student can see, touch, or imagine building
- Keep it brief - 2-3 short paragraphs max

**Example opening:**
> "Imagine you're mixing paint colors. You want to predict what color you'll get. But how much of each color matters? And does the order change things? Before we can predict the result, we need a way to describe it precisely..."

**Anti-patterns (don't do this):**
- Starting with "A formal definition is..."
- Jumping straight to equations
- Abstract descriptions without physical grounding

---

### GROUND Phase (Optional)

**Purpose:** Establish prerequisite knowledge that has not been formally taught in the curriculum. This is NOT a required phase — the Sculptor uses judgment to determine when it is needed.

**When to include GROUND:**
- Mathematical fundamentals not explicitly taught in a prior lesson (e.g., what exponents mean, what "proportional" means)
- Old prerequisites that need more than a 1-2 sentence recall
- Notation or conventions the student hasn't encountered yet

**When NOT to include GROUND:**
- A brief Prerequisite Recall (Rule 3) is sufficient
- The ground material would exceed 1/3 of the lesson (split into a separate lesson instead)
- The knowledge IS covered by a completed prerequisite lesson

**Position in sequence:** `HOOK → GROUND → MECHANISM → ...`

**Rules:**
- Teach from zero — no assumptions about what the student "should" know
- Keep it focused — only establish what THIS lesson needs
- Build to the point where the student has every tool needed for MECHANISM
- Use the same cognition patterns and physical grounding as MECHANISM
- End with a clear bridge: "Now that we have [tool], we can explore [topic]..."

**Template:**
```html
<section class="phase" data-phase="ground">
    <div class="phase-content">
        <h2>Building Your Tools</h2>
        <!-- Teach prerequisite knowledge from scratch -->
        <!-- Every symbol defined, every operation motivated -->
        <!-- Physical meaning before mathematical notation -->
        <!-- Bridge sentence to MECHANISM at the end -->
    </div>
</section>
```

**Note:** The Inspector does NOT require GROUND — it is not in the required phases list. However, the **No Orphan Concepts** rule (see Knowledge Assumption Rules above) makes GROUND necessary whenever prerequisite knowledge is missing. The Sculptor is responsible for this judgment.

---

### MECHANISM Phase

**Purpose:** Explain HOW it works. Build the mental model.

**Rules:**
- Lead with physical mechanism, not formula
- Use the student's cognition patterns (from Records):
  - `physical_first` → Start with what you can see/touch
  - `construction` → Use building metaphors ("foundation", "stack", "construct")
  - `music_symphony` → Use musical metaphors for mathematical flow
  - `chaos_order` → Frame as balance between chaos and order
- Trace cause → effect relationships
- Use analogies that connect to prior knowledge
- Build up complexity gradually

**Structure:**
1. The simplest case (what's the core idea?)
2. Why it works (the underlying principle)
3. What each part contributes (component roles)
4. How parts interact (the mechanism)

**Anti-patterns:**
- Explaining WHAT without WHY
- Assuming understanding without building to it
- Using jargon before defining it physically

---

### FORMALIZE Phase

**Purpose:** Translate the mechanism into precise mathematical language.

**Rules:**
- **NEVER drop a full equation without building to it**
- Order: Definition → Equation → Derivation
- Each symbol must be grounded in the physical mechanism first
- Show where each piece comes from
- Connect back to the MECHANISM phase constantly

**Building an equation:**
```
1. "We need to track the x and y coordinates..."
2. "The new x depends on the old x and y, scaled by how much we rotate..."
3. "That scaling is exactly what cosine and sine give us..."
4. "So: x' = x·cos(θ) - y·sin(θ)"
5. "Let's verify: when θ=0, we get x'=x (no rotation). ✓"
```

**For derivations:**
- Show each step
- Explain WHY each manipulation is valid
- Use the student's patterns (music_symphony → "resolving" to the final form)

**Anti-patterns:**
- "The equation is: [formula]" (no buildup)
- Skipping steps ("it can be shown that...")
- Formulas without physical meaning attached

---

### VISUALIZE Phase

**Purpose:** Make the abstract visible. Let the student interact and see cause → effect.

**Rules:**
- **2D Canvas ONLY** (no 3D libraries)
- **Maximum 5-7 visual elements** (points, vectors, arcs, etc.)
- Each visualization illuminates ONE concept
- Must be interactive where possible (sliders, draggable points)
- Show cause → effect: when input changes, output changes visibly

**Required elements:**
- Clear labels on all elements
- Color coding with legend if multiple elements
- Controls that let student experiment
- State that persists during interaction (no flicker/reset)

**Visualization types:**
| Type | Use for |
|------|---------|
| Point trajectory | Showing how a point moves through transformation |
| Vector field | Showing direction/magnitude relationships |
| Before/After | Showing transformation results |
| Interactive slider | Letting student control a parameter |
| Step-through | Breaking a process into discrete steps |

**Anti-patterns:**
- Too many elements (cognitive overload)
- Static images when interaction would help
- Visualization that doesn't connect to the math
- 3D when 2D suffices

---

### GATE Phase

**Purpose:** Measure understanding. Provide data for the Scientist.

**Rules:**
- **5 gates per full lesson** (3 for narrow-scope sub-topics, 1-2 for remediation/review)
- **Mix of gate types required** (not all the same type)
- Each gate declares which reasoning move it tests
- Include rubric for Scientist to score against
- **Gates must follow the Prodigy Forging escalation arc** — see SCULPTOR.md for the 5-gate framework (Confirm → Apply → Stress → Forge → Anvil) and 7 named design patterns

**Gate placement:**
- After MECHANISM (Gate 1: Confirm understanding)
- After FORMALIZE (Gate 2: Apply the math)
- After VISUALIZE (Gates 3-5: Stress → Forge → Anvil, escalating intensity)

**See Gate Specification section for types and format. See SCULPTOR.md Prodigy Forging section for intensity patterns and rubric scaling.**

---

### CONNECT Phase

**Purpose:** Place this concept in the larger knowledge graph. Show what it enables.

**Rules:**
- Link backward: "This builds on [prerequisites]"
- Link forward: "This unlocks [dependents]"
- Show the concept's role in the student's larger learning goal
- Create anticipation for what's next

**Structure:**
1. Summary of what was learned (2-3 bullets)
2. How it connects to what came before
3. What it makes possible next
4. Optional: Real-world application teaser

**Anti-patterns:**
- Ending abruptly after gates
- Not connecting to the larger journey
- Listing too many connections (focus on 2-3 key ones)

---

## Visualization Constraints

### Technical Requirements

```
Canvas: 2D only (HTML5 Canvas or SVG)
Max elements: 5-7 visible at once
Interaction: Sliders, draggable points, buttons
Animation: Smooth transitions, no jarring jumps
State: Maintain state during interaction
```

### Design Requirements

| Requirement | Specification |
|-------------|---------------|
| Background | Clean, minimal (light or dark based on Hub theme) |
| Colors | High contrast, colorblind-friendly palette |
| Labels | Always visible, never overlapping |
| Controls | Clearly labeled, intuitive range |
| Reset | Always provide reset button |

### Element Limits

Each visualization should have:
- 1-2 primary elements (the focus)
- 2-3 supporting elements (context)
- 1-2 control elements (interaction)

If you need more, split into multiple visualizations.

---

## Gate Specification

### Gate Types

Gate TYPE is the cognitive operation demanded. All gates use free-text response (textarea). Reasoning move is the SKILL tested.

| Type | Cognitive Operation | Best For Testing |
|------|-------------------|-----------------|
| **ARTICULATE** | Construct an explanation chain | parametric_reasoning, scale_reasoning |
| **TRANSFER** | Extend reasoning to unfamiliar territory | transfer_and_scope, constraint_analysis |
| **BREAK_IT** | Reason about failure modes and boundaries | critical_evaluation, constraint_analysis |
| **TRACE** | Follow a reasoning path through a mechanism | parametric_reasoning, scale_reasoning |

### Gate Format

Every gate is a phase section with gate attributes. All gates use a single textarea for response. Scenario/what-if context belongs in `gate-prompt`, not `gate-response`.

```html
<section class="phase gate" data-phase="gate-1" data-gate-id="gate_{concept}_01" data-gate-type="ARTICULATE">
    <div class="phase-content">
        <h2>Gate Title</h2>

        <!-- Metadata as JSON script (parsed by Instruments) -->
        <script type="application/json" class="gate-metadata">
        {
            "reasoning_move": "parametric_reasoning",
            "rubric": {
                "1.0": "Reasoning chain: [criteria describing reasoning quality]",
                "0.7": "Partial chain: [criteria — may include arithmetic errors with sound reasoning]",
                "0.4": "Fragmented: [criteria — correct answer possible but no visible reasoning]",
                "0.0": "Absent: [criteria]"
            },
            "computation_note": "Optional: note any computation the student might attempt, scored separately from reasoning"
        }
        </script>

        <!-- Prompt (includes scenario/what-if context) -->
        <div class="gate-prompt">
            <p>The question or challenge for the student...</p>
        </div>

        <!-- Response area (universal textarea) -->
        <div class="gate-response">
            <textarea id="response-gate_{concept}_01" rows="8" placeholder="Explain your reasoning..."></textarea>
        </div>

        <button class="gate-submit">Submit Response</button>

        <div class="gate-acknowledge" hidden>
            Response recorded. Continue to next phase.
        </div>
    </div>
</section>
```

**Required attributes:**
- `data-gate-id` - Unique gate identifier
- `data-gate-type` - ARTICULATE | TRANSFER | BREAK_IT | TRACE
- `class="gate-metadata"` - On the JSON script for parsing

### Rubric Guidelines

Each rubric level must be:
- **Observable** (based on what student says/does, not inferred)
- **Distinct** (clear difference between levels)
- **Actionable** (Scientist can match response to level)

### Rubric Authoring Rules

These four rules are mandatory for every rubric in every gate:

1. **No rubric level may use "correctly computes" / "correct values" as primary criterion.** Computation accuracy is a secondary signal. The primary axis is reasoning quality.
2. **Every rubric level must describe a reasoning quality.** What does the reasoning chain look like at this level? Not "correct answer" but "clear causal chain identifying..."
3. **0.7 must accommodate correct reasoning with arithmetic errors.** A student who reasons correctly through the mechanism but makes a calculation mistake scores >= 0.7.
4. **0.4 describes fragmented reasoning, not wrong computation.** A student at 0.4 can name some relevant factors but cannot connect them into a chain.

**Example rubric for ARTICULATE gate on scaling:**

| Score | Criteria |
|-------|----------|
| 1.0 | Clear causal chain: identifies dimension types → connects to exponents → explains WHY higher dimensions shrink faster |
| 0.7 | Correct reasoning direction (higher dimensions shrink faster), one link vague or arithmetic error in example |
| 0.4 | Names relevant factors (dimension, exponent) but cannot connect them into a causal chain |
| 0.0 | Cannot identify the relevant variables or their relationships |

### Response Capture

Gate responses are saved to `student.json` via the Librarian (single source of truth):

```json
{
  "lesson_id": "scaling_laws",
  "gate_responses": [
    {
      "gate_id": "gate_sl_01",
      "gate_type": "ARTICULATE",
      "concept_id": "scaling_laws",
      "response": "The student's actual response text...",
      "attempt": 1,
      "phase": "GATE"
    }
  ]
}
```

The sync server passes data to the Librarian. The Sculptor just creates the gate structure.

---

## Student Tailoring

### Using Cognition Patterns

The Sculptor must read the student's cognition patterns from Records and adapt content accordingly.

| Pattern | How to Use |
|---------|------------|
| `physical_first` | Lead every explanation with tangible, physical scenarios. "Imagine holding..." |
| `construction` | Use building metaphors. "Foundation", "stack on top of", "construct from pieces" |
| `music_symphony` | Describe mathematical derivations as musical progressions. "This resolves to..." |
| `chaos_order` | Frame concepts as balance. "Without this constraint, chaos. With it, controlled motion." |
| `vector_space` | Describe transformations as movement through space. "The point travels along..." |
| `questions_navigation` | Frame sections as answering questions. "The question is: how do we...?" |
| `bottom_up` | Start with simplest case, build complexity. "In the simplest case... now add..." |
| `transformation` | Focus on change, not static states. "What changes? How? Why?" |

### Primary Patterns

The student's `primary_patterns` (usually 3-4) should dominate the lesson's framing. Secondary patterns can appear but shouldn't conflict with primary ones.

### Teaching Notes

Always check `teaching_notes` in Records. These are specific instructions that override general patterns.

---

## Creation Types

### New Lesson

**Scope:** Full lesson with all phases

**Include:**
- All 6 phases (HOOK → CONNECT)
- 3-5 gates (mixed types)
- At least 1 interactive visualization
- Full formalization

**When:** Student requests new concept, no blocking gaps or reviews

---

### Review Probe

**Scope:** Minimal assessment to check retention

**Include:**
- Brief hook (1 paragraph reminder)
- 1-2 targeted gates
- NO new content
- NO full formalization (reference only)

**Skip:**
- Full MECHANISM (brief reminder only)
- Full FORMALIZE (reference existing knowledge)
- CONNECT (already established)

**Target:**
- Gates should test reasoning moves that were weakest in original learning
- Or test reasoning moves most likely to decay (typically: constraint_analysis, critical_evaluation)

**When:** Retention scheduler flags concept for review

---

### Remediation Lesson

**Scope:** Focused lesson on specific gap

**Include:**
- HOOK that addresses the specific misconception or gap
- MECHANISM focused on what's missing
- Gates that specifically test the gap area (target reasoning move)
- CONNECT back to the concept that revealed the gap

**Required body attributes:**
```html
<body data-lesson-id="{concept_id}"
      data-sub-topic-id="{sub_topic_id}_remediation"
      data-lesson-type="remediation"
      data-gap-id="{gap_id}"
      data-target-reasoning-move="{reasoning_move}">
```

**Adapt based on gap type:**

| Gap Type | Focus |
|----------|-------|
| MISCONCEPTION | Directly address the wrong mental model. Show why it fails. |
| MISSING_PREREQUISITE | Teach the prerequisite, then connect to target concept. |
| PARTIAL_UNDERSTANDING | Fill in the missing pieces, don't re-teach everything. |
| TRANSFER_FAILURE | More examples of application. Different contexts. |
| SURFACE_LEARNING | Deeper mechanism work. More "why" less "what". |

**Deployment:**
```bash
# Workshop handles gap tracking automatically
python -m librarian workshop deploy lesson.html scaling_laws --sub-topic geometric_remediation --type remediation --gap-id gap_scaling_transfer_001
```

**When:** Gap Diagnoser identifies root cause needing remediation

---

## Validation Checklist

Before finalizing any lesson, the Sculptor verifies:

### Structure
- [ ] All required phases present (or intentionally skipped for review/remediation)
- [ ] Phase order is correct
- [ ] No phase is empty

### Scope
- [ ] All content derives from provided fragments only
- [ ] No concepts from future/unlocked lessons are taught
- [ ] CONNECT names what unlocks but does not demonstrate it
- [ ] No equations appear that aren't in the fragments

### Content
- [ ] HOOK starts with physical scenario, no math
- [ ] MECHANISM uses student's cognition patterns
- [ ] FORMALIZE builds equations piece by piece
- [ ] No equation appears without buildup

### Visualization
- [ ] 2D Canvas only
- [ ] Max 5-7 elements per visualization
- [ ] Interactive controls present
- [ ] Labels are clear

### Gates
- [ ] 3-5 gates for full lesson (1-2 for review)
- [ ] Mixed gate types
- [ ] Each gate has metadata with reasoning_move + rubric
- [ ] Response area allows free-form or structured input

### Knowledge Assumptions
- [ ] No orphan concepts: every symbol/term introduced before use or covered by completed prerequisite
- [ ] Math built from zero: no equation appears fully-formed without piece-by-piece construction
- [ ] Prerequisite recall present where lesson depends on prior knowledge
- [ ] GROUND phase included if non-trivial prerequisites need establishing

### Tailoring
- [ ] Content uses student's primary cognition patterns
- [ ] Teaching notes are respected
- [ ] Explanations match student's level

### Deployment
- [ ] File saved to correct location
- [ ] manifest.json updated
- [ ] Student state updated via Librarian

---

## Mastery Exam Rules

Mastery Exams are a distinct lesson type with their own constraints. They function as final comprehensive assessments that validate a student's command of all reasoning moves across a complete concept.

### Structure Requirements

| Property | Exam Rule |
|----------|-----------|
| **Phases** | GATE + CONNECT only |
| **Teaching phases** | NONE (no HOOK, MECHANISM, FORMALIZE, VISUALIZE) |
| **Gate count** | 3-5 gates |
| **Gate diversity** | Each gate tests a different reasoning move |
| **Coverage** | Must test all reasoning moves the concept targets (minimum 3 distinct moves) |
| **Scenarios** | Novel — cannot recycle content or gate prompts from sub-topic lessons |

Mastery Exams assume the student has completed all sub-topics for the concept and achieved OPERATIONAL status on each. The exam is not a teaching artifact — it is pure assessment.

### Deployment

- File naming: `{concept_id}_mastery_exam.html`
- Body attribute: `data-lesson-type="exam"`
- Location: `lessons/{concept_id}/{concept_id}_mastery_exam.html`
- Inspector validates with exam-specific rules (no HOOK, no MECHANISM, no FORMALIZE, no VISUALIZE required)
- Deploy command: `python -m librarian workshop deploy <file> <concept_id> --sub-topic mastery_exam`

### Gate Design for Exams

**Reasoning Move Specification**
- Each gate must specify `data-reasoning-move="[move_name]"` in the metadata
- Use all 4 gate types if possible (ARTICULATE, TRANSFER, BREAK_IT, TRACE) for cognitive diversity
- No gate may repeat a reasoning move (each move tested exactly once, or not at all)

**Scenario Design**
- Scenarios must be realistic and domain-relevant (use the student's chosen topic as context)
- Each scenario must be novel — different from any gate in the sub-topic lessons
- Scenarios should integrate multiple concepts from the lesson to test synthesis
- No hints or scaffolding — this is final assessment, not guided discovery

**Rubric Standards**
- Same 4 Rubric Authoring Rules apply (see COMMISSION.md Rubric Authoring Rules section)
- Rubrics must distinguish between partial understanding and mastery clearly
- 0.95 threshold: Student must score >= 0.95 on all reasoning moves to pass the exam

### Review Cadence

Mastery Exams are deployed when:
1. All sub-topics of a concept reach OPERATIONAL status
2. No active gaps remain on the concept
3. The student is ready for comprehensive assessment before advancing to dependent concepts

---

## Version

3.0.0 - Reasoning-first paradigm shift (Feb 14, 2026)
  - Gate TYPE is cognitive operation, not response format
  - Universal textarea for all gate types
  - Rubric Authoring Rules added (4 mandatory rules)
  - computation_note advisory field in metadata template

2.0.0 - Reasoning move scoring engine (Feb 13, 2026)
  - Gate metadata uses `reasoning_move` instead of `dimensions_tested`
  - Body attributes use `data-target-reasoning-move`

1.0.0 - Initial Commission Contract
