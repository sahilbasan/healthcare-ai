const chat = document.getElementById("chat");
const form = document.getElementById("form");
const input = document.getElementById("input");
const sendBtn = document.getElementById("send");
const clearBtn = document.getElementById("clearBtn");
const emergencyBox = document.getElementById("emergency");

const BOT_ICON = '<svg viewBox="0 0 24 24"><path d="M10 4h4v6h6v4h-6v6h-4v-6H4v-4h6z" fill="#fff"/></svg>';
const SUGGESTIONS = [
  "What are common symptoms of the flu?",
  "How can I wash my hands properly?",
  "What is a balanced diet?",
  "First aid for a minor burn",
  "When should I see a doctor for a fever?",
];

function escapeHtml(s) {
  return s.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Minimal, safe markdown: **bold**, bullet lists, paragraphs.
function render(text) {
  const lines = escapeHtml(text).split("\n");
  let html = "", inList = false;
  for (const raw of lines) {
    const line = raw.trim().replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    const bullet = line.match(/^[*\-•]\s+(.*)/);
    if (bullet) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${bullet[1]}</li>`;
    } else {
      if (inList) { html += "</ul>"; inList = false; }
      if (line) html += `<p>${line}</p>`;
    }
  }
  if (inList) html += "</ul>";
  return html;
}

function addMessage(role, text, opts = {}) {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}${opts.error ? " error" : ""}`;
  if (role === "bot") {
    const av = document.createElement("div");
    av.className = "avatar";
    av.innerHTML = BOT_ICON;
    wrap.appendChild(av);
  }
  const bubble = document.createElement("div");
  bubble.className = "bubble" + (opts.welcome ? " welcome" : "");
  bubble.innerHTML = opts.html || render(text);
  wrap.appendChild(bubble);
  chat.appendChild(wrap);
  chat.scrollTop = chat.scrollHeight;
  return wrap;
}

function showWelcome() {
  const wrap = addMessage("bot", "", {
    welcome: true,
    html: `<p><strong>Hello! I'm HealthCare AI.</strong></p>
           <p>I can explain common illnesses and symptoms, share hygiene, nutrition and wellness tips, and give basic first-aid information. I can't diagnose conditions or recommend medicines.</p>
           <p>Try one of these, or type your own question:</p>
           <div class="chips"></div>`,
  });
  const chips = wrap.querySelector(".chips");
  SUGGESTIONS.forEach(s => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip";
    b.textContent = s;
    b.addEventListener("click", () => send(s));
    chips.appendChild(b);
  });
}

function setBusy(busy) {
  sendBtn.disabled = busy;
  input.disabled = busy;
  if (!busy) input.focus();
}

async function send(text) {
  text = text.trim();
  if (!text || sendBtn.disabled) return;
  addMessage("user", text);
  input.value = "";
  autoGrow();
  setBusy(true);

  const typing = addMessage("bot", "", { html: '<span class="typing"><i></i><i></i><i></i></span>' });
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    const data = await res.json().catch(() => ({}));
    typing.remove();
    if (!res.ok) {
      addMessage("bot", data.error || "Something went wrong. Please try again.", { error: true });
    } else {
      addMessage("bot", data.reply);
      if (data.emergency) emergencyBox.hidden = false;
    }
  } catch (e) {
    typing.remove();
    addMessage("bot", "Cannot reach the server. Make sure the Flask app is running.", { error: true });
  } finally {
    setBusy(false);
  }
}

async function loadHistory() {
  showWelcome();
  try {
    const res = await fetch("/api/history");
    if (!res.ok) return;
    const rows = await res.json();
    rows.forEach(m => addMessage(m.role === "user" ? "user" : "bot", m.content));
  } catch (e) { /* history is optional; chat still works */ }
}

function autoGrow() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
}

form.addEventListener("submit", e => { e.preventDefault(); send(input.value); });
input.addEventListener("input", autoGrow);
input.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input.value); }
});
document.getElementById("dismissEmergency").addEventListener("click", () => { emergencyBox.hidden = true; });

clearBtn.addEventListener("click", async () => {
  if (!confirm("Clear this entire conversation?")) return;
  try {
    const res = await fetch("/api/clear", { method: "POST" });
    if (!res.ok) throw new Error();
    chat.innerHTML = "";
    emergencyBox.hidden = true;
    showWelcome();
  } catch (e) {
    addMessage("bot", "Could not clear the chat. Please try again.", { error: true });
  }
});

loadHistory();
