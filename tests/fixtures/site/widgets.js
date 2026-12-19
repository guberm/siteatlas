document.querySelectorAll('.tab').forEach((tab) => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach((item) => item.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach((panel) => { panel.hidden = true; });
    tab.classList.add('active');
    const panel = document.getElementById('panel-' + tab.dataset.panel);
    if (panel) panel.hidden = false;
  });
});

const accordion = document.getElementById('accordion-toggle');
const accordionPanel = document.getElementById('accordion-panel');
if (accordion && accordionPanel) {
  accordion.addEventListener('click', () => {
    accordionPanel.hidden = !accordionPanel.hidden;
    accordion.textContent = accordionPanel.hidden ? 'Toggle accordion' : 'Hide accordion';
  });
}

const next = document.getElementById('carousel-next');
const slide = document.getElementById('carousel-slide');
const slides = ['Slide one', 'Slide two', 'Slide three'];
let current = 0;
if (next && slide) {
  next.addEventListener('click', () => {
    current = (current + 1) % slides.length;
    slide.textContent = slides[current];
  });
}
