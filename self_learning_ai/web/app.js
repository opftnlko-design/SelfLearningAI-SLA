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

function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function addMessage(text, who) {
  const div = document.createElement("div");
  div.className = `msg ${who}`;
  div.textContent = text;
  messages.appendChild(div);
  scrollBottom();
}

function scrollBottom() { messages.scrollTop = messages.scrollHeight; }

function setTyping(on) {
  // typing indicator removed for a clean look
}

async function refreshStats() {
  try {
    const r = await fetch("/api/stats");
    const d = await r.json();
    if (d.ok) {
      const s = d.stats || {};
      els.facts.textContent = s.facts_count || 0;
      els.lessons.textContent = s.lessons_count || 0;
      els.traits.textContent = s.traits_count || 0;
      els.words.textContent = s.vocab_words || 0;
      if (d.name) els.botname.textContent = d.name;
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
  try {
    const r = await fetch("/api/respond", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const d = await r.json();
    addMessage(d.text || "…", "bot");
    statusEl.textContent = "online";
    refreshStats();
  } catch (e) {
    addMessage("Couldn't reach the server.", "bot");
    statusEl.textContent = "offline";
  }
}

send.addEventListener("click", sendMessage);
input.addEventListener("keydown", (e) => { if (e.key === "Enter") sendMessage(); });

async function init() {
  try {
    const r = await fetch("/api/sync-status");
    const d = await r.json();
    statusEl.textContent = d.ok ? "online" : "offline";
  } catch (e) {
    statusEl.textContent = "offline";
  }
  refreshStats();
  setInterval(refreshStats, 5000);
}

document.getElementById("btnSync").addEventListener("click", async () => {
  const btn = document.getElementById("btnSync");
  btn.textContent = "Saving…";
  try {
    const r = await fetch("/api/sync", { method: "POST" });
    const d = await r.json();
    btn.textContent = d.ok ? "Saved ✔" : "Save failed";
    setTimeout(() => { btn.textContent = "Save to GitHub"; }, 1200);
    statusEl.textContent = d.ok ? "online" : "offline";
  } catch (e) {
    btn.textContent = "Save failed";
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
  addMessage(d.text || "Memory tidied.", "bot");
  statusEl.textContent = "online";
});

init();
