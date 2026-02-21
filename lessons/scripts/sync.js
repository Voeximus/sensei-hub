/**
 * SENSEI Sync Module
 * Handles background synchronization of gate data to server
 * localStorage is primary (resilient), server sync is best-effort
 */

const SyncConfig = {
    endpoint: '/api/save',
    debounceMs: 2000,
    retryAttempts: 3,
    retryDelayMs: 5000
};

let syncTimeout = null;
let syncInProgress = false;
let pendingSync = false;

/**
 * Trigger a debounced sync to server
 * Called after each gate submission
 */
function syncToServer() {
    // Clear any existing timeout
    if (syncTimeout) {
        clearTimeout(syncTimeout);
    }

    // Set new debounced sync
    syncTimeout = setTimeout(async () => {
        await performSync();
    }, SyncConfig.debounceMs);
}

/**
 * Perform the actual sync operation
 * @param {number} attempt - Current attempt number (for retries)
 */
async function performSync(attempt = 1) {
    // Prevent concurrent syncs
    if (syncInProgress) {
        pendingSync = true;
        return;
    }

    syncInProgress = true;

    try {
        const payload = getSyncPayload();

        // Don't sync if no gates submitted
        if (!payload || !payload.gates || payload.gates.length === 0) {
            console.log('Sync skipped: no gate data');
            syncInProgress = false;
            return;
        }

        const response = await fetch(SyncConfig.endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            throw new Error(`Server returned ${response.status}`);
        }

        const result = await response.json();
        handleSyncSuccess(result);

    } catch (error) {
        handleSyncError(error, attempt);
    } finally {
        syncInProgress = false;

        // If another sync was requested during this one, run it
        if (pendingSync) {
            pendingSync = false;
            syncToServer();
        }
    }
}

/**
 * Build sync payload from gate data
 * @returns {object} Payload for server
 */
function getSyncPayload() {
    // Get gate data from gates.js
    if (typeof getGateData === 'function') {
        const gateData = getGateData();

        // Add sub_topic_id if present
        const subTopicId = document.body.dataset.subTopicId;
        if (subTopicId) {
            gateData.sub_topic_id = subTopicId;
        }

        // Add lesson state if available
        if (typeof getLessonState === 'function') {
            const lessonState = getLessonState();
            gateData.navigation = {
                current_phase: lessonState.currentPhase,
                total_phases: lessonState.totalPhases
            };
        }

        // Add completed_at only if lesson has been marked complete
        if (typeof LessonState !== 'undefined' && LessonState.completed) {
            gateData.completed_at = LessonState.completedAt || new Date().toISOString();
        }

        return gateData;
    }

    return null;
}

/**
 * Handle successful sync
 * @param {object} result - Server response
 */
function handleSyncSuccess(result) {
    console.log('Sync successful:', result.session_id || 'OK');

    // Could update UI to show sync status
    updateSyncIndicator('synced');

    // Mark data as synced in localStorage
    markAsSynced();
}

/**
 * Handle sync error with retry logic
 * @param {Error} error - The error that occurred
 * @param {number} attempt - Current attempt number
 */
function handleSyncError(error, attempt) {
    console.warn(`Sync failed (attempt ${attempt}):`, error.message);

    // Update UI
    updateSyncIndicator('error');

    // Retry if under max attempts
    if (attempt < SyncConfig.retryAttempts) {
        console.log(`Retrying in ${SyncConfig.retryDelayMs}ms...`);
        setTimeout(() => {
            performSync(attempt + 1);
        }, SyncConfig.retryDelayMs);
    } else {
        console.warn('Sync failed after max retries. Data safe in localStorage.');
        // Data is still in localStorage, so nothing is lost
    }
}

/**
 * Update sync status indicator in UI (if present)
 * @param {string} status - 'syncing', 'synced', or 'error'
 */
function updateSyncIndicator(status) {
    const indicator = document.querySelector('.sync-indicator');
    if (!indicator) return;

    indicator.className = `sync-indicator ${status}`;

    switch (status) {
        case 'syncing':
            indicator.textContent = 'Syncing...';
            break;
        case 'synced':
            indicator.textContent = 'Saved';
            break;
        case 'error':
            indicator.textContent = 'Offline (data safe)';
            break;
    }
}

/**
 * Mark current data as synced in localStorage
 */
function markAsSynced() {
    const storageKey = getSyncStorageKey();
    const stored = localStorage.getItem(storageKey);

    if (stored) {
        try {
            const data = JSON.parse(stored);
            data.last_synced = new Date().toISOString();
            localStorage.setItem(storageKey, JSON.stringify(data));
        } catch (e) {
            // Ignore
        }
    }
}

/**
 * Get localStorage key matching gates.js convention (scoped to sub-topic)
 */
function getSyncStorageKey() {
    const lessonId = document.body.dataset.lessonId;
    const subTopicId = document.body.dataset.subTopicId;
    if (subTopicId) {
        return `gates_${lessonId}_${subTopicId}`;
    }
    return `gates_${lessonId}`;
}

/**
 * Check if there's data that needs syncing
 * Called on page load — always syncs if gates exist (idempotent upsert)
 * This ensures data survives server restarts and multi-day sessions
 */
function checkPendingSync() {
    const storageKey = getSyncStorageKey();
    const stored = localStorage.getItem(storageKey);

    if (stored) {
        try {
            const data = JSON.parse(stored);

            // Always sync if gates exist — the server upsert is idempotent
            if (data.gates && data.gates.length > 0) {
                console.log('Found gate data, syncing to server...');
                syncToServer();
            }
        } catch (e) {
            // Ignore
        }
    }
}

/**
 * Mark lesson as complete and trigger final sync
 * Called when user reaches the last phase and clicks Complete
 */
function markLessonComplete() {
    console.log('Lesson marked complete');

    // Set completion flag on LessonState so getSyncPayload includes completed_at
    if (typeof LessonState !== 'undefined') {
        LessonState.completed = true;
        LessonState.completedAt = new Date().toISOString();
    }

    // Clear debounce and sync immediately
    if (syncTimeout) {
        clearTimeout(syncTimeout);
    }

    // Force immediate sync
    performSync();
}

/**
 * Force an immediate sync (bypasses debounce)
 */
function forceSync() {
    if (syncTimeout) {
        clearTimeout(syncTimeout);
    }
    performSync();
}

// Check for pending syncs on page load
document.addEventListener('DOMContentLoaded', () => {
    // Small delay to let other modules initialize
    setTimeout(checkPendingSync, 500);
});

// Sync before page unload
window.addEventListener('beforeunload', () => {
    // Try to sync, but don't block
    if (syncTimeout) {
        clearTimeout(syncTimeout);
    }
    // Use sendBeacon for reliable unload sync
    const payload = getSyncPayload();
    if (payload && payload.gates && payload.gates.length > 0) {
        navigator.sendBeacon(SyncConfig.endpoint, new Blob([JSON.stringify(payload)], {type: 'application/json'}));
    }
});

// Export for other modules
if (typeof window !== 'undefined') {
    window.syncToServer = syncToServer;
    window.forceSync = forceSync;
    window.markLessonComplete = markLessonComplete;
}
