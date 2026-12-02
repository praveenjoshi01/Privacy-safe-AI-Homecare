// Records the demo video: drives the real UI with Playwright (1280x720 video),
// then cuts every wait for a model to ~3 s with ffmpeg. See README.md.
import { chromium } from 'playwright'
import { execFileSync, spawnSync } from 'node:child_process'
import { readFileSync, mkdirSync, rmSync, existsSync, readdirSync, renameSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const here = path.dirname(fileURLToPath(import.meta.url))
const root = path.resolve(here, '../..')
const out = path.join(here, 'out')
const FFMPEG = process.env.FFMPEG || '/opt/homebrew/bin/ffmpeg'
const BASE = process.env.DEMO_URL || 'http://localhost:5173'
const WAIT_SHOWN = 3 // seconds a model wait lasts in the final video

// Passwords are read from the README at run time; they are never printed or captioned.
const readme = readFileSync(path.join(root, 'README.md'), 'utf8')
const pw = (user) => {
  const m = readme.match(new RegExp('\\|\\s*`' + user + '`\\s*\\|[^|]*\\|\\s*`([^`]+)`'))
  if (!m) throw new Error(`no password for ${user} in README`)
  return m[1]
}

rmSync(out, { recursive: true, force: true })
mkdirSync(path.join(out, 'raw'), { recursive: true })

// ---- Romanian audio clip for scene 7 (macOS voice Ioana) ----
const audio = path.join(out, 'demo-ro.webm')
const sp = spawnSync('say', ['-v', 'Ioana', 'Doamna a dormit prost noaptea trecută. Rana de la călcâiul stâng arată mai bine.', '-o', path.join(out, 'demo-ro.aiff')])
if (sp.status !== 0) throw new Error('voice Ioana missing: use the fallback in docs/demo-video-flow.md')
execFileSync(FFMPEG, ['-y', '-loglevel', 'error', '-i', path.join(out, 'demo-ro.aiff'), '-c:a', 'libopus', audio])

const CAPTIONS = {
  0: 'Nursing documentation and shift handover. Dictate in your language, approve in German. Demo with synthetic data.',
  1: 'Ana is a nurse. Her language is Romanian. These are her visits.',
  2: 'Before the visit: what is known about the client. Sensor and wound findings, open tasks, earlier entries.',
  3: 'Ana dictates in Romanian. A model on this machine drafts the German entry. (About a minute; shortened.)',
  4: 'Each German sentence beside its Romanian version. Every sentence names its source. A finding nobody has reviewed yet is marked as preliminary.',
  5: 'Ana can change anything. Her own sentence is recorded as hers.',
  6: 'Nothing enters the record before the nurse approves. After approval the entry cannot be changed.',
  7: 'The same by voice. The speech is transcribed on this machine and the audio is not kept. The nurse first checks what the system heard.',
  8: 'The same dictation on a second model. The model is a replaceable part. (About a minute; shortened.)',
  9: 'Maria is the next nurse. Her handover is built only from approved entries. Drafts are never in it. She confirms she has read it.',
  10: 'Every action is in the audit log: who, what, when. No dictated text is logged.',
  11: 'Runs locally. Synthetic data only. Not yet reviewed by nurses or native speakers.',
}

const browser = await chromium.launch()
const ctx = await browser.newContext({
  viewport: { width: 1280, height: 720 },
  recordVideo: { dir: path.join(out, 'raw'), size: { width: 1280, height: 720 } },
})
await ctx.addInitScript(() => {
  const mk = () => {
    if (document.getElementById('__cap')) return
    const css = document.createElement('style')
    css.textContent = `
      #__cap{position:fixed;left:0;right:0;bottom:0;z-index:2147483646;padding:14px 60px 16px;background:rgba(15,23,42,.92);color:#fff;
        font:500 21px/1.35 -apple-system,Helvetica,Arial,sans-serif;text-align:center;pointer-events:none;display:none}
      body{padding-bottom:120px !important}
      #__cur{position:fixed;z-index:2147483647;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;border:3px solid #fff;
        background:rgba(220,38,38,.85);box-shadow:0 0 0 2px rgba(0,0,0,.5);pointer-events:none;transition:transform .08s}
      #__cur.down{transform:scale(1.7);background:rgba(250,204,21,.9)}`
    document.head.appendChild(css)
    const cap = document.createElement('div'); cap.id = '__cap'
    const cur = document.createElement('div'); cur.id = '__cur'
    document.body.append(cap, cur)
    const pos = () => { try { return JSON.parse(sessionStorage.getItem('__pos') || '[640,360]') } catch { return [640, 360] } }
    const place = ([x, y]) => { cur.style.left = x + 'px'; cur.style.top = y + 'px' }
    place(pos())
    addEventListener('mousemove', (e) => { place([e.clientX, e.clientY]); sessionStorage.setItem('__pos', JSON.stringify([e.clientX, e.clientY])) }, true)
    addEventListener('mousedown', () => cur.classList.add('down'), true)
    addEventListener('mouseup', () => cur.classList.remove('down'), true)
    const sync = () => { const t = sessionStorage.getItem('__cap') || ''; cap.textContent = t; cap.style.display = t ? 'block' : 'none' }
    sync(); setInterval(sync, 150)
  }
  if (document.body) mk(); else addEventListener('DOMContentLoaded', mk)
})
const page = await ctx.newPage()
const t0 = Date.now()
const now = () => (Date.now() - t0) / 1000
const PACE = 0.88 // keeps the whole video under 3.5 minutes
const sleep = (s) => page.waitForTimeout(s * 1000 * PACE)

const marks = [] // [{start, end}] in seconds of the raw video: sped up to WAIT_SHOWN
const scenes = [] // {n, start}
const startWait = () => ({ start: now() })
const endWait = (w) => marks.push({ start: w.start, end: now() })

async function scene(n) {
  scenes.push({ n, start: now() })
  await page.evaluate((t) => sessionStorage.setItem('__cap', t), CAPTIONS[n]).catch(() => {})
}
async function card(n, heading, sub, secs) {
  scenes.push({ n, start: now() })
  await page.goto('about:blank')
  await page.setContent(`<body style="margin:0;height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;
    background:linear-gradient(135deg,#0f172a,#1e3a5f);color:#fff;font-family:-apple-system,Helvetica,Arial,sans-serif;text-align:center;padding:0 90px;box-sizing:border-box">
    <div style="font-size:50px;font-weight:700;margin-bottom:28px">${heading}</div>
    <div style="font-size:27px;line-height:1.45;max-width:980px;opacity:.92">${sub}</div></body>`)
  await sleep(secs)
}
async function move(loc) {
  await loc.scrollIntoViewIfNeeded()
  await loc.evaluate((el) => el.scrollIntoView({ block: 'center', behavior: 'smooth' }))
  await sleep(0.7)
  const b = await loc.boundingBox()
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 30 })
  await sleep(0.5)
}
async function click(loc) {
  await move(loc)
  await page.mouse.down(); await sleep(0.15); await page.mouse.up()
  await sleep(0.4)
}
async function scrollBy(px, secs) {
  const steps = Math.ceil(secs * 10)
  for (let i = 0; i < steps; i++) { await page.mouse.wheel(0, px / steps); await sleep(0.1) }
}
async function login(user) {
  await page.goto(BASE)
  await page.evaluate(() => sessionStorage.setItem('__cap', ''))
  await sleep(0.8)
  await click(page.getByLabel('User name'))
  await page.keyboard.type(user, { delay: 70 })
  await click(page.getByLabel('Password'))
  await page.keyboard.type(pw(user), { delay: 45 }) // the field is type=password: shown masked
  await click(page.getByRole('button', { name: 'Sign in' }))
}
async function signOut() {
  await click(page.getByRole('button', { name: 'Sign out' }))
  await page.getByLabel('User name').waitFor()
}
const big = { timeout: 8 * 60 * 1000 }

// ---------- Scene 0
await card(0, 'Nursing documentation and shift handover', 'Dictate in your language, approve in German. Demo with synthetic data.', 5.5)

// ---------- Scene 1
await login('ana')
await page.getByRole('heading', { name: /my visits/i }).waitFor()
await scene(1)
await sleep(2)
const upcoming = page.locator('section[aria-label="Upcoming"], section[aria-label^="Today, still"]').first()
await upcoming.scrollIntoViewIfNeeded().catch(() => {})
await upcoming.evaluate((el) => el.scrollIntoView({ block: 'start', behavior: 'smooth' })).catch(() => {})
await sleep(6)

// ---------- Scene 2
await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }))
await sleep(0.5)
await scene(2)
await click(page.locator('a', { hasText: 'Rosa Egger' }).first())
await page.getByRole('heading', { name: 'Dictate' }).waitFor()
await sleep(2)
await page.evaluate(() => window.scrollTo({ top: 0 }))
await scrollBy(1500, 11)
await sleep(1.5)

// ---------- Scene 3
await scene(3)
await page.evaluate(() => document.getElementById('dictate-h').scrollIntoView({ block: 'start', behavior: 'smooth' }))
await sleep(1)
await page.getByLabel('Spoken language').selectOption({ label: 'Română' })
await sleep(0.8)
const modelSel = page.getByLabel('Model')
await move(modelSel)
await modelSel.selectOption('qwen3.8-27b')
await sleep(0.8)
const ta = page.getByRole('textbox').first()
await click(ta)
await page.keyboard.type('Doamna a dormit prost noaptea trecută. Rana de la călcâiul stâng arată mai bine.', { delay: 35 })
await sleep(0.8)
const create = page.getByRole('button', { name: 'Create draft', exact: true })
await click(create)
let w = startWait()
await page.waitForURL(/\/entries\//, big)
await page.getByRole('heading', { name: 'Draft', exact: true }).waitFor(big)
endWait(w)
await sleep(1)
const entryUrl = page.url()

// ---------- Scene 4
await scene(4)
await page.evaluate(() => window.scrollTo({ top: 0 }))
await sleep(3)
await scrollBy(300, 3)
const srcs = page.locator('details.sources > summary')
const n = await srcs.count()
await click(srcs.first())
await sleep(3)
// a sentence resting on a finding (has the preliminary badge), else the last one
const prelim = page.locator('details.sources:has(.badge.preliminary) > summary').first()
const hasPrelim = (await prelim.count()) > 0
const second = hasPrelim ? prelim : srcs.nth(n - 1)
await click(second)
await sleep(5)
if (!hasPrelim) console.log('NOTE: no preliminary badge in this draft')
await scrollBy(500, 3)
await sleep(1)

// ---------- Scene 5
await scene(5)
await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' }))
await sleep(1.2)
await click(page.getByRole('button', { name: 'Edit', exact: true }))
const boxes = page.getByLabel(/^Sentence \d+/)
const cnt = await boxes.count()
let target = boxes.first()
for (let i = 0; i < cnt; i++) if (/schlaf|Schlaf|Nacht/.test(await boxes.nth(i).inputValue())) { target = boxes.nth(i); break }
await click(target)
await page.keyboard.press('Meta+a')
await page.keyboard.type('Die Klientin hat in der Nacht schlecht geschlafen und wirkte am Morgen müde.', { delay: 30 })
await sleep(1)
w = startWait()
await click(page.getByRole('button', { name: 'Save changes' }))
await page.getByRole('button', { name: 'Approve' }).waitFor(big)
endWait(w)
await sleep(1)
const mine = page.locator('li', { hasText: 'wirkte am Morgen müde' }).locator('details.sources > summary').first()
await click(mine)
await page.getByText('Written by the nurse').first().waitFor({ state: 'visible', timeout: 10000 }) // fails the run if the product does not show it
await sleep(4.5)

// ---------- Scene 6
await scene(6)
await click(page.getByRole('button', { name: 'Approve', exact: true }))
await sleep(1.5)
await click(page.getByRole('button', { name: 'Yes, approve' }))
await page.getByText('This entry is in the record and cannot be changed').waitFor()
await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }))
await sleep(6)

// ---------- Scene 7
await click(page.getByRole('link', { name: '← Visit' }))
await click(page.getByRole('link', { name: '← My visits' }))
await scene(7)
await click(page.locator('a', { hasText: 'Gertrude Hofer' }).first())
await page.getByRole('heading', { name: 'Dictate' }).waitFor()
await sleep(1)
await click(page.getByRole('button', { name: 'Record audio' }))
await page.getByLabel('Spoken language').selectOption({ label: 'Română' })
await sleep(1)
const fileIn = page.locator('input[type=file]')
await fileIn.setInputFiles(audio)
await sleep(2)
await click(page.getByRole('button', { name: 'Create draft from audio' }))
w = startWait()
await page.waitForURL(/\/entries\//, big)
await page.getByRole('heading', { name: 'Draft', exact: true }).waitFor(big)
endWait(w)
const heard = page.locator('details', { hasText: 'What the system heard' }).first()
await heard.scrollIntoViewIfNeeded()
if (!(await heard.evaluate((d) => d.open))) await click(heard.locator('summary'))
await sleep(7)

// ---------- Scene 8
await click(page.getByRole('link', { name: '← Visit' }))
await scene(8)
await page.getByRole('heading', { name: 'Dictate' }).waitFor()
await sleep(1)
const cmp = page.locator('.compare').first()
const cmpSel = cmp.getByLabel('Compare with model')
await move(cmpSel)
await cmpSel.selectOption('gemma3-27b')
await sleep(1)
await click(cmp.getByRole('button', { name: 'Compare models' }))
w = startWait()
await sleep(1)
await cmp.getByRole('button', { name: 'Compare models' }).waitFor(big)
endWait(w)
await sleep(1)
await page.evaluate(() => document.getElementById('entries-h').scrollIntoView({ block: 'start', behavior: 'smooth' }))
await sleep(6)

// ---------- Scene 9
await signOut()
await login('maria')
await page.getByRole('heading', { name: /my visits/i }).waitFor()
await scene(9)
await sleep(1)
await click(page.locator('main a', { hasText: 'Rosa Egger' }).first())
await sleep(1.5)
await click(page.getByRole('link', { name: /read the handover for/ }))
w = startWait()
const ack = page.getByRole('button', { name: 'I have read this handover' })
await ack.waitFor(big)
endWait(w)
await page.evaluate(() => window.scrollTo({ top: 0 }))
await sleep(2)
await scrollBy(1100, 9)
await click(ack)
await page.getByText(/Acknowledged by maria/).waitFor()
await sleep(2.5)

// ---------- Scene 10
await signOut()
await login('admin')
await page.getByText(/records, newest first/).waitFor()
await scene(10)
await sleep(2)
const sel = page.getByLabel('Action')
await move(sel)
await sel.selectOption('approve')
await sleep(6)

// ---------- Scene 11
await page.evaluate(() => sessionStorage.setItem('__cap', ''))
await card(11, 'Runs locally. Synthetic data only.', 'Not yet reviewed by nurses or native speakers.', 6.5)

const tEnd = now()
const video = page.video()
await ctx.close()
await browser.close()
const rawPath = await video.path()
renameSync(rawPath, path.join(out, 'raw.webm'))
writeFileSync(path.join(out, 'marks.json'), JSON.stringify({ marks, scenes, tEnd }, null, 1))

// ---------- cut: speed every wait up to WAIT_SHOWN seconds
const parts = []
let cur = 0
const f = (x) => x.toFixed(3)
for (const m of marks) {
  if (m.start > cur) parts.push({ a: cur, b: m.start, speed: 1 })
  parts.push({ a: m.start, b: m.end, speed: (m.end - m.start) / WAIT_SHOWN })
  cur = m.end
}
parts.push({ a: cur, b: tEnd, speed: 1 })
const filt = parts.map((p, i) =>
  `[0:v]trim=start=${f(p.a)}:end=${f(p.b)},setpts=(PTS-STARTPTS)/${f(Math.max(p.speed, 1))},fps=25[v${i}]`)
filt.push(parts.map((_, i) => `[v${i}]`).join('') + `concat=n=${parts.length}:v=1:a=0,format=yuv420p[o]`)
execFileSync(FFMPEG, ['-y', '-loglevel', 'error', '-i', path.join(out, 'raw.webm'), '-filter_complex', filt.join(';'),
  '-map', '[o]', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-s', '1280x720', '-movflags', '+faststart', path.join(out, 'demo.mp4')])

// scene start times in the final video (for frame checks)
const shown = (t) => {
  let d = 0
  for (const m of marks) {
    if (t >= m.end) d += (m.end - m.start) - WAIT_SHOWN
    else if (t > m.start) d += (t - m.start) * (1 - WAIT_SHOWN / (m.end - m.start))
  }
  return t - d
}
writeFileSync(path.join(out, 'scenes.json'), JSON.stringify(scenes.map((s) => ({ n: s.n, t: +shown(s.start).toFixed(2) })), null, 1))
console.log('done:', path.join(out, 'demo.mp4'), 'entry', entryUrl.replace(BASE, ''))
