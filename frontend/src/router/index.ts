import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuth } from '@/stores/auth'

const routes: RouteRecordRaw[] = [
  // Standalone pages (no app shell). `public` pages are reachable without signing in.
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { title: 'Sign in', standalone: true, public: true } },
  { path: '/share/:token', name: 'share', component: () => import('@/views/SharedTaskView.vue'), meta: { title: 'Shared task', standalone: true, public: true } },
  { path: '/', name: 'home', component: () => import('@/views/DashboardView.vue'), meta: { title: 'Home' } },
  { path: '/chat/:id?', name: 'chat', component: () => import('@/views/ChatView.vue'), meta: { title: 'Chat' } },
  { path: '/tasks', name: 'tasks', component: () => import('@/views/TasksView.vue'), meta: { title: 'Tasks' } },
  { path: '/tasks/:id', name: 'task', component: () => import('@/views/TaskDetailView.vue'), meta: { title: 'Task', bare: true } },
  { path: '/browser', name: 'browser', component: () => import('@/views/BrowserView.vue'), meta: { title: 'Browser' } },
  { path: '/research/:id?', name: 'research', component: () => import('@/views/ResearchView.vue'), meta: { title: 'Research' } },
  { path: '/files', name: 'files', component: () => import('@/views/FilesView.vue'), meta: { title: 'Files' } },
  { path: '/projects', name: 'projects', component: () => import('@/views/ProjectsView.vue'), meta: { title: 'Projects' } },
  { path: '/projects/:id', name: 'project', component: () => import('@/views/ProjectWorkspaceView.vue'), meta: { title: 'Project', bare: true } },
  { path: '/memory', redirect: '/memory/overview' },
  { path: '/memory/:tab(overview|facts|knowledge)', name: 'memory', component: () => import('@/views/MemoryView.vue'), meta: { title: 'Memory' } },
  { path: '/tools', redirect: '/tools/directory' },
  { path: '/tools/:tab(directory|history)', name: 'tools', component: () => import('@/views/ToolsView.vue'), meta: { title: 'Tools' } },
  { path: '/playbooks', name: 'playbooks', component: () => import('@/views/PlaybooksView.vue'), meta: { title: 'Playbooks' } },
  { path: '/sites', name: 'sites', component: () => import('@/views/SitesView.vue'), meta: { title: 'Sites' } },
  { path: '/automations', name: 'automations', component: () => import('@/views/AutomationsView.vue'), meta: { title: 'Automations' } },
  { path: '/automations/:id', name: 'automation', component: () => import('@/views/AutomationEditorView.vue'), meta: { title: 'Automation' } },
  {
    path: '/settings',
    component: () => import('@/views/settings/SettingsLayout.vue'),
    meta: { title: 'Settings' },
    children: [
      { path: '', redirect: '/settings/general' },
      { path: 'general', name: 'settings-general', component: () => import('@/views/settings/GeneralSettings.vue'), meta: { title: 'General' } },
      { path: 'models', name: 'settings-models', component: () => import('@/views/settings/ModelSettings.vue'), meta: { title: 'Models' } },
      { path: 'search', name: 'settings-search', component: () => import('@/views/settings/SearchSettings.vue'), meta: { title: 'Web search' } },
      { path: 'connectors', name: 'settings-connectors', component: () => import('@/views/settings/ConnectorsSettings.vue'), meta: { title: 'Connectors' } },
      { path: 'notifications', name: 'settings-notifications', component: () => import('@/views/settings/NotificationSettings.vue'), meta: { title: 'Notifications' } },
      { path: 'security', name: 'settings-security', component: () => import('@/views/settings/SecuritySettings.vue'), meta: { title: 'Security' } },
      { path: 'permissions', name: 'settings-permissions', component: () => import('@/views/settings/BrowserPermissions.vue'), meta: { title: 'Browser permissions' } },
      { path: 'storage', name: 'settings-storage', component: () => import('@/views/settings/StorageSettings.vue'), meta: { title: 'Storage' } },
      { path: 'diagnostics', name: 'settings-diagnostics', component: () => import('@/views/settings/DiagnosticsSettings.vue'), meta: { title: 'Diagnostics' } },
      { path: 'activity', name: 'settings-activity', component: () => import('@/views/settings/ActivityLogs.vue'), meta: { title: 'Activity logs' } },
    ],
  },
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { title: 'Not found' } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

// Accounts are only enforced when the backend runs with Supabase auth (see stores/auth.ts).
router.beforeEach(async (to) => {
  if (to.meta.public) return true
  const auth = useAuth()
  if (await auth.init()) return true
  return { name: 'login', query: to.fullPath !== '/' ? { next: to.fullPath } : {} }
})

router.afterEach((to) => {
  document.title = `${(to.meta.title as string) ?? 'Nexora'} · Nexora`
})

export default router
