/**
 * Captures every screen of the running app into design/mockups/<area>/impl-*.png
 * (the implementation captures referenced by design/REFERENCE_INDEX.md).
 *
 *   npm i -D puppeteer-core @sparticuz/chromium   # or point executablePath at a local Chrome
 *   npm run dev &                                  # app on :5173
 *   node scripts/capture-mockups.mjs [regex]       # optional filter, e.g. 'settings|mobile'
 *
 * In minimal Linux containers without system NSS libs, set
 *   AWS_LAMBDA_JS_RUNTIME=nodejs22.x AWS_EXECUTION_ENV=AWS_Lambda_nodejs22.x
 * so @sparticuz/chromium unpacks its bundled shared libraries.
 */
import chromium from '@sparticuz/chromium';
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
const OUT = process.env.OUT || new URL("../../design/mockups", import.meta.url).pathname;
const only = process.argv[2] ? new RegExp(process.argv[2]) : null;
fs.mkdirSync(OUT, { recursive: true });
const B = process.env.BASE_URL || 'http://localhost:5173';
const D = [1440, 900], T = [1024, 768], M = [390, 844];
const wait = (ms) => new Promise(r => setTimeout(r, ms));
const shots = [
  ['dashboard/impl-dashboard-dark', '/', D],
  ['dashboard/impl-dashboard-light', '/', D, 'light'],
  ['chat/impl-chat-empty', '/chat', D],
  ['chat/impl-chat-active', '/chat/c1', D],
  ['chat/impl-chat-streaming', '/chat/c2', D, 'dark', async p => { await p.type('textarea', 'Plan the Q4 data migration'); await p.keyboard.press('Enter'); await wait(2600); }],
  ['tasks/impl-task-list-approval', '/tasks', D],
  ['tasks/impl-task-approval-detail', '/tasks/NX-147', D],
  ['execution/impl-agent-execution-live', '/tasks/NX-148', D],
  ['execution/impl-agent-planning', '/', D, 'dark', async p => { await p.type('textarea', 'Find 3 coworking spaces in Kigali under $200/month'); await p.keyboard.press('Enter'); await wait(900); }],
  ['tasks/impl-task-completed', '/tasks/NX-145', D],
  ['tasks/impl-task-failed', '/tasks/NX-143', D],
  ['execution/impl-terminal-step', '/tasks/NX-146', D],
  ['browser/impl-browser-workspace', '/browser', D],
  ['browser/impl-browser-tab-article', '/browser', D, 'dark', async p => { const t = await p.$$('.btab'); await t[2].click(); await wait(300); }],
  ['research/impl-research-start', '/research', D],
  ['research/impl-research-report-citations', '/research/r1', D, 'dark', async p => { await p.hover('.cite[data-cite="3"]'); await wait(300); }],
  ['research/impl-research-sources-tab', '/research/r1', D, 'dark', async p => { const t = await p.$$('.nx-tabs .tab'); await t[1].click(); await wait(300); }],
  ['files/impl-files-spreadsheet', '/files?f=f3', D],
  ['files/impl-files-pdf', '/files?f=f1', D],
  ['files/impl-files-docx', '/files?f=f2', D],
  ['files/impl-files-grid-image', '/files?f=f5', D, 'dark', async p => { await p.click('[aria-label="Grid view"]'); await wait(200); }],
  ['projects/impl-projects-list', '/projects', D],
  ['projects/impl-project-workspace', '/projects/pricing-scraper', D],
  ['projects/impl-project-git', '/projects/pricing-scraper', D, 'dark', async p => { await p.click('[aria-label="Source control"]'); await wait(200); }],
  ['memory/impl-memory-overview', '/memory/overview', D],
  ['memory/impl-memory-facts-edit', '/memory/facts', D, 'dark', async p => { const r = await p.$$('.fact'); await r[0].click(); await wait(200); }],
  ['memory/impl-knowledge-base', '/memory/knowledge', D],
  ['tools/impl-tool-directory', '/tools/directory', D],
  ['tools/impl-tool-history', '/tools/history', D],
  ['automations/impl-automations-list', '/automations', D],
  ['automations/impl-automation-editor', '/automations/au1', D],
  ['settings/impl-settings-general', '/settings/general', D],
  ['settings/impl-settings-models', '/settings/models', D],
  ['settings/impl-model-picker', '/chat', D, 'dark', async p => { await p.click('.mp-btn'); await wait(250); }],
  ['settings/impl-settings-security', '/settings/security', D],
  ['settings/impl-settings-permissions', '/settings/permissions', D],
  ['settings/impl-settings-storage', '/settings/storage', D],
  ['settings/impl-settings-diagnostics', '/settings/diagnostics', D],
  ['settings/impl-settings-activity-logs', '/settings/activity', D],
  ['identity/impl-global-search', '/', D, 'dark', async p => { await p.keyboard.down('Control'); await p.keyboard.press('k'); await p.keyboard.up('Control'); await wait(250); await p.keyboard.type('pric'); await wait(200); }],
  ['identity/impl-notification-center', '/', D, 'dark', async p => { await p.click('.sb-head [aria-label="Notifications"]'); await wait(350); }],
  ['identity/impl-light-execution', '/tasks/NX-148', D, 'light'],
  ['identity/impl-light-research', '/research/r1', D, 'light'],
  ['identity/impl-light-project', '/projects/pricing-scraper', D, 'light'],
  ['responsive/impl-desktop-collapsed-sidebar', '/tasks', D, 'dark', async p => { await p.click('[aria-label="Collapse sidebar"]'); await wait(400); }],
  ['responsive/impl-tablet-dashboard', '/', T],
  ['responsive/impl-tablet-task', '/tasks/NX-148', T],
  ['responsive/impl-mobile-dashboard', '/', M],
  ['responsive/impl-mobile-task', '/tasks/NX-148', M],
  ['responsive/impl-mobile-task-computer', '/tasks/NX-148', M, 'dark', async p => { const b = await p.$$('.seg button'); await b[1].click(); await wait(300); }],
  ['responsive/impl-mobile-chat', '/chat/c1', M],
  ['responsive/impl-mobile-nav-drawer', '/', M, 'dark', async p => { await p.click('[aria-label="Open menu"]'); await wait(400); }],
  ['responsive/impl-mobile-light-research', '/research/r1', M, 'light'],
];
const browser = await puppeteer.launch({ executablePath: await chromium.executablePath(), args: chromium.args, headless: true });
const errors = [];
for (const [name, path, [w, h], theme = 'dark', action] of shots) {
  if (only && !only.test(name)) continue;
  const page = await browser.newPage();
  await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errors.push(`${name}: [${m.type()}] ${m.text()}`) });
  page.on('pageerror', e => errors.push(`${name}: [pageerror] ${e.message}`));
  await page.evaluateOnNewDocument((t) => { localStorage.setItem('nexora.theme', t); localStorage.removeItem('nexora.sidebar'); }, theme);
  await page.goto(B + path, { waitUntil: 'networkidle0' });
  await page.evaluate(() => document.fonts.ready);
  await wait(450);
  if (action) await action(page);
  const file = `${OUT}/${name}.png`;
  fs.mkdirSync(file.substring(0, file.lastIndexOf('/')), { recursive: true });
  await page.screenshot({ path: file });
  await page.close();
}
await browser.close();
console.log('ERRORS:\n' + (errors.join('\n') || 'none'));
