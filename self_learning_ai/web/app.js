const messages = document.getElementById("messages");
const input = document.getElementById("input");
const send = document.getElementById("send");
const statusEl = document.getElementById("status");

function addMessage(text, who) {
  const div = document.createElement("div");
  div.className = `msg ${who}`;
  div.textContent = text;
  messages.appendChild(div);
  messages.scrollTop = messages.scrollHeight;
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
}
init();
