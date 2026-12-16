import { $, hydrate, template, button, el, empty, time, operation, box, label } from './ui.js';
import { diagnostics, review } from './review.js';
import { jobs } from './jobs.js';
import { profileScreen } from './profile.js';
import { modelReplay } from './model-replay.js';

const main = $('#workspace'),
  dialog = $('dialog'),
  notice = $('#notice');
const nav = $('nav'),
  login = $('#login');
const context = {
  api,
  run,
  load,
  expire: () => lock('Session expired.'),
  modal,
  close: () => dialog.close(),
  main,
  go,
  notify,
  reviewPath: (path) => context.reviewSource ? path + '?source=' + encodeURIComponent(context.reviewSource) : path,
  state: {},
};
let busy = false,
  signedIn = false,
  pendingRoute = false,
  sessionTimer;
const messages = {
  validation:
    'Check your entries. Use valid job text or a smaller text-based resume, or paste your profile.',
  request_too_large: 'Request too large. Try fewer files or paste shorter text.',
  conflict: 'This version changed or the preview expired. Refresh before trying again.',
  not_found: 'This item is no longer available. Refresh to load current data.',
  forbidden: 'Request denied. Refresh to check your session.',
  rate_limited: 'Too many requests. Wait a moment before trying again.',
  timeout: 'The service timed out. Refresh to check the result before retrying.',
  unavailable: 'Service unavailable. Check the local server and provider settings, then refresh.',
};
async function api(path, method = 'GET', body) {
  const headers = {};
  if (method !== 'GET') {
    const token = document.cookie.split('; ').find((pair) => pair.startsWith('__Host-u01-csrf='));
    if (token) headers['X-CSRF-Token'] = token.split('=')[1];
    if (body) headers['Content-Type'] = 'application/json';
  }
  let response;
  try {
    response = await fetch('/api' + path, {
      method,
      headers,
      body: JSON.stringify(body),
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
      signal: AbortSignal.timeout(path === '/review/run' ? 100000 : 60000),
    });
  } catch {
    throw {
      safe:
        method === 'GET'
          ? messages.unavailable
          : 'Unable to confirm the change. Refresh to check the saved state before retrying.',
    };
  }
  if (response.status === 204) return;
  const result = await response.json();
  if (!response.ok) throw Object.assign(new Error(), { code: result.error, ref: result.request_id });
  return result;
}
function notify(text = '', error = false) {
  const target = dialog.open ? $('#dialog-error') : notice;
  target.className = error ? 'error' : '';
  target.textContent = text;
  if (error && !dialog.open) target.focus();
}
function modal(title, body) {
  $('#dialog-title').textContent = title;
  $('#modal').replaceChildren(body);
  $('#dialog-error').textContent = '';
  dialog.showModal();
}
function lock(message = '') {
  signedIn = false;
  clearTimeout(sessionTimer);
  if (dialog.open) dialog.close();
  main.classList.remove('reading');
  main.replaceChildren();
  context.state = {};
  context.search = context.sampleSearch = context.resultsSource = null;
  nav.hidden = $('#logout').hidden = true;
  login.hidden = false;
  login.reset();
  notify(message);
  $('#token').focus();
}
function error(err) {
  if (err.code === 'unauthorized') {
    lock(
      signedIn
        ? 'Your session expired. Sign in with a new code.'
        : 'That code is invalid or expired. Request a fresh terminal code.',
    );
    return;
  }
  notify(
    (err.safe || messages[err.code] || messages.unavailable) +
      (err.ref ? ' Reference ' + err.ref.slice(0, 8) : ''),
    true,
  );
  if (!dialog.open)
    notice.append(
      ' ',
      button('retry', 'Refresh', () => (signedIn ? run(load) : location.reload()), 'quiet', 'refresh'),
    );
}
async function run(task, message = 'Working…') {
  if (busy) return;
  busy = true;
  const area = dialog.open ? $('#modal') : main;
  login.inert = true;
  main.inert = true;
  area.inert = true;
  area.setAttribute('aria-busy', 'true');
  const previous = document.activeElement;
  const target = dialog.open ? $('#dialog-error') : notice;
  notify(message);
  try {
    await task();
    if (target.textContent === message) target.textContent = '';
  } catch (err) {
    error(err);
  } finally {
    busy = false;
    login.inert = false;
    main.inert = false;
    if (!login.hidden) $('#token').focus();
    area.inert = false;
    area.removeAttribute('aria-busy');
    if (document.activeElement === document.body && signedIn && !dialog.open) {
      (previous?.isConnected && previous !== document.body ? previous : $('#main')).focus({
        preventScroll: true,
      });
    }
    if (pendingRoute) {
      pendingRoute = false;
      run(load);
    }
  }
}
function go(route) {
  history.pushState(null, '', '#' + route);
  return load();
}
async function load(preferred = null) {
  if (dialog.open) dialog.close();
  const destination = ['profile', 'saved', 'settings', 'model-replay'].includes(location.hash.slice(1))
    ? location.hash.slice(1)
    : 'discover';
  const [account, health] = await Promise.all([api('/profile'), api(context.reviewPath('/health'))]);
  if (Number.isInteger(account.session_remaining_ms)) {
    clearTimeout(sessionTimer);
    sessionTimer = setTimeout(() => lock('Session ended. Sign in again.'), account.session_remaining_ms);
  }
  const profile = account.profile;
  const route = destination === 'model-replay' && !health.model_replay ? 'discover' : destination;
  $('#model-replay').hidden = !health.model_replay;
  context.state = { profile, demoProfiles: account.demo_profiles, health, route, preferred };
  main.classList.remove('reading');
  nav
    .querySelectorAll('a')
    .forEach((a) =>
      a.id === route ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'),
    );
  main.replaceChildren();
  if (health.model_mode === 'live' && route === 'profile')
    main.append(
      box(
        'Live model configured. Use synthetic data for team review. Import, live matching and bullet requests can send content to the provider. Sample Search runs locally.',
      ),
    );
  if (health.model_mode === 'disabled' && route === 'profile')
    main.append(
      box(
        'Model disabled. Existing records remain readable. Profile extraction, new explanations and bullet previews need a configured provider.',
      ),
    );
  if (route === 'model-replay') await modelReplay(context);
  else if (health.review) await review(context);
  else if (route === 'profile') profileScreen(context);
  else if (route === 'settings') await settings();
  else if (!profile)
    main.append(
      empty(
        'Start with your resume',
        'Upload a PDF or TXT resume, or paste your experience. Review and confirm your claims before searching.',
        button('start-profile', 'Create profile', () => run(() => go('profile')), 'primary', 'plus'),
      ),
    );
  else await jobs(context);
  hydrate(main);
  window.scrollTo(0, 0);
  $('#main').focus({ preventScroll: true });
}
function activate() {
  signedIn = true;
  login.hidden = true;
  nav.hidden = $('#logout').hidden = false;
  // The server enforces the actual expiration, including sessions resumed after reload.
  clearTimeout(sessionTimer);
  sessionTimer = setTimeout(() => lock('Session ended. Sign in again.'), 3600000);
  return load();
}
async function settings() {
  const { profile, health } = context.state;
  const data = profile ? await api('/delivery') : null;
  main.append(template('settings'));
  const list = el('dl', '');
  for (const [name, value] of [
    ['Live sources', health.sources.join(', ') || 'None configured'],
    ['Last successful live scan', time(health.last_successful_live_scan)],
    ['Fixture replay', health.fixture_available ? 'Available' : 'Unavailable'],
    [
      'Model',
      health.model_mode === 'live'
        ? 'Live provider configured'
        : health.model_mode === 'synthetic'
          ? 'Synthetic responses'
          : health.model_mode === 'disabled'
            ? 'Disabled'
            : 'Unknown',
    ],
    [
      'Scheduler',
      health.automatic_scans === false
        ? 'Manual searches only'
        : health.scheduler_error
        ? 'Error · ' + health.scheduler_error
        : profile && health.sources.length
          ? 'Every four hours while running'
          : 'Inactive',
    ],
  ])
    list.append(el('dt', '', name), el('dd', '', value));
  $('#health').append(list, el('p', '', 'No scans or emails run while the server is stopped.'));
  const recovery = el(
    'dl',
    '',
    el('dt', '', 'Last verified backup'),
    el('dd', '', health.last_verified_backup ? time(health.last_verified_backup) : 'Unavailable'),
    el('dt', '', 'Restore status'),
    el('dd', '', health.restore_status ? label(health.restore_status) : 'Unavailable'),
  );
  $('#health').append(el('h3', '', 'Recovery'), recovery);
  if (health.backup_error || health.restore_status === 'failed')
    $('#health').append(
      box('Recovery check failed. Keep the current data and inspect local recovery records.'),
    );
  else if (!health.last_verified_backup)
    $('#health').append(
      box('No backup evidence reported. Verify recovery records separately before relying on a backup.'),
    );
  if (!profile) {
    $('#delivery').replaceWith(box('Confirm a profile to configure delivery.'));
    $('#privacy').hidden = true;
    return;
  }
  $('#health').append(button('scan-details', 'Scan details', () => run(async () => {
    const { report } = await api('/shortlist');
    const summary = el('div', 'spaced');
    if (!report) summary.append(box('No completed scans.'));
    else {
      diagnostics(summary, report);
      const delivery = await api('/scans/' + report.run_id + '/delivery');
      summary.append(el('p', '', 'Email · ' + label(delivery.status)));
    }
    modal('Scan details', summary);
  }), 'text', 'info'));
  const { settings, relay_configured } = data;
  const enabled = $('#enabled'),
    recipient = $('#recipient');
  enabled.checked = settings.enabled;
  enabled.disabled = !relay_configured && !enabled.checked;
  recipient.value = settings.recipient || '';
  enabled.onchange = () => {
    recipient.required = enabled.checked;
    if (!relay_configured && !enabled.checked) enabled.disabled = true;
  };
  enabled.onchange();
  $('#relay').textContent = relay_configured
    ? 'Email relay configured.'
    : 'Email relay unavailable. In-app delivery stays on.';
  $('#delivery').onsubmit = (event) => {
    event.preventDefault();
    run(async () => {
      await api('/delivery', 'PUT', {
        recipient: recipient.value.trim() || null,
        enabled: enabled.checked,
        expected_revision: settings.revision,
        operation_id: operation(),
      });
      await load();
      notify('Delivery preferences saved.');
    });
  };
  $('#delete').onclick = () =>
    modal(
      'Delete this profile?',
      el(
        'div',
        '',
        el(
          'p',
          '',
          'This removes local jobs, decisions and profile data. You cannot undo this action. Backup and audit retention still apply.',
        ),
        button(
          'delete-confirm',
          'Delete permanently',
          () =>
            run(async () => {
              await api('/profile', 'DELETE', { expected_version: profile.id, operation_id: operation() });
              dialog.close();
              main.replaceChildren();
              context.search = null;
              await go('profile');
              notify('Profile deleted.');
            }),
          'danger',
        ),
      ),
    );
}
hydrate(document);
$('#close').onclick = () => {
  if (!busy) dialog.close();
};
dialog.oncancel = (e) => {
  if (busy) e.preventDefault();
};
dialog.onclose = () => $('#modal').replaceChildren();
login.onsubmit = (e) => {
  e.preventDefault();
  run(async () => {
    const token = $('#token').value.trim();
    login.reset();
    await api('/session', 'POST', { token });
    await activate();
  }, 'Signing in…');
};
$('#logout').onclick = () =>
  run(async () => {
    await api('/session', 'DELETE');
    lock('Signed out.');
  });
window.onhashchange = () => {
  if (!signedIn) return;
  if (busy) pendingRoute = true;
  else run(load);
};
window.addEventListener('pageshow', (e) => {
  if (e.persisted) location.reload();
});
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && signedIn)
    api('/session').catch((err) => {
      if (err.code === 'unauthorized') lock('Session expired.');
    });
});
run(async () => {
  try {
    await api('/session');
  } catch (err) {
    lock();
    if (err.code !== 'unauthorized') throw err;
    return;
  }
  await activate();
}, 'Checking your session…');
