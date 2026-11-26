/**
 * VIBRANCE 2026 — Activities Directory Management
 */

document.addEventListener('DOMContentLoaded', () => {
  const {
    apiFetch,
    escapeHtml,
    getDepartmentIconSvg,
    openModal,
    confirmDialog,
    showToast,
  } = window.Vibrance;

  const tbody = document.getElementById('activities-tbody');
  const searchInput = document.getElementById('act-search-input');
  const deptFilter = document.getElementById('act-dept-filter');
  const countLabel = document.getElementById('act-count-label');
  const newActivityBtn = document.getElementById('new-activity-btn');

  let activities = [];
  let departments = [];

  async function loadData() {
    try {
      const [deptData, actData] = await Promise.all([
        apiFetch('/api/departments'),
        apiFetch('/api/activities'),
      ]);
      departments = deptData.departments || [];
      activities = actData.activities || [];

      const currentFilter = deptFilter.value;
      deptFilter.innerHTML = `<option value="all">All Departments</option>` +
        departments.map((d) => `<option value="${d.department_id}">${escapeHtml(d.department_name)}</option>`).join('');
      if ([...deptFilter.options].some((o) => o.value === currentFilter)) {
        deptFilter.value = currentFilter;
      }

      render();
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="7" style="color:var(--status-impossible);">${escapeHtml(err.message)}</td></tr>`;
      showToast(err.message, 'error');
    }
  }

  function render() {
    const q = (searchInput.value || '').trim().toLowerCase();
    const deptVal = deptFilter.value;

    const filtered = activities.filter((act) => {
      if (deptVal !== 'all' && String(act.department_id) !== deptVal) return false;
      if (!q) return true;
      return (
        act.activity_name.toLowerCase().includes(q) ||
        act.department_name.toLowerCase().includes(q) ||
        (act.description || '').toLowerCase().includes(q)
      );
    });

    countLabel.textContent = `${filtered.length} ${filtered.length === 1 ? 'activity' : 'activities'}`;

    if (filtered.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="7" style="text-align:center; padding:32px; color:var(--text-muted);">
            No activities match your current filters.
          </td>
        </tr>
      `;
      return;
    }

    tbody.innerHTML = filtered.map((act, idx) => `
      <tr>
        <td class="tabular-nums" style="color:var(--text-muted);">${String(idx + 1).padStart(2, '0')}</td>
        <td style="font-weight:600; color:var(--text-primary);">${escapeHtml(act.activity_name)}</td>
        <td>
          <span class="dept-inline-label" data-color="${escapeHtml(act.department_color)}">
            ${getDepartmentIconSvg(act.department_icon, 16)}
            <span>${escapeHtml(act.department_name)}</span>
          </span>
        </td>
        <td style="color:var(--text-secondary); font-size:0.88rem;">${escapeHtml(act.description || '—')}</td>
        <td class="tabular-nums" style="text-align:right; color:var(--text-secondary);">${act.prerequisite_count}</td>
        <td class="tabular-nums" style="text-align:right; color:var(--text-secondary);">${act.dependent_count}</td>
        <td style="text-align:right; white-space:nowrap;">
          <button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="${act.activity_id}">Edit</button>
          <button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="${act.activity_id}">Delete</button>
        </td>
      </tr>
    `).join('');
  }

  function openActivityModal(existing = null) {
    if (departments.length === 0) {
      showToast('Create a department first.', 'error');
      return;
    }
    const isEdit = Boolean(existing);
    const deptOpts = departments.map(
      (d) => `<option value="${d.department_id}" ${existing && existing.department_id === d.department_id ? 'selected' : ''}>${escapeHtml(d.department_name)}</option>`
    ).join('');

    openModal({
      title: isEdit ? `Edit "${existing.activity_name}"` : 'Add New Activity',
      bodyHtml: `
        <form>
          <div class="form-group">
            <label class="form-label" for="modal-act-name">Activity Name</label>
            <input type="text" id="modal-act-name" class="form-control" required value="${escapeHtml(existing ? existing.activity_name : '')}" placeholder="e.g., VIP Lounge Sound Check" />
          </div>
          <div class="form-group">
            <label class="form-label" for="modal-act-dept">Department</label>
            <select id="modal-act-dept" class="form-control">${deptOpts}</select>
          </div>
          <div class="form-group">
            <label class="form-label" for="modal-act-desc">Description</label>
            <textarea id="modal-act-desc" class="form-control" placeholder="Activity details...">${escapeHtml(existing ? (existing.description || '') : '')}</textarea>
          </div>
        </form>
      `,
      footerButtons: [
        { label: 'Cancel', className: 'btn btn-secondary', onClick: ({ close }) => close() },
        {
          label: isEdit ? 'Save Changes' : 'Create Activity',
          className: 'btn btn-primary',
          onClick: async ({ close }) => {
            const activity_name = document.getElementById('modal-act-name').value.trim();
            const department_id = Number(document.getElementById('modal-act-dept').value);
            const description = document.getElementById('modal-act-desc').value.trim();
            if (!activity_name) {
              showToast('Activity name is required.', 'error');
              return;
            }
            try {
              if (isEdit) {
                await apiFetch(`/api/activities/${existing.activity_id}`, {
                  method: 'PUT',
                  body: JSON.stringify({ activity_name, department_id, description }),
                });
                showToast(`Updated "${activity_name}".`);
              } else {
                await apiFetch('/api/activities', {
                  method: 'POST',
                  body: JSON.stringify({ activity_name, department_id, description }),
                });
                showToast(`Added "${activity_name}".`);
              }
              close();
              await loadData();
            } catch (err) {
              showToast(err.message, 'error');
            }
          },
        },
      ],
    });
  }

  tbody.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    const id = Number(btn.dataset.id);
    const act = activities.find((a) => a.activity_id === id);
    if (!act) return;

    if (btn.dataset.action === 'edit') {
      openActivityModal(act);
    } else if (btn.dataset.action === 'delete') {
      confirmDialog({
        title: 'Delete Activity',
        message: `Are you sure you want to delete "${act.activity_name}"? Connected dependency edges will also be deleted.`,
        confirmLabel: 'Delete Activity',
        onConfirm: async () => {
          try {
            await apiFetch(`/api/activities/${id}`, { method: 'DELETE' });
            showToast(`Deleted "${act.activity_name}".`);
            await loadData();
          } catch (err) {
            showToast(err.message, 'error');
          }
        },
      });
    }
  });

  newActivityBtn.addEventListener('click', () => openActivityModal(null));
  searchInput.addEventListener('input', render);
  deptFilter.addEventListener('change', render);

  loadData();
});
