/**
 * SENSEI Gate Handler
 * Manages gate submission, response capture, and localStorage persistence
 */

// Gap resolution threshold — loaded from config API, fallback to 0.90
let gapResolutionThreshold = 0.90;

const GateState = {
    sessionId: null,
    lessonId: null,
    subTopicId: null,
    startedAt: null,
    gates: [],
    reasoning_responses: []
};

/**
 * Get localStorage key scoped to lesson + sub-topic
 * Each sub-topic gets its own isolated storage — no cross-contamination
 */
function getStorageKey() {
    const lessonId = GateState.lessonId || document.body.dataset.lessonId;
    const subTopicId = GateState.subTopicId || document.body.dataset.subTopicId;
    if (subTopicId) {
        return `gates_${lessonId}_${subTopicId}`;
    }
    return `gates_${lessonId}`;
}

/**
 * Initialize gates system
 */
function initGates() {
    // Get lesson ID from body
    GateState.lessonId = document.body.dataset.lessonId;
    GateState.subTopicId = document.body.dataset.subTopicId || null;

    if (!GateState.lessonId) {
        console.error('No lesson ID found');
        return;
    }

    // Load existing data from localStorage (scoped to sub-topic)
    loadFromLocalStorage();

    // If no session ID, generate one (new session)
    if (!GateState.sessionId) {
        GateState.sessionId = generateSessionId();
    }

    // If no start time, set it now
    if (!GateState.startedAt) {
        GateState.startedAt = new Date().toISOString();
    }

    // Always save to ensure session_id is persisted
    saveToLocalStorage();

    // Attach submit handlers to all gate submit buttons
    document.querySelectorAll('.gate-submit').forEach(btn => {
        btn.addEventListener('click', function() {
            // Find the phase section with data-gate-id (not the inner .gate div)
            const gateSection = this.closest('[data-gate-id]');
            if (gateSection) {
                const gateId = gateSection.dataset.gateId;
                submitGate(gateId);
            } else {
                console.error('Could not find gate section with data-gate-id');
            }
        });
    });

    // Load gap resolution threshold from config
    fetch('/api/config')
        .then(r => r.json())
        .then(cfg => {
            if (cfg.gap_resolution_threshold) {
                gapResolutionThreshold = cfg.gap_resolution_threshold;
            }
        })
        .catch(() => { /* keep default */ });

    console.log('Gates initialized for lesson:', GateState.lessonId);
}

/**
 * Generate a unique session ID
 */
function generateSessionId() {
    const now = new Date();
    const datePart = now.toISOString().slice(0, 10).replace(/-/g, '');
    const timePart = now.toTimeString().slice(0, 8).replace(/:/g, '');
    const random = Math.random().toString(36).substring(2, 6);
    return `session_${datePart}_${timePart}_${random}`;
}

/**
 * Load gate data from localStorage
 */
function loadFromLocalStorage() {
    const storageKey = getStorageKey();
    const stored = localStorage.getItem(storageKey);

    if (stored) {
        try {
            const data = JSON.parse(stored);
            GateState.sessionId = data.session_id || null;
            GateState.startedAt = data.started_at || null;
            GateState.gates = data.gates || [];
            GateState.reasoning_responses = data.reasoning_responses || [];
        } catch (e) {
            console.warn('Could not parse stored gate data:', e);
            GateState.gates = [];
        }
    }
}

/**
 * Save gate data to localStorage
 */
function saveToLocalStorage() {
    const storageKey = getStorageKey();
    const data = {
        session_id: GateState.sessionId,
        lesson_id: GateState.lessonId,
        started_at: GateState.startedAt,
        gates: GateState.gates,
        reasoning_responses: GateState.reasoning_responses || []
    };

    try {
        localStorage.setItem(storageKey, JSON.stringify(data));
    } catch (e) {
        console.error('Could not save to localStorage:', e);
    }
}

/**
 * Submit a gate response
 * @param {string} gateId - ID of gate being submitted
 */
function submitGate(gateId) {
    const gateSection = document.querySelector(`[data-gate-id="${gateId}"]`);
    if (!gateSection) {
        console.error('Gate not found:', gateId);
        return;
    }

    const gateType = gateSection.dataset.gateType || 'ARTICULATE';

    // Collect the response based on gate type
    const response = collectResponse(gateId, gateType);

    // Validate response is not empty
    if (!response || (typeof response === 'string' && response.trim() === '')) {
        console.warn('Empty response for gate:', gateId);
        // Could show user feedback here
        return;
    }

    // Find existing gate entry or create new one
    let gateEntry = GateState.gates.find(g => g.gate_id === gateId);

    if (gateEntry) {
        // Update existing entry (re-submission)
        gateEntry.response = response;
        gateEntry.attempts += 1;
        gateEntry.submitted_at = new Date().toISOString();
    } else {
        // Create new entry
        gateEntry = {
            gate_id: gateId,
            type: gateType,
            response: response,
            attempts: 1,
            submitted_at: new Date().toISOString()
        };
        GateState.gates.push(gateEntry);
    }

    // Save immediately to localStorage
    saveToLocalStorage();

    // Show acknowledgement message
    showAcknowledge(gateSection);

    // Mark gate as complete in lesson navigation
    if (typeof markGateComplete === 'function') {
        markGateComplete(gateId);
    }

    // Trigger server sync
    if (typeof syncToServer === 'function') {
        syncToServer();
    }

    console.log('Gate submitted:', gateId, 'Attempts:', gateEntry.attempts);
}

/**
 * Collect response based on gate type
 * @param {string} gateId - Gate ID
 * @param {string} gateType - Type of gate (ARTICULATE, TRANSFER, BREAK_IT, TRACE)
 * @returns {string|object} Response data
 */
function collectResponse(gateId, gateType) {
    const gateSection = document.querySelector(`[data-gate-id="${gateId}"]`);
    if (!gateSection) return null;

    // First, try type-specific collection
    let response = collectByType(gateSection, gateType);
    if (response) return response;

    // Fallback: collect ALL inputs that start with the gate ID
    response = collectAllInputs(gateSection, gateId);
    if (response) return response;

    // Final fallback: textarea
    const textarea = gateSection.querySelector('textarea');
    return textarea ? textarea.value.trim() : null;
}

/**
 * Collect response by gate type (type-specific patterns)
 */
function collectByType(gateSection, gateType) {
    switch (gateType.toUpperCase()) {
        case 'ARTICULATE':
        case 'TRANSFER':
        case 'BREAK_IT': {
            // Single textarea response
            const textarea = gateSection.querySelector('textarea');
            if (textarea && textarea.value.trim()) {
                return textarea.value.trim();
            }
            return null;
        }

        case 'TRACE': {
            // Prefer textarea (reasoning-first: free-text over step fields)
            const textarea = gateSection.querySelector('textarea');
            if (textarea && textarea.value.trim()) {
                return textarea.value.trim();
            }
            // Fallback: legacy step fields (old lessons still work)
            const steps = {};
            const stepInputs = gateSection.querySelectorAll('[id*="-step"]');

            stepInputs.forEach(input => {
                const match = input.id.match(/-step(\d+)$/);
                if (match) {
                    steps[`step${match[1]}`] = input.value.trim();
                }
            });

            if (Object.keys(steps).length > 0) {
                return steps;
            }
            return null;
        }

        default:
            return null;
    }
}

/**
 * Collect ALL inputs matching the gate ID prefix (general fallback)
 * Handles any input naming pattern: -q1, -field1, -answer, etc.
 */
function collectAllInputs(gateSection, gateId) {
    const inputs = gateSection.querySelectorAll(`input[id^="${gateId}-"], textarea[id^="${gateId}-"]`);

    if (inputs.length === 0) return null;

    const response = {};
    let hasValue = false;

    inputs.forEach(input => {
        // Extract suffix from ID (e.g., "gate_xyz-q1" -> "q1")
        const suffix = input.id.replace(`${gateId}-`, '');
        const value = input.value.trim();
        response[suffix] = value;
        if (value) hasValue = true;
    });

    // Only return if at least one field has a value
    return hasValue ? response : null;
}

/**
 * Show acknowledgement message after submission
 * @param {HTMLElement} gateSection - Gate section element
 */
function showAcknowledge(gateSection) {
    const ackEl = gateSection.querySelector('.gate-acknowledge');
    if (ackEl) {
        ackEl.hidden = false;
    }

    // Disable submit button to prevent double-submission
    const submitBtn = gateSection.querySelector('.gate-submit');
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = 'Submitted';
    }

    // Disable input fields
    gateSection.querySelectorAll('textarea, input[type="text"]').forEach(el => {
        el.disabled = true;
    });
}

/**
 * Get all gate data (for sync)
 * @returns {object} Complete gate data object
 */
function getGateData() {
    return {
        session_id: GateState.sessionId,
        lesson_id: GateState.lessonId,
        started_at: GateState.startedAt,
        gates: GateState.gates,
        reasoning_responses: GateState.reasoning_responses || []
    };
}

/**
 * Get specific gate response
 * @param {string} gateId - Gate ID
 * @returns {object|null} Gate entry or null
 */
function getGateResponse(gateId) {
    return GateState.gates.find(g => g.gate_id === gateId) || null;
}

/**
 * Check if a gate has been submitted
 * @param {string} gateId - Gate ID
 * @returns {boolean} True if gate has a response
 */
function isGateSubmitted(gateId) {
    const gate = GateState.gates.find(g => g.gate_id === gateId);
    return gate && gate.response;
}

/**
 * Clear all gate data for current lesson (use with caution)
 */
function clearGateData() {
    const storageKey = getStorageKey();
    localStorage.removeItem(storageKey);
    GateState.gates = [];
    GateState.startedAt = null;
    console.log('Gate data cleared for:', GateState.lessonId);
}

// ========================================
// SYMBOL PALETTE
// ========================================

const SYMBOLS = [
    // Greek
    { char: 'θ', title: 'theta' },
    { char: 'π', title: 'pi' },
    { char: 'α', title: 'alpha' },
    { char: 'β', title: 'beta' },
    { char: 'Δ', title: 'delta' },
    // Math
    { char: '×', title: 'multiply' },
    { char: '÷', title: 'divide' },
    { char: '±', title: 'plus-minus' },
    { char: '√', title: 'sqrt' },
    { char: '°', title: 'degrees' },
    // Powers
    { char: '²', title: 'squared' },
    { char: '³', title: 'cubed' },
    { char: '⁻¹', title: 'inverse' },
    // Relations
    { char: '≤', title: 'less-equal' },
    { char: '≥', title: 'greater-equal' },
    { char: '≠', title: 'not-equal' },
    { char: '≈', title: 'approx' }
];

/**
 * Create symbol palette for a textarea
 */
function createSymbolPalette(textarea) {
    const palette = document.createElement('div');
    palette.className = 'symbol-palette';

    SYMBOLS.forEach(sym => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'symbol-btn';
        btn.textContent = sym.char;
        btn.title = sym.title;
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            insertSymbol(textarea, sym.char);
        });
        palette.appendChild(btn);
    });

    // Insert before textarea
    textarea.parentNode.insertBefore(palette, textarea);
}

/**
 * Insert symbol at cursor position
 */
function insertSymbol(textarea, symbol) {
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const text = textarea.value;

    textarea.value = text.substring(0, start) + symbol + text.substring(end);

    // Move cursor after symbol
    const newPos = start + symbol.length;
    textarea.setSelectionRange(newPos, newPos);
    textarea.focus();
}

/**
 * Initialize symbol palettes for all gate textareas
 */
function initSymbolPalettes() {
    document.querySelectorAll('[data-gate-id] textarea').forEach(textarea => {
        if (!textarea.previousElementSibling?.classList.contains('symbol-palette')) {
            createSymbolPalette(textarea);
        }
    });
}

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    initGates();
    initSymbolPalettes();
});

/**
 * Generate the Scientist Protocol message for lesson completion
 * This message triggers Claude to execute the full analysis and persist workflow
 * Uses CLI commands for all persistence operations
 * Handles: regular lessons, remediation lessons, and review lessons
 * @returns {string} Formatted protocol message
 */
function generateProtocolMessage() {
    const lessonId = GateState.lessonId;
    const subTopicId = document.body.dataset.subTopicId || lessonId;
    const lessonType = document.body.dataset.lessonType || 'lesson';
    const gapId = document.body.dataset.gapId || null;
    const targetDimension = document.body.dataset.targetDimension || null;

    // Get list of gates and their metadata from the page
    const gateElements = document.querySelectorAll('[data-gate-id]');
    const gates = [];
    const dimensions = [];

    const reasoningMoves = [];

    gateElements.forEach(gate => {
        const gateId = gate.dataset.gateId;
        const gateType = gate.dataset.gateType;
        const metadata = gate.querySelector('.gate-metadata');

        if (metadata) {
            try {
                const meta = JSON.parse(metadata.textContent);
                const reasoningMove = meta.reasoning_move || null;
                const dims = meta.dimensions_tested || [];
                gates.push({
                    id: gateId,
                    type: gateType,
                    reasoning_move: reasoningMove,
                    dimensions: dims,
                    rubric: meta.rubric || {}
                });
                if (reasoningMove) {
                    reasoningMoves.push(reasoningMove);
                }
                if (dims.length > 0) {
                    dimensions.push(...dims);
                }
            } catch (e) {
                gates.push({ id: gateId, type: gateType, reasoning_move: null, dimensions: [], rubric: {} });
            }
        }
    });

    // Remove duplicates
    const uniqueDimensions = [...new Set(dimensions)];
    const uniqueReasoningMoves = [...new Set(reasoningMoves)];
    const usesReasoningMoves = uniqueReasoningMoves.length > 0;

    // Build gate info for message
    const gateInfo = gates.map(g => {
        const rubricLines = Object.entries(g.rubric)
            .map(([score, criteria]) => `      ${score}: ${criteria}`)
            .join('\n');
        const targetLine = g.reasoning_move
            ? `    Reasoning Move: ${g.reasoning_move}`
            : `    Dimensions: ${g.dimensions.join(', ')}`;
        return `  ${g.id} (${g.type})\n${targetLine}\n    Rubric:\n${rubricLines}`;
    }).join('\n\n');

    // Generate type-specific protocol
    const targetReasoningMove = document.body.dataset.targetReasoningMove || null;

    if (lessonType === 'remediation') {
        return generateRemediationProtocol(lessonId, subTopicId, gapId, targetDimension, targetReasoningMove, gateInfo);
    } else if (lessonType === 'review') {
        return generateReviewProtocol(lessonId, subTopicId, gateInfo, usesReasoningMoves);
    } else {
        return generateLessonProtocol(lessonId, subTopicId, uniqueDimensions, uniqueReasoningMoves, usesReasoningMoves, gateInfo);
    }
}

/**
 * Generate protocol for regular lesson completion
 */
function generateLessonProtocol(lessonId, subTopicId, dimensions, reasoningMoves, usesReasoningMoves, gateInfo) {
    let scoreTemplate, scoreFlag, scoringInstructions;

    if (usesReasoningMoves) {
        scoreTemplate = reasoningMoves.map(m => `"${m}": ___`).join(', ');
        scoreFlag = `--reasoning-moves '{${scoreTemplate}}'`;
        scoringInstructions = `For each gate response, apply the rubric (0.0-1.0).
Score the reasoning move tested by each gate.`;
    } else {
        scoreTemplate = dimensions.map(d => `"${d}": ___`).join(', ');
        scoreFlag = `--dimensions '{${scoreTemplate}}'`;
        scoringInstructions = `For each gate response, apply the rubric (0.0-1.0).
Average scores per dimension across gates.`;
    }

    return `SCIENTIST PROTOCOL — LESSON COMPLETE

Concept: ${lessonId}
Sub-topic: ${subTopicId}

STEP 1: GET RESPONSES
python -m librarian session responses ${lessonId}

STEP 2: REVIEW RUBRICS
Gates to score:

${gateInfo}

STEP 3: SCORE EACH GATE
${scoringInstructions}

STEP 4: PERSIST VIA CLI
python -m librarian scientist score-lesson ${lessonId} --sub-topic ${subTopicId} ${scoreFlag}

This command automatically:
- Stores scores for sub-topic ${subTopicId}
- Aggregates to concept level
- Creates gaps if any score < 0.5
- Transitions to TESTING when all sub-topics complete. OPERATIONAL requires Mastery Exam.

STEP 5: CONFIRM
Run: python -m librarian status
Report the output showing updated state and any gaps.`;
}

/**
 * Generate protocol for remediation lesson completion
 */
function generateRemediationProtocol(lessonId, subTopicId, gapId, targetDimension, targetReasoningMove, gateInfo) {
    const target = targetReasoningMove || targetDimension;
    const targetType = targetReasoningMove ? 'Reasoning Move' : 'Dimension';

    return `SCIENTIST PROTOCOL — REMEDIATION COMPLETE

Concept: ${lessonId}
Sub-topic: ${subTopicId}
Gap ID: ${gapId}
Target ${targetType}: ${target}

STEP 1: GET RESPONSES
python -m librarian session responses ${lessonId}

STEP 2: REVIEW RUBRIC
Gate to score (tests ${target} only):

${gateInfo}

STEP 3: SCORE THE TARGET
Apply rubric to student response. Score 0.0-1.0.
This remediation specifically addresses the ${target} gap.

STEP 4: PERSIST VIA CLI
If score >= ${gapResolutionThreshold} (gap resolved):
python -m librarian scientist score-remediation ${gapId} --score ___

If score < ${gapResolutionThreshold} (gap persists):
python -m librarian gap fail ${gapId} --score ___

STEP 5: CONFIRM
Run: python -m librarian status
Report whether gap was resolved or persists.`;
}

/**
 * Generate protocol for review lesson completion
 */
function generateReviewProtocol(lessonId, subTopicId, gateInfo, usesReasoningMoves) {
    const scoreLabel = usesReasoningMoves ? 'reasoning moves' : 'dimensions';

    return `SCIENTIST PROTOCOL — REVIEW COMPLETE

Concept: ${lessonId}
Sub-topic: ${subTopicId}

STEP 1: GET RESPONSES
python -m librarian session responses ${lessonId}

STEP 2: REVIEW RUBRICS
Gates to score:

${gateInfo}

STEP 3: ASSESS RETENTION
Apply rubrics to responses. Determine overall result:
- SUCCESS: All ${scoreLabel} still >= 0.95
- PARTIAL: Some ${scoreLabel} 0.60-0.94
- FAIL: Any ${scoreLabel} < 0.60

STEP 4: PERSIST VIA CLI
python -m librarian review record ${lessonId} <success|partial|fail>

This command automatically:
- Adjusts retention interval
- Updates ease factor
- Transitions state if failed (OPERATIONAL→UNSTABLE)

STEP 5: CONFIRM
Run: python -m librarian status
Report the updated retention schedule.`;
}

/**
 * Complete lesson - copies protocol message to clipboard
 * Called when student clicks "Complete" in nav bar
 */
async function completeLesson() {
    const message = generateProtocolMessage();
    const navBtn = document.getElementById('btn-next');
    const feedback = document.getElementById('complete-feedback');

    try {
        await navigator.clipboard.writeText(message);

        // Update nav button
        if (navBtn) {
            navBtn.textContent = 'Copied!';
            navBtn.classList.add('copied');
            navBtn.disabled = true;
        }

        // Show feedback
        if (feedback) {
            feedback.innerHTML = 'Protocol copied. <strong>Paste to Claude.</strong>';
            feedback.style.color = 'var(--success)';
        }

        // Trigger final sync
        if (typeof markLessonComplete === 'function') {
            markLessonComplete();
        }

        console.log('Lesson complete - protocol message copied');
        return true;
    } catch (err) {
        console.error('Failed to copy:', err);

        // Fallback feedback
        if (feedback) {
            feedback.textContent = 'Copy failed. Try again or manually copy from console.';
            feedback.style.color = 'var(--accent-red)';
        }
        console.log('Protocol message:\n' + message);
        return false;
    }
}

// Export for other modules
if (typeof window !== 'undefined') {
    window.GateState = GateState;
    window.getGateData = getGateData;
    window.getGateResponse = getGateResponse;
    window.isGateSubmitted = isGateSubmitted;
    window.submitGate = submitGate;
    window.generateProtocolMessage = generateProtocolMessage;
    window.completeLesson = completeLesson;
}
