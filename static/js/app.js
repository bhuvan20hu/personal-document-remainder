/**
 * Personal Document Reminder System - Vanilla JavaScript Interactions
 */
(function () {
  'use strict';

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta) return meta.getAttribute('content');
    const cookieMatch = document.cookie.match(/csrftoken=([^;]+)/);
    return cookieMatch ? decodeURIComponent(cookieMatch[1]) : '';
  }

  // 1. Mobile Sidebar Toggle
  const sidebar = document.getElementById('appSidebar');
  const sidebarOverlay = document.getElementById('sidebarOverlay');
  const menuToggleBtn = document.getElementById('mobileMenuBtn');
  const sidebarCloseBtn = document.getElementById('sidebarCloseBtn');

  function closeSidebar() {
    if (sidebar) sidebar.classList.remove('open');
    if (sidebarOverlay) sidebarOverlay.classList.remove('open');
  }

  if (menuToggleBtn && sidebar) {
    menuToggleBtn.addEventListener('click', function () {
      sidebar.classList.toggle('open');
      if (sidebarOverlay) sidebarOverlay.classList.toggle('open');
    });
  }
  if (sidebarCloseBtn) sidebarCloseBtn.addEventListener('click', closeSidebar);
  if (sidebarOverlay) sidebarOverlay.addEventListener('click', closeSidebar);

  // 2. Notification Dropdown & AJAX Mark as Read
  const notifBellBtn = document.getElementById('notifBellBtn');
  const notifDropdown = document.getElementById('notifDropdown');

  if (notifBellBtn && notifDropdown) {
    notifBellBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      notifDropdown.classList.toggle('open');
    });
    document.addEventListener('click', function (e) {
      if (!notifDropdown.contains(e.target) && !notifBellBtn.contains(e.target)) {
        notifDropdown.classList.remove('open');
      }
    });
  }

  function updateNotificationBadges(count) {
    document.querySelectorAll('[data-notif-badge]').forEach(function (badge) {
      if (count > 0) {
        badge.textContent = count;
        badge.style.display = 'inline-flex';
      } else {
        badge.style.display = 'none';
      }
    });
  }

  document.querySelectorAll('[data-ajax-mark-read]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      const url = btn.getAttribute('data-ajax-mark-read');
      fetch(url, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCsrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
        },
      })
        .then((res) => res.json())
        .then((data) => {
          if (data.status === 'ok') {
            updateNotificationBadges(data.unread_count);
            const card = btn.closest('[data-notif-item]');
            if (card) {
              card.classList.remove('unread');
              btn.remove();
            }
            showToast('Notification marked as read.', 'success');
          }
        })
        .catch(() => showToast('Could not update notification.', 'error'));
    });
  });

  // 3. Toast Notification System
  const toastContainer = document.getElementById('toastContainer');
  function showToast(message, type) {
    if (!toastContainer) return;
    const toast = document.createElement('div');
    toast.className = 'toast toast-' + (type || 'info');
    const textSpan = document.createElement('span');
    textSpan.textContent = message;
    const closeBtn = document.createElement('button');
    closeBtn.className = 'toast-close';
    closeBtn.type = 'button';
    closeBtn.innerHTML = '&times;';
    closeBtn.addEventListener('click', () => toast.remove());
    toast.appendChild(textSpan);
    toast.appendChild(closeBtn);
    toastContainer.appendChild(toast);
    setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, 4500);
  }
  window.showToast = showToast;

  // Auto-dismiss server-rendered toasts
  document.querySelectorAll('.toast[data-auto-dismiss]').forEach(function (toast) {
    setTimeout(function () {
      if (toast.parentNode) toast.remove();
    }, 5000);
    const closeBtn = toast.querySelector('.toast-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', () => toast.remove());
    }
  });

  // 4. Global Confirmation Modal for Destructive Actions
  const confirmModal = document.getElementById('confirmModal');
  const confirmTitle = document.getElementById('confirmModalTitle');
  const confirmMessage = document.getElementById('confirmModalMessage');
  const confirmSubmitBtn = document.getElementById('confirmModalSubmit');
  const confirmCancelBtn = document.getElementById('confirmModalCancel');
  let pendingForm = null;

  document.querySelectorAll('form[data-confirm]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (form.dataset.confirmed === 'true') return;
      e.preventDefault();
      pendingForm = form;
      if (confirmTitle) confirmTitle.textContent = form.dataset.confirmTitle || 'Confirm Action';
      if (confirmMessage) confirmMessage.textContent = form.dataset.confirm;
      if (confirmModal) confirmModal.classList.add('open');
    });
  });

  if (confirmCancelBtn) {
    confirmCancelBtn.addEventListener('click', function () {
      pendingForm = null;
      if (confirmModal) confirmModal.classList.remove('open');
    });
  }
  if (confirmSubmitBtn) {
    confirmSubmitBtn.addEventListener('click', function () {
      if (pendingForm) {
        pendingForm.dataset.confirmed = 'true';
        pendingForm.submit();
      }
    });
  }
  if (confirmModal) {
    confirmModal.addEventListener('click', function (e) {
      if (e.target === confirmModal) {
        pendingForm = null;
        confirmModal.classList.remove('open');
      }
    });
  }

  // 5. File Upload Drag & Drop + Validation
  const dropzone = document.getElementById('uploadDropzone');
  const fileInput = document.querySelector('input[type="file"][name="document_file"]');
  const fileLabel = document.getElementById('selectedFileName');

  if (dropzone && fileInput) {
    dropzone.addEventListener('click', () => fileInput.click());

    ['dragenter', 'dragover'].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
      });
    });
    ['dragleave', 'drop'].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
      });
    });
    dropzone.addEventListener('drop', (e) => {
      if (e.dataTransfer.files && e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        handleSelectedFile(fileInput.files[0]);
      }
    });
    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files.length) {
        handleSelectedFile(fileInput.files[0]);
      }
    });
  }

  function handleSelectedFile(file) {
    if (!file) return;
    const allowed = ['.pdf', '.jpg', '.jpeg', '.png'];
    const lower = file.name.toLowerCase();
    const validExt = allowed.some((ext) => lower.endsWith(ext));
    const maxBytes = 5 * 1024 * 1024;

    if (!validExt) {
      showToast('Invalid file type. Only PDF, JPG, and PNG are allowed.', 'error');
      fileInput.value = '';
      if (fileLabel) fileLabel.textContent = 'No file selected';
      return;
    }
    if (file.size > maxBytes) {
      showToast('File size exceeds the 5 MB maximum limit.', 'error');
      fileInput.value = '';
      if (fileLabel) fileLabel.textContent = 'No file selected';
      return;
    }
    const sizeKb = (file.size / 1024).toFixed(1);
    if (fileLabel) {
      fileLabel.textContent = `Selected: ${file.name} (${sizeKb} KB)`;
    }
  }

  // 6. Live Search & Auto-Filter on Documents Page
  const docFilterForm = document.getElementById('documentFilterForm');
  const docSearchInput = document.getElementById('documentSearchInput');
  if (docFilterForm) {
    docFilterForm.querySelectorAll('select').forEach(function (sel) {
      sel.addEventListener('change', () => docFilterForm.submit());
    });
    if (docSearchInput) {
      let debounceTimer;
      docSearchInput.addEventListener('input', function () {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => docFilterForm.submit(), 450);
      });
    }
  }

  // 7. Settings Tabs
  const tabBtns = document.querySelectorAll('[data-tab-target]');
  const tabPanels = document.querySelectorAll('[data-tab-panel]');
  tabBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      const target = btn.getAttribute('data-tab-target');
      tabBtns.forEach((b) => b.classList.remove('active'));
      tabPanels.forEach((p) => {
        p.classList.toggle('active', p.getAttribute('data-tab-panel') === target);
      });
      btn.classList.add('active');
    });
  });

  // 8. Loading State on Forms
  document.querySelectorAll('form[data-loading]').forEach(function (form) {
    form.addEventListener('submit', function () {
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.dataset.originalText = submitBtn.innerHTML;
        submitBtn.textContent = 'Processing...';
      }
    });
  });

  // 9. Dashboard SVG Donut & Bar Charts (Vanilla JS + SVG)
  const statusChartEl = document.getElementById('statusDonutChart');
  if (statusChartEl) {
    try {
      const payload = JSON.parse(statusChartEl.dataset.chart || '{}');
      renderDonutChart(statusChartEl, payload);
    } catch (err) {
      console.error('Chart parse error:', err);
    }
  }

  function renderDonutChart(container, data) {
    const values = data.values || [];
    const labels = data.labels || [];
    const colors = data.colors || [];
    const total = values.reduce((acc, v) => acc + v, 0);

    const svgNS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNS, 'svg');
    svg.setAttribute('viewBox', '0 0 180 180');
    svg.setAttribute('width', '170');
    svg.setAttribute('height', '170');

    const cx = 90;
    const cy = 90;
    const r = 64;
    const circumference = 2 * Math.PI * r;

    if (total === 0) {
      const bgCircle = document.createElementNS(svgNS, 'circle');
      bgCircle.setAttribute('cx', cx);
      bgCircle.setAttribute('cy', cy);
      bgCircle.setAttribute('r', r);
      bgCircle.setAttribute('fill', 'none');
      bgCircle.setAttribute('stroke', '#E2E8F0');
      bgCircle.setAttribute('stroke-width', '22');
      svg.appendChild(bgCircle);
    } else {
      let offset = 0;
      values.forEach(function (val, idx) {
        if (val <= 0) return;
        const pct = val / total;
        const dash = pct * circumference;
        const seg = document.createElementNS(svgNS, 'circle');
        seg.setAttribute('cx', cx);
        seg.setAttribute('cy', cy);
        seg.setAttribute('r', r);
        seg.setAttribute('fill', 'none');
        seg.setAttribute('stroke', colors[idx] || '#2563EB');
        seg.setAttribute('stroke-width', '22');
        seg.setAttribute('stroke-dasharray', `${dash} ${circumference - dash}`);
        seg.setAttribute('stroke-dashoffset', -offset);
        seg.setAttribute('transform', `rotate(-90 ${cx} ${cy})`);
        const title = document.createElementNS(svgNS, 'title');
        title.textContent = `${labels[idx]}: ${val}`;
        seg.appendChild(title);
        svg.appendChild(seg);
        offset += dash;
      });
    }

    container.prepend(svg);

    const legendEl = document.getElementById('statusDonutLegend');
    if (legendEl) {
      legendEl.innerHTML = '';
      labels.forEach(function (lbl, idx) {
        const row = document.createElement('div');
        row.className = 'legend-item';
        row.innerHTML = `
          <span class="legend-dot-wrap">
            <span class="legend-dot" style="background:${colors[idx] || '#2563EB'}"></span>
            ${lbl}
          </span>
          <strong>${values[idx] || 0}</strong>
        `;
        legendEl.appendChild(row);
      });
    }
  }
})();
