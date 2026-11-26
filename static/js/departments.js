/**
 * VIBRANCE 2026 — Departments & Activities Management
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

  const container = document.getElementById('departments-container');
  const searchInput = document.getElementById('dept-search-input');
  const addDeptBtn = document.getElementById('add-department-btn');
  const addActBtn = document.getElementById('add-activity-btn');
  const expandAllBtn = document.getElementById('expand-all-btn');
  const collapseAllBtn = document.getElementById('collapse-all-btn');

  let departments = [];
  const expandedState = new Map(); // department_id -> boolean

  const COLOR_OPTIONS = [
    { value: 'violet', label: 'Violet' },
    { value: 'blue', label: 'Blue' },
    { value: 'pink', label: 'Pink' },
    { value: 'orange', label: 'Orange' },
    { value: 'green', label: 'Green' },
    { value: 'red', label: 'Red' },
    { value: 'cyan', label: 'Cyan' },
  ];

  const ICON_OPTIONS = [
    { value: 'stage', label: 'Stage' },
    { value: 'audio', label: 'Sound & Mic' },
    { value: 'cultural', label: 'Cultural' },
    { value: 'marketing', label: 'Megaphone' },
    { value: 'hospitality', label: 'Hospitality' },
    { value: 'security', label: 'Security Shield' },
    { value: 'tech', label: 'Technical & IT' },
  ];

  async function loadDepartments() {
    try {
      const data = await apiFetch('/api/departments');
      departments = data.departments || [];
      departments.forEach((d) => {
        if (!expandedState.has(d.department_id)) {
          expandedState.set(d.department_id, true);
        }
      });
      render();
    } catch (err) {
      container.innerHTML = `<div class="empty-state"><h3>Failed to load departments</h3><p>${escapeHtml(err.message)}</p></div>`;
      showToast(err.message, 'error');
    }
  }

  function render() {
    const query = (searchInput.value || '').trim().toLowerCase();
    const filtered = departments.filter((dept) => {
      if (!query) return true;
      const inDept = dept.department_name.toLowerCase().includes(query) ||
        (dept.description || '').toLowerCase().includes(query);
      const inActs = (dept.activities || []).some((a) =>
        a.activity_name.toLowerCase().includes(query)
      );
      return inDept || inActs;
    });

    if (filtered.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <h3>No matching departments found</h3>
          <p>Create a new organizing department or clear your search filter.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = filtered.map((dept) => {
      const isExpanded = expandedState.get(dept.department_id) !== false;
      const acts = dept.activities || [];
      const countText = `${acts.length} ${acts.length === 1 ? 'activity' : 'activities'}`;

      const actRowsHtml = acts.length
        ? acts.map((act, idx) => `
            <div class="activity-row">
              <div class="activity-row-info">
                <span class="activity-row-num">${String(idx + 1).padStart(2, '0')}</span>
                <div>
                  <div class="activity-row-name">${escapeHtml(act.activity_name)}</div>
                  ${act.description ? `<div class="activity-row-desc">${escapeHtml(act.description)}</div>` : ''}
                </div>
              </div>
              <div class="activity-row-controls">
                <button type="button" class="btn btn-secondary btn-sm" data-action="edit-act" data-id="${act.activity_id}">Edit / Reassign</button>
                <button type="button" class="btn btn-danger btn-sm" data-action="delete-act" data-id="${act.activity_id}" data-name="${escapeHtml(act.activity_name)}">Delete</button>
              </div>
            </div>
          `).join('')
        : `<p style="color:var(--text-muted); padding:10px 4px;">No activities assigned to this department yet.</p>`;

      return `
        <article class="dept-group-card" id="dept-${dept.department_id}" data-color="${escapeHtml(dept.color)}">
          <div class="dept-group-header">
            <div class="dept-group-title-wrap">
              <div class="dept-icon-box">${getDepartmentIconSvg(dept.icon, 22)}</div>
              <div>
                <h2 style="font-size:1.22rem;">${escapeHtml(dept.department_name)}</h2>
                <div style="font-size:0.86rem; color:var(--text-secondary);">
                  <span style="color:var(--dept-color); font-weight:600;">${escapeHtml(countText)}</span>
                  ${dept.description ? `<span class="sep" aria-hidden="true">·</span><span>${escapeHtml(dept.description)}</span>` : ''}
                </div>
              </div>
            </div>
            <div class="dept-group-actions">
              <button type="button" class="btn btn-secondary btn-sm" data-action="add-act-to-dept" data-dept-id="${dept.department_id}">+ Activity</button>
              <button type="button" class="btn btn-secondary btn-sm" data-action="edit-dept" data-dept-id="${dept.department_id}">Edit</button>
              <button type="button" class="btn btn-danger btn-sm" data-action="delete-dept" data-dept-id="${dept.department_id}">Delete</button>
              <button type="button" class="btn btn-ghost btn-sm" data-action="toggle-dept" data-dept-id="${dept.department_id}" aria-expanded="${isExpanded}">
                ${isExpanded ? 'Collapse' : 'Expand'}
              </button>
            </div>
          </div>
          <div class="dept-group-body" ${isExpanded ? '' : 'hidden'}>
            <div class="activity-row-list">
              ${actRowsHtml}
            </div>
          </div>
        </article>
      `;
    }).join('');
  }

  function openDepartmentModal(existingDept = null) {
    const isEdit = Boolean(existingDept);
    const colorOpts = COLOR_OPTIONS.map(
      (c) => `<option value="${c.value}" ${existingDept && existingDept.color === c.value ? 'selected' : ''}>${c.label}</option>`
    ).join('');
    const iconOpts = ICON_OPTIONS.map(
      (i) => `<option value="${i.value}" ${existingDept && existingDept.icon === i.value ? 'selected' : ''}>${i.label}</option>`
    ).join('');

    openModal({
      title: isEdit ? `Edit ${existingDept.department_name}` : 'Add Organizing Department',
      bodyHtml: `
        <form id="dept-modal-form">
          <div class="form-group">
            <label class="form-label" for="dept-name-input">Department Name</label>
            <input type="text" id="dept-name-input" class="form-control" required maxlength="80" value="${escapeHtml(existingDept ? existingDept.department_name : '')}" placeholder="e.g., Stage Management" />
          </div>
          <div class="form-group">
            <label class="form-label" for="dept-desc-input">Description</label>
            <textarea id="dept-desc-input" class="form-control" placeholder="Responsibility of this department...">${escapeHtml(existingDept ? (existingDept.description || '') : '')}</textarea>
          </div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px;">
            <div class="form-group">
              <label class="form-label" for="dept-color-select">Theme Color</label>
              <select id="dept-color-select" class="form-control">${colorOpts}</select>
            </div>
            <div class="form-group">
              <label class="form-label" for="dept-icon-select">Icon</label>
              <select id="dept-icon-select" class="form-control">${iconOpts}</select>
            </div>
          </div>
        </form>
      `,
      footerButtons: [
        { label: 'Cancel', className: 'btn btn-secondary', onClick: ({ close }) => close() },
        {
          label: isEdit ? 'Save Changes' : 'Create Department',
          className: 'btn btn-primary',
          onClick: async ({ close }) => {
            const name = document.getElementById('dept-name-input').value.trim();
            const description = document.getElementById('dept-desc-input').value.trim();
            const color = document.getElementById('dept-color-select').value;
            const icon = document.getElementById('dept-icon-select').value;

            if (!name) {
              showToast('Department name is required.', 'error');
              return;
            }
            try {
              if (isEdit) {
                await apiFetch(`/api/departments/${existingDept.department_id}`, {
                  method: 'PUT',
                  body: JSON.stringify({ department_name: name, description, color, icon }),
                });
                showToast(`Updated department "${name}".`);
              } else {
                const res = await apiFetch('/api/departments', {
                  method: 'POST',
                  body: JSON.stringify({ department_name: name, description, color, icon }),
                });
                expandedState.set(res.department.department_id, true);
                showToast(`Added department "${name}".`);
              }
              close();
              await loadDepartments();
            } catch (err) {
              showToast(err.message, 'error');
            }
          },
        },
      ],
    });
  }

  function openActivityModal({ existingAct = null, preselectedDeptId = null } = {}) {
    if (departments.length === 0) {
      showToast('Create at least one department before adding an activity.', 'error');
      return;
    }
    const isEdit = Boolean(existingAct);
    const selectedDept = existingAct ? existingAct.department_id : (preselectedDeptId || departments[0].department_id);

    const deptOpts = departments.map(
      (d) => `<option value="${d.department_id}" ${Number(selectedDept) === Number(d.department_id) ? 'selected' : ''}>${escapeHtml(d.department_name)}</option>`
    ).join('');

    openModal({
      title: isEdit ? 'Edit / Reassign Activity' : 'Add Festival Activity',
      bodyHtml: `
        <form id="act-modal-form">
          <div class="form-group">
            <label class="form-label" for="act-name-input">Activity Name</label>
            <input type="text" id="act-name-input" class="form-control" required maxlength="120" value="${escapeHtml(existingAct ? existingAct.activity_name : '')}" placeholder="e.g., Main Stage Lighting Calibration" />
          </div>
          <div class="form-group">
            <label class="form-label" for="act-dept-select">Assigned Department</label>
            <select id="act-dept-select" class="form-control">${deptOpts}</select>
          </div>
          <div class="form-group">
            <label class="form-label" for="act-desc-input">Description</label>
            <textarea id="act-desc-input" class="form-control" placeholder="Details of this preparation activity...">${escapeHtml(existingAct ? (existingAct.description || '') : '')}</textarea>
          </div>
        </form>
      `,
      footerButtons: [
        { label: 'Cancel', className: 'btn btn-secondary', onClick: ({ close }) => close() },
        {
          label: isEdit ? 'Save Activity' : 'Add Activity',
          className: 'btn btn-primary',
          onClick: async ({ close }) => {
            const activity_name = document.getElementById('act-name-input').value.trim();
            const department_id = Number(document.getElementById('act-dept-select').value);
            const description = document.getElementById('act-desc-input').value.trim();

            if (!activity_name) {
              showToast('Activity name is required.', 'error');
              return;
            }
            try {
              if (isEdit) {
                await apiFetch(`/api/activities/${existingAct.activity_id}`, {
                  method: 'PUT',
                  body: JSON.stringify({ activity_name, department_id, description }),
                });
                showToast(`Updated "${activity_name}".`);
              } else {
                await apiFetch('/api/activities', {
                  method: 'POST',
                  body: JSON.stringify({ activity_name, department_id, description }),
                });
                expandedState.set(department_id, true);
                showToast(`Added "${activity_name}".`);
              }
              close();
              await loadDepartments();
            } catch (err) {
              showToast(err.message, 'error');
            }
          },
        },
      ],
    });
  }

  // Event delegation on container
  container.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    const action = btn.dataset.action;

    if (action === 'toggle-dept') {
      const id = Number(btn.dataset.deptId);
      const curr = expandedState.get(id) !== false;
      expandedState.set(id, !curr);
      render();
    } else if (action === 'edit-dept') {
      const id = Number(btn.dataset.deptId);
      const dept = departments.find((d) => d.department_id === id);
      if (dept) openDepartmentModal(dept);
    } else if (action === 'delete-dept') {
      const id = Number(btn.dataset.deptId);
      const dept = departments.find((d) => d.department_id === id);
      if (!dept) return;
      if ((dept.activities || []).length > 0) {
        showToast(
          `Cannot delete "${dept.department_name}" while it has ${dept.activities.length} assigned activities. Reassign or delete them first.`,
          'error'
        );
        return;
      }
      confirmDialog({
        title: 'Delete Empty Department',
        message: `Are you sure you want to delete "${dept.department_name}"?`,
        confirmLabel: 'Delete Department',
        onConfirm: async () => {
          try {
            await apiFetch(`/api/departments/${id}`, { method: 'DELETE' });
            showToast(`Deleted "${dept.department_name}".`);
            await loadDepartments();
          } catch (err) {
            showToast(err.message, 'error');
          }
        },
      });
    } else if (action === 'add-act-to-dept') {
      const deptId = Number(btn.dataset.deptId);
      openActivityModal({ preselectedDeptId: deptId });
    } else if (action === 'edit-act') {
      const actId = Number(btn.dataset.id);
      let found = null;
      departments.forEach((d) => {
        const match = (d.activities || []).find((a) => a.activity_id === actId);
        if (match) found = match;
      });
      if (found) openActivityModal({ existingAct: found });
    } else if (action === 'delete-act') {
      const actId = Number(btn.dataset.id);
      const actName = btn.dataset.name;
      confirmDialog({
        title: 'Delete Activity',
        message: `Delete "${actName}"? Any dependencies connected to this activity will also be removed.`,
        confirmLabel: 'Delete Activity',
        onConfirm: async () => {
          try {
            await apiFetch(`/api/activities/${actId}`, { method: 'DELETE' });
            showToast(`Deleted "${actName}".`);
            await loadDepartments();
          } catch (err) {
            showToast(err.message, 'error');
          }
        },
      });
    }
  });

  addDeptBtn.addEventListener('click', () => openDepartmentModal(null));
  addActBtn.addEventListener('click', () => openActivityModal());
  searchInput.addEventListener('input', render);

  expandAllBtn.addEventListener('click', () => {
    departments.forEach((d) => expandedState.set(d.department_id, true));
    render();
  });

  collapseAllBtn.addEventListener('click', () => {
    departments.forEach((d) => expandedState.set(d.department_id, false));
    render();
  });

  loadDepartments();
});
