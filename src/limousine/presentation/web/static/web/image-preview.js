(() => {
  'use strict';

  const dialog = document.getElementById('image-preview-dialog');
  const title = document.getElementById('image-preview-title');
  const image = document.getElementById('image-preview-content');
  const frame = document.getElementById('document-preview-frame');
  const close = document.getElementById('image-preview-close');

  document.addEventListener(
    'click',
    (event) => {
      const link = event.target.closest('a[data-image-preview], a[data-document-preview]');
      if (
        !link
        || event.defaultPrevented
        || event.button !== 0
        || event.altKey
        || event.ctrlKey
        || event.metaKey
        || event.shiftKey
      ) {
        return;
      }
      const url = new URL(
        link.href,
        window.location.href,
      );
      if (url.origin !== window.location.origin) {
        return;
      }
      event.preventDefault();
      const isImage = link.dataset.imagePreview !== undefined;
      const name = isImage ? link.dataset.imagePreview : link.dataset.documentPreview;
      title.textContent = name;
      image.hidden = !isImage;
      frame.hidden = isImage;
      if (isImage) {
        image.alt = name;
        image.src = url.href;
      } else {
        url.searchParams.set(
          'embedded',
          '1',
        );
        frame.title = name;
        frame.src = url.href;
      }
      close.textContent = document.documentElement.lang === 'ar' ? 'إغلاق' : 'Close';
      dialog.showModal();
    },
  );

  dialog.addEventListener(
    'close',
    () => {
      if (!dialog.open) {
        image.removeAttribute('src');
        image.hidden = true;
        frame.hidden = true;
        frame.removeAttribute('src');
      }
    },
  );

  frame.addEventListener(
    'load',
    () => {
      if (frame.hidden) {
        return;
      }
      frame.contentDocument?.addEventListener(
        'keydown',
        (event) => {
          if (event.key === 'Escape') {
            event.preventDefault();
            dialog.close();
          }
        },
      );
    },
  );
})();
