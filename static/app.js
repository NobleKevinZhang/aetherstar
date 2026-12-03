/* Small helpers used on every page.

   1. Filters: submit the form when a dropdown or checkbox changes.
   2. Copy buttons: <button data-copy="#some-input">
   3. Confirmation: <form data-confirm="Are you sure?"> asks before sending.
*/

"use strict";

// 1. Auto-submit filters ----------------------------------------------------
document.querySelectorAll("form[data-autosubmit]").forEach((form) => {
  form.querySelectorAll("select, input[type=checkbox]").forEach((control) => {
    control.addEventListener("change", () => form.requestSubmit());
  });
});

// 2. Copy to clipboard ------------------------------------------------------
document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const source = document.querySelector(button.dataset.copy);
    if (!source) return;
    try {
      await navigator.clipboard.writeText(source.value);
      button.textContent = "Copied ✓";
    } catch (error) {
      // Clipboard blocked: select the text so the person can copy by hand.
      source.select();
      button.textContent = "Press Ctrl+C";
    }
    setTimeout(() => { button.textContent = "Copy"; }, 2000);
  });
});

// 3. Ask before destructive actions -----------------------------------------
document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) {
      event.preventDefault();
    }
  });
});
