/**
 * VIBRANCE 2026 — THE GRAND FESTIVAL PLAN (Dynamic Schedule Renderer)
 */

document.addEventListener('DOMContentLoaded', () => {
  const {
    apiFetch,
    escapeHtml,
    getDepartmentIconSvg,
    showToast,
  } = window.Vibrance;

  const generateBtn = document.getElementById('generate-schedule-btn');
  const loadingBox = document.getElementById('schedule-loading');
  const loadingMsg = document.getElementById('loading-stage-msg');
  const initialPrompt = document.getElementById('schedule-initial-prompt');
  const resultRoot = document.getElementById('schedule-result-root');
  const backToTopWrap = document.getElementById('back-to-top-wrap');

  const LOADING_MESSAGES = [
    'Gathering department activities...',
    'Analyzing task dependencies...',
    'Checking department constraints...',
    'Creating the festival sequence...',
  ];

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  async function runGenerationFlow() {
    generateBtn.disabled = true;
    initialPrompt.hidden = true;
    resultRoot.hidden = true;
    backToTopWrap.hidden = true;
    loadingBox.hidden = false;

    let msgIdx = 0;
    loadingMsg.textContent = LOADING_MESSAGES[0];
    const msgTimer = setInterval(() => {
      msgIdx = (msgIdx + 1) % LOADING_MESSAGES.length;
      loadingMsg.textContent = LOADING_MESSAGES[msgIdx];
    }, 360);

    try {
      // Fetch live database entities and execute backend scheduling engine
      const [deptsRes, actsRes, depsRes] = await Promise.all([
        apiFetch('/api/departments'),
        apiFetch('/api/activities'),
        apiFetch('/api/dependencies'),
      ]);

      const scheduleRes = await apiFetch('/api/generate-schedule', {
        method: 'POST',
        body: JSON.stringify({
          departments: deptsRes.departments || [],
          activities: actsRes.activities || [],
          dependencies: depsRes.dependencies || [],
        }),
      });

      await sleep(550);
      clearInterval(msgTimer);
      loadingBox.hidden = true;
      renderScheduleResult(scheduleRes);
      if (scheduleRes.status === 'VALID') {
        showToast('Festival schedule generated and saved to history.');
      } else {
        showToast('Constraints are IMPOSSIBLE to satisfy.', 'error');
      }
    } catch (err) {
      clearInterval(msgTimer);
      loadingBox.hidden = true;
      initialPrompt.hidden = false;
      showToast(err.message, 'error');
    } finally {
      generateBtn.disabled = false;
    }
  }

  function renderScheduleResult(data) {
    resultRoot.hidden = false;

    if (data.status !== 'VALID') {
      const conflict = data.conflict_details || {};
      const stepsHtml = (conflict.cycle_steps || []).map((s) => `
        <li>
          <strong>${escapeHtml(s.from_activity)}</strong> (${escapeHtml(s.from_department)})
          &rarr;
          <strong>${escapeHtml(s.to_activity)}</strong> (${escapeHtml(s.to_department)})
        </li>
      `).join('');

      resultRoot.innerHTML = `
        <section class="impossible-card" role="alert">
          <h2 class="impossible-heading">IMPOSSIBLE &ndash; No valid festival schedule exists under the current dependency and department constraints.</h2>
          <p class="impossible-subtitle">
            Departments depend on each other in a cycle, so their tasks cannot stay in uninterrupted blocks.
          </p>
          <div class="conflict-box">
            <div class="conflict-title">
              ${escapeHtml(conflict.reason || 'Scheduling Conflict')}
            </div>
            <p style="margin-top:6px; color:var(--text-secondary);">
              ${escapeHtml(conflict.message || 'Conflicting dependency constraints prevent grouping departments without splitting them.')}
            </p>
            ${stepsHtml ? `<ul class="conflict-steps">${stepsHtml}</ul>` : ''}
          </div>
          <div style="display:flex; flex-wrap:wrap; gap:12px;">
            <a href="/dependencies" class="btn btn-primary">Modify Dependencies</a>
            <button type="button" class="btn btn-secondary" id="inline-restore-sample-btn">Restore Valid Sample Festival</button>
            <a href="/history" class="btn btn-ghost">View Schedule History</a>
          </div>
        </section>
      `;
      const restoreBtn = document.getElementById('inline-restore-sample-btn');
      if (restoreBtn) {
        restoreBtn.addEventListener('click', () => runPresetFlow('/api/presets/sample', 'Sample Festival restored with VALID schedule.'));
      }
      backToTopWrap.hidden = true;
      return;
    }

    const deptBlocks = data.department_order || [];
    const explanations = data.explanations || [];
    const summary = data.summary || {};

    // A. Department Sequence Overview
    const seqOverviewHtml = deptBlocks.map((dept, idx) => {
      const arrow = idx < deptBlocks.length - 1
        ? `<span class="seq-arrow" aria-hidden="true">&rarr;</span>`
        : '';
      const countText = `${dept.activity_count} ${dept.activity_count === 1 ? 'activity' : 'activities'}`;
      return `
        <button type="button" class="seq-dept-card" data-color="${escapeHtml(dept.color)}" data-scroll-target="schedule-dept-${dept.department_id}">
          <span class="seq-pos">${String(dept.position).padStart(2, '0')}</span>
          <div class="dept-icon-box" style="width:36px;height:36px;">${getDepartmentIconSvg(dept.icon, 18)}</div>
          <div class="seq-info">
            <span class="seq-name">${escapeHtml(dept.department_name)}</span>
            <span class="seq-count">${escapeHtml(countText)}</span>
          </div>
        </button>
        ${arrow}
      `;
    }).join('');

    // B. Detailed Department-Wise Schedule Blocks
    const blocksHtml = deptBlocks.map((dept) => {
      const acts = dept.activities || [];
      const actsHtml = acts.length
        ? acts.map((act) => {
            const prereqs = act.prerequisites || [];
            const prereqsHtml = prereqs.length
              ? `
                <div class="task-deps-block">
                  <div class="task-deps-label">Depends on:</div>
                  ${prereqs.map((p) => `
                    <div class="task-dep-line ${p.is_cross_department ? 'is-cross' : ''}">
                      <span aria-hidden="true">&larr;</span>
                      <span><strong>${escapeHtml(p.activity_name)}</strong></span>
                      <span style="color:var(--text-muted);">(${escapeHtml(p.department_name)}${p.is_cross_department ? ' · Cross-Department' : ''})</span>
                    </div>
                  `).join('')}
                </div>
              `
              : `
                <div class="task-deps-block">
                  <div class="task-deps-label" style="color:var(--text-muted);">No prerequisites — ready to begin within this department block</div>
                </div>
              `;

            return `
              <div class="schedule-task-card">
                <div class="task-seq-num">${String(act.global_position).padStart(2, '0')}</div>
                <div>
                  <div class="task-body-title">${escapeHtml(act.activity_name)}</div>
                  ${act.description ? `<div class="task-body-desc">${escapeHtml(act.description)}</div>` : ''}
                  ${prereqsHtml}
                </div>
              </div>
            `;
          }).join('')
        : `<p style="color:var(--text-muted);">No activities assigned to this department.</p>`;

      return `
        <section class="schedule-dept-block" id="schedule-dept-${dept.department_id}" data-color="${escapeHtml(dept.color)}">
          <div class="schedule-block-header">
            <div style="display:flex; align-items:center; gap:16px;">
              <div class="dept-icon-box" style="width:50px;height:50px;">${getDepartmentIconSvg(dept.icon, 24)}</div>
              <div>
                <div class="schedule-block-kicker">DEPARTMENT ${String(dept.position).padStart(2, '0')} · UNINTERRUPTED BLOCK</div>
                <h3 class="schedule-block-title">${escapeHtml(dept.department_name)}</h3>
                ${dept.description ? `<p class="schedule-block-desc">${escapeHtml(dept.description)}</p>` : ''}
              </div>
            </div>
            <div class="tabular-nums" style="color:var(--text-secondary); font-weight:600; font-size:0.9rem;">
              ${dept.activity_count} ${dept.activity_count === 1 ? 'Activity' : 'Activities'}
            </div>
          </div>
          <div class="schedule-block-body">
            <div class="schedule-task-timeline">
              ${actsHtml}
            </div>
          </div>
        </section>
      `;
    }).join('');

    // E. WHY THIS ORDER?
    const explanationsHtml = explanations.length
      ? explanations.map((exp) => `
          <div class="explanation-item">
            <div class="explanation-route">
              ${String(exp.from_position).padStart(2, '0')} ${escapeHtml(exp.from_department)}
              &rarr;
              ${String(exp.to_position).padStart(2, '0')} ${escapeHtml(exp.to_department)}
            </div>
            <p class="explanation-text">${escapeHtml(exp.explanation)}</p>
          </div>
        `).join('')
      : `<p style="color:var(--text-secondary);">No cross-department dependencies exist in the current graph, so any department block order satisfies all constraints.</p>`;

    resultRoot.innerHTML = `
      <!-- Validation Summary Bar -->
      <section class="surface-card" style="margin-bottom:28px; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:16px;">
        <div>
          <div class="status-valid" style="font-family:var(--font-display); font-size:1.25rem; font-weight:700;">VALID SCHEDULE</div>
          <div style="font-size:0.88rem; color:var(--text-secondary); margin-top:4px;">
            All ${summary.total_activities || 0} activities scheduled across ${summary.total_departments || 0} uninterrupted department blocks with ${summary.total_dependencies || 0} verified dependency constraints.
          </div>
        </div>
        <div class="tabular-nums" style="font-size:0.84rem; color:var(--text-muted);">
          ${data.generated_at ? `Generated: ${escapeHtml(data.generated_at)} UTC` : ''}
        </div>
      </section>

      <!-- A. Department Sequence Overview -->
      <section class="section-block">
        <div class="section-head">
          <div>
            <h2 class="section-title">Department Sequence Overview</h2>
            <p class="section-desc">Click any department card below to jump directly to its detailed schedule block.</p>
          </div>
        </div>
        <div class="dept-sequence-flow" id="dept-sequence-flow">
          ${seqOverviewHtml}
        </div>
      </section>

      <!-- B. Detailed Department-Wise Schedule -->
      <section class="section-block">
        <div class="section-head">
          <div>
            <h2 class="section-title">Detailed Department-Wise Schedule</h2>
            <p class="section-desc">Each department executes its complete sequence in a single continuous block.</p>
          </div>
        </div>
        <div class="schedule-blocks-stack">
          ${blocksHtml}
        </div>
      </section>

      <!-- E. WHY THIS ORDER? -->
      <section class="section-block">
        <div class="section-head">
          <div>
            <h2 class="section-title">WHY THIS ORDER?</h2>
            <p class="section-desc">Ordering justifications derived directly from cross-department activity dependencies.</p>
          </div>
        </div>
        <div class="surface-card">
          <div class="explanations-list">
            ${explanationsHtml}
          </div>
        </div>
      </section>
    `;

    resultRoot.querySelectorAll('[data-scroll-target]').forEach((card) => {
      card.addEventListener('click', () => {
        const target = document.getElementById(card.dataset.scrollTarget);
        if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });

    backToTopWrap.hidden = false;
  }

  async function runPresetFlow(endpoint, successMsg) {
    generateBtn.disabled = true;
    initialPrompt.hidden = true;
    resultRoot.hidden = true;
    backToTopWrap.hidden = true;
    loadingBox.hidden = false;
    loadingMsg.textContent = 'Checking department constraints...';
    try {
      const res = await apiFetch(endpoint, { method: 'POST' });
      await sleep(320);
      loadingBox.hidden = true;
      renderScheduleResult(res);
      showToast(successMsg, res.status === 'VALID' ? 'success' : 'error');
    } catch (err) {
      loadingBox.hidden = true;
      initialPrompt.hidden = false;
      showToast(err.message, 'error');
    } finally {
      generateBtn.disabled = false;
    }
  }

  generateBtn.addEventListener('click', runGenerationFlow);

  const loadSampleBtn = document.getElementById('schedule-load-sample-btn');
  const loadImpBtn = document.getElementById('schedule-load-impossible-btn');
  if (loadSampleBtn) {
    loadSampleBtn.addEventListener('click', () =>
      runPresetFlow('/api/presets/sample', 'Sample Festival loaded and VALID schedule generated.')
    );
  }
  if (loadImpBtn) {
    loadImpBtn.addEventListener('click', () =>
      runPresetFlow('/api/presets/impossible', 'Impossible group-level cycle loaded.')
    );
  }

  // Support loading a saved historical schedule via ?history_id=<id>
  const params = new URLSearchParams(window.location.search);
  const historyId = params.get('history_id');
  if (historyId) {
    initialPrompt.hidden = true;
    loadingBox.hidden = false;
    loadingMsg.textContent = 'Loading saved festival plan...';
    apiFetch(`/api/schedule-history/${encodeURIComponent(historyId)}`)
      .then((res) => {
        loadingBox.hidden = true;
        renderScheduleResult(res);
      })
      .catch((err) => {
        loadingBox.hidden = true;
        initialPrompt.hidden = false;
        showToast(err.message, 'error');
      });
  }
});
