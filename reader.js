'use strict';

// Private design comparison. Keep all selected records, dates and reader behavior
// in the dashboard. These views only receive the resolved, ordered edition.
const academicEdition = (() => {
  const reading = document.body.dataset.design === 'reading';
  const header = document.querySelector('header');
  const portfolio = header.querySelector('.publine a').href;
  const archiveLink = header.querySelector('.archives');
  const date = header.querySelector('#issue-date');
  const menu = header.querySelector('nav');
  const title = header.querySelector('#nameplate');
  const warning = header.querySelector('#warnings');
  const number = i => String(i + 1).padStart(2, '0');

  // Geometry echoes the gold stamping on the portfolio covers. The mesh
  // is decorative, with no axes or implied relationship to the feed.
  function drawing(box, className, lines) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', box);
    svg.setAttribute('class', className);
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.innerHTML = lines;
    return svg;
  }

  function seal(topic) {
    let lines = '';
    const stack = topic === 'models';
    const pages = topic === 'legislation' || topic === 'leadership';
    const count = stack ? 8 : pages ? 15 : 16;
    for (let i = 0; i < count; i++) {
      if (stack) lines += '<path d="M5 ' + (28 + i * 6) + 'l45 -19 45 19 -45 19Z"/>';
      else if (pages) {
        const x = 5 + i * 3;
        lines += '<path d="M' + x + ' 79V' + (20 + i * 4) + 'L50 79 ' + (100 - x) + ' ' + (20 + i * 4) + 'V79"/>';
      } else {
        lines += '<ellipse cx="50" cy="50" rx="47" ry="17" transform="rotate(' + i * 180 / count + ' 50 50)"/>';
      }
    }
    return drawing('0 0 100 100', 'seal', lines);
  }

  function engraving() {
    let lines = '';
    for (let i = 0; i <= 34; i++) {
      const d = i / 34;
      lines += '<path d="M0 ' + (67 + i) + ' C100 ' + (65 + 115 * d) + ' 100 ' +
        (167 - 210 * d) + ' 220 ' + (75 - i) + ' S345 ' + (130 + 78 * d) + ' 480 ' + (34 + 2 * i) + '"/>';
    }
    return drawing('0 0 480 155', 'engraving', lines);
  }

  function masthead() {
    document.querySelector('meta[name=theme-color]').content = '#111c29';
    const brand = jump(portfolio, 'Christopher Templeton');
    brand.className = 'brand';
    const initials = element('i', 'CT');
    initials.setAttribute('aria-hidden', 'true');
    brand.prepend(initials);
    const top = element('div', '', 'portfolio');
    const links = element('nav', '');
    links.setAttribute('aria-label', 'Portfolio');
    const here = jump('#overview', 'AI Tracker');
    here.setAttribute('aria-current', 'page');
    links.append(jump(portfolio + '#archives', 'Archives'), jump(portfolio + '#projects', 'Projects'), here);
    top.append(brand, links);

    const heading = element('div', '', 'library-heading');
    const subject = element('div', '');
    subject.append(element('h1', 'AI Intelligence Tracker'));
    if (!reading) {
      subject.append(element('p', 'A research index of AI developments, security incidents and legislation.'));
      heading.append(subject, engraving());
    } else heading.append(subject);
    // Retain the dashboard's changing section name and date.
    const info = element('div', '', 'library-section');
    const caption = element('div', '');
    caption.append(title, date);
    info.append(caption, archiveLink);
    if (reading) heading.append(info);
    header.replaceChildren(top, heading, menu, warning);
    if (!reading) header.append(info);
  }
  document.addEventListener('DOMContentLoaded', masthead);

  function readingRoom(issue) {
    const picks = issue.items.slice(0, spotlightLimit);
    const book = element('div', '', 'volume');
    const contents = element('section', '', 'cloth');
    contents.setAttribute('aria-label', issue.priority ? 'Priority links' : issue.latest ? 'Latest by section' : 'Contents');
    const label = element('div', '', 'binding');
    const heading = element('h2', issue.priority ? 'Priority' : issue.latest ? 'Latest' : 'Contents');
    const size = issue.items.length;
    const range = size > picks.length ? '1–' + picks.length + ' of ' : '';
    const current = !historicalSite && issue === snapshot.editions[0] && !archiveView();
    const caption = historicalSite ? ' historical selections from the Research Index' : frozen ? ' provisional selections from the Research Index' : current ? (size === 1 ? ' article' : ' articles') + ' curated from the Research Index'
      : size === 1 ? ' selection' : ' selections';
    heading.append(element('small', issue.priority ? 'Ranked automatically' : issue.latest ? 'Newest link in each section' : range + size + caption));
    label.append(seal(), heading);
    contents.append(label);
    const leaf = element('div', '', 'leaf');
    const feature = element('article', '');
    feature.id = 'citation';
    feature.setAttribute('aria-live', 'polite');
    feature.setAttribute('aria-atomic', 'true');
    const page = element('span', '');
    let selected = selections.get(issue) || 0;
    const buttons = picks.map((item, i) => {
      const info = indexLabel(issue, item);
      const button = action('', () => {
        select(i);
        if (matchMedia('(max-width: 760px)').matches) {
          feature.querySelector('h2 button').focus({preventScroll: true});
          leaf.scrollIntoView({block: 'nearest'});
        }
      });
      button.setAttribute('aria-controls', feature.id);
      button.title = item.title;
      const caption = element('span', '');
      caption.append(element('small', info.desk), info.short);
      if (!historicalSite && snapshot.corrections.has(item)) caption.append(element('small', 'Correction'));
      button.append(element('i', number(i)), caption);
      contents.append(button);
      return button;
    });

    function select(i) {
      selected = (i + picks.length) % picks.length;
      selections.set(issue, selected);
      buttons.forEach((btn, n) => btn.setAttribute('aria-pressed', String(n === selected)));
      const item = picks[selected];
      const open = event => historicalSite
        ? indexView.openDesk(issue.items, selected, event.currentTarget)
        : openReader(item, issue.items);
      const subject = element('div', '', 'running-head');
      const desk = indexLabel(issue, item).desk;
      subject.append(element('i', number(selected)), current && indexView && snapshot.current.includes(item)
        ? indexView.recordLink(item, desk) : desk);
      const headline = element('h2', '');
      headline.append(action(item.title, open));
      if (historicalSite) {
        publicArchive.leaf(feature, subject, headline, item, open);
      } else {
        const citation = element('div', '', 'reference');
        citation.append(publisher(item.sources[0]), ' · ', timeLabel(item.published_at, dateFormat));
        const actions = element('div', '', 'entry-actions');
        actions.append(action('View record →', open), publisher(item.sources[0], 'Read original article'));
        feature.replaceChildren(subject, headline, citation, evidenceNote(item));
        const correction = correctionFor(item);
        if (correction) feature.append(correction);
        feature.append(actions);
      }
      page.textContent = (selected + 1) + ' of ' + picks.length;
    }

    select(selected);
    leaf.append(feature);
    if (picks.length > 1) {
      const pager = element('div', '', 'leaf-nav');
      pager.append(action('← Previous', () => select(selected - 1)), page, action('Next →', () => select(selected + 1)));
      leaf.append(pager);
    }
    book.append(leaf, contents);
    return {view: book, limit: spotlightLimit, showEvidence: true};
  }

  function bibliography(issue) {
    const entries = element('section', '', 'bibliography');
    const size = issue.items.length;
    const head = element('div', '', 'index-tools');
    const heading = element('h2', size + (size === 1 ? ' selection' : ' selections'));
    const expand = action('Show all sources +', () => {
      const open = rows.some(row => !row.open);
      rows.forEach(row => { row.open = open; });
      sync();
    });
    function sync() {
      expand.textContent = rows.every(row => row.open) ? 'Hide all sources −' : 'Show all sources +';
    }
    head.append(heading, expand);
    entries.append(head);
    const rows = issue.items.map((item, i) => {
      const entry = element('article', '', 'citation-row');
      const cover = element('div', '', 'cover ' + item.topic);
      cover.append(seal(item.topic));
      const body = element('div', '');
      const subject = element('div', '', 'subject');
      subject.append(element('i', number(i)), topics[item.topic]);
      const headline = element('h3', '');
      headline.append(action(item.title, () => openReader(item, issue.items)));
      const by = element('div', '', 'reference');
      by.append(publisher(item.sources[0]), ' · ', timeLabel(item.published_at, dateFormat));
      body.append(subject, headline, by, evidenceNote(item));
      const change = correctionFor(item);
      if (change) body.append(change);
      const sources = element('details', '');
      const count = item.sources.length;
      const summary = element('summary', count + (count === 1 ? ' source' : ' sources'));
      summary.setAttribute('aria-label', summary.textContent + ' for entry ' + number(i));
      sources.append(summary);
      const list = element('ul', '');
      for (const source of item.sources) {
        const row = element('li', '');
        row.append(publisher(source), ' · ' + source.role + ' · ',
          source.date ? timeLabel(source.date, dateFormat) : 'Date unavailable');
        list.append(row);
      }
      sources.append(list, publisher(item.sources[0], 'Read original article'));
      sources.addEventListener('toggle', sync);
      entry.append(cover, body, sources);
      entries.append(entry);
      return sources;
    });
    return {view: entries, limit: size};
  }

  return reading ? readingRoom : bibliography;
})();

'use strict';

// Explicit historical release. This is never a fallback for a failed feed.
const previewSubjects = {
  sections: {news: 'Research & news', models: 'New capabilities', legislation: 'Federal Legislation', security: 'Security'},
  subjectLabels: []
};
const publicArchive = (() => {
  const picks = ['NEW-003', 'MOD-006', 'SEC-006', 'LEG-005'].map(id => archive.find(row => row.id === id));
  const issue = {items: picks};
  function policyLink() {
    return action('the EU AI Act', event => researchIndex.openDesk(picks, 3, event.currentTarget), 'policy-link');
  }
  function leaf(feature, subject, headline, item, open) {
    const reference = element('div', '', 'reference');
    reference.append(citation(item), ' · ', timeLabel(item.date, dateFormat));
    const actions = element('div', '', 'entry-actions');
    const source = citation(item);
    source.textContent = 'Read original source ↗';
    source.setAttribute('aria-label', 'Read original source · ' + item.source + ' (opens in a new tab)');
    actions.append(action('View record →', open), source);
    feature.replaceChildren(subject, headline, reference,
      element('div', item.automated ? 'Publisher headline · Automatically indexed' : 'Historical record · Editorial title', 'evidence-note'), actions);
  }
  const preference = 'ai-tracker.overview';
  let preferLatest = false;
  try { preferLatest = sessionStorage.getItem(preference) === 'latest'; }
  catch { /* Keep the choice in memory when storage is restricted. */ }
  let latest, priority = null;

  function syncBook() {
    priority = null;
    // Index rows arrive in descending feed-date order.
    const seen = new Set();
    const items = indexedLinks.filter(row => {
      if (seen.has(row.category)) return false;
      seen.add(row.category);
      return true;
    });
    latest = {items, latest:true};
  }

  // The loader supplies references into this packet, never independent stories.
  function setPriority(rows) {
    if (rows === null && !priority) return;
    if (priority && rows && rows.length === priority.items.length &&
        rows.every((row, i) => row === priority.items[i])) return;
    // Let readers finish studying valid links without labeling an old list current.
    const earlier = document.querySelector('#record .priority-desk');
    if (earlier) {
      earlier.textContent = 'Earlier selection';
      earlier.className = '';
    }
    const keepLatest = preferLatest && priority && rows !== null;
    priority = rows === null ? null : {items:rows.slice(), priority:true};
    if (keepLatest) return;
    const host = document.querySelector('#edition .overview-links');
    if (host && !panels[0].hidden && !archiveView()) showLinks(host);
  }

  function showLinks(host, switching = false) {
    const book = priority && !preferLatest ? priority : latest;
    const focusInside = Array.from(host.querySelectorAll('button')).includes(document.activeElement);
    host.replaceChildren();
    let active;
    if (priority) {
      const modes = element('div', '', 'overview-modes');
      modes.setAttribute('role', 'group');
      modes.setAttribute('aria-label', 'Overview order');
      for (const [label, useLatest] of [['Priority links', false], ['Latest by section', true]]) {
        const button = action(label, () => {
          if (preferLatest === useLatest) return;
          preferLatest = useLatest;
          try { sessionStorage.setItem(preference, useLatest ? 'latest' : 'priority'); }
          catch { /* The in-memory choice still applies to future packets. */ }
          showLinks(host, true);
        });
        button.setAttribute('aria-pressed', String(preferLatest === useLatest));
        if (preferLatest === useLatest) active = button;
        modes.append(button);
      }
      host.append(modes);
    }
    if (book.items.length) {
      host.append(academicEdition(book).view);
    } else {
      const quiet = element('div', '', 'overview-quiet');
      quiet.setAttribute('role', 'status');
      quiet.append(element('h2', 'No priority links in this update'),
        element('p', 'Choose Latest by section above or '), jump('#all', 'browse all records →'));
      host.append(quiet);
    }
    if (switching || focusInside) (active || host.querySelector('button')).focus({preventScroll:true});
  }

  function render() {
    const host = document.getElementById('edition');
    const issues = document.getElementById('issues');
    const past = archiveView();
    document.getElementById('issue-date').textContent = past ? '2014–2025'
      : indexState === 'ready' ? dateFormat.format(lastCheck) : '';
    document.getElementById('range').textContent = indexCount();
    if (past) {
      host.replaceChildren();
      issues.replaceChildren(jump('#overview', '← Back to The Overview'), academicEdition(issue).view);
      return;
    }
    issues.replaceChildren();
    if (panels[0].hidden) { host.replaceChildren(); return; }
    const previous = host.querySelector('input');
    const search = element('form', '', 'archive-search');
    search.setAttribute('role', 'search');
    const title = element('div', '');
    title.append(element('h2', 'Research Index'), element('p', indexCount()));
    const input = element('input', '');
    input.type = 'search';
    input.placeholder = 'Search titles, sources and dates';
    input.setAttribute('aria-label', 'Search the Research Index');
    input.autocomplete = 'off';
    if (previous) input.value = previous.value;
    search.append(title, input, element('button', 'Search →'));
    search.addEventListener('submit', event => {
      event.preventDefault();
      selectTab(document.getElementById('tab-all'));
      document.querySelector('#all .tools button').click();
      const field = document.querySelector('#all .tools input');
      field.value = input.value;
      field.dispatchEvent(new Event('input', {bubbles:true}));
      field.focus();
    });
    const keepFocus = previous && previous === document.activeElement;
    host.replaceChildren(search);
    if (keepFocus) input.focus({preventScroll:true});
    if (indexedLinks.length) {
      const links = element('div', '', 'overview-links');
      host.append(links);
      showLinks(links);
    } else {
      const empty = element('div', '', 'empty');
      const waiting = indexState === 'checking';
      empty.append(element('h2', waiting ? 'Checking recent headlines…' :
        indexState === 'ready' ? 'No recent links in this update' : 'Recent links are unavailable'));
      if (!waiting) {
        empty.append(jump('#all', 'Search the archive →'));
        if (indexState === 'unavailable') empty.append(action('Try again', refreshLinks, 'retry-index'));
      }
      host.append(empty);
    }
  }
  return {picks, policyLink, leaf, render, syncBook, setPriority,
    overviewTitle: rows => priority && rows === priority.items ? 'Priority links' :
      latest && rows === latest.items ? 'Latest by section' : ''};
})();

'use strict';

// Local Reading Room comparison. Subject assignments never rewrite feed topics,
// change edition order, or make older revisions look like current selections.
const researchIndex = (() => {
  const {sections, subjectLabels} = previewSubjects;
  const list = document.querySelector('[role=tablist]');
  const all = document.getElementById('tab-all');
  for (const [id, label] of Object.entries(sections)) {
    const tab = document.getElementById('tab-' + id);
    tab.textContent = label;
    list.insertBefore(tab, all);
    document.querySelector('#' + id + ' h2').textContent = label;
  }
  list.classList.add('subjects');
  const historical = {
    news: ['NEW-001','NEW-002','NEW-003','NEW-004','NEW-005','MOD-001','MOD-002','MOD-003','MOD-005','MOD-009'],
    models: ['NEW-006','NEW-007','NEW-009','MOD-004','MOD-006','MOD-007','MOD-008','MOD-010'],
    security: ['SEC-001','SEC-002','SEC-005','SEC-006','SEC-008','SEC-009','SEC-010']
  };
  function section(record) {
    if (record.automated) return record.category;
    if (historicalSite && record.category === 'legislation') return undefined;
    if (!record.report) return Object.keys(historical).find(key => historical[key].includes(record.id));
    if (frozen) return record.report.section;
    const {id, revision, title} = record.report;
    const label = subjectLabels.find(r => r.id === id && r.revision === revision && r.title === title);
    return label && label.section;
  }
  const subject = record => record.automated ? record.topic : sections[section(record)];
  const rank = record => {
    const edition = snapshot && snapshot.editions[0];
    return record.report && edition ? edition.items.indexOf(record.report) + 1 : 0;
  };
  const pad = value => String(value).padStart(2, '0');
  const publisherLink = r => r.report ? publisher(r.report.sources[0]) : citation(r);
  const date = r => timeLabel(r.report ? r.report.published_at : r.date, dateFormat);

  function recordLink(item, desk) {
    const id = section({report: item}) || 'all';
    const button = action(desk, () => {
      selectTab(document.getElementById('tab-' + id));
      const panel = document.getElementById(id);
      panel.querySelector('.switcher button').click();
      mounts.get(panel).reveal(item);
    });
    button.setAttribute('aria-label', desk + ' · Find in the Research Index');
    return button;
  }

  function overviewLink(r) {
    const n = rank(r);
    if (!n) return null;
    const button = action('Overview ' + pad(n), () => {
      const issue = snapshot.editions[0];
      if (n <= spotlightLimit) selections.set(issue, n - 1);
      selectTab(document.getElementById('tab-overview'));
      const target = n <= spotlightLimit ? document.querySelector('#citation h2 button')
        : document.querySelectorAll('#edition .continuation h3 button')[n - spotlightLimit - 1];
      target.focus();
    }, 'selection');
    button.setAttribute('aria-label', 'Open selection ' + n + ' in The Overview · ' + r.title);
    return button;
  }

  function openDesk(rows, index, trigger, backLabel) {
    const record = document.getElementById('record');
    const top = element('div', '', 'desk-bar');
    const back = action(publicArchive.overviewTitle(rows) ? 'Back to Overview' : historicalSite && rows === publicArchive.picks ? 'Back to selections' : 'Back to Ledger', () => reader.close(), 'close-desk');
    if (backLabel) back.textContent = backLabel;
    top.append(element('span', 'Study desk'), back);
    const layout = desk(rows, index);
    record.replaceChildren(top, layout);
    const pager = reader.querySelector('.pager');
    pager.hidden = true;
    pager.replaceChildren();
    // Also establish a return target for pointer clicks in Safari.
    trigger?.focus({preventScroll: true});
    if (trigger) deskAddress(rows[index], trigger);
    reader.showModal();
    reader.scrollTop = 0;
    record.querySelector('#headline').focus({preventScroll: true});
    centerSelection(layout.querySelector('.drawer'));
    reader.addEventListener('close', () => {
      if (!reader.open && record.contains(layout)) record.replaceChildren();
    }, {once: true});
    return layout;
  }

  function centerSelection(drawer) {
    const button = drawer.querySelector('[aria-pressed=true]');
    drawer.scrollTop = button.offsetTop - (drawer.clientHeight - button.offsetHeight) / 2;
  }

  function title(r) {
    const node = element('h3', '');
    node.tabIndex = -1;
    if (r.report) node.append(action(r.title, () => openReader(r.report)));
    else node.textContent = r.title;
    return node;
  }

  function ledger(rows) {
    const table = element('table', '', 'ledger');
    table.setAttribute('aria-label', 'Research register');
    const head = table.createTHead().insertRow();
    const current = !!rows[0].report;
    for (const label of ['Ref.', 'Title and source', current ? 'Published' : 'Date',
      current ? (frozen ? 'Status' : 'Evidence') : 'Record type', current ? 'Curated' : 'Subject']) {
      const col = element('th', label);
      col.scope = 'col';
      head.append(col);
    }
    const body = table.createTBody();
    rows.forEach((r, index) => {
      const row = body.insertRow();
      const ref = element('th', r.report ? r.report.id : r.id);
      ref.scope = 'row';
      if (current && !frozen) ref.append(element('small', 'Rev. ' + r.report.revision));
      row.append(ref);
      const citationCell = row.insertCell();
      const heading = element('h3', '');
      heading.tabIndex = -1;
      const trigger = action(r.title, event => openDesk(rows, index, event.currentTarget));
      trigger.record = r;
      trigger.setAttribute('aria-haspopup', 'dialog');
      heading.append(trigger);
      citationCell.append(heading, publisherLink(r));
      if (!current && !r.automated) {
        const note = element('details', '');
        note.append(element('summary', 'Abstract'), element('p', r.summary));
        citationCell.append(note);
      }
      row.insertCell().append(date(r));
      const evidence = row.insertCell();
      if (current) evidence.append(evidenceNote(r.report));
      else evidence.textContent = r.type;
      const pick = row.insertCell();
      if (current) pick.append(overviewLink(r) || element('span', '—'));
      else pick.textContent = subject(r) || 'Other';
    });
    return table;
  }

  function annotations(report, inspect) {
    const notes = element('div', '', 'desk-notes');
    const sources = element('details', '');
    sources.append(element('summary', 'Sources (' + report.sources.length + ')'), sourceList(report, false));
    notes.append(sources);
    const context = element('details', '');
    appendContext(context, report, inspect);
    if (context.children.length) {
      const caption = context.querySelector('.timeline') ? 'Event timeline and reporting' : 'Additional reporting';
      context.prepend(element('summary', caption));
      notes.append(context);
    }
    return notes;
  }

  function desk(rows, initial) {
    const inReader = initial !== undefined;
    const layout = element('div', '', 'study-desk');
    layout.deskRows = rows;
    layout.selectRecord = i => {
      if (!Number.isInteger(i) || i < 0 || i >= rows.length) return;
      select(i);
      centerSelection(drawer);
    };
    const drawer = element('div', '', 'drawer');
    drawer.setAttribute('role', 'group');
    drawer.setAttribute('aria-label', 'Choose a reference');
    const paper = element('article', '', 'note-card');
    const content = element('div', '', 'note-content');
    content.setAttribute('aria-live', 'polite');
    content.setAttribute('aria-atomic', 'true');
    const page = element('span', '');
    const share = element('div', '', 'record-share');
    let active = 0;
    const buttons = rows.map((r, i) => {
      const button = action('', () => {
        select(i);
        if (matchMedia('(max-width: 760px)').matches) {
          content.querySelector('h2, h3').focus();
          if (inReader) reader.scrollTop = 0;
        }
      });
      button.append(element('i', pad(i + 1)), element('span', r.title));
      if (rank(r)) button.append(element('small', 'Overview ' + pad(rank(r))));
      drawer.append(button);
      return button;
    });
    function select(i) {
      active = (i + rows.length) % rows.length;
      layout.missingKey = null;
      buttons.forEach((b, j) => b.setAttribute('aria-pressed', String(j === active)));
      display(rows[active]);
    }
    function shareRecord(r) {
      share.replaceChildren();
      if (r.report || typeof recordHref !== 'function') return;
      const hint = element('span', r.automated
        ? 'Works while this record is in the index.' : 'Link to this historical record.');
      const status = element('span', '', 'copy-status');
      status.setAttribute('role', 'status');
      const button = action('Copy link', async () => {
        if (!current() || button.getAttribute('aria-busy') === 'true') return;
        const url = typeof recordHref === 'function' && recordHref(r);
        const unavailable = 'This record link is unavailable.';
        share.querySelector('input')?.remove();
        if (!url) {
          status.textContent = unavailable;
          return;
        }
        const focus = document.activeElement;
        button.setAttribute('aria-busy', 'true');
        status.textContent = 'Copying…';
        let copied = false;
        try {
          await navigator.clipboard.writeText(url);
          copied = true;
        } catch {
          // Clipboard access can be absent or denied. Offer manual selection below.
        }
        button.removeAttribute('aria-busy');
        if (!current()) return;
        if (typeof recordHref !== 'function' || recordHref(r) !== url) {
          status.textContent = unavailable;
        } else if (copied) {
          status.textContent = 'Link copied.';
        } else {
          status.textContent = 'Copy the link below manually.';
          const field = element('input', '', 'record-link');
          field.type = 'text';
          field.readOnly = true;
          field.value = url;
          field.setAttribute('aria-label', 'Link to this record');
          field.addEventListener('focus', () => field.select());
          share.append(field);
          if (document.activeElement === focus) {
            field.focus();
            field.select();
          }
        }
      }, 'copy-record');
      button.setAttribute('aria-description', hint.textContent);
      // Selection, refresh or dismissal may occur during a clipboard prompt.
      function current() {
        return share.querySelector('button') === button && button.isConnected !== false &&
          (!inReader || reader.open);
      }
      share.append(button, hint, status);
    }
    function display(r, linked = false) {
      layout.currentRecord = r;
      if (inReader && reader.open && layout.isConnected) deskAddress(r, false);
      shareRecord(r);
      const label = element('div', '', 'call-number');
      label.append(element('span', subject(r) || r.type),
        element('span', r.report ? r.report.id + (frozen ? '' : ' · Rev. ' + r.report.revision) : r.id));
      const facts = element('dl', '');
      const add = (term, value) => {
        const info = element('dd', '');
        info.append(value);
        facts.append(element('dt', term), info);
      };
      add('Source', publisherLink(r));
      add(r.automated ? 'Feed date' : r.report ? 'Published' : 'Date', inReader && r.report ? timeLabel(r.report.published_at) : date(r));
      if (r.report) {
        add(frozen ? 'Status' : 'Evidence', evidenceNote(r.report));
        if (r.report.event_date) add('Event date', timeLabel(r.report.event_date, dateFormat));
      } else add('Record type', r.type);
      const actions = element('div', '', 'note-actions');
      if (r.report) {
        actions.append(inReader ? publisher(r.report.sources[0], 'Read original article', 'original')
          : action('Inspect record →', () => openReader(r.report)));
        if (rank(r)) actions.append(overviewLink(r));
      } else if (r.automated) {
        const direct = citation(r);
        direct.textContent = 'Read at ' + r.source + ' ↗';
        actions.append(direct,element('p','Automatically indexed publisher headline. The feed date may differ from the event date.'));
      } else actions.append(element('p', r.summary));
      if (inReader) {
        const headline = element('h2', r.title);
        headline.id = 'headline';
        headline.tabIndex = -1;
        content.replaceChildren(label, headline, facts, actions);
        // Follow verified event links within the card. Keep the surrounding
        // drawer and page number anchored to the original filtered selection.
        if (linked) content.prepend(action('← Return to selected record', () => {
          select(active);
          content.querySelector('h2').focus({preventScroll: true});
        }, 'desk-return'));
        if (r.report) {
          const correction = correctionFor(r.report);
          if (correction) content.append(correction);
          content.append(annotations(r.report, report => {
            display({report, title: report.title, type: topics[report.topic]}, true);
            content.querySelector('h2').focus({preventScroll: true});
          }));
        }
        reader.scrollTop = 0;
      } else content.replaceChildren(label, title(r), facts, actions);
      page.textContent = (active + 1) + ' of ' + rows.length;
    }
    const nav = element('div', '', 'desk-nav');
    layout.unavailable = token => {
      layout.currentRecord = null;
      layout.missingKey = token;
      buttons.forEach(b => b.setAttribute('aria-pressed','false'));
      share.replaceChildren();
      page.textContent = '';
      content.replaceChildren(element('p', 'This record is unavailable. Choose another reference.'));
    };
    function move(step) {
      select(layout.missingKey ? (step > 0 ? 0 : rows.length - 1) : active + step);
      centerSelection(drawer);
    }
    if (rows.length > 1) nav.append(action('← Previous', () => move(-1)), page, action('Next →', () => move(1)));
    paper.append(content, share, nav);
    if (inReader) {
      const aside = element('div', '', 'desk-index');
      const header = element('h3', publicArchive.overviewTitle(rows) || (historicalSite && rows === publicArchive.picks ? 'In this selection' : 'In this ledger'));
      if (header.textContent === 'Priority links') header.className = 'priority-desk';
      header.append(element('span', rows.length + (rows.length === 1 ? ' record' : ' records')));
      aside.append(header, drawer);
      layout.append(paper, aside);
    } else layout.append(paper, drawer);
    select(initial || 0);
    return layout;
  }

  const mounts = new Map();
  const view = () => new URLSearchParams(location.search).get('view') === 'desk' ? 'desk' : 'ledger';
  function choose(key) {
    const url = new URL(location.href);
    url.searchParams.set('view', key);
    history.replaceState(history.state, '', url);
    mounts.forEach(mount => mount.refresh());
  }
  window.addEventListener('popstate', () => mounts.forEach(mount => mount.refresh()));

  function mount(panel, entries, current, count, render) {
    panel.classList.add('research');
    const host = panel.querySelector('.catalog');
    const heading = panel.querySelector('h2');
    const intro = panel.querySelector('.intro');
    const n = entries.filter(rank).length;
    const chooseView = element('div', '', 'view-choice');
    chooseView.setAttribute('role', 'group');
    chooseView.setAttribute('aria-label', 'Index layout');
    const register = action('Ledger', () => choose('ledger'));
    const study = action('Study desk', () => choose('desk'));
    chooseView.append(register, study);
    const old = panel.querySelector('.view-choice');
    if (old) old.remove();
    const hint = element('span', 'Select a title to open the Study desk', 'desk-hint');
    const oldHint = panel.querySelector('.desk-hint');
    if (oldHint) oldHint.remove();
    heading.after(chooseView, hint);
    const tools = host.querySelector('.tools');
    const search = tools.querySelector('input');
    search.placeholder = 'Search titles, sources and dates';
    search.setAttribute('aria-label', search.placeholder);
    const bar = element('div', '', 'result-line');
    count.before(bar);
    bar.append(count);
    const only = element('input', '');
    only.type = 'checkbox';
    if (current) {
      intro.replaceChildren(jump('#overview', 'The Overview'),
        ' features ' + n + ' of ' + entries.length.toLocaleString('en-US') + (entries.length === 1 ? ' record' : ' records') +
        (panel.id === 'all' ? ' in the Research Index.' : ' in this subject.'));
      if (panel.id === 'legislation') intro.prepend('National legislation worldwide. ');
      if (frozen) intro.append(' Suggested subjects. Records may share a URL.');
      const filter = element('label', '');
      only.disabled = n === 0;
      filter.append(only, 'Overview selections (' + n + ')');
      only.addEventListener('change', () => render());
      bar.append(filter);
    } else {
      intro.textContent = panel.id === 'all' ? 'Historical records are separate from current reporting.'
        : 'Historical records in this subject. Dates reflect the original record.';
      if (historicalSite) intro.textContent = 'Historical records · 2014–2025. Titles and abstracts are editorial descriptions.';
      if (panel.id === 'legislation') intro.textContent = 'National bills and laws worldwide. Find state and regional measures in All records.';
    }
    if (historicalSite && indexedLinks.length) {
      intro.textContent = panel.id === 'legislation' ? 'Bill versions from GovInfo. A listing does not establish enactment.' : 'Publisher headlines from the past 14 days and historical records. Dates on links come from the source feed.';
    }
    host.hidden = false;
    if (historicalSite && panel.id === 'legislation' && !entries.length) {
      intro.replaceChildren('This collection has no national bills or laws yet. For regional policy, see ',
        publicArchive.policyLink(), ' or browse ', jump('#all', 'all records'), '.');
      host.hidden = true;
    }
    let mode;
    function sync() {
      mode = view();
      chooseView.hidden = mode === 'ledger';
      hint.hidden = mode !== 'ledger' || !entries.length;
      register.setAttribute('aria-pressed', String(mode === 'ledger'));
      study.setAttribute('aria-pressed', String(mode === 'desk'));
    }
    sync();
    // A title alone cannot distinguish reprints. Keep the exact edition
    // record selected until the reader edits the search or resets it.
    let pinned;
    search.addEventListener('input', () => { pinned = null; });
    tools.querySelector('button').addEventListener('click', () => {
      only.checked = false;
      pinned = null;
    }, true);
    mounts.set(panel, {
      refresh() {
        if (mode !== view()) { sync(); render(true); }
      },
      reveal(item) {
        pinned = item;
        search.value = item.title;
        render();
        search.focus();
      }
    });
    return {
      include: r => (!pinned || r.report === pinned) && (!only.checked || rank(r)),
      show(list, rows, total) {
        if (rows.length) return list.replaceChildren(mode === 'desk' ? desk(rows) : ledger(rows));
        const empty = element('p', total ? 'No matches. Change your search or reset the filters.'
          : 'No ' + (current ? 'current' : 'historical') + ' records in this subject. ');
        if (!total && panel.id !== 'all') {
          const link = jump('#all', 'Browse all records →');
          link.addEventListener('click', () => {
            const toggle = document.querySelector(current ? '#all .switcher button' : '#all .historical');
            if (toggle) toggle.click();
          });
          empty.append(link);
        }
        list.replaceChildren(empty);
      },
      focus(i) {
        const target = mode === 'desk' ? host.querySelectorAll('.drawer button')[i] : host.querySelectorAll('h3')[i];
        if (mode === 'desk') target.click();
        target.focus();
      }
    };
  }
  return {section, subject, recordLink, mount, openDesk};
})();

'use strict';

const tabList = document.querySelector('[role="tablist"]');
const tabs = Array.from(tabList.querySelectorAll('[role="tab"]'));
const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
const nameplate = document.getElementById('nameplate');
const reader = document.querySelector('dialog');
// Call prepare with the current validated reader objects after each replacement.
// Tokens identify links, not the feed position or a particular headline revision.
function createRecordKeys() {
  let active = new WeakMap();
  const archiveId = /^(?:NEW|MOD|SEC|LEG)-[0-9]{3}$/;
  const valid = token => typeof token === 'string' &&
    (/^r-[0-9a-f]{64}$/.test(token) || (token.startsWith('a-') && archiveId.test(token.slice(2))));
  const historical = row => row && !row.automated && typeof row.id === 'string' && archiveId.test(row.id)
    ? 'a-' + row.id : null;
  // The validated publisher label cannot contain a newline. Preserve path case.
  // A publisher can reuse a URL for a new entry. Bind the full feed timestamp.
  const identity = row => row.source + '\n' + row.source_url.replace(/\/$/, '') + '\n' + row.feedTime;

  function register(map, entries) {
    const seen = new Set(), ambiguous = new Set();
    for (const {token} of entries) {
      if (seen.has(token)) ambiguous.add(token);
      seen.add(token);
    }
    for (const entry of entries) map.set(entry.row, ambiguous.has(entry.token) ? null : entry);
  }

  async function prepare(rows) {
    // Invalidate withdrawn references immediately. A slower previous digest can
    // only finish populating its own discarded map.
    const map = active = new WeakMap();
    const history = [], links = [];
    for (const row of rows) {
      const token = historical(row);
      if (token) history.push({row, token});
      else if (row?.automated === true) links.push(row);
    }
    register(map, history);
    if (!links.length) return;
    try {
      const subtle = globalThis.crypto?.subtle;
      if (!subtle?.digest || typeof TextEncoder !== 'function') return;
      const encoder = new TextEncoder();
      const entries = await Promise.all(links.map(async row => {
        const input = identity(row);
        const bytes = new Uint8Array(await subtle.digest('SHA-256', encoder.encode(input)));
        if (bytes.length !== 32) throw Error();
        const token = 'r-' + Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
        return {row, input, token};
      }));
      register(map, entries);
    } catch {
      // An incomplete batch cannot establish uniqueness. Search remains available.
    }
  }

  function key(row) {
    const entry = active.get(row);
    if (entry === undefined) return historical(row);
    if (!entry) return null;
    if (entry.input === undefined) return historical(row) === entry.token ? entry.token : null;
    return row.automated === true && typeof row.source_url === 'string' &&
      identity(row) === entry.input ? entry.token : null;
  }

  function resolve(rows, token) {
    if (!valid(token)) return null;
    const live = token.startsWith('r-');
    let match = null;
    for (const row of rows) {
      const current = key(row);
      if (live && row?.automated === true && !current && active.get(row) !== null) return null;
      if (current !== token) continue;
      if (match) return null;
      match = row;
    }
    return match;
  }

  return {prepare, key, resolve, valid};
}
let recordKeys = createRecordKeys();

// Share only a validated record key. Filters and reading position stay in the tab.
const recordRoute = () => /^#record(?:\/|$)/.test(location.hash);
const recordNotice = document.getElementById('record-notice') || document.getElementById('warnings');
let openedHash = '', returningTo = null, returnPoint;
function recordHref(row) {
  if (row.automated && (indexState !== 'ready' || Date.now() - lastCheck >= staleAfter)) return '';
  const token = recordKeys.key(row);
  if (!token || recordKeys.resolve(row.automated ? indexedLinks : records, token) !== row) return '';
  return 'https://christophertempleton.com/ai-intelligence-tracker/#record/' + token;
}

function notice(message) {
  recordNotice.hidden = !message;
  recordNotice.replaceChildren();
  if (message) {
    recordNotice.append(element('p', message), jump('#all', 'Browse all records →'));
    if (indexState === 'unavailable') recordNotice.append(action('Try again', refreshLinks));
  }
}

function deskAddress(row, trigger) {
  if (typeof history === 'undefined' || !historicalSite) return;
  const url = recordHref(row);
  if (!url) {
    if (recordRoute()) {
      openedHash = '';
      history.replaceState(null, '', returningTo || '#overview');
      returningTo = null;
    }
    return;
  }
  const hash = url.slice(url.indexOf('#'));
  try {
    if (trigger || !recordRoute()) {
      returningTo = location.hash;
      returnPoint = {token:recordKeys.key(row), top:trigger?.getBoundingClientRect?.().top,
        y:window.scrollY, ledger:!!trigger?.record};
      history.pushState({deskFrom: returningTo}, '', hash);
    } else if (recordRoute() && hash !== location.hash) {
      history.replaceState(history.state, '', hash);
    }
    openedHash = hash;
  } catch { returningTo = null; } // The copy control still works with restricted history.
}

function restoreReadingPosition() {
  const point = returnPoint, hash = location.hash;
  returnPoint = null;
  if (!point || typeof requestAnimationFrame !== 'function') return;
  // Browsers may scroll to the tab fragment after dispatching popstate.
  requestAnimationFrame(() => {
    if (reader.open || location.hash !== hash) return;
    const panel = panels.find(item => !item.hidden);
    const target = point.ledger
      ? [...(panel?.querySelectorAll('.ledger h3 button') || [])]
        .find(b => recordKeys.key(b.record) === point.token)
      : (archiveView() ? archives : panel)?.querySelector('#citation h2 button');
    if (target && Number.isFinite(point.top)) {
      target.focus({preventScroll:true});
      window.scrollBy(0, target.getBoundingClientRect().top - point.top);
    } else {
      panel?.focus({preventScroll:true});
      window.scrollTo(0, point.y);
    }
  });
}

function showLinkedRecord() {
  if (!recordRoute() || !historicalSite) return;
  const token = location.hash.slice('#record/'.length);
  const recent = token.startsWith('r-');
  const valid = recordKeys.valid(token);
  if (valid && recent && indexState === 'checking') return notice('Looking up this record…');
  const row = valid && recordKeys.resolve(recent ? indexedLinks : records, token);
  if (!row || !recordHref(row)) {
    openedHash = '';
    if (reader.open) reader.close();
    const waiting = valid && recent && indexState === 'unavailable';
    notice(!valid ? 'This record link is invalid.' : waiting ?
      'Recent links are unavailable. Try this record again after the next update.' :
      'This record is unavailable. It may have expired or been withdrawn.');
    recordNotice.focus({preventScroll:true});
    recordNotice.scrollIntoView?.({block:'nearest'});
    return;
  }
  notice('');
  if (reader.open && reader.querySelector('.study-desk')?.currentRecord === row) return;
  if (reader.open) reader.close();
  openedHash = location.hash;
  const layout = indexView.openDesk([row], 0, null);
  if (layout) {
    const header = layout.querySelector('.desk-index h3');
    if (header) header.textContent = 'Shared record';
    const back = reader.querySelector('.close-desk');
    if (back) back.textContent = 'All records';
  }
}

reader.addEventListener('close', () => {
  if (reader.open || !openedHash || location.hash !== openedHash) return;
  openedHash = '';
  if (returningTo !== null) {
    history.back();
  } else {
    history.replaceState(null, '', '#all');
    showPanel();
    document.getElementById('tab-all').focus({preventScroll:true});
  }
});


const archives = document.getElementById('archives');
const details = document.getElementById('details');
document.addEventListener('click', event => {
  if (details.open && !details.contains(event.target)) details.open = false;
});
details.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    details.open = false;
    details.querySelector('summary').focus();
  }
});
const localPreview = location.hostname === '127.0.0.1' && document.querySelector('.simulation');
const frozen = location.hostname === '127.0.0.1' && typeof frozenPreview !== 'undefined' ? frozenPreview : null;
const historicalSite = document.body.dataset.collection === 'historical';
const indexView = (historicalSite || localPreview || frozen) && typeof researchIndex !== 'undefined' ? researchIndex : null;
const editionDate = new Intl.DateTimeFormat('en-US', {
  month: 'long', day: 'numeric', year: 'numeric', timeZone: 'America/New_York'
});
const clockFormat = new Intl.DateTimeFormat('en-US', {
  month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit',
  hourCycle: 'h23', timeZoneName: 'short', timeZone: 'UTC'
});
const topics = {security: 'Security', models: 'Models', legislation: 'Legislation',
  news: 'News', ediscovery: 'eDiscovery', leadership: 'Leadership'};
let snapshot, clocks, loadError = false;
const archiveView = () => /^#archives(?:\/|$)/.test(recordRoute() ? returningTo : location.hash);

// The URL is the source of truth for direct links, reloads and browser history.
function showPanel() {
  const linked = recordRoute();
  if (linked && reader.open && openedHash === location.hash) return;
  if (!linked && returningTo === location.hash) {
    returningTo = null;
    openedHash = '';
    if (reader.open) reader.close();
    notice('');
    restoreReadingPosition();
    return;
  }
  returningTo = null;
  openedHash = '';
  notice('');
  const target = linked ? '#all' : location.hash;
  const selected = Math.max(0, tabs.findIndex(tab => tab.hash === target));
  const past = archiveView();
  tabs.forEach((tab, index) => {
    const active = selected === index;
    tab.tabIndex = active ? 0 : -1;
    tab.setAttribute('aria-selected', String(active && !past));
    panels[index].hidden = !active || past;
  });
  archives.hidden = !past;
  if (reader.open) reader.close();
  document.querySelector('.archives').setAttribute('aria-current', past ? 'page' : 'false');
  nameplate.textContent = selected ? 'Research Index' : 'The Overview';
  document.title = (frozen ? 'Private · ' : localPreview ? 'Synthetic · ' : '') +
    (past ? 'The Overview Archives' : selected ? tabs[selected].textContent : nameplate.textContent) + ' · AI Tracker';
  renderEdition();
  window.scrollTo(0, 0);
  if (linked) showLinkedRecord();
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
  if (!tab && link.hash.startsWith('#archives')) {
    event.preventDefault();
    if (location.hash !== link.hash) history.pushState(null, '', link.hash);
    showPanel();
    document.getElementById('archive-title').focus({preventScroll: true});
  }
  if (!tab) return;
  event.preventDefault();
  selectTab(tab);
  if (link.classList.contains('all-reports')) {
    const current = document.querySelector('#all .switcher button');
    if (current) current.click();
    document.querySelector('#all input').focus({preventScroll: true});
  }
  if (link.classList.contains('browse')) document.querySelector('#all input').focus();
});

tabList.addEventListener('keydown', event => {
  const index = tabs.indexOf(event.target);
  if (index < 0 || event.altKey || event.metaKey || event.ctrlKey) return;
  let target;
  switch (event.key) {
    case 'ArrowLeft': target = (index + tabs.length - 1) % tabs.length; break;
    case 'ArrowRight': target = (index + 1) % tabs.length; break;
    case 'Home': target = 0; break;
    case 'End': target = tabs.length - 1; break;
    case ' ': target = index; break;
    default: return;
  }
  event.preventDefault();
  selectTab(tabs[target]);
});

// One browser traversal can emit both events for the same fragment.
let traversed;
window.addEventListener('hashchange', () => {
  if (traversed !== location.href) showPanel();
  traversed = undefined;
});
window.addEventListener('popstate', () => {
  traversed = location.href;
  showPanel();
});

let indexedLinks = [], indexState = 'checking';
let lastCheck = 0, lastIssue = 0, lastBody = '', pending, sequence = 0;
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

function metadata(record, label) {
  const meta = element('div', '', 'eyebrow meta');
  const prefix = record.category === 'security' ? 'Disclosed ' : '';
  const date = element('time', prefix + dateFormat.format(new Date(record.date)));
  date.dateTime = record.date;
  meta.append(element('span', label), date);
  return meta;
}

function citation(record) {
  let url;
  try {
    url = new URL(record.source_url);
  } catch {
    return element('span', record.source + ' · Link withheld', 'source');
  }
  if (url.protocol !== 'https:' || url.username || url.password) {
    return element('span', record.source + ' · Link withheld', 'source');
  }
  const name = record.source + (url.hostname === 'arxiv.org' ? ' · arXiv' : '');
  const link = element('a', name + ' ↗', 'source');
  link.href = url.href;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.setAttribute('aria-label', name + ' — Source for ' + record.title + ' (opens in a new tab)');
  return link;
}

function story(record) {
  const card = element('article', '');
  const headline = element('h3', record.title);
  headline.tabIndex = -1;
  const label = record.topic || record.type;
  card.append(metadata(record, label), headline, element('p', record.summary), citation(record));
  return card;
}

// Match printed dates and ISO dates, including punctuation pasted from a card.
function normalize(text) {
  return text.toLowerCase().replace(/[’‘]/g, "'").replace(/[,·]/g, ' ').replace(/\s+/g, ' ').trim();
}

function recordFilters(host, entries, render, dates) {
  const group = element('div', '', 'record-filters');
  group.setAttribute('role', 'group');
  group.setAttribute('aria-label', 'Publisher and date range');
  function field(name, control) {
    const label = element('label', name);
    label.append(control);
    group.append(label);
    return control;
  }
  const publisher = field('Publisher', element('select', '', 'record-publisher'));
  publisher.add(new Option('All publishers', ''));
  const sources = new Set(entries.map(r => r.source));
  for (const name of [...sources].sort((a,b) => a.localeCompare(b, 'en'))) {
    publisher.add(new Option(name, name));
  }
  // An incomplete native date cannot be reconstructed from its empty value.
  const from = field('From', dates[0] || element('input', '', 'record-from'));
  const through = field('Through', dates[1] || element('input', '', 'record-through'));
  if (!dates[0]) from.type = 'date';
  if (!dates[1]) through.type = 'date';
  group.addEventListener('input', render);
  group.id = 'all-record-filters';
  const toggle = action('Publisher & dates', () => {
    host.dataset.filtersOpen = host.dataset.filtersOpen === 'true' ? 'false' : 'true';
    syncToggle();
  }, 'filter-toggle');
  toggle.setAttribute('aria-controls', group.id);
  function syncToggle() {
    const active = [publisher, from, through].filter(c => c.value || (c.validity && c.validity.badInput)).length;
    toggle.textContent = 'Publisher & dates' + (active ? ' (' + active + ')' : '');
    toggle.setAttribute('aria-expanded', host.dataset.filtersOpen === 'true' ? 'true' : 'false');
  }
  syncToggle();
  host.append(toggle, group);
  return {
    reset() {
      publisher.value = from.value = through.value = '';
      const missing = publisher.querySelector('.missing-publisher');
      if (missing) missing.remove();
    },
    error() {
      syncToggle();
      const reversed = from.value && through.value && from.value > through.value;
      const invalid = [from, through].some(c => c.validity && c.validity.badInput);
      for (const c of [from, through]) {
        c.setAttribute('aria-invalid', reversed || (c.validity && c.validity.badInput) ? 'true' : 'false');
      }
      if (invalid) return 'Enter a complete date.';
      return reversed ? 'Through must be on or after From.' : '';
    },
    include(record) {
      return (!publisher.value || record.source === publisher.value) &&
        (!from.value || record.date >= from.value) &&
        (!through.value || record.date <= through.value);
    }
  };
}

function catalog(panel, entries, reports) {
  const host = panel.querySelector('.catalog');
  const dates = ['.record-from','.record-through'].map(s => host.querySelector(s));
  host.replaceChildren();
  const indexed = entries.map(record => ({
    record,
    text: normalize([record.title, record.summary, record.type, record.source,
      record.category, record.topic, record.date, indexView && indexView.subject(record), dateFormat.format(new Date(record.date))].join(' '))
  }));
  const tools = element('div', '', 'tools');
  const search = element('input', '');
  search.type = 'search';
  search.placeholder = reports ? 'Search reporting' : panel.id === 'all' ? 'Search all records' : 'Search ' + panel.id;
  search.setAttribute('aria-label', search.placeholder);
  const type = element('select', '');
  const byTopic = historicalSite && panel.id === 'all' && !reports && entries.some(r => r.automated);
  type.setAttribute('aria-label', byTopic ? 'Filter by topic or type' : reports ? 'Filter by topic' : 'Filter by type');
  type.add(new Option(byTopic ? 'Topics & types' : reports ? 'All topics' : 'All types', ''));
  function group(label) {
    const section = element('optgroup', '');
    section.label = label;
    type.append(section);
    return section;
  }
  if (byTopic) {
    const topics = group('Recent topics');
    // Keep the selection stable even when the last link in a topic ages out.
    for (const topic of [...subjects.keys()].sort((a,b) => a.localeCompare(b, 'en'))) {
      topics.append(new Option(topic, 'topic:' + topic));
    }
  }
  const types = new Set(entries.map(r => r.type.split(' · ').pop()));
  const choices = byTopic ? group('Record types') : type;
  Array.from(types).sort().forEach(value => choices.append(new Option(value, value)));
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
    const missing = type.querySelector('.missing-type');
    if (missing) missing.remove();
    order.value = 'desc';
    if (filters) filters.reset();
    render();
    search.focus();
  });
  tools.append(search, type, order, reset);
  host.append(tools);
  const filters = historicalSite && panel.id === 'all' && !reports
    ? recordFilters(host, entries, render, dates) : null;
  host.append(count, list);
  const facets = frozen && reports && frozen.filters(tools, entries);

  const view = indexView && indexView.mount(panel, entries, reports, count, render);
  const more = element('button', 'Show more records', 'more');
  more.type = 'button';
  list.after(more);
  const pages = facets && frozen.pagination(more, () => {
    render(true);
    view.focus(0);
  });
  let limit = 30;
  panel.readingLimit = () => limit;
  panel.resumeList = (previous, key) => {
    limit = Math.max(limit, previous || 30);
    render(true, key);
  };
  more.addEventListener('click', () => {
    const start = limit;
    limit += 30;
    render(true);
    if (view) view.focus(start);
    else if (list.children[start]) list.children[start].querySelector('h3').focus();
  });
  function render(extend, anchor) {
    if (extend !== true) limit = 30;
    const query = normalize(search.value);
    const error = filters && filters.error();
    if (error) {
      count.textContent = error;
      list.replaceChildren();
      more.hidden = true;
      return;
    }
    const matches = indexed.filter(({record, text}) =>
      (!filters || filters.include(record)) &&
      (!type.value || (type.value.startsWith('topic:')
        ? record.automated && record.topic === type.value.slice(6)
        : record.type.split(' · ').pop() === type.value)) &&
      (!facets || facets(record)) && (!view || view.include(record)) && text.includes(query)).map(item => item.record);
    if (order.value === 'asc') matches.reverse();
    if (anchor) {
      const at = matches.findIndex(row => recordKeys.key(row) === anchor);
      if (at >= limit) limit = 30 * Math.ceil((at + 1) / 30);
    }
    if (pages) {
      const start = pages.offset(matches.length, extend !== true);
      const rows = matches.slice(start, start + limit);
      const first = (start + 1).toLocaleString('en-US');
      const range = rows.length > 1 ? first + '–' + (start + rows.length).toLocaleString('en-US') : first;
      count.textContent = rows.length ? range + ' of ' +
        matches.length.toLocaleString('en-US') + (matches.length === 1 ? ' record' : ' records') : 'No matching records';
      return view.show(list, rows, entries.length);
    }
    const showing = Math.min(limit, matches.length);
    const filtered = matches.length !== entries.length;
    const noun = matches.length === 1 ? ' record' : ' records';
    count.textContent = filtered && showing === matches.length
      ? showing + ' matching' + noun
      : 'Showing ' + showing + ' of ' + matches.length.toLocaleString('en-US') + (filtered ? ' matching' : '') + noun;
    if (!matches.length && filters && !indexedLinks.length) {
      count.textContent += '. Select Reset to see the historical archive.';
    }
    more.textContent = 'Show ' + Math.min(30, matches.length - showing) + ' more';
    more.hidden = matches.length <= limit;
    if (view) return view.show(list, matches.slice(0, limit), entries.length);
    list.replaceChildren(...matches.slice(0, limit).map(r => reports ? reportCard(r.report) : story(r)));
    if (!matches.length) list.append(element('p', entries.length ? 'No matches. Try a different search or reset the filters.' : 'No current reports in this section.'));
  }
  tools.addEventListener('input', render);
  render();
}

function timeLabel(value, format = clockFormat) {
  const time = element('time', format.format(new Date(value)));
  time.dateTime = value;
  return time;
}

function action(label, handler, className) {
  const button = element('button', label, className);
  button.type = 'button';
  button.addEventListener('click', handler);
  return button;
}

function jump(hash, label) {
  const link = element('a', label);
  link.href = hash;
  return link;
}

function publisher(source, label = source.name, className = 'publisher') {
  if (!source.url) return element('span', label === source.name ? label : 'Source link withheld');
  const link = element('a', label + ' ↗', className);
  link.href = source.url;
  link.rel = 'noopener noreferrer';
  link.target = '_blank';
  return link;
}

function correctionFor(item) {
  const change = snapshot.corrections.get(item);
  if (!change) return null;
  const note = element('div', '', 'correction');
  note.append(element('strong', 'Correction · '), timeLabel(change.published_at),
    element('p', change.notice), action('Read corrected headline →', () => openReader(change.target)));
  return note;
}

function reportCard(item, index, items) {
  const card = element('article', '', 'report');
  const title = element('h3', '');
  title.tabIndex = -1;
  title.append(action(item.title, () => openReader(item, items)));
  const source = element('div', '', 'story-by');
  const prefix = items ? String(index + 1).padStart(2, '0') + ' · ' : '';
  source.append(element('span', prefix + topics[item.topic], 'topic'),
    publisher(item.sources[0]), timeLabel(item.published_at, dateFormat));
  card.append(title, source);
  const correction = correctionFor(item);
  if (correction) card.append(correction);
  return card;
}

// Display labels are separate from article content. Schema 1.1 has no short
// headlines or assigned desks, so use the exact headline outside the mockup.
function indexLabel(issue, item) {
  if (issue.latest || issue.priority) return {desk: previewSubjects.sections[item.category], short: item.title};
  if (historicalSite) return {desk: indexView.subject(item) || item.type, short: item.title};
  if (frozen) return {desk: indexView.subject({report: item}), short: item.short};
  if (localPreview && typeof previewLabels !== 'undefined') {
    const label = previewLabels.find(entry => entry.issue === issue.id &&
      entry.id === item.id && entry.revision === item.revision && entry.title === item.title);
    if (label) return label;
  }
  if (indexView) return {desk: indexView.subject({report: item}) || topics[item.topic], short: item.title};
  const desk = item.topic === 'models' ? 'Discovery' : topics[item.topic];
  return {desk, short: item.title};
}

function evidenceNote(item) {
  const note = element('div', '', 'evidence-note');
  if (frozen) return element('div', item.status, 'evidence-note');
  note.append(element('span', item.certainty === 'confirmed' ? 'Confirmed' : 'Attributed'));
  if (item.incident) note.append(element('span', item.incident.status.replace(/_/g, ' ')));
  if (item.ai_involvement) {
    note.append(element('span', 'AI role · ' + item.ai_involvement.role.replace(/_/g, ' ')));
  }
  return note;
}

const selections = new WeakMap();
const spotlightLimit = 5;

function spotlight(issue) {
  const picks = issue.items.slice(0, spotlightLimit);
  const labels = picks.map(item => indexLabel(issue, item));
  const area = element('div', '', 'focus-area');
  const story = element('div', '', 'focus-story');
  const feature = element('article', '', 'pick focus-pick');
  feature.id = 'featured-story';
  feature.setAttribute('aria-live', 'polite');
  feature.setAttribute('aria-atomic', 'true');
  const index = element('section', '', 'focus-index');
  const heading = element('h2', 'In this edition', 'index-title');
  heading.id = 'index-heading';
  index.setAttribute('aria-labelledby', heading.id);
  index.append(heading);
  const count = element('span', '');
  const flip = element('div', '', 'flip');
  const buttons = [];
  let group;
  let selected = selections.get(issue) || 0;

  function select(position) {
    selected = (position + picks.length) % picks.length;
    selections.set(issue, selected);
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === selected)));
    const item = picks[selected];
    const open = () => openReader(item, issue.items);
    const headline = element('h2', '');
    headline.append(action(item.title, open));
    const byline = element('div', '', 'attribution');
    byline.append(publisher(item.sources[0]), element('span', 'Feed date', 'feed-date'),
      timeLabel(item.published_at, dateFormat));
    feature.replaceChildren(element('span', labels[selected].desk, 'eyebrow kicker'), headline);
    if (item.topic === 'security') feature.append(evidenceNote(item));
    feature.append(byline);
    const correction = correctionFor(item);
    if (correction) feature.append(correction);
    feature.append(action('Open story →', open, 'open-pick'));
    count.textContent = (selected + 1) + ' of ' + picks.length;
  }

  picks.forEach((item, i) => {
    const {desk, short} = labels[i];
    if (!i || desk !== labels[i - 1].desk) {
      group = element('div', '', 'story-group');
      group.append(element('h3', desk));
      index.append(group);
    }
    const button = action('', () => {
      select(i);
      if (window.matchMedia('(max-width: 785px)').matches) {
        story.scrollIntoView({block: 'nearest'});
        feature.querySelector('h2 button').focus({preventScroll: true});
      }
    });
    button.setAttribute('aria-controls', feature.id);
    button.title = item.title;
    const label = element('span', short);
    if (snapshot.corrections.has(item)) label.append(element('small', 'Correction', 'index-correction'));
    button.append(element('span', String(i + 1).padStart(2, '0'), 'num'), label);
    group.append(button);
    buttons.push(button);
  });
  story.append(feature);
  if (picks.length > 1) {
    flip.append(action('← Previous', () => select(selected - 1)), count,
      action('Next →', () => select(selected + 1)));
    story.append(flip);
  }
  select(selected);
  area.append(story, index);
  return area;
}

function issueList() {
  const issues = document.getElementById('issues');
  issues.replaceChildren();
  const list = element('ol', '', 'issue-list');
  if (snapshot) snapshot.editions.forEach((issue, i) => {
    const row = element('li', '');
    const link = jump(i ? '#archives/' + issue.id : '#overview', '');
    link.append(timeLabel(issue.published_at, editionDate),
      element('span', snapshot.corrections.has(issue.items[0]) ? 'Correction' : i ? 'Archived' : frozen ? 'Provisional' : 'Latest', 'eyebrow'),
      element('strong', issue.items.length ? issue.items[0].title : 'No selected developments'));
    row.append(link);
    list.append(row);
  });
  if (!list.children.length) issues.append(element('p', 'No editions available.'));
  issues.append(list, jump('#overview', '← Back to The Overview'));
}

function renderEdition() {
  if (historicalSite) return publicArchive.render();
  const past = archiveView();
  const id = past && location.hash.split('/')[1];
  const host = document.getElementById('edition');
  const issues = document.getElementById('issues');
  const issue = snapshot && (id ? snapshot.editions.find(item => item.id === id) : snapshot.editions[0]);
  host.replaceChildren();
  issues.replaceChildren();
  const info = document.getElementById('selection-count');
  info.textContent = snapshot ? (issue ? issue.items.length + ' selections · ' : '') +
    snapshot.current.length + ' current reports · ' + records.length + ' historical records.' : 'Historical records available separately.';
  if (snapshot && frozen) info.textContent = frozen.description(snapshot);
  const label = document.getElementById('issue-date');
  label.textContent = past && !id ? 'Editions' : issue ? editionDate.format(new Date(issue.published_at)) : 'AI Tracker';
  if (past && !id) return issueList();
  if (past) {
    const nav = element('div', '', 'return');
    nav.append(jump('#archives', '← All editions'), jump('#overview', 'Latest edition →'));
    issues.append(nav);
    if (issue) issues.append(timeLabel(issue.published_at, editionDate));
  }
  const target = past ? issues : host;
  if (!snapshot || !issue || !issue.items.length) {
    const empty = element('div', '', 'empty');
    const title = !snapshot ? (loadError ? 'Reporting unavailable' : 'Loading reports…')
      : id && !issue ? 'This edition is unavailable' : 'No developments selected';
    empty.append(element(past ? 'h3' : 'h2', title));
    if (snapshot || loadError) empty.append(jump('#all', snapshot ? 'Browse reporting →' : 'Explore the historical catalog →'));
    target.append(empty);
    return;
  }
  const layout = (localPreview || frozen) && typeof academicEdition === 'function'
    ? academicEdition(issue) : {view: spotlight(issue), limit: spotlightLimit};
  target.append(layout.view);
  if (frozen) return frozen.directory(target, snapshot);
  if (issue.items.length > layout.limit) {
    const more = element('section', '', 'continuation');
    more.append(element('h2', 'Also in this edition', 'index-title'));
    issue.items.slice(layout.limit).forEach((item, i) => {
      const card = reportCard(item, i + layout.limit, issue.items);
      if (layout.showEvidence) card.querySelector('.story-by').after(evidenceNote(item));
      more.append(card);
    });
    target.append(more);
  }
  const browse = jump('#all', (past ? 'Browse current reporting · ' : 'Browse all ') + snapshot.current.length +
    (snapshot.current.length === 1 ? ' report →' : ' reports →'));
  browse.className = 'all-reports';
  target.append(browse);
}

// Current coverage is separate from the pinned article, particularly in a past edition.
function appendContext(record, item, inspect = openReader) {
  if (frozen) return;
  const {related, milestones} = Feed.context(snapshot.current, item);
  if (!related.length && !milestones.length) return;
  const section = element('section', '', 'context');
  section.append(element('h3', 'Current reporting on this event'));
  if (milestones.length) {
    const list = element('ol', '', 'timeline');
    for (const reports of milestones) {
      const milestone = element('li', '');
      milestone.append(timeLabel(reports[0].development_at));
      for (const report of reports) {
        milestone.append(action(report.title, () => inspect(report)), publisher(report.sources[0]));
      }
      list.append(milestone);
    }
    section.append(element('h4', 'Event timeline', 'eyebrow'), list);
  }
  if (related.length) {
    section.append(element('h4', 'Additional reporting', 'eyebrow'));
    for (const report of related) {
      const entry = element('div', '', 'related');
      entry.append(action(report.title, () => inspect(report)), publisher(report.sources[0]),
        ' · ', timeLabel(report.published_at, dateFormat));
      section.append(entry);
    }
  }
  record.append(section);
}

function sourceList(item, showHeading = true) {
  const sources = element('div', '', 'sources');
  if (showHeading) sources.append(element('h3', 'Sources', 'eyebrow'));
  for (const source of item.sources) {
    const row = element('div', '', 'detail');
    row.append(publisher(source), ' · ' + source.role + ' · ',
      source.date ? timeLabel(source.date, dateFormat) : 'Date unavailable');
    if (source.original_title) row.append(element('div', source.original_title));
    sources.append(row);
  }
  return sources;
}

function openReader(item, items) {
  const record = document.getElementById('record');
  const headline = element('h2', item.title);
  headline.id = 'headline';
  headline.tabIndex = -1;
  const byline = element('div', '', 'credit');
  byline.append(publisher(item.sources[0]), ' · ', timeLabel(item.published_at));
  record.replaceChildren(element('div', frozen ? item.status : topics[item.topic] + ' · ' + item.certainty, 'eyebrow'), headline, byline);
  if (item.incident || item.ai_involvement) record.append(evidenceNote(item));
  const correction = correctionFor(item);
  if (correction) record.append(correction);
  record.append(publisher(item.sources[0], 'Read original article', 'original'));
  if (item.event_date) record.append(element('div', 'Event date · ' + dateFormat.format(new Date(item.event_date)), 'detail'));
  record.append(sourceList(item));
  appendContext(record, item);
  const pager = reader.querySelector('.pager');
  pager.hidden = !items || items.length < 2;
  if (!pager.hidden) {
    const index = items.indexOf(item);
    const move = step => openReader(items[(index + step + items.length) % items.length], items);
    pager.replaceChildren(action('← Previous', () => move(-1)),
      element('span', (index + 1) + ' of ' + items.length, 'eyebrow'), action('Next →', () => move(1)));
  } else pager.replaceChildren();
  if (!reader.open) reader.showModal();
  reader.scrollTop = 0;
  headline.focus({preventScroll: true});
}

reader.addEventListener('click', event => {
  if (event.target !== reader) return;
  const box = reader.getBoundingClientRect();
  if (event.clientX < box.left || event.clientX > box.right ||
      event.clientY < box.top || event.clientY > box.bottom) reader.close();
});

document.getElementById('range').textContent = records.length + ' records · ' +
  records[records.length - 1].date.slice(0, 4) + '–' + records[0].date.slice(0, 4);

function renderCatalogs() {
  const reports = snapshot ? snapshot.current.map(report => ({
    report, title: report.title, date: report.published_at.slice(0, 10),
    type: topics[report.topic] || 'Other', source: report.sources.map(s => s.name).join(' '),
    category: ['leadership', 'ediscovery'].includes(report.topic) ? 'news' : report.topic
  })) : [];
  for (const panel of panels.slice(1)) {
    const intro = panel.querySelector('.intro');
    const historical = intro.dataset.description || intro.textContent;
    intro.dataset.description = historical;
    const previous = panel.querySelector('.switcher');
    const preferArchive = previous && previous.querySelector('.historical').getAttribute('aria-pressed') === 'true';
    if (previous) previous.remove();
    const filter = items => panel.id === 'all' ? items : items.filter(item =>
      (indexView ? indexView.section(item) : item.category) === panel.id);
    const toggle = element('div', '', 'switcher');
    const latest = action(frozen ? 'Frozen index' : 'Current reporting', () => display(true));
    const history = action('Historical records', () => display(false), 'historical');
    toggle.append(latest, history);
    if (snapshot) intro.before(toggle);
    function display(current) {
      latest.setAttribute('aria-pressed', String(current));
      history.setAttribute('aria-pressed', String(!current));
      intro.textContent = current ? 'Current headlines by publication date. Select a headline to see its sources.' : historical;
      catalog(panel, filter(current ? reports : indexedLinks.concat(records)), current);
    }
    display(!!snapshot && !preferArchive);
  }
}

const refresh = document.getElementById('refresh');
let request;
function updateStatus() {
  const strip = document.getElementById('clocks');
  const warnings = document.getElementById('warnings');
  strip.replaceChildren();
  warnings.replaceChildren();
  if (frozen && snapshot) return frozen.status(strip, warnings, clocks);
  if (clocks) {
    const {coverage, checked_at, published_at} = clocks;
    for (const [label, value] of [['Collected', checked_at], ['Published', published_at]]) {
      const line = element('span', label + ' ');
      line.append(timeLabel(value));
      strip.append(line);
    }
    strip.append(element('span', coverage.responding + '/' + coverage.expected + ' channels'));
    if (coverage.status === 'degraded') warnings.append(element('p', 'Reduced coverage · ' + coverage.notice));
    const state = Feed.freshness(clocks, Date.now());
    if (state === 'stale') warnings.append(element('p', 'Stale reporting · The last collection check was over eight hours ago.'));
    if (state === 'unavailable') warnings.append(element('p', 'Collection time unavailable. Freshness cannot be verified.'));
  } else strip.textContent = loadError ? 'Collection and publication times unavailable' : 'Checking for reporting…';
  if (loadError) warnings.append(element('p', 'Reporting unavailable. The historical catalog remains available.'));
}

function replaceView(next) {
  const reading = reader.open;
  if (reading) reader.close();
  document.getElementById('record').replaceChildren();
  reader.querySelector('.pager').replaceChildren();
  snapshot = next;
  if (next) clocks = next.clocks;
  renderCatalogs();
  renderEdition();
  updateStatus();
  if (reading) (details.open ? refresh : details.querySelector('summary')).focus();
}

async function loadReports() {
  if (request) request.abort();
  const controller = new AbortController();
  request = controller;
  const timeout = setTimeout(() => controller.abort(), 15000);
  refresh.textContent = 'Checking…';
  try {
    if (!['http:', 'https:'].includes(location.protocol)) throw Error('Offline catalog');
    const response = await fetch(frozen ? './records.json' : './data/tracker.json', {
      mode: 'same-origin', cache: 'no-store', redirect: 'error', signal: controller.signal
    });
    if (!response.ok || !/^application\/json(?:\s*;|$)/i.test(response.headers.get('Content-Type') || '')) {
      throw Error('Reporting unavailable');
    }
    const raw = new TextDecoder('utf-8', {fatal: true}).decode(await response.arrayBuffer());
    if (request !== controller) return;
    if (frozen) {
      loadError = false;
      return replaceView(frozen.project(JSON.parse(raw)));
    }
    const data = parseSnapshot(raw);
    if (!localPreview && !archive.every(row => data.archive.some(other =>
      row.id === other.id && Object.keys(row).every(field => row[field] === other[field])))) {
      throw Error('Historical catalog mismatch');
    }
    const hash = await crypto.subtle.digest('SHA-256', Feed.contentBytes(data));
    if (request !== controller) return;
    if (controller.signal.aborted) throw Error('Timed out');
    const digest = Array.from(new Uint8Array(hash)).join('.');
    const next = Feed.project(data, clocks, Date.now(), digest);
    loadError = false;
    if (snapshot && next.quiet) {
      // A quiet poll may update check time and coverage only. Preserve search and focus.
      snapshot.clocks = clocks = next.clocks;
      updateStatus();
    } else replaceView(next);
  } catch {
    if (request !== controller) return;
    // No independent authorization witness exists yet. Retain clocks, never stale articles.
    loadError = true;
    replaceView(null);
  } finally {
    clearTimeout(timeout);
    if (request === controller) {
      request = null;
      refresh.textContent = loadError ? 'Retry' : 'Refresh';
    }
  }
}

if (!historicalSite) {
refresh.addEventListener('click', loadReports);
window.addEventListener('pagehide', () => {
  if (request) request.abort();
  request = null;
  if (snapshot) replaceView(null);
});
window.addEventListener('pageshow', event => { if (event.persisted) loadReports(); });
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) {
    updateStatus();
    if (!request && !frozen) loadReports();
  }
});
setInterval(updateStatus, 30000);
}
// Automated source links are independent of the manually curated Overview.
const sourcePaths = new Map([
  ['OpenAI News', 'openai.com/index/'],
  ['Google AI', 'blog.google/innovation-and-ai/'],
  ['Google DeepMind', 'deepmind.google/blog/'],
  ['Microsoft Security', 'www.microsoft.com/en-us/security/blog/'],
  ['Microsoft Research', 'www.microsoft.com/en-us/research/blog/'],
  ['GovInfo', 'www.govinfo.gov/app/details/BILLS-'],
  ['NIST', 'www.nist.gov/news-events/news/'],
  ['TechCrunch', 'techcrunch.com/'],
  ['SecurityWeek', 'www.securityweek.com/'],
  ['eDiscovery Today', 'ediscoverytoday.com/']
]);
const subjects = new Map([
  ['Federal bills','legislation'], ['Discovery','news'], ['AI news','news'],
  ['eDiscovery','news'], ['Security','security'], ['New capabilities','models']
]);
const staleAfter = 8 * 3600000;
let lastItems = [], expiryTimer;
let priorityPositions = null, priorityTimer;
const priorityLife = 5 * 86400000;
const indexStatus = document.getElementById('index-status');
const coverageNote = document.getElementById('coverage-note');
const indexTimes = document.getElementById('index-times');
// Cached HTML and script versions can differ during a rollout. The timing
// panel is optional and must never determine whether the index is usable.
const timingPanel = document.querySelector('.index-timing');
const hasTiming = timingPanel && coverageNote && indexTimes &&
  ['feed-age','feed-checked','feed-issued','feed-expiry'].every(id => document.getElementById(id));
if (hasTiming) {
  timingPanel.hidden = false;
  const summary = details.querySelector('summary');
  if (summary) summary.textContent = 'About & timing';
}
const exactClock = new Intl.DateTimeFormat('en-US', {
  month:'short', day:'numeric', year:'numeric', hour:'2-digit', minute:'2-digit',
  second:'2-digit', hourCycle:'h23', timeZoneName:'short', timeZone:'UTC'
});
const expiredIndex = new Error('Expired index');

function updateCheckAge() {
  if (!hasTiming) return;
  const minutes = Math.max(0, Math.floor((Date.now() - lastCheck) / 60000));
  const age = minutes < 1 ? 'Under a minute' : minutes < 60 ? minutes + ' min'
    : Math.floor(minutes / 60) + ' h ' + minutes % 60 + ' min';
  const field = document.getElementById('feed-age');
  if (field.textContent !== age) field.textContent = age;
}

function showCoverage(responding) {
  const total = sourcePaths.size;
  const partial = responding < total;
  const count = indexedLinks.length;
  const checked = new Date(lastCheck).toISOString().slice(11,16);
  const status = count + ' recent' + (count === 1 ? ' link' : ' links') +
    ' · Checked ' + checked + ' UTC · ' + (partial ? 'Partial ' : '') + responding + '/' + total + ' feeds';
  indexStatus.dataset.coverage = partial ? 'partial' : 'all';
  if (indexStatus.textContent !== status) indexStatus.textContent = status;
  if (!hasTiming) return;
  coverageNote.textContent = (partial ? 'Partial coverage. ' : '') +
    responding + ' of ' + total + ' feeds responded at the last check. ' +
    'A feed can respond without contributing a link.';
  for (const [id, value] of [['feed-checked',lastCheck], ['feed-issued',lastIssue],
      ['feed-expiry',lastCheck + staleAfter]]) {
    document.getElementById(id).replaceChildren(timeLabel(new Date(value).toISOString().replace('.000Z', 'Z'), exactClock));
  }
  updateCheckAge();
  indexTimes.hidden = false;
}

function indexCount() {
  if (indexState === 'checking') return 'Loading the Research Index…';
  if (!indexedLinks.length) return records.length + ' records · Archive only';
  return (records.length + indexedLinks.length) + ' records total · ' + indexedLinks.length +
    ' recent · ' + records.length + ' archived';
}

function validateIndex(data, now, cutoff) {
  const exact = (obj, keys) => obj && Object.keys(obj).sort().join(',') === keys;
  const stamp = value => {
    const ms = Date.parse(value);
    if (typeof value !== 'string' || new Date(ms).toISOString().replace('.000Z','Z') !== value) throw Error();
    return ms;
  };
  if (!exact(data,'checked,issued,items,responding,version') || data.version !== 'links-1' ||
      !Array.isArray(data.items) || data.items.length > 250 || !Number.isInteger(data.responding) ||
      data.responding < 0 || data.responding > sourcePaths.size) throw Error();
  const checked = stamp(data.checked);
  const issued = stamp(data.issued);
  if (cutoff !== undefined && issued <= stamp(cutoff)) throw Error();
  if (issued < checked || issued > now + 60000 || issued < lastIssue) throw Error();
  if (checked > now + 60000 || checked < lastCheck) throw Error();
  if (now - checked >= staleAfter) throw expiredIndex;
  const seen = new Set();
  let prior = checked;
  const rows = data.items.map((item,i) => {
    if (!exact(item, 'date,publisher,title,topic,url')) throw Error();
    const {title, date, topic, url, publisher} = item;
    const time = stamp(date);
    if (time > prior || checked-time > 14*86400000 || !subjects.has(topic) ||
        typeof title !== 'string' || title.trim() !== title || title.length < 6 || title.length > 350 ||
        /[<>{}@\\\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/.test(title) ||
        !sourcePaths.has(publisher) || typeof url !== 'string' || url.length > 450 ||
        !url.startsWith('https://'+sourcePaths.get(publisher)) ||
        !/^https:\/\/[a-z.]+\/[a-zA-Z0-9_/-]+$/.test(url) || seen.has(url)) throw Error();
    prior = time;
    seen.add(url);
    return {automated:true, id:'L-'+String(i+1).padStart(3,'0'), category:subjects.get(topic), topic,
      type:'Source link', date:date.slice(0,10), feedTime:date, title, source:publisher, source_url:url};
  });
  return {rows,checked,issued};
}

function updateLinks(rows, nextKeys = createRecordKeys()) {
  clearTimeout(priorityTimer);
  priorityPositions = null;
  const desk = reader.open && reader.querySelector('.study-desk');
  const chosen = desk && recordKeys.key(desk.currentRecord);
  const backLabel = chosen && reader.querySelector('.close-desk')?.textContent;
  const drawer = chosen && desk.deskRows.map(recordKeys.key);
  const scroll = reader.scrollTop;
  const selector = '.tools input,.tools select,.record-publisher,.record-from,.record-through';
  const remembered = panels.slice(1).map(panel => {
    const controls = [...panel.querySelectorAll(selector)];
    const inline = panel.querySelector('.study-desk');
    const inlineKey = inline && lastIssue && !panel.hidden &&
      (inline.missingKey || recordKeys.key(inline.currentRecord));
    const anchor = !panel.hidden && chosen || inlineKey;
    const trigger = !panel.hidden && [...panel.querySelectorAll('.ledger h3 button')]
      .find(b => b === document.activeElement || (anchor && recordKeys.key(b.record) === anchor));
    return {panel, values:controls.map(c=>c.value), focus:controls.indexOf(document.activeElement),
      limit:panel.readingLimit?.(), inlineKey, anchor:trigger ? recordKeys.key(trigger.record) : anchor,
      top:trigger?.getBoundingClientRect?.().top, focused:trigger && trigger===document.activeElement};
  });
  if (reader.open) reader.close();
  recordKeys = nextKeys;
  indexedLinks = rows;
  renderCatalogs();
  let returnButton;
  for (const {panel,values,focus,limit,inlineKey,anchor,top,focused} of remembered) {
    const controls = [...panel.querySelectorAll(selector)];
    controls.forEach((control,i) => {
      if (values[i] === undefined || control.validity?.badInput) return;
      if (control.tagName === 'SELECT' && ![...control.options].some(o=>o.value===values[i])) {
        // An empty feed must not silently broaden a saved search, even on recovery.
        const publisher = control.className === 'record-publisher';
        if (!publisher && control !== panel.querySelector('.tools select')) return;
        const label = publisher ? values[i] : values[i].replace(/^topic:/, '');
        const missing = new Option(label + ' (unavailable)', values[i]);
        missing.className = publisher ? 'missing-publisher' : 'missing-type';
        if (values[i].startsWith('topic:')) control.setAttribute('aria-label', 'Filter by topic or type');
        control.add(missing);
      }
      control.value = values[i];
    });
    if (controls[0]) controls[0].dispatchEvent(new Event('input',{bubbles:true}));
    if (limit > 30 || anchor) panel.resumeList?.(limit,anchor);
    if (inlineKey) {
      const inline = panel.querySelector('.study-desk');
      const index = inline?.deskRows.findIndex(row => recordKeys.key(row) === inlineKey);
      if (index >= 0) inline.selectRecord(index);
      else inline?.unavailable(inlineKey);
    }
    if (anchor && !panel.hidden) {
      returnButton = [...panel.querySelectorAll('.ledger h3 button')]
        .find(b => recordKeys.key(b.record) === anchor);
      if (returnButton && Number.isFinite(top)) {
        window.scrollBy(0, returnButton.getBoundingClientRect().top - top);
      }
      if (returnButton && focused) returnButton.focus({preventScroll:true});
    }
    if (focus >= 0) controls[focus].focus({preventScroll:true});
  }
  document.body.dataset.loading = 'false';
  publicArchive.syncBook();
  publicArchive.render();
  if (chosen) {
    const available = rows.concat(records);
    const kept = drawer.map(token => recordKeys.resolve(available,token)).filter(Boolean);
    const index = kept.findIndex(row => recordKeys.key(row) === chosen);
    if (index >= 0) {
      returnButton?.focus({preventScroll:true});
      const layout = indexView.openDesk(kept, index, null, backLabel);
      if (backLabel === 'All records') {
        const header = layout?.querySelector('.desk-index h3');
        if (header) header.textContent = 'Shared record';
      }
      reader.scrollTop = scroll;
      return;
    }
  }
  if (recordRoute()) showLinkedRecord();
}

// Compare validated items in feed order, including the full timestamp before
// projection to a calendar date. Same-issue replay checks still use exact bytes.
function sameLinks(items) {
  return items.length === lastItems.length && items.every((item, i) => {
    const old = lastItems[i];
    return item.url === old.url && item.title === old.title && item.date === old.date &&
      item.publisher === old.publisher && item.topic === old.topic;
  });
}

function expireLinks() {
  if (indexState !== 'ready') return;
  if (Date.now() - lastCheck >= staleAfter) return archiveOnly(true);
  updateCheckAge();
  if (priorityPositions?.length) showPriorities(priorityPositions);
}

// Only positions in the current, validated Index may become Overview links.
// Keep full feed timestamps for aging, including while a tab stays open.
function showPriorities(positions) {
  clearTimeout(priorityTimer);
  const now = Math.max(Date.now(), lastCheck);
  const until = i => Date.parse(lastItems[i].date) + priorityLife;
  priorityPositions = positions === null ? null : positions.filter(i => until(i) > now);
  if (priorityPositions?.length) {
    const delay = Math.min(...priorityPositions.map(until)) - now;
    priorityTimer = setTimeout(expireLinks, delay);
    priorityTimer.unref?.();
  }
  try {
    publicArchive.setPriority(priorityPositions?.map(i => indexedLinks[i]) ?? null);
  } catch {
    clearTimeout(priorityTimer);
    priorityPositions = null;
    publicArchive.syncBook();
    publicArchive.render();
  }
}

async function readPriorities(raw, signal) {
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', raw));
  const index = Array.from(hash, b => b.toString(16).padStart(2, '0')).join('');
  const response = await fetch('./data/overview.json?index=' + index, {
    cache:'no-store', mode:'same-origin', redirect:'error', credentials:'omit', signal
  });
  if (response.status !== 200 || !/^application\/json\b/i.test(response.headers.get('content-type') || '')) return null;
  const text = await response.text();
  if (text.length > 192) return null;
  const {positions} = JSON.parse(text);
  if (!Array.isArray(positions) || positions.length > 5 || new Set(positions).size !== positions.length ||
      !positions.every(i => Number.isInteger(i) && i >= 0 && i < lastItems.length)) return null;
  // Enforce the builder's exact encoding, including its version, packet digest
  // and field order. Extra fields, repeated keys and a mixed deployment fail.
  return text === JSON.stringify({version:'priority-1',index,positions})+'\n' ? positions : null;
}

function scheduleExpiry() {
  clearTimeout(expiryTimer);
  expiryTimer = setTimeout(expireLinks, Math.max(0, lastCheck + staleAfter - Date.now()));
  expiryTimer.unref?.(); // Allow offline Node checks to exit.
}

function archiveOnly(expired = false) {
  clearTimeout(expiryTimer);
  lastItems = [];
  if (indexState !== 'unavailable') {
    indexState = 'unavailable';
    updateLinks([]);
  }
  indexStatus.dataset.coverage = 'archive';
  indexStatus.textContent = 'Recent links unavailable · Archive only';
  if (!hasTiming) return;
  indexTimes.hidden = true;
  for (const field of indexTimes.querySelectorAll('dd')) field.replaceChildren();
  coverageNote.textContent = expired ? 'The feed check is at least eight hours old. Only historical records are shown.'
    : 'No current feed check is available. Only historical records are shown.';
}
async function refreshLinks() {
  // Background timers can be suspended. Remove expired links before any await.
  expireLinks();
  const id = ++sequence;
  if (pending) pending.abort();
  const controller = pending = new AbortController();
  const timeout = setTimeout(()=>controller.abort(), 12000);
  try {
    const res = await fetch('./data/index.json?check='+Math.floor(Date.now()/60000), {
      cache:'no-store', mode:'same-origin', redirect:'error', credentials:'omit', signal:controller.signal
    });
    if (res.status !== 200 || !/^application\/json\b/i.test(res.headers.get('content-type') || '')) throw Error();
    const raw = globalThis.crypto?.subtle && typeof TextDecoder !== 'undefined'
      ? await res.arrayBuffer() : null;
    const text = raw ? new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(raw) : await res.text();
    if (id !== sequence) return;
    if (text.length > 300000) throw Error();
    const data = JSON.parse(text);
    const cutoff = document.querySelector('meta[name="research-index-archive-cutoff"]');
    const {rows,checked,issued} = validateIndex(data, Date.now(), cutoff?.content);
    if (issued === lastIssue && lastBody !== text) throw Error();
    const changed = indexState !== 'ready' || !sameLinks(data.items);
    let nextKeys;
    if (changed) {
      nextKeys = createRecordKeys();
      await nextKeys.prepare(rows.concat(records));
      if (id !== sequence) return;
      if (Date.now() - checked >= staleAfter) return archiveOnly(true);
    }
    lastCheck = checked;
    indexState = 'ready';
    if (changed) updateLinks(rows, nextKeys);
    else {
      if (text !== lastBody) showPriorities(null);
      if (!archiveView()) document.getElementById('issue-date').textContent = dateFormat.format(checked);
    }
    lastItems = data.items;
    scheduleExpiry();
    lastIssue = issued;
    lastBody = text;
    showCoverage(data.responding);
    if (raw && rows.length) {
      // Re-evaluate even when a fresh collection has the same headlines.
      // An optional order can never invalidate the current searchable Index.
      const positions = await readPriorities(raw, controller.signal).catch(() => null);
      if (id !== sequence || indexState !== 'ready') return;
      if (Date.now()-checked >= staleAfter) return archiveOnly(true);
      showPriorities(controller.signal.aborted ? null : positions);
    }
  } catch (error) {
    if (id === sequence) archiveOnly(error === expiredIndex);
  } finally {
    clearTimeout(timeout);
    if (id === sequence) pending = null;
  }
}
recordKeys.prepare(records);
renderCatalogs();
showPanel();
if (!historicalSite) loadReports();
refreshLinks();
setInterval(refreshLinks, 5*60000);
setInterval(expireLinks, 30000);
window.addEventListener('pagehide',()=>{ ++sequence; if (pending) pending.abort(); archiveOnly(); });
window.addEventListener('pageshow',event=>{ if (event.persisted) refreshLinks(); });
document.addEventListener('visibilitychange',()=>{ if (!document.hidden) refreshLinks(); });
