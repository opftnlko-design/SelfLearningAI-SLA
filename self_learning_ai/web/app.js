const BASE = "";
const messages = document.getElementById("messages");
const input = document.getElementById("input");
const send = document.getElementById("send");
const statusEl = document.getElementById("status");
const els = {
  facts: document.getElementById("facts"),
  lessons: document.getElementById("lessons"),
  traits: document.getElementById("traits"),
  words: document.getElementById("words"),
  name: document.getElementById("name"),
  botname: document.getElementById("botname"),
};

let typing = null;

function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function addMessage(text, who, learned) {
  const div = document.createElement("div");
  div.className = `msg ${who}`;
  div.textContent = text;
  messages.appendChild(div);
  if (learned) {
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.innerHTML = `<span class="learned-badge">memory updated</span> — AI learned something new`;
    messages.appendChild(meta);
  }
  scrollBottom();
}

function scrollBottom() { messages.scrollTop = messages.scrollHeight; }

function setTyping(on) {
  if (on && !typing) {
    typing = document.createElement("div");
    typing.className = "msg bot typing";
    typing.textContent = "AI is thinking…";
    messages.appendChild(typing);
    scrollBottom();
  } else if (!on && typing) {
    typing.remove();
    typing = null;
  }
}

async function refreshStats() {
  try {
    const r = await fetch("/api/stats");
    const d = await r.json();
    if (d.ok) {
      els.facts.textContent = (d.stats && d.stats.facts_learned) || Object.keys(d.facts || {}).length || 0;
      els.lessons.textContent = (d.stats && d.stats.qa_learned) || 0;
      els.traits.textContent = (d.stats && d.stats.traits_learned) || 0;
      els.words.textContent = (d.stats && d.stats.vocab_words) || 0;
    }
  } catch (e) {
    statusEl.textContent = "offline";
  }
}

async function sendMessage() {
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  addMessage(text, "me");
  setTyping(true);
  try {
    const r = await fetch("/api/respond", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const d = await r.json();
    addMessage(d.text || "…", "bot", d.learned);
    statusEl.textContent = d.learned ? "learning" : "online";
    refreshStats();
  } catch (e) {
    addMessage("Couldn't reach the AI server.", "bot");
    statusEl.textContent = "offline";
  } finally {
    setTyping(false);
  }
}

send.addEventListener("click", sendMessage);
input.addEventListener("keydown", (e) => { if (e.key === "Enter") sendMessage(); });

async function init() {
  try {
    const r = await fetch("/api/sync-status");
    const d = await r.json();
    statusEl.textContent = d.ok ? (d.has_changes ? "unsaved changes" : "online") : "offline";
  } catch (e) {
    statusEl.textContent = "offline";
  }
  refreshStats();
  setInterval(refreshStats, 5000);
}

document.getElementById("btnSync").addEventListener("click", async () => {
  const btn = document.getElementById("btnSync");
  btn.textContent = "Pushing…";
  try {
    const r = await fetch("/api/sync", { method: "POST" });
    const d = await r.json();
    btn.textContent = d.ok ? "Synced ✔" : "Sync failed";
    setTimeout(() => { btn.textContent = "Sync to GitHub"; }, 1500);
    statusEl.textContent = d.ok ? "online" : "offline";
  } catch (e) {
    btn.textContent = "Sync failed";
  }
});
document.getElementById("btnSave").addEventListener("click", async () => {
  const r = await fetch("/api/save", { method: "POST" });
  const d = await r.json();
  statusEl.textContent = d.ok ? "saved" : "error";
});
document.getElementById("btnReflect").addEventListener("click", async () => {
  const r = await fetch("/api/respond", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: "/reflect" }),
  });
  const d = await r.json();
  addMessage(d.text || "Memory tidied.", "bot", d.learned);
  statusEl.textContent = "online";
});

init();
