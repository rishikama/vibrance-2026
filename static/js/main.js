/**
 * VIBRANCE 2026 — Shared Utilities, Icons, Modal, Toast, and Fetch API Helpers
 */

window.Vibrance = (function () {
  const DEPT_COLOR_HEX = {
    violet: '#6d28d9',
    blue: '#2563eb',
    pink: '#db2777',
    orange: '#d97706',
    green: '#059669',
    red: '#dc2626',
    cyan: '#0891b2',
  };

  function getDeptHex(color) {
    return DEPT_COLOR_HEX[(color || 'blue').toLowerCase()] || '#2563eb';
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function getDepartmentIconSvg(iconName, size = 22) {
    const common = `width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"`;
    switch ((iconName || 'stage').toLowerCase()) {
      case 'stage':
        return `<svg ${common}><path d="M3 20h18"/><path d="M5 20V8l7-4 7 4v12"/><path d="M9 20v-6h6v6"/><path d="M3 8h18"/></svg>`;
      case 'audio':
        return `<svg ${common}><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/></svg>`;
      case 'cultural':
        return `<svg ${common}><circle cx="12" cy="12" r="9"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>`;
      case 'marketing':
        return `<svg ${common}><path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/></svg>`;
      case 'hospitality':
        return `<svg ${common}><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`;
      case 'security':
        return `<svg ${common}><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>`;
      case 'tech':
        return `<svg ${common}><rect x="3" y="4" width="18" height="12" rx="2"/><line x1="8" y1="20" x2="16" y2="20"/><line x1="12" y1="16" x2="12" y2="20"/></svg>`;
      default:
        return `<svg ${common}><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 12h8"/></svg>`;
    }
  }

  async function apiFetch(url, options = {}) {
    const config = {
      headers: {
        'Content-Type': 'application/json',
        ...(options.headers || {}),
      },
      ...options,
    };
    const response = await fetch(url, config);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.error || `Request failed (${response.status})`);
    }
    return data;
  }

  function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `
      <span>${escapeHtml(message)}</span>
      <button type="button" class="icon-btn" style="width:28px;height:28px;" aria-label="Dismiss">&times;</button>
    `;
    toast.querySelector('button').addEventListener('click', () => toast.remove());
    container.appendChild(toast);

    setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, 4200);
  }

  const modalEl = document.getElementById('app-modal');
  const modalPanel = document.getElementById('modal-panel');
  const modalTitle = document.getElementById('modal-title');
  const modalBody = document.getElementById('modal-body');
  const modalFooter = document.getElementById('modal-footer');
  const modalCloseBtn = document.getElementById('modal-close-btn');

  function closeModal() {
    if (!modalEl) return;
    modalEl.hidden = true;
    modalBody.innerHTML = '';
    modalFooter.innerHTML = '';
    modalPanel.classList.remove('is-wide');
  }

  if (modalCloseBtn) {
    modalCloseBtn.addEventListener('click', closeModal);
  }
  if (modalEl) {
    modalEl.addEventListener('click', (e) => {
      if (e.target === modalEl) closeModal();
    });
  }
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && modalEl && !modalEl.hidden) {
      closeModal();
    }
  });

  function openModal({ title, bodyHtml, footerButtons = [], wide = false }) {
    modalTitle.textContent = title;
    modalBody.innerHTML = bodyHtml;
    modalFooter.innerHTML = '';
    if (wide) {
      modalPanel.classList.add('is-wide');
    } else {
      modalPanel.classList.remove('is-wide');
    }

    footerButtons.forEach((btnCfg) => {
      const btn = document.createElement('button');
      btn.type = btnCfg.type || 'button';
      btn.className = btnCfg.className || 'btn btn-secondary';
      btn.textContent = btnCfg.label;
      btn.addEventListener('click', () => {
        if (btnCfg.onClick) btnCfg.onClick({ close: closeModal, body: modalBody });
      });
      modalFooter.appendChild(btn);
    });

    modalEl.hidden = false;
  }

  function confirmDialog({ title, message, confirmLabel = 'Delete', danger = true, onConfirm }) {
    openModal({
      title,
      bodyHtml: `<p style="color: var(--text-secondary); line-height: 1.6;">${escapeHtml(message)}</p>`,
      footerButtons: [
        {
          label: 'Cancel',
          className: 'btn btn-secondary',
          onClick: ({ close }) => close(),
        },
        {
          label: confirmLabel,
          className: danger ? 'btn btn-danger' : 'btn btn-primary',
          onClick: async ({ close }) => {
            await onConfirm();
            close();
          },
        },
      ],
    });
  }

  // Mobile menu toggle
  const menuBtn = document.getElementById('mobile-menu-toggle');
  const drawer = document.getElementById('mobile-drawer');
  if (menuBtn && drawer) {
    menuBtn.addEventListener('click', () => {
      const nextHidden = !drawer.hidden;
      drawer.hidden = nextHidden;
      menuBtn.setAttribute('aria-expanded', String(!nextHidden));
    });
  }

  return {
    getDeptHex,
    escapeHtml,
    getDepartmentIconSvg,
    apiFetch,
    showToast,
    openModal,
    closeModal,
    confirmDialog,
  };
})();
