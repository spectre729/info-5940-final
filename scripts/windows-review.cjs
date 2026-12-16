// Launch exactly one authenticated, ephemeral Chrome profile on the pinned local origin.
// Bootstrap tokens are exchanged only over a private pipe and the verified loopback TLS session.
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const { readFileSync } = require('node:fs');
const { createHash, X509Certificate } = require('node:crypto');
const { createInterface } = require('node:readline');
const { connect } = require('node:tls');
const { join } = require('node:path');
const assert = require('node:assert/strict');

const origin = 'https://127.0.0.1:8775';
function checkPeer(endpoint, expected, actual, now = Date.now()) {
  assert.equal(endpoint, origin);
  assert.equal(actual.ca, false);
  assert.equal(actual.checkIP('127.0.0.1'), '127.0.0.1');
  assert.ok(Date.parse(actual.validFrom) <= now && now < Date.parse(actual.validTo));
  assert.equal(actual.fingerprint256, expected.fingerprint256);
}

function handshake(cert) {
  return new Promise((resolve, reject) => {
    const socket = connect({
      host: '127.0.0.1', port: 8775, minVersion: 'TLSv1.2',
      ca: cert.toString(), rejectUnauthorized: true,
    });
    socket.setTimeout(5000, () => socket.destroy(new Error('Local TLS timeout')));
    socket.once('error', reject);
    socket.once('secureConnect', () => {
      try {
        assert(socket.authorized);
        checkPeer(origin, cert, socket.getPeerX509Certificate());
        resolve();
      } catch (err) { reject(err); }
      finally { socket.end(); }
    });
  });
}

const mode = process.argv[2];
const mock = mode === 'rehearse';
let broker, browser, stage = 'startup';

async function start() {
  assert(['open','rehearse'].includes(mode));
  const cert = new X509Certificate(readFileSync(join(process.env.LOCALAPPDATA, 'INFO5940-B6', 'localhost.crt')));
  checkPeer(origin, cert, cert);
  if (mock) {
    assert.throws(() => checkPeer('https://127.0.0.1:8774', cert, cert));
    assert.throws(() => checkPeer(origin, {fingerprint256:'changed'}, cert));
    assert.throws(() => checkPeer(origin, cert, cert, Date.parse(cert.validTo)));
    assert.throws(() => checkPeer(origin, cert, {ca:false,checkIP:()=>undefined}));
  }
  const pin = createHash('sha256').update(cert.publicKey.export({type:'spki',format:'der'})).digest('base64');
  stage = 'isolated worker';
  broker = spawn('.venv/Scripts/python.exe', ['-B','-m','app.academic_review',mode],
    {stdio:['pipe','pipe','inherit'],windowsHide:true});
  const lines = createInterface({input:broker.stdout})[Symbol.asyncIterator]();
  let token = (await lines.next()).value;
  assert(typeof token === 'string' && /^[a-zA-Z0-9_-]{40,64}$/.test(token));
  stage = 'loopback TLS verification';
  await handshake(cert);
  stage = 'Chrome startup';
  browser = await chromium.launch({channel:'chrome',headless:mock,
    args:['--disable-background-networking','--ignore-certificate-errors-spki-list=' + pin]});
  const ctx = await browser.newContext({viewport:mock?{width:1360,height:900}:null,serviceWorkers:'block'});
  let runs = 0, opened = 0;
  ctx.on('request', request => {
    if (request.url() === origin + '/api/review/run') runs++;
  });
  // Only the offline rehearsal substitutes a destination. Live navigation
  // uses the browser's native anchor and redirect handling.
  if (mock) {
    await ctx.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin === origin) return route.continue();
      if (url.hostname !== 'jobs.example.test') return route.abort();
      opened++;
      return route.fulfill({contentType:'text/html', body:'<title>Mock posting</title>'});
    });
  }
  const page = await ctx.newPage();
  page.setDefaultTimeout(12000);
  const id = key => page.getByTestId(key);
  stage = 'private sign-in';
  await page.goto(origin);
  await id('token').fill(token);
  token = null;
  await id('signin').click();
  await id('review-search').waitFor();
  await page.waitForFunction(() => !document.querySelector('#workspace').inert);
  const state = async () => page.evaluate(async () =>
    (await (await fetch('/api/health',{cache:'no-store'})).json()).review);
  stage = 'budget verification';
  const info = await state();
  const second = info.limits.adzuna === 2;
  assert.deepEqual(info.limits,{adzuna:second ? 2 : 1, usajobs:0, gemini:2,total:second ? 4 : 3});
  if (second) assert.equal(info.attempts.adzuna, 'succeeded');
  assert.equal(runs,0);
  assert.equal(opened,0);
  assert.equal(info.blockers.length,0);
  if (info.locked) {
    assert(!mock && await id('review-search').isDisabled());
    console.log('Existing run retained. No further dispatch allowed.');
  } else {
    assert.deepEqual(info.remaining,{adzuna:1,gemini:2});
    assert.equal(info.used,second ? 1 : 0);
    assert(await id('review-search').isEnabled());
    assert.equal(await page.getByText(/calls remaining/).count(), 0);
  }
  if (!mock) {
    await page.bringToFront();
    if (!info.locked)
      console.log('Authenticated live GUI enabled at ' + origin + ' | Adzuna 1, Gemini 2, USAJOBS 0 | No search submitted.');
    return new Promise(resolve => {
      browser.once('disconnected',resolve);
      page.once('close',resolve);
      broker.once('exit',resolve);
    });
  }

  // This branch always uses the explicitly injected offline transport.
  stage = 'mock cancel and confirm';
  await id('review-search').click();
  await id('cancel-review').click();
  assert.equal(runs,0);
  await id('review-search').click();
  await id('confirm-live').click();
  stage = 'mock results';
  await id('source-link').waitFor();
  assert.equal((await state()).remaining.gemini, 0);
  assert.equal(runs,1);
  assert.equal(opened,0);
  const popup = ctx.waitForEvent('page', {timeout:5000});
  await id('source-link').click();
  const destination = await popup;
  await destination.waitForLoadState();
  assert.equal(await destination.title(), 'Mock posting');
  assert(await destination.evaluate(() => !window.opener && !document.referrer));
  await destination.close();
  assert.equal(opened,1);
  assert.equal(await id('job-status').inputValue(),'');
  stage = 'Applied persistence';
  await id('job-status').selectOption('applied');
  await page.getByText('Job marked applied.',{exact:false}).waitFor();
  await page.reload();
  await id('review-search').waitFor();
  assert(await id('review-search').isDisabled());
  await id('saved').click();
  await id('saved-filter').selectOption('applied');
  await id('source-link').waitFor();
  assert.equal(await id('job-status').inputValue(),'applied');
  assert.equal(runs,1);
  assert.equal((await state()).used,info.limits.total);
  console.log('Isolated mock passed: TLS negatives, authentication, zero pre-click activity, single run, native new tab, Applied and reload.');
}

start().catch(err => {
  console.error('Launch stopped during',stage,err.name, err.code || '',err.stack?.match(/windows-review\.cjs:\d+:\d+/)?.[0] || '');
  process.exitCode = 1;
}).finally(async () => {
  await browser?.close();
  broker?.stdin.end();
});
