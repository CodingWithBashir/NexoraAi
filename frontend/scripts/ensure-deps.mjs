// Runs before `npm run dev` / `preview`: if package.json gained dependencies since the last
// install (e.g. after a git pull), install them instead of letting Vite fail with
// "Failed to resolve import …".
import { existsSync, readFileSync } from 'node:fs'
import { execSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const pkg = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'))
const wanted = Object.keys({ ...pkg.dependencies, ...pkg.devDependencies })
const missing = wanted.filter((name) => !existsSync(join(root, 'node_modules', name, 'package.json')))

if (missing.length) {
  console.log(`\n[nexora] Missing dependencies: ${missing.join(', ')} — running npm install…\n`)
  execSync('npm install --no-audit --no-fund', { cwd: root, stdio: 'inherit' })
}
