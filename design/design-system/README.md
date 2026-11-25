# Nexora Design System

There is one design system for every Nexora screen.
- **Code is the source of truth**: `frontend/src/styles/tokens.css` (tokens), `base.css` (reset, utilities, motion) and `components.css` (shared primitives).
- This document explains the *why*, and which reference each decision was adapted from. See `../REFERENCE_INDEX.md`.

## 1. Identity

| | |
|---|---|
| Name | **Nexora** (wordmark set in Inter 600, −0.01em tracking) |
| Mark | A hexagon formed by interlocking strokes, filled with the brand gradient (`NxLogo.vue`, inline SVG with no external asset) |
| Personality | Calm, precise, trustworthy, and transparent about what the agent is doing |
| Brand gradient | `--nx-gradient`: `#6E7BFF → #3CE0C8` at 135°. Used **sparingly**: the logo, avatar, progress fills, replay bar and live indicators. Never on large surfaces. |

How Nexora stays distinct from the references:
- It uses an indigo + aqua pair rather than black/white (ChatGPT), purple (Linear), teal (Perplexity) or blue (VS Code).
- The hexagon mark is used both as the assistant avatar and as the "agent is acting" marker.
- The task-plus-computer split is *plan-first*: a `PlanCard` sits above a timeline grouped by step.

## 2. Colour

Dark is the default. Light is a first-class theme, not an inversion. Both are defined with the same semantic token names, so components never branch on theme.

| Token | Dark | Light | Use |
|---|---|---|---|
| `--bg` | `#0E0F13` | `#F6F7F9` | App chrome, sidebar |
| `--bg-canvas` | `#121318` | `#FFFFFF` | Main content |
| `--bg-elevated` | `#17181E` | `#FFFFFF` | Cards, panels |
| `--bg-raised` | `#1C1E25` | `#F3F4F6` | Inputs, user bubbles, chips |
| `--bg-inset` | `#0B0C0F` | `#F7F8FA` | Code, terminal, previews |
| `--border` / `-subtle` / `-strong` | `#24262E` / `#1C1E24` / `#32353F` | `#E4E6EB` / `#EEF0F3` / `#D3D6DD` | Hairlines (always 1px) |
| `--text` / `-secondary` / `-muted` / `-faint` | `#E8E9ED` / `#B4B7C0` / `#8A8F98` / `#5E636E` | `#16181D` / `#3E434D` / `#6B7180` / `#9AA0AC` | 4-step text ramp |
| `--accent` | `#6E7BFF` | `#5A67F2` | Primary actions, selection, citations |
| `--success` | `#3CCB7F` | `#1F9D5C` | Completed, healthy, auto-allowed |
| `--warning` | `#F5B544` | `#C27D0E` | Needs approval, degraded |
| `--danger` | `#F2555A` | `#D93A40` | Failed, blocked, destructive |
| `--info` | `#4CB3FF` | `#1A7FD1` | Neutral system information |

Every status colour has a `*-soft` companion (13% alpha dark, 10% light) for pill and banner backgrounds.

**Rules**
- **Colour carries status, not decoration.** This follows Linear's discipline: rows are monochrome until something needs attention.
- **Amber always means "a human is needed".** Approval cards, banners, sidebar status and notification icons all share `--warning`.
- **Indigo means "you can act" or "selected".** Aqua means "the agent is live" (the live dot and the browser control border).
- Text on accent is always `--on-accent` (#fff). The body text pairs pass WCAG AA on their canvases.

Theme selection:
- `ui.themePref` is `'dark' | 'light' | 'system'`; `system` follows `prefers-color-scheme` live.
- The preference is persisted in `localStorage['nexora.theme']`.
- An inline script in `index.html` applies it before first paint, so there is no flash.

## 3. Typography

| Token | Size | Use |
|---|---|---|
| `--text-2xs` | 11px | Meta, keyboard hints, section labels (uppercase, +0.06em) |
| `--text-xs` | 12px | Secondary row text, chips, tags |
| `--text-sm` | **13px** | **Default UI size**: navigation, rows, settings (Linear-style density) |
| `--text-md` | 14px | Chat and report body |
| `--text-lg` | 16px | Card titles, H3 |
| `--text-xl` | 20px | Page titles |
| `--text-2xl` / `--text-3xl` | 24 / 30px | Mobile hero / dashboard greeting, research H1 |

- Sans: **Inter Variable** (self-hosted via `@fontsource-variable/inter`). Mono: **JetBrains Mono Variable**.
- Mono is used for IDs (`NX-148`), timestamps in logs, URLs inside tool chips, code, terminals and tool names (`email.send`).
- Numbers in tables and meters use the `.tabular` utility (`font-variant-numeric: tabular-nums`).
- Line heights: 1.25 for headings, 1.5 for UI and 1.65 for long-form (`.prose`).

## 4. Spacing, radius, elevation

- **4px grid**: `--sp-1…--sp-12` = 4, 8, 12, 16, 20, 24, 32, 40, 48.
- **Radius**:
  - `--r-xs` 4: tags.
  - `--r-sm` 6: buttons, inputs.
  - `--r-md` 8: rows, chips.
  - `--r-lg` 12: cards, composer.
  - `--r-xl` 16: large composer, modals.
  - `--r-full`: pills and avatars.
- **Elevation is borders first.** Cards use a 1px border with no shadow.
  - `--shadow-md` is for popovers (model picker, menus).
  - `--shadow-lg` is for the modal layer (command palette, notification drawer, mobile nav).
  - The modal scrim is `--scrim` with a 2px backdrop blur.

## 5. Layout

| Token / element | Value | Notes |
|---|---|---|
| `--sidebar-w` | 248px | Full sidebar (Linear-derived) |
| `--sidebar-rail-w` | 56px | Icon rail. Used at tablet width, when the user collapses the sidebar, and in "bare" routes (task detail, project workspace) to give the work area maximum room. |
| `--topbar-h` | 48px | View headers |
| `--row-h` / `-compact` | 36 / 30px | List rows / dense tables |
| `--chat-max` | 760px | Reading column for chat and research |
| `--content-max` | 1200px | Page container (`.page`) |
| Detail panels | 340–480px | Tasks 420, Research sources 340, Files preview 480, Memory editor 360, Automation inspector 340 |

## 6. Motion

Durations are `--dur-fast` 120ms (hover), `--dur` 180ms (panels) and `--dur-slow` 280ms (drawers), with easing `--ease` = `cubic-bezier(.2,.8,.2,1)`.

| Keyframe | Meaning |
|---|---|
| `nx-spin` | A running step or task (status ring) |
| `nx-pulse` | The live indicator, or a pending approval |
| `nx-blink` | The streaming caret |
| `nx-fade-up` | A new message or timeline event entering |
| `nx-shimmer` | Skeleton / thinking |

`prefers-reduced-motion: reduce` disables all of these (see `base.css`).

## 7. Responsive breakpoints

| Range | Name | Shell behaviour (`AppShell.vue`) |
|---|---|---|
| `< 768px` | **Mobile** | Top bar (menu · logo · search · notifications) plus a bottom tab bar (Home, Chat, Tasks, Files, More). The full sidebar opens as a drawer. Detail panels become full-screen overlays. Task detail gets a **Task / Computer** segmented toggle. |
| `768–1179px` | **Tablet** | 56px rail. Two-pane views keep one pane and open the other as an overlay. Research sources become a slide-over below 1280px. |
| `≥ 1180px` | **Desktop** | Full 248px sidebar (collapsible). Three-column layouts allowed (list · content · detail). |

## 8. Iconography

- **lucide-vue-next** throughout, imported by name (tree-shaken).
- Sizes: 14px in chips and buttons (`btn-sm`), 15–16px in nav and buttons, 18px in empty states. Stroke is 2 (the lucide default).
- Tool-specific icons are mapped in `ToolIcon.vue`; file-type icons with colour coding are in `FileIcon.vue` (PDF red, Word blue, sheet green, image violet, code amber).

## 9. Voice & content

- Sentence case everywhere ("New task", not "New Task").
- The agent speaks in first person and in present tense while acting ("Browsing deskly.io/pricing"), and in past tense in history.
- Approval copy always states **what** will happen, **to whom**, and **why it needs approval** (the policy line).
- Example data uses fictional companies (Deskly, Supportly, HelpHub, Ticketo) and a fictional persona (Bashir). It never uses real brands.
