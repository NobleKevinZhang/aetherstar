/* Live word counter and autosave for application prompts.

   Each prompt on the page looks like:
     <section class="prompt" data-id="12" data-limit="250"> ... </section>

   For every prompt we:
     - count words and characters as the student types
     - show how close they are to the word limit
     - save the draft to the server shortly after they stop typing
     - let them load a .txt file into the box
*/

"use strict";

const SAVE_DELAY_MS = 800;
const NEAR_LIMIT = 0.9; // turn the counter amber at 90% of the limit

// The same rule as helpers.word_count() in Python: split on whitespace.
function countWords(text) {
  const trimmed = text.trim();
  return trimmed === "" ? 0 : trimmed.split(/\s+/).length;
}

function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]').content;
}

// The page gives us /api/prompts/0; swap the 0 for the real prompt id.
const API_TEMPLATE = document.getElementById("prompts")?.dataset.api ?? "";

function updateTotal() {
  let total = 0;
  document.querySelectorAll(".prompt textarea").forEach((box) => {
    total += countWords(box.value);
  });
  const target = document.querySelector("[data-total]");
  if (target) target.textContent = total;
}

function setupPrompt(section) {
  const box = section.querySelector("textarea");
  const wordsLabel = section.querySelector("[data-words]");
  const charsLabel = section.querySelector("[data-chars]");
  const stateLabel = section.querySelector("[data-state]");
  const counter = section.querySelector(".counter");
  const meter = section.querySelector(".meter");
  const fill = section.querySelector(".meter-fill");
  const limit = parseInt(section.dataset.limit, 10) || null;
  const id = section.dataset.id;
  let timer = null;

  // Recalculate everything that depends on the text.
  function refresh() {
    const words = countWords(box.value);
    wordsLabel.textContent = words;
    charsLabel.textContent = box.value.length;

    if (limit) {
      const share = words / limit;
      counter.classList.toggle("over", words > limit);
      counter.classList.toggle("near", words <= limit && share >= NEAR_LIMIT);
      fill.style.width = Math.min(100, share * 100) + "%";
      meter.setAttribute("aria-valuenow", Math.min(words, limit));
    }
    updateTotal();
  }

  async function save() {
    stateLabel.textContent = "Saving…";
    try {
      const response = await fetch(API_TEMPLATE.replace(/0$/, id), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken(),
        },
        body: JSON.stringify({ response: box.value }),
      });
      if (!response.ok) throw new Error("Save failed");
      stateLabel.textContent = "Saved";
    } catch (error) {
      stateLabel.textContent = "Not saved. Check your connection.";
    }
  }

  box.addEventListener("input", () => {
    refresh();
    stateLabel.textContent = "Unsaved changes";
    clearTimeout(timer);
    timer = setTimeout(save, SAVE_DELAY_MS);
  });

  // Upload a .txt file into the box.
  section.querySelector("[data-upload]")?.addEventListener("change", (event) => {
    const file = event.target.files[0];
    if (!file) return;
    if (box.value.trim() !== "" &&
        !window.confirm("Replace what you have written with this file?")) {
      event.target.value = "";
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      box.value = reader.result;
      box.dispatchEvent(new Event("input")); // reuse the typing code path
    };
    reader.readAsText(file);
    event.target.value = "";
  });

  // Copy the response to the clipboard.
  const copyButton = section.querySelector("[data-copy-text]");
  copyButton?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(box.value);
      copyButton.textContent = "Copied ✓";
    } catch (error) {
      box.select();
      copyButton.textContent = "Press Ctrl+C";
    }
    setTimeout(() => { copyButton.textContent = "Copy text"; }, 2000);
  });

  refresh();
}

document.querySelectorAll(".prompt").forEach(setupPrompt);

// Save anything still waiting if the student closes the tab quickly.
window.addEventListener("pagehide", () => {
  document.querySelectorAll(".prompt").forEach((section) => {
    const state = section.querySelector("[data-state]");
    if (state && state.textContent === "Unsaved changes") {
      const box = section.querySelector("textarea");
      // sendBeacon cannot set headers, so fall back to a keepalive fetch.
      fetch(API_TEMPLATE.replace(/0$/, section.dataset.id), {
        method: "POST",
        keepalive: true,
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken(),
        },
        body: JSON.stringify({ response: box.value }),
      });
    }
  });
});
