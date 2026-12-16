export const $ = (selector) => document.querySelector(selector);
export const template = (name) => $('#' + name + '-template').content.cloneNode(true);
export const time = (value) =>
  value
    ? new Date(value).toLocaleString('en-US', {
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      })
    : 'Never';
export const label = (text) => text[0].toUpperCase() + text.slice(1).replaceAll('_', ' ');

const icons = {
  compass: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M16 8l-2.5 5.5L8 16l2.5-5.5Z',
  bookmark: 'M6 4q0-1 1-1h10q1 0 1 1v17l-6-4-6 4Z',
  user: 'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21c0-9 16-9 16 0',
  settings:
    'M9 4l1-2h4l1 2 2 1 2-.3 2 3.5-1.5 2v3.6l1.5 2-2 3.5-2-.3-2 1-1 2h-4l-1-2-2-1-2 .3-2-3.5 1.5-2v-3.6L3 8.2l2-3.5 2 .3Z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0',
  logout: 'M10 4H4v16h6M10 12h11m-5-5 5 5-5 5',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',
  filter: 'M3 7h5m4 0h9M3 17h9m4 0h5M8 4h4v6H8zm4 10h4v6h-4z',
  refresh: 'M20 9a8.5 8.5 0 0 0-15-3L3 9m0-6v6h6m-5 6a8.5 8.5 0 0 0 15 3l2-3m0 6v-6h-6',
  plus: 'M12 4v16M4 12h16',
  close: 'M5 5l14 14M19 5 5 19',
  back: 'M20 12H4m7-7-7 7 7 7',
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  pin: 'M20 10q0 5-8 12-8-7-8-12a8 8 0 0 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  spark: 'M10 4Q10 13 2 13q8 0 8 9 0-9 8-9-8 0-8-9ZM19 2v6m-3-3h6',
  check: 'M5 12l4 4 10-10',
  link: 'M14 4h6v6M20 4 10 14M10 5H4v15h15v-6',
  copy: 'M9 9h12v12H9zM15 6V3H3v12h3',
  document: 'M5 3h9l5 5v13H5zM14 3v6h5M9 13h6M9 17h4',
  down: 'm6 9 6 6 6-6',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6m0-10v.2',
};
export function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(ns, 'path');
  path.setAttribute('d', icons[name]);
  svg.append(path);
  return svg;
}
export function hydrate(root) {
  root.querySelectorAll('[data-icon]').forEach((item) => item.replaceWith(icon(item.dataset.icon)));
}
// Provider and profile strings are always text nodes.
export function el(tag, cls, ...children) {
  const node = document.createElement(tag);
  node.className = cls;
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
}
export function button(id, title, action, cls = '', glyph) {
  const node = el('button', cls, glyph ? icon(glyph) : null, title);
  node.type = 'button';
  node.dataset.testid = id;
  node.onclick = action;
  return node;
}
export function choice(id, values, value, description) {
  const field = el('select', '');
  field.dataset.testid = id;
  field.setAttribute('aria-label', description);
  for (const [key, name] of Object.entries(values)) field.add(new Option(name, key));
  field.value = value;
  return field;
}
export function evidence(claim) {
  const summary = el('summary', '', 'View source');
  summary.dataset.testid = 'claim-source';
  return el(
    'details',
    '',
    summary,
    ...claim.evidence.map((e) => {
      const [type, index] = e.source_ref.split(':');
      return el(
        'blockquote',
        '',
        el('strong', '', index ? label(type) + ' source ' + index : e.source_ref),
        el('div', 'verbatim', e.excerpt),
      );
    }),
  );
}
export const box = (text) => el('div', 'notice', text);
export const empty = (title, body, ...actions) =>
  el('div', 'panel empty', el('h2', '', title), el('p', '', body), ...actions);
export const operation = () => crypto.randomUUID();
