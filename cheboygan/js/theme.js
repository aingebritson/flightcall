// Dark/light theme. Loaded in <head> so the saved choice applies before the
// page draws. The landing page and about.html use this file too.
(function () {
  const root = document.documentElement;
  const apply = look => {
    if (look === 'light') root.dataset.look = 'light';
    else delete root.dataset.look;
  };

  let saved = 'dark';
  try { saved = localStorage.getItem('look') || saved; } catch { /* storage blocked */ }
  apply(saved);

  document.addEventListener('click', e => {
    if (!e.target.closest('.look')) return;
    const look = root.dataset.look === 'light' ? 'dark' : 'light';
    apply(look);
    try { localStorage.setItem('look', look); } catch { /* lasts for this page only */ }
  });
}());
