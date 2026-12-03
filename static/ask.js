/* The "Ask Aetherstar" chat box.

   Sends each question to /api/ask and shows the answer plus matching
   opportunity links. We keep the last few turns in `history` so follow-up
   questions make sense.
*/

"use strict";

const log = document.getElementById("chat-log");
const form = document.getElementById("chat-form");
const input = document.getElementById("chat-input");
const history = [];

function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]').content;
}

// Add a chat bubble. Text is set with textContent so nothing from the
// server is ever treated as HTML.
function addBubble(role, text) {
  const bubble = document.createElement("div");
  bubble.className = "bubble " + role;
  const paragraph = document.createElement("p");
  paragraph.textContent = text;
  bubble.appendChild(paragraph);
  log.appendChild(bubble);
  bubble.scrollIntoView({ block: "nearest" });
  return bubble;
}

function addResults(bubble, results) {
  if (results.length === 0) return;
  const list = document.createElement("ul");
  list.className = "chat-results";
  results.forEach((result) => {
    const item = document.createElement("li");

    const link = document.createElement("a");
    link.href = result.url;
    link.textContent = result.name;

    const detail = document.createElement("div");
    detail.className = "muted";
    detail.textContent =
      result.organization + " · " + result.type + " · " + result.deadline;

    item.append(link, detail);
    list.appendChild(item);
  });
  bubble.appendChild(list);
}

async function ask(message) {
  addBubble("user", message);
  const waiting = addBubble("assistant thinking", "Looking…");
  input.value = "";
  form.querySelector("button").disabled = true;

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken(),
      },
      body: JSON.stringify({ message, history }),
    });
    const data = await response.json();
    waiting.remove();

    if (!response.ok) {
      addBubble("assistant", data.error || "Something went wrong.");
      return;
    }
    const bubble = addBubble("assistant", data.reply);
    addResults(bubble, data.results);

    history.push({ role: "user", content: message });
    history.push({ role: "assistant", content: data.reply });
  } catch (error) {
    waiting.remove();
    addBubble("assistant", "I could not reach the server. Try again.");
  } finally {
    form.querySelector("button").disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (message) ask(message);
});

// Example chips fill the box and send immediately.
document.querySelectorAll("[data-example]").forEach((button) => {
  button.addEventListener("click", () => ask(button.textContent));
});
