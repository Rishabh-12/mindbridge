const STORE_KEY = 'mindbridge-local-v1';
const readData = () => { try { return JSON.parse(localStorage.getItem(STORE_KEY)) || { checkins: [], journal: '' }; } catch { return { checkins: [], journal: '' }; } };
const writeData = data => localStorage.setItem(STORE_KEY, JSON.stringify(data));
let selectedMood = null, selectedTrigger = '';
const moods = ['','Low','A little off','In between','Pretty good','Good'];
const escapeHtml = value => String(value).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
document.querySelectorAll('[data-mood]').forEach(button => button.addEventListener('click', () => {
  document.querySelectorAll('[data-mood]').forEach(item => item.classList.remove('selected'));
  button.classList.add('selected'); selectedMood = Number(button.dataset.mood); document.querySelector('#checkin-extra').classList.remove('hidden');
}));
document.querySelectorAll('[data-trigger]').forEach(button => button.addEventListener('click', () => {
  if (button.classList.contains('selected')) { button.classList.remove('selected'); selectedTrigger = ''; }
  else { document.querySelectorAll('[data-trigger]').forEach(item => item.classList.remove('selected')); button.classList.add('selected'); selectedTrigger = button.dataset.trigger; }
}));
document.querySelector('#save-checkin').addEventListener('click', () => {
  if (!selectedMood) return;
  const data = readData(); data.checkins.push({ mood: selectedMood, trigger: selectedTrigger, date: new Date().toISOString() }); data.checkins = data.checkins.slice(-90); writeData(data);
  document.querySelector('#checkin-confirm').textContent = 'Saved on this device. Thank you for checking in.'; selectedMood = null; selectedTrigger = '';
  document.querySelectorAll('[data-mood], [data-trigger]').forEach(item => item.classList.remove('selected')); document.querySelector('#checkin-extra').classList.add('hidden'); renderTrend();
});
const journal = document.querySelector('#journal-text'); journal.value = readData().journal;
journal.addEventListener('input', () => document.querySelector('#journal-count').textContent = `${journal.value.length} / 2000`);
document.querySelector('#journal-count').textContent = `${journal.value.length} / 2000`;
document.querySelector('#save-journal').addEventListener('click', () => { const data = readData(); data.journal = journal.value; writeData(data); document.querySelector('#journal-confirm').textContent = 'Saved on this device. You can clear it any time.'; });
function renderTrend() {
  const entries = readData().checkins, panel = document.querySelector('#trend-content');
  if (!entries.length) { panel.innerHTML = '<div class="trend-empty">Your check-ins can help you notice patterns over time. Nothing is shared or analyzed remotely.</div>'; return; }
  const recent = entries.slice(-7), avg = (recent.reduce((sum, e) => sum + e.mood, 0) / recent.length).toFixed(1), triggers = {};
  recent.forEach(e => { if (e.trigger) triggers[e.trigger] = (triggers[e.trigger] || 0) + 1; });
  const top = Object.entries(triggers).sort((a,b) => b[1]-a[1])[0];
  panel.innerHTML = `<div class="trend-stats"><div class="stat"><strong>${avg} / 5</strong><span>average · last ${recent.length} check-ins</span></div><div class="stat"><strong>${recent.length}</strong><span>check-ins saved</span></div></div><div class="trend-note">${top ? `You mentioned <strong>${escapeHtml(top[0])}</strong> ${top[1]} time${top[1]===1?'':'s'} recently. This is only a reflection of what you entered, not a diagnosis.` : 'Keep checking in if it feels useful. Patterns here reflect only what you choose to record.'}</div>`;
}
renderTrend();
const messages = document.querySelector('#chat-messages');
function addMessage(text, who, safety=false) { const node = document.createElement('div'); node.className = `bubble ${who}${safety?' safety':''}`; node.textContent = text; messages.appendChild(node); messages.scrollTop = messages.scrollHeight; }
async function sendChat(text) {
  const content = text.trim(); if (!content) return; addMessage(content,'user'); document.querySelector('#chat-input').value = '';
  try { const response = await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:content})}); const result = await response.json(); addMessage(result.reply,'bot',result.safety_cue); }
  catch { addMessage('I’m here with you. The demo response service is unavailable right now. If you need immediate help, contact a trusted person or local emergency service.','bot'); }
}
document.querySelector('#chat-form').addEventListener('submit', event => { event.preventDefault(); sendChat(document.querySelector('#chat-input').value); });
document.querySelectorAll('.suggestions button').forEach(button => button.addEventListener('click', () => sendChat(button.textContent)));
const practices = ['Notice five things you can see, four you can feel, and three you can hear. Go slowly, and stop if it doesn’t feel right.','Let your shoulders soften. Take a comfortable breath in, then let the exhale be a little longer. No need to force it.','Choose one small thing that would make the next ten minutes easier. You can leave everything else for later.'];
document.querySelector('#new-practice').addEventListener('click', () => { const current = document.querySelector('#practice-text').textContent; const next = practices[(practices.indexOf(current)+1)%practices.length]; document.querySelector('#practice-text').textContent = next; });
document.querySelector('#clear-data').addEventListener('click', () => { if (!confirm('Clear all MindBridge mood check-ins and journal text saved in this browser?')) return; localStorage.removeItem(STORE_KEY); journal.value = ''; document.querySelector('#journal-count').textContent='0 / 2000'; document.querySelector('#journal-confirm').textContent='Your local entries have been cleared.'; renderTrend(); });
