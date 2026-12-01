export type TaskStatus = 'planning' | 'running' | 'awaiting_approval' | 'completed' | 'failed' | 'queued' | 'paused'
export type StepStatus = 'done' | 'active' | 'pending' | 'failed' | 'skipped'
export type ToolKind = 'browser' | 'terminal' | 'editor' | 'search' | 'file' | 'email' | 'python' | 'think' | 'http' | 'slides' | 'chart' | 'site' | 'agents' | 'app'

export interface PlanStep {
  id: string
  title: string
  status: StepStatus
}

export interface TaskEvent {
  id: string
  stepId: string
  kind: ToolKind
  label: string
  detail?: string
  time: string
  status: 'done' | 'active' | 'failed'
  /** Raw tool output (terminal text, file content…) when produced by the backend runtime. */
  output?: string
  /** Task-relative path of a browser screenshot. */
  image?: string
  /** Page the browser was on. */
  url?: string
}

/** A file attached to a message or task. `id` is set once uploaded to the backend. */
export interface Attachment {
  id?: string
  name: string
  type: string
  size: string
}

/** Steering instructions, follow-ups and agent replies inside a task. */
export interface TaskMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  time: string
  kind: 'instruction' | 'followup' | 'summary'
  attachments?: Attachment[]
  /** Number of task events when the message was posted. */
  at?: number
}

export interface Usage {
  inputTokens: number
  outputTokens: number
  cost: number
}

export interface ApprovalRequest {
  title: string
  description: string
  tool: string
  risk: 'low' | 'medium' | 'high'
  payload: string
}

export interface Task {
  id: string
  title: string
  prompt: string
  status: TaskStatus
  tags: string[]
  model: string
  createdAt: string
  updatedAt: string
  duration?: string
  steps: PlanStep[]
  events: TaskEvent[]
  approval?: ApprovalRequest
  error?: { message: string; detail: string }
  result?: { summary: string; artifacts: { name: string; type: string; size: string }[] }
  live?: boolean
  kind?: 'task' | 'research' | 'automation' | 'subagent'
  /** Sub-agents: the lead task's id. */
  parentId?: string
  /** Lead task: ids of the sub-agents it spawned (wide research). */
  children?: string[]
  playbookId?: string
  /** Memory fact ids learned from this task. */
  learned?: string[]
  thread?: TaskMessage[]
  attachments?: Attachment[]
  sources?: Citation[]
  usage?: Usage
  shareToken?: string
  automationId?: string
}

export interface Citation {
  id: number
  title: string
  domain: string
  url: string
  snippet: string
  relevance: number
  color: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  createdAt: string
  thoughtFor?: number
  tools?: { kind: ToolKind; label: string }[]
  attachments?: Attachment[]
  streaming?: boolean
  feedback?: 'up' | 'down'
  sources?: { id: number; title: string; domain: string; url: string; snippet?: string }[]
}

export interface Conversation {
  id: string
  title: string
  model: string
  updatedAt: string
  group: 'Today' | 'Yesterday' | 'Previous 7 days' | 'Older'
  pinned?: boolean
  messages: ChatMessage[]
}

export interface ModelInfo {
  id: string
  name: string
  provider: string
  tier: 'fast' | 'balanced' | 'reasoning' | 'local'
  description: string
  context: string
  speed: number
  quality: number
  cost: string
  capabilities: string[]
  enabled: boolean
}

export interface FileItem {
  id: string
  name: string
  type: 'folder' | 'pdf' | 'docx' | 'pptx' | 'xlsx' | 'png' | 'md' | 'py' | 'csv' | 'json' | 'html' | 'txt'
  size: string
  modified: string
  source: string
  folder: string
  starred?: boolean
}

export interface ToolInfo {
  id: string
  name: string
  description: string
  category: 'Web' | 'Code' | 'Files' | 'Communication' | 'Data' | 'Media'
  permission: 'auto' | 'ask' | 'blocked'
  uses: number
  enabled: boolean
  icon: string
}

export interface ToolRun {
  id: string
  tool: string
  action: string
  task: string
  status: 'success' | 'error' | 'running' | 'denied'
  duration: string
  time: string
}

export interface MemoryFact {
  id: string
  text: string
  category: 'Preference' | 'Profile' | 'Project' | 'Contact' | 'Workflow'
  source: string
  confidence: number
  scope: 'Global' | 'Project'
  enabled: boolean
  updated: string
}

export interface NotificationItem {
  id: string
  kind: 'approval' | 'success' | 'error' | 'info'
  title: string
  body: string
  time: string
  read: boolean
  to?: string
}

export interface ActivityLog {
  id: string
  time: string
  level: 'info' | 'warn' | 'error' | 'debug'
  source: string
  message: string
  actor: string
}
