// The ticks, the two ways to sort the list, and copying what is left. The list itself works without any of this.
(() => {
  const KEEP = 'bob-shopping', body = document.querySelector('.list tbody'), said = document.getElementById('said');
  const rows = [...body.querySelectorAll('tr.one')], money = n => '$' + n.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  let bought = new Set(), hide = false;
  try { bought = new Set(JSON.parse(localStorage.getItem(KEEP) || '[]')); } catch { /* the ticks then last until the page is closed */ }

  function group(by) {
    const groups = new Map();
    for (const row of rows) (groups.get(row.dataset[by]) || groups.set(row.dataset[by], []).get(row.dataset[by])).push(row);
    const names = [...groups.keys()];
    if (by === 'shop') names.sort((a, b) => total(groups.get(b)) - total(groups.get(a)));
    body.replaceChildren(...names.flatMap(name => [heading(name, groups.get(name)), ...groups.get(name)]));
    for (const button of document.querySelectorAll('[data-by]')) button.setAttribute('aria-pressed', button.dataset.by === by);
    show();
  }
  const add = some => some.reduce((sum, row) => sum + Number(row.dataset.cost), 0);
  const total = some => add(some.filter(row => !row.dataset.optional)) || add(some); // what is optional only counts where nothing else is

  function heading(name, some) {
    const row = document.createElement('tr'), [title, sum, rest] = [0, 1, 2].map(() => document.createElement('td'));
    row.className = 'g';
    title.colSpan = 3;
    title.textContent = name;
    sum.className = 'n';
    sum.textContent = total(some) ? money(total(some)) : '';
    row.append(title, sum, rest);
    return row;
  }

  function show() {
    for (const row of rows) {
      const done = bought.has(row.dataset.id);
      row.querySelector('input').checked = done;
      row.classList.toggle('done', done);
      row.hidden = hide && done;
    }
    for (const head of body.querySelectorAll('tr.g')) {
      let next = head.nextElementSibling, seen = false;
      while (next && !next.classList.contains('g')) { seen ||= !next.hidden; next = next.nextElementSibling; }
      head.hidden = !seen;
    }
    const needed = rows.filter(row => !row.dataset.optional), left = needed.filter(row => !bought.has(row.dataset.id));
    document.getElementById('left').innerHTML = left.length ? `<b>${left.length}</b> of ${needed.length} still to buy, <b>${money(add(left))}</b> without shipping` : 'All bought.';
  }

  body.addEventListener('change', event => {
    const id = event.target.closest('tr').dataset.id;
    event.target.checked ? bought.add(id) : bought.delete(id);
    try { localStorage.setItem(KEEP, JSON.stringify([...bought])); } catch { /* see above */ }
    show();
  });
  for (const button of document.querySelectorAll('[data-by]')) button.addEventListener('click', () => group(button.dataset.by));
  document.getElementById('hide').addEventListener('click', event => {
    hide = !hide;
    event.currentTarget.setAttribute('aria-pressed', hide);
    show();
  });
  document.getElementById('copy').addEventListener('click', async () => {
    const left = rows.filter(row => !bought.has(row.dataset.id) && !row.dataset.optional);
    const words = left.map(row => [row.dataset.buy, row.dataset.shop, row.querySelector('.where a')?.href].filter(Boolean).join(' | ')).join('\n');
    try {
      await navigator.clipboard.writeText(words);
      said.textContent = `Copied ${left.length} lines.`;
    } catch {
      said.textContent = "Copying isn't allowed here. Select the list by hand.";
    }
    setTimeout(() => { said.textContent = ''; }, 4000);
  });
  for (const part of document.querySelectorAll('[data-script]')) part.hidden = false;
  show();
})();
