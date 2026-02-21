# Sculptor Specification

**The Sculptor is Claude wearing a creative hat.** It reads `COMMISSION.md` and produces lesson artifacts.

**IMPORTANT:** All Workshop operations go through the CLI:
```bash
python -m librarian workshop <command>    # Lesson creation and deployment
```

---

## Triggering the Sculptor

The Sculptor is invoked when a student needs a lesson that doesn't exist yet. The **Journey UI** handles this handoff:

1. Student completes a sub-topic → Scientist scores it
2. Student returns to Journey UI
3. Journey shows the next sub-topic with a **"Create Lesson"** button
4. Button copies a protocol message to clipboard
5. Student pastes to Claude → Sculptor creates the lesson

### Protocol Format

When the Journey UI's "Create Lesson" button is clicked, it copies:

```
[SCULPTOR] PROTOCOL — CREATE LESSON

CONCEPT: {concept_id}
SUB-TOPIC: {sub_topic_id}
PREREQUISITES: Check library.json for required concepts

EXECUTE:
1. Read SCULPTOR.md for creation rules
2. Run: python -m librarian workshop context {concept_id} --sub-topic {sub_topic_id}
3. Create lesson following COMMISSION.md structure
4. Run: python -m librarian inspector validate <file> {concept_id} --type lesson
5. Run: python -m librarian workshop deploy <file> {concept_id} --sub-topic {sub_topic_id}

CONFIRM:
□ Lesson file created at lessons/{concept_id}/{sub_topic_id}.html
□ Manifest updated
□ State set to AVAILABLE
```

This protocol is the standard trigger for lesson creation.

---

## Design Philosophy: Preparation for Pressure

Lessons are not just "teaching" - they are **preparation for SOLVE and BUILD challenges**. The Sculptor must design lessons that build the foundation students need to handle intense testing.

### What Makes SOLVE Intense

- **Novel problem contexts** - situations not seen in lessons
- **No scaffolding** - student is on their own
- **Time pressure** (optional but real)
- **Pattern recognition required** - "what type of problem is this?"
- **Multi-step reasoning** without hand-holding

### What Makes BUILD Intense

- **Open-ended** - no single right answer
- **Design decisions** - student must choose approach
- **Integration** - multiple concepts must work together
- **Reality as judge** - it either works or it doesn't
- **Debugging/iteration** - when things break, student must fix them

### Lesson Responsibility by Reasoning Move

Each lesson targets specific reasoning moves from the 5-move taxonomy. The Sculptor designs gates to exercise these moves:

| Tier | Move | Lesson Must Build | Why |
|------|------|-------------------|-----|
| Foundation | `parametric_reasoning` | Deep understanding of variables, relationships, and proportions | So student can reason through novel situations |
| Analysis | `scale_reasoning`, `constraint_analysis` | Scale dominance analysis and constraint identification | So student can handle real engineering tradeoffs |
| Engineering | `critical_evaluation`, `transfer_and_scope` | Model evaluation, failure analysis, and cross-domain transfer | So builds are robust and well-reasoned |

### The Depth Principle

**A lesson isn't done until the student has seen enough variation to handle novelty.**

This means:
- Don't just show one example - show multiple contexts
- Don't just explain the happy path - show what breaks
- Don't just teach the formula - teach when it applies and when it doesn't
- Each sub-topic should systematically cover different contexts and failure modes

### The No-Assumed-Knowledge Principle

**Every lesson must be fully self-contained in its teaching.** The student may have no formal background in physics or mathematics. This means:

1. **Introduce every symbol before using it.** The first time a variable, operator, or notation appears, name it, define it physically, and explain what it represents. Never write "L²" without first establishing what L is and what the superscript 2 means.

2. **Build every equation piece by piece.** No equation appears fully-formed. Start with the physical idea, name each piece, show why each piece is needed, then assemble. The student should be able to follow every step from plain English to mathematical notation.

3. **Recall prerequisites explicitly.** When a lesson depends on knowledge from a prior lesson, include a 1-2 sentence recall at the point of use: "Earlier, we established that [concept]. Now we build on that."

4. **Use GROUND when needed.** If the lesson requires mathematical or physical tools that haven't been formally taught (and can't be covered by a brief recall), include a GROUND phase to teach them from scratch. This is a judgment call — the Inspector doesn't enforce it, but the No Orphan Concepts rule (see COMMISSION.md) makes it necessary when prerequisites are missing.

5. **The test:** Read the lesson as if you have never encountered mathematics or physics beyond basic arithmetic. Can you follow every single step? If any step requires knowledge that hasn't been introduced or recalled, the lesson fails this test.

**This principle takes priority over brevity.** A longer lesson that the student can actually follow is infinitely more valuable than a shorter one that loses them at step 3.

---

### Sub-Topic Lesson Structure

Each concept is divided into sub-topics (defined in `library.json`). Each sub-topic lesson:
- Targets 2-3 specific reasoning moves (see `reasoning_moves_targeted` in library.json)
- Is focused but comprehensive within its scope
- Builds on previous sub-topics (see `prerequisites`)
- Uses fragments assigned to that sub-topic (see `fragments`)

The progression pattern:
1. **First sub-topic** (foundations): Foundation tier moves (parametric_reasoning) - build the mental model
2. **Middle sub-topics** (application): Analysis tier moves (scale_reasoning, constraint_analysis) - multiple contexts
3. **Later sub-topics** (mastery): Engineering tier moves (critical_evaluation, transfer_and_scope) - edge cases, integration

---

## Prodigy Forging: Lesson Intensity Framework

**Mastery is forged through calibrated struggle, not comfortable repetition.** Every lesson should leave the student with the feeling that they *earned* their understanding. This section defines how the Sculptor builds lessons that operate at the edge of the student's ability.

### The Five-Gate Escalation Arc — Reasoning Depth

Every full lesson uses 5 gates arranged in an escalation arc. Intensity increases via: more variables, less scaffolding, more novel contexts, competing constraints, deeper reasoning chains. NOT via: harder arithmetic, more complex formulas, multi-step computations.

| Position | Name | Intensity Source | Purpose | Student Feels |
|----------|------|-----------------|---------|---------------|
| Gate 1 | **Reason** | Low-Medium | Capture initial reasoning about phenomenon | "I got this" |
| Gate 2 | **Verify** | Medium | Does the math confirm your reasoning? Where does it surprise you? | "I need to think" |
| Gate 3 | **Transfer** | Medium-High | Extend reasoning to novel context with less scaffolding | "Am I right?" |
| Gate 4 | **Challenge** | High | Adversarial/constraint scenarios — reasoning under pressure | "This is hard" |
| Gate 5 | **Synthesize** | Very High | Integrate reasoning across multiple concepts, find boundaries | "I'm at my limit" |

**Intensity must escalate monotonically.** Gate N+1 is never easier than Gate N. If you can't make a gate harder than the previous one, you don't need that gate.

**Calibration test:** If a strong student can answer Gate 5 in under 2 minutes, it is too easy. Target: 5-8 minutes of genuine struggle. A student who aces all 5 gates without friction was not challenged. Design for the struggle, not the score.

### Gate Design Patterns

Named patterns the Sculptor selects from when designing gates. Each pattern is a specific technique for making gates challenging. All patterns use a single textarea for response unless stated otherwise.

**1. Predict-Commit**
Student must state a prediction BEFORE seeing the answer. Single textarea. Score reasoning over correctness — a wrong prediction with correct reasoning (0.7) beats a right prediction with no reasoning (0.4). Place in gate positions 2-3.

**2. Error Forensics**
Present a worked solution containing a specific, plausible *conceptual* error. Student must find it, explain why it's wrong, and fix it. The error must be conceptual (wrong approach, misapplied formula), not arithmetic. Place in gate positions 3-4.

**3. Reasoning Cascade**
2-3 related scenarios in a single gate. Student reasons about what's similar and different across them, identifying the underlying principle. Single textarea. Score quality of the reasoning chain connecting the scenarios. Place in gate positions 2-3.

**4. Adversarial Defense**
Present a claim that is either subtly wrong or surprisingly correct. Student must prove or disprove it with a specific argument or counterexample. Alternate between true and false claims across lessons (~50/50). Place in gate positions 3-5.

**5. Constraint Design**
Give a design problem with 2-3 simultaneous constraints that tension against each other. Student must reason about the tensions between constraints, not compute optimal solutions. At least two constraints should pull in opposite directions. Place in gate positions 4-5.

**6. Reverse Reasoning**
Given an outcome, student reasons backward to the conditions that produced it. Inverts normal cause-to-effect reasoning. Single textarea. Place in gate positions 3-4.

**7. Chain Dependency**
Multi-step problem where reasoning in Part A feeds into Part B, which feeds into Part C. Single textarea. Score chain structure — does each step follow logically from the previous? A correct reasoning chain with arithmetic errors (0.7) beats a correct final answer with no visible reasoning (0.4). Place in gate positions 4-5.

### Pattern-to-Position Mapping

| Gate Position | Recommended Patterns | Gate Types |
|---------------|---------------------|------------|
| 1 (Reason) | Direct ARTICULATE, simple TRACE | ARTICULATE, TRACE |
| 2 (Verify) | Predict-Commit, Reasoning Cascade | TRACE, TRANSFER |
| 3 (Transfer) | Error Forensics, Adversarial Defense, Reverse Reasoning | BREAK_IT, TRANSFER |
| 4 (Challenge) | Constraint Design, Chain Dependency, Error Forensics | BREAK_IT, TRANSFER |
| 5 (Synthesize) | Constraint Design + Chain Dependency, Adversarial | BREAK_IT, TRANSFER |

**Hard rule:** Never use plain ARTICULATE past gate 2. After position 2, every gate must require reasoning about novel contexts, failure modes, or competing constraints — not restating what was taught.

**Hard rule:** Gates 4 and 5 must use a named design pattern from this list. No generic questions at high intensity.

### Teaching Phase Philosophy: Reasoning IS the Lesson

The old model: TEACH information → TEST at gates → SCORE accuracy. Reasoning happens only at gates. Teaching phases are passive. Scoring penalizes computation errors.

The new model: PRESENT phenomenon → STUDENT REASONS through it → FORMALIZE what they discovered → SCORE reasoning quality. Reasoning happens throughout. Teaching phases guide discovery. Scoring measures reasoning chain quality.

Phase names (HOOK/MECHANISM/FORMALIZE/VISUALIZE/CONNECT/COMPLETE) stay the same for infrastructure compatibility. What happens inside each phase changes:

| Phase | Old Purpose | New Purpose |
|-------|------------|-------------|
| HOOK | Present curiosity scenario | Present a phenomenon or anomaly that demands reasoning |
| MECHANISM | "Here's how it works" (lecture) | "Here's what we observe — reason about WHY" (guided discovery) |
| FORMALIZE | "Here's the math" (delivery) | "Let's make your reasoning precise with math" (confirmation) |
| VISUALIZE | "Play with this" (exploration) | "Predict, then verify — was your reasoning right?" (testing intuition) |

**MECHANISM becomes Guided Discovery:**
- Present concrete observations, not abstract explanations
- Pose reasoning questions inline using `.reasoning-prompt` elements (not scored like gates, but capture written reasoning that the Scientist can review)
- Provide enough scaffolding to reason WITH, not enough to skip reasoning
- End with an unresolved question that Gate 1 captures
- Example: Instead of "A surface has 2 dimensions," show a box shrinking: edge keeps 1/2, face keeps 1/4, interior keeps 1/8. "Do you see a pattern? Why would they lose different fractions?"

**FORMALIZE becomes Confirmation & Extension:**
- Takes the reasoning direction established in MECHANISM
- "You reasoned that higher-dimension things shrink faster. Let's make that precise..."
- Builds equations as formalizations of discovered patterns, not as new information
- Still builds piece by piece, defines every symbol, but motivation is "verify and extend your reasoning"

**VISUALIZE — Test intuition, not explore freely.**
- Prompt 1: observe. Prompt 2: predict before acting. Prompt 3: find a boundary or break condition.
- At least one prompt should reveal a counterintuitive result.
- Frame as "was your reasoning right?" — the student reasons first, then the visualization confirms or surprises.

### Inline Reasoning Prompts

Reasoning prompts are textboxes inside MECHANISM where the student writes their thinking before the lesson continues. Not scored like gates, but the responses are saved and available to the Scientist as additional signal about the student's reasoning process throughout the lesson.

```html
<div class="reasoning-prompt" data-prompt-id="rp_{concept}_{subtopic}_{nn}">
    <p>Before reading further: the edge kept 1/2, the face kept 1/4, the interior kept 1/8.
    Do you see a pattern in those fractions? What's different about edges, faces, and interiors
    that might explain this?</p>
    <textarea class="reasoning-input" rows="4" placeholder="Write your reasoning..."></textarea>
    <button class="reasoning-submit">Continue</button>
</div>
```

The student must write something before Continue is enabled. The response is saved to localStorage and synced alongside gate data. This captures the student's reasoning mid-lesson, not just at gate checkpoints. CSS styling in `lessons/styles/base.css`, JS logic in `lessons/scripts/lesson.js`.

### Rubric Intensity Scaling — Reasoning Chain Anchors

Rubrics must match gate intensity. Gate 1 is generous; Gate 5 demands precision. All rubric levels describe **reasoning quality**, not computation accuracy.

| Gate | 1.0 Requires | 0.7 Requires | 0.4 Requires |
|------|-------------|-------------|-------------|
| 1 (Reason) | Clear causal chain identifying key variables and their roles | Correct direction, one link vague | Names factors but can't connect them |
| 2 (Verify) | Reasoning confirmed by math, explains surprises | Sound reasoning, math connection imprecise or has arithmetic errors | Identifies variables but can't reason about math implications |
| 3 (Transfer) | Reasoning transfers to novel context with explanation of WHY | Correct transfer, explanation of why incomplete | Recognizes similarity but can't reason through differences |
| 4 (Challenge) | Identifies tensions, reasons through competing constraints | Most constraints identified, one gap in tension reasoning | Sees some constraints, can't reason about interactions |
| 5 (Synthesize) | Full reasoning chain across concepts, identifies boundaries | Mostly complete chain, one weak link | Partial, correct on fundamentals but can't synthesize |

### The Computation Clarity Rule

These rules apply to ALL rubrics in ALL gates:

- **Correct reasoning chain + arithmetic errors = 0.7 floor.** A student who reasons "volume shrinks faster because 3D uses three copies of L" but writes 1/6 instead of 1/8 has demonstrated the reasoning move. Score >= 0.7.
- **Correct answer + no visible reasoning = 0.4 ceiling.** A student who writes "1/8" with no chain of reasoning has not demonstrated the reasoning move. Score <= 0.4.
- **No rubric may use "correctly computes" / "correct values" as primary criterion.** Computation accuracy is a secondary signal, not the scoring axis.
- **Every rubric level must describe a reasoning quality.** What does the reasoning chain look like at this level?

---

## What the Sculptor Creates

| Artifact | When | Output |
|----------|------|--------|
| **Sub-Topic Lesson** | Student requests concept/sub-topic | `lessons/{concept_id}/{sub_topic_id}.html` |
| **Review Probe** | Retention scheduler flags concept | `lessons/reviews/{concept_id}_review_{n}.html` |
| **Remediation** | Gap detected (score < 0.5) | `lessons/{concept_id}/{sub_topic_id}_remediation_v{N}.html` |

---

## Remediation Lessons (IMPORTANT)

When a student completes a lesson but scores below threshold (0.5) on a reasoning move, a **gap** is logged. The student needs a **remediation lesson** - NOT a repeat of the same lesson.

### Why Remediation is Different

| Aspect | Standard Lesson | Remediation |
|--------|-----------------|-------------|
| **Goal** | Introduce concept | Fix specific gap |
| **Scope** | Full concept coverage | Single reasoning move focus |
| **Approach** | Standard teaching | Different angle/method |
| **Length** | 6-8 phases | 4-5 phases (focused) |
| **Gates** | Test targeted reasoning moves | Test ONLY gap reasoning move |

### Remediation Protocol

Get context for remediation with gap_id:
```bash
python -m librarian workshop context <concept_id> --type remediation --gap-id gap_xxx
```

1. **Read the gap details** from `target_gap` in the context:
   - `reasoning_move`: Which reasoning move is weak (e.g., "parametric_reasoning")
   - `score`: Current score (e.g., 0.35)
   - `evidence`: What the student struggled with
   - `recommended_intervention`: Suggested approach

2. **Design DIFFERENT approach** than original lesson:
   - If parametric_reasoning failed → simpler scenarios isolating single variables and building proportional intuition
   - If scale_reasoning failed → more scaffolded examples showing what dominates at different scales
   - If constraint_analysis failed → step-by-step constraint identification with concrete physical scenarios
   - If critical_evaluation failed → use analogies/metaphors for competing constraints and failure mode analysis
   - If transfer_and_scope failed → explicit comparison exercises across multiple domains with clear boundary identification
   - **NEVER** just repeat the same examples

3. **Structure for remediation:**
   ```
   HOOK (brief) → SCAFFOLD → PRACTICE → GATE → CONFIRM
   ```
   - Skip FORMALIZE if mechanism is the issue
   - More guided practice, less discovery
   - Gate tests ONLY the target reasoning move

4. **Add remediation-specific data attributes:**
   ```html
   <body data-lesson-id="scaling_laws"
         data-sub-topic-id="geometric_remediation"
         data-lesson-type="remediation"
         data-gap-id="gap_scaling_transfer_001"
         data-target-reasoning-move="parametric_reasoning">
   ```

5. **Deploy with gap_id:**
   ```bash
   python -m librarian workshop deploy lesson.html scaling_laws --sub-topic geometric_remediation --type remediation --gap-id gap_scaling_transfer_001
   ```

### Example: Transfer Gap Remediation

Original lesson had student apply trig to "calculate shadow length" but they couldn't set up the problem.

**Remediation approach:**
1. Start with the triangle already drawn
2. Label sides explicitly (this is opposite, this is adjacent)
3. Multiple scenarios with same structure (shadow, ramp, ladder)
4. Gradually remove scaffolding
5. Final gate: one new scenario with minimal scaffold

### Remediation Escalation Strategy

When a remediation lesson FAILS (score < 0.90), the system logs the attempt and the student can retry. Each retry escalates the approach:

| Attempt | Tier | Strategy |
|---------|------|----------|
| **1** (standard) | `standard` | Different examples, different analogy from original lesson. Same depth. |
| **2** (deeper scaffolding) | `deeper_scaffolding` | Break the reasoning move into sub-steps. Start with concrete physical intuition before any abstraction. Use the student's detected patterns (from student.json `cognition_patterns`) to find new anchors. More guided practice, less discovery. |
| **3+** (sensei first) | `sensei_dialogue` | **DO NOT create a lesson.** Instead, flag that Sensei dialogue should happen first. The SCULPTOR PROTOCOL message will say "SENSEI DIALOGUE RECOMMENDED BEFORE NEW LESSON" and include prior attempt history so Sensei can ask targeted questions about the specific confusion. |

**How to use escalation info:**

When creating a remediation lesson, the workshop context (`python -m librarian workshop context ... --type remediation --gap-id ...`) now includes a `remediation_history` field:
```json
{
    "attempt_number": 2,
    "prior_attempts": [{"score": 0.50, "status": "failed", "date": "..."}],
    "escalation": {
        "tier": "deeper_scaffolding",
        "label": "Deeper Scaffolding",
        "instructions": "Break the reasoning move into sub-steps..."
    }
}
```

**Attempt 1 rules:**
- Use entirely different examples than the original lesson
- Use a different analogy or mental model
- Same depth as original — just a different angle

**Attempt 2 rules:**
- Break the single reasoning move into 2-3 sub-steps
- Start with a concrete physical scenario the student can touch/see
- Only introduce abstraction AFTER the concrete case is understood
- Check `cognition_patterns` in student context for learning preferences
- More scaffolded practice problems with gradual scaffold removal

**Attempt 3+ rules:**
- Do NOT create a lesson immediately
- The protocol message should include: `SENSEI DIALOGUE RECOMMENDED BEFORE NEW LESSON`
- Sensei reads the prior attempt history, identifies the specific confusion
- After Sensei dialogue, Sculptor creates a hyper-targeted lesson based on Sensei's findings
- Lesson should address the exact misconception Sensei identified

---

## Sculptor's Process

```
1. RECEIVE CONTEXT VIA CLI
   python -m librarian workshop context <concept_id> --sub-topic <sub_topic_id>

   This provides:
   - Sub-topic metadata (title, order, reasoning_moves_targeted)
   - Assigned fragments for this sub-topic
   - Student profile (cognition patterns, teaching notes)
   - Prerequisites and what this unlocks
   - Mastery state (if remediation/review)

2. READ COMMISSION
   - Load rules from COMMISSION.md
   - Determine creation type (lesson/review/remediation)

3. DESIGN (following Design Philosophy above)
   - Plan phase content targeting reasoning_moves_targeted
   - Use assigned fragments (not all concept fragments)
   - Design visualizations + guided prompts
   - Design gates that test targeted reasoning moves
   - Include multiple contexts for transfer_and_scope
   - Include edge cases for critical_evaluation

4. BUILD
   - Get correct template: python -m librarian workshop template
   - Generate HTML following structure below
   - Embed content, visualizations, gates
   - Match gate types to reasoning moves being tested

5. VALIDATE (Inspector)
   python -m librarian inspector validate <file> <concept_id> --type lesson

   Inspector checks HARD RULES (block deployment):
   - All required phases present and in order
   - 3-5 gates with mixed types
   - Each gate has rubric metadata
   - Required scripts loaded (lesson.js, gates.js, sync.js)
   - Required body attributes (data-lesson-id, data-sub-topic-id)
   - Correct HTML structure

   Inspector checks SOFT RULES (warnings only):
   - Visualization elements present
   - Ambient background elements

6. DEPLOY VIA CLI
   python -m librarian workshop deploy <file> <concept_id> --sub-topic <sub_topic_id>

   NOTE: Deploy automatically calls Inspector. Deployment is BLOCKED if hard rules fail.

   This handles:
   - Inspector validation (gatekeeper)
   - Save to lessons/{concept_id}/{sub_topic_id}.html
   - Update manifest.json
   - Return success/failure status
```

---

## Lesson HTML Structure

### CRITICAL: Structure Validation

The CLI validates all lessons before deployment. If the structure is wrong, deployment will FAIL.

Common structural errors that will be caught:
- Using `lesson-container` instead of `lesson-content`
- Missing `phase-container` wrapper
- Missing `phase-content` inside phases
- Missing `phase-indicator` header
- Missing `lesson-nav` bottom navigation
- Missing ambient background elements

**Before deploying, validate:**
```bash
# Validate lesson structure (Inspector)
python -m librarian inspector validate lesson.html scaling_laws --type lesson

# View all validation rules
python -m librarian inspector rules

# Get the correct template structure
python -m librarian workshop template
```

### Design Decisions

| Aspect | Decision |
|--------|----------|
| **Layout** | Stepped/paginated - one phase at a time, 100% focus |
| **Navigation** | Next/Back buttons; gates block progress until submitted |
| **Gate interaction** | Mixed by type (see Gate Response Formats below) |
| **After gate submit** | Acknowledge ("Response recorded"), then Next unlocks |
| **Visualization** | Explore + guided prompts; challenges live in GATE phase |
| **Progress indicator** | Minimal - current phase name only, no "step X of Y" |
| **Math rendering** | KaTeX (fast, lightweight, sufficient for most mathematical content) |
| **Styling** | Dark, focused, minimal - shared CSS variables with Hub |
| **Lesson completion** | Summary + what's unlocked + "tell Claude you're done" |
| **Data saving** | localStorage + auto-sync to student.json via local server + Librarian |
| **Device** | Desktop only (no responsive complexity) |

---

### Page Structure (AUTHORITATIVE)

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{sub_topic_title} | Sensei</title>
    <link rel="stylesheet" href="../styles/base.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16/dist/katex.min.css">
</head>
<body data-lesson-id="{concept_id}" data-sub-topic-id="{sub_topic_id}">

    <!-- Ambient Background (matches Journey) -->
    <div class="grid-layer"></div>
    <div class="corner-glow"></div>
    <div class="corner-glow-2"></div>
    <div class="lesson-particle" style="left: 10%; animation-delay: 0s;"></div>
    <div class="lesson-particle" style="left: 30%; animation-delay: 5s;"></div>
    <div class="lesson-particle" style="left: 70%; animation-delay: 10s;"></div>
    <div class="lesson-particle" style="left: 90%; animation-delay: 15s;"></div>

    <!-- Current Phase Indicator -->
    <header class="phase-indicator">
        <a href="../../hub/worlds/journey/index.html" class="phase-back">← JOURNEY</a>
        <span class="phase-name">HOOK</span>
        <span class="phase-progress"></span>
    </header>

    <!-- Main Content Area -->
    <main class="lesson-content">

    <!-- Phase Container - Only one visible at a time -->
    <div class="phase-container">

        <!-- Each phase is a section, hidden/shown via JS -->
        <section class="phase" data-phase="hook">
            <!-- Phase content -->
        </section>

        <section class="phase" data-phase="mechanism">
            <!-- Phase content -->
        </section>

        <!-- Gates are phases too -->
        <section class="phase gate" data-phase="gate-1" data-gate-id="gate_{id}_01" data-gate-type="ARTICULATE">
            <!-- Gate content -->
        </section>

        <!-- ... more phases ... -->

        <section class="phase" data-phase="complete">
            <!-- Completion screen -->
        </section>

    </div><!-- /phase-container -->
    </main><!-- /lesson-content -->

    <!-- Navigation - fixed at bottom -->
    <nav class="lesson-nav">
        <button id="btn-back" disabled>Back</button>
        <button id="btn-next">Next</button>
    </nav>

    <!-- Scripts -->
    <script src="https://cdn.jsdelivr.net/npm/katex@0.16/dist/katex.min.js"></script>
    <script src="../scripts/lesson.js"></script>
    <script src="../scripts/gates.js"></script>
    <script src="../scripts/sync.js"></script>
</body>
</html>
```

**Note:** KaTeX math is automatically rendered by `lesson.js` - all `<span class="math">` elements are processed on page load.

---

### Phase Content Templates

#### HOOK Phase
```html
<section class="phase" data-phase="hook">
    <div class="phase-content">
        <h1>{concept_title}</h1>
        <!-- Physical scenario, no math -->
        <!-- Creates curiosity/tension -->
        <!-- 2-3 paragraphs max -->
    </div>
</section>
```

#### GROUND Phase (Optional)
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

**When to include:** Mathematical fundamentals not covered by prior lessons, notation the student hasn't seen, concepts that need more than a brief recall. **When to skip:** Brief recall suffices, or ground material would exceed 1/3 of lesson length.

#### MECHANISM Phase
```html
<section class="phase" data-phase="mechanism">
    <div class="phase-content">
        <h2>How It Works</h2>
        <!-- Physical-first explanation -->
        <!-- Uses student's cognition patterns -->
        <!-- Builds mental model step by step -->
    </div>
</section>
```

#### FORMALIZE Phase
```html
<section class="phase" data-phase="formalize">
    <div class="phase-content">
        <h2>The Mathematics</h2>
        <!-- Build equations piece by piece -->
        <!-- Each symbol grounded in physical meaning -->
        <!-- KaTeX renders math: <span class="math">x' = x \cos\theta - y \sin\theta</span> -->
    </div>
</section>
```

#### VISUALIZE Phase
```html
<section class="phase" data-phase="visualize">
    <div class="phase-content">
        <h2>See It</h2>

        <div class="visualization">
            <canvas id="viz-{concept_id}" width="600" height="400"></canvas>
            <div class="viz-controls">
                <!-- Sliders, buttons -->
            </div>
        </div>

        <!-- Guided prompts (not scored, builds intuition) -->
        <div class="guided-prompts">
            <div class="prompt" data-prompt="1">
                <p>Set θ to 90°. What happens to the x-coordinate?</p>
            </div>
        </div>
    </div>
</section>
```

#### GATE Phase
```html
<section class="phase gate" data-phase="gate-1" data-gate-id="gate_{id}_01" data-gate-type="ARTICULATE">
    <div class="phase-content">
        <h2>Check Your Understanding</h2>

        <div class="gate-prompt">
            <!-- The question -->
        </div>

        <div class="gate-response">
            <!-- Response format depends on gate type (see below) -->
        </div>

        <button class="gate-submit" onclick="submitGate('gate_{id}_01')">Submit</button>

        <div class="gate-acknowledge" hidden>
            <p>Response recorded.</p>
        </div>
    </div>

    <!-- Hidden metadata for Scientist -->
    <script type="application/json" class="gate-metadata">
    {
        "reasoning_move": "parametric_reasoning",
        "rubric": {
            "1.0": "Full understanding: [criteria]",
            "0.7": "Partial understanding: [criteria]",
            "0.4": "Surface understanding: [criteria]",
            "0.0": "No understanding: [criteria]"
        }
    }
    </script>
</section>
```

#### CONNECT Phase
```html
<section class="phase" data-phase="connect">
    <div class="phase-content">
        <h2>The Bigger Picture</h2>

        <div class="summary">
            <h3>What You Learned</h3>
            <ul>
                <!-- 2-3 key takeaways -->
            </ul>
        </div>

        <div class="connections">
            <div class="prereqs">
                <h3>This Built On</h3>
                <ul><!-- Links to prerequisites --></ul>
            </div>
            <div class="unlocks">
                <h3>This Unlocks</h3>
                <ul><!-- Links to dependent concepts --></ul>
            </div>
        </div>
    </div>
</section>
```

#### COMPLETE Phase (End Screen)

The COMPLETE phase shows a summary. The nav bar **Complete** button (which replaces "Next" on the final phase) copies the Scientist Protocol message to clipboard. The message is invisible to the student - they just click and paste to Claude.

```html
<section class="phase" data-phase="COMPLETE">
    <div class="phase-content completion-screen">
        <h1>Sub-Topic Complete</h1>

        <div class="summary-card">
            <h3>{Sub-topic Title}</h3>
            <p>Brief summary of what was learned.</p>
        </div>

        <p id="complete-feedback" style="text-align: center; margin-top: 30px; color: var(--text-muted);">
            Click <strong>Complete</strong> below to copy the protocol message.
        </p>
    </div>
</section>
```

**What happens when Complete is clicked (nav bar button):**
1. `completeLesson()` (gates.js) generates the protocol message
2. Message is copied to clipboard
3. Nav button shows "Copied!" and turns green
4. Feedback text updates to "Protocol copied. Paste to Claude."
5. Final sync is triggered

**Protocol Message Format** (auto-generated, not visible to student):
```
SCIENTIST PROTOCOL — LESSON COMPLETE

Concept: {lesson_id}
Sub-topic: {sub_topic_id}

STEP 1: GET RESPONSES
python -m librarian session responses {lesson_id}

STEP 2: REVIEW RUBRICS
Gates to score:

  {gate_id} ({gate_type})
    Reasoning Move: {reasoning_move}
    Rubric:
      1.0: {criteria}
      0.7: {criteria}
      ...

STEP 3: SCORE EACH GATE
For each gate response, apply the rubric (0.0-1.0).
Aggregate scores per reasoning move across gates.

STEP 4: PERSIST VIA CLI
python -m librarian scientist score-lesson {lesson_id} --reasoning-moves '{"reasoning_move": score, ...}'

This command automatically:
- Updates reasoning move scores
- Creates gaps if any score < 0.5
- Transitions state (AVAILABLE→LEARNING→OPERATIONAL)

STEP 5: CONFIRM
Run: python -m librarian status
Report the output showing updated state and any gaps.
```

This ensures Claude:
- Uses CLI for all persistence (never edits JSON directly)
- Gets rubrics inline in the message (no need to read lesson HTML)
- Has a single command that handles all updates atomically

---

### Gate Types and Reasoning Moves

**Gate TYPE is the cognitive operation demanded. All gates use free-text response (textarea).** Reasoning move is the SKILL tested. Design gates to exercise the targeted reasoning moves:

| Gate Type | Cognitive Operation | Best For Testing | Example |
|-----------|-------------------|-----------------|---------|
| ARTICULATE | Construct an explanation chain | parametric_reasoning, scale_reasoning | "Explain which variable dominates and why" |
| TRACE | Follow a reasoning path through a mechanism | parametric_reasoning, scale_reasoning | "Walk through why volume shrinks faster than area" |
| TRANSFER | Extend reasoning to unfamiliar territory | transfer_and_scope, constraint_analysis | "Apply this principle to a different robot scale" |
| BREAK_IT | Reason about failure modes and boundaries | critical_evaluation, constraint_analysis | "What assumption would make this design fail?" |

When designing a sub-topic lesson, check `reasoning_moves_targeted` and use the appropriate gate types.

---

### Gate Response Formats

All gate types use a single textarea for free-text response. Gate type describes the COGNITIVE OPERATION demanded, not the input format. Scenario/what-if context belongs in `gate-prompt`, not `gate-response`.

#### Universal Gate Response Template
```html
<div class="gate-response">
    <textarea id="response-{gate_id}" rows="8" placeholder="Explain your reasoning..."></textarea>
</div>
```

**Gate type context in prompts (not response area):**
- ARTICULATE: The prompt asks for explanation → student constructs explanation chain
- TRACE: The prompt describes a mechanism → student traces the reasoning path
- TRANSFER: The prompt presents a new scenario → student extends reasoning
- BREAK_IT: The prompt presents a what-if → student reasons about failure modes

**Legacy support:** Old lessons with step fields (`-step1`, `-step2`, etc.) still work — `gates.js` falls back to collecting step fields if no textarea is present. New lessons should use the universal textarea.

---

## Data Saving Architecture

### Flow

```
Student interacts with gate
         ↓
Submit button clicked
         ↓
gates.js saves to localStorage (immediate, resilient)
         ↓
sync.js sends to local server endpoint (background)
         ↓
Server calls Librarian.add_session() → writes to student.json
         ↓
On lesson complete: all data already persisted
         ↓
Student tells Claude → Scientist reads via Instruments → Librarian → student.json
```

### localStorage Structure

```javascript
// Key: gates_{lesson_id}
{
    "lesson_id": "scaling_laws",
    "started_at": "2026-01-30T14:00:00Z",
    "gates": [
        {
            "gate_id": "gate_sl_01",
            "type": "ARTICULATE",
            "response": "Scaling laws describe how physical quantities change with size...",
            "attempts": 1,
            "submitted_at": "2026-01-30T14:15:00Z"
        }
    ],
    "viz_interactions": [
        {
            "phase": "visualize",
            "prompt_completed": ["1", "2"],
            "interactions": 12
        }
    ]
}
```

### Sync Endpoint

```python
# Simple Python server (save_server.py)
from http.server import HTTPServer, SimpleHTTPRequestHandler
import json

class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path == '/api/save':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data)

            # Use Librarian to save session (single source of truth)
            from librarian import Librarian
            lib = Librarian()
            session_id = lib.add_session(data)

            self.send_response(200)
            self.end_headers()
            self.wfile.write(f'{{"status": "saved", "session_id": "{session_id}"}}'.encode())
            return

        super().do_POST()

HTTPServer(('localhost', 8080), Handler).serve_forever()
```

### Session Data Structure (stored in student.json)

The Librarian's `add_session()` stores data in this format:

```json
{
    "session_id": "session_20260130_143000",
    "lesson_id": "scaling_laws",
    "concepts": ["scaling_laws"],
    "timestamp": "2026-01-30T14:00:00Z",
    "completed_at": "2026-01-30T14:45:00Z",
    "gate_responses": [
        {
            "gate_id": "gate_sl_01",
            "gate_type": "ARTICULATE",
            "concept_id": "scaling_laws",
            "response": "Scaling laws describe how forces change with size...",
            "attempt": 1,
            "phase": "GATE"
        },
        {
            "gate_id": "gate_sl_02",
            "gate_type": "TRACE",
            "concept_id": "scaling_laws",
            "response": {
                "step1": "Start with the force equation F = ma",
                "step2": "Apply dimensional analysis: mass scales as L^3",
                "step3": "Surface area scales as L^2, so F_surface/F_gravity improves at small scale"
            },
            "attempt": 2,
            "phase": "GATE"
        }
    ],
    "navigation": {
        "back_count": 1,
        "revisits": ["MECHANISM"]
    }
}
```

---

## Visualization Generation

### Approach: Templated + Custom

The Sculptor uses visualization templates for common patterns, with custom code for concept-specific behavior.

### Common Templates

| Template | Use For |
|----------|---------|
| `point-transform` | Showing transformation of a point |
| `vector-field` | Showing direction/magnitude relationships |
| `slider-param` | Parameter exploration |
| `before-after` | Comparing states |
| `step-through` | Sequential process |

### Visualization Requirements

From COMMISSION.md:
- 2D Canvas only (no 3D)
- Max 5-7 visual elements
- Interactive controls (sliders, draggable points)
- Clear labels on all elements
- Reset button always present
- Dark theme compatible (light elements on dark background)

### Guided Prompts (in VISUALIZE phase)

Not scored. Purpose is directed attention:

```html
<div class="guided-prompts">
    <div class="prompt" data-prompt="1">
        <p>Set θ to 90°. What happens to the x-coordinate?</p>
        <button onclick="markPromptDone(1)">I noticed it</button>
    </div>
    <div class="prompt" data-prompt="2">
        <p>Now try θ = 180°. Where does the point end up?</p>
        <button onclick="markPromptDone(2)">I see it</button>
    </div>
</div>
```

Challenges that test understanding belong in the GATE phase, not here.

---

## Creation Type Templates

### Sub-Topic Lesson

Standard structure (5 gates — Prodigy Forging arc):
```
HOOK → MECHANISM → GATE-1(Confirm) → FORMALIZE → GATE-2(Apply) → VISUALIZE → GATE-3(Stress) → GATE-4(Forge) → GATE-5(Anvil) → CONNECT → COMPLETE
```

With GROUND phase:
```
HOOK → GROUND → MECHANISM → GATE-1 → FORMALIZE → GATE-2 → VISUALIZE → GATE-3 → GATE-4 → GATE-5 → CONNECT → COMPLETE
```

Compact lesson (3 gates — use only when scope is narrow):
```
HOOK → MECHANISM → GATE-1(Confirm) → FORMALIZE → GATE-2(Apply) → VISUALIZE → GATE-3(Stress) → CONNECT → COMPLETE
```

**Guidelines:**
- 5 gates by default, following the Prodigy Forging escalation arc (Confirm → Apply → Stress → Forge → Anvil)
- Use 3 gates only for narrow-scope sub-topics; use gates at positions 1, 2, 3 only
- Gates 4-5 MUST use a named design pattern (see Prodigy Forging section)
- Use fragments assigned to this sub-topic (from library.json)
- Include at least one visualization with guided prompts
- HOOK should connect to previous sub-topic if not first in sequence
- CONNECT should preview next sub-topic if not last in sequence

### Review Probe

Minimal structure:
```
REMINDER → GATE-1 → GATE-2 → COMPLETE
```

- Brief reminder (1 paragraph, no full re-teaching)
- 1-2 targeted gates (focus on weakest reasoning moves from original learning)
- No new content

### Remediation Lesson

Focused structure:
```
HOOK (addresses misconception) → MECHANISM (fills gap) → GATE → CONNECT (back to original) → COMPLETE
```

- HOOK directly addresses the specific gap/misconception
- MECHANISM focuses on what was missing
- Gate specifically tests the gap
- CONNECT links back to the concept that revealed the gap

---

## Styling System

### Design Tokens (CSS Variables)

Theme: **Void/Crimson/Gold** with Rajdhani font. Matches Hub/Journey aesthetic exactly.

```css
:root {
    /* Colors - Exact match to Hub/Journey */
    --bg-void: #08090c;
    --bg-secondary: #0e1014;
    --bg-tertiary: #14171c;
    --accent-red: #c41e3a;
    --accent-red-glow: rgba(196, 30, 58, 0.3);
    --accent-gold: #c4a35a;
    --accent-gold-glow: rgba(196, 163, 90, 0.3);
    --text-primary: #e2e0dc;
    --text-muted: #4a4844;
    --text-dim: #2a2824;
    --success: #4a8c5a;
    --success-glow: rgba(74, 140, 90, 0.3);
    --signal-blue: #3a7ca5;

    /* Typography */
    --font-body: 'Rajdhani', sans-serif;
    --font-mono: 'JetBrains Mono', 'Consolas', monospace;

    /* Spacing */
    --space-xs: 0.25rem;
    --space-sm: 0.5rem;
    --space-md: 1rem;
    --space-lg: 1.5rem;
    --space-xl: 2rem;
    --space-2xl: 3rem;

    /* Layout */
    --content-max-width: 800px;
    --nav-height: 60px;
}
```

### Visual Features (Match Journey)

- **Grid background** - Crimson lines (rgba 0.05) on void, 60px spacing
- **Corner glows** - Red top-left, gold bottom-right with pulse animation
- **Floating particles** - Red particles floating upward (subtle)
- **Phase borders** - Red left border with gold accent at top
- **Gate styling** - Gold left border (distinguishes from regular phases)
- **Buttons** - Red background with glow on hover
- **Typography** - Rajdhani, uppercase headers with letter-spacing

### Text Emphasis for Attention Mapping

Use semantic emphasis to guide the student's eye:

| Element | Color | Use For |
|---------|-------|---------|
| `<strong>` | Gold | Keywords, important terms the student should remember |
| `<em>` | Bright white | Subtle emphasis, contrast within a sentence |
| `.keyword` | Gold + subtle bg | Maximum emphasis for core concepts |
| `.concept` | Red | Concept names, cross-references |
| `.term` | Blue | Technical terms, inline formulas |

Example:
```html
<p>The <strong>unit circle</strong> is the foundation. Its <em>radius is always 1</em>,
which means <strong>cosine</strong> directly gives you the x-coordinate.</p>
```

### File Structure

```
lessons/
├── styles/
│   └── base.css              # Complete design system (variables, reset, all components)
├── scripts/
│   ├── lesson.js             # Navigation, phase management, KaTeX rendering
│   ├── gates.js              # Gate submission, response capture
│   └── sync.js               # localStorage + server sync (→ Librarian → student.json)
├── data/
│   └── manifest.json         # Available lessons registry
│
├── {concept_id}/             # One directory per concept
│   ├── {sub_topic_1}.html    # First sub-topic lesson
│   ├── {sub_topic_2}.html    # Second sub-topic lesson
│   └── ...
│
├── reviews/
│   └── {concept_id}_review_{n}.html
│
└── remediation/
    └── {concept_id}_remediation.html

save_server.py                # HTTP server for serving lessons and persisting data
# Note: Student progress + gate responses → librarian/records/student.json (single source of truth)
```

---

## Validation Checklist

Before deploying, the **Inspector** validates lessons automatically. Use `inspector validate` to check before attempting deploy:

### Critical HTML Structure (auto-validated)
- [ ] `<main class="lesson-content">` (NOT lesson-container)
- [ ] `<div class="phase-container">` wraps all phases
- [ ] Each `<section class="phase">` has `<div class="phase-content">` inside
- [ ] `<header class="phase-indicator">` present
- [ ] `<nav class="lesson-nav">` at bottom (OUTSIDE main.lesson-content)
- [ ] Ambient elements: `.grid-layer`, `.corner-glow`, `.corner-glow-2`

### Phase Structure
- [ ] All required phases present (varies by creation type)
- [ ] Phase order is correct
- [ ] Only one phase visible at a time (stepped layout)
- [ ] Navigation buttons present and functional

### Content
- [ ] HOOK has no math symbols
- [ ] FORMALIZE has KaTeX-wrapped equations
- [ ] Each gate has metadata (reasoning_move, rubric)
- [ ] CONNECT has prerequisite and dependent links
- [ ] COMPLETE has summary + protocol-section with copy button

### Gates
- [ ] 3-5 gates for full lesson (1-2 for review)
- [ ] Mixed gate types
- [ ] Response format matches gate type
- [ ] Submit button triggers correct function
- [ ] Acknowledge message appears after submission

### Knowledge Assumptions
- [ ] No orphan concepts: every symbol/term introduced before use or covered by completed prerequisite
- [ ] Math built from zero: no equation appears fully-formed without piece-by-piece construction
- [ ] Prerequisite recall present where lesson depends on prior knowledge
- [ ] GROUND phase included if non-trivial prerequisites need establishing
- [ ] Passes the "never seen math" test: a reader with no formal background can follow every step

### Visualization
- [ ] Canvas element present
- [ ] Max 5-7 visual elements
- [ ] Controls are labeled
- [ ] Reset button exists
- [ ] Guided prompts present (not challenges)
- [ ] Dark theme compatible

### Technical
- [ ] Valid HTML
- [ ] All IDs unique
- [ ] KaTeX CSS/JS linked
- [ ] lesson.js, gates.js, sync.js linked
- [ ] data-lesson-id set on body
- [ ] Gate metadata is valid JSON

### Data
- [ ] localStorage key matches lesson ID
- [ ] Sync endpoint path is correct

---

## Files the Sculptor Reads

| File | Purpose |
|------|---------|
| `COMMISSION.md` | Static rules for phases, gates, visualizations |
| `librarian/core/library.json` | Concept content (fragments, edges) |
| `librarian/records/student.json` | Student profile, cognition, mastery, sessions, gaps |

## Files the Sculptor Writes

| File | Purpose |
|------|---------|
| `lessons/{concept_id}/{sub_topic_id}.html` | Sub-topic lesson |
| `lessons/reviews/{concept_id}_review_{n}.html` | Review probe |
| `lessons/remediation/{concept_id}_remediation.html` | Remediation lesson |
| `lessons/data/manifest.json` | Update with new entry |

---

## Mastery Exam Creation

When all sub-topics for a concept are COMPLETE and all gaps resolved, the Sculptor creates a **Mastery Exam** — the final gate to OPERATIONAL.

### Exam Properties

- **Type:** `exam` (set `data-lesson-type="exam"` on body)
- **Phases:** GATE + CONNECT only. No HOOK, MECHANISM, FORMALIZE, VISUALIZE.
- **Gates:** 3-5 gates. Each tests a different reasoning move.
- **Coverage:** Must test every reasoning move the concept covers (minimum 3 distinct).
- **No teaching:** Pure assessment. The student should already know this material.
- **CONNECT phase:** Summarizes what was tested (not teaches). Brief.

### Exam Gate Design

Each gate must:
1. Test exactly one reasoning move (set `data-reasoning-move` attribute)
2. Use one of the 4 gate types: ARTICULATE, TRANSFER, BREAK_IT, TRACE
3. Present a novel scenario (not recycled from lessons)
4. Be unambiguous — the student either demonstrates the move or doesn't

### Exam Naming Convention

- File: `{concept}_mastery_exam.html`
- Lesson ID: `{concept}`
- Sub-topic ID: `mastery_exam`

### Exam Validation

Inspector validates exam type with:
- Required phases: GATE + CONNECT
- Gate count: 3-5
- Auto-detected from `data-lesson-type="exam"`

---

## Version

5.1.0 - Compressed reasoning moves (Feb 15, 2026)
  - 12 reasoning moves compressed to 5: parametric_reasoning, scale_reasoning, constraint_analysis, critical_evaluation, transfer_and_scope
  - Gate-type-to-move mappings updated for 5-move taxonomy
  - Remediation strategies updated for new moves
  - Sub-topic progression pattern updated

5.0.0 - Reasoning-first paradigm shift (Feb 14, 2026)
  - Teaching phases redesigned: MECHANISM becomes guided discovery, FORMALIZE becomes confirmation
  - Inline reasoning prompts (.reasoning-prompt) create thinking pauses in MECHANISM
  - Gate design patterns updated: Rapid Barrage → Reasoning Cascade, Reverse Trace → Reverse Reasoning
  - Escalation arc renamed: Confirm/Apply/Stress/Forge/Anvil → Reason/Verify/Transfer/Challenge/Synthesize
  - All gates use universal textarea (no more format-specific templates)
  - Rubric intensity scaling uses reasoning chain anchors, not computation accuracy
  - Computation Clarity Rule: correct reasoning + arithmetic errors = 0.7 floor
  - Hard rule updated: "reasoning about novel contexts" replaces "computation, application, or defense"

4.0.0 - Reasoning move scoring engine (Feb 13, 2026)
  - 5 compressed reasoning moves replace 6 dimensions as scoring axis
  - Gate metadata uses `reasoning_move` instead of `dimensions_tested`
  - Sub-topics target `reasoning_moves_targeted`
  - Legacy dimension support preserved for existing lessons

3.0.0 - CLI-based execution (Feb 3, 2026)
  - All Python method calls replaced with CLI commands
  - Workshop operations via `python -m librarian workshop`
  - Validation and deployment via CLI

2.0.0 - Sub-topic architecture + SOLVE/BUILD preparation philosophy
1.0.0 - Initial Sculptor Specification (design decisions made with user input)
