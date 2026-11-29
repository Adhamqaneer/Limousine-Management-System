(() => {
  'use strict';

  const labels = {
    en: {
      photos: 'Search photos by name',
      files: 'Search files by name',
      attachments: 'Search driver attachments by name',
      deleted: 'Search deleted items by name',
      empty: 'No matching names.',
    },
    ar: {
      photos: 'ابحث عن الصور بالاسم',
      files: 'ابحث عن الملفات بالاسم',
      attachments: 'ابحث عن مرفقات الشوفير بالاسم',
      deleted: 'ابحث في المحذوفات بالاسم',
      empty: 'ما في نتائج مطابقة.',
    },
  };

  for (const control of document.querySelectorAll('[data-attachment-search]')) {
    const list = document.getElementById(control.dataset.attachmentSearch);
    const toggle = control.querySelector('button');
    const field = control.querySelector('.attachment-search-field');
    const input = field.querySelector('input');
    const status = field.querySelector('[role="status"]');
    let rows = [];
    let names = [];

    function filterRows() {
      const matches = HSpaceSearch.searchNames(
        names,
        input.value,
      ).map((index) => rows[index]);
      const shown = new Set(matches);
      const hidden = rows.filter((row) => !shown.has(row));
      for (const row of rows) {
        const hide = !shown.has(row);
        if (row.hidden !== hide) {
          row.hidden = hide;
        }
      }
      const ordered = [...matches, ...hidden];
      if (ordered.some((
        row,
        index,
      ) => list.children[index] !== row)) {
        list.append(...ordered);
        // Ignore moves made for ranking so clearing the input restores the source order.
        observer.takeRecords();
      }
      status.hidden = rows.length === 0 || matches.length > 0;
    }

    const observer = new MutationObserver(readRows);

    function readRows() {
      rows = Array.from(list.children).filter((row) => row.dataset.attachmentName !== undefined);
      names = rows.map((row) => row.dataset.attachmentName);
      filterRows();
    }

    function translate() {
      const strings = document.documentElement.lang === 'ar' ? labels.ar : labels.en;
      const label = strings[control.dataset.searchKind];
      toggle.title = label;
      toggle.setAttribute(
        'aria-label',
        label,
      );
      input.setAttribute(
        'aria-label',
        label,
      );
      input.placeholder = label;
      status.textContent = strings.empty;
    }

    function reset() {
      toggle.setAttribute(
        'aria-expanded',
        'false',
      );
      field.hidden = true;
      if (input.value) {
        input.value = '';
        list.scrollTop = 0;
        filterRows();
      }
    }

    toggle.addEventListener(
      'click',
      () => {
        if (!field.hidden) {
          reset();
          return;
        }
        toggle.setAttribute(
          'aria-expanded',
          'true',
        );
        field.hidden = false;
        input.focus();
      },
    );
    input.addEventListener(
      'input',
      () => {
        list.scrollTop = 0;
        filterRows();
      },
    );
    input.addEventListener(
      'keydown',
      (event) => {
        if (event.key === 'Escape') {
          event.preventDefault();
          event.stopPropagation();
          reset();
          toggle.focus();
        }
      },
    );

    observer.observe(
      list,
      { childList: true },
    );
    window.addEventListener(
      'hspace:language',
      translate,
    );
    if (control.dataset.searchReset === 'vehicle') {
      window.addEventListener(
        'hashchange',
        reset,
      );
    }
    if (control.dataset.searchReset === 'driver') {
      document.addEventListener(
        'hspace:open-driver-files',
        reset,
      );
    }
    translate();
    readRows();
  }
})();
