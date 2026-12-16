'use strict';

const tabList = document.querySelector('[role="tablist"]');
const tabs = Array.from(tabList.querySelectorAll('[role="tab"]'));
const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
const mobile = window.matchMedia('(max-width: 800px)');

// This is the reader's local date, not a data refresh timestamp.
function showDate() {
  const now = new Date();
  const time = document.getElementById('today');
  time.dateTime = [now.getFullYear(), now.getMonth() + 1, now.getDate()]
    .map(number => String(number).padStart(2, '0')).join('-');
  time.textContent = now.toLocaleDateString('en-US', {
    weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
  });
}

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

// Reuse the navigation artwork on the empty catalog pages.
panels.slice(1).forEach((panel, index) => {
  panel.querySelector('.empty').prepend(tabs[index + 1].querySelector('svg').cloneNode(true));
});
mobile.addEventListener('change', orientTabs);
window.addEventListener('hashchange', showPanel);
window.addEventListener('popstate', showPanel);
window.addEventListener('pageshow', showPanel);
document.addEventListener('visibilitychange', showDate);
showDate();
orientTabs();
showPanel();
