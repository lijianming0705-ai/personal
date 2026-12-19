import { t } from "./i18n.js";

function escapeHtml(str) {
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getLiveAnnouncer() {
  let el = document.getElementById("liveAnnouncer");
  if (!el) {
    el = document.createElement("div");
    el.id = "liveAnnouncer";
    el.setAttribute("aria-live", "polite");
    el.className = "visually-hidden";
    document.body.append(el);
  }
  return el;
}

export function announcePolite(message) {
  if (!message) return;
  if (typeof document.ariaNotify === "function") {
    try {
      document.ariaNotify(message);
      return;
    } catch {
      // Fallback to live region below
    }
  }
  const announcer = getLiveAnnouncer();
  announcer.textContent = "";
  window.setTimeout(() => {
    announcer.textContent = message;
  }, 50);
}

/* -------------------------------------------------------------------------
 * Native <dialog> Manager (showModal / close / closedby fallback / returnValue)
 * ------------------------------------------------------------------------- */
const dialogClosedCallbacks = new WeakMap();

export function initDialogs() {
  const supportsClosedBy = "closedBy" in HTMLDialogElement.prototype;
  const dialogs = document.querySelectorAll("dialog");

  for (const dialog of dialogs) {
    dialog.addEventListener("close", () => {
      const val = dialog.returnValue || "";
      dialog.returnValue = "";
      const cb = dialogClosedCallbacks.get(dialog);
      if (cb) cb(val);
      flushDeferredToasts();
    });

    if (!supportsClosedBy && dialog.getAttribute("closedby") === "any") {
      const outside = (e) => {
        const r = dialog.getBoundingClientRect();
        return (
          e.clientX < r.left ||
          e.clientX > r.right ||
          e.clientY < r.top ||
          e.clientY > r.bottom
        );
      };
      let pressedOutside = false;
      dialog.addEventListener("pointerdown", (e) => {
        pressedOutside = outside(e);
      });
      dialog.addEventListener("pointerup", (e) => {
        if (pressedOutside && outside(e)) {
          dialog.close("backdrop");
        }
        pressedOutside = false;
      });
    }
  }
}

export function openModal(dialogOrId, onClose = null) {
  const dialog =
    typeof dialogOrId === "string"
      ? document.getElementById(dialogOrId)
      : dialogOrId;
  if (!dialog || typeof dialog.showModal !== "function") return null;
  if (onClose) dialogClosedCallbacks.set(dialog, onClose);
  if (!dialog.open) {
    dialog.showModal();
  }
  return dialog;
}

export function closeModal(dialogOrId, returnValue = "") {
  const dialog =
    typeof dialogOrId === "string"
      ? document.getElementById(dialogOrId)
      : dialogOrId;
  if (!dialog) return;
  if (dialog.open) {
    dialog.close(returnValue);
  }
}

export function hasOpenModal() {
  return Boolean(document.querySelector("dialog[open]"));
}

/* -------------------------------------------------------------------------
 * Accessible Form Validation (:user-invalid + ARIA + Fallback)
 * ------------------------------------------------------------------------- */
const supportsUserInvalid =
  typeof CSS !== "undefined" &&
  typeof CSS.supports === "function" &&
  CSS.supports("selector(:user-invalid)");

const flagged = new WeakSet();
const announced = new WeakSet();
const fallbackDirty = new WeakMap();
let announceTimer = null;
let announcedField = null;

function linkError(el, shown) {
  const errorId = el.dataset.error;
  if (!errorId) return;
  const ids = (el.getAttribute("aria-describedby") || "")
    .split(/\s+/)
    .filter((id) => id && id !== errorId);
  if (shown) ids.push(errorId);
  if (ids.length) {
    el.setAttribute("aria-describedby", ids.join(" "));
  } else {
    el.removeAttribute("aria-describedby");
  }
}

function spokenText(node) {
  const copy = node.cloneNode(true);
  copy.querySelectorAll('[aria-hidden="true"]').forEach((n) => n.remove());
  copy.querySelectorAll('[role="img"][aria-label]').forEach((n) => {
    n.replaceWith(`${n.getAttribute("aria-label")}: `);
  });
  return copy.textContent.replace(/\s+/g, " ").trim();
}

function setFieldErrorText(el) {
  const errorId = el.dataset.error;
  if (!errorId) return;
  const errorEl = document.getElementById(errorId);
  if (!errorEl) return;
  const textSlot = errorEl.querySelector(".error-text") || errorEl;
  const v = el.validity;
  if (v.valueMissing) {
    textSlot.textContent = el.dataset.errRequired || t("validation.required");
  } else if (v.rangeUnderflow || v.rangeOverflow || v.stepMismatch) {
    textSlot.textContent = el.dataset.errRange || t("validation.range");
  } else if (v.customError && el.validationMessage) {
    textSlot.textContent = el.validationMessage;
  } else {
    textSlot.textContent = el.dataset.errInvalid || el.validationMessage || t("validation.invalid");
  }
}

function announceFieldError(el) {
  const errorId = el.dataset.error;
  if (!errorId) return;
  const errorEl = document.getElementById(errorId);
  if (!errorEl) return;
  const label = el.labels?.[0] ? `${spokenText(el.labels[0])}: ` : "";
  const msg = label + spokenText(errorEl);
  window.clearTimeout(announceTimer);
  const announcer = getLiveAnnouncer();
  announcer.textContent = "";
  announcedField = el;
  announceTimer = window.setTimeout(() => {
    announcer.textContent = msg;
  }, 500);
}

function isFieldUserInvalid(el) {
  if (!el.matches?.("input, select, textarea")) return false;
  if (supportsUserInvalid) {
    try {
      return el.matches(":user-invalid");
    } catch {
      // Fallback below
    }
  }
  const st = fallbackDirty.get(el);
  return Boolean(st && st.hasBlurred && !el.validity.valid);
}

export function syncFieldAria(el, announce = false, forceMark = false) {
  if (!el || !el.matches?.("input, select, textarea")) return true;

  if (forceMark) {
    fallbackDirty.set(el, { hasInteracted: true, hasBlurred: true });
  }

  let invalid = isFieldUserInvalid(el);
  if (forceMark && !el.validity.valid) {
    invalid = true;
    el.classList.add("user-invalid-fallback");
    el.classList.remove("user-valid-fallback");
  } else if (!supportsUserInvalid) {
    const st = fallbackDirty.get(el);
    if (st && st.hasBlurred) {
      el.classList.toggle("user-invalid-fallback", !el.validity.valid);
      el.classList.toggle("user-valid-fallback", el.validity.valid);
    }
  } else if (el.validity.valid) {
    el.classList.remove("user-invalid-fallback");
  }

  if (invalid) {
    setFieldErrorText(el);
    if (announce && !announced.has(el)) {
      announceFieldError(el);
      announced.add(el);
    }
    el.setAttribute("aria-invalid", "true");
    linkError(el, true);
    flagged.add(el);
    return false;
  }

  if (flagged.has(el) || el.getAttribute("aria-invalid") !== "true") {
    el.setAttribute("aria-invalid", "false");
    linkError(el, false);
    flagged.delete(el);
    announced.delete(el);
    if (announcedField === el) {
      window.clearTimeout(announceTimer);
      getLiveAnnouncer().textContent = "";
    }
  }
  return true;
}

export function resetFormValidation(form) {
  if (!form) return;
  for (const el of form.elements) {
    if (!el.matches?.("input, select, textarea")) continue;
    el.setCustomValidity("");
    fallbackDirty.delete(el);
    flagged.delete(el);
    announced.delete(el);
    el.classList.remove("user-invalid-fallback", "user-valid-fallback");
    el.setAttribute("aria-invalid", "false");
    linkError(el, false);
  }
}

export function validateFormAccessible(form) {
  if (!form) return false;
  let firstInvalid = null;
  for (const el of form.elements) {
    if (!el.matches?.("input, select, textarea")) continue;
    const valid = el.checkValidity();
    if (!valid) {
      syncFieldAria(el, false, true);
      if (!firstInvalid) firstInvalid = el;
    } else {
      syncFieldAria(el, false, false);
    }
  }
  if (firstInvalid) {
    firstInvalid.focus();
    announceFieldError(firstInvalid);
    return false;
  }
  return true;
}

export function initAccessibleForms() {
  document.querySelectorAll("input, select, textarea").forEach((el) => {
    if (!el.hasAttribute("aria-invalid")) {
      el.setAttribute("aria-invalid", "false");
    }
  });

  document.addEventListener(
    "blur",
    (e) => {
      const target = e.target;
      if (!target.matches?.("input, select, textarea")) return;
      const st = fallbackDirty.get(target) || { hasInteracted: false, hasBlurred: false };
      st.hasBlurred = true;
      fallbackDirty.set(target, st);
      syncFieldAria(target, true, false);
    },
    true
  );

  document.addEventListener("input", (e) => {
    const target = e.target;
    if (!target.matches?.("input, select, textarea")) return;
    target.setCustomValidity("");
    const st = fallbackDirty.get(target) || { hasInteracted: false, hasBlurred: false };
    st.hasInteracted = true;
    fallbackDirty.set(target, st);
    if (target.hasAttribute("aria-invalid")) {
      syncFieldAria(target, false, false);
    }
  });

  document.addEventListener(
    "change",
    (e) => {
      const target = e.target;
      if (!target.matches?.("input, select, textarea")) return;
      const st = fallbackDirty.get(target) || { hasInteracted: false, hasBlurred: false };
      st.hasInteracted = true;
      fallbackDirty.set(target, st);
      syncFieldAria(target, true, false);
    },
    true
  );

  document.addEventListener(
    "invalid",
    (e) => {
      const target = e.target;
      if (!target.matches?.("input, select, textarea")) return;
      announced.add(target);
      syncFieldAria(target, false, true);
    },
    true
  );

  document.addEventListener(
    "reset",
    (e) => {
      window.setTimeout(() => resetFormValidation(e.target));
    },
    true
  );
}

/* -------------------------------------------------------------------------
 * Persistent Toast Notifications (popover="manual" + fixed fallback)
 * ------------------------------------------------------------------------- */
const supportsPopover =
  typeof HTMLElement !== "undefined" &&
  Object.hasOwn(HTMLElement.prototype, "popover");

const deferredToasts = [];
let toastCounter = 0;

function repositionToasts() {
  const region = document.getElementById("toastRegion");
  if (!region) return;
  const items = Array.from(region.querySelectorAll(".toast-item"));
  let offset = 0;
  for (let i = items.length - 1; i >= 0; i -= 1) {
    const item = items[i];
    item.style.setProperty("--toast-offset", `${offset}px`);
    const height = item.getBoundingClientRect().height || 44;
    offset += Math.round(height) + 8;
  }
}

function flushDeferredToasts() {
  if (hasOpenModal()) return;
  while (deferredToasts.length) {
    const next = deferredToasts.shift();
    showToast(next.message, next.kind, next.options);
  }
}

function dismissToast(toastEl) {
  if (!toastEl || !toastEl.isConnected) return;
  const region = document.getElementById("toastRegion");
  const hadFocus = toastEl.contains(document.activeElement);
  const previousFocus = toastEl._triggerEl || null;

  const remaining = region
    ? Array.from(region.querySelectorAll(".toast-item")).filter((n) => n !== toastEl)
    : [];

  if (supportsPopover && typeof toastEl.hidePopover === "function") {
    try {
      if (toastEl.matches(":popover-open")) {
        toastEl.hidePopover();
      }
    } catch {
      // Ignore if already hidden
    }
  }
  toastEl.remove();
  repositionToasts();

  if (hadFocus) {
    if (remaining.length) {
      const nextBtn = remaining[0].querySelector(".toast-close");
      if (nextBtn) nextBtn.focus();
    } else if (previousFocus && previousFocus.isConnected && typeof previousFocus.focus === "function") {
      previousFocus.focus();
    }
  }
}

export function showToast(message, kind = "info", options = {}) {
  if (!message) return null;
  if (hasOpenModal() && !options.allowBehindModal) {
    deferredToasts.push({ message, kind, options });
    return null;
  }

  const region = document.getElementById("toastRegion");
  if (!region) return null;

  toastCounter += 1;
  const id = `toast-item-${toastCounter}`;
  const toast = document.createElement("div");
  toast.id = id;
  toast.className = `toast-item toast-${kind}`;
  if (supportsPopover) {
    toast.setAttribute("popover", "manual");
  }
  toast._triggerEl = document.activeElement;

  const iconSymbol =
    kind === "success" ? "✓" : kind === "error" ? "!" : kind === "warning" ? "▲" : "i";

  toast.innerHTML = `
    <span class="toast-icon" aria-hidden="true">${iconSymbol}</span>
    <span class="toast-msg">${escapeHtml(message)}</span>
    <button
      type="button"
      class="toast-close"
      popovertarget="${id}"
      popovertargetaction="hide"
      aria-label="${escapeHtml(t("dialog.close"))}"
    >×</button>
  `;

  region.append(toast);

  const closeBtn = toast.querySelector(".toast-close");
  closeBtn.addEventListener("click", () => {
    dismissToast(toast);
  });

  if (supportsPopover && typeof toast.showPopover === "function") {
    try {
      toast.showPopover();
    } catch {
      // Keep visible via CSS fallback
    }
  }

  repositionToasts();
  announcePolite(message);

  const timeoutMs = options.persistent ? 0 : (options.durationMs ?? 5500);
  if (timeoutMs > 0) {
    const scheduleHide = () => {
      toast._timer = window.setTimeout(() => {
        if (toast.contains(document.activeElement)) {
          toast.addEventListener("focusout", () => {
            window.setTimeout(() => {
              if (!toast.contains(document.activeElement)) dismissToast(toast);
            }, 350);
          }, { once: true });
          return;
        }
        dismissToast(toast);
      }, timeoutMs);
    };
    scheduleHide();
  }

  return toast;
}
