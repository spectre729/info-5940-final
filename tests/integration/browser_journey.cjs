// Run with Playwright and Chrome in a dedicated process. Only synthetic data is used.
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const assert = require('node:assert/strict');
const path = require('node:path');
const review = process.argv.includes('--preview');
const port = review ? Number(process.env.B6_PREVIEW_PORT || 8765) : 8767;
const origin = 'https://127.0.0.1:' + port;
const python = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python';
const server = spawn(python, ['tests/integration/browser_preview.py', String(port)], {
  stdio: ['ignore', 'pipe', 'pipe'],
});
let browser;
// Exercise the regular shell separately from the isolated user preview. Use a real
// stored card and order, varying only the browser's copy of the posting metadata.
async function checkPostingActions(context, preview, failures) {
  const test = await context.newPage();
  test.setDefaultTimeout(6000);
  test.on('pageerror', (error) => failures.push(error.message));
  const tracked = await preview.evaluate(() => fetch('/api/tracked').then((r) => r.json()));
  const original = tracked[0].card;
  const posting = original.posting;
  const href = 'https://jobs.example.test/role/7/?utm_source=demo&ref=A%2BB&ref=two#apply';
  const requests = [];
  const mockDestination = async (route) => {
    requests.push(route.request().url());
    await route.fulfill({ contentType: 'text/html', body: '<title>Simulated destination</title>' });
  };
  await context.route('https://jobs.example.test/**', mockDestination);
  const byId = (name) => test.getByTestId(name);
  const button = (name) => byId(name).click();
  const display = async (source, url) => {
    Object.assign(posting, { source, url, deadline: '2026-12-31' });
    await test.reload();
    await test.locator('#posting-actions > *').first().waitFor();
  };
  try {
    // Intercept only this headless page. The real preview and its origin block remain in place.
    await test.route(origin + '/', async (route) => {
      const response = await route.fetch();
      const body = (await response.text()).replace('data-postings="local"', 'data-postings="external"');
      await route.fulfill({ response, body });
    });
    await test.route('**/api/tracked', (r) => r.fulfill({ json: tracked }));
    await test.addInitScript(() => {
      window.writes = [];
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: {
          writeText(value) {
            window.writes.push(value);
            return Promise.resolve();
          },
        },
      });
    });
    posting.url = href;
    await test.goto(origin + '/#saved');
    await byId('sample-posting').waitFor();
    assert.equal(await byId('copy-link').count(), 0);
    assert.equal(await byId('source-link').count(), 0);

    // Deterministic generated URL combinations exercise the actual classifier in Chrome.
    const cases = await test.evaluate(async () => {
      const { destination } = await import('/static/job.js');
      let count = 0;
      for (const source of ['paste', 'fixture', 'adzuna', 'usajobs']) {
        for (const external of [true, false]) {
          for (const prefix of [
            'https://',
            'HTTPS://',
            'http://',
            '//',
            'ftp://',
            'javascript:',
            'https:///',
          ]) {
            for (const host of [
              'jobs.example.test',
              'a.linkedin.com',
              'usajobs.gov.example.test',
              'user@jobs.example.test',
              '127.0.0.1',
              'localhost',
              'bad host',
              '[::1]',
            ]) {
              const url = prefix + host + '/position/?x=a%2Bb&x=2#details';
              const result = destination({ source, url }, external);
              const usable =
                external &&
                source !== 'fixture' &&
                (prefix.toLowerCase() === 'https://' || (source === 'adzuna' && prefix === 'http://')) &&
                (['jobs.example.test', 'a.linkedin.com', 'usajobs.gov.example.test'].includes(host) ||
                  (source === 'adzuna' && ['localhost', '127.0.0.1', '[::1]'].includes(host)));
              const expected = source === 'adzuna' ? url : new URL(usable ? url : 'https://example.test').href;
              if (usable !== Boolean(result.href) || (usable && result.href !== expected))
                throw Error('Wrong destination in case ' + count);
              if (source === 'fixture' && result.kind !== 'sample') throw Error('Fixture escaped');
              count++;
            }
          }
        }
      }
      return count;
    });
    assert.equal(cases, 448);
    for (const url of [
      null,
      '',
      'http://jobs.example.test/role',
      'https://u:p@example.test',
      'https://bad.test/%zz',
      'https://example.test\\@other.test',
      'https://example.test/\n',
      'javascript:alert(1)',
    ]) {
      await display('paste', url);
      await button('saved-description');
      await test.locator('#modal .verbatim').first().waitFor();
      await button('close');
      assert.equal(await byId('source-link').count(), 0);
      assert.equal(await byId('copy-link').count(), 0);
    }
    for (const [source, url, title] of [
      ['usajobs', 'https://www.usajobs.gov/job/7', 'View on USAJOBS'],
      ['usajobs', 'https://usajobs.gov.example.test/7', 'View original posting'],
      ['paste', 'https://www.linkedin.com/jobs/7', 'View on LinkedIn'],
      ['paste', 'https://linkedin.com.example.test/7', 'Open supplied link'],
      ['adzuna', href, 'View original posting'],
    ]) {
      await display(source, url);
      assert.equal(await byId('source-link').innerText(), title);
      assert.equal(await byId('source-link').getAttribute('href'), url);
      assert.ok((await test.locator('#posting-source').innerText()).includes(new URL(url).host));
      await button('description-tab');
      if (source !== 'paste')
        await test
          .getByText(source === 'adzuna' ? 'Adzuna snippet' : 'Qualification summary', { exact: true })
          .waitFor();
    }
    await test.getByText('Closes 2026-12-31', { exact: true }).waitFor();
    if (process.env.B6_SHOTS)
      await test.screenshot({ path: path.join(process.env.B6_SHOTS, 'posting-mock.png') });
    await byId('search').fill('Orbit');
    await button('bullets-tab');
    await test.getByText('Saved order', { exact: true }).waitFor();
    assert.deepEqual(requests, []);
    assert.equal(await byId('source-link').getAttribute('rel'), 'noopener noreferrer');
    assert.equal(await byId('source-link').getAttribute('target'), '_blank');
    assert.deepEqual(await test.evaluate(() => window.writes), []);
    await byId('copy-link').focus();
    await test.keyboard.press('Enter');
    await test.getByText('Link copied', { exact: true }).waitFor();
    assert.deepEqual(await test.evaluate(() => window.writes), [href]);
    assert.deepEqual(requests, []);
    const scroll = await test.evaluate(() => scrollY);
    const [popup] = await Promise.all([
      context.waitForEvent('page', { timeout: 6000 }),
      button('source-link'),
    ]);
    await popup.waitForLoadState();
    assert.equal(await popup.title(), 'Simulated destination');
    assert.equal(popup.url(), href);
    assert.ok(await popup.evaluate(() => !window.opener && !document.referrer));
    assert.equal(requests.length, 1);
    await popup.close();
    await test.bringToFront();
    assert.equal(await byId('search').inputValue(), 'Orbit');
    assert.equal(await test.evaluate(() => scrollY), scroll);
    assert.equal(await byId('job-status').inputValue(), 'saved');
    await test.getByText('Saved order', { exact: true }).waitFor();
    for (const deny of [true, false]) {
      await test.evaluate((deny) => {
        if (deny)
          navigator.clipboard.writeText = async () => {
            throw Error('Denied');
          };
        else Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true });
      }, deny);
      await button('copy-link');
      assert.equal(await byId('manual-link').inputValue(), href);
      assert.ok(await byId('manual-link').evaluate((n) => n.readOnly && n.selectionEnd === n.value.length));
      await test.keyboard.press('Escape');
      assert.ok(await byId('copy-link').evaluate((n) => document.activeElement === n));
    }
    for (const width of [320, 390, 768, 820, 1440]) {
      await test.setViewportSize({ width, height: 800 });
      if (width <= 800 && !(await byId('copy-link').isVisible())) await byId('select-job').first().click();
      await byId('copy-link').waitFor();
      assert.ok(
        await test.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        'posting overflow ' + width,
      );
    }
    await test.evaluate(() =>
      Object.defineProperty(navigator, 'clipboard', {
        value: { writeText: () => new Promise((resolve) => (window.finish = resolve)) },
      }),
    );
    await button('copy-link');
    await byId('search').fill('unmatched job');
    await test.evaluate(() => window.finish());
    assert.equal(await test.getByText('Link copied', { exact: true }).count(), 0);
    const after = await preview.evaluate(() => fetch('/api/tracked').then((r) => r.json()));
    assert.deepEqual(
      after.map(({ card: c }) => [c.listing_id, c.status, c.revision]),
      [[original.listing_id, 'saved', original.revision]],
    );
    console.log(
      'Posting checks passed, including ' + cases + ' generated cases and one intercepted navigation',
    );
  } finally {
    await context.unroute('https://jobs.example.test/**', mockDestination);
    await test.close();
    await preview.bringToFront();
  }
}

async function journey() {
  const token = await new Promise((resolve, reject) => {
    let output = '',
      log = '';
    server.stdout.on('data', (data) => {
      output += data;
    });
    server.stderr.on('data', (data) => {
      log += data;
      if (log.includes('Uvicorn running on')) resolve(output.trim().split(' ').pop());
    });
    server.on('exit', () => reject(Error(log)));
  });
  browser = await chromium.launch({ channel: 'chrome', headless: !review });
  // The temporary certificate is trusted only inside this disposable browser context.
  const context = await browser.newContext({
    ignoreHTTPSErrors: true,
    viewport: review ? null : { width: 1440, height: 960 },
  });
  // Leave local requests to the page's targeted fault injections. A catch-all
  // continue handler can race those handlers when a reload cancels a request.
  await context.route(url => url.origin !== origin, route => route.abort());
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  const failures = [];
  page.on('pageerror', (e) => {
    console.error(e.message);
    failures.push(e.message);
  });
  page.on('console', (msg) => {
    if (msg.type() === 'error') console.log(msg.text().slice(0, 160));
  });
  const id = (x) => page.getByTestId(x);
  const click = async (x) => id(x).first().click();
  const visible = async (s) => page.locator(s).first().waitFor({ state: 'visible' });
  const wait = async () => page.waitForFunction(() => !document.querySelector('[aria-busy=true]'));
  const text = async (s) => page.getByText(s, { exact: true }).first().waitFor();
  const shot = async (name) => {
    if (process.env.B6_SHOTS)
      await page.screenshot({ path: path.join(process.env.B6_SHOTS, name + '.png') });
  };
  await page.goto(origin);
  try {
    if (!review) {
      await id('token').fill('incorrect');
      await click('signin');
      await page.getByText(/invalid or expired/).waitFor();
    }
    await id('token').fill(token);
    await click('signin');
    await click('scan');
    await visible('.card');
    await wait();
    await text('Why you match');
    await visible('[data-testid=sample-posting]');
    assert.equal(await id('source-link').count(), 0);
    assert.equal(await id('copy-link').count(), 0);
    await shot('desktop');
    assert.equal(await id('select-job').count(), 6);
    if (review) {
      await page.mouse.move(5, 5);
      console.log('Preview ready', origin);
      await page.waitForEvent('close', { timeout: 0 });
      return;
    }
    await id('sample-posting').focus();
    await page.keyboard.press('Enter');
    await visible('dialog[open]');
    assert.match(await page.locator('#modal').innerText(), /Sample job · No live application/);
    assert.equal(await page.locator('#modal a, #modal form').count(), 0);
    await shot('sample');
    await page.keyboard.press('Escape');
    assert.ok(await id('sample-posting').evaluate((node) => node === document.activeElement));
    await click('listing-evidence');
    await visible('.proof details[open] blockquote');
    await click('summary-tab');
    await text('Role overview');
    await text('Promising fit');
    assert.match(await page.locator('#tab-content').innerText(), /Use Python and SQL to understand customer journeys/);
    assert.equal(await page.locator('#tab-content .citation').count(), 0);
    await click('match-tab');
    await text('Why you match');
    await click('description-tab');
    await text('Original listing text');
    await click('bullets-tab');
    await click('preview-order');
    await click('reject-order');
    await click('preview-order');
    await click('accept-order');
    await text('Saved order');
    await click('sample-posting');
    await click('close');
    await text('Saved order');
    await click('save-job');
    await wait();
    await checkPostingActions(context, page, failures);
    await click('paste');
    await id('description').fill('https://example.test/job');
    await click('evaluate');
    await visible('#dialog-error');
    await id('title').fill('Research associate');
    await id('url').fill('https://jobs.example.test/role?ref=test');
    await id('description').fill('Python opportunity <img src=x onerror=alert(1)>');
    await click('evaluate');
    await wait();
    await text('Why you match');
    await text('Preview · External links unavailable');
    assert.equal(await id('source-link').count(), 0);
    assert.equal(await id('copy-link').count(), 0);
    await click('saved-description');
    await visible('#modal .verbatim');
    await click('close');
    await click('description-tab');
    await text('Python opportunity <img src=x onerror=alert(1)>');
    assert.equal(await page.locator('#tab-content img').count(), 0);
    await click('saved');
    await visible('#job-title');
    await click('bullets-tab');
    await text('Saved order');
    await id('job-status').selectOption('applied');
    await wait();
    await id('saved-filter').selectOption('applied');
    await visible('.card');
    await page.reload();
    await id('saved-filter').selectOption('applied');
    await visible('.card');
    assert.match(await page.locator('#job-title').innerText(), /Product Data Analyst/);
    await click('discover');
    await click('scan');
    await wait();
    await id('search').fill('missing result');
    await text('No matching jobs');
    await id('search').fill('');
    await click('filters');
    await id('age').selectOption('unknown');
    await click('apply-filter');
    assert.equal(await id('select-job').count(), 1);
    await click('filters');
    await click('reset');
    await click('apply-filter');
    assert.equal(await id('select-job').count(), 5);
    await click('settings');
    await click('scan-details');
    await text('Email · Not attempted');
    await page.keyboard.press('Escape');
    await click('discover');
    await visible('.card');
    await wait();
    await page.setViewportSize({ width: 390, height: 844 });
    await shot('mobile');
    await click('select-job');
    await visible('#back');
    await shot('mobile-detail');
    await click('sample-posting');
    await visible('#modal .posting-description');
    await click('close');
    await click('back');
    for (const width of [320, 390, 768, 820, 1100, 1440]) {
      await page.setViewportSize({ width, height: 820 });
      assert.ok(
        await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        'overflow ' + width,
      );
    }
    await click('settings');
    await click('scan-details');
    await visible('dialog[open]');
    await page.keyboard.press('Escape');
    await click('discover');
    await wait();
    // Faults injected only in the test browser. No external providers or email are contacted.
    const current = await page.evaluate(() => fetch('/api/shortlist').then((r) => r.json()));
    const mock = async (data) => {
      await page.unroute('**/api/shortlist');
      await page.route('**/api/shortlist', (route) => route.fulfill({ json: data }));
      await page.reload();
      await visible('#groups');
    };
    const partial = structuredClone(current);
    partial.report.status = 'partial';
    Object.assign(partial.report.sources[0], { error: 'timeout', stale: true, rejected_count: 1 });
    partial.shortlist = [];
    partial.report.cards[0].support.status = 'unavailable';
    partial.report.cards[0].stale = true;
    await page.route('**/api/scans/*/delivery', (r) => r.fulfill({ json: { status: 'failed' } }));
    await mock(partial);
    await click('sample-posting');
    await visible('#modal .posting-description');
    await click('close');
    await page.getByText(/Email delivery failed/).waitFor();
    await page.unroute('**/api/scans/*/delivery');
    await page.getByText(/Partial results/).waitFor();
    await page.getByText(/Explanation unavailable/).waitFor();
    await click('summary-tab');
    await text('Fit unavailable');
    await click('description-tab');
    await text('Original listing text');
    const noMatch = structuredClone(partial);
    noMatch.report.cards[0].support.status = 'no_match';
    noMatch.report.cards[0].posting.text = 'Review catalog records '.repeat(60) + 'and file reports.';
    await mock(noMatch);
    await click('summary-tab');
    await text('No confirmed fit');
    const excerpt = await page.locator('#tab-content p').first().textContent();
    assert.ok(excerpt.startsWith('Review catalog records') && excerpt.endsWith('…'));
    assert.ok(Array.from(excerpt).length <= 321);
    const earlierProfile = structuredClone(current);
    earlierProfile.report.profile_version = 'earlier-version';
    earlierProfile.shortlist = [];
    await mock(earlierProfile);
    await click('summary-tab');
    await text('Role overview');
    await text('Fit needs a new scan for your current profile');
    await mock({ report: { ...current.report, status: 'failed', cards: [] }, shortlist: [] });
    await page.getByText(/Scan failed/).waitFor();
    await mock({ report: null, shortlist: [] });
    await text('Ready for your first scan');
    await page.unroute('**/api/shortlist');
    await page.route('**/api/health', async (route) => {
      const response = await route.fetch();
      const json = { ...(await response.json()), latest_scan_state: 'interrupted', model_mode: 'disabled' };
      await route.fulfill({ json });
    });
    await page.reload();
    await page.getByText(/latest scan was interrupted/).waitFor();
    await click('profile');
    await page.getByText(/Model disabled/).waitFor();
    await click('discover');
    await page.unroute('**/api/health');
    await page.reload();
    await visible('.card');
    await id('search').focus();
    await page.keyboard.press('Tab');
    assert.ok(await id('filters').evaluate((node) => document.activeElement === node));
    await click('settings');
    await visible('#recipient');
    await page.getByText(/No backup evidence reported/).waitFor();
    assert.ok(await id('enabled').isDisabled());
    await id('recipient').fill('student@example.test');
    await click('save-delivery');
    await text('Delivery preferences saved.');
    await page.route('**/api/delivery', async (route) => {
      if (route.request().method() === 'PUT') return route.continue();
      const response = await route.fetch();
      await route.fulfill({ json: { ...(await response.json()), relay_configured: true } });
    });
    await page.reload();
    await id('enabled').check();
    await id('recipient').fill('bad');
    await click('save-delivery');
    assert.ok(await id('recipient').evaluate((field) => !field.validity.valid));
    await id('recipient').fill('student@example.test');
    await click('save-delivery');
    await wait();
    assert.ok(await id('enabled').isChecked());
    await id('enabled').uncheck();
    await click('save-delivery');
    await wait();
    await page.unroute('**/api/delivery');
    await click('profile');
    await click('edit-profile');
    await id('review').waitFor();
    assert.equal(await id('accept-all-claims').isVisible(), false);
    await click('discard');
    await click('replace-profile');
    await click('extract');
    await page.getByText(/Add at least one resume/).waitFor();
    await id('files').setInputFiles([
      {
        name: 'one.txt',
        mimeType: 'text/plain',
        buffer: Buffer.from('- Python analyst.\nGraduation 2026'),
      },
      { name: 'two.txt', mimeType: 'text/plain', buffer: Buffer.from('- SQL analyst.\nGraduation 2027') },
    ]);
    await id('bio').fill('Intern');
    await click('extract');
    await text('Review claims');
    const edits = id('claim-action');
    const decisions = () => edits.evaluateAll((fields) => fields.map((field) => field.value));
    await edits.nth(4).selectOption('correct');
    await id('correction').nth(4).fill('Graduate intern');
    await click('accept-all-claims');
    assert.deepEqual(await decisions(), ['accept', 'defer', 'accept', 'defer', 'correct']);
    assert.equal(await id('accept-all-claims').isDisabled(), true);
    await click('confirm');
    await page.getByText(/Resolve conflicting claims/).waitFor();
    await edits.nth(2).selectOption('reject');
    await edits.nth(0).selectOption('defer');
    await click('accept-all-claims');
    assert.deepEqual(await decisions(), ['accept', 'defer', 'reject', 'defer', 'correct']);
    assert.equal(await id('correction').nth(4).inputValue(), 'Graduate intern');
    await edits.nth(1).selectOption('accept');
    await edits.nth(3).selectOption('accept');
    await click('confirm');
    await page.getByText(/still disagree/).waitFor();
    await edits.nth(3).selectOption('reject');
    await click('confirm');
    await page.getByText(/previous profile/).waitFor();
    await click('profile');
    await text('Graduate intern');
    await click('settings');
    await click('delete');
    await click('delete-confirm');
    await text('Build your profile');
    await page.route('**/api/profile', (route) =>
      route.fulfill({ status: 401, json: { error: 'unauthorized' } }),
    );
    await click('settings');
    await visible('#login');
    assert.equal(await page.locator('#workspace').innerText(), '');
    await page.unroute('**/api/profile');
    await page.reload();
    // The navigation appears before the authenticated settings refresh finishes.
    await visible('#health dl');
    await wait();
    await click('logout');
    await visible('#login');
    assert.equal(await page.locator('#workspace').innerText(), '');
    assert.deepEqual(failures, []);
    console.log('Browser journey passed');
  } catch (e) {
    console.log((await page.locator('body').innerText()).slice(0, 650));
    await shot('failed');
    throw e;
  }
}
journey()
  .catch((err) => {
    console.error(err);
    process.exitCode = 1;
  })
  .finally(async () => {
    await browser?.close();
    server.kill();
  });
