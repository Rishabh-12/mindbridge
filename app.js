/* ============================================================
   MindBridge — app.js
   Privacy: all persistent data lives in localStorage only.
   ============================================================ */

const STORE_KEY = 'mindbridge-local-v1';

const readData  = () => {
  try { return JSON.parse(localStorage.getItem(STORE_KEY)) || { checkins: [], journal: '' }; }
  catch { return { checkins: [], journal: '' }; }
};
const writeData = data => localStorage.setItem(STORE_KEY, JSON.stringify(data));

const escapeHtml = v => String(v).replace(/[&<>"']/g,
  ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));

/* ----------------------------------------------------------
   Mood check-in
   ---------------------------------------------------------- */

let selectedMood = null, selectedTrigger = '';
const moods = ['', 'Low', 'A little off', 'In between', 'Pretty good', 'Good'];

document.querySelectorAll('[data-mood]').forEach(btn => btn.addEventListener('click', () => {
  document.querySelectorAll('[data-mood]').forEach(b => b.classList.remove('selected'));
  btn.classList.add('selected');
  selectedMood = Number(btn.dataset.mood);
  document.querySelector('#checkin-extra').classList.remove('hidden');
}));

document.querySelectorAll('[data-trigger]').forEach(btn => btn.addEventListener('click', () => {
  if (btn.classList.contains('selected')) {
    btn.classList.remove('selected'); selectedTrigger = '';
  } else {
    document.querySelectorAll('[data-trigger]').forEach(b => b.classList.remove('selected'));
    btn.classList.add('selected'); selectedTrigger = btn.dataset.trigger;
  }
}));

document.querySelector('#save-checkin').addEventListener('click', () => {
  if (!selectedMood) return;
  const data = readData();
  data.checkins.push({ mood: selectedMood, trigger: selectedTrigger, date: new Date().toISOString() });
  data.checkins = data.checkins.slice(-90);
  writeData(data);
  document.querySelector('#checkin-confirm').textContent = 'Saved on this device. Thank you for checking in.';
  selectedMood = null; selectedTrigger = '';
  document.querySelectorAll('[data-mood], [data-trigger]').forEach(b => b.classList.remove('selected'));
  document.querySelector('#checkin-extra').classList.add('hidden');
  renderTrend();
});

/* ----------------------------------------------------------
   Journal
   ---------------------------------------------------------- */

const journal = document.querySelector('#journal-text');
journal.value = readData().journal;
journal.addEventListener('input', () =>
  document.querySelector('#journal-count').textContent = `${journal.value.length} / 2000`);
document.querySelector('#journal-count').textContent = `${journal.value.length} / 2000`;
document.querySelector('#save-journal').addEventListener('click', () => {
  const data = readData(); data.journal = journal.value; writeData(data);
  document.querySelector('#journal-confirm').textContent = 'Saved on this device. You can clear it any time.';
});

/* ----------------------------------------------------------
   Trend summary + sparkline
   ---------------------------------------------------------- */

function renderTrend() {
  const entries = readData().checkins;
  const panel   = document.querySelector('#trend-content');
  if (!entries.length) {
    panel.innerHTML = '<div class="trend-empty">Your check-ins can help you notice patterns over time. Nothing is shared or analyzed remotely.</div>';
    return;
  }

  const recent = entries.slice(-14);
  const avg    = (recent.reduce((s, e) => s + e.mood, 0) / recent.length).toFixed(1);
  const triggers = {};
  recent.forEach(e => { if (e.trigger) triggers[e.trigger] = (triggers[e.trigger] || 0) + 1; });
  const top = Object.entries(triggers).sort((a, b) => b[1] - a[1])[0];

  // Mini SVG sparkline (last 14 check-ins, mood 1–5)
  const W = 200, H = 44, pad = 4;
  const pts = recent.map((e, i) => {
    const x = pad + (i / Math.max(recent.length - 1, 1)) * (W - 2 * pad);
    const y = H - pad - ((e.mood - 1) / 4) * (H - 2 * pad);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');

  const sparkline = recent.length > 1
    ? `<svg class="sparkline" viewBox="0 0 ${W} ${H}" aria-hidden="true">
         <polyline points="${escapeHtml(pts)}" fill="none" stroke="var(--accent,#3b82d4)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
       </svg>`
    : '';

  panel.innerHTML = `
    <div class="trend-stats">
      <div class="stat"><strong>${avg} / 5</strong><span>average · last ${recent.length} check-in${recent.length === 1 ? '' : 's'}</span></div>
      <div class="stat"><strong>${recent.length}</strong><span>check-ins saved</span></div>
    </div>
    ${sparkline}
    <div class="trend-note">${top
      ? `You mentioned <strong>${escapeHtml(top[0])}</strong> ${top[1]} time${top[1] === 1 ? '' : 's'} recently. This is only a reflection of what you entered, not a diagnosis.`
      : 'Keep checking in if it feels useful. Patterns here reflect only what you choose to record.'
    }</div>`;
}
renderTrend();

/* ----------------------------------------------------------
   Awareness panel — queries /api/awareness
   ---------------------------------------------------------- */

async function loadAwareness(query) {
  const panel = document.querySelector('#awareness-panel');
  if (!panel) return;
  try {
    const url  = `/api/awareness${query ? '?q=' + encodeURIComponent(query) : ''}`;
    const resp = await fetch(url);
    if (!resp.ok) return;
    const { results } = await resp.json();
    if (!results || !results.length) return;
    const entry = results[0];
    panel.innerHTML = `
      <p class="eyebrow">AWARENESS</p>
      <h3>${escapeHtml(entry.title || '')}</h3>
      <p>${escapeHtml(entry.body || '')}</p>
      ${entry.source_url
        ? `<a class="awareness-src" href="${escapeHtml(entry.source_url)}" target="_blank" rel="noreferrer">
             Source: ${escapeHtml(entry.source || entry.source_url)} ↗
           </a>`
        : (entry.source ? `<p class="awareness-src-plain">${escapeHtml(entry.source)}</p>` : '')
      }`;
    panel.classList.remove('hidden');
  } catch { /* non-critical — panel stays hidden */ }
}
loadAwareness('');

/* ----------------------------------------------------------
   Chat
   ---------------------------------------------------------- */

const chatMessages = document.querySelector('#chat-messages');
const remoteConsent = document.querySelector('#allow-ibm');
let orchestrateThreadId = '';
try { orchestrateThreadId = sessionStorage.getItem('mindbridge-orchestrate-thread') || ''; } catch { /* session storage may be disabled */ }

function setChatMode(isIBM) {
  const banner = document.querySelector('#demo-banner');
  if (!banner) return;
  banner.dataset.mode = isIBM ? 'ibm' : 'demo';
  banner.innerHTML = isIBM
    ? '<span>&#9679; IBM Orchestrate response</span> — your message was sent with your one-message consent. Journal and mood entries stay in this browser. <a href="#support">Not clinical care · Not monitored.</a>'
    : '<span>&#9679; Demo mode</span> — local, deterministic response. IBM is not connected for this reply. <a href="#support">Not clinical care · Not monitored.</a>';
}

function addMessage(text, who, safety = false, attribution = null) {
  const node = document.createElement('div');
  node.className = `bubble ${who}${safety ? ' safety' : ''}`;
  node.textContent = text;
  chatMessages.appendChild(node);

  // Source attribution beneath bot messages
  if (attribution && attribution.title && who === 'bot') {
    const src = document.createElement('p');
    src.className = 'bubble-source';
    if (attribution.source_url) {
      src.innerHTML = `Source: <a href="${escapeHtml(attribution.source_url)}" target="_blank" rel="noreferrer">${escapeHtml(attribution.source || attribution.title)}</a>`;
    } else if (attribution.source) {
      src.textContent = `Source: ${attribution.source}`;
    }
    chatMessages.appendChild(src);
  }

  chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Seed welcome message
addMessage("Hi. I'm glad you're here. What's been on your mind?", 'bot');

async function sendChat(text) {
  const content = text.trim();
  if (!content) return;
  addMessage(content, 'user');
  document.querySelector('#chat-input').value = '';

  try {
    const resp   = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: content,
        allow_remote: Boolean(remoteConsent && remoteConsent.checked),
        thread_id: orchestrateThreadId,
      }),
    });
    const result = await resp.json();
    if (!resp.ok) throw new Error('The chat request could not be completed.');
    addMessage(result.reply, 'bot', result.safety_cue, result.awareness || null);
    if (typeof result.thread_id === 'string' && result.thread_id) {
      orchestrateThreadId = result.thread_id;
      try { sessionStorage.setItem('mindbridge-orchestrate-thread', orchestrateThreadId); } catch { /* optional session continuity */ }
    }

    // Update the source label on the chat footer
    const foot = document.querySelector('.chat-foot');
    if (foot) {
      if (result.source === 'ibm_orchestrate') {
        foot.textContent = 'IBM watsonx Orchestrate responded to this consented ordinary chat message. Not clinical care.';
      } else {
        foot.textContent = 'Demo replies are not generated by an AI model. Please avoid sharing identifying details.';
      }
    }
    setChatMode(result.source === 'ibm_orchestrate');

    // Update awareness panel based on latest topic
    if (result.awareness && result.awareness.title) {
      loadAwareness(result.awareness.title);
    }
  } catch {
    addMessage(
      "I'm here with you. The demo response service is unavailable right now. " +
      "If you need immediate help, contact a trusted person or local emergency service.",
      'bot'
    );
  }
}

document.querySelector('#chat-form').addEventListener('submit', ev => {
  ev.preventDefault();
  sendChat(document.querySelector('#chat-input').value);
});

document.querySelectorAll('.suggestions button').forEach(btn =>
  btn.addEventListener('click', () => sendChat(btn.textContent)));

/* ----------------------------------------------------------
   Grounding practices
   ---------------------------------------------------------- */

const practices = [
  'Notice five things you can see, four you can physically feel, and three you can hear. Go slowly, and stop if it doesn\'t feel right.',
  'Let your shoulders soften. Breathe in for four counts, then breathe out slowly for six. No need to force it.',
  'Choose one small thing that would make the next ten minutes easier. You can leave everything else for later.',
  'Place one hand on your chest and one on your belly. Notice which hand moves. Take three comfortable breaths.',
  'Name three things in the room that are the same colour. Let your eyes rest on each one for a moment.',
];

document.querySelector('#new-practice').addEventListener('click', () => {
  const textEl  = document.querySelector('#practice-text');
  const current = textEl.textContent;
  const next    = practices[(practices.indexOf(current) + 1) % practices.length];
  textEl.textContent = next;
});

/* ----------------------------------------------------------
   Clear local data
   ---------------------------------------------------------- */

document.querySelector('#clear-data').addEventListener('click', () => {
  if (!confirm('Clear all MindBridge mood check-ins and journal text saved in this browser?')) return;
  localStorage.removeItem(STORE_KEY);
  journal.value = '';
  document.querySelector('#journal-count').textContent = '0 / 2000';
  document.querySelector('#journal-confirm').textContent = 'Your local entries have been cleared.';
  renderTrend();
});
