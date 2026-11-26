/**
 * VIBRANCE 2026 — Activity Dependencies & Visual Directional Graph
 */

document.addEventListener('DOMContentLoaded', () => {
  const {
    apiFetch,
    escapeHtml,
    getDeptHex,
    confirmDialog,
    showToast,
  } = window.Vibrance;

  const prereqSelect = document.getElementById('prereq-select');
  const dependentSelect = document.getElementById('dependent-select');
  const addForm = document.getElementById('add-dependency-form');
  const graphContainer = document.getElementById('dependency-graph-container');
  const depListEl = document.getElementById('dependencies-list');
  const countLabel = document.getElementById('dep-count-label');
  const searchInput = document.getElementById('dep-search-input');
  const resetFocusBtn = document.getElementById('reset-graph-focus-btn');
  const filterBtns = document.querySelectorAll('[data-filter]');

  let departments = [];
  let activities = [];
  let dependencies = [];
  let activeFilter = 'all';
  let focusedNodeId = null;

  async function loadAll() {
    try {
      const [deptRes, actRes, depRes] = await Promise.all([
        apiFetch('/api/departments'),
        apiFetch('/api/activities'),
        apiFetch('/api/dependencies'),
      ]);
      departments = deptRes.departments || [];
      activities = actRes.activities || [];
      dependencies = depRes.dependencies || [];

      populateDropdowns();
      renderGraph();
      renderList();
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  function populateDropdowns() {
    const grouped = new Map();
    departments.forEach((d) => grouped.set(d.department_id, { dept: d, acts: [] }));
    activities.forEach((a) => {
      if (grouped.has(a.department_id)) {
        grouped.get(a.department_id).acts.push(a);
      }
    });

    let optionsHtml = `<option value="">Select activity...</option>`;
    grouped.forEach(({ dept, acts }) => {
      if (acts.length === 0) return;
      optionsHtml += `<optgroup label="${escapeHtml(dept.department_name)}">`;
      acts.forEach((a) => {
        optionsHtml += `<option value="${a.activity_id}">${escapeHtml(a.activity_name)} (${escapeHtml(dept.department_name)})</option>`;
      });
      optionsHtml += `</optgroup>`;
    });

    const prevPrereq = prereqSelect.value;
    const prevDep = dependentSelect.value;
    prereqSelect.innerHTML = optionsHtml;
    dependentSelect.innerHTML = optionsHtml;
    if (prevPrereq) prereqSelect.value = prevPrereq;
    if (prevDep) dependentSelect.value = prevDep;
  }

  function renderGraph() {
    if (activities.length === 0) {
      graphContainer.innerHTML = `<p style="color:var(--text-muted); padding:24px; text-align:center;">No activities available to visualize.</p>`;
      return;
    }

    // Group nodes by department into clean horizontal columns
    const deptGroups = departments
      .map((d) => ({
        dept: d,
        acts: activities.filter((a) => a.department_id === d.department_id),
      }))
      .filter((g) => g.acts.length > 0);

    const colWidth = 230;
    const colGap = 36;
    const cardW = 200;
    const cardH = 48;
    const rowGap = 20;
    const headerH = 54;
    const padX = 20;
    const padY = 20;

    const maxRows = Math.max(1, ...deptGroups.map((g) => g.acts.length));
    const svgW = Math.max(760, padX * 2 + deptGroups.length * colWidth + Math.max(0, deptGroups.length - 1) * colGap);
    const svgH = Math.max(320, padY * 2 + headerH + maxRows * (cardH + rowGap) + 20);

    const nodePositions = new Map();
    deptGroups.forEach((group, colIdx) => {
      const colX = padX + colIdx * (colWidth + colGap);
      group.acts.forEach((act, rowIdx) => {
        const x = colX + (colWidth - cardW) / 2;
        const y = padY + headerH + rowIdx * (cardH + rowGap);
        nodePositions.set(act.activity_id, { x, y, w: cardW, h: cardH, act, dept: group.dept });
      });
    });

    // Connected set when user focuses a node
    const connectedEdges = new Set();
    const connectedNodes = new Set();
    if (focusedNodeId !== null) {
      connectedNodes.add(focusedNodeId);
      dependencies.forEach((dep) => {
        if (dep.prerequisite_activity_id === focusedNodeId || dep.dependent_activity_id === focusedNodeId) {
          connectedEdges.add(dep.dependency_id);
          connectedNodes.add(dep.prerequisite_activity_id);
          connectedNodes.add(dep.dependent_activity_id);
        }
      });
    }

    const styles = getComputedStyle(document.documentElement);
    const colBg = styles.getPropertyValue('--graph-col-bg').trim() || '#ffffff';
    const nodeBg = styles.getPropertyValue('--graph-node-bg').trim() || '#f8fafc';
    const nodeActiveBg = styles.getPropertyValue('--graph-node-active').trim() || '#eff6ff';
    const nodeText = styles.getPropertyValue('--graph-node-text').trim() || '#0f172a';
    const edgeSame = styles.getPropertyValue('--graph-edge-same').trim() || '#64748b';
    const edgeCross = styles.getPropertyValue('--graph-edge-cross').trim() || '#2563eb';
    const dimColor = 'rgba(15, 23, 42, 0.18)';

    let svg = `<svg width="${svgW}" height="${svgH}" viewBox="0 0 ${svgW} ${svgH}" role="img" aria-label="Activity dependency directional graph">`;
    svg += `
      <defs>
        <marker id="arrow-same" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="${edgeSame}" />
        </marker>
        <marker id="arrow-cross" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="${edgeCross}" />
        </marker>
        <marker id="arrow-dim" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="${dimColor}" />
        </marker>
      </defs>
    `;

    // Department column backgrounds
    deptGroups.forEach((group, colIdx) => {
      const colX = padX + colIdx * (colWidth + colGap);
      const colColor = getDeptHex(group.dept.color);
      const colHeight = headerH + group.acts.length * (cardH + rowGap) + 8;
      svg += `
        <g>
          <rect x="${colX}" y="${padY}" width="${colWidth}" height="${colHeight}" rx="14"
            fill="${colBg}" stroke="${colColor}" stroke-opacity="0.45" stroke-width="1" />
          <text x="${colX + 14}" y="${padY + 28}" fill="${colColor}" font-family="Plus Jakarta Sans, sans-serif" font-size="13" font-weight="700">
            ${escapeHtml(group.dept.department_name)}
          </text>
        </g>
      `;
    });

    // Draw edges
    dependencies.forEach((dep, idx) => {
      const p1 = nodePositions.get(dep.prerequisite_activity_id);
      const p2 = nodePositions.get(dep.dependent_activity_id);
      if (!p1 || !p2) return;

      const isCross = dep.is_cross_department;
      const isHighlighted = focusedNodeId === null || connectedEdges.has(dep.dependency_id);

      let stroke = isCross ? edgeCross : edgeSame;
      let marker = isCross ? 'url(#arrow-cross)' : 'url(#arrow-same)';
      let opacity = isHighlighted ? (isCross ? '0.92' : '0.78') : '0.14';
      if (!isHighlighted) marker = 'url(#arrow-dim)';

      let pathD = '';
      if (!isCross) {
        const sx = p1.x + p1.w;
        const sy = p1.y + p1.h / 2;
        const tx = p2.x + p2.w;
        const ty = p2.y + p2.h / 2;
        const curveOffset = 18 + (idx % 3) * 8;
        pathD = `M ${sx} ${sy} C ${sx + curveOffset} ${sy}, ${tx + curveOffset} ${ty}, ${tx + 2} ${ty}`;
      } else {
        const goingRight = p2.x > p1.x;
        const sx = goingRight ? p1.x + p1.w : p1.x;
        const sy = p1.y + p1.h / 2;
        const tx = goingRight ? p2.x : p2.x + p2.w;
        const ty = p2.y + p2.h / 2;
        const midX = (sx + tx) / 2;
        const arch = ((idx % 4) - 1.5) * 14;
        pathD = `M ${sx} ${sy} C ${midX} ${sy + arch}, ${midX} ${ty + arch}, ${tx} ${ty}`;
      }

      svg += `
        <path d="${pathD}" fill="none" stroke="${stroke}" stroke-opacity="${opacity}"
          stroke-width="${isHighlighted && focusedNodeId !== null ? 2.4 : 1.7}"
          ${isCross ? 'stroke-dasharray="5 4"' : ''}
          marker-end="${marker}" />
      `;
    });

    // Draw activity nodes
    nodePositions.forEach(({ x, y, w, h, act, dept }) => {
      const colColor = getDeptHex(dept.color);
      const isActive = focusedNodeId === act.activity_id;
      const isNodeHighlighted = focusedNodeId === null || connectedNodes.has(act.activity_id);
      const opacity = isNodeHighlighted ? '1' : '0.28';
      const label = act.activity_name.length > 25 ? act.activity_name.slice(0, 23) + '…' : act.activity_name;

      svg += `
        <g class="graph-node" data-node-id="${act.activity_id}" style="cursor:pointer; opacity:${opacity};">
          <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="9"
            fill="${isActive ? nodeActiveBg : nodeBg}"
            stroke="${isActive ? edgeCross : colColor}"
            stroke-width="${isActive ? '2' : '1.3'}" />
          <text x="${x + 12}" y="${y + 28}" fill="${nodeText}" font-family="Plus Jakarta Sans, sans-serif" font-size="12" font-weight="600">
            ${escapeHtml(label)}
          </text>
          <title>${escapeHtml(act.activity_name)} (${escapeHtml(dept.department_name)})</title>
        </g>
      `;
    });

    svg += `</svg>`;
    graphContainer.innerHTML = svg;

    graphContainer.querySelectorAll('.graph-node').forEach((nodeEl) => {
      nodeEl.addEventListener('click', () => {
        const nid = Number(nodeEl.dataset.nodeId);
        focusedNodeId = focusedNodeId === nid ? null : nid;
        renderGraph();
      });
    });
  }

  function renderList() {
    const q = (searchInput.value || '').trim().toLowerCase();
    const filtered = dependencies.filter((d) => {
      if (activeFilter === 'cross' && !d.is_cross_department) return false;
      if (activeFilter === 'same' && d.is_cross_department) return false;
      if (!q) return true;
      return (
        d.prerequisite_name.toLowerCase().includes(q) ||
        d.dependent_name.toLowerCase().includes(q) ||
        d.prerequisite_department_name.toLowerCase().includes(q) ||
        d.dependent_department_name.toLowerCase().includes(q)
      );
    });

    countLabel.textContent = `${filtered.length} ${filtered.length === 1 ? 'dependency' : 'dependencies'}`;

    if (filtered.length === 0) {
      depListEl.innerHTML = `
        <div class="empty-state" style="margin-top:12px;">
          <h3>No dependencies found</h3>
          <p>Use the form above to connect a prerequisite activity to a dependent activity.</p>
        </div>
      `;
      return;
    }

    depListEl.innerHTML = filtered.map((dep) => `
      <div class="dep-item">
        <div class="dep-chain">
          <div class="dep-node-text">
            <span class="dep-act-name">${escapeHtml(dep.prerequisite_name)}</span>
            <span class="dep-dept-sub" data-color="${escapeHtml(dep.prerequisite_department_color)}">${escapeHtml(dep.prerequisite_department_name)}</span>
          </div>
          <span class="dep-arrow-icon" aria-hidden="true">&rarr;</span>
          <div class="dep-node-text">
            <span class="dep-act-name">${escapeHtml(dep.dependent_name)}</span>
            <span class="dep-dept-sub" data-color="${escapeHtml(dep.dependent_department_color)}">${escapeHtml(dep.dependent_department_name)}</span>
          </div>
        </div>
        <div style="display:flex; align-items:center; gap:14px;">
          <span class="dep-type-label ${dep.is_cross_department ? 'is-cross' : ''}">
            ${dep.is_cross_department ? 'Cross-Department' : 'Within Department'}
          </span>
          <button type="button" class="btn btn-danger btn-sm" data-delete-dep="${dep.dependency_id}">Remove</button>
        </div>
      </div>
    `).join('');
  }

  addForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const prereqId = Number(prereqSelect.value);
    const depId = Number(dependentSelect.value);

    if (!prereqId || !depId) {
      showToast('Please select both a prerequisite activity and a dependent activity.', 'error');
      return;
    }
    if (prereqId === depId) {
      showToast('Self-dependency is not allowed: choose two different activities.', 'error');
      return;
    }

    try {
      await apiFetch('/api/dependencies', {
        method: 'POST',
        body: JSON.stringify({
          prerequisite_activity_id: prereqId,
          dependent_activity_id: depId,
        }),
      });
      showToast('Dependency relationship saved.');
      prereqSelect.value = '';
      dependentSelect.value = '';
      await loadAll();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  depListEl.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-delete-dep]');
    if (!btn) return;
    const id = Number(btn.dataset.deleteDep);
    const item = dependencies.find((d) => d.dependency_id === id);
    if (!item) return;

    confirmDialog({
      title: 'Remove Dependency',
      message: `Remove dependency "${item.prerequisite_name} -> ${item.dependent_name}"?`,
      confirmLabel: 'Remove',
      onConfirm: async () => {
        try {
          await apiFetch(`/api/dependencies/${id}`, { method: 'DELETE' });
          showToast('Dependency removed.');
          await loadAll();
        } catch (err) {
          showToast(err.message, 'error');
        }
      },
    });
  });

  filterBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      filterBtns.forEach((b) => b.classList.remove('is-active'));
      btn.classList.add('is-active');
      activeFilter = btn.dataset.filter;
      renderList();
    });
  });

  searchInput.addEventListener('input', renderList);
  resetFocusBtn.addEventListener('click', () => {
    focusedNodeId = null;
    renderGraph();
  });

  const depSampleBtn = document.getElementById('dep-load-sample-btn');
  const depImpossibleBtn = document.getElementById('dep-load-impossible-btn');
  if (depSampleBtn) {
    depSampleBtn.addEventListener('click', async () => {
      try {
        await apiFetch('/api/presets/sample', { method: 'POST' });
        showToast('Sample Festival dependencies restored.');
        await loadAll();
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  }
  if (depImpossibleBtn) {
    depImpossibleBtn.addEventListener('click', async () => {
      try {
        await apiFetch('/api/presets/impossible', { method: 'POST' });
        showToast('Impossible Example loaded (Stage Management <-> Sound & Lighting cycle).', 'error');
        await loadAll();
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  }

  loadAll();
});
