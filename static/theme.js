// Dark or light mode. Loaded in the head so the page never flashes the wrong colours.
const Theme = {
  get: () => document.documentElement.dataset.theme || 'dark',
  set(t) {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem('leakproof-theme', t); } catch { /* storage can be blocked: the switch still works */ }
    const b = document.getElementById('themeBtn'); if (b) b.textContent = t === 'light' ? 'Dark mode' : 'Light mode';
  },
};
let saved = null; try { saved = localStorage.getItem('leakproof-theme'); } catch { /* keep the default */ }
Theme.set(saved === 'light' ? 'light' : 'dark');
document.addEventListener('DOMContentLoaded', () => {
  Theme.set(Theme.get());
  document.getElementById('themeBtn').addEventListener('click', () => Theme.set(Theme.get() === 'light' ? 'dark' : 'light'));
});
