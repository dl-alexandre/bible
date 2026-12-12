const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');

const source = readFileSync(join(__dirname, '../static/search-worker.js'), 'utf8');

function chapter(c, t) {
    return { v: 'kjv', b: 'John', c, t, u: `/John/${c}.html`, j: `/John/${c}.json` };
}

function response(data) {
    return { ok: true, json: async () => data };
}

// Model asynchronous IndexedDB requests, sharing the store across worker restarts.
function worker(fetch, cache = new Map()) {
    function request(result) {
        const req = { result };
        queueMicrotask(() => req.onsuccess());
        return req;
    }
    const store = {
        get: key => request(cache.get(key)),
        put: (record, key) => request(cache.set(key, record))
    };
    const database = { transaction: () => ({ objectStore: () => store }) };
    let message;
    const self = { postMessage: data => { message = data; } };
    vm.runInNewContext(source, { self, fetch, indexedDB: { open: () => request(database) } });
    let id = 0;
    return async (query, revision) => {
        message = undefined;
        await self.onmessage({ data: {
            baseUrl: '/bible/', versions: ['kjv'], book: 'all', query, requestId: ++id,
            revisions: revision ? { kjv: revision } : undefined
        } });
        assert.equal(message.requestId, id);
        assert.equal(message.error, undefined);
        return message.matches;
    };
}

test('exact matches at and beyond position 1000 outrank a full page of fuzzy matches', async () => {
    const phrase = 'For God so loved the world';
    const index = Array.from({ length: 55 }, (_, i) => chapter(i + 4, phrase.split('').join('.')));
    index.push(chapter(3, 'x'.repeat(1462) + phrase), chapter(2, 'x'.repeat(989) + phrase));
    const search = worker(async url => {
        if (url.includes('search-index')) return response(index);
        if (url.endsWith('/3.json')) return response({ verses: { 16: phrase } });
        throw new Error('offline');
    });
    const matches = await search(phrase.toLowerCase(), 'first');
    assert.equal(matches.length, 50);
    assert.equal(matches[0].c, 2);
    assert.ok(matches[0].s.includes(phrase));
    assert.equal(matches[1].c, 3);
    assert.equal(matches[1].a, '#v16');
});

test('revision changes refresh memory and IndexedDB, including legacy unversioned data', async () => {
    const cache = new Map([['/bible/:kjv', [chapter(1, 'legacy')]]]);
    const requests = [];
    const search = worker(async url => {
        if (!url.includes('search-index')) throw new Error('offline');
        requests.push(url);
        return response([chapter(requests.length, 'grace')]);
    }, cache);
    assert.equal((await search('grace', 'one'))[0].c, 1);
    assert.equal((await search('grace', 'two'))[0].c, 2);
    assert.deepEqual(requests, ['/bible/search-index-kjv.json?rev=one', '/bible/search-index-kjv.json?rev=two']);
    assert.equal(cache.size, 1);
    const offline = worker(async () => { throw new Error('offline'); }, cache);
    assert.equal((await offline('grace', 'two'))[0].c, 2);
    assert.equal((await offline('grace'))[0].c, 2);
});

test('old clients can search and malformed chapter responses preserve snippets', async () => {
    let chapters = 0;
    const search = worker(async url => {
        if (url.endsWith('search-index-kjv.json')) {
            return response(Array.from({ length: 20 }, (_, i) => chapter(i + 1, 'grace and peace')));
        }
        chapters++;
        return { ok: true, json: async () => JSON.parse('<html>') };
    });
    const matches = await search('grace');
    assert.equal(chapters, 12);
    assert.equal(matches.length, 20);
    assert.equal(matches[0].s, 'grace and peace');
    assert.equal(matches[0].a, undefined);
});
