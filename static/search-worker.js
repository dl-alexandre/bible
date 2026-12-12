const indexRequests = new Map();
let latestRequestId = 0;
let databasePromise;

function openDatabase() {
    if (databasePromise) return databasePromise;
    databasePromise = new Promise((resolve, reject) => {
        const request = indexedDB.open('bible-search', 1);
        request.onupgradeneeded = () => request.result.createObjectStore('indexes');
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
    return databasePromise;
}

async function readCachedIndex(key) {
    try {
        const database = await openDatabase();
        return await new Promise((resolve, reject) => {
            const request = database.transaction('indexes').objectStore('indexes').get(key);
            request.onsuccess = () => resolve(request.result || null);
            request.onerror = () => reject(request.error);
        });
    } catch (_) {
        return null;
    }
}

async function writeCachedIndex(key, record) {
    try {
        const database = await openDatabase();
        await new Promise((resolve, reject) => {
            const request = database.transaction('indexes', 'readwrite').objectStore('indexes').put(record, key);
            request.onsuccess = resolve;
            request.onerror = () => reject(request.error);
        });
    } catch (_) {
        // Network cache remains the fallback when IndexedDB is unavailable.
    }
}

async function loadIndex(baseUrl, version, revision) {
    const cacheKey = `${baseUrl}:${version}`;
    const url = `${baseUrl}search-index-${version}.json` +
        (revision ? `?rev=${encodeURIComponent(revision)}` : '');
    if (!indexRequests.has(url)) {
        const request = readCachedIndex(cacheKey).then(async cached => {
            if (revision && cached?.revision === revision) return cached.entries;
            try {
                const response = await fetch(url, { cache: 'no-cache' });
                if (!response.ok) throw new Error(`Search index: ${response.status}`);
                const entries = (await response.json()).map(entry => {
                    entry.searchText = `${entry.v} ${entry.b} ${entry.c} ${entry.t}`.toLowerCase();
                    return entry;
                });
                // Keep one revision per translation, replacing legacy arrays on upgrade.
                if (revision) await writeCachedIndex(cacheKey, { revision, entries });
                return entries;
            } catch (error) {
                // Older cached pages cannot specify which revision to request.
                if (!revision && cached) return Array.isArray(cached) ? cached : cached.entries;
                throw error;
            }
        }).catch(error => {
            indexRequests.delete(url);
            throw error;
        });
        indexRequests.set(url, request);
    }
    return indexRequests.get(url);
}

self.onmessage = async event => {
    const { baseUrl, query, requestId, versions, revisions = {}, book } = event.data;
    latestRequestId = Math.max(latestRequestId, requestId);
    const normalized = query.trim().toLowerCase();
    const matches = [];

    function fuzzyScore(text) {
        let cursor = 0;
        let score = 0;
        for (const character of normalized) {
            const found = text.indexOf(character, cursor);
            if (found < 0) return 0;
            score += 1 / (found - cursor + 1);
            cursor = found + 1;
        }
        return score;
    }

    try {
        for (const version of versions) {
            const entries = await loadIndex(baseUrl, version, revisions[version]);
            if (requestId !== latestRequestId) return;

            for (const entry of entries) {
                if (book !== 'all' && entry.b !== book) continue;
                const position = entry.searchText.indexOf(normalized);
                // A fuzzy score is at most one. Every exact match wins, even late in a chapter.
                const score = position >= 0
                    ? 1 + 1 / (position + 1)
                    : fuzzyScore(entry.searchText) / normalized.length;
                if (!score) continue;
                const textPosition = entry.t.toLowerCase().indexOf(normalized);
                matches.push({
                    b: entry.b,
                    c: entry.c,
                    score,
                    s: textPosition < 0
                        ? entry.t.slice(0, 180)
                        : entry.t.slice(Math.max(0, textPosition - 70), textPosition + 140),
                    u: entry.u,
                    v: entry.v,
                    j: entry.j
                });
            }
        }

        matches.sort((a, b) => b.score - a.score);
        const candidates = matches.slice(0, 50);
        // Only resolve verse-level anchors for the first few results. The chapter
        // index already contains the searchable text, so fetching 50 chapter JSON
        // files made common searches unnecessarily expensive on mobile networks.
        // Chapter JSON is optional offline. Keep the index snippet on any failure.
        await Promise.allSettled(candidates.slice(0, 12).map(async entry => {
            if (!entry.s.toLowerCase().includes(normalized)) return;
            const response = await fetch(entry.j);
            if (!response.ok) return;
            const data = await response.json();
            for (const [number, text] of Object.entries(data.verses || {})) {
                if (text.toLowerCase().includes(normalized)) {
                    entry.a = `#v${number}`;
                    entry.s = text;
                    break;
                }
            }
        }));

        if (requestId === latestRequestId) {
            self.postMessage({ matches: candidates, requestId });
        }
    } catch (error) {
        if (requestId === latestRequestId) {
            self.postMessage({ error: error.message, requestId });
        }
    }
};
