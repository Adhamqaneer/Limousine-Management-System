/* Apply presentation preferences before paint. Business data stays on the server. */
(() => {
  let theme = 'dark',
    language = 'en';
  try {
    if (localStorage.getItem('limousine.theme') === 'light') {
      theme = 'light';
    }
    if (localStorage.getItem('limousine.language') === 'ar') {
      language = 'ar';
    }
  } catch {}
  const root = document.documentElement;
  root.dataset.theme = theme;
  root.lang = language;
  root.dir = language === 'ar' ? 'rtl' : 'ltr';
})();

/* Keep one set of controls and listeners when the window changes size. */
document.addEventListener(
  'DOMContentLoaded',
  () => {
    const panel = document.getElementById('navigation-panel');
    if (!panel) {
      return;
    }
    const header = panel.parentElement;
    const toggle = document.getElementById('menu-toggle');
    const nav = header.querySelector('.main-nav');
    const actions = header.querySelector('.header-actions');
    const compact = window.matchMedia('(max-width: 1100px)');
    function arrangeHeader() {
      if (panel.open) {
        panel.close();
      }
      toggle.hidden = !compact.matches;
      const target = compact.matches ? panel : header;
      target.append(
        nav,
        actions,
      );
    }
    arrangeHeader();
    compact.addEventListener(
      'change',
      arrangeHeader,
    );
    toggle.addEventListener(
      'click',
      () => panel.showModal(),
    );
    document.getElementById('menu-close').addEventListener(
      'click',
      () => panel.close(),
    );
    panel.addEventListener(
      'click',
      (event) => {
        const bounds = panel.getBoundingClientRect();
        if (
          event.target === panel
          && (event.clientX < bounds.left || event.clientX > bounds.right)
        ) {
          panel.close();
        }
      },
    );
  },
);
