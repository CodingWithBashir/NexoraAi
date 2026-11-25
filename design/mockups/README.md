# Nexora Screen Specs

Each `impl-*.png` here is a capture of the **real running Vue app**, not a drawing:
- Headless Chromium.
- Desktop 1440×900, tablet 1024×768, mobile 390×844.

Together with the concept mockups in `../references/original/`, they are the visual spec for each screen. The tables below give the layout measurements, type and states that the 6E workflow requires.

**Workflow followed for every screen:** reference inspected → concept mockup → layout dimensions → spacing and type → colours and states → Vue implementation → capture → compare against the concept → fix → re-capture at desktop, tablet and mobile.

Fixes made during the compare step (first capture pass):
- Files table: size and date cells wrapped → `white-space: nowrap` on all `.table td`.
- Mobile dashboard: cards overflowed horizontally → `minmax(0,1fr)` grid tracks; the task ID and progress bar are hidden below 760px.
- Tablet dashboard: half-width cards left holes → `grid-auto-flow: dense`, and full-width cards span `1 / -1`.
- Composer model pill wrapped on narrow screens → `nowrap` and tighter pills below 560px.
- AI diff panel had blank lines between rows, and Vue whitespace-condensing removed the indentation → rendered from a line array with `white-space: pre`.
- Approval and result cards: the gradient tint visibly banded behind code blocks → flat `color-mix()` tint.
- Automation editor: both branches were labelled "Yes", and the label backgrounds stretched into dark blocks → *Yes / No* labels with `align-self: flex-start`.
- Research source cards: the citation index wrapped onto its own line → the domain is truncated.
- Browser: the agent cursor floated in empty space → anchored to the target button. Feature ticks changed from a glyph to a lucide icon.

To regenerate the captures:
1. Run `npm run dev` in `frontend/`.
2. Run `node scripts/capture-mockups.mjs` from `frontend/`. Setup notes and the optional screen filter are in that script's header comment.

---

## Shell (all screens)

| Element | Desktop ≥1180 | Tablet 768–1179 | Mobile <768 |
|---|---|---|---|
| Navigation | 248px sidebar (`--bg`), collapsible to the 56px rail | 56px rail | 52px top bar + bottom tab bar (5 items); the sidebar opens as a drawer |
| Content | `--bg-canvas`, separated from the sidebar by a 1px `--border` | same | full width |
| Overlays | Command palette (620px), notifications drawer (400px) | same | full-width |

Captures: `responsive/impl-desktop-collapsed-sidebar.png`, `responsive/impl-tablet-*.png`, `responsive/impl-mobile-*.png`, `responsive/impl-mobile-nav-drawer.png`.

## Dashboard: `dashboard/`

- **Container**: max 1080px, centred.
- **Greeting**: `--text-3xl`/600 with a 14px muted subtitle.
- **Composer**: `size="lg"`, 16px radius, with a minimum of about 112px.
- **Capability chips**: 32px pills.
- **Approval banner**: 48px, `--warning-soft` fill with a warning border.
- **Card grid**: 3 columns with a 16px gap.
  - Active tasks spans 2 columns: 60px rows, a 120px progress bar and n/m.
  - System: 3 meters plus sandbox slots.
  - Recent activity spans 2 columns: a dot, a mono time, the message and an `NX-` tag.
  - Recent files.
- **Responsive**: 2 columns below 1080px (dense); 1 column below 760px.

## Chat: `chat/`

- **Conversation list**: 260px, grouped by recency, 32px rows.
- **Header**: 48px with the title, a model pill, Share and a menu.
- **Message column**: `--chat-max` 760px, with 28px between messages.
  - User bubble: `--bg-raised`, 16px radius, max 80% width.
  - Assistant: a 28px hexagon avatar, then the chips row, the 14px/1.65 body and the action row.
- **Composer**: docked at the bottom with a disclaimer line (11px, faint).
- **States**:
  - Empty: greeting plus 4 suggestion cards (`impl-chat-empty`).
  - Active (`impl-chat-active`).
  - Streaming: blinking caret, send turns into stop, the composer gets an accent ring (`impl-chat-streaming`).

## Tasks and execution: `tasks/`, `execution/`

**Tasks list**
- Header with filter chips (All / Running / Needs approval / Completed / Failed, each with a count).
- Groups in a fixed order: Needs approval → Running → Queued → Failed → Completed.
- 40px rows: ID (mono, 60px), status icon, title, tags, n/m, model, relative time.
- A 420px detail panel at ≥1180px; otherwise the full task view opens.
- Column widths: ID 54px, n/m 32px, model 104px, time 64px.

**Task detail**
- A rail layout split `46fr / 54fr` between the narrative pane and the Computer panel. The narrative content is capped at 720px. The narrative pane contains:
  - 56px header: back, title, status pill, Pause / Stop / Share.
  - The prompt bubble.
  - `PlanCard`.
  - `ExecutionTimeline`.
  - The steering composer.
- Below 1100px a Task / Computer segmented toggle shows one pane at a time.

**States**
- Planning: skeleton steps.
- Running: live dot plus spinner step (`impl-agent-execution-live`).
- Awaiting approval: amber `ApprovalCard` inline and in the tasks panel.
- Completed: a result card with summary and artifacts (`impl-task-completed`).
- Failed: a danger card with an error block, Retry and "Fix with Nexora" (`impl-task-failed`).

## Browser: `browser/`

- **Chrome**:
  - Tab strip: tabs 34px high, 120–200px wide.
  - Toolbar: 44px with back, forward, reload, the URL field (lock icon + mono URL), a "Nexora controlling" aqua pill, Take over, and a shield (permissions) button.
- **Viewport**: `MockWebPage` inside a 2px aqua border while the agent is in control. Element highlights carry an indigo label, and the agent cursor shows a "click" tag.
- **Activity panel**: right side panel. A "Highlight targets" toggle, then a 52px row per action (icon, verb, mono target, time). Future steps are dimmed.
- Below 1180px the activity panel becomes an overlay.

## Research: `research/`

- **Start state**: a centred hero, a composer with the *Deep research* pill, and a history list.
- **Report**:
  - 760px column with an H1 of `--text-3xl`.
  - A row of 5 source cards in a 5-column grid (78px high, the last one being "+N more"); 2 columns on mobile.
  - Report / Sources / Steps tabs.
  - The body as `.prose`, with a *Key finding* blockquote callout and `.cite` pills.
- **Sources panel**: 340px; cards show the domain dot, index, title, snippet and a relevance bar.
- **Cross-highlighting**: hovering a citation highlights the matching card and panel entry (`impl-research-report-citations`).
- Below 1280px the panel becomes an overlay.

## Files: `files/`

- **Toolbar**: breadcrumb, storage meter, New folder, Upload.
- **Filters**: search plus chips (All / Documents / Data / Generated by Nexora) and a list/grid toggle.
- **List view**: 40px rows with name, type, size, modified, and source (an indigo "Task NX-###" pill when the agent generated the file).
- **Grid view**: auto-fill tiles of at least 150px, with thumbnails.
- **Preview**: 480px panel (full-screen on mobile) showing the header meta and type-specific rendering:
  - PDF pages (`impl-files-pdf`).
  - DOCX (`impl-files-docx`).
  - Sheet grid with formula bar and tabs (`impl-files-spreadsheet`).
  - Image chart (`impl-files-grid-image`).

## Projects: `projects/`

- **List**: cards with language, file count, status and last update.
- **Workspace**:
  - Nexora rail (56px), then the project activity bar (44px), then the explorer (240px; clicking the active activity icon toggles it).
  - Editor: 36px tab strip, 28px breadcrumbs, 20px code lines with a gutter, and changed lines tinted in success-soft.
  - Bottom panel: Terminal / Output / Problems, 36% of the height (minimum 150px).
  - Status bar: 24px.
  - Nexora assistant panel on the right, with a diff card (+12 −3) and Apply / Reject.
- Captures: `impl-project-workspace`, `impl-project-git` (source control view).

## Memory: `memory/`

- **Overview**: stat cards (facts, sources, chunks, recall rate) and category usage bars.
- **Facts**: search plus category chips. 58px rows: category pill (colour per category), fact text, source/scope meta, confidence bar, toggle and menu. A 360px edit panel (textarea, category, scope, "Use in responses", Forget / Cancel / Save).
- **Knowledge base**: table of sources (type icon, docs, chunks, status pill, updated) and a drop zone.

## Tools: `tools/`

- **Directory**: auto-fill grid of cards, each at least 290px wide (3 columns at 1440px). Each card has a 32px icon tile, name, category, description, a 170px permission select with a status dot (auto = green, ask = amber, blocked = red), usage count and an enable toggle. Disabled cards drop to 60% opacity.
- **History**: a table with status chips, tool, action, task, duration and time.

## Automations: `automations/`

- **List**: 64px rows with name, trigger, last-run status, run count, next run and toggle; plus a template gallery.
- **Editor**:
  - Dot-grid canvas.
  - Node cards (340px wide; 30px icon tile, title, subtitle, kind label) joined by 2px connectors, with "+" insert buttons on hover.
  - The condition node branches into Yes / No.
  - The selected node gets an accent ring.
  - A right inspector (full-width up to 360px on mobile) and a run-history strip of 12px squares.

## Settings: `settings/`

- **Navigation**: 228px grouped nav (Account / Agent / Security / System); a select dropdown on mobile.
- **Content**: max 760px; sections use `.setting-group` with label + description on the left and the control on the right.
- **General**: profile, theme cards (Dark / Light / System with mini previews), behaviour toggles.
- **Models**: 2-column model cards (tier icon, default badge, speed/quality dot meters, cost, capability tags, Make default); configuration sliders (temperature, top-p, max tokens), reasoning segmented control, system prompt, API keys.
- **Security**: safeguard toggles, 2FA, session list, danger zone (red border).
- **Browser permissions**: behaviour toggles plus a per-site table (allow / ask / block).
- **Storage**: stacked usage bar with legend, retention selects, maintenance actions.
- **Diagnostics**: service health rows, a latency sparkline (SVG) and system info.
- **Activity logs**: level filter chips and a mono log grid (time · level · source · message · actor).

## Global surfaces: `identity/`

- Command palette (`impl-global-search`): grouped live results with keyboard navigation.
- Notification center (`impl-notification-center`).
- Light theme captures (`impl-light-*`, `dashboard/impl-dashboard-light`).
