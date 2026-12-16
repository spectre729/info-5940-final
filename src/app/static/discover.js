import { el, button, box } from './ui.js';

function field(id, title, placeholder, value, maxLength) {
  const input = el('input', '');
  input.dataset.testid = id;
  input.type = 'search';
  input.maxLength = maxLength;
  input.placeholder = placeholder;
  input.autocomplete = 'off';
  input.value = value || '';
  return { input, label: el('label', '', title, input) };
}

export function discover(ctx, scan) {
  const { main, run, api, load, modal, close, go, state } = ctx;
  const { health, profile } = state;
  const review = health.review;
  const ashby = review?.source === 'ashby';
  const ready = review ? !review.locked && !review.blockers.length : health.sources.length > 0;
  const section = el('section', 'discover-panel panel');
  const preferences = new Map(profile.preferences);
  const role = preferences.get('Role') || review?.query || '';
  const keywords = field('keywords', 'Job title or keywords', `e.g. ${role || 'Data analyst'}`,
    ctx.search?.keywords, 120);
  const location = field('location', 'Location', 'Any location',
    ctx.search?.location, 100);
  const who = review ? 'Sample resume' : 'Your profile';
  const edit = button('review-profile', who + ' · ' + profile.claims.length + ' confirmed claims',
    () => run(() => go('profile')), 'text', 'check');
  section.append(el('div', 'row', el('h1', '', 'Discover jobs'), edit));
  const form = el('form', 'discovery-fields');
  const live = button(review ? 'review-search' : 'run-live', 'Live Search', () => search(true),
    ready ? 'primary' : '', 'search');
  live.disabled = !ready;
  const sample = button('scan', 'Sample Search', () => search(false), ready ? '' : 'primary', 'spark');
  form.append(keywords.label, location.label, el('div', 'actions', live, sample));
  form.onsubmit = event => { event.preventDefault(); search(false); };
  section.append(form, el('p', 'meta', ready
    ? ashby ? 'Live Search loads the Ashby board. Job and location filters run locally.'
      : 'Live Search uses job providers and AI matching. Sample Search uses fictional listings and local skill matches.'
    : 'Live Search is unavailable. Explore sample jobs with your confirmed skills, entirely offline.'));
  if (review && ctx.sampleSearch && review.completed)
    section.append(button('return-live', 'Show previous live results', () => run(async () => {
      ctx.sampleSearch = null;
      await load();
    }), 'text', 'back'));
  main.append(section);

  function search(isLive) {
    const options = { keywords: keywords.input.value.trim(), location: location.input.value.trim() };
    ctx.search = options;
    if (!isLive) {
      if (!review) return run(() => scan({ mode: 'sample', search: options }), 'Matching sample listings…');
      return run(async () => {
        ctx.sampleSearch = options;
        try { await load(); } catch (error) { ctx.sampleSearch = null; throw error; }
      }, 'Matching sample listings…');
    }
    if (!ready) return;
    const query = { ...options, keywords: ashby ? options.keywords : options.keywords || role };
    if (!query.keywords && !ashby) {
      keywords.input.focus();
      ctx.notify('Enter a job title or skill for Live Search.', true);
      return;
    }
    run(async () => {
      const ticket = review ? await api('/review/confirm', 'POST', query) : null;
      const confirm = button('confirm-live', 'Run live search once', event => {
        if (!event.isTrusted || confirm.disabled) return;
        confirm.disabled = true;
        close();
        run(async () => {
          if (!review) return scan({ mode: 'live', search: query });
          live.disabled = true;
          ctx.sampleSearch = null;
          try { await api('/review/run', 'POST', ticket); }
          catch {
            await load();
            throw { safe: 'Check Developer Settings for the search status. No automatic retry.' };
          }
          await load();
        }, ashby ? 'Loading Ashby listings…' : 'Finding jobs and checking your fit…');
      }, 'primary', 'arrow');
      modal('Confirm live search', el('div', 'review-confirm',
        el('h3', '', (query.keywords || 'All job titles') + ' · ' + (query.location || 'Any location')),
        el('p', '', ashby ? 'Load the public Ashby board once and filter the listings on this device.'
          : review
          ? 'Send these search terms to ' + (review.source === 'usajobs' ? 'USAJOBS' : 'Adzuna')
            + '. Gemini receives only the synthetic claims and recognized skills from up to two listings.'
          : 'Send these terms to configured job providers. AI matching may use your confirmed profile and listing text.'),
        box('Use job keywords and place names only. Do not include personal information.'),
        el('div', 'actions', button('cancel-review', 'Cancel', close), confirm)));
    });
  }
}
