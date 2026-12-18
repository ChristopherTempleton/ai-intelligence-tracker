'use strict';

const tabList = document.querySelector('[role="tablist"]');
const tabs = Array.from(tabList.querySelectorAll('[role="tab"]'));
const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
const mobile = window.matchMedia('(max-width: 800px)');

function orientTabs() {
  tabList.setAttribute('aria-orientation', mobile.matches ? 'horizontal' : 'vertical');
}

// The URL is the source of truth for direct links, reloads and browser history.
function showPanel() {
  const selected = Math.max(0, tabs.findIndex(tab => tab.hash === location.hash));
  tabs.forEach((tab, index) => {
    const active = selected === index;
    tab.tabIndex = active ? 0 : -1;
    tab.setAttribute('aria-selected', String(active));
    panels[index].hidden = !active;
  });
  document.title = panels[selected].querySelector('h1').textContent + ' · AI Tracker';
  window.scrollTo(0, 0);
}

function selectTab(tab) {
  if (location.hash !== tab.hash) history.pushState(null, '', tab.hash);
  showPanel();
  tab.focus({preventScroll: true});
}

// Keep normal browser behavior for opening links in another tab.
document.addEventListener('click', event => {
  const link = event.target.closest('a[href^="#"]');
  if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const tab = tabs.find(item => item.hash === link.hash);
  if (!tab) return;
  event.preventDefault();
  selectTab(tab);
});

tabList.addEventListener('keydown', event => {
  const index = tabs.indexOf(event.target);
  if (index < 0 || event.altKey || event.metaKey || event.ctrlKey) return;
  const previous = mobile.matches ? 'ArrowLeft' : 'ArrowUp';
  const next = mobile.matches ? 'ArrowRight' : 'ArrowDown';
  let target;
  switch (event.key) {
    case previous: target = (index + tabs.length - 1) % tabs.length; break;
    case next: target = (index + 1) % tabs.length; break;
    case 'Home': target = 0; break;
    case 'End': target = tabs.length - 1; break;
    case ' ': target = index; break;
    default: return;
  }
  event.preventDefault();
  selectTab(tabs[target]);
});

mobile.addEventListener('change', orientTabs);
window.addEventListener('hashchange', showPanel);
window.addEventListener('popstate', showPanel);
window.addEventListener('pageshow', showPanel);
const records = archive.slice().sort((a, b) => b.date.localeCompare(a.date));
const dateFormat = new Intl.DateTimeFormat('en-US', {
  month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'
});

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function story(record, lead = false) {
  const card = element('div', '', 'story');
  const meta = element('div', '', 'eyebrow');
  const date = element('time', dateFormat.format(new Date(record.date)));
  date.dateTime = record.date;
  meta.append(date, ' · ', record.topic || (lead ? record.category : record.type));
  const link = element('a', record.source + (record.source_url.includes('arxiv.org/') ? ' · arXiv' : '') + ' ↗');
  link.href = record.source_url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.setAttribute('aria-label', link.textContent + ' — Source for ' + record.title + ' (opens in a new tab)');
  card.append(meta, element('h2', record.title), element('p', record.summary), link);
  if (!record.source_url) link.replaceWith(element('span', record.source + ' · Link withheld'));
  for (const peer of record.also || []) {
    const other = element('a', peer.source + ' ↗');
    other.href = peer.url;
    other.target = '_blank';
    other.rel = 'noopener noreferrer';
    card.append(' · ', other);
  }
  return card;
}

// Match printed dates and ISO dates, including punctuation pasted from a card.
function normalize(text) {
  return text.toLowerCase().replace(/[’‘]/g, "'").replace(/[,·]/g, ' ').replace(/\s+/g, ' ').trim();
}

function catalog(panel, entries) {
  const indexed = entries.map(record => ({
    record,
    text: normalize([record.title, record.summary, record.type, record.source,
      record.category, record.topic, record.date, dateFormat.format(new Date(record.date))].join(' '))
  }));
  const tools = element('div', '', 'tools');
  const search = element('input', '');
  search.type = 'search';
  search.placeholder = panel.id === 'all' ? 'Search all records' : 'Search ' + panel.id;
  search.setAttribute('aria-label', search.placeholder);
  const type = element('select', '');
  type.setAttribute('aria-label', 'Filter by type');
  type.add(new Option('All types', ''));
  const types = new Set(entries.map(r => r.type.split(' · ').pop()));
  Array.from(types).sort().forEach(value => type.add(new Option(value, value)));
  const order = element('select', '');
  order.setAttribute('aria-label', 'Sort by date');
  order.add(new Option('Newest first', 'desc'));
  order.add(new Option('Oldest first', 'asc'));
  const count = element('p', '', 'count');
  count.setAttribute('role', 'status');
  const list = element('div', '', 'cards');
  const reset = element('button', 'Reset');
  reset.type = 'button';
  reset.addEventListener('click', () => {
    search.value = '';
    type.value = '';
    order.value = 'desc';
    render();
    search.focus();
  });
  tools.append(search, type, order, reset);
  panel.querySelector('.catalog').append(tools, count, list);

  const more = element('button', 'Show more records', 'more');
  more.type = 'button';
  list.after(more);
  let limit = 30;
  more.addEventListener('click', () => {
    const start = limit;
    limit += 30;
    render(true);
    if (list.children[start]) list.children[start].querySelector('a').focus();
  });
  function render(extend) {
    if (extend !== true) limit = 30;
    const query = normalize(search.value);
    const matches = indexed.filter(({record, text}) =>
      (!type.value || record.type.split(' · ').pop() === type.value) &&
      text.includes(query)).map(item => item.record);
    if (order.value === 'asc') matches.reverse();
    count.textContent = matches.length + ' of ' + entries.length + ' records';
    more.hidden = matches.length <= limit;
    list.replaceChildren(...matches.slice(0, limit).map(r => story(r)));
    if (!matches.length) list.append(element('p', 'No matches. Try a different search or reset the filters.'));
  }
  tools.addEventListener('input', render);
  render();
}

document.getElementById('range').textContent = records.length + ' records · ' +
  records[records.length - 1].date.slice(0, 4) + '–' + records[0].date.slice(0, 4);
// These are reviewed examples. Private previews supply the ranked selection separately.
const picks = (typeof selection === 'undefined'
  ? ['SEC-009', 'SEC-006', 'MOD-010', 'LEG-010', 'SEC-008'] : selection)
  .map(id => records.find(r => r.id === id)).filter(Boolean);
const lead = document.getElementById('lead');
if (picks.length) lead.append(story(picks[0], true));
else lead.append(element('h2', 'No qualifying stories in this edition.'));
const highlights = document.getElementById('highlights');
for (const record of picks.slice(1)) {
  const link = element('a', '');
  link.href = record.source_url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.append(element('span', (record.topic || record.type) + ' · ' + dateFormat.format(new Date(record.date)), 'eyebrow'),
              element('b', record.title), element('span', record.source + ' ↗'));
  highlights.append(link);
}
panels.slice(1).forEach(panel => {
  catalog(panel, panel.id === 'all' ? records : records.filter(r => r.category === panel.id));
});
orientTabs();
showPanel();
