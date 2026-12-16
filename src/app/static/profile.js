import { $, template, button, el, box, evidence, operation, choice } from './ui.js';

function preferences(pairs) {
  const values = new Map(pairs);
  for (const key of ['Role', 'Location', 'Work arrangement']) {
    if (!pairs.some(([name]) => name.toLowerCase() === key.toLowerCase())) values.set(key, '');
  }
  const fields = [];
  const parent = $('#preferences');
  parent.append(el('h3', '', 'Search preferences'));
  for (const [key, value] of values) {
    const field = el('input', '');
    field.dataset.testid = 'preference-input';
    field.maxLength = 500;
    field.value = value;
    fields.push([key, field]);
    parent.append(el('label', '', key, field));
  }
  return () =>
    fields.filter(([, field]) => field.value.trim()).map(([key, field]) => [key, field.value.trim()]);
}
export async function source(file) {
  if (!file.size || file.size > 5242880 || !/\.(pdf|txt)$/i.test(file.name))
    throw { safe: 'Choose a nonempty PDF or TXT file up to 5 MiB, or paste the text.' };
  const bytes = new Uint8Array(await file.arrayBuffer());
  let data = '';
  for (let i = 0; i < bytes.length; i += 8192) data += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return { kind: /\.pdf$/i.test(file.name) ? 'pdf' : 'text', content: btoa(data) };
}

export function profileScreen({ api, run, main, state, load, go, notify }) {
  const current = state.profile;
  const version = current?.id ?? null;
  const body = el('div', 'profile-body');
  main.append(el('h1', '', 'My profile'), body);

  function start() {
    body.replaceChildren(template('import'));
    if (current) {
      $('#import h2').textContent = 'Replace your profile';
      $('#import h2').after(box('Import all sources again. Confirming replaces the previous claims.'));
      $('#import').append(button('cancel-import', 'Cancel', show, 'quiet'));
    }
    const prefs = preferences(current?.preferences || []);
    $('#import').onsubmit = (e) => {
      e.preventDefault();
      run(async () => {
        const files = [...$('#files').files],
          text = $('#bio').value.trim();
        if (!files.length && !text) throw { safe: 'Add at least one resume or paste your experience.' };
        if (files.length + Number(!!text) > 8 || files.reduce((size, f) => size + f.size, 0) > 9437184)
          throw { safe: 'Use up to eight sources within the 12 MiB encoded request limit.' };
        const sources = await Promise.all(files.map(source));
        if (text) sources.push({ kind: 'paste', content: text });
        const data = { sources, preferences: prefs(), expected_version: version };
        if (new Blob([JSON.stringify(data)]).size > 12582912)
          throw { safe: 'Request too large. Use smaller files or paste less text.' };
        review(await api('/profile/imports', 'POST', data), false);
      }, 'Extracting claims for your review…');
    };
  }
  function review(draft, editing) {
    body.replaceChildren(template('review'));
    window.scrollTo(0, 0);
    const acceptAll = $('#accept-all-claims');
    const conflicts = new Set(draft.conflicts.flat());
    const groups = new Map();
    const edits = draft.claims.map((claim, i) => {
      const conflict = conflicts.has(claim.id);
      const sourceRef = claim.evidence[0]?.source_ref || '';
      const [kind, sourceIndex] = sourceRef.split(':');
      const sourceLabel = sourceIndex ? labelSource(kind, sourceIndex) : 'Profile claims';
      const location = claim.group;
      const key = JSON.stringify([sourceRef, location?.offset ?? null]);
      if (!groups.has(key)) {
        const parts = [sourceLabel, location?.section, location?.experience].filter(Boolean);
        groups.set(key, { title: parts.join(' · '), sourceIndex: Number(sourceIndex) || 0,
          offset: location?.offset ?? -1, rows: [], choices: [] });
      }
      const group = groups.get(key);
      const action = choice(
        'claim-action',
        { defer: 'Defer', accept: 'Accept', correct: 'Correct', reject: 'Reject' },
        editing ? 'accept' : 'defer',
        'Decision for claim ' + (i + 1),
      );
      const field = el('textarea', '');
      field.dataset.testid = 'correction';
      field.setAttribute('aria-label', 'Correction for claim ' + (i + 1));
      field.maxLength = 2000;
      field.value = claim.text;
      function updateCorrection() {
        field.hidden = action.value !== 'correct';
        field.required = !field.hidden;
      }
      action.onchange = () => {
        updateCorrection();
        updateAcceptance();
      };
      updateCorrection();
      if (!conflict) group.choices.push(action);
      group.rows.push(
        el(
          'div',
          'claim',
          conflict ? box('Conflict · ' + claim.fact_key) : null,
          el('div', 'row', el('strong', 'verbatim', claim.text), action),
          field,
          evidence(claim),
        ),
      );
      return () => ({
        claim_id: claim.id,
        action: action.value,
        correction: field.hidden ? null : field.value.trim(),
      });
    });
    const ordered = [...groups.values()].sort((a, b) => a.sourceIndex - b.sourceIndex || a.offset - b.offset);
    const eligible = ordered.flatMap(group => group.choices);

    function updateAcceptance() {
      acceptAll.disabled = !eligible.some(action => action.value === 'defer');
      for (const group of ordered) {
        group.accept.disabled = !group.choices.some(action => action.value === 'defer');
      }
    }

    function acceptRemaining(choices) {
      for (const action of choices) {
        if (action.value === 'defer') action.value = 'accept';
      }
      updateAcceptance();
    }

    for (const group of ordered) {
      group.accept = button('accept-claim-group', 'Accept remaining in group',
        () => acceptRemaining(group.choices), 'quiet');
      const heading = el('div', 'row claim-group-heading', el('h3', '', group.title));
      if (group.choices.length && !editing) heading.append(group.accept);
      $('#claims').append(el('section', 'claim-group', heading, ...group.rows));
    }
    acceptAll.hidden = editing;
    acceptAll.onclick = () => acceptRemaining(eligible);
    updateAcceptance();
    const prefs = preferences(draft.preferences);
    $('#discard').onclick = () =>
      run(async () => {
        await api('/profile/drafts/' + draft.id, 'DELETE');
        await load();
      });
    $('#review').onsubmit = (e) => {
      e.preventDefault();
      run(async () => {
        const decisions = edits.map((read) => read());
        if (!decisions.some((d) => ['accept', 'correct'].includes(d.action)))
          throw { safe: 'Accept or correct at least one claim.' };
        for (const group of draft.conflicts) {
          const resolved = new Set();
          decisions.forEach((d, i) => {
            if (!group.includes(d.claim_id)) return;
            if (d.action === 'defer')
              throw {
                safe: 'Resolve conflicting claims before continuing. Choose a value and reject the other or correct both.',
              };
            if (d.action !== 'reject') resolved.add(d.correction ?? draft.claims[i].text);
          });
          if (resolved.size > 1)
            throw { safe: 'Conflicting claims still disagree. Correct or reject one value.' };
        }
        await api('/profile/confirm', 'POST', {
          draft_id: draft.id,
          expected_version: draft.expected_version,
          preferences: prefs(),
          operation_id: operation(),
          edits: decisions,
        });
        await go('discover');
        notify('Profile confirmed. Only your confirmed claims are used for matching.');
      }, 'Confirming your profile…');
    };
  }
  function show() {
    if (!current) return start();
    const claims = el(
      'section',
      'panel spaced',
      el(
        'div',
        'row',
        el('h2', '', 'Confirmed claims'),
        button('edit-profile', 'Edit profile', () =>
          run(async () => review(await api('/profile/edits', 'POST'), true)),
        ),
      ),
    );
    current.claims.forEach((c) =>
      claims.append(
        el(
          'div',
          'claim',
          el('small', '', c.is_resume_bullet ? 'Original resume bullet' : 'Confirmed claim'),
          el('p', 'verbatim', c.text),
          evidence(c),
        ),
      ),
    );
    const prefs = el('section', 'panel spaced', el('h2', '', 'Search preferences'));
    current.preferences.forEach(([k, v]) => prefs.append(el('p', '', el('strong', '', k + ' · '), v)));
    if (!current.preferences.length) prefs.append(el('p', '', 'Edit your profile to add preferences.'));
    prefs.append(button('replace-profile', 'Import new sources', start, '', 'plus'));
    body.replaceChildren(el('div', 'columns', claims, prefs));
  }
  show();
}

function labelSource(kind, index) {
  if (kind === 'paste') return 'Pasted text ' + index;
  return 'Resume ' + index;
}
