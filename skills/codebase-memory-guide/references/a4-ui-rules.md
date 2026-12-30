# Action A4 Web UI / CSS / Accessibility Checklist (Stack Addendum)

> Web frontend & CSS stack addendum loaded on demand by `coverage` (`references/scenarios/coverage.md`) when inspecting UI/CSS modules and by **Action A4** (`references/action-handoffs.md`). Non-frontend repositories skip this file. Always run graph denoising first so dead UI files are excluded from P0/P1 UI remediation.

## 1. Gamut, Polarity, Stepped Surfaces & Scroll Clearance
- Keep CSS colors within one palette gamut (avoid forbidden hues or raw utility gray/palette leaks like `bg-zinc-*` outside design tokens).
- Resolve `DESIGN.md` vs. code conflicts before editing CSS/DOM.
- Invert elevation polarity cleanly:
  - **Light mode**: higher elevation darker + shadow.
  - **Dark mode**: higher elevation lighter.
- Never nest rounded inner cards inside detail sections: use full-width stepped surfaces (slightly darker light-mode / slightly lighter dark-mode), hairline dividers, and explicit vertical spacing from adjacent action buttons.
- Set `:root` `scroll-padding-top` / `scroll-padding-bottom` to clear fixed shell bars.
- Verify both soft-gamut ceiling and WCAG AA floor (`>= 4.5:1` contrast, especially light `muted-foreground` / primary / destructive text).

## 2. CSS Scoping, Controls, Transient Feedback & Container Hierarchy
- Scope CSS selectors with direct-child (`>`) rather than bare descendant tags (`.scope span` / `div` / `button`) that bleed into UI primitives or Portals.
- Add `min-w-0` on `<fieldset>` and flex form wrappers to prevent mobile horizontal overflow.
- Use near-square radii for interactive buttons with border + shadow (light) or border + contrast (dark) and clear active states; reserve circle/pill for floating FABs/avatars, never on plain text.
- Minimize heavy outer rounded cards (prefer flat list + hairline dividers; merge per-state cards into unified state rows); use clean commercial sans-serif hierarchy without unrestrained heavy bold.
- Clamp floating dropdowns to trigger/viewport bounds.
- Use `<Select>` (with fallback option for legacy values) instead of free-text `<Input>` + sample `placeholder`s on finite standard sets (ISO currency, IANA time zone, locale).
- Open long-list row "View details" panels in a viewport `<Drawer>` / `<Dialog>` instead of rendering off-screen at page bottom.
- Standardize transient feedback on floating Toast (`showToast`), removing duplicate inline `role="status"` nodes only when `showToast` itself exposes `role="status"` / `aria-live="polite"`.
- Pair `<details>` / `<summary>` triggers with rotating `ChevronDown`, reserving `ChevronRight` exclusively for sub-route navigation.
- Update both semantic icon and text label together on multi-state toggles, and allow backdrop blank-area clicks to dismiss full-screen media viewers.

## 3. Accessibility, Label Parity, DOM Depth & Dead CSS
- Require `aria-label` / `aria-labelledby` / associated `<label for>` on form input controls (`scan_ui_elements.py --include-inputs` / `--inputs-only`: flag missing accessible labels, placeholder-only inputs, and `<Input>` finite-set candidates), `aria-label` / state attributes on icon-only or multi-state toggles, `alt` on `<img>`, `role="dialog"` + `aria-modal` on modals/drawers, and keyboard/role handlers on clickable elements (including flagging async/`fetch` handlers attached directly to non-`<button>` carriers such as `<a>`/`<img>`/`<i>` via `scan_ui_elements.py` `non_button_async_gaps`).
- Check responsive layout rules (avoid rigid fixed `width:` without breakpoints).
- Verify 1:1 parity between `<Link>` / card entry labels and destination route meta / top-bar titles, and eliminate duplicated H1/nav titles or decorative microcopy.
- Audit excessive JSX/HTML wrapper nesting depth (e.g., `> 6` layers or 3+ consecutive unstyled/non-semantic `<div>` wrappers) and unused CSS module classes / selectors (`dead CSS`).

## 4. Stack-Specialized Action A4 Routing Matrix

Auto-read `frontend_stack.recommended_a4_track` (and `has_shadcn`) from `scripts/check_preflight.py` before selecting downstream UI skills (if `null`—e.g., frontend lives in a monorepo subdir—re-run `check_preflight.py --repo <frontend_subdir>` or fall back to `A4-web`):

- **Framework / Platform Track (auto-routed by `recommended_a4_track`)**:
  - **`A4-react` (React / Next.js)**: `react-best-practices` + `composition-patterns` [+ `react-view-transitions` for React 19.3+ / Next.js transitions; + `shadcn` when `has_shadcn=true` / `components.json`].
  - **`A4-vue` (Vue 3 / Nuxt)**: `vue-antfu` (`vue` + `nuxt` / `pinia` / `unocss` as matched).
  - **`A4-web` (Vanilla HTML/CSS/JS or other web stacks)**: `modern-web-guidance` (`search` -> `retrieve` before authoring UI code to enforce native platform APIs and Baseline fallbacks).
  - **`A4-ext` (Chrome MV3 extension — `manifest.json`, `chrome.*`, `service_worker`, `side_panel`, `content_scripts`)**: `chrome-extensions` + `modern-web-guidance` (may pair with `A4-react` / `A4-vue`).
- **`A4-visual` (pick ONE primary workflow, orthogonal to framework track)**:
  - **`frontend-design`**: greenfield UI, visual overhaul, or landing/marketing showcase.
  - **`impeccable`**: existing product UI polish, critique, audit, harden, distill, or multi-surface refinement.
  - **`emil-design-eng`**: component micro-interactions, springs, easing & tactile polish (pass a concrete component target).
  - **Read-only palette / typography / chart lookup**: `ui-ux-pro-max` (its own `scripts/search.py`, read-only reference; never stack as a second primary workflow).
- **Compliance Audit Gate & Closure**: run `web-design-guidelines` (100+ offline Web Interface Guidelines) -> close with `simplify` + `no-comments` -> `impact`.
