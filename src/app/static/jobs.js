import {
  $,
  el,
  button,
  hydrate,
  icon,
  template,
  time,
  empty,
  box,
  label,
  choice,
  operation,
} from './ui.js';
import { discover } from './discover.js';
import { detail, logo, age, sourceName } from './job.js';

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const statuses = { saved: 'Saved', applied: 'Applied', hidden: 'Hidden', rejected: 'Rejected' };

export async function jobs(ctx) {
  const { api, run, main, state, modal, close, notify, load } = ctx;
  const saved = state.route === 'saved',
    health = state.health;
  const combined = !saved && !ctx.sampleSearch && Boolean(health.review_sources?.length);
  const unavailable = [];
  let views = [];
  if (combined) {
    const sources = health.review_sources;
    const results = await Promise.allSettled(sources.map(source => api('/shortlist?source=' + encodeURIComponent(source))));
    for (const [index, result] of results.entries()) {
      if (result.status === 'fulfilled') views.push(result.value);
      else if (result.reason?.code === 'unauthorized') throw result.reason;
      else unavailable.push(sources[index]);
    }
  } else if (!saved) {
    views = [health.review && ctx.sampleSearch
      ? await api('/review/sample', 'POST', ctx.sampleSearch) : await api(ctx.reviewPath('/shortlist'))];
  }
  const reports = views.map(view => view.report).filter(Boolean);
  const report = reports.reduce((latest, item) => !latest || Date.parse(item.finished_at) > Date.parse(latest.finished_at)
    ? item : latest, null);
  const entries = saved
    ? await api('/tracked')
    : reports.flatMap(report => report.cards.map((card, rank) => ({
        card,
        rank,
        run_id: report.run_id,
        profile_version: report.profile_version,
        current_profile: report.current_profile,
      }))).sort((left, right) => left.rank - right.rank);
  const recommendations = new Set(views.flatMap(view => view.report?.profile_version === state.profile.id
    ? view.shortlist.map(c => c.listing_id) : []));
  const local = combined || health.review?.local_matches && report?.sources.every(s => s.source !== 'fixture');
  const sources = combined ? health.review_sources : [...new Set(entries.map(({ card }) => card.posting.source))];
  let group = saved ? 'saved' : !local && recommendations.size ? 'recommended' : 'all';
  const filters = { age: '', work: '', source: combined && sources.includes(ctx.resultsSource) ? ctx.resultsSource : '' };
  let sourceFilter = null,
    selected = null,
    selection = 0;
  const mobile = matchMedia('(max-width: 800px)');
  if (!saved) discover(ctx, scan);
  main.append(template('results'));
  if (combined) {
    const options = Object.fromEntries([['', 'All sources'], ...sources.map(source => [source, sourceName(source)])]);
    sourceFilter = choice('results-source', options, filters.source, 'Filter results by source');
    sourceFilter.onchange = () => {
      filters.source = sourceFilter.value;
      render();
    };
    const searchBar = $('#search').parentElement;
    const toolbar = el('div', 'results-toolbar');
    searchBar.before(toolbar);
    toolbar.append(searchBar, sourceFilter);
  }
  if (!saved) {
    const sample = report?.sources.some(s => s.source === 'fixture');
    $('#page-title').textContent = sample ? 'Sample matches'
      : combined ? 'Jobs from all sources' : local ? sourceName(health.review.source) + ' jobs' : 'Job matches';
    if (sample)
      $('#outcome').append(el('p', 'sample-note', 'These fictional listings use local skill matching.' +
        (health.review ? ' Sample decisions last until the preview closes.' : '')));
    else if (entries.some(({ card }) => card.support.status === 'supported'))
      $('#outcome').append(box(health.model_mode === 'synthetic'
        ? 'Simulated recommendations · Review the evidence for each match.'
        : 'AI recommendations · Each match links your confirmed experience to listing evidence.'));
  }

  async function scan(body) {
    const receipt = await api('/scans', 'POST', body);
    close();
    const path = '/scans/' + receipt.run_id;
    notify(receipt.joined ? 'Following the active scan…' : 'Checking listings against your profile…');
    const deadline = Date.now() + 120000;
    while (Date.now() < deadline) {
      const result = await api(path);
      if (result.report) {
        const preferred = selected?.card.listing_id;
        await load(preferred);
        const count = result.shortlist.length;
        const liveRegion = el('div', 'sr-only');
        liveRegion.setAttribute('role', 'status');
        main.append(liveRegion);
        liveRegion.textContent = 'Scan ' + result.report.status + '. ' + count + ' recommendations.';
        notify();
        return;
      }
      if (result.receipt.state === 'interrupted')
        throw { safe: 'Scan interrupted. Start another scan when ready.' };
      await pause(800);
    }
    throw { safe: 'Scan still pending. Refresh to check progress without submitting again.' };
  }
  function addJob() {
    modal('Add a job', template('paste'));
    $('#add-job').onsubmit = (e) => {
      e.preventDefault();
      run(async () => {
        const text = $('#description').value.trim();
        if (!text || /^(https?:\/\/|www\.)\S+$/i.test(text))
          throw { safe: 'Paste the job text, not just a URL.' };
        await scan({
          mode: 'paste',
          title: $('#title').value.trim() || null,
          url: $('#url').value.trim() || null,
          text,
        });
      }, 'Checking the listing…');
    };
  }
  function setupScans() {
    $('#paste').onclick = addJob;
    if (['pending', 'running'].includes(health.latest_scan_state))
      $('#outcome').append(box('Scan in progress. Showing previously available results.'));
    if (health.latest_scan_state === 'interrupted')
      $('#outcome').append(box('The latest scan was interrupted. Start a new scan to refresh results.'));
    const live = health.sources.length > 0;
    if (!report) {
      $('#last').textContent = 'No completed scans';
      if (live)
        $('#outcome').append(button('refresh-scan', 'Check for results', () => run(load), '', 'refresh'));
      return;
    }
    $('#last').append(
      icon('clock'),
      'Last scan ' + time(report.finished_at),
      el('span', 'badge', report.sources.map((s) => sourceName(s.source)).join(' · ')),
    );
    // Delivery is a separate outcome. A mail failure must not hide in-app results.
    const outcome = $('#outcome');
    async function deliveryStatus(attempt = 0) {
      if (!outcome.isConnected) return;
      try {
        const { status } = await api('/scans/' + report.run_id + '/delivery');
        if (!outcome.isConnected) return;
        if (['failed', 'uncertain'].includes(status)) {
          outcome.append(box('Email delivery ' + status + '. Your in-app results are still available.'));
        } else if (status === 'sending' && attempt < 4) {
          setTimeout(() => deliveryStatus(attempt + 1), 3000);
        }
      } catch (err) {
        if (!outcome.isConnected) return;
        if (err.code === 'unauthorized') return ctx.expire();
        outcome.append(box('Email status unavailable. Your in-app results are still available.'));
      }
    }
    deliveryStatus();
    if (report.status !== 'succeeded')
      $('#outcome').append(box(report.status === 'failed'
        ? 'Scan failed. Check Developer Settings for details.'
        : 'Partial results. Some listings or explanations may be unavailable.'));
    if (!report.current_profile || report.profile_version !== state.profile.id)
      $('#outcome').append(box('These results use a previous profile. Scan again for current matches.'));
  }
  if (saved) {
    $('#page-title').textContent = 'Saved jobs';
    $('#last').textContent = 'Your decisions across scans';
    $('#scan-actions').hidden = true;
    const status = choice('saved-filter', statuses, group, 'Job status');
    status.onchange = () => {
      group = status.value;
      render();
    };
    $('#groups').append(status);
  } else if (health.review) {
    $('#scan-actions').hidden = true;
    if (combined) {
      if (report) $('#last').textContent = 'Latest refresh · ' + time(report.finished_at);
      if (unavailable.length)
        $('#outcome').append(box('Could not load saved results from ' + unavailable.map(sourceName).join(', ') + '.'));
      if (reports.some(item => item.status !== 'succeeded'))
        $('#outcome').append(box('Some sources could not return all results in their last search.'));
    } else if (report) {
      $('#last').textContent = label(report.status) + ' · ' + time(report.finished_at);
      if (report.status !== 'succeeded')
        $('#outcome').append(box(report.status === 'failed'
          ? 'No usable listings from this search. Try Sample Search.'
          : local ? 'Some listings could not be loaded. You can still review the results shown.'
            : 'Some AI matches are unavailable. You can still review each listing.'));
    }
  } else setupScans();

  // Scheduled scans can finish while someone is reading a listing. Offer the new
  // results without replacing a review or silently discarding a pending proposal.
  if (!saved && health.sources.length) {
    const panel = $('#outcome');
    const check = async () => {
      if (!panel.isConnected) return;
      if (!document.hidden) {
        try {
          const latest = await api('/shortlist');
          if (!panel.isConnected) return;
          if (
            latest.report &&
            (latest.report.run_id !== report?.run_id ||
              latest.report.current_profile !== report?.current_profile)
          ) {
            panel.append(
              button('new-results', 'Results changed · Refresh', () => run(load), '', 'refresh'),
            );
            return;
          }
        } catch (err) {
          if (!panel.isConnected) return;
          if (err.code === 'unauthorized') return ctx.expire();
          panel.append(box('Could not check for new results. Refresh to try again.'));
          return;
        }
      }
      setTimeout(check, 30000);
    };
    setTimeout(check, report ? 30000 : 3000);
  }
  if (
    !saved &&
    state.preferred &&
    group === 'recommended' &&
    !recommendations.has(state.preferred) &&
    entries.some((e) => e.card.listing_id === state.preferred)
  )
    group = 'all';
  selected = entries.find((e) => e.card.listing_id === state.preferred);
  function openFilters() {
    modal('Filter jobs', template('filter'));
    for (const src of sources)
      $('#source').add(new Option(sourceName(src), src));
    for (const [key, value] of Object.entries(filters)) $('#' + key).value = value;
    $('#reset-filters').onclick = () => $('#filter-form').reset();
    $('#filter-form').onsubmit = (e) => {
      e.preventDefault();
      for (const key of Object.keys(filters)) filters[key] = $('#' + key).value;
      close();
      render();
    };
  }
  $('#filters').onclick = openFilters;
  $('#search').oninput = () => render();
  const cardControls = new Map();
  const list = $('#cards'),
    article = $('#job');

  function update(entry, status) {
    run(async () => {
      const card = entry.card;
      const source = health.review_sources?.includes(card.posting.source) ? '?source=' + card.posting.source : '';
      const result = await api('/listings/' + card.listing_id + '/status' + source, 'PUT', {
        expected_revision: card.revision,
        operation_id: operation(),
        status,
      });
      card.status = result.status;
      card.revision = result.revision;
      recommendations.delete(card.listing_id);
      if (mobile.matches) back();
      render();
      notify('Job marked ' + status + '. Find it under Saved jobs.');
    }, 'Saving job status…');
  }
  function back() {
    main.classList.remove('reading');
    cardControls.get(selected)?.open.focus();
  }
  function select(entry, explicit = false) {
    selected = entry;
    const id = ++selection;
    // Notices and empty states share the list but never participate in selection.
    for (const [job, { node, open }] of cardControls) {
      const active = job === entry;
      node.classList.toggle('active', active);
      open.setAttribute('aria-current', String(active));
    }
    if (explicit && mobile.matches) {
      main.classList.add('reading');
      window.scrollTo(0, 0);
      article.focus();
    }
    if (!entry) {
      article.replaceChildren();
      return;
    }
    const current = () => id === selection && article.isConnected;
    detail(ctx, entry, statuses, (status) => update(entry, status), back, current);
  }
  function render() {
    if (sourceFilter) {
      sourceFilter.value = filters.source;
      ctx.resultsSource = filters.source;
    }
    $('#filters').classList.toggle('on', Object.values(filters).some(Boolean));
    const query = $('#search').value.trim().toLowerCase();
    const matches = entries.filter(({ card: c }) => {
      const p = c.posting;
      return (
        (saved ? c.status === group : group === 'all' || recommendations.has(c.listing_id)) &&
        (!filters.age || filters.age === c.freshness) &&
        (!filters.work || filters.work === p.work_arrangement) &&
        (!filters.source || filters.source === p.source) &&
        [p.title, p.location, p.employer].some((t) => t.toLowerCase().includes(query))
      );
    });
    if (!saved) {
      const controls = Object.entries(local && !recommendations.size
        ? { all: 'All jobs' } : { recommended: 'Recommended', all: 'All jobs' }).map(
        ([key, title]) => {
          const node = button(
            'show-' + key,
            title,
            () => {
              group = key;
              render();
              $('#groups [aria-pressed=true]').focus();
            },
            'quiet',
          );
          node.setAttribute('aria-pressed', String(group === key));
          node.append(
            el('span', 'count', String(key === 'recommended' ? recommendations.size : entries.length)),
          );
          return node;
        },
      );
      $('#groups').replaceChildren(...controls);
    }
    cardControls.clear();
    list.replaceChildren();
    main.classList.remove('reading');
    for (const entry of matches) {
      const c = entry.card,
        p = c.posting;
      const open = button('select-job', '', () => select(entry, true), 'open-card');
      open.append(
        logo(p.employer),
        el(
          'span',
          'card-content',
          el('strong', '', p.title),
          el(
            'span',
            'employer',
            p.employer || null,
            el('span', 'card-source', (p.employer ? ' · ' : '') + sourceName(p.source)),
          ),
          el('span', 'meta', icon('pin'), p.location || 'Location unknown', el('span', 'dot', '·'), age(c)),
        ),
      );
      const save = button('save-card', '', () => update(entry, 'saved'), 'quiet icon bookmark', 'bookmark');
      save.setAttribute('aria-label', 'Save ' + p.title);
      const node = el('div', 'card', open, c.status ? el('span', 'status', label(c.status)) : save);
      if (health.review && p.source === 'adzuna') {
        const credit = el('a', 'adzuna-credit', 'Adzuna');
        credit.href = 'https://www.adzuna.com/';
        credit.target = '_blank';
        credit.rel = 'noopener noreferrer';
        node.append(credit);
      }
      cardControls.set(entry, { node, open });
      list.append(node);
    }
    select(matches.includes(selected) ? selected : matches[0]);
    if (!saved && !local && report?.current_profile && !recommendations.size && entries.length && group === 'all') {
      list.prepend(box('No new supported matches. Showing all listings from this scan.'));
    }
    if (!matches.length) {
      const filtered = query || Object.values(filters).some(Boolean);
      const hasOther = entries.length && !saved && group !== 'all';
      list.append(
        empty(
          filtered
            ? 'No matching jobs'
            : saved
              ? 'No ' + group + ' jobs'
              : !report
                ? 'Ready for your first scan'
                : local ? 'No listings for this search' : 'No recommendations',
          filtered
            ? 'Change your search or filters.'
            : saved
              ? 'Mark a job in Discover to track it here.'
              : hasOther
                ? 'See all listings, including jobs without a supported match.'
                : report?.sources.some(s => s.source === 'fixture') ? 'Try broader keywords or clear the location.' : 'Try Sample Search or review your profile.',
          hasOther
            ? button('view-all', 'View all jobs', () => {
                group = 'all';
                render();
              })
            : null,
        ),
      );
    }
  }
  render();
}
