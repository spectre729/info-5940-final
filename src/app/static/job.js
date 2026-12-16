import { $, el, template, button, hydrate, icon, box, time, label, choice, evidence } from './ui.js';

export const sourceName = (source) =>
  ({ fixture: 'Sample job', paste: 'Pasted job', adzuna: 'Adzuna', usajobs: 'USAJOBS',
    ashby: 'Ashby', greenhouse: 'Greenhouse' })[source];
export function age(card) {
  if (card.stale) return el('span', 'warn', 'Stale');
  if (card.freshness !== 'fresh')
    return el('span', '', card.freshness === 'older' ? 'Older' : 'Age unknown');
  const hours = Math.floor((Date.now() - Date.parse(card.posting.posted)) / 3600000);
  const relative =
    hours >= 24 ? Math.floor(hours / 24) + 'd ago' : hours >= 1 ? hours + 'h ago' : 'Just posted';
  return el(
    'span',
    'fresh',
    Number.isFinite(hours) && hours >= 0 && hours <= 72 ? 'Fresh · ' + relative : 'Fresh',
  );
}
// Local marks for the synthetic employers. Real employers get plain initials.
export function logo(name) {
  const brands = ['Orbit Labs', 'Bloom Studio', 'Cascade', 'Prism Health', 'Northstar', 'Tandem'];
  const index = brands.indexOf(name);
  if (index === -1)
    return el(
      'span',
      'logo',
      name
        .trim()
        .split(/\s+/)
        .map((v) => v[0])
        .slice(0, 2)
        .join('')
        .toUpperCase() || 'J',
    );
  return el('span', 'logo brand' + index, el('span', 'mark'));
}
function jobText(posting, details) {
  const facts = el('dl', '');
  for (const [key, value] of [
    ['Source', sourceName(posting.source)],
    ['Source ID', posting.source_id || 'Not supplied'],
    ['Posted', posting.posted || 'Unknown'],
    ['Fetched', time(posting.fetched_at)],
    ['Deadline', posting.deadline || 'Unknown'],
    ['Work arrangement', label(posting.work_arrangement)],
    ['Eligibility', label(posting.eligibility)],
  ])
    facts.append(el('dt', '', key), el('dd', '', value));
  const heading = { adzuna: 'Adzuna snippet', usajobs: 'Qualification summary' }[posting.source];
  return el(
    'div',
    '',
    el('h3', '', heading || 'Original listing text'),
    el('p', 'verbatim', details ? details.join('') : posting.text),
    facts,
  );
}

// Derive both actions from the observation, never from its normalized deduplication key.
export function destination(posting, external) {
  const local = (note) => ({ kind: 'local', title: 'View saved description', note });
  if (posting.source === 'fixture')
    return { kind: 'sample', title: 'View sample posting', note: 'Sample job · No live application' };
  if (!external) return local('Preview · External links unavailable');
  if (!['paste', 'adzuna', 'usajobs', 'ashby', 'greenhouse'].includes(posting.source) || !posting.url)
    return local('No external link supplied');
  const adzuna = posting.source === 'adzuna';
  const unavailable = local(adzuna ? 'No usable posting link' : 'No usable external HTTPS link');
  const raw = posting.url;
  if (
    typeof raw !== 'string' ||
    !/^https?:\/\/[^/?#]+/i.test(raw) ||
    /[\s\\\u0000-\u001f\u007f]/.test(raw) ||
    (!adzuna && /%(?![a-f\d]{2})/i.test(raw))
  )
    return unavailable;
  let url;
  try {
    url = new URL(raw);
  } catch {
    return unavailable;
  }
  const host = url.hostname.replace(/\.$/, '');
  const belongsTo = (domain) => host === domain || host.endsWith('.' + domain);
  if (
    (url.protocol !== 'https:' && !(adzuna && url.protocol === 'http:')) ||
    !host || (posting.source === 'ashby' && (host !== 'jobs.ashbyhq.com' || url.port)) ||
    (posting.source === 'greenhouse' && (!['job-boards.greenhouse.io', 'job-boards.eu.greenhouse.io'].includes(host) || url.port)) ||
    url.port === '0' ||
    url.username ||
    url.password ||
    raw.split('/')[2].includes('@') ||
    (!adzuna && (belongsTo('localhost') || host.startsWith('127.') || host === '[::1]' ||
      host === '[::]' || host === '0.0.0.0' || host.startsWith('[::ffff:7f')))
  )
    return unavailable;

  let title = 'View original posting';
  if (posting.source === 'usajobs' && belongsTo('usajobs.gov')) title = 'View on USAJOBS';
  if (posting.source === 'ashby') title = 'View on Ashby';
  if (posting.source === 'greenhouse') title = 'View on Greenhouse';
  if (posting.source === 'paste')
    title = belongsTo('linkedin.com') ? 'View on LinkedIn' : 'Open supplied link';
  const source = { adzuna: 'Adzuna redirect', usajobs: 'USAJOBS', ashby: 'Ashby',
    greenhouse: 'Greenhouse', paste: 'User-provided link' }[
    posting.source
  ];
  return {
    kind: 'external',
    title,
    href: adzuna ? raw : url.href,
    note: source + ' · ' + url.host + ' · Opens in a new tab',
  };
}

function postingActions(ctx, posting, active) {
  const target = destination(posting, document.body.dataset.postings === 'external');
  const actions = $('#posting-actions'),
    source = $('#posting-source');
  const note = ctx.state.health.review && !posting.url ? 'Original posting URL unavailable' : target.note;
  source.append(el('span', '', note));
  if (posting.deadline) source.append(el('span', 'deadline', 'Closes ' + posting.deadline));
  if (target.kind !== 'external') {
    const sample = target.kind === 'sample';
    actions.append(
      button(
        sample ? 'sample-posting' : 'saved-description',
        target.title,
        () => {
          const body = el(
            'div',
            'posting-description',
            el('h3', '', posting.title),
            el('p', '', [posting.employer, posting.location].filter(Boolean).join(' · ')),
          );
          if (sample) {
            body.prepend(el('span', 'badge', target.note));
            body.append(
              el('p', 'verbatim', posting.text),
              el('h3', '', 'How to proceed'),
              el(
                'p',
                '',
                'For a real role, check the posting and follow the employer’s instructions on their site. Return here to mark Applied only after you submit.',
              ),
            );
          } else body.append(jobText(posting));
          ctx.modal(sample ? 'Sample posting' : 'Saved description', body);
        },
        'primary',
        'document',
      ),
    );
    return;
  }

  const link = el('a', 'posting-link', target.title, icon('link'));
  link.dataset.testid = 'source-link';
  link.setAttribute('href', target.href);
  if (posting.source === 'adzuna') {
    const address = el('bdi', 'posting-url', target.href);
    address.dataset.testid = 'posting-url';
    address.dir = 'ltr';
    source.append(address);
  }
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.setAttribute('aria-describedby', 'posting-source');
  const feedback = $('#copy-result');
  let clear;
  const copy = button(
    'copy-link',
    'Copy link',
    async () => {
      if (copy.hasAttribute('aria-busy')) return;
      clearTimeout(clear);
      feedback.textContent = '';
      copy.replaceChildren(icon('copy'), 'Copy link');
      copy.setAttribute('aria-busy', 'true');
      try {
        await navigator.clipboard.writeText(target.href);
        if (!active()) return;
        feedback.textContent = 'Link copied';
        copy.replaceChildren(icon('check'), 'Copied');
        clear = setTimeout(() => {
          copy.replaceChildren(icon('copy'), 'Copy link');
          feedback.textContent = '';
        }, 3000);
      } catch {
        if (!active() || $('dialog').open) return;
        const field = el('input', '');
        field.readOnly = true;
        field.value = target.href;
        field.dataset.testid = 'manual-link';
        ctx.modal(
          'Copy manually',
          el(
            'div',
            '',
            el(
              'p',
              '',
              'Clipboard access is unavailable. Select the link and use your device’s Copy command.',
            ),
            el('label', '', 'Posting URL', field),
          ),
        );
        field.focus();
        field.select();
      } finally {
        copy.removeAttribute('aria-busy');
      }
    },
    '',
    'copy',
  );
  actions.append(link, copy);
}

function hasCitationEvidence([id, ids], claims) {
  const claim = claims.get(id);
  return Boolean(claim && ids.every((key) => claim.evidence.some((e) => e.id === key)));
}

function quickSummary(card, claims, current) {
  const text = card.posting.text.replace(/\s+/gu, ' ').trim();
  const [first, second] = new Intl.Segmenter(undefined, { granularity: 'sentence' }).segment(text);
  const opening = ((first?.segment || '') + (second?.segment || '')).trim();
  const characters = Array.from(opening);
  const prefix = characters.slice(0, 320).join('');
  const excerpt = characters.length > 320 ? prefix.replace(/\s+\S*$/u, '') + '…' : opening;
  const { status, citations, unconfirmed } = card.support;
  let fit = {
    no_match: 'No confirmed fit',
    excluded: 'Eligibility mismatch',
    unevaluated: 'Fit not assessed',
  }[status] || 'Fit unavailable';
  if (status === 'supported' || status === 'local_match') {
    if (citations.length && citations.every((citation) => hasCitationEvidence(citation, claims))) {
      fit = status === 'local_match' || unconfirmed.length ? 'Potential fit' : 'Promising fit';
    }
  }
  if (!current) fit = 'Fit needs a new scan for your current profile';
  return el(
    'section',
    'insights',
    el('h3', '', 'Role overview'),
    el('p', '', excerpt),
    el('h3', '', 'Fit at a glance'),
    el('p', '', fit),
  );
}

function insights(card, claims, demoLocal) {
  const fit = card.support;
  const local = fit.status === 'local_match';
  if (fit.status !== 'supported' && !local)
    return box(
      {
        unavailable: 'Explanation unavailable. You can still read the original listing.',
        no_match: demoLocal
          ? 'No confirmed skill overlap with the demo resume.'
          : 'No supported match with your confirmed profile.',
        excluded: 'Excluded by eligibility rules.',
        unevaluated: 'No skill review for this listing. Check the original job details.',
      }[fit.status] || 'No verified explanation available.',
    );
  if (!fit.citations.every((citation) => hasCitationEvidence(citation, claims)))
    return box('Evidence changed. Refresh your results.');
  const section = el(
    'section',
    'insights',
    el('h3', '', el('span', 'checkmark', icon('check')), local ? 'Verified skill overlap' : 'Why you match'),
  );
  if (local)
    section.append(el('p', 'meta', 'Local evidence from the resume and listing.'));
  for (const [id, , detail, term] of fit.citations) {
    const claim = claims.get(id);
    const summary = el('summary', '', 'Listing evidence');
    summary.dataset.testid = 'listing-evidence';
    section.append(
      el(
        'div',
        'citation',
        el('strong', '', term),
        el('p', 'verbatim', claim.text),
        el(
          'div',
          'proof',
          evidence(claim),
          el('details', '', summary, el('blockquote', 'verbatim', detail)),
        ),
      ),
    );
  }
  const unknown = new Set(fit.unknowns);
  if (card.posting.eligibility === 'unknown') unknown.add('work authorization');
  if (card.posting.work_arrangement === 'unknown') unknown.add('work arrangement');
  if (unknown.size || fit.unconfirmed.length) {
    section.append(el('h3', '', el('span', 'warn', icon('info')), 'Things to verify'));
    if (unknown.size) section.append(el('p', '', Array.from(unknown, label).join(' · ') + ' — unknown'));
    for (const text of fit.unconfirmed)
      section.append(el('p', 'verbatim', 'Unconfirmed requirement · ' + text));
  }
  return section;
}
export function detail(ctx, entry, statuses, update, back, active) {
  const { api, state, notify } = ctx;
  const { card: c, run_id: run, profile_version } = entry;
  const p = c.posting;
  const path = '/scans/' + run + '/listings/' + c.listing_id;
  const current = entry.current_profile && profile_version === state.profile.id;
  const claims = new Map(state.profile.claims.map((v) => [v.id, v]));
  $('#job').replaceChildren(template('job'));
  hydrate($('#job'));
  $('#back').onclick = back;
  $('#company-row').prepend(logo(p.employer));
  $('#job-title').textContent = p.title;
  $('#company').append(
    el('strong', '', p.employer || sourceName(p.source)),
    el('span', 'job-meta', icon('pin'), p.location || 'Location unknown'),
    el('span', 'job-meta', icon('clock'), age(c)),
    el('span', 'badge', label(p.work_arrangement)),
  );
  postingActions(ctx, p, active);
  if (state.health.review && p.source === 'adzuna') {
    const credit = el('a', 'adzuna-credit', 'Adzuna');
    credit.href = 'https://www.adzuna.com/';
    credit.target = '_blank';
    credit.rel = 'noopener noreferrer';
    $('#posting').append(credit);
  }
  const status = choice('job-status', { '': 'Set status', ...statuses }, c.status || '', 'Job status');
  status.options[0].disabled = true;
  status.onchange = () => {
    const value = status.value;
    status.value = c.status || '';
    update(value);
  };
  $('#job-actions').append(status);
  if (!c.status)
    $('#job-actions').append(button('save-job', 'Save', () => update('saved'), '', 'bookmark'));
  if (c.stale)
    $('#company').after(box('Stale result from a previous successful scan. Posting age · ' + c.freshness));
  const content = $('#tab-content');
  let tab;
  function bullets(saved, preview) {
    const eligible = state.profile.claims.filter((c) => c.is_resume_bullet);
    content.replaceChildren(
      el('h3', '', 'Resume bullets'),
      el('p', '', 'Review the order of your original, confirmed bullets. Your profile stays unchanged.'),
    );
    if (!eligible.length)
      content.append(
        box(
          'No eligible resume bullets. Import a resume with intact bullet points and confirm the original text.',
        ),
      );
    if (saved && saved.version !== profile_version)
      content.append(box('The saved order belongs to an earlier profile.'));
    const items =
      preview?.bullets ||
      (saved?.version === profile_version ? saved.claim_ids.map((i) => claims.get(i)) : []);
    if (preview || items.length) {
      content.append(
        el('h3', '', preview ? 'Proposed order' : 'Saved order'),
        el('ol', '', ...items.map((i) => el('li', 'verbatim', i.text, evidence(i)))),
      );
    }
    if (preview) {
      const decide = (accept) =>
        ctx.run(async () => {
          await api('/bullet-previews/' + preview.id + '/decision', 'POST', { accept });
          bullets(accept ? preview.order : saved);
          notify(accept ? 'Order saved for this job.' : 'Proposal rejected. No changes saved.');
        });
      content.append(
        el(
          'div',
          'actions',
          button('accept-order', 'Accept order', () => decide(true), 'primary', 'check'),
          button('reject-order', 'Reject', () => decide(false)),
        ),
      );
    } else if (eligible.length)
      content.append(
        button(
          'preview-order',
          'Preview arrangement',
          () =>
            ctx.run(async () => {
              const result = await api(path + '/bullet-preview', 'POST', {});
              if (result.order.version !== state.profile.id) throw { code: 'conflict' };
              if (!result.bullets.length) throw { safe: 'No relevant bullet order was proposed.' };
              bullets(saved, result);
            }, 'Preparing a preview…'),
          'primary',
          'spark',
        ),
      );
  }
  async function change(key, focus = false) {
    tab = key;
    for (const t of $('#tabs').children) t.setAttribute('aria-pressed', String(t.dataset.testid === key));
    if (focus) $('#tabs [aria-pressed=true]').focus();
    if (key === 'summary-tab') return content.replaceChildren(quickSummary(c, claims, current));
    if (!current && key !== 'description-tab')
      return content.replaceChildren(
        box('Earlier profile version. Scan again to see current evidence and arrange bullets.'),
      );
    if (key === 'match-tab') {
      const demoLocal = state.demoProfiles?.selected === 'resume' ||
        state.health.review?.local_matches && ['ashby', 'adzuna', 'greenhouse'].includes(p.source);
      return content.replaceChildren(insights(c, claims, demoLocal));
    }
    if (!current) return content.replaceChildren(jobText(p));
    content.replaceChildren(el('p', '', 'Loading…'));
    try {
      if (key === 'description-tab') {
        const listing = await api(path);
        if (active() && tab === key) content.replaceChildren(jobText(p, listing.details));
      } else {
        const { arrangement } = await api('/listings/' + c.listing_id + '/bullet-arrangement');
        if (active() && tab === key) bullets(arrangement);
      }
    } catch (err) {
      if (!active() || tab !== key) return;
      if (err.code === 'unauthorized') return ctx.expire();
      if (key === 'description-tab') {
        content.replaceChildren(box('Showing saved evidence. Refresh to check for updates.'), jobText(p));
        return;
      }
      content.replaceChildren(
        box('Could not load this version. Refresh the results and try again.'),
        button('reload-job', 'Refresh', () => ctx.run(ctx.load), '', 'refresh'),
      );
    }
  }
  for (const [key, name] of [
    ['summary-tab', 'Quick summary'],
    ['match-tab', 'Match insights'],
    ['description-tab', 'Job details'],
    ...(state.health.review ? [] : [['bullets-tab', 'Resume bullets']]),
  ])
    $('#tabs').append(
      button(key, name, () => change(key, true), 'quiet', key === 'match-tab' ? 'spark' : null),
    );
  change('match-tab');
}
