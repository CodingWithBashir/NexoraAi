# Nexora Components

Every screen is built from this one set. Pages must not re-style buttons, inputs or cards locally; they use the shared classes in `frontend/src/styles/components.css` or the Vue components below. Tokens are documented in `../design-system/README.md`.

## Shared CSS primitives (`components.css`)

| Class | Spec | States |
|---|---|---|
| `.btn` + `-primary` / `-secondary` / `-ghost` / `-danger`, sizes `-sm` (26px) / default (32px) / `-lg` (38px) | 6px radius, 13px/500, 14–15px icon with a 6px gap | hover, `:disabled` (45% opacity), `:focus-visible` (2px accent ring) |
| `.icon-btn` | 30px square (24px `-sm`), ghost | hover `--bg-hover`, `.active` |
| `.input` / `.select` / `.textarea` | 32px, `--bg-raised` fill, 1px border | focus: accent border + 3px `--accent-soft` ring |
| `.card` / `.card-header` / `.card-title` / `.card-body` | 12px radius, `--bg-elevated`, 1px border, no shadow | — |
| `.pill-{accent,success,warning,danger,info}` | 20px, full radius, soft fill + strong text | — |
| `.tag` | 18px, 4px radius, `--bg-raised` (labels like *Research*, *Code*) | — |
| `.chip` (+ `.count`) | 28px filter chip, full radius | hover, `.active` (raised fill, strong border) |
| `.list-row` | 36px, 8px radius | hover, `.selected` (accent-soft) |
| `.table` | 40px rows, 11px uppercase muted headers, hairline rows | row hover |
| `.setting-group` / `.setting-row` | A label and description on the left, the control on the right, divided by hairlines | — |
| `.field` | A label above the control, 6px gap, optional `.hint` | — |
| `.page` / `.page-header` | 1200px container with 32px side padding (16px on mobile) | — |
| `.cite` | 16px indigo superscript citation pill | `.hot` (filled accent) |
| `.section-label` | 11px uppercase, +0.06em, faint | — |
| `.prose` | Long-form markdown: 14px/1.65; tables, code and blockquote callout | — |

## UI components (`components/ui/`)

| Component | Props / model | Notes |
|---|---|---|
| `NxLogo` | `size=22`, `wordmark=false` | Inline SVG hexagon with the gradient; the only logo source |
| `NxToggle` | `v-model:boolean`, `label?`, `disabled?`, `size: 'sm'\|'md'` | `role="switch"` and `aria-checked` |
| `NxStatus` | `status`, `variant: 'icon'\|'pill'` | Maps every task/run status to one icon + tone: running (spinning ring, accent), awaiting_approval (warning triangle), completed / success (check, success), failed / error (x, danger), queued, paused, idle, denied, skipped |
| `NxTabs` | `tabs[{id,label,count?,to?}]`, `v-model` | Underline tabs. Router links when `to` is set |
| `NxProgress` | `value`, `tone: accent\|success\|warning\|danger\|gradient`, `height=4` | `role="progressbar"` |
| `NxEmpty` | `icon?`, `title`, `body?`, default slot for actions | Empty states |
| `PageHeader` | `title`, `subtitle?`, `icon?`; slots `badge`, `actions`, `tabs` | Standard page heading |
| `ToolIcon` | `kind` | Tool kind → lucide icon (search, browse, code, file, terminal, email, think…) |
| `FileIcon` | `type`, `size=16` | Colour-coded per file type |

## Layout (`components/layout/`)

| Component | Spec |
|---|---|
| `AppShell` | Owns the breakpoints (mobile <768, tablet <1180) and chooses the sidebar, rail or mobile top bar + tab bar. Handles ⌘K / Ctrl-K and Esc. Starts the live task simulation. |
| `AppSidebar` | 248px, or a 56px rail. Contains: logo and workspace menu, notifications bell with unread dot, collapse button; "New task" plus search; primary nav; *Intelligence* nav; *Recent tasks* with live status; Settings; user card with a theme toggle. |
| `CommandPalette` | 620px modal at 12vh. Shows grouped results (Tasks / Conversations / Files / Pages / Actions), keyboard navigation and a footer of hints. |
| `NotificationCenter` | 400px right drawer with All/Unread tabs. Approval notifications carry an inline **Review** action. |

## Agent components (`components/agent/`)

| Component | API | Spec |
|---|---|---|
| `PromptComposer` | `v-model:text`, `placeholder`, `size: md\|lg`, `showAgent`, `streaming`, `mode`, `modes`, `autofocus`; emits `submit({text, model, agent, attachments})` and `stop`; exposes `focus()` | 12–16px radius. Auto-growing textarea, then a toolbar: attach · Tools · Agent toggle · (mode pill) · spacer · mic · `ModelPicker` · round send/stop. Enter sends, Shift+Enter adds a newline. Attachments appear as removable chips. |
| `ModelPicker` | `placement: top\|bottom` | Pill button; a 300px menu grouped by tier showing the description and speed/quality hints. Backed by `stores/settings`. |
| `ChatMessage` | `message` | User: a right-aligned raised bubble, max 80%. Assistant: hexagon avatar, "Thought for Ns" chip, tool chips, markdown body, then copy / 👍 / 👎 / regenerate actions on hover. |
| `MarkdownView` | `source`, `streaming`, `hotCite`; emits `cite`, `cite-click` | Safe, dependency-free renderer (`composables/markdown.ts`) with syntax highlighting, tables and citation pills |
| `PlanCard` | `steps`, `planning` | Header "Plan n/m" with a progress bar and collapse control. Step states: done (check), running (spinner + *In progress* pill, highlighted row), pending (hollow), failed, skipped. A planning skeleton is shown while the plan is created. |
| `ExecutionTimeline` | `events`, `steps`, `selected`; emits `select` | Events grouped by plan step with a status dot. Each event is a chip (`ToolIcon` + label + mono detail) with a right-aligned time. Clicking an event scrubs the Computer panel. |
| `ApprovalCard` | `approval`; emits `approve`, `deny` | Amber-tinted card containing: title, plain-language description, tool name, risk pill, mono payload preview, "Always allow" checkbox, and **Approve / Edit / Deny** buttons. A policy footer explains why approval is needed. |
| `ComputerPanel` | `task`, `selectedEvent`; emits `close` | "Nexora Computer": a "Nexora is using <tool>" status line with a live dot; take-over / expand / close controls; Browser / Terminal / Editor / Files tabs; a replay bar (prev / pause / next, segmented gradient track, n/m, *live*). |
| `MockWebPage` | `site: pricing\|article\|search`, `highlight`, `cursor` | Original, fictional websites rendered in the sandboxed browser viewport (never screenshots). Shows an element-highlight label and an animated agent cursor. |
| `FilePreview` | `file` | Renders by type: PDF pages, DOCX document, XLSX/CSV grid with a formula bar and sheet tabs, PNG chart, Markdown and code. Includes an "Ask Nexora about this file" action. |

## Interaction states checklist

Every interactive element provides **default · hover · active/selected · focus-visible · disabled**. Async surfaces also provide **loading** (skeleton or spinner), **empty** (`NxEmpty`) and **error** (danger-soft card with retry).
