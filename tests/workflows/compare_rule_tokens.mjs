// Optional offline replay. No prompt text or vocabulary is sent to a service.
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const baseline = 'b0bdcb2a109ae15a811246b0e08157c606d8cdcf'
const cwd = fileURLToPath(new URL('../../', import.meta.url))
const args = process.argv.slice(2)
const countOnly = args.at(-1) === '--count'
if (countOnly) args.pop()
const p2 = args.at(-1) === '--p2'
const p1 = p2 || args.at(-1) === '--p1'
if (p1) args.pop()
const [vocabulary, log] = args
if (!vocabulary || args.length > 2 || (countOnly && (log || p1))) {
  throw new Error('Usage: node compare_rule_tokens.mjs VOCAB.tiktoken [[SUCCESS_LOG] [--p1|--p2] | --count]')
}
const raw = readFileSync(vocabulary)
const digest = createHash('sha256').update(raw).digest('hex')
if (!countOnly) console.log('baseline', baseline, 'vocabulary SHA256', digest)
const ranks = new Map()
for (const line of raw.toString('utf8').trim().split(/\r?\n/)) {
  const [piece, rank] = line.split(' ')
  if (!piece || !/^\d+$/.test(rank)) throw new Error('Invalid BPE vocabulary')
  ranks.set(Buffer.from(piece, 'base64').toString('latin1'), Number(rank))
}
for (let i = 0; i < 256; i++) {
  if (!ranks.has(String.fromCharCode(i))) throw new Error('Missing byte in vocabulary')
}

// Same UTF-8 byte merges and pre-segmentation as the initial estimate.
// The active model's tokenizer, hidden context and cache billing are not measured.
const pattern = /[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]*[\p{Ll}\p{Lm}\p{Lo}\p{M}]+(?:'s|'t|'re|'ve|'m|'ll|'d)?|[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]+[\p{Ll}\p{Lm}\p{Lo}\p{M}]*(?:'s|'t|'re|'ve|'m|'ll|'d)?|\p{N}{1,3}| ?[^\s\p{L}\p{N}]+[\r\n/]*|\s*[\r\n]+|\s+(?!\S)|\s+/gu;
const counts = new Map()
function countPiece(piece) {
  if (counts.has(piece)) return counts.get(piece)
  const bytes = Buffer.from(piece).toString('latin1')
  if (ranks.has(bytes)) return 1
  const tokens = [...bytes]
  while (tokens.length > 1) {
    let best = Infinity
    let at = -1
    for (let i = 0; i + 1 < tokens.length; i++) {
      const rank = ranks.get(tokens[i] + tokens[i + 1])
      if (rank < best) {
        best = rank
        at = i
      }
    }
    if (at === -1) break
    tokens.splice(at, 2, tokens[at] + tokens[at + 1])
  }
  counts.set(piece, tokens.length)
  return tokens.length
}

function count(...sections) {
  let total = 0
  for (const section of sections) {
    const pieces = section.match(pattern) || []
    if (pieces.join('') !== section) throw new Error('Invalid segmentation')
    for (const piece of pieces) total += countPiece(piece)
  }
  return total
}

// Reuse the exact same BPE counter on frozen evaluation inputs and responses.
if (countOnly) {
  const texts = JSON.parse(readFileSync(0, 'utf8'))
  if (!Array.isArray(texts) || !texts.every(x => typeof x === 'string')) {
    throw new Error('Expected a JSON array of texts on stdin')
  }
  console.log(JSON.stringify({ digest, tokens: texts.map(x => count(x)) }))
  process.exit(0)
}

function run(command, ...args) {
  return execFileSync(command, args, { cwd, encoding: 'utf8' })
}
function group(...args) {
  return run('python3', '-B', 'scripts/read_rules.py', ...args)
}
function part(text, from, to) {
  return text.match(/[^\n]*\n|[^\n]+$/g).slice(from - 1, to).join('')
}
function saving(before, after) {
  return ((1 - after / before) * 100).toFixed(1) + '%'
}

const paths = ['Codex自定义指令.md', 'skills/prompt-optimization/SKILL.md', 'core/00-core.md',
  'core/10-task-flow.md', 'templates/task-flow-template.md', '.agents/skills/README.md']
const [main, prompt, core, task, template, index] = paths.map(file => run('git', 'show', baseline + ':' + file))
const preview = readFileSync(cwd + paths[1], 'utf8')
const entry = group('entry')
const engineering = group('engineering')
const delivery = group('git')

// Fixed historical ranges refer only to the immutable old revision, never to the new files.
console.log('场景 | 旧整份 | 旧节选 | 新分组 | 比整份减少 | 比节选减少')
function compare(name, full, excerpt, current) {
  console.log([name, full, excerpt, current, saving(full, current), saving(excerpt, current)].join(' | '))
}
compare('普通 L0', count(main, prompt), count(part(main, 1, 84), part(main, 156, 165), prompt),
  count(entry, preview))
compare('工程启动', count(main, prompt, core, task, template),
  count(main, prompt, core, part(task, 1, 111), part(task, 147, 157), part(template, 1, 84)),
  count(entry, preview, engineering))
compare('仅提交或推送', count(main, core, task, template),
  count(main, part(core, 1, 4), part(core, 39, 51), part(core, 149, 169),
    part(task, 38, 48), part(task, 207, 218), part(template, 1, 4)),
  count(entry, delivery))
compare('常规能力索引', count(index), count(part(index, 1, 18), part(index, 44, 50), part(index, 57, 59)),
  count(group('skills')))

function reuse(name, original) {
  const key = original.split(']')[0].split(' ')[1]
  const reply = group(name, '--seen', key)
  if (!reply.includes('] 未变')) throw new Error('Rules changed during measurement')
  return reply
}
function pair(name, before, after) {
  console.log(name, before, '→', after, saving(before, after))
}
const steps = engineering.slice(engineering.indexOf('## 工程九步\n'))
if (!steps.startsWith('## 工程九步') || (steps.match(/^### \d\. /gm) || []).length !== 9) {
  throw new Error('Incomplete nine-step template')
}
pair('九步说明正文（工程启动的子集）', count(part(template, 5, 84)), count(steps))
pair('同会话再次核对入口与工程组', count(entry, engineering),
  count(reuse('entry', entry), reuse('engineering', engineering)))
if (log) {
  const summary = run('python3', '-B', 'scripts/summarize_log.py', resolve(log), '0')
  pair('同一成功日志全文与摘要', count(readFileSync(log, 'utf8')), count(summary))
}
if (p1) {
  const s = JSON.parse(run('python3', '-B', 'tests/workflows/context_samples.py'))
  console.log('P1 baseline', s.base)
  pair('历史整份与摘要', count(s.archive), count(s.summary))
  pair('历史节选与摘要', count(s.excerpt), count(s.summary))
  pair('证据首次核对', count(s.evidence), count(s.evidence, s.first))
  pair('证据再次核对', count(s.evidence), count(s.repeat))
  pair('证据两轮合计', 2 * count(s.evidence), count(s.evidence, s.first, s.repeat))
  const trace = 'core/20-diff-traceability.md'
  const oldRule = run('git', 'show', s.base + ':' + trace)
  const currentRule = readFileSync(cwd + trace, 'utf8')
  pair('证据两轮含一次追溯规则全文', count(oldRule, s.evidence, s.evidence),
    count(currentRule, s.evidence, s.first, s.repeat))
  pair('能力首次读取', count(...s.pages), count(s.initial))
  pair('能力再次读取', count(...s.pages), count(s.again))
  pair('能力两轮合计', 2 * count(...s.pages), count(s.initial, s.again))
  pair('能力同批重复', 2 * count(...s.pages), count(s.initial))
}
if (p2) {
  const s = JSON.parse(run('python3', '-B', 'tests/workflows/context_samples.py', '--p2'))
  const previous = file => run('git', 'show', s.base + ':' + file)
  const oldPreview = previous(paths[1])
  const evidenceSections = read => [[paths[4], '## 草案和验证的补充写法'], [paths[3], '## 交付证据只读检查']]
    .map(([file, heading]) => {
      const body = read(file)
      const start = body.indexOf(heading + '\n')
      if (start === -1) throw new Error('Missing evidence section: ' + heading)
      return body.slice(start)
    })
  console.log('P2 baseline', s.base)
  pair('整条任务记录（' + s.rows + ' 行版本证据）', count(s.source), count(s.compact))
  pair('同时计入一次证据规则正文', count(s.source, ...evidenceSections(previous)),
    count(s.compact, ...evidenceSections(file => readFileSync(cwd + file, 'utf8'))))
  pair('提示词 Skill 全文', count(oldPreview), count(preview))
  pair('普通 L0 输入', count(entry, oldPreview), count(entry, preview))
  pair('新工程启动输入', count(entry, oldPreview, engineering), count(entry, preview, engineering))
  // Fixed first-turn outputs from two independent runs. Never generate or grade replies here.
  const samples = JSON.parse(readFileSync(cwd + 'tests/workflows/preview_samples.json', 'utf8'))
  if (samples.length !== 4) throw new Error('Incomplete preview samples')
  for (const { case: name, request, before, after } of samples) {
    const id = request.match(/\d{12}/)?.[0]
    if (!id || !before.includes(id) || !after.includes(id)) throw new Error('Missing preview ID')
    pair(name + '预览正文', count(before), count(after))
  }
  pair('四次预览正文合计', count(...samples.map(s => s.before)), count(...samples.map(s => s.after)))
}
