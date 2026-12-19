const toggle = document.getElementById('menu-toggle');
const panel = document.getElementById('menu-panel');
if (toggle && panel) {
  toggle.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    toggle.textContent = panel.hidden ? 'Open menu' : 'Close menu';
  });
}
