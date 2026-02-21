/**
 * SENSEI Hub Data Sync
 * Polls for data updates and notifies registered listeners
 */

const HubSync = (function() {
    // Configuration
    const POLL_INTERVAL = 3000; // 3 seconds
    const API_BASE = '/api';

    // State
    let listeners = [];
    let lastDataHash = null;
    let pollTimer = null;
    let isPolling = false;

    // Cache of fetched data
    let cache = {
        student: null,
        library: null,
        manifest: null
    };

    /**
     * Simple hash of object for change detection
     */
    function hashData(data) {
        return JSON.stringify(data);
    }

    /**
     * Fetch all data sources
     */
    async function fetchAllData() {
        try {
            const [studentRes, libraryRes, manifestRes] = await Promise.all([
                fetch(`${API_BASE}/student`),
                fetch(`${API_BASE}/library`),
                fetch('/lessons/data/manifest.json')
            ]);

            if (!studentRes.ok || !libraryRes.ok) {
                console.warn('[HubSync] API error:', !studentRes.ok ? `student ${studentRes.status}` : `library ${libraryRes.status}`);
                return null;
            }

            const student = await studentRes.json();
            const library = await libraryRes.json();

            let manifest = { lessons: {} };
            if (manifestRes.ok) {
                manifest = await manifestRes.json();
            }

            return { student, library, manifest };
        } catch (error) {
            console.warn('[HubSync] Fetch error:', error);
            return null;
        }
    }

    /**
     * Check for updates and notify listeners if changed
     */
    async function checkForUpdates() {
        if (isPolling) return;
        isPolling = true;

        try {
            const data = await fetchAllData();
            if (!data) {
                isPolling = false;
                return;
            }

            const newHash = hashData(data);

            if (lastDataHash !== null && newHash !== lastDataHash) {
                // Data changed - notify all listeners
                console.log('[HubSync] Data changed, notifying listeners');
                cache = data;
                listeners.forEach(callback => {
                    try {
                        callback(data);
                    } catch (e) {
                        console.error('[HubSync] Listener error:', e);
                    }
                });
            } else if (lastDataHash === null) {
                // First fetch - store but don't notify (page will load normally)
                cache = data;
            }

            lastDataHash = newHash;
        } finally {
            isPolling = false;
        }
    }

    /**
     * Register a callback to be called when data changes
     * @param {Function} callback - Function receiving { student, library, manifest }
     */
    function onUpdate(callback) {
        listeners.push(callback);

        // If we already have cached data, call immediately
        if (cache.student) {
            callback(cache);
        }
    }

    /**
     * Remove a previously registered callback
     */
    function offUpdate(callback) {
        listeners = listeners.filter(cb => cb !== callback);
    }

    /**
     * Start polling for updates
     */
    function startPolling() {
        if (pollTimer) return;

        // Initial check
        checkForUpdates();

        // Start interval
        pollTimer = setInterval(checkForUpdates, POLL_INTERVAL);
        console.log(`[HubSync] Polling started (${POLL_INTERVAL}ms interval)`);
    }

    /**
     * Stop polling
     */
    function stopPolling() {
        if (pollTimer) {
            clearInterval(pollTimer);
            pollTimer = null;
            console.log('[HubSync] Polling stopped');
        }
    }

    /**
     * Force an immediate refresh
     */
    async function refresh() {
        lastDataHash = null; // Force notification
        await checkForUpdates();
    }

    /**
     * Get cached data (or fetch if not cached)
     */
    async function getData() {
        if (!cache.student) {
            const data = await fetchAllData();
            if (data) {
                cache = data;
                lastDataHash = hashData(data);
            }
        }
        return cache;
    }

    // Auto-start when script loads
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', startPolling);
    } else {
        startPolling();
    }

    // Stop polling when page is hidden, resume when visible
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
            stopPolling();
        } else {
            startPolling();
        }
    });

    // Public API
    return {
        onUpdate,
        offUpdate,
        startPolling,
        stopPolling,
        refresh,
        getData
    };
})();
