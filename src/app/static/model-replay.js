import { box, button, choice, el } from './ui.js';

const path = '/review/model-replay';

function explanation(fit, status, rule) {
  if (!fit) {
    if (status === 'unavailable')
      return box(rule === 'unknown_claim_id'
        ? 'Output rejected. The proposed citation refers to a claim outside the confirmed profile.'
        : 'The model explanation is unavailable. The listing evidence is still shown.');
    if (status === 'no_match') return box('No supported fit was returned for this example.');
    return null;
  }
  const panel = el('div', 'insights');
  for (const citation of fit.matches) {
    const resume = el('details', '', el('summary', '', 'Resume citation'),
      el('p', 'verbatim', citation.claim.text), ...citation.claim.evidence.map(item =>
        el('blockquote', '', item.excerpt)));
    const listing = el('details', '', el('summary', '', 'Listing citation'), el('p', 'verbatim', citation.detail));
    panel.append(el('div', 'citation', el('strong', '', citation.shared_term), resume, listing));
  }
  if (fit.unconfirmed_requirements.length)
    panel.append(el('h4', '', 'Unconfirmed requirements'),
      el('ul', '', ...fit.unconfirmed_requirements.map(item => el('li', '', item))));
  if (fit.unknowns.length)
    panel.append(el('h4', '', 'Unknowns'), el('ul', '', ...fit.unknowns.map(item => el('li', '', item))));
  return panel;
}

export async function modelReplay(ctx) {
  const { api, load, main, run, modal, close } = ctx;
  const data = await api(path);
  const state = data.replay;
  const post = (action, payload = {}) => run(async () => {
    await api(path + '/' + action, 'POST', payload);
    await load();
  });
  main.append(el('h1', '', 'Model replay'),
    el('p', 'meta', 'Synthetic model responses are validated against a fictional resume and job.'));

  const claims = el('section', 'panel spaced', el('h2', '', 'Resume claim review'),
    el('details', '', el('summary', '', 'Fictional resume'), el('pre', 'verbatim', data.resume)),
    button('replay-extract', state.draft ? 'Run extraction again' : 'Replay claim extraction', () => post('extract')));
  if (state.draft) {
    const form = el('form', '');
    const edits = state.draft.claims.map((claim, index) => {
      const action = choice('replay-claim-action', { accept: 'Accept', correct: 'Correct', reject: 'Reject' },
        'accept', 'Decision for claim ' + (index + 1));
      const correction = el('textarea', '');
      correction.dataset.testid = 'replay-correction';
      correction.setAttribute('aria-label', 'Correction for claim ' + (index + 1));
      correction.value = claim.text;
      correction.maxLength = 2000;
      action.onchange = () => { correction.required = !(correction.hidden = action.value !== 'correct'); };
      action.onchange();
      form.append(el('div', 'claim', el('div', 'row', el('strong', '', claim.text), action),
        correction, el('details', '', el('summary', '', 'Resume source'),
          ...claim.evidence.map(item => el('blockquote', '', item.excerpt)))));
      return () => ({ claim_id: claim.id, action: action.value,
        correction: action.value === 'correct' ? correction.value.trim() : null });
    });
    const confirm = el('button', 'primary', 'Confirm claims');
    confirm.dataset.testid = 'replay-confirm';
    form.append(confirm);
    form.onsubmit = event => {
      event.preventDefault();
      post('confirm', { draft_id: state.draft.id, edits: edits.map(edit => edit()) });
    };
    claims.append(form);
  }
  if (state.profile)
    claims.append(el('h3', '', 'Confirmed claims'),
      el('ul', '', ...state.profile.claims.map(claim => el('li', '', claim.text))));
  main.append(claims);

  const fixture = el('section', 'panel spaced', el('h2', '', data.listing.title),
    el('ul', '', ...data.listing.details.map(detail => el('li', '', detail))));
  main.append(fixture);
  if (state.profile) {
    const fit = el('section', 'panel spaced', el('h2', '', 'Fit explanation'),
      el('div', 'actions', button('replay-fit', 'Replay fit explanation', () => post('fit')),
        button('replay-invalid-fit', 'Replay a rejected response', () => post('fit', { invalid: true }))),
      explanation(state.fit, state.fit_status, state.fit_rule));
    const confirmed = new Map(state.profile.claims.map(claim => [claim.id, claim]));
    const order = item => el('ol', '', ...item.claim_ids.map(id => {
      const claim = confirmed.get(id);
      return el('li', '', claim.text, el('details', '', el('summary', '', 'Original resume source'),
        ...claim.evidence.map(source => el('blockquote', '', source.excerpt))));
    }));
    const bullets = el('section', 'panel spaced', el('h2', '', 'Resume bullet arrangement'),
      button('replay-arrange', 'Replay bullet arrangement', () => post('arrange')));
    if (!state.profile.claims.some(claim => claim.is_resume_bullet)) {
      bullets.querySelector('button').disabled = true;
      bullets.append(box('Confirm an original resume bullet to request an arrangement.'));
    }
    if (state.proposal) {
      const [id, proposal] = state.proposal;
      bullets.append(el('h3', '', 'Proposed order'), order(proposal),
        el('div', 'actions',
          button('replay-accept', 'Accept order', () => post('bullets', { proposal_id: id, accept: true }), 'primary'),
          button('replay-reject', 'Reject order', () => post('bullets', { proposal_id: id, accept: false }))));
    }
    if (state.accepted) bullets.append(el('h3', '', 'Accepted order for this session'), order(state.accepted));
    main.append(fit, bullets);
  }

  if (data.live_model) {
    const launch = button('replay-live-fit', 'Request live explanation', () => {
      modal('Confirm live model request', el('div', '',
        el('p', '', 'Send the fixed fictional case to ' + data.live_model + '. This uses the one-request allowance.'),
        el('div', 'actions', button('replay-live-cancel', 'Cancel', close),
          button('replay-live-confirm', 'Send one request', () => post('live-fit', { confirmed: true }), 'primary'))));
    });
    launch.disabled = !data.live_ready;
    main.append(el('section', 'panel spaced', el('h2', '', 'Live model explanation'),
      el('p', 'meta', data.live_model + ' · Fixed fictional example'),
      launch, !data.live_ready && !state.live_status ? box('The live allowance is unavailable.') : null,
      explanation(state.live_fit, state.live_status)));
  }
}
