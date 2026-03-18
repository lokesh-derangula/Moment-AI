const API_BASE = 'http://localhost:8000/api';
let currentVideoId = null;

const el = {
    indexInput:        document.getElementById('video-url'),
    indexBtn:          document.getElementById('index-btn'),
    statusMsg:         document.getElementById('index-status'),
    indexChip:         document.getElementById('index-chip'),
    searchInput:       document.getElementById('search-query'),
    searchBtn:         document.getElementById('search-btn'),
    results:           document.getElementById('results-container'),
    resultsCount:      document.getElementById('results-count'),
    playerWrapper:     document.getElementById('player-wrapper'),
    playerPlaceholder: document.getElementById('player-placeholder'),
    player:            document.getElementById('youtube-player'),
    embedError:        document.getElementById('embed-error'),
    ytFallbackLink:    document.getElementById('yt-fallback-link'),
    nowPlaying:        document.getElementById('now-playing'),
    nowPlayingText:    document.getElementById('now-playing-text'),
};

let player;
let playerReady = false;

// 1. YouTube IFrame API callback
window.onYouTubeIframeAPIReady = function() {
    player = new YT.Player('youtube-player', {
        height: '100%',
        width: '100%',
        playerVars: {
            'autoplay': 1,
            'playsinline': 1,
            'rel': 0,
            'modestbranding': 1,
            'origin': window.location.origin
        },
        events: {
            'onReady': () => { playerReady = true; },
            'onError': (e) => {
                // Any error (100, 101, 150, 153, playback issues) should trigger the fallback UI
                console.error('YT API Error:', e.data);
                el.playerWrapper.classList.add('hidden');
                el.embedError.classList.remove('hidden');
            }
        }
    });
};

// ── Loading state for buttons ──
function showLoading(btn, text) {
    const orig = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span class="loader"></span><span class="btn-text">${text}</span>`;
    return () => { btn.disabled = false; btn.innerHTML = orig; };
}

// ── Status helper ──
function setStatus(msg, color = '#4ade80') {
    el.statusMsg.style.color = color;
    el.statusMsg.textContent = msg;
}

// ── Header chip helper ──
function setIndexChip(text, style) {
    // style: 'success' | 'warning' | 'error' | ''
    const chip = el.indexChip;
    chip.textContent = text;
    chip.style.cssText = '';
    if (style === 'success') {
        chip.style.color = '#4ade80';
        chip.style.background = 'rgba(74,222,128,0.1)';
        chip.style.borderColor = 'rgba(74,222,128,0.25)';
    } else if (style === 'warning') {
        chip.style.color = '#fbbf24';
        chip.style.background = 'rgba(251,191,36,0.1)';
        chip.style.borderColor = 'rgba(251,191,36,0.25)';
    } else if (style === 'error') {
        chip.style.color = '#f87171';
        chip.style.background = 'rgba(248,113,113,0.1)';
        chip.style.borderColor = 'rgba(248,113,113,0.25)';
    }
}

// ────────────────────────────
//  INDEX VIDEO
// ────────────────────────────
async function handleIndex() {
    const url = el.indexInput.value.trim();
    if (!url) {
        setStatus('⚠ Please enter a YouTube URL.', '#fbbf24');
        setIndexChip('Missing URL', 'warning');
        return;
    }

    setStatus('');
    el.indexChip.textContent = '';
    const restore = showLoading(el.indexBtn, 'Indexing…');

    try {
        const res = await fetch(`${API_BASE}/index_video`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url }),
        });
        const data = await res.json();

        if (res.ok) {
            currentVideoId = data.video_id;
            const cached = data.message?.includes('already indexed');
            const msg = cached ? '⚡ Already indexed — ready to search!' : `✓ ${data.message}`;
            setStatus(msg, '#4ade80');
            setIndexChip(cached ? 'Cached' : 'Ready', 'success');
        } else {
            const errMsg = data.detail || 'Failed to index video.';
            setStatus(`✗ ${errMsg}`, '#f87171');
            setIndexChip('Failed', 'error');
        }
    } catch {
        setStatus('✗ Connection error — is the backend running?', '#f87171');
        setIndexChip('Offline', 'error');
    } finally {
        restore();
    }
}

// ────────────────────────────
//  SEARCH
// ────────────────────────────
async function handleSearch() {
    const query = el.searchInput.value.trim();
    if (!query) return;

    const restore = showLoading(el.searchBtn, 'Searching…');
    el.resultsCount.textContent = '';

    try {
        const payload = { query };
        if (currentVideoId) payload.video_id = currentVideoId;

        const res = await fetch(`${API_BASE}/search`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        const data = await res.json();

        if (res.ok) {
            renderResults(data.results);
        } else {
            el.results.innerHTML = `<div class="empty-state"><p class="empty-title" style="color:#f87171">Search error</p><p class="empty-hint">${data.detail}</p></div>`;
        }
    } catch {
        el.results.innerHTML = `<div class="empty-state"><p class="empty-title" style="color:#f87171">Connection error</p><p class="empty-hint">Could not reach the backend.</p></div>`;
    } finally {
        restore();
    }
}

// ────────────────────────────
//  RENDER RESULTS
// ────────────────────────────
function renderResults(results) {
    if (!results?.length) {
        el.results.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">
                    <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
                </div>
                <p class="empty-title">No moments found</p>
                <p class="empty-hint">Try different keywords or phrases.</p>
            </div>`;
        el.resultsCount.textContent = '';
        return;
    }

    el.resultsCount.textContent = `${results.length} found`;
    el.results.innerHTML = '';

    // SVG gradient def (inserted once)
    const svgDefs = `<svg width="0" height="0" style="position:absolute"><defs>
        <linearGradient id="scoreGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#c4b5fd"/>
            <stop offset="100%" stop-color="#a78bfa"/>
        </linearGradient>
    </defs></svg>`;
    el.results.insertAdjacentHTML('beforeend', svgDefs);

    results.forEach((r, i) => {
        const matchPct = Math.round(Math.max(0, r.score) * 100);
        const circumference = 2 * Math.PI * 10.5; // r=10.5 → ~66
        const dashOffset = circumference * (1 - matchPct / 100);

        const card = document.createElement('div');
        card.className = 'result-card';
        card.style.animationDelay = `${i * 55}ms`;

        card.innerHTML = `
            <span class="result-ts">▶ ${r.timestamp}</span>
            <p class="result-text">${r.text}</p>
            <div class="result-score">
                <svg class="score-ring" viewBox="0 0 34 34">
                    <circle class="score-track-r" cx="17" cy="17" r="10.5"/>
                    <circle class="score-fill-r" cx="17" cy="17" r="10.5"
                        stroke-dasharray="${circumference.toFixed(1)}"
                        stroke-dashoffset="${dashOffset.toFixed(1)}"
                        style="stroke: url(#scoreGrad);"/>
                    <text x="17" y="21" text-anchor="middle"
                        style="font:600 6px 'JetBrains Mono',monospace;fill:#c4b5fd;">${matchPct}%</text>
                </svg>
            </div>
        `;

        card.addEventListener('click', () => {
            playAt(r.video_id, r.start_time, r.timestamp, r.text);
            document.querySelectorAll('.result-card').forEach(c => c.classList.remove('is-active'));
            card.classList.add('is-active');
        });

        el.results.appendChild(card);
    });
}

// ────────────────────────────
//  PLAY VIDEO
// ────────────────────────────
function playAt(videoId, startTime, timestamp, text) {
    el.embedError.classList.add('hidden');
    el.playerPlaceholder.classList.add('hidden');
    el.playerWrapper.classList.remove('hidden');

    if (playerReady && player.loadVideoById) {
        player.loadVideoById({
            videoId: videoId,
            startSeconds: Math.floor(startTime)
        });
    }

    // Always update fallback link in case embedding fails
    el.ytFallbackLink.href = `https://www.youtube.com/watch?v=${videoId}&t=${Math.floor(startTime)}s`;

    // Show now-playing bar
    el.nowPlayingText.textContent = `${timestamp} — ${text?.slice(0, 60)}${text?.length > 60 ? '…' : ''}`;
    el.nowPlaying.classList.remove('hidden');
}

// ── Event Listeners ──
el.indexBtn.addEventListener('click', handleIndex);
el.searchBtn.addEventListener('click', handleSearch);

el.indexInput.addEventListener('keypress', e => { if (e.key === 'Enter') handleIndex(); });
el.searchInput.addEventListener('keypress', e => { if (e.key === 'Enter') handleSearch(); });
