// Run during the isolated HA fixture's --playback-window. Requires Playwright,
// Chrome and Edge on the machine that can reach the loopback-only lab.
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')
const root = path.resolve(process.argv[2] || '.')
if (!/^mini-nvr-hd-audio-[a-z0-9_-]+$/.test(path.basename(root))) {
  throw Error('Pass the temporary directory printed by the HA audio lab')
}

async function check(channel, base, password) {
  const browser = await chromium.launch({
    channel, headless: true, args: ['--autoplay-policy=no-user-gesture-required']
  })
  try {
    const ctx = await browser.newContext({
      timezoneId: 'UTC', httpCredentials: {username: 'viewer', password, origin: base}
    })
    const page = await ctx.newPage()
    page.setDefaultTimeout(15000)
    await page.goto(base + '/#playback')
    await page.locator('#pbCam option[value=cam01]').waitFor({state: 'attached'})
    await page.click('button[data-tab=playback]:visible')
    await page.selectOption('#pbCam', 'cam01')
    await page.click('#pbTabSegments')
    await page.evaluate(async () => {
      const ac = new AudioContext()
      await ac.resume()
      const player = document.querySelector('#player')
      const src = ac.createMediaElementSource(player)
      const analyser = ac.createAnalyser()
      const gain = ac.createGain()
      analyser.fftSize = 4096
      gain.gain.value = 0
      src.connect(analyser).connect(gain).connect(ac.destination)
      window.measure = () => {
        const data = new Float32Array(analyser.frequencyBinCount)
        analyser.getFloatFrequencyData(data)
        const peak = Math.max(...data)
        return {
          width: player.videoWidth, seconds: player.currentTime,
          decoded: player.webkitAudioDecodedByteCount,
          hz: Math.round(data.indexOf(peak) * ac.sampleRate / analyser.fftSize),
          error: player.error?.code
        }
      }
    })
    for (const quality of ['hd', 'sd']) {
      await page.selectOption('#pbQuality', quality)
      const row = page.locator('#segmentRows tr[data-playable="1"]').filter({
        has: page.locator('.seg-stream.' + quality)
      }).first()
      await row.click()
      await page.click('#playFile')
      await page.waitForFunction(() => document.querySelector('#player').currentTime > 1.6)
      const result = await page.evaluate(() => window.measure())
      console.log(channel, quality, result)
      const hd = quality === 'hd'
      if (result.error || result.width !== (hd ? 1920 : 768) || !result.decoded ||
          Math.abs(result.hz - (hd ? 880 : 440)) > 20) throw Error('Unexpected decoded stream')
    }
  } finally {
    await browser.close()
  }
}

async function main() {
  const {port} = JSON.parse(fs.readFileSync(path.join(root, 'playback.json')))
  const {viewer_password: pwd} = JSON.parse(fs.readFileSync(path.join(root, 'data/options.json')))
  if (!Number.isInteger(port) || !/^[a-f0-9]{20}$/.test(pwd)) throw Error('Invalid lab settings')
  await Promise.all(['chrome', 'msedge'].map(channel =>
    check(channel, 'http://127.0.0.1:' + port, pwd)))
}

main().catch(error => {
  console.error(error.message)
  process.exitCode = 1
})
