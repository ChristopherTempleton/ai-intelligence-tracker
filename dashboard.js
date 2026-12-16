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
  meta.append(date, ' · ', lead ? record.category : record.type);
  const link = element('a', record.source + (record.source_url.includes('arxiv.org/') ? ' · arXiv' : '') + ' ↗');
  link.href = record.source_url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.setAttribute('aria-label', 'Open source for ' + record.title + ' in a new tab');
  card.append(meta, element('h2', record.title), element('p', record.summary), link);
  return card;
}

function catalog(panel, entries) {
  const tools = element('div', '', 'tools');
  const search = element('input', '');
  search.type = 'search';
  search.placeholder = 'Search ' + panel.id;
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
  tools.append(search, type, order);
  panel.querySelector('.catalog').append(tools, count, list);

  function render() {
    const query = search.value.trim().toLowerCase();
    const matches = entries.filter(r =>
      (!type.value || r.type.split(' · ').pop() === type.value) &&
      [r.title, r.summary, r.type, r.source, r.date].join(' ').toLowerCase().includes(query));
    if (order.value === 'asc') matches.reverse();
    count.textContent = matches.length + ' of ' + entries.length + ' records';
    list.replaceChildren(...matches.map(r => story(r)));
    if (!matches.length) list.append(element('p', 'No matches. Try another search or select All types.'));
  }
  tools.addEventListener('input', render);
  render();
}

document.getElementById('range').textContent = records.length + ' records · ' +
  records[records.length - 1].date.slice(0, 4) + '–' + records[0].date.slice(0, 4);
const featured = records.find(r => r.featured) || records[0];
document.getElementById('lead').append(story(featured, true));
panels.slice(1).forEach(panel => {
  const entries = records.filter(r => r.category === panel.id);
  const link = document.querySelector('.directory a[href="#' + panel.id + '"]');
  link.querySelector('b').append(element('small', entries.length));
  link.querySelector('span').textContent = entries[0].title;
  catalog(panel, entries);
});
orientTabs();
showPanel();
