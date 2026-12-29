import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const frontendDir = path.resolve(here, '..')
const rootDir = path.resolve(frontendDir, '..')

function read(file) {
  return fs.readFileSync(file, 'utf8')
}

function walk(dir, exts) {
  const out = []
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) out.push(...walk(full, exts))
    else if (exts.some((ext) => entry.name.endsWith(ext))) out.push(full)
  }
  return out
}

test('frontend source does not bypass apiFetch with raw fetch', () => {
  const allowed = new Set([
    path.join(frontendDir, 'src/api/index.ts'),
    path.join(frontendDir, 'src/main.ts'),
  ])
  const violations = []
  for (const file of walk(path.join(frontendDir, 'src'), ['.ts', '.vue'])) {
    if (allowed.has(file)) continue
    const lines = read(file).split(/\r?\n/)
    lines.forEach((line, index) => {
      const hit = /(^|[^\w.])fetch\s*\(/.test(line)
      if (hit && !/blobUrl|blob:|data:/.test(line)) {
        violations.push(`${path.relative(frontendDir, file)}:${index + 1}`)
      }
    })
  }
  assert.deepEqual(violations, [], `发现绕过统一 API 封装的原始 fetch：${violations.join(', ')}`)
})

test('release version stays consistent across entry points', () => {
  const rootPkg = JSON.parse(read(path.join(rootDir, 'package.json')))
  const fePkg = JSON.parse(read(path.join(frontendDir, 'package.json')))
  const gradle = read(path.join(frontendDir, 'android/app/build.gradle'))
  const server = read(path.join(rootDir, 'server.py'))
  const profile = read(path.join(frontendDir, 'src/components/ProfileView.vue'))

  const version = fePkg.version
  assert.equal(rootPkg.version, version)
  assert.match(gradle, new RegExp(`versionName "${version.replace(/\\./g, '\\.')}"`))
  assert.match(server, new RegExp(`version="${version.replace(/\\./g, '\\.')}"`))
  assert.ok(profile.includes(`v${version}`), `ProfileView 未显示 v${version}`)
})

test('register password hint matches backend validation', () => {
  const profile = read(path.join(frontendDir, 'src/components/ProfileView.vue'))
  assert.ok(profile.includes('placeholder="至少 8 位"'))
  assert.ok(profile.includes("密码长度需为 8-128 位"))
})
