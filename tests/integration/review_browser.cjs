// Review-only browser. The interactive launch always uses an unarmed backend.
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const { X509Certificate, createHash } = require('node:crypto');
const assert = require('node:assert/strict');
const { createInterface } = require('node:readline');
const readiness = process.argv.includes('--readiness');
const preview = readiness || process.argv.includes('--preview');
const mock = !preview && process.argv.includes('--mock');
const origin = readiness ? 'https://127.0.0.1:8774' : 'https://127.0.0.1:8773';
const python = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python';
const args = mock ? ['tests/integration/test_windows_review.py'] : ['-m', 'app.windows_review', readiness ? '--readiness' : '--locked-preview'];
const server = spawn(python, args, { stdio: ['ignore','pipe','pipe'], windowsHide: true });
let browser;
// The no-recommendations notice shares the list with the job cards.
async function selectionRegression(page, id, errors) {
  const cards = id('select-job');
  const content = page.locator('#tab-content');
  await page.getByText('No new supported matches.', {exact:false}).waitFor();
  assert(await cards.count() >= 3);
  const title = index => cards.nth(index).locator('strong').innerText();
  async function selected(index) {
    assert.deepEqual(errors, []);
    assert.equal(await page.locator('#job-title').innerText(), await title(index));
    assert.equal(await page.locator('#cards .card.active').count(), 1);
    assert.equal(await page.locator('#cards [aria-current=true]').count(), 1);
    assert.equal(await cards.nth(index).getAttribute('aria-current'), 'true');
  }

  await selected(0);
  for (const index of [1, 2, 0]) {
    await cards.nth(index).click();
    await selected(index);
    await id('description-tab').click();
    await content.locator('.verbatim').waitFor();
    assert(!(await content.innerText()).includes('Loading'));
  }
  const firstText = await content.locator('.verbatim').innerText();
  const path = '**/api/scans/sample/listings/*';
  let release;
  const held = new Promise(resolve => { release = resolve; });
  await page.route(path, async route => {
    await held;
    await route.fulfill({json:{details:['Delayed second job']}});
  }, {times:1});
  await cards.nth(1).click();
  const delayed = page.waitForRequest(path);
  await id('description-tab').click();
  const request = await delayed;
  try {
    await content.getByText('Loading…').waitFor();
    await cards.nth(2).click();
    await cards.nth(0).click();
    await id('description-tab').click();
    await content.locator('.verbatim').waitFor();
    assert.equal(await content.locator('.verbatim').innerText(), firstText);
  } finally {
    release();
  }
  await (await request.response()).finished();
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await selected(0);
  assert.equal(await content.locator('.verbatim').innerText(), firstText);
  await page.route(path, route => route.fulfill({status:503, json:{code:'unavailable'}}), {times:1});
  await cards.nth(2).click();
  await id('description-tab').click();
  await content.getByText(/Showing saved evidence/).waitFor();
  await selected(2);
  assert(!(await content.innerText()).includes('Loading'));
  await id('search').fill('nonexistent-filter');
  assert.equal(await cards.count(), 0);
  assert.equal(await page.locator('#job').innerText(), '');
  await id('search').fill('');
  await selected(0);
  await page.setViewportSize({width:390,height:844});
  await cards.nth(1).click();
  await selected(1);
  await id('back').click();
  assert(await cards.nth(1).evaluate(node => node === document.activeElement));
  console.log('Card selection passed: no matches, rapid switching, late details, failure fallback, filters and mobile focus');
}

async function run() {
  const lines = createInterface({ input: server.stdout })[Symbol.asyncIterator]();
  const cert = new X509Certificate(Buffer.from((await lines.next()).value, 'hex'));
  const pin = createHash('sha256').update(cert.publicKey.export({type:'spki',format:'der'})).digest('base64');
  let token = (await lines.next()).value;
  browser = await chromium.launch({ channel:'chrome', headless: !preview,
    args:['--ignore-certificate-errors-spki-list=' + pin, '--disable-background-networking'] });
  const context = await browser.newContext({ viewport: preview ? null : {width:1280,height:850}, serviceWorkers:'block' });
  const original = 'http://jobs.example.test/land/ad/810000001?v=Z%2B88%3D&utm_medium=api&utm_source=abcde321&app_id=abcde321&ref=a&ref=b#details';
  let posts = 0, visits = 0;
  await context.route('**/*', route => {
    const url = new URL(route.request().url());
    if (mock && url.hostname === 'jobs.example.test') {
      visits++;
      return route.fulfill({contentType:'text/html', body:'<title>Offline posting</title>'});
    }
    if (url.origin !== origin) return route.abort();
    if (url.pathname === '/api/review/run') posts++;
    return route.continue();
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  const id = name => page.getByTestId(name);
  const errors = [];
  page.on('pageerror', () => errors.push('page error'));
  await page.goto(origin);
  await id('token').fill(token);
  token = null;
  await id('signin').click();
  await id('review-search').waitFor();
  assert.strictEqual(posts, 0);
  assert.equal(await page.getByText(/USAJOBS/i).count(), 0);
  assert.equal(await page.getByText(/calls remaining|Gemini attempts/).count(), 0);
  await id('review-profile').click();
  await page.getByText('Confirmed sample profile').waitFor();
  await id('confirm-sample-profile').click();
  await id('keywords').fill('SQL');
  await id('location').fill('Seattle');
  await id('scan').click();
  await page.getByText('Sample matches').waitFor();
  assert.equal(await id('select-job').count(), 1);
  await id('sample-posting').waitFor();
  await id('job-status').selectOption('saved');
  await page.getByText('Job marked saved.', {exact:false}).waitFor();
  assert.equal(posts, 0);
  if (mock) {
    // Clear all recommendations using the ordinary offline sample controls.
    await id('keywords').fill('');
    await id('location').fill('');
    await id('scan').click();
    await page.waitForFunction(() => !document.querySelector('#workspace').inert);
    const count = await id('save-card').count();
    assert(count >= 3);
    for (let i = 0; i < count; i++) {
      await id('save-card').first().click();
      await page.waitForFunction(() => !document.querySelector('#workspace').inert);
    }
    await id('show-all').click();
    await selectionRegression(page, id, errors);
    assert.equal(posts, 0);
    await page.setViewportSize({width:1280,height:850});
  }
  await id('settings').click();
  await page.getByText('Developer Settings').waitFor();
  await page.getByText('Adzuna only · Synthetic candidate').waitFor();
  if (mock) {
    await page.getByText('3 of 4 calls remaining').waitFor();
    await page.getByText('Gemini attempts · 0').waitFor();
    await page.reload();
    await page.getByText('3 of 4 calls remaining').waitFor();
    assert.equal(posts, 0);
    await id('discover').click();
    await id('keywords').fill('Business Analyst');
    await id('location').fill('Seattle, WA');
    await id('review-search').click();
    await page.getByText('Business Analyst · Seattle, WA').waitFor();
    await id('cancel-review').click();
    assert.strictEqual(posts, 0);
    await id('review-search').click();
    await id('confirm-live').click();
    await id('select-job').first().waitFor();
    await id('settings').click();
    await page.getByText('Adzuna · 3 returned · 2 usable · 1 skipped').waitFor();
    await page.getByText('Skipped rows · 0 invalid · 1 protected · 0 over limit').waitFor();
    await page.getByText(/Listings without an original URL · 1/).waitFor();
    await page.getByText('Gemini attempts · 2').waitFor();
    await id('discover').click();
    await id('select-job').first().waitFor();
    assert.equal(await id('select-job').count(), 2);
    await id('select-job').filter({hasNotText:'Data analyst'}).click();
    await id('saved-description').waitFor();
    assert.equal(await id('source-link').count(), 0);
    assert.equal(await id('copy-link').count(), 0);
    assert(!(await page.content()).includes('AQ.dummy-key'));
    await id('select-job').filter({hasText:'Data analyst'}).click();
    await id('source-link').waitFor();
    assert.equal(await id('review-search').isDisabled(), true);
    assert.equal(await id('source-link').getAttribute('target'), '_blank');
    assert.equal(await id('posting-url').textContent(), original);
    assert.equal(await id('source-link').getAttribute('href'), original);
    await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', {
      value: {writeText: async text => { window.copied = text; }}
    }));
    await id('copy-link').click();
    await page.getByText('Link copied', {exact:true}).waitFor();
    assert.equal(await page.evaluate(() => window.copied), original);
    assert.equal(visits, 0);
    const opened = context.waitForEvent('page', {timeout: 5000});
    await id('source-link').click();
    const posting = await opened;
    await posting.waitForLoadState();
    assert.equal(await posting.title(), 'Offline posting');
    assert.equal(visits, 1);
    assert.equal(posting.url(), original);
    assert.equal(await posting.evaluate(() => document.referrer), '');
    assert.equal(await posting.evaluate(() => window.opener), null);
    await posting.close();
    assert.equal(await id('job-status').inputValue(), '');
    await id('job-status').selectOption('applied');
    await page.getByText('Job marked applied.', {exact:false}).waitFor();
    await page.reload();
    await id('settings').click();
    await page.getByText('0 of 4 calls remaining').waitFor();
    await id('saved').click();
    await id('saved-filter').selectOption('applied');
    await id('source-link').waitFor();
    assert.equal(await id('job-status').inputValue(), 'applied');
    assert.equal(await id('posting-url').textContent(), original);
    assert.equal(visits, 1);
    assert.equal(posts, 1);
  } else {
    await page.getByText('Live search locked').waitFor();
    if (readiness) await page.getByText('Windows readiness check').waitFor();
    await id('discover').click();
    assert.equal(await id('review-search').isDisabled(), true);
  }
  assert.deepEqual(errors, []);
  if (preview) {
    await page.bringToFront();
    console.log('Authenticated, locked Windows review open. No provider access.');
    return new Promise(resolve => browser.on('disconnected', resolve));
  }
  await page.setViewportSize({width:390,height:844});
  if (mock) {
    await id('discover').click();
    await id('review-search').waitFor();
  }
  await page.waitForFunction(() => !document.querySelector('#workspace').inert);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await id('logout').click();
  await id('signin').waitFor();
  console.log(mock ? 'Offline mock review passed' : 'Locked review passed');
}
run().catch(err => {
  console.error(err.name, err.stack?.split('\n').filter(s => s.includes('review_browser.cjs')).join(' '));
  process.exitCode = 1;
}).finally(async () => { if (browser) await browser.close(); server.kill(); });
