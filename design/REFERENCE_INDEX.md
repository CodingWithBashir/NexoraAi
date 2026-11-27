# Nexora — Reference Index

This index records every external design reference used for Nexora AI, how it was inspected, which patterns were taken from it, and which original Nexora artefact replaces it.

**Ground rules**
- External screenshots in `references/external/` are **design-time study material only**.
- They are never imported, bundled, embedded or hot-linked by the app. `frontend/src` contains no reference URLs; you can confirm with `grep -r "manuscdn\|sanity.io\|twimg\|zenn" frontend/src`.
- Nexora does not copy any one product's interface. Each pattern below was re-drawn on the Nexora token set (`frontend/src/styles/tokens.css`).
- Honesty note: the five *direct image URLs* supplied in the brief could **not** be opened from this environment.
  - `fetch_page` failed on all five.
  - `curl` to their CDNs fails with `SSL_ERROR_SYSCALL`.
  - These URLs are therefore marked **unavailable / not inspected**.
  - Where possible, an alternative screenshot of the **same product** was found by image search, saved and actually viewed. Those substitutes are what the "Inspected" column refers to.

---

## Summary

| ID | Product | Informs | Direct image inspected? | Substitute inspected? | Original replacement mockup |
|---|---|---|---|---|---|
| REF-01 | Manus | Autonomous task experience, Computer panel, mobile empty state | ❌ unavailable | ✅ 3 images | ✅ `original/execution/agent-execution-timeline.png`, `original/browser/browser-workspace.png` |
| REF-02 | Linear | Sidebar, task lists, activity, settings density | ❌ unavailable (source page ✅ fetched) | ✅ 2 images | ✅ `original/tasks/task-approval.png`, `original/dashboard/dashboard-dark.png` |
| REF-03 | ChatGPT | Chat column, composer, empty state, attachments | ❌ unavailable (source page not fetched) | ⚠️ 1 image (official but older 2023 dark UI); empty state **not found** | ✅ `original/chat/chat-empty-state.png`, `original/chat/chat-active-streaming.png` |
| REF-04 | Perplexity | Research workspace, sources, citations, model choice | ❌ unavailable (source page not fetched) | ✅ 2 images (third-party captures) | ✅ `original/research/research-report-citations.png` |
| REF-05 | VS Code | Project workspace, explorer, editor, terminal | ❌ unavailable (source page not fetched) | ✅ 2 images (official docs) | ✅ `original/projects/project-workspace.png` |

---

## REF-01 — Manus

| Field | Value |
|---|---|
| ID | REF-01 |
| Name | Manus |
| Source URL | https://manus.im/ |
| Direct image URL | `https://private-us-east-1.manuscdn.com/user_upload_by_module/feedback/310519663228112930/NjfbEPPyraKmSzdZ.png?…` (signed URL, truncated here) |
| Direct image status | **Unavailable — not inspected.** The fetch failed; the signed URL is private or expired. |
| Substitutes inspected | `external/manus/manus-task-browser-split.jpg`, `external/manus/manus-task-editor-split.webp`, `external/manus/manus-mobile-empty-state.jpg`. Found via image search; sources include commons.wikimedia.org, beebom.com and dev.to. |
| Informs | Dashboard composer · Task detail (agent execution) · Nexora Computer panel · Browser workspace · Mobile empty state |
| Inspected | ✅ substitutes viewed |
| Original replacement | ✅ `original/execution/agent-execution-timeline.png`, `original/browser/browser-workspace.png`, `original/dashboard/dashboard-dark.png` |

**Patterns extracted**
- Split view: a narrative task stream on the left and a live "computer" viewport on the right.
- Collapsible step groups containing small tool-action chips, such as "Browsing <url>" or "Creating file".
- A "thinking" status indicator.
- Viewport header that names the tool currently in use.
- Replay scrubber with a "live" marker.
- Mobile: a centred question, capability cards and a large rounded composer.

**How Nexora re-interprets it**
- `TaskDetailView.vue` + `ComputerPanel.vue`.
- The plan is promoted to a first-class `PlanCard` with progress. The execution timeline is grouped per plan step and shows a mono detail on each chip.
- The Computer panel has 4 tabs (Browser / Terminal / Editor / Files), a segmented replay bar and a "Take over" control.
- Below 1100px it becomes a Task/Computer segmented toggle.

---

## REF-02 — Linear

| Field | Value |
|---|---|
| ID | REF-02 |
| Name | Linear |
| Source URL | https://linear.app/docs/private-teams (✅ fetched and read) |
| Direct image URL | https://cdn.sanity.io/images/ornj730p/production/4c98d5657840aa6d24e5c87f35940c8506537fef-2160x1327.png?auto=format&dpr=2&q=95&w=1440 |
| Direct image status | **Unavailable — not inspected.** The CDN request failed with an SSL error. |
| Substitutes inspected | `external/linear/linear-sidebar-private-team.png`, `external/linear/linear-active-issues-dark.webp`. Sources: mobbin.com and linear.app changelog. |
| Informs | App sidebar · Tasks list · Recent activity · Settings navigation and density · Command palette |
| Inspected | ✅ substitutes viewed |
| Original replacement | ✅ `original/tasks/task-approval.png`, `original/dashboard/dashboard-dark.png` |

**Patterns extracted**
- Sidebar of about 220px: workspace switcher, "New issue" + search, personal views, a team section with indent guides, the active item as a subtle filled pill, and count badges.
- Lists grouped under headers that show counts. Rows are compact (~36–44px) with ID · status icon · title · label pills · meta · date. Borders are hairline, and colour is used only for status.
- Settings use a grouped left nav and label/description rows with the control on the right.

**How Nexora re-interprets it**
- `AppSidebar.vue` is 248px:
  - Indigo "New task" button with a separate search button (⌘K).
  - Primary and "Intelligence" nav groups.
  - "Recent tasks" with live status icons.
  - Collapses to a 56px rail.
- `TasksView.vue` has filter pills, status groups and NX-### IDs, plus a 420px detail panel.
- `SettingsLayout.vue` has a 228px grouped nav, and every settings page uses the shared `.setting-row` component.

---

## REF-03 — ChatGPT

| Field | Value |
|---|---|
| ID | REF-03 |
| Name | ChatGPT |
| Source URL | https://www.ory.com/case-studies/openai (**not fetched**) |
| Direct image URL | https://cdn.sanity.io/images/33xluxe1/production/d6ba7b3122e07cbce2ebda522c2665765e2fe792-2880x2880.png |
| Direct image status | **Unavailable — not inspected.** |
| Substitutes inspected | `external/chatgpt/chatgpt-dark-conversation.webp`. This is the official but older (2023) dark UI, from turnoffthelights.com support docs. A browser-extension screenshot was looked at and **discarded** as not representative. **No ChatGPT empty-state screenshot could be found.** |
| Informs | Chat view · Prompt composer · Empty state · Attachments · Message actions |
| Inspected | ⚠️ partially. The conversation view was inspected; the empty state is unavailable. |
| Original replacement | ✅ `original/chat/chat-empty-state.png`, `original/chat/chat-active-streaming.png` |

**Patterns extracted**
- A conversation history sidebar ("New chat", grouped items).
- Messages in a centred reading column.
- Per-message feedback (copy / thumbs / regenerate).
- A bottom-anchored composer with a send icon.
- A stop / regenerate pill near the composer.

**How Nexora re-interprets it**
- `ChatView.vue`:
  - Conversation list grouped Pinned / Today / Yesterday / Previous 7 days / Older.
  - 760px centred column; user messages are right-aligned bubbles.
  - Assistant messages have no bubble, but carry the Nexora mark, a "Thought for Ns" chip and tool chips.
  - Streaming shows a caret and turns the send button into a stop button.
- `PromptComposer.vue` (attach, Tools, Agent toggle, model picker, mic, send) is shared by Dashboard, Chat, Task steering and Research.
- The empty state was designed from scratch: a greeting plus capability cards.

---

## REF-04 — Perplexity

| Field | Value |
|---|---|
| ID | REF-04 |
| Name | Perplexity |
| Source URL | https://chasingnext.com/updates/platform/perplexity (**not fetched**) |
| Direct image URL | https://pbs.twimg.com/amplify_video_thumb/2075375779383529473/img/zLwZYsR8yqHKZ55v.jpg |
| Direct image status | **Unavailable — not inspected.** |
| Substitutes inspected | `external/perplexity/perplexity-sources-answer.png`, `external/perplexity/perplexity-sources-panel.webp`. Third-party captures from byriwa.com and aiuxplayground.com teardown. |
| Informs | Research workspace · Source cards · Inline citations · Sources panel · Model / mode selection |
| Inspected | ✅ substitutes viewed |
| Original replacement | ✅ `original/research/research-report-citations.png` |

**Patterns extracted**
- The question as an H1, followed by a horizontal row of source cards with "+N more".
- An answer body with inline numbered citations.
- A right-hand sources slide-over.
- Answer / Links / Images tabs.
- A follow-up composer with mode and model pickers.

**How Nexora re-interprets it**
- `ResearchView.vue`:
  - Report / Sources / Steps tabs.
  - Indigo citation pills that cross-highlight the matching source card and panel entry on hover.
  - A "Key finding" callout.
  - A 340px sources panel with relevance bars.
  - A "Deep research" mode pill in the composer.
  - Below 1280px the sources panel becomes an overlay.
- `ModelPicker.vue` groups models by tier with speed / quality hints.

---

## REF-05 — VS Code

| Field | Value |
|---|---|
| ID | REF-05 |
| Name | Visual Studio Code |
| Source URL | https://zenn.dev/dove/scraps/7f392a5325847b (**not fetched**) |
| Direct image URL | https://storage.googleapis.com/zenn-user-upload/4e8750caf6f49d8ad0368893.png |
| Direct image status | **Unavailable — not inspected.** |
| Substitutes inspected | `external/vscode/vscode-editor-terminal.png` (from a GitHub theme repo) and `external/vscode/vscode-explorer-secondary-sidebar.png` (official docs, code.visualstudio.com custom-layout). |
| Informs | Project workspace · File explorer · Editor tabs · Terminal / Output / Problems · AI side panel |
| Inspected | ✅ substitutes viewed |
| Original replacement | ✅ `original/projects/project-workspace.png` |

**Patterns extracted**
- A ~48px activity bar.
- An explorer tree with git U/M markers.
- Editor tabs and breadcrumbs.
- A bottom panel with Terminal / Output / Problems.
- A status bar.
- A secondary side bar hosting an AI chat with its own composer.

**How Nexora re-interprets it**
- `ProjectWorkspaceView.vue`:
  - The Nexora icon rail replaces the global sidebar.
  - The project activity bar has Explorer / Search / Source control / Run.
  - Explorer with git markers, then editor tabs, breadcrumbs and syntax highlighting.
  - A terminal panel.
  - A Nexora assistant panel that proposes a **diff** (+12 −3) with Apply / Reject.
  - The status bar shows sandbox state rather than an editor-branded colour.

---

## Original Nexora artefacts

Two kinds of original visuals exist. They are labelled separately so that no image is mistaken for something it is not.

1. **AI-generated concept mockups**, in `references/original/<area>/`.
   - These were produced *before* implementation from a written Nexora spec.
   - They contain garbled filler text, so use them for layout, hierarchy and style only.
2. **Implementation captures**, in `mockups/<area>/impl-*.png`.
   - These are screenshots of the *real, running Vue app*: headless Chromium, 1440×900 desktop, 1024×768 tablet, 390×844 mobile.
   - They are the specification of record, because they reflect real components and tokens.
   - Regenerate them after UI changes. They are never used *as* UI; the app renders everything with live components.

**Known deviations in the concept mockups.** These are corrected in the implementation.
- `original/browser/browser-workspace.png`: the image model rendered real third-party brand marks (Amazon and Google tabs, an Amazon product page). The implementation deliberately uses **fictional** sites only (`Deskly`, `TechDaily`, a Nexora search page) in `MockWebPage.vue`.
- `original/browser/browser-workspace.png` and `original/files/file-manager-preview.png`: these show off-brand logo variants (an "N" tile and an "N" glyph) and simplified sidebars. The single source of truth for the mark and the shell is the hexagon gradient logo (`NxLogo.vue`) with the standard `AppSidebar`.

The memory, tool directory, automation editor, security settings, light dashboard and mobile layout mockups could not be generated in the first pass, because the image tool's 10-per-turn limit was reached. They were generated in a later pass, together with two extra screens: Models & usage settings and a tablet dashboard. Every planned concept mockup now exists. AI mockups can contain garbled small text or invented labels (for example "Workflows" and "Agents" in the automation mockup's sidebar). The implementation captures in `mockups/` remain the source of truth.

### Screen coverage (brief 6C)

| # | Screen | Concept mockup (`references/original/`) | Implementation capture (`mockups/`) | Vue view / component |
|---|---|---|---|---|
| 1 | Dashboard | `dashboard/dashboard-dark.png` | `dashboard/impl-dashboard-dark.png` | `DashboardView.vue` |
| 2 | Empty chat | `chat/chat-empty-state.png` | `chat/impl-chat-empty.png` | `ChatView.vue` |
| 3 | Active chat | `chat/chat-active-streaming.png` | `chat/impl-chat-active.png` | `ChatView.vue`, `ChatMessage.vue` |
| 4 | Streaming response | `chat/chat-active-streaming.png` | `chat/impl-chat-streaming.png` | `stores/chat.ts` (stream) |
| 5 | Agent planning | `execution/agent-execution-timeline.png` | `execution/impl-agent-planning.png` | `PlanCard.vue` |
| 6 | Execution timeline | `execution/agent-execution-timeline.png` | `execution/impl-agent-execution-live.png`, `execution/impl-terminal-step.png` | `ExecutionTimeline.vue`, `ComputerPanel.vue` |
| 7 | Task approval | `tasks/task-approval.png` | `tasks/impl-task-list-approval.png`, `tasks/impl-task-approval-detail.png` | `ApprovalCard.vue` |
| 8 | Task completion | — | `tasks/impl-task-completed.png` | `TaskDetailView.vue` |
| 9 | Task failure | — | `tasks/impl-task-failed.png` | `TaskDetailView.vue` |
| 10 | Browser workspace | `browser/browser-workspace.png` | `browser/impl-browser-workspace.png` | `BrowserView.vue`, `MockWebPage.vue` |
| 11 | Browser tabs | `browser/browser-workspace.png` | `browser/impl-browser-tab-article.png` | `BrowserView.vue` |
| 12 | Browser activity | `browser/browser-workspace.png` | `browser/impl-browser-workspace.png` (right panel) | `BrowserView.vue` |
| 13 | Research results | `research/research-report-citations.png` | `research/impl-research-start.png`, `research/impl-research-sources-tab.png` | `ResearchView.vue` |
| 14 | Citations | `research/research-report-citations.png` | `research/impl-research-report-citations.png` | `MarkdownView.vue` (cite pills) |
| 15 | Research report | `research/research-report-citations.png` | `research/impl-research-report-citations.png` | `ResearchView.vue` |
| 16 | File manager | `files/file-manager-preview.png` | `files/impl-files-spreadsheet.png`, `files/impl-files-grid-image.png` | `FilesView.vue` |
| 17 | PDF preview | `files/file-manager-preview.png` | `files/impl-files-pdf.png` | `FilePreview.vue` |
| 18 | Word preview | — | `files/impl-files-docx.png` | `FilePreview.vue` |
| 19 | Spreadsheet preview | — | `files/impl-files-spreadsheet.png` | `FilePreview.vue` |
| 20 | Project workspace | `projects/project-workspace.png` | `projects/impl-project-workspace.png`, `projects/impl-projects-list.png` | `ProjectWorkspaceView.vue`, `ProjectsView.vue` |
| 21 | Project file explorer | `projects/project-workspace.png` | `projects/impl-project-workspace.png`, `projects/impl-project-git.png` | `ProjectWorkspaceView.vue` |
| 22 | Code terminal | `projects/project-workspace.png` | `projects/impl-project-workspace.png` | `ProjectWorkspaceView.vue` |
| 23 | Memory dashboard | `memory/memory-knowledge.png` (tabs) | `memory/impl-memory-overview.png` | `MemoryView.vue` |
| 24 | Memory facts | — | `memory/impl-memory-facts-edit.png` | `MemoryView.vue` |
| 25 | Knowledge base | `memory/memory-knowledge.png` | `memory/impl-knowledge-base.png` | `MemoryView.vue` |
| 26 | Tool directory | `tools/tools-permissions.png` | `tools/impl-tool-directory.png` | `ToolsView.vue` |
| 27 | Tool history | — | `tools/impl-tool-history.png` | `ToolsView.vue` |
| 28 | Automation editor | `automations/automation-builder.png` | `automations/impl-automation-editor.png`, `automations/impl-automations-list.png` | `AutomationEditorView.vue` |
| 29 | Model selection | — | `settings/impl-model-picker.png`, `settings/impl-settings-models.png` | `ModelPicker.vue`, `ModelSettings.vue` |
| 30 | Model configuration | — | `settings/impl-settings-models.png` (lower section) | `ModelSettings.vue` |
| 31 | General settings | — | `settings/impl-settings-general.png` | `GeneralSettings.vue` |
| 32 | Security settings | `settings/settings-security.png` (also `settings/settings-models-usage.png`) | `settings/impl-settings-security.png` | `SecuritySettings.vue` |
| 33 | Browser permissions | — | `settings/impl-settings-permissions.png` | `BrowserPermissions.vue` |
| 34 | Storage | — | `settings/impl-settings-storage.png` | `StorageSettings.vue` |
| 35 | Diagnostics | — | `settings/impl-settings-diagnostics.png` | `DiagnosticsSettings.vue` |
| 36 | Activity logs | — | `settings/impl-settings-activity-logs.png` | `ActivityLogs.vue` |
| 37 | Light theme | `dashboard/dashboard-light.png` | `dashboard/impl-dashboard-light.png`, `identity/impl-light-execution.png`, `identity/impl-light-research.png`, `identity/impl-light-project.png` | `tokens.css` `[data-theme='light']` |
| 38 | Dark theme | `identity/nexora-identity-board.png` | all non-`light` captures | `tokens.css` (default) |
| 39 | Global search | — | `identity/impl-global-search.png` | `CommandPalette.vue` |
| 40 | Notification center | — | `identity/impl-notification-center.png` | `NotificationCenter.vue` |
| 41 | Desktop layout | `dashboard/dashboard-dark.png` | `responsive/impl-desktop-collapsed-sidebar.png` + all 1440px captures | `AppShell.vue` |
| 42 | Tablet layout | — | `responsive/impl-tablet-dashboard.png`, `responsive/impl-tablet-task.png` | `AppShell.vue` (rail) |
| 43 | Mobile layout | `responsive/mobile-task.png` (also `responsive/tablet-dashboard.png`) | `responsive/impl-mobile-*.png` (6 captures, incl. nav drawer and light) | `AppShell.vue` (top bar + tab bar) |

**Legend**
- "—" means no concept mockup was planned, because the screen shares its layout with the one above it.

See `design-system/README.md` for tokens, `components/README.md` for component specs and `mockups/README.md` for per-screen layout specs.
