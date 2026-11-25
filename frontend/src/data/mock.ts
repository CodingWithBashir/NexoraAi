import type {
  ActivityLog,
  Citation,
  Conversation,
  FileItem,
  MemoryFact,
  ModelInfo,
  NotificationItem,
  Task,
  ToolInfo,
  ToolRun,
} from '@/types'

/* ------------------------------------------------------------------ Models */
export const models: ModelInfo[] = [
  {
    id: 'nexora-pro',
    name: 'Nexora Pro',
    provider: 'Nexora',
    tier: 'balanced',
    description: 'Default agent model. Strong planning, tool use and writing.',
    context: '200K',
    speed: 4,
    quality: 5,
    cost: '$$',
    capabilities: ['Tools', 'Vision', 'Agent'],
    enabled: true,
  },
  {
    id: 'nexora-flash',
    name: 'Nexora Flash',
    provider: 'Nexora',
    tier: 'fast',
    description: 'Low-latency model for chat, summaries and quick lookups.',
    context: '128K',
    speed: 5,
    quality: 3,
    cost: '$',
    capabilities: ['Tools', 'Vision'],
    enabled: true,
  },
  {
    id: 'nexora-reason',
    name: 'Nexora Reason',
    provider: 'Nexora',
    tier: 'reasoning',
    description: 'Extended thinking for research, math and multi-step code.',
    context: '200K',
    speed: 2,
    quality: 5,
    cost: '$$$',
    capabilities: ['Tools', 'Thinking', 'Agent'],
    enabled: true,
  },
  {
    id: 'llama-local',
    name: 'Llama 3.3 70B',
    provider: 'Local · Ollama',
    tier: 'local',
    description: 'Runs on your machine. No data leaves the device.',
    context: '128K',
    speed: 3,
    quality: 3,
    cost: 'Free',
    capabilities: ['Private', 'Tools'],
    enabled: false,
  },
  {
    id: 'qwen-coder',
    name: 'Qwen 2.5 Coder 32B',
    provider: 'Local · Ollama',
    tier: 'local',
    description: 'Code-specialised local model for the project workspace.',
    context: '32K',
    speed: 4,
    quality: 3,
    cost: 'Free',
    capabilities: ['Private', 'Code'],
    enabled: false,
  },
]

/* ------------------------------------------------------------------ Tasks */
export const tasks: Task[] = [
  {
    id: 'NX-148',
    title: 'Build competitor pricing report',
    prompt:
      'Research the pricing pages of our 5 main competitors, extract plan tiers into a spreadsheet, and write a one-page report with recommendations.',
    status: 'running',
    tags: ['Research', 'Report'],
    model: 'Nexora Pro',
    createdAt: '14:02',
    updatedAt: 'just now',
    live: true,
    steps: [
      { id: 's1', title: 'Identify competitor pricing pages', status: 'done' },
      { id: 's2', title: 'Extract plan tiers from each page', status: 'done' },
      { id: 's3', title: 'Normalise data with Python', status: 'active' },
      { id: 's4', title: 'Build pricing spreadsheet', status: 'pending' },
      { id: 's5', title: 'Write report with recommendations', status: 'pending' },
    ],
    events: [
      { id: 'e1', stepId: 's1', kind: 'think', label: 'Planning approach', time: '14:02:04', status: 'done' },
      { id: 'e2', stepId: 's1', kind: 'search', label: 'Searching', detail: 'helpdesk software pricing 2026', time: '14:02:09', status: 'done' },
      { id: 'e3', stepId: 's2', kind: 'browser', label: 'Browsing', detail: 'https://deskly.io/pricing', time: '14:02:31', status: 'done' },
      { id: 'e4', stepId: 's2', kind: 'browser', label: 'Extracting table', detail: '4 plans found', time: '14:02:48', status: 'done' },
      { id: 'e5', stepId: 's2', kind: 'browser', label: 'Browsing', detail: 'https://supportly.com/plans', time: '14:03:12', status: 'done' },
      { id: 'e6', stepId: 's2', kind: 'file', label: 'Creating file', detail: 'data/raw_pricing.json', time: '14:03:40', status: 'done' },
      { id: 'e7', stepId: 's3', kind: 'editor', label: 'Editing file', detail: 'normalize.py', time: '14:04:02', status: 'done' },
      { id: 'e8', stepId: 's3', kind: 'terminal', label: 'Running', detail: 'python normalize.py', time: '14:04:15', status: 'active' },
    ],
  },
  {
    id: 'NX-147',
    title: 'Send launch announcement to beta users',
    prompt: 'Draft and send the v2 launch announcement to the beta list.',
    status: 'awaiting_approval',
    tags: ['Email'],
    model: 'Nexora Pro',
    createdAt: '13:40',
    updatedAt: '2m ago',
    steps: [
      { id: 's1', title: 'Load beta user list', status: 'done' },
      { id: 's2', title: 'Draft announcement email', status: 'done' },
      { id: 's3', title: 'Send email to recipients', status: 'active' },
      { id: 's4', title: 'Log delivery report', status: 'pending' },
    ],
    events: [
      { id: 'e1', stepId: 's1', kind: 'file', label: 'Reading file', detail: 'beta_users.csv', time: '13:40:12', status: 'done' },
      { id: 'e2', stepId: 's2', kind: 'editor', label: 'Writing draft', detail: 'announcement.md', time: '13:41:03', status: 'done' },
      { id: 'e3', stepId: 's3', kind: 'email', label: 'Waiting for approval', detail: 'send_email · 12 recipients', time: '13:42:20', status: 'active' },
    ],
    approval: {
      title: 'Send an email to 12 recipients',
      description: 'Nexora wants to use the Email tool to send "Nexora v2 is here" to the beta list. This action cannot be undone.',
      tool: 'email.send',
      risk: 'high',
      payload: `{
  "to": "beta-users (12 recipients)",
  "from": "team@nexora.dev",
  "subject": "Nexora v2 is here 🎉",
  "attachments": ["release-notes.pdf"],
  "schedule": "now"
}`,
    },
  },
  {
    id: 'NX-146',
    title: 'Refactor scraper pagination',
    prompt: 'Fix the pagination bug in pricing-scraper and add tests.',
    status: 'running',
    tags: ['Code'],
    model: 'Nexora Reason',
    createdAt: '13:15',
    updatedAt: '5m ago',
    steps: [
      { id: 's1', title: 'Reproduce failing test', status: 'done' },
      { id: 's2', title: 'Patch next-page detection', status: 'done' },
      { id: 's3', title: 'Write regression tests', status: 'active' },
      { id: 's4', title: 'Run full test suite', status: 'pending' },
    ],
    events: [
      { id: 'e1', stepId: 's1', kind: 'terminal', label: 'Running', detail: 'pytest tests/test_scraper.py', time: '13:15:40', status: 'done' },
      { id: 'e2', stepId: 's2', kind: 'editor', label: 'Editing file', detail: 'src/scraper.py', time: '13:17:02', status: 'done' },
      { id: 'e3', stepId: 's3', kind: 'editor', label: 'Creating file', detail: 'tests/test_pagination.py', time: '13:19:30', status: 'active' },
    ],
  },
  {
    id: 'NX-145',
    title: 'Summarise Q3 board deck',
    prompt: 'Summarise the Q3 board deck PDF into 10 bullet points.',
    status: 'completed',
    tags: ['Docs'],
    model: 'Nexora Flash',
    createdAt: '11:20',
    updatedAt: '2h ago',
    duration: '1m 48s',
    steps: [
      { id: 's1', title: 'Parse PDF (24 pages)', status: 'done' },
      { id: 's2', title: 'Extract key metrics', status: 'done' },
      { id: 's3', title: 'Write executive summary', status: 'done' },
    ],
    events: [
      { id: 'e1', stepId: 's1', kind: 'file', label: 'Reading file', detail: 'Q3-board-deck.pdf', time: '11:20:05', status: 'done' },
      { id: 'e2', stepId: 's2', kind: 'python', label: 'Running', detail: 'extract_tables.py', time: '11:20:40', status: 'done' },
      { id: 'e3', stepId: 's3', kind: 'editor', label: 'Creating file', detail: 'q3-summary.md', time: '11:21:30', status: 'done' },
    ],
    result: {
      summary:
        'Revenue grew 18% QoQ to $4.2M ARR. Net retention 121%. Burn reduced 9%. Hiring plan: 6 engineers in Q4. Key risk: enterprise sales cycle lengthening to 94 days.',
      artifacts: [
        { name: 'q3-summary.md', type: 'md', size: '4 KB' },
        { name: 'q3-metrics.xlsx', type: 'xlsx', size: '18 KB' },
      ],
    },
  },
  {
    id: 'NX-144',
    title: 'Book venue shortlist for offsite',
    prompt: 'Find 5 venues in Kigali for a 30-person offsite in March.',
    status: 'completed',
    tags: ['Research', 'Travel'],
    model: 'Nexora Pro',
    createdAt: 'Yesterday',
    updatedAt: '1d ago',
    duration: '6m 12s',
    steps: [
      { id: 's1', title: 'Search venues', status: 'done' },
      { id: 's2', title: 'Check capacity & pricing', status: 'done' },
      { id: 's3', title: 'Compile shortlist', status: 'done' },
    ],
    events: [
      { id: 'e1', stepId: 's1', kind: 'search', label: 'Searching', detail: 'Kigali conference venues 30 people', time: '09:12:01', status: 'done' },
      { id: 'e2', stepId: 's2', kind: 'browser', label: 'Browsing', detail: '7 venue websites', time: '09:13:20', status: 'done' },
      { id: 'e3', stepId: 's3', kind: 'file', label: 'Creating file', detail: 'venue-shortlist.docx', time: '09:17:44', status: 'done' },
    ],
    result: {
      summary: 'Shortlisted 5 venues within budget; 3 have March availability. Top pick: Lakeside Pavilion (RWF 4.1M, 35 pax).',
      artifacts: [{ name: 'venue-shortlist.docx', type: 'docx', size: '42 KB' }],
    },
  },
  {
    id: 'NX-143',
    title: 'Deploy landing page preview',
    prompt: 'Deploy the marketing site preview to staging.',
    status: 'failed',
    tags: ['Code', 'Deploy'],
    model: 'Nexora Pro',
    createdAt: 'Yesterday',
    updatedAt: '1d ago',
    duration: '2m 03s',
    steps: [
      { id: 's1', title: 'Install dependencies', status: 'done' },
      { id: 's2', title: 'Build production bundle', status: 'failed' },
      { id: 's3', title: 'Upload to staging', status: 'skipped' },
    ],
    events: [
      { id: 'e1', stepId: 's1', kind: 'terminal', label: 'Running', detail: 'npm ci', time: '16:30:02', status: 'done' },
      { id: 'e2', stepId: 's2', kind: 'terminal', label: 'Running', detail: 'npm run build', time: '16:31:10', status: 'failed' },
    ],
    error: {
      message: 'Build failed: Cannot resolve module "@/components/Hero.vue"',
      detail: `vite v6.4.6 building for production...
✓ 412 modules transformed.
✗ [vite]: Rollup failed to resolve import "@/components/Hero.vue"
  from "src/pages/index.vue".
error during build: exit code 1`,
    },
  },
  {
    id: 'NX-142',
    title: 'Weekly competitor digest',
    prompt: 'Automation run: weekly competitor digest.',
    status: 'completed',
    tags: ['Automation'],
    model: 'Nexora Flash',
    createdAt: 'Mon',
    updatedAt: '3d ago',
    duration: '3m 40s',
    steps: [
      { id: 's1', title: 'Check competitor changelogs', status: 'done' },
      { id: 's2', title: 'Write digest', status: 'done' },
    ],
    events: [],
    result: { summary: 'Two notable changes: Deskly raised Pro tier by 12%; Supportly launched AI triage.', artifacts: [] },
  },
  {
    id: 'NX-141',
    title: 'Clean up CRM duplicate contacts',
    prompt: 'Find and merge duplicate contacts in contacts.csv.',
    status: 'queued',
    tags: ['Data'],
    model: 'Nexora Flash',
    createdAt: '14:05',
    updatedAt: 'queued',
    steps: [{ id: 's1', title: 'Waiting for a free sandbox', status: 'pending' }],
    events: [],
  },
]

/* ------------------------------------------------------------- Conversations */
export const conversations: Conversation[] = [
  {
    id: 'c1',
    title: 'Q3 market analysis',
    model: 'Nexora Pro',
    updatedAt: '14:10',
    group: 'Today',
    pinned: true,
    messages: [
      {
        id: 'm1',
        role: 'user',
        content:
          'Can you analyze the helpdesk software market for Q3 and give me market share for the key players? We need it for planning.',
        createdAt: '14:08',
      },
      {
        id: 'm2',
        role: 'assistant',
        createdAt: '14:08',
        thoughtFor: 4,
        tools: [{ kind: 'search', label: 'Searched the web · 6 sources' }],
        content: `## Q3 helpdesk market snapshot

The market kept consolidating in Q3, with AI-assisted triage becoming a baseline feature rather than a differentiator [1][2].

**Key movements**
- **AI triage everywhere** — 4 of the top 5 vendors now ship automatic ticket routing [1].
- **Price pressure in SMB** — entry tiers dropped an average of 9% QoQ [3].
- **Enterprise expansion** — seat-based pricing is giving way to resolution-based pricing [2].

| Vendor | Share | QoQ |
|---|---|---|
| Deskly | 28.5% | +1.4 pts |
| Supportly | 21.0% | +0.8 pts |
| HelpHub | 15.3% | −0.6 pts |
| Ticketo | 10.1% | +0.2 pts |

Want me to turn this into a slide or a spreadsheet?`,
      },
    ],
  },
  {
    id: 'c2',
    title: 'Python retry decorator',
    model: 'Nexora Flash',
    updatedAt: '11:32',
    group: 'Today',
    messages: [
      { id: 'm1', role: 'user', content: 'Write a Python retry decorator with exponential backoff.', createdAt: '11:30' },
      {
        id: 'm2',
        role: 'assistant',
        createdAt: '11:30',
        content: `Here's a small, dependency-free decorator:

\`\`\`python
import time, functools, random

def retry(times=3, base=0.5, exceptions=(Exception,)):
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            for attempt in range(times):
                try:
                    return fn(*args, **kwargs)
                except exceptions:
                    if attempt == times - 1:
                        raise
                    time.sleep(base * 2 ** attempt + random.random() / 10)
        return inner
    return wrap
\`\`\`

Use it as \`@retry(times=5)\` above any flaky network call.`,
      },
    ],
  },
  { id: 'c3', title: 'Offsite agenda ideas', model: 'Nexora Pro', updatedAt: 'Yesterday', group: 'Yesterday', messages: [] },
  { id: 'c4', title: 'Explain vector databases', model: 'Nexora Flash', updatedAt: 'Mon', group: 'Previous 7 days', messages: [] },
  { id: 'c5', title: 'Pricing page copy review', model: 'Nexora Pro', updatedAt: 'Sun', group: 'Previous 7 days', messages: [] },
  { id: 'c6', title: 'SQL window functions', model: 'Nexora Reason', updatedAt: 'Nov 12', group: 'Older', messages: [] },
]

/* ---------------------------------------------------------------- Research */
export const citations: Citation[] = [
  { id: 1, title: 'Solid-state batteries: the road to 1,000 km', domain: 'nature.com', url: 'https://nature.com/articles/ssb-ev', snippet: 'Sulfide electrolytes enable energy densities above 400 Wh/kg at cell level in lab conditions…', relevance: 0.96, color: '#e5484d' },
  { id: 2, title: 'Automakers race to commercialise solid-state cells', domain: 'reuters.com', url: 'https://reuters.com/business/autos', snippet: 'Several manufacturers target limited production runs by 2027–2028, with mass market later…', relevance: 0.91, color: '#f76b15' },
  { id: 3, title: 'What solid-state means for charging speed', domain: 'electrek.co', url: 'https://electrek.co/ssb-charging', snippet: 'Prototype cells reached 10–80% charge in under 12 minutes without lithium plating…', relevance: 0.88, color: '#30a46c' },
  { id: 4, title: 'The manufacturing problem nobody talks about', domain: 'arstechnica.com', url: 'https://arstechnica.com/science/ssb', snippet: 'Dendrite formation and stack pressure requirements remain the largest barrier to scale…', relevance: 0.84, color: '#3e63dd' },
  { id: 5, title: 'Cost curves for next-gen EV batteries', domain: 'bloombergnef.com', url: 'https://about.bnef.com/ev-outlook', snippet: 'Solid-state pack costs are projected to reach parity with Li-ion only after 2030…', relevance: 0.79, color: '#8e4ec6' },
  { id: 6, title: 'Thermal safety of solid electrolytes', domain: 'sciencedirect.com', url: 'https://sciencedirect.com/ssb-safety', snippet: 'Non-flammable ceramic electrolytes substantially reduce thermal runaway risk…', relevance: 0.75, color: '#f5a623' },
]

export const researchReport = `## Summary

Solid-state batteries (SSBs) could extend real-world EV range by **40–80%** over today's lithium-ion packs, mainly through higher energy density and the ability to use lithium-metal anodes [1][3]. Commercial availability is still limited: most automakers target pilot production in **2027–2028** [2], and cost parity is not expected before 2030 [5].

## Energy density and range

Lab cells using sulfide electrolytes exceed 400 Wh/kg, versus roughly 250–300 Wh/kg for current premium Li-ion cells [1]. At the pack level this translates into either more range at the same weight, or the same range with a lighter, cheaper vehicle.

> **Key finding:** Range gains are real but the first vehicles will likely use SSBs to cut weight and charging time rather than to double range.

## Charging speed

Because solid electrolytes suppress lithium plating, prototypes have demonstrated 10–80% charging in under 12 minutes [3]. Thermal stability also allows more aggressive charging curves [6].

## Barriers

- **Manufacturing:** dendrite formation and high stack-pressure requirements complicate scale-up [4].
- **Cost:** pack costs remain 2–3× higher than Li-ion today [5].
- **Durability:** cycle life under real-world temperature swings is still being validated [4].

## Outlook

Expect limited premium models first, broader adoption in the early 2030s, and range improvements arriving gradually rather than as a single leap [2][5].`

export const researchHistory = [
  { id: 'r1', title: 'How are solid-state batteries changing EV range?', when: 'Today', sources: 12 },
  { id: 'r2', title: 'Best open-source vector databases in 2026', when: 'Yesterday', sources: 18 },
  { id: 'r3', title: 'Rwanda fintech regulation overview', when: 'Mon', sources: 9 },
  { id: 'r4', title: 'Agentic AI evaluation benchmarks', when: 'Nov 14', sources: 22 },
]

/* ------------------------------------------------------------------ Files */
export const files: FileItem[] = [
  { id: 'f0', name: 'Reports', type: 'folder', size: '—', modified: 'Today', source: '6 items', folder: '/' },
  { id: 'f00', name: 'Datasets', type: 'folder', size: '—', modified: 'Yesterday', source: '3 items', folder: '/' },
  { id: 'f1', name: 'Q3-board-deck.pdf', type: 'pdf', size: '2.4 MB', modified: 'Today 11:18', source: 'Uploaded', folder: '/', starred: true },
  { id: 'f2', name: 'venue-shortlist.docx', type: 'docx', size: '42 KB', modified: 'Yesterday', source: 'Task NX-144', folder: '/' },
  { id: 'f3', name: 'competitor-pricing.xlsx', type: 'xlsx', size: '18 KB', modified: 'Today 14:06', source: 'Task NX-148', folder: '/' },
  { id: 'f4', name: 'q3-summary.md', type: 'md', size: '4 KB', modified: 'Today 11:21', source: 'Task NX-145', folder: '/' },
  { id: 'f5', name: 'pricing-chart.png', type: 'png', size: '312 KB', modified: 'Today 14:07', source: 'Task NX-148', folder: '/' },
  { id: 'f6', name: 'normalize.py', type: 'py', size: '3 KB', modified: 'Today 14:04', source: 'Task NX-148', folder: '/' },
  { id: 'f7', name: 'contacts.csv', type: 'csv', size: '96 KB', modified: 'Mon', source: 'Uploaded', folder: '/' },
  { id: 'f8', name: 'raw_pricing.json', type: 'json', size: '11 KB', modified: 'Today 14:03', source: 'Task NX-148', folder: '/' },
]

/* ------------------------------------------------------------------ Tools */
export const tools: ToolInfo[] = [
  { id: 't1', name: 'Web browser', description: 'Navigate, click, type and extract content from web pages.', category: 'Web', permission: 'auto', uses: 1284, enabled: true, icon: 'Globe' },
  { id: 't2', name: 'Web search', description: 'Search the web and return ranked results with snippets.', category: 'Web', permission: 'auto', uses: 2210, enabled: true, icon: 'Search' },
  { id: 't3', name: 'Python sandbox', description: 'Execute Python in an isolated container with common data libs.', category: 'Code', permission: 'auto', uses: 846, enabled: true, icon: 'Terminal' },
  { id: 't4', name: 'Shell', description: 'Run shell commands inside the task sandbox.', category: 'Code', permission: 'ask', uses: 391, enabled: true, icon: 'SquareTerminal' },
  { id: 't5', name: 'File system', description: 'Read, write and organise files in the workspace.', category: 'Files', permission: 'auto', uses: 1720, enabled: true, icon: 'FolderOpen' },
  { id: 't6', name: 'Email', description: 'Draft and send email on your behalf.', category: 'Communication', permission: 'ask', uses: 54, enabled: true, icon: 'Mail' },
  { id: 't7', name: 'Calendar', description: 'Read availability and create events.', category: 'Communication', permission: 'ask', uses: 31, enabled: false, icon: 'Calendar' },
  { id: 't8', name: 'Spreadsheet', description: 'Create and edit XLSX/CSV with formulas and charts.', category: 'Data', permission: 'auto', uses: 203, enabled: true, icon: 'Sheet' },
  { id: 't9', name: 'HTTP request', description: 'Call external APIs with configurable auth.', category: 'Data', permission: 'ask', uses: 118, enabled: true, icon: 'Webhook' },
  { id: 't10', name: 'Image generation', description: 'Generate and edit images from text prompts.', category: 'Media', permission: 'auto', uses: 77, enabled: true, icon: 'ImagePlus' },
  { id: 't11', name: 'Document parser', description: 'Extract text and tables from PDF, DOCX and slides.', category: 'Files', permission: 'auto', uses: 512, enabled: true, icon: 'FileText' },
  { id: 't12', name: 'Payments', description: 'Initiate payments via connected providers.', category: 'Communication', permission: 'blocked', uses: 0, enabled: false, icon: 'CreditCard' },
]

export const toolRuns: ToolRun[] = [
  { id: 'tr1', tool: 'Python sandbox', action: 'python normalize.py', task: 'NX-148', status: 'running', duration: '—', time: '14:04:15' },
  { id: 'tr2', tool: 'File system', action: 'write data/raw_pricing.json', task: 'NX-148', status: 'success', duration: '42ms', time: '14:03:40' },
  { id: 'tr3', tool: 'Web browser', action: 'extract table · supportly.com/plans', task: 'NX-148', status: 'success', duration: '3.1s', time: '14:03:12' },
  { id: 'tr4', tool: 'Web browser', action: 'navigate · deskly.io/pricing', task: 'NX-148', status: 'success', duration: '1.8s', time: '14:02:31' },
  { id: 'tr5', tool: 'Web search', action: '"helpdesk software pricing 2026"', task: 'NX-148', status: 'success', duration: '640ms', time: '14:02:09' },
  { id: 'tr6', tool: 'Email', action: 'send · 12 recipients', task: 'NX-147', status: 'running', duration: 'awaiting approval', time: '13:42:20' },
  { id: 'tr7', tool: 'Shell', action: 'npm run build', task: 'NX-143', status: 'error', duration: '48s', time: 'Yesterday' },
  { id: 'tr8', tool: 'Payments', action: 'create_payment · $49', task: 'NX-139', status: 'denied', duration: '—', time: 'Mon' },
  { id: 'tr9', tool: 'Document parser', action: 'parse Q3-board-deck.pdf', task: 'NX-145', status: 'success', duration: '2.4s', time: '11:20:05' },
]

/* ----------------------------------------------------------------- Memory */
export const memoryFacts: MemoryFact[] = [
  { id: 'mf1', text: 'Prefers reports in Markdown with an executive summary at the top.', category: 'Preference', source: 'Learned from chat · Nov 12', confidence: 0.94, scope: 'Global', enabled: true, updated: '2d ago' },
  { id: 'mf2', text: 'Name is Bashir; based in Kigali, Rwanda (UTC+2).', category: 'Profile', source: 'Profile settings', confidence: 1, scope: 'Global', enabled: true, updated: '1w ago' },
  { id: 'mf3', text: 'Main competitors: Deskly, Supportly, HelpHub, Ticketo, Zentro.', category: 'Project', source: 'Task NX-148', confidence: 0.88, scope: 'Project', enabled: true, updated: 'today' },
  { id: 'mf4', text: 'Uses Vue 3 + TypeScript on the frontend and FastAPI on the backend.', category: 'Project', source: 'Learned from chat · Nov 20', confidence: 0.91, scope: 'Global', enabled: true, updated: '5d ago' },
  { id: 'mf5', text: 'Amina (amina@nexora.dev) approves all outbound marketing emails.', category: 'Contact', source: 'Learned from chat · Nov 18', confidence: 0.82, scope: 'Global', enabled: true, updated: '1w ago' },
  { id: 'mf6', text: 'Always ask before sending emails to more than 5 recipients.', category: 'Workflow', source: 'Added manually', confidence: 1, scope: 'Global', enabled: true, updated: '3w ago' },
  { id: 'mf7', text: 'Prefers prices shown in USD and RWF side by side.', category: 'Preference', source: 'Learned from chat · Oct 30', confidence: 0.71, scope: 'Global', enabled: false, updated: '4w ago' },
]

export const knowledgeSources = [
  { id: 'k1', name: 'Product handbook', type: 'Folder', docs: 18, chunks: 2410, status: 'Indexed', updated: '2h ago' },
  { id: 'k2', name: 'docs.nexora.dev', type: 'Website', docs: 64, chunks: 7820, status: 'Indexed', updated: '1d ago' },
  { id: 'k3', name: 'Q3-board-deck.pdf', type: 'PDF', docs: 1, chunks: 212, status: 'Indexed', updated: 'today' },
  { id: 'k4', name: 'Customer interviews', type: 'Folder', docs: 12, chunks: 1930, status: 'Indexing', updated: 'now' },
  { id: 'k5', name: 'pricing-scraper repo', type: 'Git', docs: 41, chunks: 1102, status: 'Indexed', updated: '3d ago' },
]

/* ---------------------------------------------------------- Notifications */
export const notifications: NotificationItem[] = [
  { id: 'n1', kind: 'approval', title: 'Approval needed', body: 'NX-147 wants to send an email to 12 recipients.', time: '2m', read: false, to: '/tasks/NX-147' },
  { id: 'n2', kind: 'success', title: 'Task completed', body: 'NX-145 · Summarise Q3 board deck', time: '2h', read: false, to: '/tasks/NX-145' },
  { id: 'n3', kind: 'error', title: 'Task failed', body: 'NX-143 · Build failed: cannot resolve module', time: '1d', read: true, to: '/tasks/NX-143' },
  { id: 'n4', kind: 'info', title: 'Knowledge base updated', body: 'docs.nexora.dev re-indexed (64 docs).', time: '1d', read: true, to: '/memory/knowledge' },
]

/* ------------------------------------------------------------- Activity */
export const activityLogs: ActivityLog[] = [
  { id: 'a1', time: '14:04:15.221', level: 'info', source: 'sandbox', message: 'exec python normalize.py (pid 4182)', actor: 'NX-148' },
  { id: 'a2', time: '14:04:02.090', level: 'info', source: 'fs', message: 'write normalize.py (3.1 KB)', actor: 'NX-148' },
  { id: 'a3', time: '14:03:40.512', level: 'info', source: 'fs', message: 'write data/raw_pricing.json (11 KB)', actor: 'NX-148' },
  { id: 'a4', time: '13:42:20.004', level: 'warn', source: 'policy', message: 'email.send requires approval (recipients > 5)', actor: 'NX-147' },
  { id: 'a5', time: '13:15:40.877', level: 'debug', source: 'agent', message: 'plan created with 4 steps (model=nexora-reason)', actor: 'NX-146' },
  { id: 'a6', time: '11:20:05.310', level: 'info', source: 'parser', message: 'parsed Q3-board-deck.pdf: 24 pages, 9 tables', actor: 'NX-145' },
  { id: 'a7', time: 'Yesterday 16:31', level: 'error', source: 'sandbox', message: 'npm run build exited with code 1', actor: 'NX-143' },
  { id: 'a8', time: 'Yesterday 09:00', level: 'info', source: 'auth', message: 'signed in from Chrome · Kigali, RW', actor: 'bashir' },
  { id: 'a9', time: 'Mon 09:00', level: 'warn', source: 'policy', message: 'payments.create blocked by tool policy', actor: 'NX-139' },
  { id: 'a10', time: 'Mon 08:58', level: 'info', source: 'scheduler', message: 'automation "Weekly competitor digest" started', actor: 'system' },
]

export const automations = [
  { id: 'au1', name: 'Weekly competitor digest', trigger: 'Every Monday 09:00', enabled: true, lastRun: 'success', runs: 14, next: 'Mon 09:00' },
  { id: 'au2', name: 'Inbox triage', trigger: 'New email (label: support)', enabled: true, lastRun: 'success', runs: 312, next: 'On event' },
  { id: 'au3', name: 'Daily standup notes', trigger: 'Weekdays 08:45', enabled: false, lastRun: 'failed', runs: 41, next: 'Paused' },
  { id: 'au4', name: 'Invoice extraction', trigger: 'File added to /Invoices', enabled: true, lastRun: 'success', runs: 27, next: 'On event' },
]

export const projects = [
  { id: 'pricing-scraper', name: 'pricing-scraper', description: 'Scrapes competitor pricing pages into normalised JSON.', lang: 'Python', files: 14, updated: '5m ago', status: 'running' },
  { id: 'nexora-web', name: 'nexora-web', description: 'Marketing site built with Vue 3 and Vite.', lang: 'TypeScript', files: 86, updated: '1d ago', status: 'error' },
  { id: 'data-notebooks', name: 'data-notebooks', description: 'Exploratory analysis notebooks for growth metrics.', lang: 'Python', files: 9, updated: '1w ago', status: 'idle' },
]
