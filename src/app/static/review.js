import { el, button, box, choice, time, label } from './ui.js';
import { jobs } from './jobs.js';
import { source } from './profile.js';

const names = { adzuna: 'Adzuna', usajobs: 'USAJOBS', ashby: 'Ashby', greenhouse: 'Greenhouse', gemini: 'Gemini' };

function budget(info) {
  const panel = el('section', 'panel allowance');
  panel.setAttribute('aria-live', 'polite');
  if (['ashby', 'greenhouse'].includes(info.source)) {
    panel.append(el('h2', '', 'Manual board search'));
    if (Number.isInteger(info.used))
      panel.append(el('p', 'meta', 'Board requests · ' + info.used));
    for (const [board, status] of Object.entries(info.attempts || {}))
      panel.append(el('p', 'meta', board + ' · ' + status));
    return panel;
  }
  const total = info.limits.total;
  panel.append(el('h2', '', info.remaining
    ? (total - info.used) + ' of ' + total + ' calls remaining'
    : total + '-call limit · locked'));
  const counts = el('div', 'allowance-counts');
  for (const [id, name] of Object.entries(names)) {
    const limit = info.limits[id];
    if (!limit) continue;
    counts.append(el('div', '', el('strong', '', name),
      el('span', '', info.remaining ? info.remaining[id] + ' / ' + limit + ' left' : 'Limit ' + limit)));
  }
  panel.append(counts, el('p', 'meta', info.remaining
    ? 'Failed and uncertain attempts count. No retries or automatic resets.'
    : 'Usage unavailable until the protected ledger is verified.'));
  if (info.team_confirmed)
    panel.append(el('p', 'meta', 'Team confirmed free access and Gemini capacity. Billing is disabled.'));
  const attempts = Object.entries(info.attempts || {});
  if (info.remaining && info.limits.gemini)
    panel.append(el('p', 'meta', 'Gemini attempts · ' + attempts.filter(([s]) => s.startsWith('fit-')).length));
  for (const [slot, result] of attempts) {
    const title = slot.startsWith('fit-') ? 'Gemini fit ' + slot.slice(4)
      : slot === 'adzuna-2' ? 'Adzuna request 2' : names[slot] + ' request 1';
    panel.append(el('p', 'meta', title + ' · ' + result));
  }
  return panel;
}

function candidate(profile, title, note) {
  return el('section', 'panel review-candidate', el('h2', '', title),
    note ? el('p', 'meta', note) : null,
    el('ul', '', ...profile.claims.map(c => el('li', '', c.text))));
}

function resumeProfiles(ctx) {
  const { api, load, main, run, state } = ctx;
  const { demoProfiles, profile } = state;
  const profiles = { sample: 'Sample profile' };
  if (demoProfiles.has_resume) profiles.resume = 'My resume';
  const select = choice('demo-profile-choice', profiles, demoProfiles.selected, 'Profile used for matching');
  select.onchange = () => run(async () => {
    try {
      await api('/review/profile/selection', 'PUT', { profile: select.value });
      await load();
    } catch (error) {
      select.value = demoProfiles.selected;
      throw error;
    }
  });
  const controls = el('section', 'panel spaced', el('label', '', 'Profile used for matching', select),
    el('p', 'meta', 'Your resume stays in this session and survives a page refresh.'));
  const file = el('input', '');
  file.type = 'file';
  file.accept = '.pdf,.txt';
  file.required = true;
  file.dataset.testid = 'demo-resume-file';
  const submit = el('button', 'primary', 'Preview resume');
  submit.type = 'submit';
  submit.dataset.testid = 'demo-resume-preview';
  const upload = el('form', '', el('label', '', demoProfiles.has_resume ? 'Replace resume' : 'Add resume', file), submit);
  upload.onsubmit = event => {
    event.preventDefault();
    run(async () => {
      await api('/review/profile/resume', 'POST', await source(file.files[0]));
      await load();
    }, 'Reading resume…');
  };
  controls.append(upload);
  main.append(controls);
  if (demoProfiles.draft) {
    const draft = demoProfiles.draft;
    const preview = candidate(draft, 'Review resume excerpts', 'Use this resume to match jobs with these excerpts.');
    preview.append(el('div', 'actions',
      button('demo-resume-use', 'Use this resume', () => run(async () => {
        await api('/review/profile/selection', 'PUT', { profile: 'resume', draft_version: draft.id });
        await load();
      }), 'primary', 'check'),
      button('demo-resume-discard', 'Discard preview', () => run(async () => {
        await api('/review/profile/drafts/' + draft.id, 'DELETE');
        await load();
      }), 'quiet')));
    main.append(preview);
  }
  main.append(candidate(profile, demoProfiles.selected === 'resume' ? 'My resume' : 'Sample profile',
    demoProfiles.selected === 'resume' ? 'Resume excerpts used for Match Insights' : 'Synthetic candidate'));
}

export async function review(ctx) {
  const { main, api, run, load, state } = ctx;
  const info = state.health.review;
  if (state.route === 'profile') {
    main.append(el('h1', '', 'Resume and profile'));
    if (state.demoProfiles) resumeProfiles(ctx);
    else main.append(candidate(state.profile, 'Confirmed sample profile', 'Synthetic candidate · Read only'));
    main.append(button('confirm-sample-profile', state.demoProfiles ? 'Go to Discover' : 'Use confirmed profile',
      () => run(() => ctx.go('discover')), 'primary', 'arrow'));
    return;
  }
  if (state.route !== 'settings') return jobs(ctx);
  main.append(el('h1', '', 'Developer Settings'));
  const panel = el('section', 'panel spaced',
    el('h2', '', info.blockers.length ? 'Live search locked' : info.running ? 'Search in progress'
      : info.locked ? 'Search closed' : 'Ready for Live Search'),
    el('p', '', (names[info.source] || 'Adzuna') + ' · Live search provider'),
    el('p', '', ['ashby', 'greenhouse'].includes(info.source) ? 'Each confirmed search refreshes the selected public boards.'
      : 'Manual search only. No automatic retries, scheduled scans, email or paid access.'));
  for (const reason of info.blockers) panel.append(box(reason));
  if (info.team_confirmed) panel.append(el('p', 'meta', 'Windows readiness check'));
  panel.append(button('local-refresh', 'Refresh status', () => run(load), 'quiet', 'refresh'));
  main.append(el('div', 'review-grid', panel, budget(info)));
  if (info.completed) {
    const { report } = await api(ctx.reviewPath('/shortlist'));
    if (report) diagnostics(panel, report);
  }
}

export function diagnostics(panel, report) {
  const note = text => panel.append(el('p', 'meta', text));
  panel.append(el('h3', '', 'Last search · ' + label(report.status)));
  note(time(report.finished_at));
  const v = report.validation;
  if (v) {
    note((names[report.sources[0]?.source] || 'Source') + ' · ' + v.returned + ' returned · ' + v.usable + ' usable · ' +
      (v.returned - v.usable) + ' skipped');
    note('Skipped rows · ' + v.malformed + ' invalid · ' + v.protected + ' protected · ' + v.overflow + ' over limit');
    note('Listings without an original URL · ' + v.withheld);
  } else {
    for (const s of report.sources)
      note(label(s.source) + ' · ' + (s.error ? label(s.error) : 'Completed') +
        ' · Last success ' + time(s.last_success) + (s.stale ? ' · Stale cache' : '') +
        ' · ' + s.rejected_count + ' skipped');
  }
}
