(() => {
  const tokenMeta = document.querySelector('meta[name="csrf-token"]');
  const csrf = tokenMeta ? tokenMeta.getAttribute('content') : '';

  document.addEventListener('DOMContentLoaded', () => {
    const toggle = document.getElementById('sidebarToggle');
    const shell = document.getElementById('appShell');
    if (toggle && shell) {
      if (localStorage.getItem('fe.sidebar') === '1') shell.classList.add('sidebar-collapsed');
      toggle.addEventListener('click', () => {
        shell.classList.toggle('sidebar-collapsed');
        localStorage.setItem('fe.sidebar', shell.classList.contains('sidebar-collapsed') ? '1' : '0');
      });
    }
    if (!csrf) return;
    document.querySelectorAll('form[method="POST"], form[method="post"]').forEach(form => {
      if (!form.querySelector('input[name="csrf_token"]')) {
        const input = document.createElement('input');
        input.type = 'hidden';
        input.name = 'csrf_token';
        input.value = csrf;
        form.appendChild(input);
      }
    });
  });

  if (csrf && window.fetch) {
    const origFetch = window.fetch.bind(window);
    window.fetch = (input, init = {}) => {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      const sameOrigin = !/^https?:\/\//i.test(url) || url.startsWith(window.location.origin);
      const method = (init.method || (input && input.method) || 'GET').toUpperCase();
      if (sameOrigin && method !== 'GET' && method !== 'HEAD') {
        const headers = new Headers(init.headers || (input instanceof Request ? input.headers : undefined));
        if (!headers.has('X-CSRF-Token')) headers.set('X-CSRF-Token', csrf);
        init = { ...init, headers };
      }
      return origFetch(input, init);
    };
  }
})();
