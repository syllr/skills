#!/usr/bin/env node
// 检查仓库内 AGENTS.md：标记、篇幅、链接与锚点、失效引用、跨文件重复；可选检查变更目录是否同步更新 AGENTS.md。
// 用法：node .opencode/skills/agent-guide/assets/check-agents.mjs [--changed]
import {execFileSync} from 'node:child_process'
import {existsSync, readFileSync, readdirSync, statSync} from 'node:fs'
import {dirname, extname, join, relative, resolve} from 'node:path'
import {fileURLToPath} from 'node:url'

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', '..')
const IGNORE_DIRS = new Set(['node_modules', '.git', '.deploy', 'deepseek-harness', 'dist', 'lib', '.idea', 'target', 'data'])
const MAX_BLOCK_LINES = 100
const MAX_TOTAL_LINES = 160
const errors = []
const warnings = []

function walkAgents(dir, out = []) {
    for (const name of readdirSync(dir)) {
        const full = join(dir, name)
        const stat = statSync(full)
        if (stat.isDirectory()) {
            if (!IGNORE_DIRS.has(name)) walkAgents(full, out)
        } else if (name === 'AGENTS.md') out.push(full)
    }
    return out
}

const files = walkAgents(REPO).sort()
const contents = new Map(files.map((file) => [file, readFileSync(file, 'utf8')]))
const rootFile = join(REPO, 'AGENTS.md')

function headingSlugs(text) {
    return new Set(text.split('\n').filter((line) => /^#{1,6}\s/.test(line)).map((line) =>
        line.replace(/^#{1,6}\s+/, '').trim().toLowerCase().replace(/[`*_~]/g, '').replace(/[^\p{L}\p{N}\s-]/gu, '').replace(/\s+/g, '-')))
}

const slugs = new Map(files.map((file) => [file, headingSlugs(contents.get(file))]))

for (const file of files) {
    const rel = relative(REPO, file)
    const text = contents.get(file)
    const lines = text.split('\n')
    if (file !== rootFile) {
        const begin = text.indexOf('<!-- agent-guide:begin -->')
        const end = text.indexOf('<!-- agent-guide:end -->')
        if (begin === -1 || end === -1 || end < begin) errors.push(`${rel}: 缺少成对的 agent-guide 标记`)
        else {
            const blockLines = text.slice(begin, end).split('\n').length
            if (blockLines > MAX_BLOCK_LINES) errors.push(`${rel}: 标记块 ${blockLines} 行，超过上限 ${MAX_BLOCK_LINES}`)
        }
        if (lines.length > MAX_TOTAL_LINES) errors.push(`${rel}: 总行数 ${lines.length}，超过上限 ${MAX_TOTAL_LINES}`)
    }
    if (text.includes('ddd-guide')) errors.push(`${rel}: 残留旧名 ddd-guide`)
    if (/\.deploy\/deploy-(?:mbp|tyy)/.test(text)) errors.push(`${rel}: 引用已废弃的部署暂存目录`)
    if (rel !== 'docs/AGENTS.md' && /见\s*§/.test(text)) warnings.push(`${rel}: 存在纯编号引用「见 §」，请改为锚点链接`)

    const linkScanText = text.replace(/```[\s\S]*?```/g, '').replace(/`[^`\n]*`/g, '')
    for (const match of linkScanText.matchAll(/\[[^\]]*\]\(([^)]+)\)/g)) {
        const target = match[1].split(/\s+/)[0]
        if (/^(?:https?:|mailto:)/.test(target) || target.startsWith('#')) continue
        const [pathPart, anchor] = target.split('#')
        const resolved = pathPart === '' ? file : resolve(dirname(file), pathPart)
        if (!existsSync(resolved)) {
            errors.push(`${rel}: 链接目标不存在 ${target}`)
            continue
        }
        if (anchor !== undefined && extname(resolved) === '.md' && contents.has(resolved)) {
            const slug = decodeURIComponent(anchor).toLowerCase()
            if (!slugs.get(resolved).has(slug)) warnings.push(`${rel}: 锚点未找到 ${target}`)
        }
    }
}

function normalizeLine(line) {
    return line.replace(/^[-*\d.\s]+/, '').replace(/[`*_~]/g, '').replace(/\s+/g, ' ').trim()
}

const owners = new Map()
for (const file of files) {
    if (file === rootFile) continue
    for (const raw of contents.get(file).split('\n')) {
        if (/^\s*[-*]\s/.test(raw)) {
            const line = normalizeLine(raw)
            if (line.length < 16) continue
            if (line.includes('不属于这里') || line.includes('职责')) continue
            if (!owners.has(line)) owners.set(line, [])
            owners.get(line).push(relative(REPO, file))
        }
    }
}
for (const [line, where] of owners) {
    if (where.length > 1) warnings.push(`跨文件重复规则（${where.join('、')}）：${line.slice(0, 80)}`)
}

if (process.argv.includes('--changed')) {
    try {
        const changed = execFileSync('git', ['diff', '--name-only', 'HEAD'], {
            cwd: REPO,
            encoding: 'utf8'
        }).split('\n').filter(Boolean)
        const changedSet = new Set(changed)
        const dirs = new Set(changed.map((file) => dirname(file)).filter((dir) => dir !== '.' && dir !== 'docs'))
        for (const dir of dirs) {
            let cur = dir
            while (cur !== '.' && cur !== '') {
                const guide = join(cur, 'AGENTS.md').replaceAll('\\', '/')
                if (files.some((file) => relative(REPO, file).replaceAll('\\', '/') === guide) && !changedSet.has(guide)) {
                    warnings.push(`${guide}: 目录 ${dir} 有改动但该 AGENTS.md 未更新，请核对是否需要同步`)
                }
                cur = dirname(cur)
            }
        }
    } catch {
        warnings.push('--changed 检查跳过：无法读取 git 工作区状态')
    }
}

for (const item of warnings) console.warn(`警告: ${item}`)
for (const item of errors) console.error(`错误: ${item}`)
console.log(`检查 ${files.length} 份 AGENTS.md：${errors.length} 个错误，${warnings.length} 个警告`)
process.exit(errors.length > 0 ? 1 : 0)
