/*
 * jinja-ui-kit behaviour for the modal, button and combobox macros.
 *
 * Every listener is delegated from `document`, so markup swapped in later
 * (htmx, innerHTML, ...) needs no per-element processing. Safe to include
 * more than once, and safe to load with `<script defer>` in <head>.
 */
(function juiKit() {
  "use strict";

  if (globalThis.__juiKit) return;
  globalThis.__juiKit = true;

  const MODAL = "[data-jui-modal]";

  // ---------------------------------------------------------------- Modal

  // Whether the last mousedown on each modal started on its backdrop.
  const pressedBackdrop = new WeakMap();
  // Dirty-guard state, keyed by overlay: `baseline` maps each control's key
  // to its value when first seen, `edited` holds controls that have fired
  // input/change since, and `observer` resets it all on a class change.
  const guard = new WeakMap();
  // Content panels that already swallow clicks.
  const swallowing = new WeakSet();

  function isModal(el) {
    return el instanceof Element && el.matches(MODAL);
  }

  // Nearest ancestor-or-self of `el` matching `selector`, or null if `el`
  // isn't an Element (e.g. a text node, or absent).
  function closestMatch(el, selector) {
    return el instanceof Element ? el.closest(selector) : null;
  }

  function sendCloseModal(modal) {
    modal.dispatchEvent(new CustomEvent("closeModal", { bubbles: true }));
  }

  function swallowClick(e) {
    e.stopPropagation();
  }

  function guardState(modal) {
    let state = guard.get(modal);
    if (state) return state;
    // Any class change (closing, or reopening) resets the state, so a
    // reopened modal starts clean.
    const observer = new MutationObserver(() => {
      clearDirty(modal);
    });
    observer.observe(modal, { attributes: true, attributeFilter: ["class"] });
    state = { baseline: new Map(), edited: new Set(), observer };
    guard.set(modal, state);
    return state;
  }

  function clearDirty(modal) {
    const state = guard.get(modal);
    if (!state) return;
    state.observer.disconnect();
    guard.delete(modal);
  }

  // The open, guarded modal whose edits `el` counts towards, or null if
  // `el` is a search box or sits under a `[data-jui-dirty-ignore]` in it.
  function trackingModal(el) {
    const modal = closestMatch(el, `${MODAL}[data-jui-dirty-guard]`);
    if (!modal || modal.classList.contains("hidden")) return null;
    if (el instanceof HTMLInputElement && el.type === "search") return null;
    const ignored = el.closest("[data-jui-dirty-ignore]");
    return ignored && modal.contains(ignored) ? null : modal;
  }

  // Whether `el` has a value `readValue` can compare.
  function isComparable(el) {
    return (
      (el instanceof HTMLInputElement && el.type !== "file") ||
      el instanceof HTMLSelectElement ||
      el instanceof HTMLTextAreaElement
    );
  }

  function isNamedRadio(el) {
    return (
      el instanceof HTMLInputElement && el.type === "radio" && Boolean(el.name)
    );
  }

  // The radios in `el`'s group: same name and form. A form's `elements`
  // also covers radios tied to it by a `form` attribute.
  function radioGroup(el, modal) {
    const scope = el.form ? el.form.elements : modal.querySelectorAll("input");
    return Array.prototype.filter.call(
      scope,
      (r) =>
        r instanceof HTMLInputElement &&
        r.type === "radio" &&
        r.name === el.name &&
        r.form === el.form,
    );
  }

  // A radio group shares one baseline, keyed by its first radio, so
  // A -> B -> A reads as unchanged.
  function baselineKey(el, modal) {
    return isNamedRadio(el) ? radioGroup(el, modal)[0] || el : el;
  }

  function readValue(el, modal) {
    if (el.type === "checkbox") return el.checked;
    if (el.type === "radio") {
      if (!isNamedRadio(el)) return el.checked ? el.value : null;
      const checked = radioGroup(el, modal).find((r) => r.checked);
      return checked ? checked.value : null;
    }
    if (el instanceof HTMLSelectElement && el.multiple) {
      return JSON.stringify(
        Array.prototype.map.call(el.selectedOptions, (o) => o.value),
      );
    }
    return el.value;
  }

  // Snapshot a control's value the first time it is focused or pressed
  // after the modal opens (or is marked clean), before the user edits it.
  function recordBaseline(el) {
    if (!isComparable(el)) return;
    const modal = trackingModal(el);
    if (!modal) return;
    const { baseline } = guardState(modal);
    const key = baselineKey(el, modal);
    if (!baseline.has(key)) baseline.set(key, readValue(el, modal));
  }

  // An edit counts unless its control is back at its baseline. Controls
  // with no comparable value, no baseline (an event dispatched by script
  // without a prior focus), or swapped out since the edit are assumed dirty.
  function isDirty(modal) {
    const state = guard.get(modal);
    if (!state) return false;
    for (const el of state.edited) {
      if (!el.isConnected || !isComparable(el)) return true;
      const key = baselineKey(el, modal);
      if (!state.baseline.has(key)) return true;
      if (readValue(el, modal) !== state.baseline.get(key)) return true;
    }
    return false;
  }

  document.addEventListener(
    "mousedown",
    (e) => {
      const modal = closestMatch(e.target, MODAL);
      if (modal) pressedBackdrop.set(modal, e.target === modal);
    },
    true,
  );

  document.addEventListener(
    "click",
    (e) => {
      if (!(e.target instanceof Element)) return;

      // Only a click whose mousedown also landed on the backdrop closes it,
      // so a drag from the content that ends outside does not.
      if (isModal(e.target)) {
        if (pressedBackdrop.get(e.target)) sendCloseModal(e.target);
        return;
      }

      const closer = e.target.closest("[data-jui-modal-close]");
      const modal = closer && closer.closest(MODAL);
      if (modal) sendCloseModal(modal);

      // Bound lazily on the content panel itself (a listener added to a node
      // the event has not reached yet still runs for this event), so clicks
      // reach their targets but stop bubbling past the panel.
      const content = e.target.closest("[data-jui-modal-content]");
      if (content && !swallowing.has(content)) {
        swallowing.add(content);
        content.addEventListener("click", swallowClick);
      }
    },
    true,
  );

  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    for (const modal of document.querySelectorAll(
      `${MODAL}[data-jui-keyboard-close]:not(.hidden)`,
    )) {
      sendCloseModal(modal);
    }
  });

  // Capture phase: runs before any listener on the modal or its ancestors
  // (e.g. `on closeModal from body`), so a cancelled close never reaches
  // them, and a close they observe has already happened.
  //
  // The event may target the overlay or anything inside it (htmx's
  // `HX-Trigger: closeModal` fires on the element that made the request,
  // typically a form in the modal); the innermost enclosing modal closes.
  document.addEventListener(
    "closeModal",
    (e) => {
      const modal = closestMatch(e.target, MODAL);
      if (!modal || modal.classList.contains("hidden")) return;
      if (
        "juiDirtyGuard" in modal.dataset &&
        isDirty(modal) &&
        !globalThis.confirm(modal.dataset.dirtyMessage)
      ) {
        e.preventDefault();
        e.stopImmediatePropagation();
        return;
      }
      modal.classList.add("hidden");
      modal.classList.remove("flex");
      clearDirty(modal);
    },
    true,
  );

  // Capture phase, so the snapshot precedes any edit. `pointerdown` covers
  // browsers (Safari) that don't focus checkboxes and radios on click; a
  // press on a label snapshots the control it toggles.
  function onApproach(e) {
    if (!(e.target instanceof Element)) return;
    recordBaseline(e.target);
    const label = e.target.closest("label");
    if (label && label.control) recordBaseline(label.control);
  }
  document.addEventListener("focusin", onApproach, true);
  document.addEventListener("pointerdown", onApproach, true);

  // Bubble phase, so a control that stops its input/change from
  // propagating (e.g. an auto-saving one) never marks the modal dirty.
  function onEdit(e) {
    const modal = trackingModal(e.target);
    if (modal) guardState(modal).edited.add(e.target);
  }
  document.addEventListener("input", onEdit);
  document.addEventListener("change", onEdit);

  // Re-snapshot the focused control at once: it won't fire `focusin`
  // again before the user's next edit.
  document.addEventListener(
    "markModalClean",
    (e) => {
      if (!isModal(e.target)) return;
      clearDirty(e.target);
      const active = document.activeElement;
      if (active && e.target.contains(active)) recordBaseline(active);
    },
    true,
  );

  // --------------------------------------------------------------- Button

  const GUARDED =
    "button[data-prevent-double-click], input[data-prevent-double-click]";

  // A repeat click while the form is submitting is swallowed entirely.
  document.addEventListener(
    "click",
    (e) => {
      const button = e.target instanceof Element && e.target.closest(GUARDED);
      if (
        button &&
        button.form &&
        button.form.classList.contains("is-submitting")
      ) {
        e.preventDefault();
        e.stopImmediatePropagation();
      }
    },
    true,
  );

  document.addEventListener(
    "submit",
    (e) => {
      const form = e.target;
      const buttons = Array.prototype.filter.call(form.elements, (el) =>
        el.matches(GUARDED),
      );
      if (buttons.length === 0) return;

      form.classList.add("is-submitting");
      // Disable after the submit has been handled, so the submitter's
      // name/value is still sent with the form.
      setTimeout(() => {
        for (const b of buttons) {
          b.disabled = true;
        }
        form.addEventListener(
          "htmx:after:request",
          () => {
            for (const b of buttons) {
              b.disabled = false;
            }
            form.classList.remove("is-submitting");
          },
          { once: true },
        );
      }, 0);
    },
    true,
  );

  // ------------------------------------------------------------- Combobox

  const COMBOBOX = "[data-jui-combobox]";
  const COMBOBOX_INPUT = "[data-jui-combobox-input]";
  const COMBOBOX_OPTION = "[data-jui-combobox-option]";

  // The combobox whose text box is `el`, or null.
  function comboboxOfInput(el) {
    return el instanceof Element && el.matches(COMBOBOX_INPUT)
      ? el.closest(COMBOBOX)
      : null;
  }

  function comboInput(root) {
    return root.querySelector(COMBOBOX_INPUT);
  }

  function comboPanel(root) {
    return root.querySelector("[data-jui-combobox-panel]");
  }

  function comboOptions(root) {
    return [...root.querySelectorAll(COMBOBOX_OPTION)];
  }

  function shownOptions(root) {
    return comboOptions(root).filter((option) => !option.hidden);
  }

  function optionRadio(option) {
    return option.querySelector("input[type=radio]");
  }

  function chosenOption(root) {
    return comboOptions(root).find((option) => optionRadio(option).checked);
  }

  function activeOption(root) {
    return root.querySelector(`${COMBOBOX_OPTION}[data-active]`);
  }

  function isExpanded(root) {
    return !comboPanel(root).hidden;
  }

  function setActive(root, option) {
    const previous = activeOption(root);
    if (previous) delete previous.dataset.active;
    const input = comboInput(root);
    if (!option) {
      input.removeAttribute("aria-activedescendant");
      return;
    }
    option.dataset.active = "";
    input.setAttribute("aria-activedescendant", option.id);
    option.scrollIntoView({ block: "nearest" });
  }

  function setExpanded(root, expanded) {
    comboInput(root).setAttribute("aria-expanded", String(expanded));
    comboPanel(root).hidden = !expanded;
    root.toggleAttribute("data-open", expanded);
  }

  // Gap in px between the text box and its list, and the viewport edge.
  const PANEL_GAP = 4;

  // The list is `position: fixed`, so a scrolling ancestor (a modal body)
  // can't clip it. It sits under the text box, or above it when there is
  // more room there, and shrinks to fit the viewport.
  function placePanel(root) {
    const panel = comboPanel(root);
    const box = comboInput(root).getBoundingClientRect();
    const below = globalThis.innerHeight - box.bottom - 2 * PANEL_GAP;
    const above = box.top - 2 * PANEL_GAP;
    panel.style.maxHeight = "";
    const up = panel.offsetHeight > below && above > below;
    const room = Math.max(up ? above : below, 0);
    if (panel.offsetHeight > room) panel.style.maxHeight = `${room}px`;
    panel.style.left = `${box.left}px`;
    panel.style.width = `${box.width}px`;
    panel.style.top = up
      ? `${box.top - PANEL_GAP - panel.offsetHeight}px`
      : `${box.bottom + PANEL_GAP}px`;
  }

  function placeOpenPanels() {
    for (const root of document.querySelectorAll(`${COMBOBOX}[data-open]`)) {
      placePanel(root);
    }
  }

  // Shows only the options whose label holds every typed word.
  function applyFilter(root, query) {
    const words = query.toLowerCase().split(/\s+/u).filter(Boolean);
    for (const option of comboOptions(root)) {
      const label = option.dataset.juiComboboxLabel.toLowerCase();
      option.hidden = !words.every((word) => label.includes(word));
    }
    root.querySelector("[data-jui-combobox-empty]").hidden =
      shownOptions(root).length > 0;
  }

  function openCombobox(root) {
    if (isExpanded(root) || comboInput(root).disabled) return;
    // Snapshot the radio group for an enclosing modal's dirty guard, so
    // choosing A, then B, then A again reads as unchanged.
    const options = comboOptions(root);
    if (options.length > 0) recordBaseline(optionRadio(options[0]));
    applyFilter(root, "");
    setExpanded(root, true);
    placePanel(root);
    setActive(root, chosenOption(root) || shownOptions(root)[0]);
  }

  // Closes the list and puts the chosen option's label back in the text box.
  function closeCombobox(root) {
    setActive(root, null);
    if (isExpanded(root)) setExpanded(root, false);
    const chosen = chosenOption(root);
    comboInput(root).value = chosen ? chosen.dataset.juiComboboxLabel : "";
  }

  function chooseOption(root, option) {
    const radio = optionRadio(option);
    if (!radio.checked && !radio.disabled) {
      radio.checked = true;
      for (const each of comboOptions(root)) {
        each.setAttribute("aria-selected", String(each === option));
      }
      radio.dispatchEvent(new Event("change", { bubbles: true }));
    }
    closeCombobox(root);
  }

  function moveActive(root, step) {
    const shown = shownOptions(root);
    if (shown.length === 0) return;
    const at = shown.indexOf(activeOption(root));
    const next =
      at === -1 ? 0 : Math.min(Math.max(at + step, 0), shown.length - 1);
    setActive(root, shown[next]);
  }

  function onComboboxArrow(root, e) {
    e.preventDefault();
    if (isExpanded(root)) moveActive(root, e.key === "ArrowDown" ? 1 : -1);
    else openCombobox(root);
  }

  // Enter on an open list picks the highlighted option; it never submits
  // the form.
  function onComboboxEnter(root, e) {
    if (!isExpanded(root)) return;
    e.preventDefault();
    const option = activeOption(root);
    if (option) chooseOption(root, option);
  }

  function onComboboxKey(root, e) {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      onComboboxArrow(root, e);
    } else if (e.key === "Enter") {
      onComboboxEnter(root, e);
    } else if (e.key === "Escape" && isExpanded(root)) {
      // Stopped here, so an enclosing kit modal stays open.
      e.stopPropagation();
      closeCombobox(root);
    } else if (e.key === "Tab") {
      closeCombobox(root);
    }
  }

  document.addEventListener("focusin", (e) => {
    const root = comboboxOfInput(e.target);
    if (!root) return;
    openCombobox(root);
    e.target.select();
  });

  document.addEventListener("input", (e) => {
    const root = comboboxOfInput(e.target);
    if (!root) return;
    openCombobox(root);
    applyFilter(root, e.target.value);
    placePanel(root);
    setActive(root, shownOptions(root)[0]);
  });

  // The text box's own `change` (on blur after typing) is noise: only a
  // new choice, on the radio, should reach the form.
  document.addEventListener(
    "change",
    (e) => {
      if (comboboxOfInput(e.target)) e.stopPropagation();
    },
    true,
  );

  // Capture phase, so Escape is stopped before the modal's listener sees it.
  document.addEventListener(
    "keydown",
    (e) => {
      const root = comboboxOfInput(e.target);
      if (root) onComboboxKey(root, e);
    },
    true,
  );

  // Pressing an option must not blur the text box, which would close the list.
  document.addEventListener(
    "mousedown",
    (e) => {
      if (closestMatch(e.target, `${COMBOBOX} [data-jui-combobox-panel]`)) {
        e.preventDefault();
      }
    },
    true,
  );

  // Capture phase: a kit modal stops bubbling clicks inside its content.
  document.addEventListener(
    "click",
    (e) => {
      const option = closestMatch(e.target, `${COMBOBOX} ${COMBOBOX_OPTION}`);
      if (option) {
        chooseOption(option.closest(COMBOBOX), option);
        return;
      }
      const root = comboboxOfInput(e.target);
      if (root) openCombobox(root);
    },
    true,
  );

  // Capture phase, for the same reason as `click`.
  document.addEventListener(
    "pointerdown",
    (e) => {
      for (const root of document.querySelectorAll(`${COMBOBOX}[data-open]`)) {
        if (!root.contains(e.target)) closeCombobox(root);
      }
    },
    true,
  );

  // Capture phase, as `scroll` doesn't bubble: an open list follows its
  // text box when the page or a scrolling ancestor moves.
  document.addEventListener(
    "scroll",
    (e) => {
      if (!closestMatch(e.target, "[data-jui-combobox-panel]")) {
        placeOpenPanels();
      }
    },
    true,
  );
  globalThis.addEventListener("resize", placeOpenPanels);

  document.addEventListener("focusout", (e) => {
    const root = comboboxOfInput(e.target);
    if (root && isExpanded(root)) closeCombobox(root);
  });
})();
