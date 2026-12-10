# Changelog

## 0.6.0

- New multiselect option `closeOnSelect`: the list closes after each tick or "Select all", the search clears and focus stays in the field, so typing or ArrowDown reopens it for the next pick. Multi-selection is kept. It is off by default, and the multiselect behaves as before when it isn't set. Update `jinja-ui-kit.js` along with the templates.

## 0.5.0

- New **combobox** component (`components/combobox/macro.html`): a searchable single-choice picker for long lists. Options carry `text` and an optional `meta`; typing filters on both, and the closed text box shows the chosen "text · meta". It posts a normal form value through a hidden radio, needs the kit's JS, and works when swapped in by htmx and inside a modal. See "Combobox" in the README.
- If you shadow `theme.html`, copy in the new `combobox_*` keys (`combobox_input`, `combobox_input_border_neutral`, `combobox_input_border_error`, `combobox_popover`, `combobox_chevron`, `combobox_panel`, `combobox_option`, `combobox_option_text`, `combobox_option_meta`, `combobox_empty`); a missing key renders as no classes.
- New **multiselect** component (`components/multiselect/macro.html`): chosen items as removable chips in a field that opens a list of checkboxes, optionally grouped, with an optional inline search box (`filter`), per-group "Select all", "No matches", and keyboard support. It posts plain checkbox values and works inside a modal (clicking elsewhere in the modal closes the list; Escape closes the list before the modal). Its behaviour is in the kit's JS, so include `jinja-ui-kit.js` on pages that use it. See "Multiselect" in the README.
- If you shadow `theme.html`, also copy in the new `multiselect_*` keys, or the multiselect renders unstyled.
- Rebuilt `jinja-ui-kit.min.css` with the combobox and multiselect classes.

## 0.4.0

- Textareas no longer default to a monospace font; they inherit the body font like inputs. To keep monospace, add `font-mono` via `params.classes` or a shadowed `theme.html` in a Tailwind build; the pre-compiled `jinja-ui-kit.min.css` no longer includes `.font-mono`.

## 0.3.2

- Fix: on mobile browsers, modals (especially `size: 'fullscreen'`) no longer grow taller than the visible screen while the address bar is showing, which pushed the header and footer off-screen. Panel heights now use `dvh`, with a `vh` fallback for browsers without `dvh` support.
- Modal dirty guard (`enableDirtyGuard`) now compares values: a modal is dirty only while an edited control differs from its value when first focused since the modal opened or was last marked clean, so reverting an edit no longer prompts.
- Modal dirty guard listens for `input`/`change` in the bubble phase, so a control that stops its events propagating (e.g. an auto-saving one using hyperscript's `halt bubbling`) no longer marks the modal dirty. Non-bubbling synthetic `input`/`change` events no longer mark it dirty either.
- New `data-jui-dirty-ignore` attribute: edits to a control carrying it, or inside an element in the modal carrying it, never mark the modal dirty.
- Search inputs (`type="search"`) are ignored by the dirty guard.

## 0.3.1

- Fix: a `closeModal` event dispatched on any element inside a modal (e.g. a form whose htmx response sets `HX-Trigger: closeModal`) closes the innermost enclosing modal again, as it did in 0.2.0. In 0.3.0 only an event targeting the overlay itself did.

## 0.3.0

- Modal and button behaviour moved from hyperscript to the kit's delegated JS; see "Upgrading to 0.3" in the README.
