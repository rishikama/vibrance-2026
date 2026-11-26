/**
 * VIBRANCE 2026 — Schedule History ("Previous Festival Plans")
 */

document.addEventListener('DOMContentLoaded', () => {
  const {
    apiFetch,
    escapeHtml,
    getDepartmentIconSvg,
    openModal,
    showToast,
  } = window.Vibrance;

  const historyGrid = document.getElementById('history-grid');

  async function loadHistory() {
    try {
      const data = await apiFetch('/api/schedule-history');
      const items = data.history || [];

      if (items.length === 0) {
        historyGrid.innerHTML = `
          <div class="empty-state" style="grid-column: 1 / -1;">
            <h3>No Festival Plans Generated Yet</h3>
            <p>Generate your first grouped schedule on the Festival Schedule page to record it here.</p>
            <a href="/schedule" class="btn btn-primary">Go to Festival Schedule</a>
          </div>
        `;
        return;
      }

      historyGrid.innerHTML = items.map((item) => {
        const isValid = item.schedule_status === 'VALID';
        const statusClass = isValid ? 'status-valid' : 'status-impossible';
        const preview = isValid
          ? (item.department_preview || []).join(' → ')
          : (item.conflict_reason || 'Conflicting dependency constraints detected');

        return `
          <article class="history-card">
            <div class="history-card-top">
              <span class="history-time tabular-nums">#${item.schedule_id} · ${escapeHtml(item.generated_at)} UTC</span>
              <span class="history-status ${statusClass}">${escapeHtml(item.schedule_status)}</span>
            </div>
            <div class="history-meta tabular-nums">
              ${item.department_count} ${item.department_count === 1 ? 'Department' : 'Departments'}
              <span class="sep" aria-hidden="true">·</span>
              ${item.activity_count} ${item.activity_count === 1 ? 'Activity' : 'Activities'}
            </div>
            <div class="history-preview">${escapeHtml(preview || 'No preview available')}</div>
            <div style="margin-top:auto; padding-top:8px; display:flex; gap:10px;">
              <button type="button" class="btn btn-secondary btn-sm" data-inspect-id="${item.schedule_id}">Inspect Plan</button>
              <a href="/schedule?history_id=${item.schedule_id}" class="btn btn-ghost btn-sm">Open Full Page</a>
            </div>
          </article>
        `;
      }).join('');
    } catch (err) {
      historyGrid.innerHTML = `<div class="empty-state"><h3>Error loading history</h3><p>${escapeHtml(err.message)}</p></div>`;
      showToast(err.message, 'error');
    }
  }

  async function inspectSchedule(scheduleId) {
    try {
      const data = await apiFetch(`/api/schedule-history/${scheduleId}`);
      let bodyHtml = '';

      if (data.status !== 'VALID') {
        const conflict = data.conflict_details || {};
        bodyHtml = `
          <div class="impossible-card" style="padding:24px;">
            <h3 class="impossible-heading" style="font-size:1.45rem;">IMPOSSIBLE &ndash; No valid festival schedule exists under the current dependency and department constraints.</h3>
            <p class="impossible-subtitle" style="font-size:0.96rem; margin-bottom:12px;">
              Departments depend on each other in a cycle, so their tasks cannot stay in uninterrupted blocks.
            </p>
            <p style="color:var(--text-secondary); font-size:0.92rem;">
              <strong>${escapeHtml(conflict.reason || 'Conflict')}:</strong> ${escapeHtml(conflict.message || '')}
            </p>
          </div>
        `;
      } else {
        const blocks = data.department_order || [];
        bodyHtml = `
          <div style="margin-bottom:16px; color:var(--text-secondary); font-size:0.9rem;">
            Generated at <span class="tabular-nums">${escapeHtml(data.generated_at)} UTC</span>
            <span class="sep" aria-hidden="true">·</span>
            ${blocks.length} uninterrupted department blocks
          </div>
          <div style="display:flex; flex-direction:column; gap:18px;">
            ${blocks.map((dept) => `
              <div class="schedule-dept-block" data-color="${escapeHtml(dept.color)}">
                <div class="schedule-block-header" style="padding:14px 18px;">
                  <div style="display:flex; align-items:center; gap:12px;">
                    <div class="dept-icon-box" style="width:36px;height:36px;">${getDepartmentIconSvg(dept.icon, 18)}</div>
                    <div>
                      <div class="schedule-block-kicker">DEPARTMENT ${String(dept.position).padStart(2, '0')}</div>
                      <h3 style="font-size:1.15rem;">${escapeHtml(dept.department_name)}</h3>
                    </div>
                  </div>
                  <span class="tabular-nums" style="font-size:0.84rem; color:var(--text-secondary);">${dept.activity_count} tasks</span>
                </div>
                <div class="schedule-block-body" style="padding:14px 18px;">
                  <div style="display:flex; flex-direction:column; gap:8px;">
                    ${(dept.activities || []).map((act) => `
                      <div style="display:flex; align-items:baseline; gap:10px; font-size:0.92rem;">
                        <span class="tabular-nums" style="color:var(--dept-color); font-weight:700;">${String(act.global_position).padStart(2, '0')}.</span>
                        <span>${escapeHtml(act.activity_name)}</span>
                      </div>
                    `).join('')}
                  </div>
                </div>
              </div>
            `).join('')}
          </div>
        `;
      }

      openModal({
        title: `Festival Plan #${data.schedule_id} (${data.status})`,
        bodyHtml,
        wide: true,
        footerButtons: [
          { label: 'Close', className: 'btn btn-secondary', onClick: ({ close }) => close() },
        ],
      });
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  historyGrid.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-inspect-id]');
    if (!btn) return;
    inspectSchedule(Number(btn.dataset.inspectId));
  });

  loadHistory();
});
