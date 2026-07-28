/**
 * app.js — Frontend JavaScript Logic
 * เชื่อมต่อกับ Flask API, จัดการ UI, session, และ cache indicators
 */

const API_BASE = window.location.origin;  // ใช้ origin เดียวกับ server

// ─── State ───────────────────────────────────────────────────────────────────
let sessionId = null;
let messageCount = 0;
let isTyping = false;

// ─── DOM References ───────────────────────────────────────────────────────────
const messagesArea = document.getElementById('messages-area');
const userInput    = document.getElementById('user-input');
const sendBtn      = document.getElementById('send-btn');
const welcomeScreen = document.getElementById('welcome-screen');
const statusDot    = document.getElementById('status-dot');
const headerStatus = document.getElementById('header-status');
const toast        = document.getElementById('toast');


// ─── Init ─────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  checkHealth();
  setInterval(refreshStats, 15000); // refresh stats ทุก 15 วินาที
  userInput.focus();
});


// ─── Health Check ─────────────────────────────────────────────────────────────
async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/api/health`);
    if (res.ok) {
      setStatus('online', 'ออนไลน์ · พร้อมให้บริการ');
    } else {
      setStatus('offline', 'เชื่อมต่อไม่ได้');
    }
  } catch {
    setStatus('offline', 'Server ยังไม่รัน — รัน python server.py ก่อนนะครับ');
  }
  refreshStats();
}

function setStatus(state, text) {
  statusDot.className = `status-dot ${state}`;
  headerStatus.textContent = text;
}


// ─── Send Message ─────────────────────────────────────────────────────────────
async function sendMessage() {
  const text = userInput.value.trim();
  if (!text || isTyping) return;

  // ซ่อน welcome screen
  if (welcomeScreen) {
    welcomeScreen.style.display = 'none';
  }

  // เพิ่ม user bubble
  appendMessage('user', text);
  userInput.value = '';
  autoResize(userInput);
  messageCount++;
  updateStatMessages();

  // แสดง typing indicator
  const typingEl = showTyping();
  isTyping = true;
  sendBtn.disabled = true;

  try {
    const res = await fetch(`${API_BASE}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, session_id: sessionId })
    });

    const data = await res.json();

    // เก็บ session id
    if (data.session_id) sessionId = data.session_id;

    // ลบ typing indicator
    typingEl.remove();
    isTyping = false;
    sendBtn.disabled = false;

    if (res.ok) {
      appendMessage('bot', data.response, {
        fromCache: data.from_cache,
        elapsedMs: data.elapsed_ms
      });

      // Cache hit notification
      if (data.from_cache) {
        showToast('⚡ ตอบจาก cache — ไม่เสีย token!', 'gold');
      }

      // Refresh stats
      refreshStats();

    } else {
      appendMessage('bot', data.response || 'เกิดข้อผิดพลาดครับ กรุณาลองใหม่', {});
    }

  } catch (err) {
    typingEl.remove();
    isTyping = false;
    sendBtn.disabled = false;
    appendMessage('bot', '❌ เชื่อมต่อ server ไม่ได้ครับ — กรุณาตรวจสอบว่า python server.py รันอยู่', {});
    setStatus('offline', 'ขาดการเชื่อมต่อ');
  }
}


// ─── Append Message ───────────────────────────────────────────────────────────
function appendMessage(role, text, meta = {}) {
  const row = document.createElement('div');
  row.className = `message-row ${role}`;

  const avatar = document.createElement('div');
  avatar.className = `avatar ${role === 'bot' ? 'bot-avatar' : 'user-avatar'}`;
  avatar.textContent = role === 'bot' ? '✦' : 'คุณ';

  const bubble = document.createElement('div');
  bubble.className = `bubble${meta.fromCache ? ' from-cache' : ''}`;
  bubble.innerHTML = formatText(text);

  // Meta row (time + badges)
  const metaEl = document.createElement('div');
  metaEl.className = 'bubble-meta';

  const timeEl = document.createElement('span');
  timeEl.className = 'bubble-time';
  timeEl.textContent = formatTime(new Date());
  metaEl.appendChild(timeEl);

  if (meta.fromCache) {
    const badge = document.createElement('span');
    badge.className = 'cache-badge';
    badge.textContent = '⚡ CACHE';
    metaEl.appendChild(badge);
  }

  if (meta.elapsedMs !== undefined && !meta.fromCache) {
    const elapsed = document.createElement('span');
    elapsed.className = 'elapsed-badge';
    elapsed.textContent = `${Math.round(meta.elapsedMs)}ms`;
    metaEl.appendChild(elapsed);
  }

  const content = document.createElement('div');
  content.appendChild(bubble);
  content.appendChild(metaEl);

  if (role === 'bot') {
    row.appendChild(avatar);
    row.appendChild(content);
  } else {
    row.appendChild(content);
    row.appendChild(avatar);
  }

  messagesArea.appendChild(row);
  scrollToBottom();
}


// ─── Typing Indicator ─────────────────────────────────────────────────────────
function showTyping() {
  const row = document.createElement('div');
  row.className = 'typing-row';

  const avatar = document.createElement('div');
  avatar.className = 'avatar bot-avatar';
  avatar.textContent = '✦';

  const bubble = document.createElement('div');
  bubble.className = 'typing-bubble';
  bubble.innerHTML = `
    <span class="typing-dot"></span>
    <span class="typing-dot"></span>
    <span class="typing-dot"></span>
  `;

  row.appendChild(avatar);
  row.appendChild(bubble);
  messagesArea.appendChild(row);
  scrollToBottom();
  return row;
}


// ─── Reset Chat ───────────────────────────────────────────────────────────────
async function resetChat() {
  if (!sessionId) {
    showToast('ยังไม่มีการสนทนาครับ');
    return;
  }

  try {
    await fetch(`${API_BASE}/api/reset`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId })
    });
  } catch {}

  sessionId = null;
  messageCount = 0;
  messagesArea.innerHTML = '';

  // Restore welcome screen
  const welcome = document.createElement('div');
  welcome.id = 'welcome-screen';
  welcome.className = 'welcome-screen';
  welcome.innerHTML = `
    <div class="welcome-icon">✦</div>
    <h2 class="welcome-title">สวัสดีครับ ผมน้องช่วย</h2>
    <p class="welcome-sub">ผู้ช่วยค้นหาสินค้าอัจฉริยะ<br/>ถามเรื่องสินค้าได้เลยครับ</p>
    <div class="welcome-chips">
      <button class="chip" onclick="sendQuick('SoundWave Air Pro ราคาเท่าไหร่')">เช็คราคา SoundWave Air Pro</button>
      <button class="chip" onclick="sendQuick('เปรียบ BoomBox Mini กับ Max')">เปรียบเทียบ BoomBox Mini vs Max</button>
      <button class="chip" onclick="sendQuick('แนะนำ power bank สำหรับเดินทาง')">Power Bank สำหรับเดินทาง</button>
    </div>
  `;
  messagesArea.appendChild(welcome);

  updateStatMessages();
  refreshStats();
  showToast('เริ่มการสนทนาใหม่แล้วครับ');
  userInput.focus();
}


// ─── Quick Send ───────────────────────────────────────────────────────────────
function sendQuick(text) {
  userInput.value = text;
  sendMessage();
}


// ─── Stats ────────────────────────────────────────────────────────────────────
async function refreshStats() {
  try {
    const res = await fetch(`${API_BASE}/api/stats`);
    if (!res.ok) return;
    const data = await res.json();
    document.getElementById('stat-hit-rate').textContent = data.cache?.hit_rate ?? '—';
    document.getElementById('stat-entries').textContent  = data.cache?.total_entries ?? '—';
  } catch {}
}

function updateStatMessages() {
  document.getElementById('stat-messages').textContent = messageCount;
}


// ─── Helpers ──────────────────────────────────────────────────────────────────
function scrollToBottom() {
  requestAnimationFrame(() => {
    messagesArea.scrollTop = messagesArea.scrollHeight;
  });
}

function formatTime(date) {
  return date.toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' });
}

function formatText(text) {
  // Basic markdown-like formatting
  return text
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/`(.*?)`/g, '<code>$1</code>')
    .replace(/\n/g, '<br/>');
}

function handleKeyDown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
}

function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 120) + 'px';
}

let toastTimer;
function showToast(message, type = '') {
  clearTimeout(toastTimer);
  toast.textContent = message;
  toast.className = `toast show ${type}`;
  toastTimer = setTimeout(() => {
    toast.className = `toast ${type}`;
  }, 2500);
}
