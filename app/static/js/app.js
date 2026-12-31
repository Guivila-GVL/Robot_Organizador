// ==========================================================================
// ROBOT ORGANIZADOR 2026 - APPLICATION CONTROLLER (ES6+ Vanilla JS)
// ==========================================================================

const state = {
  projects: [],
  activeProjectId: null,
  tasks: [],
  notes: [],
  notesSubfilter: 'active',
  editingNoteId: null,
  currentFilter: 'in_progress',
  services: [],
  settings: {}
};

// DOM Elements
const projectsListEl = document.getElementById('projectsList');
const projectCountEl = document.getElementById('projectCount');
const projectSearchEl = document.getElementById('projectSearch');
const dockItemsEl = document.getElementById('dockItems');
const tasksContainerEl = document.getElementById('tasksContainer');
const notesContainerEl = document.getElementById('notesContainer');
const notesListEl = document.getElementById('notesList');

// Banner Elements
const bannerIconEl = document.getElementById('bannerIcon');
const bannerNameEl = document.getElementById('bannerName');
const bannerCategoryEl = document.getElementById('bannerCategory');
const bannerDescEl = document.getElementById('bannerDesc');
const bannerFolderEl = document.getElementById('bannerFolder');
const bannerUrlLinkEl = document.getElementById('bannerUrlLink');
const bannerNotebookLinkEl = document.getElementById('bannerNotebookLink');
const bannerProgressCircleEl = document.getElementById('bannerProgressCircle');
const bannerProgressTextEl = document.getElementById('bannerProgressText');
const statCompletedEl = document.getElementById('statCompleted');
const statTotalEl = document.getElementById('statTotal');

// Filter count elements
const countAllEl = document.getElementById('countAll');
const countPendingEl = document.getElementById('countPending');
const countInProgressEl = document.getElementById('countInProgress');
const countCompletedEl = document.getElementById('countCompleted');
const countNotesEl = document.getElementById('countNotes');

// Modals
const taskModal = document.getElementById('taskModal');
const checkModal = document.getElementById('checkModal');
const settingsModal = document.getElementById('settingsModal');

// Init
document.addEventListener('DOMContentLoaded', () => {
  initEventListeners();
  loadServices();
  loadWatchdogStatus();
  refreshGlobalQueueBadge();
  loadProjects().then(() => {
    // Select first project by default
    if (state.projects.length > 0) {
      selectProject(state.projects[0].id);
    }
  });

  // Service & Watchdog polling every 8s + live activity console polling
  updateActivityConsole();
  refreshGlobalQueueBadge();
  setInterval(updateActivityConsole, 1800);

  setInterval(() => {
    loadServices();
    loadWatchdogStatus();
    refreshGlobalQueueBadge();

    const gqModal = document.getElementById('globalQueueModal');
    if (gqModal && gqModal.classList.contains('open')) {
      loadGlobalQueueModal();
    }

    const activeTag = document.activeElement ? document.activeElement.tagName : '';
    const isTyping = ['INPUT', 'TEXTAREA', 'SELECT'].includes(activeTag);
    const hasModalOpen = document.querySelector('.modal-overlay.open') !== null;
    if (!isTyping && !hasModalOpen && state.activeProjectId) {
      loadTasks(state.activeProjectId, true);
      loadProjects();
    }
  }, 8000);
});

function initEventListeners() {
  // Search
  projectSearchEl.addEventListener('input', (e) => {
    renderProjectsList(e.target.value.toLowerCase());
  });

  // Filter tabs
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      state.currentFilter = btn.dataset.filter;
      if (state.currentFilter === 'notes') {
        showNotesView();
        if (state.activeProjectId) {
          loadProjectNotes(state.activeProjectId);
        }
      } else {
        showTasksView();
        renderTasksList();
        if (state.activeProjectId) {
          loadTasks(state.activeProjectId, true);
        }
      }
    });
  });

  // Quick Note keyboard shortcut (Ctrl+Enter)
  const quickNoteInput = document.getElementById('quickNoteInput');
  if (quickNoteInput) {
    quickNoteInput.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        saveQuickNote();
      }
    });
  }

  // Copy All Queue button
  const btnCopyQueue = document.getElementById('btnCopyAllQueue');
  if (btnCopyQueue) {
    btnCopyQueue.addEventListener('click', copyAllLaunchedQueue);
  }

  // Progress Modal listeners
  const progressRange = document.getElementById('progressRange');
  if (progressRange) {
    progressRange.addEventListener('input', (e) => {
      document.getElementById('progressPctLabel').textContent = `${e.target.value}%`;
    });
  }
  const btnSaveProgress = document.getElementById('btnSaveProgress');
  if (btnSaveProgress) {
    btnSaveProgress.addEventListener('click', saveTaskProgress);
  }

  // Top buttons
  const btnCmdMon = document.getElementById('btnOpenCmdMonitor');
  if (btnCmdMon) btnCmdMon.addEventListener('click', openCmdMonitorModal);
  const btnGlobalQ = document.getElementById('btnOpenGlobalQueue');
  if (btnGlobalQ) btnGlobalQ.addEventListener('click', openGlobalQueueModal);
  const btnCopyGlobalSeq = document.getElementById('btnCopyGlobalSequence');
  if (btnCopyGlobalSeq) btnCopyGlobalSeq.addEventListener('click', copyGlobalQueueSequence);
  const btnRunGQ = document.getElementById('btnRunGlobalQueue');
  if (btnRunGQ) btnRunGQ.addEventListener('click', runGlobalQueueNow);
  const btnStopGQ = document.getElementById('btnStopGlobalQueue');
  if (btnStopGQ) btnStopGQ.addEventListener('click', stopGlobalQueueNow);

  document.getElementById('btnOpenAllServices').addEventListener('click', openAllServices);
  document.getElementById('btnTestTelegram').addEventListener('click', testTelegram);
  document.getElementById('btnRescan').addEventListener('click', rescanProjects);
  document.getElementById('btnOpenSettings').addEventListener('click', openSettingsModal);

  // New task
  document.getElementById('btnNewTask').addEventListener('click', () => openTaskModal());
  document.getElementById('btnSaveTask').addEventListener('click', saveTask);

  // Launch task modal
  const btnConfirmLaunch = document.getElementById('btnConfirmLaunch');
  if (btnConfirmLaunch) {
    btnConfirmLaunch.addEventListener('click', confirmLaunchTask);
  }
  const btnReevaluateModel = document.getElementById('btnReevaluateModel');
  if (btnReevaluateModel) {
    btnReevaluateModel.addEventListener('click', () => {
      _launchModelManuallyChanged = false;
      reevaluateLaunchModel();
    });
  }
  const launchModelSelect = document.getElementById('launchTaskModel');
  if (launchModelSelect) {
    launchModelSelect.addEventListener('change', (e) => {
      _launchModelManuallyChanged = Boolean(e.target.value && e.target.value !== 'auto');
    });
  }
  ['launchTaskTitle', 'launchTaskPrompt', 'launchTaskValidation', 'launchTaskPriority', 'launchTaskMilestoneType', 'launchTaskEngineMode'].forEach(fid => {
    const el = document.getElementById(fid);
    if (el) {
      el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', scheduleLaunchModelAutoRefresh);
    }
  });

  // Form Task Modal live motor analysis
  const formModelSelectEl = document.getElementById('formTaskModel');
  if (formModelSelectEl) {
    formModelSelectEl.addEventListener('change', (e) => {
      _formModelManuallyChanged = Boolean(e.target.value && e.target.value !== 'auto');
    });
  }
  ['formTitle', 'formDescription', 'formValidation', 'formPriority', 'formMilestoneType', 'formTaskEngineMode'].forEach(fid => {
    const el = document.getElementById(fid);
    if (el) {
      el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', scheduleFormModelAutoRefresh);
    }
  });

  // Smart Quick Task
  const smartInput = document.getElementById('smartTaskInput');
  const btnSmart = document.getElementById('btnSmartCreateTask');
  const btnSmartLaunch = document.getElementById('btnSmartCreateAndLaunch');
  const quickModelSelect = document.getElementById('quickTaskModelSelect');
  if (quickModelSelect) {
    quickModelSelect.addEventListener('change', (e) => {
      _quickModelManuallyChanged = Boolean(e.target.value);
    });
  }
  if (smartInput && btnSmart) {
    btnSmart.addEventListener('click', () => createSmartTask(false));
    if (btnSmartLaunch) {
      btnSmartLaunch.addEventListener('click', () => createSmartTask(true));
    }
    smartInput.addEventListener('input', scheduleQuickMotorPreview);
    smartInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        createSmartTask(false);
      }
    });
  }

  // Voice Dictation
  const btnVoice = document.getElementById('btnVoiceInput');
  if (btnVoice) {
    btnVoice.addEventListener('click', startVoiceDictation);
  }

  // Decomposition Modal
  const btnDecompCreate = document.getElementById('btnDecompCreateSubtasks');
  if (btnDecompCreate) {
    btnDecompCreate.addEventListener('click', submitDecompositionCreate);
  }
  const btnDecompSingle = document.getElementById('btnDecompSingleTask');
  if (btnDecompSingle) {
    btnDecompSingle.addEventListener('click', async () => {
      closeModal('decompositionModal');
      if (currentDecompositionContext.originalPrompt) {
        await executeSingleSmartCreate(currentDecompositionContext.originalPrompt);
      }
    });
  }

  // Check completion submit
  document.getElementById('btnSubmitCheck').addEventListener('click', submitTaskCompletion);

  // Settings save
  document.getElementById('btnSaveSettings').addEventListener('click', saveSettings);

  // Image preview in check modal
  const imgInput = document.getElementById('checkImageFile');
  imgInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (ev) => {
        document.getElementById('checkPreviewImg').src = ev.target.result;
        document.getElementById('checkImagePreview').style.display = 'block';
      };
      reader.readAsDataURL(file);
    }
  });
}

// --------------------------------------------------------------------------
// SERVICES / DOCK
// --------------------------------------------------------------------------
async function loadServices() {
  try {
    const res = await fetch('/api/services');
    const services = await res.json();
    state.services = services;
    renderServiceDock();
  } catch (err) {
    console.error('Error al cargar servicios:', err);
  }
}

async function loadWatchdogStatus() {
  try {
    const res = await fetch('/api/watchdog/status', { cache: 'no-store' });
    const data = await res.json();
    state.watchdogData = data;

    const pulseEl = document.getElementById('watchdogPulse');
    const stateEl = document.getElementById('watchdogState');
    const cardEl = document.getElementById('agentStatusCard') || document.querySelector('.agent-status-card');
    const modelEl = document.getElementById('watchdogModel');
    const pctEl = document.getElementById('watchdogQuotaPct');
    const barEl = document.getElementById('watchdogQuotaBar');
    const resetEl = document.getElementById('watchdogResetTime');

    if (pulseEl) {
      pulseEl.className = 'agent-pulse';
      if (data.state === 'working') pulseEl.classList.add('working');
      else if (data.state === 'quota_error') pulseEl.classList.add('error');
      else if (data.state === 'idle') pulseEl.classList.add('idle');
    }

    if (stateEl && data.label) {
      stateEl.textContent = data.label;
      stateEl.title = data.label;
    }
    if (cardEl && data.detail) {
      cardEl.title = data.detail;
      cardEl.classList.toggle('quota-warning', Boolean(data.quota_alert));
    }

    if (modelEl && data.active_model) {
      modelEl.textContent = data.active_model;
      modelEl.title = data.active_model;
    }

    if (typeof data.quota_remaining_pct === 'number') {
      const pct = Math.max(0, Math.min(100, data.quota_remaining_pct));
      const colorClass = `quota-${data.quota_color || (pct < 20 ? 'red' : pct <= 50 ? 'orange' : 'green')}`;
      const badgeLabel = (data.active_is_external && data.balance_display)
        ? data.balance_display
        : `${pct}%`;

      if (pctEl) {
        pctEl.textContent = badgeLabel;
        pctEl.className = `quota-pct-badge ${colorClass}`;
      }
      if (barEl) {
        barEl.style.width = `${pct}%`;
        barEl.className = `quota-bar-fill ${colorClass}`;
      }
    }

    if (resetEl && data.reset_text) {
      resetEl.textContent = data.reset_text;
      if (data.quota_refreshed_at) {
        resetEl.title = 'Cuota refrescada: ' + new Date(data.quota_refreshed_at).toLocaleString() + ' (' + (data.quota_refresh_reason || '') + ')';
      }
    }

    const modelsModal = document.getElementById('modelsModal');
    if (modelsModal && modelsModal.classList.contains('open')) {
      renderModelsModal();
    }
  } catch (err) {
    console.error('Error al consultar Watchdog:', err);
  }
}

function openModelsModal() {
  document.getElementById('modelsModal').classList.add('open');
  renderModelsModal();
  loadWatchdogStatus();
}

function renderModelsModal() {
  const container = document.getElementById('modelsListContainer');
  const data = state.watchdogData;
  if (!container || !data) return;

  const rawList = Array.isArray(data.unified_models) && data.unified_models.length
    ? data.unified_models
    : (Array.isArray(data.models) ? data.models : []);
  const list = rawList.filter(m => m && m.provider !== 'ollama');
  if (!list.length) {
    container.innerHTML = '<div style="font-size:0.85rem;color:var(--text-muted);">Sin motores detectados.</div>';
    return;
  }

  const providersSummaryHtml = Array.isArray(data.external_providers)
    ? data.external_providers
        .filter(p => p && p.id !== 'ollama')
        .map(p => {
          const cls = p.available ? 'chip-green' : 'chip-exhausted';
          const icon = p.id === 'deepseek' ? '💎' : (p.available ? '🆓' : '⚪');
          const metric = p.id === 'deepseek'
            ? (p.balance_display || p.quota_display || (p.available ? 'OK' : 'Sin API Key'))
            : (p.id === 'openrouter' && p.free_daily_remaining != null
                ? `${p.free_daily_remaining}/${p.free_daily_limit} reqs/día`
                : (p.quota_display || p.status_label || (p.available ? 'OK' : 'Off')));
          return `<span class="quota-mini-chip ${cls}" title="${escapeHtml(p.name)} (${escapeHtml(p.model || '')})">${icon} ${escapeHtml(p.name)}: <b>${escapeHtml(String(metric))}</b></span>`;
        })
        .join('')
    : '';

  const agyNames = (data.models || []).map(m => m.name);

  const rowsHtml = list.map((m, idx) => {
    const category = m.category || (m.is_free ? 'Gratis' : (m.provider === 'deepseek' ? 'Tokens' : 'Suscripción'));
    const level = m.level || 'Medium';
    const pct = Number.isFinite(m.quota_remaining_pct) ? m.quota_remaining_pct : (m.available ? 100 : 0);
    const colorClass = `quota-${m.quota_color || (pct > 50 ? 'green' : (pct > 20 ? 'orange' : 'red'))}`;

    let catBadge = '<span class="gq-project-pill">🆓 Gratis</span>';
    if (category === 'Tokens') catBadge = '<span class="priority-tag priority-media">💎 Tokens</span>';
    else if (category === 'Suscripción') catBadge = '<span class="priority-tag priority-baja">⚡ Suscripción</span>';

    const statusBadge = m.is_active
      ? '<span class="model-active-pill">⚡ EN USO</span>'
      : (m.is_exhausted
          ? '<span class="priority-tag priority-urgente">⚠️ AGOTADO</span>'
          : (m.available === false
              ? '<span class="priority-tag priority-media">⚪ OFF</span>'
              : (pct <= 20
                  ? '<span class="priority-tag priority-alta">⚠️ BAJA</span>'
                  : '<span class="gq-project-pill">✅ LISTO</span>')));

    const quotaDisplay = m.quota_display || m.balance_display || `${pct}%`;
    const resetSubtext = (m.reset_text && m.reset_text !== quotaDisplay)
      ? `<div style="font-size:0.69rem;color:var(--text-muted);margin-top:0.18rem;">⏳ ${escapeHtml(String(m.reset_text))}</div>`
      : '';
    const activeTaskHtml = m.active_task && m.active_task.id
      ? `<span class="model-active-pill" title="${escapeHtml(m.active_task.title || '')}">#${m.active_task.id} · ${escapeHtml((m.active_task.title || '').slice(0, 26))}${(m.active_task.title || '').length > 26 ? '…' : ''}</span>`
      : '<span style="color:var(--text-muted);">—</span>';
    const doneCount = Number.isFinite(m.completed_tasks_count) ? m.completed_tasks_count : 0;

    let actionsHtml = '<span style="color:var(--text-muted);font-size:0.75rem;">Auto</span>';
    if (!m.is_external) {
      const agyIdx = agyNames.indexOf(m.name);
      const isFirst = agyIdx <= 0;
      const isLast = agyIdx < 0 || agyIdx >= agyNames.length - 1;
      const safeName = (m.name || '').replace(/'/g, "\\'");
      actionsHtml = `
        <div class="gq-actions" style="display:flex;gap:0.25rem;justify-content:flex-end;">
          ${m.is_exhausted ? `<button class="btn btn-secondary btn-small" onclick="resetModelQuota('${safeName}')" title="Restablecer cuota">🔄</button>` : ''}
          <button class="btn btn-secondary btn-small" onclick="moveModelSequence('${safeName}', 'up')" ${isFirst ? 'disabled style="opacity:0.35;cursor:not-allowed;"' : ''} title="Subir prioridad">⬆️</button>
          <button class="btn btn-secondary btn-small" onclick="moveModelSequence('${safeName}', 'down')" ${isLast ? 'disabled style="opacity:0.35;cursor:not-allowed;"' : ''} title="Bajar prioridad">⬇️</button>
        </div>
      `;
    }

    return `
      <tr style="border-bottom:1px solid rgba(255,255,255,0.07);">
        <td style="padding:0.55rem 0.5rem;font-weight:700;color:var(--text-muted);">#${idx + 1}</td>
        <td style="padding:0.55rem 0.5rem;">
          <div style="display:flex;align-items:center;gap:0.4rem;flex-wrap:wrap;">
            <strong style="color:var(--text-white);font-size:0.86rem;">${escapeHtml(m.name)}</strong>
            ${statusBadge}
          </div>
          <div style="font-size:0.72rem;color:var(--text-muted);">${escapeHtml(m.tier || m.cli_id || '')}</div>
        </td>
        <td style="padding:0.55rem 0.5rem;">${catBadge}</td>
        <td style="padding:0.55rem 0.5rem;"><span class="gq-project-pill">${escapeHtml(level)}</span></td>
        <td style="padding:0.55rem 0.5rem;min-width:155px;">
          <div style="font-size:0.78rem;font-weight:600;color:var(--text-white);margin-bottom:0.2rem;">${escapeHtml(String(quotaDisplay))}</div>
          <div class="gq-mini-bar-bg" style="width:120px;">
            <div class="quota-bar-fill ${colorClass}" style="width:${Math.max(0, Math.min(100, pct))}%;"></div>
          </div>
          ${resetSubtext}
        </td>
        <td style="padding:0.55rem 0.5rem;font-size:0.78rem;">${activeTaskHtml}</td>
        <td style="padding:0.55rem 0.5rem;text-align:center;font-weight:700;color:var(--text-white);">${doneCount}</td>
        <td style="padding:0.55rem 0.5rem;text-align:right;">${actionsHtml}</td>
      </tr>
    `;
  }).join('');

  container.innerHTML = `
    ${providersSummaryHtml ? `<div id="modelsModalProvidersSummary" style="display:flex;flex-wrap:wrap;gap:0.35rem;align-items:center;margin-bottom:0.75rem;font-size:0.74rem;"><span class="model-active-pill" title="Motor actualmente activo en Watchdog">⚡ En ejecución: ${escapeHtml(data.active_model || '—')}</span>${providersSummaryHtml}</div>` : ''}
    <div style="overflow-x:auto;">
      <table id="unifiedModelsTable" style="width:100%;border-collapse:collapse;font-size:0.82rem;">
        <thead>
          <tr style="border-bottom:1px solid rgba(255,255,255,0.16);color:var(--text-muted);text-align:left;font-size:0.74rem;text-transform:uppercase;">
            <th style="padding:0.45rem 0.5rem;">#</th>
            <th style="padding:0.45rem 0.5rem;">Motor</th>
            <th style="padding:0.45rem 0.5rem;">Categoría</th>
            <th style="padding:0.45rem 0.5rem;">Nivel</th>
            <th style="padding:0.45rem 0.5rem;">Cuota / Saldo en vivo</th>
            <th style="padding:0.45rem 0.5rem;">Tarea Activa</th>
            <th style="padding:0.45rem 0.5rem;text-align:center;">Completadas</th>
            <th style="padding:0.45rem 0.5rem;text-align:right;">Acciones</th>
          </tr>
        </thead>
        <tbody>
          ${rowsHtml}
        </tbody>
      </table>
    </div>
  `;
}

async function moveModelSequence(modelName, direction) {
  try {
    const res = await fetch('/api/watchdog/models/move', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model_name: modelName, direction })
    });
    const data = await res.json();
    if (data.success && data.status) {
      state.watchdogData = data.status;
      renderModelsModal();
      showToast('Secuencia de motores actualizada', 'success');
    }
  } catch (err) {
    showToast('Error al reordenar motores', 'error');
  }
}

async function resetModelQuota(modelName) {
  try {
    const res = await fetch('/api/watchdog/models/reset', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model_name: modelName })
    });
    const data = await res.json();
    if (data.success && data.status) {
      state.watchdogData = data.status;
      renderModelsModal();
      loadWatchdogStatus();
      showToast(`Cuota de ${modelName} restablecida y secuencia priorizada`, 'success');
    }
  } catch (err) {
    showToast('Error al restablecer cuota del motor', 'error');
  }
}

async function reprioritizeModels() {
  try {
    const res = await fetch('/api/watchdog/models/reprioritize', { method: 'POST' });
    const data = await res.json();
    if (data.success && data.status) {
      state.watchdogData = data.status;
      renderModelsModal();
      loadWatchdogStatus();
      const top = data.status.models && data.status.models.length ? data.status.models[0].name : '';
      showToast(`Modelos priorizados por potencia (#1: ${top})`, 'success');
    }
  } catch (err) {
    showToast('Error al priorizar modelos por potencia', 'error');
  }
}

function renderServiceDock() {
  dockItemsEl.innerHTML = '';
  state.services.forEach(s => {
    const pill = document.createElement('a');
    pill.className = `dock-pill ${s.is_online ? 'online' : ''}`;
    pill.href = s.url;
    pill.target = '_blank';
    pill.title = `${s.name}: ${s.description} (${s.status_text})`;
    pill.innerHTML = `
      <span class="dock-dot"></span>
      <span>${s.icon} ${s.name}</span>
      <span style="font-family: var(--font-mono); font-size: 0.65rem; opacity: 0.7;">:${s.port}</span>
    `;

    pill.addEventListener('click', async (e) => {
      if (!s.is_online && s.can_autostart) {
        e.preventDefault();
        showToast(`Arrancando servidor de ${s.name} (:${s.port})...`, 'info');
        try {
          const res = await fetch(`/api/services/${s.id}/start?open_browser=true`, { method: 'POST' });
          const data = await res.json();
          if (data.success) {
            showToast(`${s.name} iniciado y abierto en el navegador`, 'success');
            loadServices();
          } else {
            showToast(`Error al iniciar ${s.name}: ${data.error || ''}`, 'error');
          }
        } catch (err) {
          showToast(`No se pudo iniciar ${s.name}`, 'error');
        }
      }
    });

    dockItemsEl.appendChild(pill);
  });
}

async function openAllServices() {
  try {
    showToast('Arrancando servidores locales y abriendo todas las pestañas...', 'info');
    const res = await fetch('/api/services/open-all', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      await loadServices();
      showToast(`Servicios abiertos: ${data.opened_services.join(', ')}`, 'success');
    }
  } catch (err) {
    showToast('Error al abrir servicios', 'error');
  }
}

// --------------------------------------------------------------------------
// PROJECTS
// --------------------------------------------------------------------------
async function loadProjects() {
  try {
    const res = await fetch('/api/projects');
    const projects = await res.json();
    state.projects = projects;
    projectCountEl.textContent = projects.length;
    renderProjectsList(projectSearchEl ? projectSearchEl.value.toLowerCase() : '');
  } catch (err) {
    showToast('Error al cargar proyectos', 'error');
  }
}

const SIDEBAR_SHORT_NAMES = {
  gestion_proyectos: 'Pro. Gestión',
  videos: 'Pro. Vídeos',
  comentarista: 'Pro. Comentarista',
  energia_graficos: 'Pro. Energía',
  certificado_humano: 'Pro. Certificado Humano',
  remoto: 'Pro. Remoto',
  gestion_skills: 'Pro. Skills',
  reactor: 'Pro. Reactor',
  automatizacion: 'Pro. Automatización',
  organizador: 'Pro. Organizador'
};

function formatSidebarProjectName(project) {
  if (!project) return '';
  if (SIDEBAR_SHORT_NAMES[project.id]) return SIDEBAR_SHORT_NAMES[project.id];
  const raw = String(project.name || '').trim();
  if (/^proyecto\s+/i.test(raw)) {
    return raw.replace(/^proyecto\s+/i, 'Pro. ');
  }
  return `Pro. ${raw}`;
}

function renderProjectsList(searchQuery = '') {
  projectsListEl.innerHTML = '';

  const filtered = state.projects.filter(p => 
    p.name.toLowerCase().includes(searchQuery) || 
    formatSidebarProjectName(p).toLowerCase().includes(searchQuery) ||
    p.category.toLowerCase().includes(searchQuery) ||
    p.description.toLowerCase().includes(searchQuery)
  );

  if (filtered.length === 0) {
    projectsListEl.innerHTML = '<div class="empty-state">No se encontraron proyectos</div>';
    return;
  }

  filtered.forEach(p => {
    const pendingCount = Math.max(0, (p.total_tasks || 0) - (p.completed_tasks || 0));
    const displayName = formatSidebarProjectName(p);
    const card = document.createElement('div');
    card.className = `project-card ${p.id === state.activeProjectId ? 'active' : ''}`;
    card.title = `${p.name} · ${p.category} · ${pendingCount} tarea(s) pendiente(s) o en progreso`;
    card.onclick = () => selectProject(p.id);

    card.innerHTML = `
      <div class="project-card-row">
        <div class="card-title-group">
          <span class="card-icon">${p.icon}</span>
          <span class="card-name">${displayName}</span>
        </div>
        <span class="card-pending-badge ${pendingCount > 0 ? 'has-pending' : 'no-pending'}">${pendingCount} pend.</span>
      </div>
    `;
    projectsListEl.appendChild(card);
  });
}

function selectProject(projectId) {
  state.activeProjectId = projectId;
  const project = state.projects.find(p => p.id === projectId);
  if (!project) return;

  // Update UI active card
  document.querySelectorAll('.project-card').forEach(c => c.classList.remove('active'));
  renderProjectsList(projectSearchEl.value.toLowerCase());

  // Update Banner
  bannerIconEl.textContent = project.icon;
  bannerNameEl.textContent = project.name;
  bannerCategoryEl.textContent = project.category;
  bannerDescEl.textContent = project.description;
  bannerFolderEl.textContent = `📁 ${project.folder_name}`;

  if (project.url) {
    bannerUrlLinkEl.href = project.url;
    bannerUrlLinkEl.style.display = 'inline-flex';
    bannerUrlLinkEl.textContent = `🔗 Abrir ${project.port ? `(:${project.port})` : ''}`;
    bannerUrlLinkEl.onclick = async (e) => {
      const matchingService = state.services.find(s => s.port && s.port === project.port);
      if (matchingService && !matchingService.is_online && matchingService.can_autostart) {
        e.preventDefault();
        showToast(`Arrancando servidor de ${matchingService.name} (:${matchingService.port})...`, 'info');
        try {
          const res = await fetch(`/api/services/${matchingService.id}/start?open_browser=true`, { method: 'POST' });
          const data = await res.json();
          if (data.success) {
            showToast(`${matchingService.name} iniciado y abierto en el navegador`, 'success');
            loadServices();
          }
        } catch (err) {
          showToast(`No se pudo iniciar ${matchingService.name}`, 'error');
        }
      }
    };
  } else {
    bannerUrlLinkEl.style.display = 'none';
  }

  if (bannerNotebookLinkEl) {
    if (project.notebooklm_url) {
      bannerNotebookLinkEl.href = project.notebooklm_url;
      bannerNotebookLinkEl.style.display = 'inline-flex';
    } else {
      bannerNotebookLinkEl.style.display = 'none';
    }
  }

  // Pestaña inicial por defecto: tareas 'En Progreso'
  state.currentFilter = 'in_progress';
  state.editingNoteId = null;
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.filter === 'in_progress');
  });
  showTasksView();

  loadTasks(projectId);
  loadProjectNotes(projectId, true);
  updateActivityConsole();
  if (document.getElementById('smartTaskInput')?.value.trim()) {
    scheduleQuickMotorPreview();
  }
}

async function rescanProjects() {
  try {
    showToast('Escaneando proyectos y tareas en disco...', 'info');
    const res = await fetch('/api/projects/rescan', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      await loadProjects();
      if (state.activeProjectId) {
        selectProject(state.activeProjectId);
      }
      showToast('Proyectos y tareas sincronizados correctamente', 'success');
    }
  } catch (err) {
    showToast('Error al sincronizar proyectos', 'error');
  }
}

async function openProjectResource(resourceKey) {
  if (resourceKey === 'validation' && typeof openProjectValidationModal === 'function') {
    return openProjectValidationModal();
  }
  const targetProjId = state.activeProjectId || 'gestion_proyectos';

  const isWebResource = (resourceKey === 'onenote' || resourceKey === 'git' || resourceKey === 'notebooklm');
  let popupWin = null;
  if (isWebResource) {
    popupWin = window.open('about:blank', '_blank');
  }

  try {
    const query = (isWebResource && popupWin) ? '?open_browser=false' : '';
    const res = await fetch(`/api/projects/${targetProjId}/open-resource/${resourceKey}${query}`, {
      method: 'POST'
    });
    const data = await res.json();
    if (data.success) {
      if (isWebResource && data.target && data.target.startsWith('http')) {
        if (popupWin) {
          popupWin.location.href = data.target;
        } else {
          window.open(data.target, '_blank', 'noopener');
        }
        const proj = state.projects.find(p => p.id === targetProjId);
        if (proj && resourceKey === 'onenote') proj.onenote_url = data.target;
        if (proj && resourceKey === 'git') proj.git_url = data.target;
        if (proj && resourceKey === 'notebooklm') proj.notebooklm_url = data.target;
      } else if (popupWin) {
        popupWin.close();
      }
      showToast(data.message || 'Recurso abierto', 'success');
    } else if (resourceKey === 'notebooklm') {
      const proj = state.projects.find(p => p.id === targetProjId);
      if (proj && proj.notebooklm_url) {
        if (popupWin) {
          popupWin.location.href = proj.notebooklm_url;
        } else {
          window.open(proj.notebooklm_url, '_blank', 'noopener');
        }
        showToast(`Abriendo NotebookLM de ${proj.name}`, 'success');
      } else {
        if (popupWin) popupWin.close();
        showToast(data.error || 'Este proyecto aún no tiene cuaderno propio enlazado. Ejecuta notebooklm-mcp-auth y pulsa Sincronizar NotebookLM.', 'warning');
      }
    } else {
      if (popupWin) popupWin.close();
      showToast(data.error || 'No se pudo abrir el recurso', 'error');
    }
  } catch (err) {
    if (popupWin) popupWin.close();
    showToast('Error al abrir recurso del proyecto', 'error');
  }
}

// --------------------------------------------------------------------------
// TASKS
// --------------------------------------------------------------------------
async function loadTasks(projectId, silent = false) {
  try {
    const res = await fetch(`/api/projects/${projectId}/tasks`);
    const tasks = await res.json();
    state.tasks = tasks;
    updateTaskCounters();
    updateBannerProgress();
    renderTasksList();
    updateActivityConsole();
  } catch (err) {
    if (!silent) showToast('Error al cargar tareas', 'error');
  }
}

function updateTaskCounters() {
  const total = state.tasks.length;
  const pending = state.tasks.filter(t => t.status === 'pending').length;
  const inProgress = state.tasks.filter(t => t.status === 'in_progress').length;
  const completed = state.tasks.filter(t => t.status === 'completed').length;

  countAllEl.textContent = total;
  countPendingEl.textContent = pending;
  countInProgressEl.textContent = inProgress;
  countCompletedEl.textContent = completed;

  statCompletedEl.textContent = completed;
  statTotalEl.textContent = total;
}

function updateBannerProgress() {
  const total = state.tasks.length;
  const completed = state.tasks.filter(t => t.status === 'completed').length;
  const pct = total > 0 ? Math.round((completed / total) * 100) : 0;

  bannerProgressTextEl.textContent = `${pct}%`;
  bannerProgressCircleEl.style.background = `conic-gradient(var(--accent-purple) ${pct * 3.6}deg, rgba(255, 255, 255, 0.08) 0deg)`;

  // Update local project in state
  const proj = state.projects.find(p => p.id === state.activeProjectId);
  if (proj) {
    proj.total_tasks = total;
    proj.completed_tasks = completed;
    proj.progress_percent = pct;
    renderProjectsList(projectSearchEl ? projectSearchEl.value.toLowerCase() : '');
  }
}

function sortTasksForDisplay(tasksArray) {
  const copy = [...tasksArray];
  copy.sort((a, b) => {
    const statusOrder = { in_progress: 0, pending: 1, completed: 2 };
    const sa = statusOrder[a.status] ?? 2;
    const sb = statusOrder[b.status] ?? 2;
    if (sa !== sb) return sa - sb;

    if (a.status === 'completed') {
      const ca = a.completed_at || '1970-01-01';
      const cb = b.completed_at || '1970-01-01';
      if (ca !== cb) return cb.localeCompare(ca);
      const oa = a.order_index ?? 0;
      const ob = b.order_index ?? 0;
      if (oa !== ob) return ob - oa;
      return (b.id || 0) - (a.id || 0);
    }

    if (a.status === 'in_progress') {
      const qa = a.queue_order ?? 9999;
      const qb = b.queue_order ?? 9999;
      if (qa !== qb) return qa - qb;
    }

    const oa = a.order_index ?? 0;
    const ob = b.order_index ?? 0;
    if (oa !== ob) return ob - oa;
    return (b.id || 0) - (a.id || 0);
  });
  return copy;
}

const DEFAULT_OFFICIAL_MODELS = [
  { name: 'Claude Opus 5.5 (Medium)', tier: 'Claude Opus · Máxima Profundidad', power_rank: 1, quota_remaining_pct: 100, is_exhausted: false },
  { name: 'Claude Sonnet 5.5 (Medium)', tier: 'Claude Sonnet · Arquitectura y Código Preciso', power_rank: 2, quota_remaining_pct: 100, is_exhausted: false },
  { name: 'Gemini 4 Hydrogen (Medium)', tier: 'Gemini 4 Hydrogen · Razonamiento Complejo', power_rank: 3, quota_remaining_pct: 100, is_exhausted: false },
  { name: 'Gemini 4 Carbon (Medium)', tier: 'Gemini 4 Carbon · Equilibrio y Razonamiento', power_rank: 4, quota_remaining_pct: 100, is_exhausted: false },
  { name: 'Gemini 4 Neon (High)', tier: 'Gemini 4 Neon High · Alta Capacidad', power_rank: 5, quota_remaining_pct: 100, is_exhausted: false },
  { name: 'Gemini 4 Neon (Medium)', tier: 'Gemini 4 Neon Med · Rápido y Alta Autonomía', power_rank: 6, quota_remaining_pct: 100, is_exhausted: false },
  { name: 'Gemini 4 Hydrogen (Low)', tier: 'Gemini 4 Hydrogen Low · Tarea Ligera', power_rank: 7, quota_remaining_pct: 100, is_exhausted: false }
];

function getAvailableModelsCatalog(overrideModels = null) {
  let base = DEFAULT_OFFICIAL_MODELS;
  if (Array.isArray(overrideModels) && overrideModels.length > 0) {
    base = overrideModels;
  } else if (state.watchdogData && Array.isArray(state.watchdogData.models) && state.watchdogData.models.length > 0) {
    base = state.watchdogData.models;
  }
  const ext = (state.watchdogData && Array.isArray(state.watchdogData.external_models))
    ? state.watchdogData.external_models.filter(m => m && m.provider !== 'ollama')
    : [];
  const seen = new Set(base.map(m => m.name));
  return [...base, ...ext.filter(m => !seen.has(m.name))];
}

function estimateClientModelForTask(task) {
  const txt = `${task?.title || ''} ${task?.description || ''} ${task?.priority || ''}`.toLowerCase();
  if (/arquitectura|concurrencia|threading|deadlock|migraci[óo]n|seguridad|oauth|neutr[óo]n|termohidr/.test(txt)) {
    return { model: 'Claude Sonnet 5.5 (Medium)', reason: 'Complejidad Alta: arquitectura o integración profunda' };
  }
  if (/readme|markdown|\.md|color|css|icono|badge|typo|errata|texto/.test(txt)) {
    return { model: 'Gemini 4 Neon (Medium)', reason: 'Complejidad Baja: tarea visual o documental (ahorra motores superiores)' };
  }
  if (/endpoint|fastapi|api|sqlite|modal|telegram|onenote|notebooklm|ffmpeg|esios/.test(txt)) {
    return { model: 'Gemini 4 Hydrogen (Medium)', reason: 'Complejidad Media-Alta: implementación funcional sin gastar Opus/Sonnet' };
  }
  return { model: 'Gemini 4 Carbon (Medium)', reason: 'Complejidad Media: equilibrio potencia/autonomía' };
}

function buildInlineModelOptionsHtml(selectedModel, proposedModel, includeAutoOption = false) {
  const catalog = getAvailableModelsCatalog();
  const chosen = (selectedModel || proposedModel || '').trim();
  const opts = [];
  if (includeAutoOption) {
    opts.push(`<option value="" ${!chosen ? 'selected' : ''}>✨ Automático (analizar tarea y proponer el mejor motor)</option>`);
  }
  const namesInCatalog = new Set(catalog.map(m => m.name));
  if (chosen && !namesInCatalog.has(chosen)) {
    opts.push(`<option value="${escapeHtml(chosen)}" selected>🤖 ${escapeHtml(chosen)}</option>`);
  }
  catalog.forEach(m => {
    const pct = m.quota_remaining_pct !== undefined ? `${m.quota_remaining_pct}%` : '100%';
    const statusTxt = m.is_exhausted ? 'AGOTADO' : `${pct}`;
    const star = (proposedModel && m.name === proposedModel) ? ' ⭐ Propuesto' : '';
    const isSel = chosen && m.name === chosen ? 'selected' : '';
    opts.push(`<option value="${escapeHtml(m.name)}" ${isSel}>${escapeHtml(m.name)} (${statusTxt})${star}</option>`);
  });
  return opts.join('');
}

async function changeTaskModelInline(taskId, newModel, reevaluate = false) {
  try {
    const payload = reevaluate
      ? { selected_model: 'auto', reevaluate: true, author: 'Usuario' }
      : { selected_model: newModel, reevaluate: false, author: 'Usuario' };

    let res = await fetch(`/api/tasks/${taskId}/model`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.status === 404 || res.status === 405) {
      res = await fetch(`/api/tasks/${taskId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ selected_model: reevaluate ? 'auto' : newModel })
      });
    }
    const data = await res.json();
    if (data && data.success) {
      const updatedSelected = data.selected_model || newModel;
      const updatedProposed = data.proposed_model || updatedSelected;
      const updatedReason = data.model_selection_reason || data.reason || '';
      const localTask = (state.tasks || []).find(t => t.id === taskId);
      if (localTask) {
        localTask.selected_model = updatedSelected;
        if (updatedProposed) localTask.proposed_model = updatedProposed;
        if (updatedReason) localTask.model_selection_reason = updatedReason;
      }
      if (state.lastQueueData && Array.isArray(state.lastQueueData.tasks)) {
        const qt = state.lastQueueData.tasks.find(t => t.id === taskId);
        if (qt) {
          qt.selected_model = updatedSelected;
          if (updatedProposed) qt.proposed_model = updatedProposed;
          if (updatedReason) qt.model_selection_reason = updatedReason;
        }
      }
      renderTasksList();
      renderGlobalQueueLiveDetail(state.lastQueueData, state.telemetry);
      const gqModal = document.getElementById('globalQueueModal');
      if (gqModal && gqModal.classList.contains('open')) {
        loadGlobalQueueModal();
      }
      showToast(
        reevaluate
          ? `🤖 Motor re-evaluado por IA: ${updatedSelected}`
          : `🤖 Motor de la tarea #${taskId} cambiado a: ${updatedSelected}`,
        'success'
      );
    } else {
      showToast((data && data.error) || 'No se pudo actualizar el motor de la tarea', 'error');
    }
  } catch (err) {
    console.error('Error al actualizar motor de la tarea:', err);
    showToast('Error al modificar el motor de la tarea', 'error');
  }
}
window.changeTaskModelInline = changeTaskModelInline;

function renderTasksList() {
  tasksContainerEl.innerHTML = '';

  const sortedAll = sortTasksForDisplay(state.tasks);
  const completedSorted = sortedAll.filter(t => t.status === 'completed');
  const totalCompletedCount = completedSorted.length;
  const completedRankMap = {};
  completedSorted.forEach((t, idx) => {
    completedRankMap[t.id] = {
      histNum: totalCompletedCount - idx,
      isLatest: idx === 0
    };
  });

  let filtered = sortedAll;
  if (state.currentFilter !== 'all') {
    filtered = sortedAll.filter(t => t.status === state.currentFilter);
  }

  if (filtered.length === 0) {
    if (state.currentFilter === 'in_progress') {
      const pendCount = state.tasks.filter(t => t.status === 'pending').length;
      tasksContainerEl.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">🚀</div>
          <h3>No hay tareas en progreso en este proyecto</h3>
          <p>${pendCount > 0 ? `Tienes ${pendCount} tarea(s) en Pendientes listas para lanzar.` : 'Añade una nueva tarea arriba para empezar.'}</p>
          ${pendCount > 0 ? `<button class="btn btn-launch" style="margin-top:0.8rem;" onclick="switchFilterTab('pending')">Ir a Pendientes (${pendCount}) →</button>` : ''}
        </div>
      `;
    } else {
      tasksContainerEl.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">📋</div>
          <h3>No hay tareas en esta categoría</h3>
          <p>Añade una nueva tarea para comenzar a organizar este proyecto.</p>
        </div>
      `;
    }
    return;
  }

  filtered.forEach(task => {
    const item = document.createElement('div');
    item.className = `task-item ${task.status}`;
    item.id = `task-${task.id}`;

    const isChecked = task.status === 'completed';
    const isPending = task.status === 'pending';
    const isInProgress = task.status === 'in_progress';

    let completedOrderBadge = '';
    if (isChecked && completedRankMap[task.id]) {
      const { histNum, isLatest } = completedRankMap[task.id];
      const dateStr = task.completed_at ? ` · 🕒 ${formatDate(task.completed_at)}` : '';
      completedOrderBadge = `<span class="priority-tag" style="background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.38);">✅ Hito #${histNum}${isLatest ? ' (Última completada)' : ''}${dateStr}</span>`;
    }

    // Live Progress Tracker HTML for in_progress tasks
    let trackerHtml = '';
    if (isInProgress) {
      const pct = task.progress_pct || 10;
      const stepLabel = task.current_step || '🚀 En cola de lanzamiento (lista para ejecutar)';
      trackerHtml = `
        <div class="task-progress-tracker">
          <div class="tracker-header">
            <span class="tracker-step">${stepLabel}</span>
            <span class="tracker-pct">${pct}%</span>
          </div>
          <div class="tracker-bar-bg">
            <div class="tracker-bar-fill" style="width: ${pct}%;"></div>
          </div>
        </div>
      `;
    }

    // Image preview HTML
    let imagePreviewHtml = '';
    if (task.result_image_url) {
      imagePreviewHtml = `
        <div class="result-image-preview">
          <a href="${task.result_image_url}" target="_blank">
            <img src="${task.result_image_url}" alt="Captura del resultado">
          </a>
        </div>
      `;
    }

    // Milestone & Validation details HTML
    let milestoneHtml = '';
    const valText = task.validation || task.milestone_description || '';
    if (valText || task.milestone_result) {
      milestoneHtml = `
        <div class="milestone-box">
          <div class="milestone-header">
            <span style="font-weight: 600; color: var(--text-white);">🧪 Validación (Cómo se va a validar):</span>
            <span class="milestone-type-pill">${(task.milestone_type || 'manual').toUpperCase()}</span>
          </div>
          <div class="milestone-val-text">${escapeHtml(valText || task.milestone_target || 'Validación manual')}</div>
          ${task.milestone_result ? `<div class="milestone-result-text"><b>Resultado:</b> ${escapeHtml(task.milestone_result)}</div>` : ''}
          ${imagePreviewHtml}
        </div>
      `;
    }

    // Comments list HTML
    let commentsListHtml = '';
    if (task.comments && task.comments.length > 0) {
      commentsListHtml = task.comments.map(c => {
        const author = c.author || '';
        if (author === 'Resumen Final' || author === 'Propuesta IA') {
          const icon = author === 'Resumen Final' ? '📘' : '🧠';
          return `
        <details class="comment-bubble md-block ${author === 'Resumen Final' ? 'md-final' : 'md-proposal'}" ${author === 'Resumen Final' ? 'open' : ''}>
          <summary><span class="comment-author">${icon} ${escapeHtml(author)}</span> <span class="comment-date">(${formatDate(c.created_at)})</span></summary>
          <div class="md-content">${renderMarkdownLite(c.text)}</div>
        </details>`;
        }
        return `
        <div class="comment-bubble">
          <span class="comment-author">${escapeHtml(author)}:</span>
          <span class="md-inline">${renderMarkdownLite(c.text)}</span>
          <span class="comment-date">(${formatDate(c.created_at)})</span>
        </div>`;
      }).join('');
    }
    const finalSummaryHtml = (task.final_summary && task.status === 'completed') ? `
      <details class="task-final-summary">
        <summary>📘 Resumen Final de Implementación (ciclo completo: petición → propuesta → 20/50/80/100% → cambios)</summary>
        <div class="md-content">${renderMarkdownLite(task.final_summary)}</div>
      </details>` : '';

    const fallbackEst = estimateClientModelForTask(task);
    const taskProposedModel = (task.proposed_model || '').trim() || fallbackEst.model;
    const taskSelectedModel = (task.selected_model || '').trim() || taskProposedModel;
    const taskModelReason = (task.model_selection_reason || '').trim() || fallbackEst.reason;
    const isModelOverridden = Boolean(taskSelectedModel && taskProposedModel && taskSelectedModel !== taskProposedModel);

    const originPillHtml = isModelOverridden
      ? `<span class="model-origin-pill manual" title="Modificado manualmente. El motor propuesto por IA era: ${escapeHtml(taskProposedModel)}">✏️ Elegido manual · IA propuso: ${escapeHtml(taskProposedModel)}</span>`
      : `<span class="model-origin-pill proposed" title="Motor óptimo propuesto tras analizar la complejidad para no desaprovechar los mejores motores">✨ Propuesto IA</span>`;

    const modelBarHtml = (isPending || isInProgress) ? `
      <div class="task-model-bar">
        <div class="task-model-info">
          <span class="task-model-label">🤖 Motor IA:</span>
          ${originPillHtml}
          <span class="task-model-reason" title="${escapeHtml(taskModelReason)}">${escapeHtml(taskModelReason)}</span>
        </div>
        <div class="task-model-controls">
          <select class="task-inline-model-select" aria-label="Seleccionar motor IA para tarea #${task.id}" onchange="changeTaskModelInline(${task.id}, this.value)" title="Cambiar el motor IA que ejecutará esta tarea">
            ${buildInlineModelOptionsHtml(taskSelectedModel, taskProposedModel, false)}
          </select>
          <button type="button" class="btn btn-xs btn-outline" onclick="changeTaskModelInline(${task.id}, 'auto', true)" title="Re-analizar la tarea y aplicar el mejor motor propuesto por IA">🔄 IA</button>
        </div>
      </div>
    ` : `
      <div class="task-model-bar" style="opacity:0.86; padding:0.35rem 0.65rem;">
        <div class="task-model-info">
          <span class="task-model-label">🤖 Motor IA: <strong>${escapeHtml(taskSelectedModel)}</strong></span>
          ${originPillHtml}
          <span class="task-model-reason">${escapeHtml(taskModelReason)}</span>
        </div>
      </div>
    `;

    item.innerHTML = `
      <div class="task-main-row">
        <div class="custom-checkbox ${isChecked ? 'checked' : ''}" onclick="toggleTaskCheck(${task.id}, ${isChecked})"></div>
        <div class="task-content">
          <div class="task-title-group">
            ${completedOrderBadge}
            <span class="task-title">${task.title}</span>
            ${task.is_subtask ? `<span class="priority-tag" style="background: rgba(59, 130, 246, 0.18); color: #60a5fa; border: 1px solid rgba(59, 130, 246, 0.4);">↳ Subtarea</span>` : ''}
            <span class="priority-tag priority-${task.priority}">${task.priority}</span>
            <span class="priority-tag" style="background: rgba(139, 92, 246, 0.16); color: #c4b5fd; border: 1px solid rgba(139, 92, 246, 0.35);" title="${escapeHtml(taskModelReason)}">🤖 ${escapeHtml(taskSelectedModel)}</span>
          </div>
          ${task.description ? `<p class="task-desc">${task.description}</p>` : ''}
        </div>
      </div>

      ${modelBarHtml}
      ${trackerHtml}
      ${milestoneHtml}
      ${finalSummaryHtml}

      <div class="task-footer">
        <div class="task-buttons-left">
          ${isPending ? `
            <button class="btn btn-launch btn-small" onclick="launchTask(${task.id})" title="Pasar a En Progreso y añadir a la Cola de Ejecución">
              🚀 Lanzar Tarea
            </button>
            <button class="btn btn-secondary btn-small" onclick="copyTaskPrompt(${task.id})" title="Copiar orden lista para pegar en Antigravity IDE">
              📋 Prompt
            </button>
          ` : isInProgress ? `
            <button class="btn btn-primary btn-small" onclick="openProgressModal(${task.id})" title="Actualizar porcentaje y fase actual">
              📝 Avance
            </button>
            <button class="btn btn-secondary btn-small" onclick="copyTaskPrompt(${task.id})" title="Copiar orden lista para pegar en Antigravity IDE">
              📋 Prompt
            </button>
            <button class="btn btn-secondary btn-small" onclick="pauseTask(${task.id})" title="Devolver a Pendientes">
              ⏸️ Pausar
            </button>
          ` : `
            <span style="font-size: 0.74rem; color: var(--accent-emerald); font-weight: 600;">
              ✓ Completado ${task.completed_at ? formatDate(task.completed_at) : ''}
            </span>
            <button class="btn btn-secondary btn-small" onclick="iterateCompletedTask(${task.id})" title="Hacer un comentario o pedir cambios creando una subtarea con el contexto de esta tarea realizada">
              ✏️ Pedir cambios
            </button>
          `}
          <button class="btn btn-secondary btn-small" onclick="toggleCommentsDrawer(${task.id})" title="Ver o escribir comentarios en esta tarea">
            💬 Comentarios (${(task.comments && task.comments.length) || 0})
          </button>
        </div>
        <div class="task-buttons-right">
          <button class="btn btn-secondary btn-small" onclick="editTask(${task.id})">✏️</button>
          <button class="btn btn-secondary btn-small" onclick="deleteTask(${task.id})">🗑️</button>
        </div>
      </div>

      <!-- Comments Drawer -->
      <div class="comments-drawer" id="comments-${task.id}">
        <div class="comments-list">${commentsListHtml}</div>
        <div class="comment-input-row">
          <input type="text" id="comment-input-${task.id}" placeholder="Escribe un comentario o nota de progreso..." onkeypress="handleCommentKey(event, ${task.id})">
          <button class="btn btn-secondary btn-small" onclick="addComment(${task.id})">Enviar</button>
        </div>
      </div>
    `;

    tasksContainerEl.appendChild(item);
  });
}

function formatDate(isoStr) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  return d.toLocaleDateString('es-ES', { hour: '2-digit', minute: '2-digit' });
}

// Checkbox toggle
function toggleTaskCheck(taskId, isCurrentlyChecked) {
  if (isCurrentlyChecked) {
    // Uncheck directly
    updateTaskStatus(taskId, 'pending');
  } else {
    // Open check completion modal to allow comment + photo
    openCheckModal(taskId);
  }
}

async function updateTaskStatus(taskId, newStatus) {
  try {
    const res = await fetch(`/api/tasks/${taskId}/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ force_status: newStatus })
    });
    const data = await res.json();
    if (data.success) {
      showToast(`Estado de la tarea actualizado: ${newStatus}`, 'info');
      await loadTasks(state.activeProjectId);
      renderProjectsList(projectSearchEl.value.toLowerCase());
    }
  } catch (err) {
    showToast('Error al actualizar estado', 'error');
  }
}

// Automated check button
async function runAutomatedCheck(taskId) {
  try {
    showToast('Validando hito automáticamente...', 'info');
    const res = await fetch(`/api/tasks/${taskId}/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    });
    const data = await res.json();
    if (data.success) {
      if (data.is_success) {
        showToast('¡Hito verificado con éxito! Notificación enviada a Telegram.', 'success');
      } else {
        showToast(`Hito no superado: ${data.message}`, 'error');
      }
      await loadTasks(state.activeProjectId);
      renderProjectsList(projectSearchEl.value.toLowerCase());
    }
  } catch (err) {
    showToast('Error en la verificación del hito', 'error');
  }
}

async function copyTaskPrompt(taskId) {
  try {
    const res = await fetch(`/api/tasks/${taskId}/prompt`);
    const data = await res.json();
    if (data.success && data.prompt) {
      await navigator.clipboard.writeText(data.prompt);
      showToast('📋 Prompt copiado al portapapeles. Pégalo en Antigravity IDE.', 'success');
    } else {
      showToast('No se pudo generar el prompt', 'error');
    }
  } catch (err) {
    showToast('Error al copiar prompt de la tarea', 'error');
  }
}

// --------------------------------------------------------------------------
// MODAL: COMPLETAR HITO & TELEGRAM
// --------------------------------------------------------------------------
function openCheckModal(taskId) {
  const task = state.tasks.find(t => t.id === taskId);
  if (!task) return;

  document.getElementById('checkTaskId').value = taskId;
  document.getElementById('checkTaskTitle').textContent = `Tarea: "${task.title}"`;
  document.getElementById('checkComment').value = task.milestone_description ? `Hito cumplido: ${task.milestone_description}` : '';
  document.getElementById('checkImageFile').value = '';
  document.getElementById('checkPreviewImg').src = '';
  document.getElementById('checkImagePreview').style.display = 'none';

  checkModal.classList.add('open');
}

async function submitTaskCompletion() {
  const taskId = document.getElementById('checkTaskId').value;
  const comment = document.getElementById('checkComment').value;
  const fileInput = document.getElementById('checkImageFile');

  let imageUrl = null;

  // Upload image if selected
  if (fileInput.files.length > 0) {
    showToast('Subiendo imagen de resultado...', 'info');
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);

    try {
      const uploadRes = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      });
      const uploadData = await uploadRes.json();
      if (uploadData.success) {
        imageUrl = uploadData.file_path; // Use absolute path on disk for Telegram
      }
    } catch (err) {
      console.error('Error al subir imagen:', err);
    }
  }

  // Collect verified protocols
  const protocolsVerified = [];
  if (document.getElementById('protoDocs')?.checked) protocolsVerified.push('Documentado en /docs');
  if (document.getElementById('protoOneNote')?.checked) protocolsVerified.push('OneNote actualizado');
  if (document.getElementById('protoGit')?.checked) protocolsVerified.push('Git actualizado y subido');
  if (document.getElementById('protoSkills')?.checked) protocolsVerified.push('Skills y forma de trabajo revisadas');
  if (document.getElementById('protoTelegram')?.checked) protocolsVerified.push('Check enviado a Telegram');

  try {
    showToast('Completando hito y enviando notificación a Telegram...', 'info');
    const res = await fetch(`/api/tasks/${taskId}/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        comment: comment,
        image_url: imageUrl,
        force_status: 'completed',
        protocols_verified: protocolsVerified
      })
    });
    const data = await res.json();
    if (data.success) {
      closeModal('checkModal');
      showToast('¡Tarea completada y enviada a Telegram! (Sincronizando OneNote y Git en 2º plano)', 'success');
      await loadProjects();
      await loadTasks(state.activeProjectId);
      refreshGlobalQueueBadge();
    }
  } catch (err) {
    showToast('Error al completar tarea', 'error');
  }
}

// --------------------------------------------------------------------------
// --------------------------------------------------------------------------
// SMART QUICK TASK CREATOR & SUBTASK DECOMPOSITION
// --------------------------------------------------------------------------
let currentDecompositionContext = {
  projectId: null,
  originalPrompt: '',
  parentTaskId: null,
  reason: '',
  subtasks: []
};

function analyzeDecompositionInClient(prompt, forceSplitPhases = false) {
  const clean = (prompt || '').trim();
  if (!clean) {
    return { is_complex: false, reason: 'Descripción vacía', subtasks: [] };
  }

  const prefixCleaner = /^(?:además\s+(?:de\s+esto,?\s*)?(?:hay\s+que\s+|se\s+debe\s+)?|por\s+último\s*,?\s*|finalmente\s*,?\s*|luego\s*,?\s*|después\s*,?\s*|paso\s*\d+[:\.]?\s*|\d+[\.\)]\s*|[-*•]\s*)/i;

  // 1. Numeración o viñetas
  const numRegex = /(?:(?:\r?\n|\s+)(?:(?:\d+[\.\)]|[-*•])\s+)|(?:(?:\bpaso|\bfase)\s+\d+[:\.]?\s*))/i;
  let candidateParts = clean.split(numRegex)
    .map(s => s.replace(prefixCleaner, '').trim().replace(/^[.,;]+|[.,;]+$/g, ''))
    .filter(s => s.length > 8);

  // 2. Si no hay numeración, conectores secuenciales
  if (candidateParts.length < 2) {
    const connRegex = /(?:\r?\n+|(?:;\s*)|(?:\.\s+(?=[A-ZÁÉÍÓÚ]))|(?:\s*,\s*(?:y\s+)?(?:luego|después|posteriormente|a continuación|finalmente|por último)\s+)|(?:\s+(?:y luego|luego|después|posteriormente|a continuación|y finalmente|finalmente|y por último|por último|además,|además de esto,)\s+))/i;
    candidateParts = clean.split(connRegex)
      .map(s => s.replace(prefixCleaner, '').trim().replace(/^[.,;]+|[.,;]+$/g, ''))
      .filter(s => s.length > 8);
  }

  const lower = clean.toLowerCase();
  const explicitSplit = /subtarea|subtareas|dividir|en varias tareas|desglosar|fases|etapas/i.test(lower);
  let isComplex = candidateParts.length >= 2;

  if (!isComplex && (forceSplitPhases || explicitSplit || clean.length > 220)) {
    const baseTitle = clean.length > 60 ? clean.substring(0, 60) + '...' : clean;
    candidateParts = [
      `Planificación y arquitectura para: ${baseTitle}`,
      `Desarrollo e integración de: ${baseTitle}`,
      `Validación técnica y pruebas de: ${baseTitle}`
    ];
    isComplex = true;
  }

  function synthesizeSubtaskTitle(text) {
    let t = text.replace(prefixCleaner, '').trim();
    if (!t) return 'Subtarea';
    // Limpieza de muletillas y rodeos conversacionales
    const conversationalCleaners = [
      /^(?:me gustaría que|me gustaria que|quisiera que|necesito que|quiero que)\s+/i,
      /^(?:cuando vamos a [^,]+,\s*|al darle a [^,]+,\s*)/i,
      /^(?:por favor,?\s*|oye mira,?\s*|buenas tardes,?\s*)/i,
      /^(?:crear una tarea para|hacer una tarea para)\s+/i
    ];
    for (const pat of conversationalCleaners) {
      t = t.replace(pat, '').trim();
    }
    // Si excede 75 caracteres, cortar en espacio limpio sin '...' roto
    if (t.length > 75) {
      const cut = t.substring(0, 72).lastIndexOf(' ');
      t = cut > 20 ? t.substring(0, cut).trim() : t.substring(0, 72).trim();
    }
    // Quitar puntuación terminal o conectores colgados
    t = t.replace(/[\.,;:!\-]+$/, '').trim();
    return t.charAt(0).toUpperCase() + t.slice(1);
  }

  function detectSubtaskPriority(text) {
    const l = text.toLowerCase();
    if (/urgente|critico|crítico|error|bug|falla/.test(l)) return 'urgente';
    if (/importante|servidor|api|seguridad|base de datos|db|arrancar|cola global/.test(l)) return 'alta';
    if (/estilo|color|icono|documentar|cosmetico|cosmético/.test(l)) return 'baja';
    return 'media';
  }

  function detectSubtaskMilestone(text, title) {
    const l = text.toLowerCase();
    if (/servidor|puerto|http|api|endpoint/.test(l)) {
      const m = l.match(/(\d{4})/);
      return {
        type: 'http_200',
        target: m ? (window.resolveRemoteUrl ? window.resolveRemoteUrl(`http://127.0.0.1:${m[1]}`) : `http://127.0.0.1:${m[1]}`) : '',
        desc: m ? `Servidor responde 200 OK en puerto ${m[1]}.` : `Endpoint responde 200 OK.`
      };
    }
    if (/archivo|exportar|guardar|script|generar|json|csv|pdf/.test(l)) {
      return {
        type: 'file_exists',
        target: '',
        desc: `Comprobar que el archivo resultante existe en disco con contenido válido.`
      };
    }
    return {
      type: 'manual',
      target: '',
      desc: `Verificar que '${title}' funciona correctamente y cumple con el objetivo descrito.`
    };
  }

  if (isComplex && candidateParts.length >= 2) {
    const subtasks = candidateParts.map(part => {
      const title = synthesizeSubtaskTitle(part);
      const priority = detectSubtaskPriority(part);
      const mInfo = detectSubtaskMilestone(part, title);
      return {
        title: title,
        description: part,
        priority: priority,
        milestone_type: mInfo.type,
        milestone_target: mInfo.target,
        milestone_description: mInfo.desc
      };
    });

    return {
      is_complex: true,
      reason: `Se han detectado ${subtasks.length} fases o subtareas diferenciadas en la solicitud.`,
      original_prompt: clean,
      subtasks: subtasks
    };
  }

  const singleTitle = synthesizeSubtaskTitle(clean);
  const singlePrio = detectSubtaskPriority(clean);
  const singleM = detectSubtaskMilestone(clean, singleTitle);
  return {
    is_complex: false,
    reason: 'La tarea es concisa y de alcance atómico.',
    original_prompt: clean,
    subtasks: [{
      title: singleTitle,
      description: clean,
      priority: singlePrio,
      milestone_type: singleM.type,
      milestone_target: singleM.target,
      milestone_description: singleM.desc
    }]
  };
}

let _quickPreviewTimer = null;
let _quickModelManuallyChanged = false;
let _quickLastProposedModel = '';

function resetQuickMotorPreview() {
  _quickModelManuallyChanged = false;
  _quickLastProposedModel = '';
  const bar = document.getElementById('quickMotorPreviewBar');
  const sel = document.getElementById('quickTaskModelSelect');
  if (sel) {
    sel.innerHTML = '<option value="">✨ Automático (propuesto por IA)</option>';
    sel.value = '';
  }
  if (bar) bar.style.display = 'none';
}

function _renderQuickMotorPreview(data) {
  const bar = document.getElementById('quickMotorPreviewBar');
  const badge = document.getElementById('quickMotorComplexityBadge');
  const reasonEl = document.getElementById('quickMotorReasonText');
  const sel = document.getElementById('quickTaskModelSelect');
  if (!bar || !sel) return;

  const proposed = (data.proposed_model || 'Gemini 4 Carbon (Medium)').trim();
  _quickLastProposedModel = proposed;
  const label = data.complexity_label || 'Complejidad evaluada';
  const score = data.complexity_score !== undefined ? ` (${data.complexity_score}/100)` : '';
  const prevManual = _quickModelManuallyChanged ? sel.value : '';

  if (badge) {
    badge.textContent = `🧠 ${label}${score}`;
  }
  if (reasonEl) {
    reasonEl.textContent = data.reason || `Motor óptimo propuesto: ${proposed}`;
  }

  const catalog = getAvailableModelsCatalog(data.available_models);
  const opts = [`<option value="" ${!prevManual ? 'selected' : ''}>✨ Propuesto IA: ${escapeHtml(proposed)}</option>`];
  catalog.forEach(m => {
    const pct = m.quota_remaining_pct !== undefined ? `${m.quota_remaining_pct}%` : '100%';
    const statusTxt = m.is_exhausted ? 'AGOTADO' : `${pct}`;
    const star = m.name === proposed ? ' ⭐' : '';
    const isSel = prevManual && m.name === prevManual ? 'selected' : '';
    opts.push(`<option value="${escapeHtml(m.name)}" ${isSel}>${escapeHtml(m.name)} (${statusTxt})${star}</option>`);
  });
  sel.innerHTML = opts.join('');
  bar.style.display = 'flex';
}

function scheduleQuickMotorPreview() {
  const input = document.getElementById('smartTaskInput');
  const text = (input ? input.value : '').trim();
  if (!text) {
    if (_quickPreviewTimer) clearTimeout(_quickPreviewTimer);
    resetQuickMotorPreview();
    return;
  }
  // Previsualización inmediata en cliente seguida de evaluación exacta en servidor
  const localEst = estimateClientModelForTask({ title: text, description: text, priority: 'media' });
  if (!_quickLastProposedModel) {
    _renderQuickMotorPreview({
      proposed_model: localEst.model,
      complexity_label: 'Analizando...',
      reason: localEst.reason
    });
  }
  if (_quickPreviewTimer) clearTimeout(_quickPreviewTimer);
  _quickPreviewTimer = setTimeout(async () => {
    try {
      const res = await fetch('/api/tasks/recommend-model', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: state.activeProjectId || '',
          title: text.slice(0, 90),
          description: text,
          priority: 'media'
        })
      });
      if (res.ok) {
        const d = await res.json();
        if (document.getElementById('smartTaskInput')?.value.trim()) {
          _renderQuickMotorPreview(d);
        }
      }
    } catch (_) {}
  }, 260);
}
window.scheduleQuickMotorPreview = scheduleQuickMotorPreview;

async function executeSingleSmartCreate(prompt, autoLaunch = false) {
  const input = document.getElementById('smartTaskInput');
  const quickSel = document.getElementById('quickTaskModelSelect');
  const chosenQuickModel = (_quickModelManuallyChanged && quickSel && quickSel.value) ? quickSel.value.trim() : '';
  try {
    showToast(autoLaunch ? 'Analizando tarea, asignando motor y subiendo a Cola Global...' : 'Estructurando tarea y proponiendo el mejor motor con IA...', 'info');
    const res = await fetch('/api/tasks/smart-create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_id: state.activeProjectId,
        prompt: prompt,
        selected_model: chosenQuickModel,
        auto_launch: Boolean(autoLaunch)
      })
    });
    const data = await res.json();
    if (data.success) {
      if (input) input.value = '';
      resetQuickMotorPreview();
      if (autoLaunch && data.task_id) {
        if (!data.launched) {
          await fetch(`/api/tasks/${data.task_id}/launch`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              selected_model: chosenQuickModel || data.selected_model || data.proposed_model || '',
              start_runner: true
            })
          });
          data.launched = true;
        }
        try {
          await fetch('/api/queue/run', { method: 'POST' });
        } catch (_) {}
      }
      const createdTitle = data.title ? `"${data.title}"` : 'inteligente';
      const activeM = data.selected_model || data.proposed_model || '';
      const proposedNote = activeM ? ` · 🤖 Motor: ${activeM}` : '';
      showToast(
        data.launched
          ? `🚀 Tarea creada y lanzada a Cola Global: ${createdTitle}${proposedNote}`
          : `¡Tarea creada: ${createdTitle}!${proposedNote} (modificable en la tarjeta o al lanzar)`,
        'success'
      );
      switchFilterTab(data.launched ? 'in_progress' : 'pending');
      await loadTasks(state.activeProjectId);
      renderProjectsList(projectSearchEl.value.toLowerCase());
      if (data.launched) {
        await refreshGlobalQueueBadge();
      }
    } else {
      showToast(`Error al crear tarea: ${data.detail || 'desconocido'}`, 'error');
    }
  } catch (err) {
    console.error('Error al crear tarea simple:', err);
    showToast('Error en la llamada inteligente', 'error');
  }
}

async function createSmartTask(autoLaunch = false) {
  const input = document.getElementById('smartTaskInput');
  const prompt = input.value.trim();
  if (!prompt) {
    showToast('Introduce una idea o frase para la tarea', 'error');
    return;
  }
  if (!state.activeProjectId) {
    showToast('Selecciona primero un proyecto', 'error');
    return;
  }

  // Se crea directamente como una sola tarea atómica y estructurada para todos los proyectos,
  // pasando por el analizador de complejidad para proponer el mejor motor IA sin malgastar los superiores.
  try {
    if (autoLaunch) {
      await executeSingleSmartCreate(prompt, true);
    } else {
      await executeSingleSmartCreate(prompt);
    }
  } catch (err) {
    console.error('Error al crear tarea:', err);
    showToast('Error al crear la tarea', 'error');
  }
}

function openDecompositionModal(ctx) {
  currentDecompositionContext = {
    projectId: ctx.projectId || state.activeProjectId,
    originalPrompt: ctx.originalPrompt || '',
    parentTaskId: ctx.parentTaskId || null,
    reason: ctx.reason || '',
    subtasks: ctx.subtasks ? JSON.parse(JSON.stringify(ctx.subtasks)) : []
  };

  const titleEl = document.getElementById('decompModalTitle');
  const calloutEl = document.getElementById('decompCallout');
  const singleBtn = document.getElementById('btnDecompSingleTask');
  const archiveWrap = document.getElementById('decompArchiveParentWrapper');

  if (ctx.parentTaskId) {
    if (titleEl) titleEl.textContent = '🧩 Desglosar Tarea en Subtareas (IA)';
    if (calloutEl) {
      calloutEl.innerHTML = `<b>Desglose de tarea existente:</b> La IA propone dividir esta tarea en las siguientes subtareas independientes para ejecutar paso a paso.`;
    }
    if (singleBtn) singleBtn.style.display = 'none';
    if (archiveWrap) archiveWrap.style.display = 'block';
  } else {
    if (titleEl) titleEl.textContent = '🧩 Propuesta de Desglose en Subtareas (IA)';
    if (calloutEl) {
      calloutEl.innerHTML = `<b>Tarea amplia detectada:</b> ${ctx.reason || 'Se han identificado múltiples fases o acciones en la solicitud.'} Puedes dividirla en subtareas independientes para asegurar un seguimiento granular.`;
    }
    if (singleBtn) singleBtn.style.display = 'inline-block';
    if (archiveWrap) archiveWrap.style.display = 'none';
  }

  renderDecompositionSubtasksList();
  const modal = document.getElementById('decompositionModal');
  if (modal) modal.classList.add('open');
}

function renderDecompositionSubtasksList() {
  const container = document.getElementById('decompSubtasksList');
  if (!container) return;
  container.innerHTML = '';

  currentDecompositionContext.subtasks.forEach((st, idx) => {
    const card = document.createElement('div');
    card.className = 'decomp-subtask-card';
    card.id = `decomp-subtask-card-${idx}`;

    const stFallback = estimateClientModelForTask(st);
    const stProposed = (st.proposed_model || '').trim() || stFallback.model;
    const stSelected = (st.selected_model || '').trim() || stProposed;

    card.innerHTML = `
      <div class="decomp-subtask-header">
        <input type="checkbox" id="decomp-check-${idx}" checked onchange="handleDecompCheckChange(${idx})">
        <span class="decomp-subtask-num">#${idx + 1}</span>
        <input type="text" class="decomp-title-input" id="decomp-title-${idx}" value="${escapeHtml(st.title || '')}" placeholder="Título de la subtarea">
        <button type="button" class="btn btn-xs btn-outline" style="color:#ef4444;" onclick="removeDecompSubtask(${idx})" title="Eliminar subtarea">🗑️</button>
      </div>
      <div class="decomp-subtask-body">
        <textarea class="decomp-desc-input" id="decomp-desc-${idx}" placeholder="Descripción y objetivos de la subtarea">${escapeHtml(st.description || '')}</textarea>
        <div class="decomp-meta-row" style="flex-wrap:wrap; gap:0.5rem;">
          <label style="color:var(--text-muted);">Prioridad:</label>
          <select class="decomp-priority-select" id="decomp-prio-${idx}">
            <option value="baja" ${st.priority === 'baja' ? 'selected' : ''}>Baja</option>
            <option value="media" ${st.priority === 'media' || !st.priority ? 'selected' : ''}>Media</option>
            <option value="alta" ${st.priority === 'alta' ? 'selected' : ''}>Alta</option>
            <option value="urgente" ${st.priority === 'urgente' ? 'selected' : ''}>Urgente</option>
          </select>
          <label style="color:var(--text-muted);">🤖 Motor:</label>
          <select class="task-inline-model-select" id="decomp-model-${idx}" title="${escapeHtml(st.model_selection_reason || stFallback.reason)}">
            ${buildInlineModelOptionsHtml(stSelected, stProposed, false)}
          </select>
          <span style="color:var(--text-muted); font-size:0.75rem;">🎯 Hito: ${escapeHtml(st.milestone_type || 'manual')}</span>
        </div>
      </div>
    `;
    container.appendChild(card);
  });

  updateDecompCountBadge();
}

function handleDecompCheckChange(idx) {
  const card = document.getElementById(`decomp-subtask-card-${idx}`);
  const chk = document.getElementById(`decomp-check-${idx}`);
  if (card && chk) {
    if (chk.checked) {
      card.classList.remove('excluded');
    } else {
      card.classList.add('excluded');
    }
  }
  updateDecompCountBadge();
}

function updateDecompCountBadge() {
  const container = document.getElementById('decompSubtasksList');
  if (!container) return;
  const checkboxes = container.querySelectorAll('input[type="checkbox"]');
  let checkedCount = 0;
  checkboxes.forEach(c => { if (c.checked) checkedCount++; });
  const badge = document.getElementById('decompCountBadge');
  if (badge) badge.textContent = checkedCount;
  const btnCreate = document.getElementById('btnDecompCreateSubtasks');
  if (btnCreate) {
    btnCreate.disabled = (checkedCount === 0);
  }
}

function addExtraSubtaskRow() {
  currentDecompositionContext.subtasks.push({
    title: 'Nueva subtarea',
    description: '',
    priority: 'media',
    milestone_type: 'manual',
    milestone_target: '',
    milestone_description: ''
  });
  renderDecompositionSubtasksList();
}

function removeDecompSubtask(idx) {
  currentDecompositionContext.subtasks.splice(idx, 1);
  renderDecompositionSubtasksList();
}

async function submitDecompositionCreate() {
  const container = document.getElementById('decompSubtasksList');
  if (!container) return;

  const items = [];
  currentDecompositionContext.subtasks.forEach((st, idx) => {
    const chk = document.getElementById(`decomp-check-${idx}`);
    if (chk && chk.checked) {
      const titleInput = document.getElementById(`decomp-title-${idx}`);
      const descInput = document.getElementById(`decomp-desc-${idx}`);
      const prioSelect = document.getElementById(`decomp-prio-${idx}`);
      const modelSelect = document.getElementById(`decomp-model-${idx}`);

      const valText = st.validation || st.milestone_description || `Verificar que '${titleInput ? titleInput.value.trim() : st.title}' funciona correctamente.`;
      items.push({
        title: titleInput ? titleInput.value.trim() : st.title,
        description: descInput ? descInput.value.trim() : (st.description || ''),
        validation: valText,
        priority: prioSelect ? prioSelect.value : (st.priority || 'media'),
        milestone_type: st.milestone_type || 'manual',
        milestone_target: st.milestone_target || '',
        milestone_description: valText,
        proposed_model: st.proposed_model || '',
        selected_model: modelSelect ? modelSelect.value : (st.selected_model || st.proposed_model || ''),
        model_selection_reason: st.model_selection_reason || ''
      });
    }
  });

  if (items.length === 0) {
    showToast('Selecciona al menos una subtarea para crear', 'error');
    return;
  }

  const archiveParentCheck = document.getElementById('decompArchiveParentCheck');
  const archiveParent = (archiveParentCheck && archiveParentCheck.checked && currentDecompositionContext.parentTaskId);

  try {
    showToast(`Creando ${items.length} subtareas en la cola de pendientes...`, 'info');
    let succeeded = false;
    let createdCount = 0;
    try {
      const res = await fetch('/api/tasks/decompose', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: currentDecompositionContext.projectId,
          parent_task_id: currentDecompositionContext.parentTaskId,
          original_prompt: currentDecompositionContext.originalPrompt,
          subtasks: items,
          archive_parent: !!archiveParent
        })
      });
      if (res.ok) {
        const data = await res.json();
        if (data.success) {
          succeeded = true;
          createdCount = data.created_count;
        }
      }
    } catch (e) {
      succeeded = false;
    }

    if (!succeeded) {
      // Fallback: crear las tareas individualmente usando /api/tasks
      for (const st of items) {
        await fetch('/api/tasks', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_id: currentDecompositionContext.projectId,
            title: st.title,
            description: st.description,
            priority: st.priority,
            milestone_type: st.milestone_type,
            milestone_target: st.milestone_target,
            milestone_description: st.milestone_description,
            parent_task_id: currentDecompositionContext.parentTaskId,
            is_subtask: true
          })
        });
        createdCount++;
      }

      if (archiveParent && currentDecompositionContext.parentTaskId) {
        await fetch(`/api/tasks/${currentDecompositionContext.parentTaskId}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            status: 'completed',
            milestone_result: `Tarea dividida con éxito en ${createdCount} subtareas para ejecución granular.`
          })
        });
      }
    }

    closeModal('decompositionModal');
    const input = document.getElementById('smartTaskInput');
    if (input) input.value = '';

    showToast(`¡Creadas ${createdCount} subtareas con éxito!`, 'success');
    switchFilterTab('pending');
    await loadTasks(currentDecompositionContext.projectId);
    renderProjectsList(projectSearchEl.value.toLowerCase());
  } catch (err) {
    console.error('Error al descomponer tareas:', err);
    showToast('Error de conexión al crear subtareas', 'error');
  }
}

async function openDecomposeModalForTask(taskId) {
  try {
    showToast('Analizando tarea para desglose con IA...', 'info');
    let analysis = null;
    try {
      const res = await fetch(`/api/tasks/${taskId}/analyze-breakdown`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });
      if (res.ok) {
        analysis = await res.json();
      }
    } catch (e) {
      // Ignore, fallback below
    }

    if (!analysis || !analysis.subtasks || analysis.subtasks.length === 0) {
      const targetTask = state.tasks.find(t => t.id === taskId);
      const textToAnalyze = targetTask ? `${targetTask.title}. ${targetTask.description || ''}` : '';
      analysis = analyzeDecompositionInClient(textToAnalyze, true);
      analysis.project_id = targetTask ? targetTask.project_id : state.activeProjectId;
    }

    if (analysis && analysis.subtasks && analysis.subtasks.length > 0) {
      openDecompositionModal({
        projectId: analysis.project_id || state.activeProjectId,
        parentTaskId: taskId,
        reason: analysis.reason,
        subtasks: analysis.subtasks
      });
    } else {
      showToast('No se pudieron inferir subtareas para esta tarea', 'error');
    }
  } catch (err) {
    console.error('Error al pedir desglose:', err);
    showToast('Error al analizar desglose de tarea', 'error');
  }
}

// Window attachments for inline event handlers
window.openDecomposeModalForTask = openDecomposeModalForTask;
window.addExtraSubtaskRow = addExtraSubtaskRow;
window.removeDecompSubtask = removeDecompSubtask;
window.handleDecompCheckChange = handleDecompCheckChange;

async function synthesizeTitleFromModalDesc() {
  const descEl = document.getElementById('formDescription');
  const prompt = descEl.value.trim();
  if (!prompt) {
    showToast('Escribe primero las instrucciones o descripción en el campo inferior', 'error');
    return;
  }

  try {
    showToast('Sintetizando título inteligente...', 'info');
    const res = await fetch('/api/tasks/smart-breakdown', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_id: state.activeProjectId || 'gestion_proyectos',
        prompt: prompt
      })
    });
    const data = await res.json();
    if (data && data.title) {
      document.getElementById('formTitle').value = data.title;
      if (data.priority) {
        document.getElementById('formPriority').value = data.priority;
      }
      if (data.milestone_type) {
        document.getElementById('formMilestoneType').value = data.milestone_type;
      }
      if (data.milestone_target) {
        document.getElementById('formMilestoneTarget').value = data.milestone_target;
      }
      if (data.validation || data.milestone_description) {
        const valText = data.validation || data.milestone_description;
        const vEl = document.getElementById('formValidation');
        if (vEl) vEl.value = valText;
        const mdEl = document.getElementById('formMilestoneDesc');
        if (mdEl) mdEl.value = valText;
      }
      if (data.proposed_model) {
        _renderFormModelOptions(null, data.selected_model || data.proposed_model, data.proposed_model, data.model_selection_reason, false);
      }
      showToast(`Título sintetizado: "${data.title}"${data.proposed_model ? ` · 🤖 ${data.proposed_model}` : ''}`, 'success');
    }
  } catch (err) {
    showToast('Error al sintetizar título', 'error');
  }
}
window.synthesizeTitleFromModalDesc = synthesizeTitleFromModalDesc;

// --------------------------------------------------------------------------
// «ANALIZAR CON IA»: Propuesta + Pasos + Skills + Protocolo (estilo Antigravity)
// --------------------------------------------------------------------------
async function analyzeTaskWithAI() {
  const descEl = document.getElementById('formDescription');
  const prompt = (descEl ? descEl.value : '').trim();
  if (!prompt) {
    showToast('Escribe primero la petición en "Descripción / Prompt"', 'error');
    return;
  }
  const body = JSON.stringify({ project_id: state.activeProjectId || 'gestion_proyectos', prompt });
  showToast('🧠 Analizando con IA: propuesta, pasos, skills y protocolo...', 'info');
  try {
    let res = await fetch('/api/tasks/analyze-proposal', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
    if (res.status === 404 || res.status === 405) {
      res = await fetch('/api/tasks/smart-breakdown', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
    }
    const data = await res.json();
    const proposal = data && data.proposal;
    if (!proposal || !proposal.markdown) {
      showToast('No se pudo generar la propuesta', 'error');
      return;
    }
    const titleEl = document.getElementById('formTitle');
    if (titleEl && !titleEl.value.trim() && data.title) titleEl.value = data.title;
    if (data.priority) document.getElementById('formPriority').value = data.priority;
    const vEl = document.getElementById('formValidation');
    if (vEl && !vEl.value.trim() && (data.validation || data.milestone_description)) {
      vEl.value = data.validation || data.milestone_description;
      const mdEl = document.getElementById('formMilestoneDesc');
      if (mdEl) mdEl.value = vEl.value;
    }
    const pEl = document.getElementById('formProposal');
    if (pEl) pEl.value = proposal.markdown;
    const chips = document.getElementById('proposalSkillsChips');
    if (chips) {
      chips.innerHTML = (proposal.skills || []).map(s =>
        `<span class="priority-tag" title="${escapeHtml(s.purpose || s.reason || '')}" style="background:rgba(139,92,246,.15);color:#c4b5fd;border:1px solid rgba(139,92,246,.4);margin:2px;">🧠 ${escapeHtml(s.name)}</span>`
      ).join('') + `<span style="font-size:.72rem;color:var(--text-muted);margin-left:6px;">${(proposal.steps || []).length} pasos · ${(proposal.protocol || []).length} puntos de protocolo</span>`;
    }
    const propModel = data.proposed_model || proposal.proposed_model || '';
    const propReason = data.model_selection_reason || proposal.model_selection_reason || '';
    if (propModel) {
      _renderFormModelOptions(null, propModel, propModel, propReason, false);
    } else {
      await reevaluateFormTaskModel(true);
    }
    showToast(`Propuesta generada: ${(proposal.steps || []).length} pasos · 🤖 Motor propuesto: ${propModel || 'evaluado'}`, 'success');
  } catch (err) {
    console.error('Error en Analizar con IA:', err);
    showToast('Error al analizar con IA', 'error');
  }
}
window.analyzeTaskWithAI = analyzeTaskWithAI;

// Markdown ligero y seguro para historial de tareas (encabezados, negrita, código, listas y enlaces)
function renderMarkdownLite(src) {
  let text = String(src || '').replace(/<\/?b>/gi, '**').replace(/<br\s*\/?>/gi, '\n');
  const codeBlocks = [];
  text = text.replace(/```([\s\S]*?)```/g, (_, code) => {
    codeBlocks.push(`<pre class="md-pre">${escapeHtml(code.trim())}</pre>`);
    return `\u0000${codeBlocks.length - 1}\u0000`;
  });
  const inline = (s) => {
    let out = escapeHtml(s);
    out = out.replace(/\[([^\]]+)\]\(((?:https?|file):\/\/[^\s)]+)\)/g, (_, label, url) => {
      const isFile = url.startsWith('file:');
      const attrs = isFile ? `data-local-file="${url}" title="Abrir en el equipo local"` : 'target="_blank" rel="noopener"';
      return `<a href="${url}" ${attrs} class="md-link">${label}</a>`;
    });
    out = out.replace(/`([^`]+)`/g, '<code>$1</code>');
    out = out.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
    out = out.replace(/(^|[\s(])_([^_]+)_(?=[\s).,]|$)/g, '$1<i>$2</i>');
    return out;
  };
  const lines = text.split(/\r?\n/);
  const html = [];
  let inList = false;
  for (const raw of lines) {
    const line = raw.trimEnd();
    const cb = line.match(/^\u0000(\d+)\u0000$/);
    const li = line.match(/^\s*(?:[-*•]|\d+\.)\s+(.*)$/);
    if (li) {
      if (!inList) { html.push('<ul class="md-list">'); inList = true; }
      html.push(`<li>${inline(li[1].replace(/^\[( |x)\]\s*/i, (m, c) => (c.toLowerCase() === 'x' ? '✅ ' : '⬜ ')))}</li>`);
      continue;
    }
    if (inList) { html.push('</ul>'); inList = false; }
    if (cb) { html.push(codeBlocks[Number(cb[1])]); continue; }
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    if (h) { html.push(`<div class="md-h md-h${h[1].length}">${inline(h[2])}</div>`); continue; }
    html.push(line.trim() ? `<div>${inline(line)}</div>` : '<div class="md-gap"></div>');
  }
  if (inList) html.push('</ul>');
  return html.join('');
}
window.renderMarkdownLite = renderMarkdownLite;

// Los navegadores bloquean file:/// desde http: se abre el fichero vía backend (o se intenta directamente)
document.addEventListener('click', async (ev) => {
  const a = ev.target && ev.target.closest ? ev.target.closest('a[data-local-file]') : null;
  if (!a) return;
  ev.preventDefault();
  const url = a.getAttribute('data-local-file');
  try {
    const res = await fetch(`/api/files/open?path=${encodeURIComponent(url)}`, { method: 'POST' });
    if (res.ok) { showToast('📂 Fichero mostrado en el Explorador', 'success'); return; }
  } catch (e) { /* fallback */ }
  try { await navigator.clipboard.writeText(decodeURIComponent(url.replace('file:///', ''))); } catch (e) { /* noop */ }
  window.open(url, '_blank');
  showToast('Ruta local copiada al portapapeles', 'info');
});

function startVoiceDictation() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    showToast('Tu navegador no soporta dictado directo por voz. Puedes escribir tu idea en el campo.', 'error');
    return;
  }

  const recognition = new SpeechRecognition();
  recognition.lang = 'es-ES';
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;

  const btnMic = document.getElementById('btnVoiceInput');
  btnMic.classList.add('recording');
  showToast('🎙️ Escuchando... Describe tu tarea.', 'info');

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    document.getElementById('smartTaskInput').value = transcript;
    scheduleQuickMotorPreview();
    showToast(`Detectado: "${transcript}"`, 'success');
    btnMic.classList.remove('recording');
  };

  recognition.onerror = (event) => {
    console.error('Error de voz:', event.error);
    btnMic.classList.remove('recording');
    showToast('Error al capturar voz. Inténtalo de nuevo o escríbelo.', 'error');
  };

  recognition.onend = () => {
    btnMic.classList.remove('recording');
  };

  recognition.start();
}

// --------------------------------------------------------------------------
// COMMENTS
// --------------------------------------------------------------------------
function toggleCommentsDrawer(taskId) {
  const drawer = document.getElementById(`comments-${taskId}`);
  if (drawer) {
    drawer.classList.toggle('open');
  }
}

function handleCommentKey(e, taskId) {
  if (e.key === 'Enter') {
    addComment(taskId);
  }
}

async function addComment(taskId) {
  const input = document.getElementById(`comment-input-${taskId}`);
  const text = input.value.trim();
  if (!text) return;

  try {
    const res = await fetch(`/api/tasks/${taskId}/comments`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, author: 'Guillermo' })
    });
    const data = await res.json();
    if (data.success) {
      input.value = '';
      await loadTasks(state.activeProjectId);
      // Keep drawer open
      setTimeout(() => {
        const drawer = document.getElementById(`comments-${taskId}`);
        if (drawer) drawer.classList.add('open');
      }, 50);
    }
  } catch (err) {
    showToast('Error al guardar comentario', 'error');
  }
}

async function iterateCompletedTask(taskId) {
  const comment = window.prompt(`✏️ Comentario o cambios a aplicar sobre la tarea realizada #${taskId}:\n(Se creará una subtarea hija con todo el contexto de esta tarea, su resumen final y su commit)`);
  if (!comment || !comment.trim()) return;
  const launchNow = window.confirm('¿Quieres lanzar y poner en ejecución ahora la subtarea con estos cambios?\n\nPulsa Aceptar para lanzarla ahora o Cancelar para dejarla guardada en Pendientes.');
  try {
    const res = await fetch(`/api/tasks/${taskId}/iterate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ comment: comment.trim(), launch: launchNow, start_runner: launchNow })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(data.detail || data.error || 'No se pudo crear la iteración');
    }
    if (state.activeProjectId) {
      await loadTasks(state.activeProjectId, true);
    }
    if (launchNow && typeof loadQueue === 'function') {
      await loadQueue();
    }
    showToast(
      launchNow
        ? `🚀 Subtarea #${data.task_id} creada con tu comentario y lanzada a ejecución`
        : `📝 Subtarea #${data.task_id} creada en Pendientes con tu comentario`,
      'success'
    );
  } catch (err) {
    showToast(err.message || 'Error al crear comentario de iteración', 'error');
  }
}

// --------------------------------------------------------------------------
// MODAL: NUEVA / EDITAR TAREA
// --------------------------------------------------------------------------
let _lastFormProposedModel = '';
let _lastFormModelReason = '';
let _formModelManuallyChanged = false;
let _formAutoRefreshTimer = null;
let _formInitialContentSig = '';

function _getFormContentSig() {
  return [
    (document.getElementById('formTitle')?.value || '').trim(),
    (document.getElementById('formDescription')?.value || '').trim(),
    (document.getElementById('formValidation')?.value || '').trim(),
    document.getElementById('formPriority')?.value || 'media',
    document.getElementById('formMilestoneType')?.value || 'manual'
  ].join('|');
}

function scheduleFormModelAutoRefresh() {
  if (_formModelManuallyChanged) return;
  if (_formAutoRefreshTimer) clearTimeout(_formAutoRefreshTimer);
  _formAutoRefreshTimer = setTimeout(() => {
    const title = (document.getElementById('formTitle')?.value || '').trim();
    const description = (document.getElementById('formDescription')?.value || '').trim();
    if (title || description) {
      reevaluateFormTaskModel(true);
    }
  }, 380);
}

function _renderFormModelOptions(availableModels, selectedModel, proposedModel, reason, includeAuto = true) {
  const selectEl = document.getElementById('formTaskModel');
  const reasonEl = document.getElementById('formModelReason');
  if (!selectEl) return;

  _lastFormProposedModel = proposedModel || '';
  _lastFormModelReason = reason || '';

  const models = getAvailableModelsCatalog(availableModels);
  const chosen = (selectedModel || proposedModel || '').trim();
  selectEl.innerHTML = '';

  const autoOpt = document.createElement('option');
  autoOpt.value = includeAuto ? '' : 'auto';
  autoOpt.textContent = proposedModel
    ? `✨ Automático (propuesto IA: ${proposedModel})`
    : '✨ Automático (analizar tarea al guardar y proponer el mejor motor)';
  selectEl.appendChild(autoOpt);

  const names = new Set(models.map(m => m.name));
  if (chosen && !names.has(chosen)) {
    const extraOpt = document.createElement('option');
    extraOpt.value = chosen;
    extraOpt.textContent = `🤖 ${chosen}`;
    selectEl.appendChild(extraOpt);
  }

  models.forEach(m => {
    const opt = document.createElement('option');
    opt.value = m.name;
    const pct = m.quota_remaining_pct !== undefined ? `${m.quota_remaining_pct}%` : '100%';
    const statusTxt = m.is_exhausted ? 'AGOTADO' : `${pct} cuota`;
    const star = (proposedModel && m.name === proposedModel) ? ' ⭐ Propuesto IA' : '';
    opt.textContent = `${m.name} (${statusTxt})${star}`;
    selectEl.appendChild(opt);
  });

  selectEl.value = chosen || (includeAuto ? '' : 'auto');
  if (reasonEl) {
    const isOver = Boolean(chosen && proposedModel && chosen !== proposedModel);
    const overNote = isOver ? ` [✏️ Elegido manual · IA propuso: ${proposedModel}]` : '';
    reasonEl.textContent = reason
      ? `💡 ${reason}${overNote}`
      : 'Escribe el título o descripción y pulsa «🔄 Analizar Motor» (o déjalo en Automático para que JARVIS lo proponga al crear).';
  }
}

async function reevaluateFormTaskModel(silent = false) {
  const title = (document.getElementById('formTitle')?.value || '').trim();
  const description = (document.getElementById('formDescription')?.value || '').trim();
  const validation = (document.getElementById('formValidation')?.value || '').trim();
  const priority = document.getElementById('formPriority')?.value || 'media';
  const milestone_type = document.getElementById('formMilestoneType')?.value || 'manual';
  const ai_proposal = (document.getElementById('formProposal')?.value || '').trim();
  const engine_mode = document.getElementById('formTaskEngineMode')?.value || 'auto';

  if (!title && !description) {
    if (!silent) showToast('Escribe primero el título o la descripción para analizar qué motor conviene', 'info');
    return;
  }
  if (!silent) {
    _formModelManuallyChanged = false;
  }

  try {
    const res = await fetch('/api/tasks/recommend-model', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_id: state.activeProjectId || '',
        title,
        description,
        validation,
        priority,
        milestone_type,
        ai_proposal,
        engine_mode
      })
    });
    if (res.ok) {
      const data = await res.json();
      _renderFormModelOptions(data.available_models, data.proposed_model, data.proposed_model, data.reason, false);
      _formInitialContentSig = _getFormContentSig();
      if (!silent) {
        showToast(`🤖 Motor propuesto tras analizar la tarea: ${data.proposed_model}`, 'success');
      }
      return;
    }
  } catch (err) {
    console.error('Error recomendando motor en formulario:', err);
  }
  const est = estimateClientModelForTask({ title, description, priority });
  _renderFormModelOptions(null, est.model, est.model, est.reason, false);
}
window.reevaluateFormTaskModel = reevaluateFormTaskModel;

function openTaskModal(task = null) {
  document.getElementById('formTaskId').value = task ? task.id : '';
  document.getElementById('modalTaskTitle').textContent = task ? 'Editar Tarea' : 'Nueva Tarea';
  document.getElementById('formTitle').value = task ? task.title : '';
  document.getElementById('formDescription').value = task ? task.description : '';
  document.getElementById('formPriority').value = task ? task.priority : 'media';
  document.getElementById('formMilestoneType').value = task ? task.milestone_type : 'manual';
  document.getElementById('formMilestoneTarget').value = task ? task.milestone_target : '';
  const valText = task ? (task.validation || task.milestone_description || '') : '';
  const formValEl = document.getElementById('formValidation');
  if (formValEl) formValEl.value = valText;
  document.getElementById('formMilestoneDesc').value = valText;
  const proposalEl = document.getElementById('formProposal');
  if (proposalEl) proposalEl.value = task ? (task.ai_proposal || '') : '';
  const proposalSkillsEl = document.getElementById('proposalSkillsChips');
  if (proposalSkillsEl) proposalSkillsEl.innerHTML = '';

  _formInitialContentSig = _getFormContentSig();
  const formEngineModeEl = document.getElementById('formTaskEngineMode');
  if (formEngineModeEl) {
    formEngineModeEl.value = (task && task.engine_mode) ? task.engine_mode : 'auto';
  }
  if (task) {
    const est = estimateClientModelForTask(task);
    const prop = (task.proposed_model || '').trim() || est.model;
    const sel = (task.selected_model || '').trim() || prop;
    const rsn = (task.model_selection_reason || '').trim() || est.reason;
    _formModelManuallyChanged = Boolean(sel && prop && sel !== prop);
    _renderFormModelOptions(null, sel, prop, rsn, false);
    fetch(`/api/tasks/${task.id}/recommend-model`)
      .then(r => (r.ok ? r.json() : null))
      .then(d => {
        if (d && d.success) {
          _renderFormModelOptions(d.available_models, d.selected_model || sel, d.proposed_model || prop, d.reason || rsn, false);
        }
      })
      .catch(() => {});
  } else {
    _formModelManuallyChanged = false;
    _renderFormModelOptions(null, '', '', '', true);
  }

  const btnModalDecomp = document.getElementById('btnModalDecompose');
  if (btnModalDecomp) {
    // Eliminado el desglose multi-paso en la interfaz: siempre creación/edición en un solo paso
    btnModalDecomp.style.display = 'none';
  }

  taskModal.classList.add('open');
}

function editTask(taskId) {
  const task = state.tasks.find(t => t.id === taskId);
  if (task) {
    openTaskModal(task);
  }
}

async function saveTask() {
  const taskId = document.getElementById('formTaskId').value;
  const title = document.getElementById('formTitle').value.trim();
  const description = document.getElementById('formDescription').value.trim();
  const priority = document.getElementById('formPriority').value;
  const milestone_type = document.getElementById('formMilestoneType').value;
  const milestone_target = document.getElementById('formMilestoneTarget').value.trim();
  const formValEl = document.getElementById('formValidation');
  const validation = formValEl ? formValEl.value.trim() : document.getElementById('formMilestoneDesc').value.trim();
  const milestone_description = validation;
  const proposalInput = document.getElementById('formProposal');
  const ai_proposal = proposalInput ? proposalInput.value.trim() : '';

  if (!title) {
    showToast('Por favor introduce un título para la tarea', 'error');
    return;
  }

  const payload = {
    project_id: state.activeProjectId,
    title,
    description,
    validation,
    priority,
    milestone_type,
    milestone_target,
    milestone_description,
    ai_proposal,
    engine_mode: document.getElementById('formTaskEngineMode')?.value || 'auto'
  };
  const formModelSelect = document.getElementById('formTaskModel');
  const chosenFormModel = formModelSelect ? formModelSelect.value.trim() : '';
  const contentChangedSinceOpen = (_getFormContentSig() !== _formInitialContentSig);
  if (chosenFormModel === 'auto') {
    payload.selected_model = 'auto';
  } else if (chosenFormModel && (_formModelManuallyChanged || !contentChangedSinceOpen)) {
    payload.selected_model = chosenFormModel;
  }
  if (!contentChangedSinceOpen && chosenFormModel !== 'auto') {
    if (_lastFormProposedModel) {
      payload.proposed_model = _lastFormProposedModel;
    }
    if (_lastFormModelReason) {
      payload.model_selection_reason = _lastFormModelReason;
    }
  }

  try {
    let res;
    if (taskId) {
      res = await fetch(`/api/tasks/${taskId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
    } else {
      res = await fetch('/api/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
    }
    const data = await res.json();
    if (data.success) {
      closeModal('taskModal');
      const assignedNote = data.selected_model ? ` · 🤖 ${data.selected_model}` : '';
      showToast(taskId ? `Tarea actualizada${assignedNote}` : `Tarea creada en Pendientes${assignedNote}. Pulsa 🚀 Lanzar para arrancarla.`, 'success');
      if (!taskId) {
        switchFilterTab('pending');
      }
      await loadTasks(state.activeProjectId);
      renderProjectsList(projectSearchEl.value.toLowerCase());
    }
  } catch (err) {
    showToast('Error al guardar tarea', 'error');
  }
}

async function deleteTask(taskId) {
  if (!confirm('¿Estás seguro de eliminar esta tarea?')) return;

  try {
    const res = await fetch(`/api/tasks/${taskId}`, { method: 'DELETE' });
    const data = await res.json();
    if (data.success) {
      showToast('Tarea eliminada', 'info');
      await loadTasks(state.activeProjectId);
      renderProjectsList(projectSearchEl.value.toLowerCase());
    }
  } catch (err) {
    showToast('Error al eliminar tarea', 'error');
  }
}

// --------------------------------------------------------------------------
// TELEGRAM & SETTINGS
// --------------------------------------------------------------------------
async function testTelegram() {
  try {
    showToast('Enviando mensaje de prueba a Telegram...', 'info');
    const res = await fetch('/api/telegram/test', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast('¡Mensaje recibido en Telegram con éxito! Revisa tu móvil.', 'success');
    } else {
      showToast(`Fallo al enviar a Telegram: ${data.error}`, 'error');
    }
  } catch (err) {
    showToast('Error en la llamada a Telegram', 'error');
  }
}

async function openSettingsModal() {
  try {
    loadServices();
    const res = await fetch('/api/settings');
    const settings = await res.json();
    state.settings = settings;

    document.getElementById('settingBotToken').value = settings.telegram_bot_token || '';
    document.getElementById('settingChatId').value = settings.telegram_chat_id || '';
    document.getElementById('settingN8nWebhook').value = settings.n8n_webhook_url || '';
    document.getElementById('settingNotifyTelegram').checked = settings.notify_telegram_enabled !== 'false';
    document.getElementById('settingNotifyViaN8n').checked = settings.notify_via_n8n === 'true';
    const extEl = document.getElementById('settingTimeoutExternalMin');
    if (extEl) extEl.value = settings.queue_timeout_external_min || '10';
    const agyEl = document.getElementById('settingTimeoutAgyMin');
    if (agyEl) agyEl.value = settings.queue_timeout_agy_min || '25';
    const inactEl = document.getElementById('settingTimeoutInactivityMin');
    if (inactEl) inactEl.value = settings.queue_timeout_inactivity_min || '6';

    settingsModal.classList.add('open');
  } catch (err) {
    showToast('Error al cargar ajustes', 'error');
  }
}

async function saveSettings() {
  const payload = {
    telegram_bot_token: document.getElementById('settingBotToken').value.trim(),
    telegram_chat_id: document.getElementById('settingChatId').value.trim(),
    n8n_webhook_url: document.getElementById('settingN8nWebhook').value.trim(),
    notify_telegram_enabled: document.getElementById('settingNotifyTelegram').checked ? 'true' : 'false',
    notify_via_n8n: document.getElementById('settingNotifyViaN8n').checked ? 'true' : 'false',
    queue_timeout_external_min: (document.getElementById('settingTimeoutExternalMin')?.value || '10').trim(),
    queue_timeout_agy_min: (document.getElementById('settingTimeoutAgyMin')?.value || '25').trim(),
    queue_timeout_inactivity_min: (document.getElementById('settingTimeoutInactivityMin')?.value || '6').trim()
  };

  try {
    const res = await fetch('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.success) {
      closeModal('settingsModal');
      showToast('Ajustes guardados correctamente', 'success');
    }
  } catch (err) {
    showToast('Error al guardar ajustes', 'error');
  }
}

// --------------------------------------------------------------------------
// EXECUTION QUEUE & LIVE PROGRESS TRACKING
// --------------------------------------------------------------------------
function switchFilterTab(filterKey) {
  state.currentFilter = filterKey;
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.filter === filterKey);
  });
  if (filterKey === 'notes') {
    showNotesView();
    if (state.activeProjectId) {
      loadProjectNotes(state.activeProjectId);
    }
  } else {
    showTasksView();
    renderTasksList();
  }
}

function launchTask(taskId, direct = false) {
  if (direct) {
    executeDirectLaunch(taskId);
  } else {
    openLaunchModal(taskId);
  }
}

async function openLaunchModal(taskId) {
  let task = state.tasks.find(t => t.id === taskId);
  if (!task && state.activeProjectId) {
    try {
      const res = await fetch(`/api/projects/${state.activeProjectId}/tasks`);
      if (res.ok) {
        const tasks = await res.json();
        task = tasks.find(t => t.id === taskId);
      }
    } catch (e) {
      console.error(e);
    }
  }
  if (!task) {
    try {
      const res = await fetch(`/api/tasks/${taskId}`);
      if (res.ok) task = await res.json();
    } catch (e) {
      console.error(e);
    }
  }
  if (!task) {
    showToast('Tarea no encontrada', 'error');
    return;
  }

  document.getElementById('launchTaskId').value = task.id;
  document.getElementById('launchTaskTitle').value = task.title || '';
  document.getElementById('launchTaskPrompt').value = task.description || task.title || '';
  document.getElementById('launchTaskValidation').value = task.validation || task.milestone_description || '';
  const prioEl = document.getElementById('launchTaskPriority');
  if (prioEl) prioEl.value = task.priority || 'media';
  const mTypeEl = document.getElementById('launchTaskMilestoneType');
  if (mTypeEl) mTypeEl.value = task.milestone_type || 'manual';

  const propInit = (task.proposed_model || '').trim();
  const selInit = (task.selected_model || '').trim();
  _launchModelManuallyChanged = Boolean(selInit && propInit && selInit !== propInit);
  await _populateLaunchModelSelector(task.id, task);

  const modal = document.getElementById('launchModal');
  if (modal) modal.classList.add('open');
}

let _launchModelManuallyChanged = false;
let _launchAutoRefreshTimer = null;

function scheduleLaunchModelAutoRefresh() {
  if (_launchModelManuallyChanged) return;
  if (_launchAutoRefreshTimer) clearTimeout(_launchAutoRefreshTimer);
  _launchAutoRefreshTimer = setTimeout(() => {
    reevaluateLaunchModel(true);
  }, 380);
}

function _renderLaunchModelOptions(availableModels, selectedModel, proposedModel, reason) {
  const selectEl = document.getElementById('launchTaskModel');
  const reasonEl = document.getElementById('launchModelReason');
  if (!selectEl) return;

  const models = getAvailableModelsCatalog(availableModels);
  const chosen = (selectedModel || proposedModel || '').trim();
  selectEl.innerHTML = '';

  const autoOpt = document.createElement('option');
  autoOpt.value = 'auto';
  autoOpt.textContent = proposedModel
    ? `✨ Automático (propuesto IA: ${proposedModel})`
    : '✨ Automático (según análisis IA)';
  selectEl.appendChild(autoOpt);

  const names = new Set(models.map(m => m.name));
  if (chosen && !names.has(chosen)) {
    const opt = document.createElement('option');
    opt.value = chosen;
    opt.textContent = `🤖 ${chosen}`;
    selectEl.appendChild(opt);
  }
  models.forEach(m => {
    const opt = document.createElement('option');
    opt.value = m.name;
    const pct = m.quota_remaining_pct !== undefined ? `${m.quota_remaining_pct}%` : '100%';
    const statusTxt = m.is_exhausted ? 'AGOTADO' : `${pct} cuota`;
    const star = (proposedModel && m.name === proposedModel) ? ' ⭐ Propuesto IA' : '';
    opt.textContent = `${m.name} (${statusTxt})${star}`;
    selectEl.appendChild(opt);
  });

  if (chosen) {
    selectEl.value = chosen;
  }
  if (reasonEl) {
    const overrideNote = (chosen && proposedModel && chosen !== proposedModel)
      ? ` [✏️ Modificado manualmente · Propuesto por IA: ${proposedModel}]`
      : '';
    reasonEl.textContent = reason
      ? `💡 ${reason}${overrideNote}`
      : 'Selecciona el motor IA que ejecutará esta tarea.';
  }
}

async function _populateLaunchModelSelector(taskId, task) {
  const launchModeEl = document.getElementById('launchTaskEngineMode');
  if (launchModeEl) {
    launchModeEl.value = (task && task.engine_mode) ? task.engine_mode : 'auto';
  }
  const reasonEl = document.getElementById('launchModelReason');
  if (reasonEl) reasonEl.textContent = 'Evaluando complejidad de la tarea...';
  try {
    const res = await fetch(`/api/tasks/${taskId}/recommend-model`);
    if (res.ok) {
      const data = await res.json();
      _renderLaunchModelOptions(
        data.available_models,
        data.selected_model || task.selected_model,
        data.proposed_model || task.proposed_model,
        data.reason || task.model_selection_reason
      );
      return;
    }
  } catch (e) {
    console.error(e);
  }
  const fallbackEst = estimateClientModelForTask(task);
  _renderLaunchModelOptions(
    null,
    task.selected_model || task.proposed_model || fallbackEst.model,
    task.proposed_model || fallbackEst.model,
    task.model_selection_reason || fallbackEst.reason
  );
}

async function reevaluateLaunchModel(silent = false) {
  const title = document.getElementById('launchTaskTitle').value.trim();
  const description = document.getElementById('launchTaskPrompt').value.trim();
  const validation = document.getElementById('launchTaskValidation').value.trim();
  const priority = document.getElementById('launchTaskPriority') ? document.getElementById('launchTaskPriority').value : 'media';
  const milestone_type = document.getElementById('launchTaskMilestoneType') ? document.getElementById('launchTaskMilestoneType').value : 'manual';
  const engine_mode = document.getElementById('launchTaskEngineMode') ? document.getElementById('launchTaskEngineMode').value : 'auto';

  try {
    const res = await fetch('/api/tasks/recommend-model', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_id: state.activeProjectId || '',
        title,
        description,
        validation,
        priority,
        milestone_type,
        engine_mode
      })
    });
    if (res.ok) {
      const data = await res.json();
      _renderLaunchModelOptions(data.available_models, data.proposed_model, data.proposed_model, data.reason);
      if (!silent) {
        showToast(`🤖 Motor re-evaluado: ${data.proposed_model}`, 'info');
      }
    }
  } catch (e) {
    if (!silent) showToast('Error al re-evaluar motor IA', 'error');
  }
}

async function confirmLaunchTask() {
  const taskId = document.getElementById('launchTaskId').value;
  const title = document.getElementById('launchTaskTitle').value.trim();
  const description = document.getElementById('launchTaskPrompt').value.trim();
  const validation = document.getElementById('launchTaskValidation').value.trim();
  const priority = document.getElementById('launchTaskPriority') ? document.getElementById('launchTaskPriority').value : 'media';
  const milestone_type = document.getElementById('launchTaskMilestoneType') ? document.getElementById('launchTaskMilestoneType').value : 'manual';
  const selected_model = document.getElementById('launchTaskModel') ? document.getElementById('launchTaskModel').value : '';
  const engine_mode = document.getElementById('launchTaskEngineMode') ? document.getElementById('launchTaskEngineMode').value : 'auto';

  if (!title) {
    showToast('El título no puede estar vacío', 'error');
    return;
  }
  if (!description) {
    showToast('La descripción del prompt no puede estar vacía', 'error');
    return;
  }
  if (!validation) {
    showToast('Por favor define claramente cómo se va a validar la tarea', 'error');
    return;
  }

  const payload = {
    title,
    description,
    validation,
    milestone_description: validation,
    priority,
    milestone_type,
    selected_model,
    engine_mode,
    start_runner: true
  };

  try {
    const res = await fetch(`/api/tasks/${taskId}/launch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.success) {
      if (!data.runner_started) {
        try { await fetch('/api/queue/run', { method: 'POST' }); } catch (_) {}
      }
      closeModal('launchModal');
      const modelNote = data.selected_model ? ` · 🤖 ${data.selected_model}` : '';
      showToast(`🚀 Tarea #${taskId} guardada y puesta en ejecución (#${data.queue_order || 'en secuencia'}${modelNote})`, 'success');
      await loadTasks(state.activeProjectId);
      renderProjectsList(projectSearchEl.value.toLowerCase());
      await refreshGlobalQueueBadge();
    } else {
      showToast(data.error || 'No se pudo lanzar la tarea', 'error');
    }
  } catch (err) {
    showToast('Error al lanzar la tarea', 'error');
  }
}

async function executeDirectLaunch(taskId) {
  try {
    const res = await fetch(`/api/tasks/${taskId}/launch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ start_runner: true })
    });
    const data = await res.json();
    if (data.success) {
      if (!data.runner_started) {
        try { await fetch('/api/queue/run', { method: 'POST' }); } catch (_) {}
      }
      showToast(`🚀 Tarea puesta en ejecución en Cola Global (#${data.queue_order || 'en secuencia'})`, 'success');
      await loadTasks(state.activeProjectId);
      renderProjectsList(projectSearchEl.value.toLowerCase());
      await refreshGlobalQueueBadge();
    } else {
      showToast(data.error || 'No se pudo lanzar la tarea', 'error');
    }
  } catch (err) {
    showToast('Error al lanzar la tarea', 'error');
  }
}

async function pauseTask(taskId) {
  try {
    const res = await fetch(`/api/tasks/${taskId}/pause`, { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast('⏸️ Tarea devuelta a Pendientes', 'info');
      await loadTasks(state.activeProjectId);
      refreshGlobalQueueBadge();
    }
  } catch (err) {
    showToast('Error al pausar tarea', 'error');
  }
}

let activeProgressTaskId = null;
let activeProgressStage = null;

function openProgressModal(taskId) {
  const task = state.tasks.find(t => t.id === taskId);
  if (!task) return;
  activeProgressTaskId = taskId;
  activeProgressStage = null;

  const pct = task.progress_pct || 10;
  document.getElementById('progressTaskTitle').textContent = `Tarea: "${task.title}"`;
  document.getElementById('progressRange').value = pct;
  document.getElementById('progressPctLabel').textContent = `${pct}%`;
  document.getElementById('progressStepInput').value = task.current_step || '';
  document.getElementById('progressNoteInput').value = '';
  const notifBox = document.getElementById('progressNotifyTelegram');
  if (notifBox) notifBox.checked = true;

  document.getElementById('progressModal').classList.add('open');
}

function setProgressPreset(pct, stepText, stage = null) {
  document.getElementById('progressRange').value = pct;
  document.getElementById('progressPctLabel').textContent = `${pct}%`;
  document.getElementById('progressStepInput').value = stepText;
  activeProgressStage = stage;
}

async function saveTaskProgress() {
  if (!activeProgressTaskId) return;
  const pct = parseInt(document.getElementById('progressRange').value, 10);
  const step = document.getElementById('progressStepInput').value.trim();
  const note = document.getElementById('progressNoteInput').value.trim();
  const notifBox = document.getElementById('progressNotifyTelegram');
  const notifyTg = notifBox ? notifBox.checked : true;

  try {
    const res = await fetch(`/api/tasks/${activeProgressTaskId}/progress`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        progress_pct: pct,
        current_step: step,
        note: note,
        stage: activeProgressStage,
        notify_telegram: notifyTg,
        author: 'Guillermo'
      })
    });
    const data = await res.json();
    if (data.success) {
      closeModal('progressModal');
      activeProgressStage = null;
      if (data.auto_completed || pct >= 100) {
        showToast('¡Tarea al 100% completada automáticamente y enviada a Telegram!', 'success');
      } else {
        const tgMsg = data.telegram_notified ? ' (📱 notificado a Telegram)' : '';
        showToast(`Progreso actualizado (${pct}%)${tgMsg}`, 'success');
      }
      await loadProjects();
      await loadTasks(state.activeProjectId);
      refreshGlobalQueueBadge();
    }
  } catch (err) {
    showToast('Error al guardar el avance', 'error');
  }
}

async function copyAllLaunchedQueue() {
  try {
    const url = state.activeProjectId ? `/api/queue?project_id=${state.activeProjectId}` : '/api/queue';
    const res = await fetch(url);
    const data = await res.json();
    if (data.success && data.master_prompt) {
      await navigator.clipboard.writeText(data.master_prompt);
      showToast(`📋 Orden de ${data.count} tarea(s) copiada al portapapeles. Pégala en Antigravity o di: "Ponte con las tareas lanzadas"`, 'success');
    } else {
      showToast('No hay tareas en progreso en este proyecto para copiar.', 'info');
    }
  } catch (err) {
    showToast('Error al copiar la cola de tareas', 'error');
  }
}

async function refreshGlobalQueueBadge() {
  try {
    const res = await fetch('/api/queue');
    const data = await res.json();
    if (!data.success) return;
    state.lastQueueData = data;

    const runner = data.runner || {};
    const total = data.total_global ?? data.count ?? (data.tasks ? data.tasks.length : 0);

    const btnSRun = document.getElementById('btnSidebarRunQueue');
    const btnSPause = document.getElementById('btnSidebarPauseQueue');
    const chip = document.getElementById('queueRunnerChip');
    const countEl = document.getElementById('globalQueueCount');
    if (countEl) countEl.textContent = total;

    // Actualizar botones de la barra lateral derecha
    if (runner.running) {
      if (btnSRun) btnSRun.style.display = 'none';
      if (btnSPause) btnSPause.style.display = 'inline-flex';
      if (chip) {
        chip.className = 'queue-runner-chip running';
        chip.innerHTML = '⚡ En marcha (avance continuo)';
      }
    } else {
      if (btnSPause) btnSPause.style.display = 'none';
      if (total > 0) {
        if (btnSRun) btnSRun.style.display = 'inline-flex';
        if (chip) {
          chip.className = 'queue-runner-chip paused';
          chip.innerHTML = '⏸️ En pausa · Pulsa ▶️ Avanzar';
        }
      } else {
        if (btnSRun) btnSRun.style.display = 'inline-flex';
        if (chip) {
          chip.className = 'queue-runner-chip';
          chip.innerHTML = '🟢 Sin tareas';
        }
      }
    }

    renderGlobalQueueLiveDetail(data, state.telemetry);
  } catch (err) {
    // silent fail on background poll
  }
}

function cleanTaskStepText(raw) {
  if (!raw) return '';
  return String(raw)
    .replace(/^\[\d{2}:\d{2}:\d{2}\]\s*(\[RUNNER\])?\s*/i, '')
    .replace(/^\[\d{1,3}%\]\s*(?:💡\s*Plan:|⚙️\s*Desarrollo:|🧪\s*Validación:)?\s*/i, '')
    .replace(/^(?:Ya se ha pensado en cómo implementarlo|Comienza el desarrollo|Ha acabado el desarrollo y ahora comienza la validación)\s*:\s*/i, '')
    .trim();
}

function buildTaskChecklistHtml(activeTask, pct, stepText) {
  const summaries = activeTask.stage_summaries || {};
  const isCompleted = activeTask.status === 'completed' || pct >= 100;

  const steps = [
    {
      key: 'plan',
      label: 'Planificación',
      fallback: 'Analizar código y definir estrategia',
      state: isCompleted || pct >= 50 ? 'done' : 'active'
    },
    {
      key: 'development',
      label: 'Desarrollo',
      fallback: 'Editar archivos e implementar cambios',
      state: isCompleted || pct >= 80 ? 'done' : (pct >= 50 ? 'active' : 'pending')
    },
    {
      key: 'validation',
      label: 'Validación',
      fallback: 'Ejecutar pruebas y verificar objetivo',
      state: isCompleted || pct >= 95 ? 'done' : (pct >= 80 ? 'active' : 'pending')
    },
    {
      key: 'check',
      label: 'Check y cierre',
      fallback: 'Docs, OneNote, GitHub, Skills y Telegram',
      state: isCompleted ? 'done' : (pct >= 95 ? 'active' : 'pending')
    }
  ];

  const doneCount = steps.filter(s => s.state === 'done').length;
  const scopeRaw = (activeTask.milestone_description || activeTask.description || '').trim();
  const scopeClean = scopeRaw.replace(/\s+/g, ' ');
  const scopeShort = scopeClean.length > 125 ? `${scopeClean.slice(0, 122)}…` : scopeClean;

  const itemsHtml = steps.map(s => {
    const icon = s.state === 'done'
      ? '<span class="task-check-icon done">✓</span>'
      : (s.state === 'active'
          ? '<span class="task-check-icon active">●</span>'
          : '<span class="task-check-icon pending">○</span>');

    let detail = cleanTaskStepText(summaries[s.key] || '');
    if (!detail && s.state === 'active') {
      const cleanedCurrent = cleanTaskStepText(stepText);
      if (cleanedCurrent && !/^Ejecutando con /i.test(cleanedCurrent) && !/^Ejecutando tarea autónoma/i.test(cleanedCurrent)) {
        detail = cleanedCurrent;
      }
    }
    const subText = detail || (s.state === 'active' ? s.fallback : '');
    const subHtml = subText
      ? `<div class="task-check-sub" title="${escapeHtml(subText)}">${escapeHtml(subText)}</div>`
      : '';

    return `
      <div class="task-check-item ${s.state}">
        ${icon}
        <div class="task-check-body">
          <div class="task-check-title">${escapeHtml(s.label)}</div>
          ${subHtml}
        </div>
      </div>
    `;
  }).join('');

  return `
    <div class="queue-live-checklist-box">
      <div class="queue-live-checklist-header">
        <span class="queue-live-step-label">✅ Seguimiento de la tarea</span>
        <span class="task-check-counter">${doneCount}/${steps.length}</span>
      </div>
      ${scopeShort ? `<div class="task-check-scope" title="${escapeHtml(scopeClean)}">🎯 ${escapeHtml(scopeShort)}</div>` : ''}
      <div class="task-check-list">
        ${itemsHtml}
      </div>
    </div>
  `;
}

function renderGlobalQueueLiveDetail(queueData, telemetryData) {
  const container = document.getElementById('queueLiveDetail');
  if (!container) return;

  const qData = queueData || state.lastQueueData || {};
  const tData = telemetryData || state.telemetry || {};
  const robot = tData.robot || {};
  const runner = robot.runner || qData.runner || {};
  const tasks = qData.tasks || [];
  const total = qData.total_global ?? qData.count ?? tasks.length ?? 0;
  const isRunning = !!runner.running;

  // Actualizar también el contador en el botón de secuencia
  const countEl = document.getElementById('globalQueueCount');
  if (countEl) countEl.textContent = total;
  const chip = document.getElementById('queueRunnerChip');

  if (isRunning) {
    if (chip) {
      chip.className = 'queue-runner-chip running';
      chip.innerHTML = '⚡ En marcha (avance continuo)';
    }

    const activeTaskId = runner.current_task_id;
    const activeTask = tasks.find(t => t.id === activeTaskId) ||
                       (state.tasks && state.tasks.find(t => t.id === activeTaskId)) ||
                       {
                         id: activeTaskId,
                         title: runner.current_task_title || 'Tarea en proceso',
                         project_name: runner.current_project_name || 'JARVIS',
                         progress_pct: 35,
                         current_step: runner.last_log
                       };

    const projName = activeTask.project_name || runner.current_project_name || 'Proyecto';
    const proj = state.projects && state.projects.find(p => p.name === projName || p.id === activeTask.project_id || p.folder_name === activeTask.folder_name);
    const projIcon = proj?.icon || '📁';

    // Determinar porcentaje y paso actual
    let pct = 20;
    if (activeTask.progress_pct !== undefined && activeTask.progress_pct !== null && activeTask.progress_pct > 0) {
      pct = activeTask.progress_pct;
    }

    // Obtener texto del paso actual
    let stepText = activeTask.current_step;
    if (!stepText || stepText === '🚀 En cola de lanzamiento (lista para ejecutar)') {
      stepText = runner.last_log || 'Ejecutando tarea autónoma en segundo plano...';
    }
    // Limpiar timestamp del log si viene con formato [12:00:00] [RUNNER]
    stepText = stepText.replace(/^\[\d{2}:\d{2}:\d{2}\]\s*(\[RUNNER\])?\s*/i, '');

    const modelName = runner.current_model || activeTask.selected_model || activeTask.proposed_model || 'Gemini 4 Carbon (Medium)';
    const activeProposed = (activeTask.proposed_model || '').trim();
    const activeOriginTag = (activeProposed && modelName !== activeProposed)
      ? `<span class="model-origin-pill manual" title="Propuesto IA: ${escapeHtml(activeProposed)}">✏️ Manual</span>`
      : `<span class="model-origin-pill proposed">✨ IA</span>`;

    let elapsedStr = '';
    if (runner.started_at) {
      try {
        const startMs = new Date(runner.started_at).getTime();
        const diffSec = Math.max(0, Math.floor((Date.now() - startMs) / 1000));
        elapsedStr = formatElapsedSeconds(diffSec);
      } catch (_) {}
    }

    // Próxima tarea en cola de ejecución
    const upcomingTasks = tasks.filter(t => t.id !== activeTaskId);
    let nextPreviewHtml = '';
    if (upcomingTasks.length > 0) {
      const nextTask = upcomingTasks[0];
      const nextProj = state.projects && state.projects.find(p => p.name === nextTask.project_name || p.id === nextTask.project_id);
      const nextIcon = nextProj?.icon || '📁';
      const nextModel = nextTask.selected_model || nextTask.proposed_model || '';
      const nextModelBadge = nextModel ? ` · <span style="color:#c4b5fd;">🤖 ${escapeHtml(nextModel)}</span>` : '';
      const extraCount = upcomingTasks.length - 1;
      const extraText = extraCount > 0 ? ` <strong style="color:#a855f7;">(+${extraCount} más en espera)</strong>` : '';
      nextPreviewHtml = `
        <div class="queue-next-preview" title="Siguiente en cola: #${nextTask.id} - ${escapeHtml(nextTask.title)} (${escapeHtml(nextTask.project_name || '')})">
          <span>⏭️ <b>Siguiente:</b> #${nextTask.id} ${escapeHtml(nextTask.title)} <small style="opacity:0.85;">[${nextIcon} ${escapeHtml(nextTask.project_name || '')}]${nextModelBadge}</small>${extraText}</span>
        </div>
      `;
    }

    container.innerHTML = `
      <div class="queue-live-running-card">
        <div class="queue-live-proj-row">
          <span class="queue-live-proj-badge" title="${escapeHtml(projName)}">
            <span>${projIcon}</span> <span>${escapeHtml(projName)}</span>
          </span>
          <span class="badge badge-accent">#${activeTask.id}</span>
        </div>
        <div class="queue-live-task-title" title="${escapeHtml(activeTask.title)}">
          ${escapeHtml(activeTask.title)}
        </div>
        ${buildTaskChecklistHtml(activeTask, pct, stepText)}
        <div class="queue-live-progress-row">
          <span style="font-size:0.68rem; color:#94a3b8;">Progreso de la tarea</span>
          <span class="active-task-pct">${pct}%</span>
        </div>
        <div class="active-task-bar-bg">
          <div class="active-task-bar-fill" style="width: ${pct}%;"></div>
        </div>
        <div class="queue-live-meta-row">
          <span style="display:inline-flex; align-items:center; gap:0.3rem; flex-wrap:wrap;">🤖 ${escapeHtml(modelName)} ${activeOriginTag}</span>
          ${elapsedStr ? `<span>⏱️ ${elapsedStr}</span>` : '<span>⚡ En marcha</span>'}
          <span style="color:#34d399; font-weight:600;">● Ejecutando</span>
        </div>
        ${nextPreviewHtml}
      </div>
    `;
  } else if (total > 0) {
    if (chip) {
      chip.className = 'queue-runner-chip paused';
      chip.innerHTML = '⏸️ En pausa · Pulsa ▶️ Avanzar';
    }

    const nextTask = tasks[0];
    const projName = nextTask?.project_name || 'Proyecto';
    const proj = state.projects && state.projects.find(p => p.name === projName || p.id === nextTask?.project_id);
    const projIcon = proj?.icon || '📁';
    const remainingCount = tasks.length > 1 ? tasks.length - 1 : 0;
    const moreText = remainingCount > 0 ? ` <span style="color:#a855f7;">(+${remainingCount} más en cola)</span>` : '';

    container.innerHTML = `
      <div class="queue-idle-box">
        <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:0.25rem;">
          <span style="font-weight:700; color:#cbd5e1;">⏸️ Cola en pausa (${total} ${total === 1 ? 'tarea' : 'tareas'})</span>
          <span class="badge" style="background:rgba(255,255,255,0.06); font-size:0.65rem;">Lista</span>
        </div>
        ${nextTask ? `
          <div class="queue-next-preview" style="text-align:left; border-left-color:#38bdf8;" title="${escapeHtml(nextTask.title)}">
            <span>▶️ <b>Próxima a ejecutar:</b> #${nextTask.id} ${escapeHtml(nextTask.title)} <small style="opacity:0.85;">[${projIcon} ${escapeHtml(projName)}]</small>${moreText}</span>
            <div style="margin-top:0.35rem; display:flex; align-items:center; gap:0.35rem; flex-wrap:wrap;">
              <span style="font-size:0.68rem; color:#c4b5fd; font-weight:600;">🤖 Motor:</span>
              <select class="gq-model-select" style="font-size:0.7rem; padding:0.18rem 0.4rem; max-width:210px;" aria-label="Cambiar motor próxima tarea #${nextTask.id}" onchange="changeTaskModelInline(${nextTask.id}, this.value)" title="${escapeHtml(nextTask.model_selection_reason || 'Cambiar motor IA asignado')}">
                ${buildInlineModelOptionsHtml(nextTask.selected_model || nextTask.proposed_model || '', nextTask.proposed_model || '', false)}
              </select>
            </div>
          </div>
        ` : ''}
        <div style="font-size:0.68rem; color:#94a3b8; margin-top:0.35rem;">
          Pulsa <b>▶️ Avanzar</b> para iniciar la ejecución continua de la secuencia.
        </div>
      </div>
    `;
  } else {
    if (chip) {
      chip.className = 'queue-runner-chip';
      chip.innerHTML = '🟢 Sin tareas';
    }

    container.innerHTML = `
      <div class="queue-idle-box">
        <div style="font-size:1.15rem; margin-bottom:0.15rem;">🟢</div>
        <strong style="color:#e2e8f0; font-size:0.75rem;">Cola de Ejecución Vacía</strong>
        <span>No hay tareas en progreso en la cola global. Pulsa 🚀 Lanzar Tarea en cualquier proyecto para poner tareas en cola.</span>
      </div>
    `;
  }
}

async function openGlobalQueueModal() {
  document.getElementById('globalQueueModal').classList.add('open');
  await loadGlobalQueueModal();
}

async function loadGlobalQueueModal() {
  try {
    const res = await fetch('/api/queue');
    const data = await res.json();
    if (!data.success) return;

    const badge = document.getElementById('globalQueueTopCount');
    if (badge) badge.textContent = data.total_global ?? 0;

    // Estado en vivo del Worker Autónomo + Watchdog
    const wd = data.watchdog || {};
    const runner = data.runner || {};
    const dot = document.getElementById('gqLiveDot');
    const agentLabel = document.getElementById('gqAgentLabel');
    const summaryText = document.getElementById('gqSummaryText');
    const runnerLogEl = document.getElementById('gqRunnerLog');
    const btnRun = document.getElementById('btnRunGlobalQueue');
    const btnStop = document.getElementById('btnStopGlobalQueue');

    if (btnRun && btnStop) {
      btnRun.style.display = runner.running ? 'none' : 'inline-flex';
      btnStop.style.display = runner.running ? 'inline-flex' : 'none';
    }

    if (dot && agentLabel && summaryText) {
      dot.className = 'gq-live-dot';
      if (runner.running) {
        dot.classList.add('working');
        agentLabel.textContent = `⚙️ Worker Autónomo Activo: "${runner.current_task_title || 'Iniciando...'}" · ${runner.current_model || ''}`;
      } else if (wd.state === 'working') {
        dot.classList.add('working');
        agentLabel.textContent = `${wd.label || '⚡ Trabajando ahora mismo'} · ${wd.active_model || 'Gemini'}`;
      } else if (wd.state === 'quota_error') {
        dot.classList.add('error');
        agentLabel.textContent = wd.label || '⚠️ Cuota agotada';
      } else {
        agentLabel.textContent = `${wd.label || '🟢 Parado / Esperando órdenes'} · ${wd.active_model || 'Gemini'}`;
      }
      summaryText.textContent = `${data.total_global || 0} en progreso (cola activa) · ${data.total_pending || 0} pendientes entre todos los proyectos`;
    }

    if (runnerLogEl) {
      runnerLogEl.textContent = runner.last_log || '';
    }

    const listEl = document.getElementById('globalQueueList');
    if (!listEl) return;
    listEl.innerHTML = '';

    if (!data.tasks || data.tasks.length === 0) {
      listEl.innerHTML = `
        <div class="empty-state" style="padding: 2rem;">
          <div class="empty-icon">🚀</div>
          <h3>La Cola Global está vacía</h3>
          <p>Ve a la pestaña <b>Pendientes</b> de cualquier proyecto y pulsa <b>🚀 Lanzar Tarea</b> para añadir tareas aquí.</p>
        </div>
      `;
      return;
    }

    data.tasks.forEach((t, idx) => {
      const pct = t.progress_pct || 10;
      const stepText = t.current_step || '🚀 En cola de lanzamiento (lista para ejecutar)';
      const isFirst = idx === 0;
      const isLast = idx === data.tasks.length - 1;

      const tEst = estimateClientModelForTask(t);
      const tProposed = (t.proposed_model || '').trim() || tEst.model;
      const tSelected = (t.selected_model || '').trim() || tProposed;
      const tReason = (t.model_selection_reason || '').trim() || tEst.reason;
      const tIsOverridden = Boolean(tSelected && tProposed && tSelected !== tProposed);
      const tOriginPill = tIsOverridden
        ? `<span class="model-origin-pill manual" title="Propuesto por IA: ${escapeHtml(tProposed)}">✏️ Manual</span>`
        : `<span class="model-origin-pill proposed" title="Motor óptimo propuesto tras analizar complejidad">✨ Propuesto IA</span>`;

      const row = document.createElement('div');
      row.className = 'global-queue-item';
      row.innerHTML = `
        <div class="gq-item-main">
          <div class="gq-order-badge">#${idx + 1}</div>
          <div class="gq-item-info">
            <div class="gq-item-meta" style="flex-wrap:wrap; gap:0.35rem;">
              <span class="gq-project-pill">${t.project_icon || '📁'} ${t.project_name}</span>
              <span class="priority-tag priority-${t.priority}">${t.priority}</span>
              ${tOriginPill}
              <select class="gq-model-select" aria-label="Motor IA tarea #${t.id}" onchange="changeTaskModelInline(${t.id}, this.value)" title="${escapeHtml(tReason)}">
                ${buildInlineModelOptionsHtml(tSelected, tProposed, false)}
              </select>
              <button type="button" class="btn btn-xs btn-outline" onclick="changeTaskModelInline(${t.id}, 'auto', true)" title="Re-evaluar automáticamente el mejor motor para esta tarea">🔄 IA</button>
            </div>
            <div class="gq-item-title">${t.title}</div>
            <div style="font-size:0.71rem; color:var(--text-muted); margin-bottom:0.2rem;">💡 ${escapeHtml(tReason)}</div>
            <div class="gq-item-progress-row">
              <div class="gq-mini-bar-bg">
                <div class="gq-mini-bar-fill" style="width: ${pct}%;"></div>
              </div>
              <strong>${pct}%</strong>
              <span>— ${stepText}</span>
            </div>
          </div>
        </div>
        <div class="gq-actions">
          <button class="btn btn-secondary btn-small" onclick="moveGlobalQueueTask(${t.id}, 'up')" ${isFirst ? 'disabled style="opacity:0.35;cursor:not-allowed;"' : ''} title="Subir prioridad en la secuencia">⬆️</button>
          <button class="btn btn-secondary btn-small" onclick="moveGlobalQueueTask(${t.id}, 'down')" ${isLast ? 'disabled style="opacity:0.35;cursor:not-allowed;"' : ''} title="Bajar prioridad en la secuencia">⬇️</button>
          <button class="btn btn-secondary btn-small" onclick="goToProjectFromQueue('${t.project_id}')" title="Ir a este proyecto">🔗 Ir</button>
          <button class="btn btn-secondary btn-small" onclick="pauseFromGlobalQueue(${t.id})" title="Pausar y sacar de la cola activa">⏸️</button>
        </div>
      `;
      listEl.appendChild(row);
    });
  } catch (err) {
    showToast('Error al cargar la Cola Global', 'error');
  }
}

async function moveGlobalQueueTask(taskId, direction) {
  try {
    const res = await fetch(`/api/queue/${taskId}/move/${direction}`, { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      await loadGlobalQueueModal();
    }
  } catch (err) {
    showToast('Error al reordenar la secuencia', 'error');
  }
}

function goToProjectFromQueue(projectId) {
  closeModal('globalQueueModal');
  selectProject(projectId);
}

async function pauseFromGlobalQueue(taskId) {
  try {
    const res = await fetch(`/api/tasks/${taskId}/pause`, { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast('⏸️ Tarea pausada y devuelta a Pendientes', 'info');
      await loadGlobalQueueModal();
      if (state.activeProjectId) {
        await loadTasks(state.activeProjectId);
      }
    }
  } catch (err) {
    showToast('Error al pausar tarea', 'error');
  }
}

async function copyGlobalQueueSequence() {
  try {
    const res = await fetch('/api/queue');
    const data = await res.json();
    if (data.success && data.master_prompt) {
      await navigator.clipboard.writeText(data.master_prompt);
      showToast(`📋 Secuencia completa (${data.count} tareas) copiada. Pégala en Antigravity o di: "Ejecuta la cola global"`, 'success');
    } else {
      showToast('No hay tareas en la Cola Global para copiar.', 'info');
    }
  } catch (err) {
    showToast('Error al copiar la secuencia global', 'error');
  }
}

async function runGlobalQueueNow() {
  try {
    showToast('▶️ Iniciando avance continuo de la Cola Global...', 'info');
    const res = await fetch('/api/queue/run', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast('🚀 ¡Secuencia en marcha! El robot ejecutará todas las tareas en cola automáticamente.', 'success');
      await refreshGlobalQueueBadge();
      const gqModal = document.getElementById('globalQueueModal');
      if (gqModal && gqModal.classList.contains('open')) {
        await loadGlobalQueueModal();
      }
    } else {
      showToast(data.error || 'No se pudo iniciar la ejecución', 'error');
    }
  } catch (err) {
    showToast('Error al arrancar la Cola Global', 'error');
  }
}

async function stopGlobalQueueNow() {
  try {
    const res = await fetch('/api/queue/stop', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast('⏸️ Cola puesta en pausa. Las tareas quedan preparadas para cuando pulses ▶️ Avanzar.', 'info');
      await refreshGlobalQueueBadge();
      const gqModal = document.getElementById('globalQueueModal');
      if (gqModal && gqModal.classList.contains('open')) {
        await loadGlobalQueueModal();
      }
    }
  } catch (err) {
    showToast('Error al detener la ejecución', 'error');
  }
}

// --------------------------------------------------------------------------
// CONSOLA LATERAL DE ACTIVIDAD & SEGUIMIENTO EN VIVO EN LA PÁGINA PRINCIPAL
// --------------------------------------------------------------------------
state.consoleFilter = 'runner';
state.trackingMode = 'queue';
state.sidebarTopTab = 'queue';
state.consoleSelectedProject = 'active';
state.telemetry = null;
let activityConsoleTicks = 0;

function setSidebarTopTab(tab) {
  state.sidebarTopTab = tab;
  state.trackingMode = tab === 'esios' ? 'esios' : 'queue';

  const tabQueue = document.getElementById('tabBtnQueue');
  const tabEsios = document.getElementById('btnTrackEsios');
  const queuePanel = document.getElementById('globalQueuePanel');
  const esiosPanel = document.getElementById('esiosTrackingPanel');

  if (tab === 'esios') {
    if (tabQueue) tabQueue.classList.remove('active');
    if (tabEsios) tabEsios.classList.add('active');
    if (queuePanel) queuePanel.style.display = 'none';
    if (esiosPanel) esiosPanel.style.display = 'flex';
  } else {
    if (tabQueue) tabQueue.classList.add('active');
    if (tabEsios) tabEsios.classList.remove('active');
    if (queuePanel) queuePanel.style.display = 'flex';
    if (esiosPanel) esiosPanel.style.display = 'none';
  }

  if (state.telemetry) {
    renderSelectedTrackingCard(state.telemetry);
  }
}

function setTrackingMode(mode) {
  setSidebarTopTab(mode === 'esios' ? 'esios' : 'queue');
}

function onSidebarProjectSelectChange(projectId) {
  if (projectId && projectId !== state.activeProjectId) {
    selectProject(projectId);
  }
}

function onConsoleProjectFilterChange(projectId) {
  state.consoleSelectedProject = projectId;
  renderConsoleTerminal();
}

function goToConsoleSelectedProject() {
  const targetId = state.consoleSelectedProject === 'active' ? state.activeProjectId : state.consoleSelectedProject;
  if (targetId && targetId !== state.activeProjectId) {
    selectProject(targetId);
    showToast('Cambiado al proyecto seleccionado', 'info');
  }
}

function setConsoleFilter(filter) {
  if (filter === 'all' || filter === 'project' || filter === 'robot') filter = 'runner';
  state.consoleFilter = filter;
  document.querySelectorAll('.console-filter-btn').forEach(btn => {
    btn.classList.toggle('active', btn.getAttribute('data-filter') === filter);
  });

  const contextLabel = document.getElementById('terminalContextLabel');
  if (contextLabel) {
    if (filter === 'robot') {
      contextLabel.textContent = '⚡ JARVIS · Actividad Unificada';
    } else if (filter === 'runner') {
      contextLabel.textContent = '🤖 Runner Autónomo & Cola Global';
    } else if (filter === 'esios') {
      contextLabel.textContent = '⚡ Stream en vivo: Ingesta ESIOS (:8050 · TimescaleDB)';
    }
  }

  renderConsoleTerminal();
}

// Marca de limpieza por filtro: guarda la última línea vista para ocultar todo lo anterior.
const consoleClearMarks = { runner: null, esios: null };

function clearActivityTerminal() {
  const data = state.telemetry || {};
  const filter = state.consoleFilter === 'esios' ? 'esios' : 'runner';
  const logs = filter === 'esios' ? ((data.esios || {}).logs || []) : (((data.robot || {}).runner || {}).history || []);
  const clean = logs.map(l => (l || '').trim()).filter(Boolean);
  consoleClearMarks[filter] = { last: clean.length ? clean[clean.length - 1] : null };
  renderConsoleTerminal();
}

function applyConsoleClearMark(filter, lines) {
  const mark = consoleClearMarks[filter];
  if (!mark || mark.last === null) return lines;
  const idx = lines.lastIndexOf(mark.last);
  if (idx >= 0) return lines.slice(idx + 1);
  consoleClearMarks[filter] = null; // la marca salió del historial acotado
  return lines;
}

function clearConsoleView() {
  clearActivityTerminal();
}

function openServiceUrl(url) {
  window.open(window.resolveRemoteUrl ? window.resolveRemoteUrl(url) : url, '_blank');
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

async function startService(serviceId) {
  showToast(`Arrancando servicio (${serviceId})...`, 'info');
  try {
    const res = await fetch(`/api/services/${encodeURIComponent(serviceId)}/start?open_browser=false`, { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast(`${data.name || serviceId} iniciado en segundo plano`, 'success');
      loadServices();
      updateActivityConsole();
    } else {
      showToast(data.error || `No se pudo iniciar ${serviceId}`, 'error');
    }
  } catch (err) {
    showToast(`Error arrancando ${serviceId}`, 'error');
  }
}

async function triggerEsiosSync() {
  const btn = document.getElementById('btnEsiosQuickSync');
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span class="btn-icon">⏳</span> Iniciando...';
  }
  try {
    const res = await fetch('/api/services/esios/start', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast(data.message || 'Sincronización de energía iniciada', 'success');
      updateActivityConsole();
      setTimeout(updateActivityConsole, 600);
      setTimeout(updateActivityConsole, 1800);
    } else {
      showToast(data.error || 'No se pudo iniciar la sincronización', 'error');
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '▶️ Iniciar Sincronización';
      }
    }
  } catch (err) {
    showToast('Error conectando con el servicio ESIOS', 'error');
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '▶️ Iniciar Sincronización';
    }
  }
}

function formatElapsedSeconds(sec) {
  const m = Math.floor(sec / 60).toString().padStart(2, '0');
  const s = (sec % 60).toString().padStart(2, '0');
  return `${m}:${s}`;
}

async function updateActivityConsole() {
  activityConsoleTicks++;
  try {
    const res = await fetch('/api/services/monitor');
    if (!res.ok) return;
    const data = await res.json();
    if (!data.success) return;

    state.telemetry = data;
    const esios = data.esios || {};
    const robot = data.robot || {};
    const runner = robot.runner || {};

    // 1. Badge en vivo de la cabecera
    const liveBadge = document.getElementById('activityLiveBadge');
    if (liveBadge) {
      if (runner.running || esios.status === 'running') {
        liveBadge.className = 'activity-live-badge running';
        liveBadge.innerHTML = '⚡ Ejecutando';
      } else {
        liveBadge.className = 'activity-live-badge online';
        liveBadge.innerHTML = '🟢 En Vivo';
      }
    }

    // 2. Actualizar panel de cola global y tarjeta de seguimiento
    renderGlobalQueueLiveDetail(state.lastQueueData, data);
    renderSelectedTrackingCard(data);

    // 3. Renderizar consola de logs con filtros
    renderConsoleTerminal();

    // 4. Refrescar cola global periódicamente si está corriendo
    if (activityConsoleTicks % 3 === 0) {
      refreshGlobalQueueBadge();
    }

    // 4. Si hay una tarea en progreso en el proyecto activo, refrescar tareas periódicamente
    if (activityConsoleTicks % 2 === 0 && state.activeProjectId) {
      const hasActive = (state.tasks || []).some(t => t.status === 'in_progress');
      if (hasActive || runner.running) {
        const activeTag = document.activeElement ? document.activeElement.tagName : '';
        const isTyping = ['INPUT', 'TEXTAREA', 'SELECT'].includes(activeTag);
        if (!isTyping) {
          loadTasks(state.activeProjectId, true);
        }
      }
    }
  } catch (err) {
    console.warn('Error actualizando consola de actividad lateral:', err);
  }
}

function renderSelectedTrackingCard(data) {
  const progressAreaEl = document.getElementById('sidebarProgressArea');
  const esiosStatusChip = document.getElementById('esiosStatusChip');

  const esios = data.esios || {};
  const isRunning = esios.status === 'running';

  // Actualizar chip en la pestaña superior
  if (esiosStatusChip) {
    if (isRunning) {
      esiosStatusChip.className = 'esios-status-chip running';
      esiosStatusChip.textContent = '⚡ Ingesta Activa';
    } else if (esios.status === 'failed') {
      esiosStatusChip.className = 'esios-status-chip stopped';
      esiosStatusChip.textContent = '❌ Error';
    } else if (!esios.online) {
      esiosStatusChip.className = 'esios-status-chip stopped';
      esiosStatusChip.textContent = '🔴 Apagado';
    } else {
      esiosStatusChip.className = 'esios-status-chip';
      esiosStatusChip.textContent = '✅ Listo';
    }
  }

  if (!progressAreaEl) return;

  // Renderizar la pestaña de seguimiento en vivo de ESIOS
  let statusClass = 'online';
  let statusLabel = '✅ Listo / Al día';
  if (isRunning) {
    statusClass = 'running';
    statusLabel = '⚡ Sincronizando';
  } else if (esios.status === 'failed') {
    statusClass = 'stopped';
    statusLabel = '❌ Error';
  } else if (!esios.online) {
    statusClass = 'stopped';
    statusLabel = '🔴 Servicio Apagado';
  }

  const pct = esios.progress || (isRunning ? 20 : (esios.status === 'completed' ? 100 : 0));
  const elapsedStr = formatElapsedSeconds(esios.elapsed_time || 0);

  progressAreaEl.innerHTML = `
    <div class="esios-live-card">
      <div class="esios-live-header">
        <span class="cmd-status-badge ${statusClass}">${statusLabel}</span>
        <span style="font-size:0.68rem; color:#94a3b8;">${esios.completed_tasks || 86}/${esios.total_tasks || 86} Indicadores</span>
      </div>
      <div class="active-task-step-row">
        <span class="active-task-step" title="${escapeHtml(esios.current_step || 'En espera de órdenes')}">${escapeHtml(esios.current_step || 'En espera de órdenes')}</span>
        <span class="active-task-pct">${pct}%</span>
      </div>
      <div class="active-task-bar-bg">
        <div class="active-task-bar-fill" style="width: ${pct}%;"></div>
      </div>
      <div class="esios-metrics-mini-grid">
        <div><label>Transcurrido</label> <strong>${elapsedStr}</strong></div>
        <div><label>ETA</label> <strong>${esios.eta_text || '--'}</strong></div>
        <div><label>Tareas</label> <strong>${esios.completed_tasks || 0}/${esios.total_tasks || 86}</strong></div>
        <div><label>Añadidos</label> <strong style="color:#10b981;">+${esios.total_added || 0}</strong></div>
      </div>
      <div class="esios-actions-row" style="display:flex; gap:0.4rem; margin-top:0.35rem;">
        <button type="button" class="btn btn-xs btn-outline" onclick="setConsoleFilter('esios')" style="flex:1; justify-content:center;" title="Ver registros detallados de descarga de cada indicador en la terminal">
          🖥️ Terminal ESIOS
        </button>
        <button type="button" class="btn btn-xs btn-outline" onclick="openServiceUrl('http://127.0.0.1:8050')" style="flex:1; justify-content:center;" title="Abrir panel web local del Actualizador ESIOS">
          🔗 Panel :8050
        </button>
      </div>
    </div>
  `;
}

function renderConsoleTerminal() {
  const terminal = document.getElementById('liveActivityTerminal');
  const logCountEl = document.getElementById('activityLogCount');
  const autoScroll = document.getElementById('activityAutoScroll')?.checked ?? true;
  if (!terminal) return;

  const data = state.telemetry || {};
  const robot = data.robot || {};
  const runner = robot.runner || {};
  const esios = data.esios || {};

  const runLogs = runner.history || [];
  const esiosLogs = esios.logs || [];

  // Vista simplificada: solo Runners y ESIOS (sin mezcla "JARVIS / Todo").
  // Runners: solo historial en memoria de la sesión actual (nada obsoleto de ejecuciones antiguas).
  const filter = state.consoleFilter === 'esios' ? 'esios' : 'runner';
  const contextLabel = document.getElementById('terminalContextLabel');
  let filtered = [];

  if (filter === 'runner') {
    if (contextLabel) {
      if (runner.running) {
        const shortTitle = (runner.current_task_title || '').slice(0, 30);
        contextLabel.textContent = `⚡ En ejecución: #${runner.current_task_id} ${shortTitle}${shortTitle.length >= 30 ? '...' : ''}`;
        contextLabel.title = `Runner activo en tarea #${runner.current_task_id} (${runner.current_model || 'IA'})`;
      } else {
        contextLabel.textContent = '🟢 Runner en espera (sin ejecución)';
        contextLabel.title = 'Runner autónomo listo';
      }
    }
    const cleanRunnerLogs = runLogs
      .map(l => (l || '').trim())
      .filter(l => {
        if (!l) return false;
        const low = l.toLowerCase();
        // Ocultar heartbeats repetitivos cada 15s y avisos de sandbox sin valor operativo
        if (low.includes('procesando tarea #') && low.includes('en segundo plano')) return false;
        if (low.includes('warning: --mode auto is not available')) return false;
        if (low.includes('root agent idle; waiting for')) return false;
        return true;
      })
      .filter((l, idx, arr) => idx === 0 || l !== arr[idx - 1]);
    filtered = applyConsoleClearMark('runner', cleanRunnerLogs).slice(-30);
    if (filtered.length === 0) {
      filtered = ['[RUNNER] En espera. No hay tareas en ejecución.'];
    }
  } else {
    if (contextLabel) {
      if (esios.status === 'running') {
        contextLabel.textContent = `⚡ Ingesta ESIOS en curso (${esios.completed_tasks || 0}/${esios.total_tasks || 86})`;
      } else if (esios.online) {
        contextLabel.textContent = '🟢 ESIOS :8050 en línea · en espera';
      } else {
        contextLabel.textContent = '🔴 ESIOS apagado (:8050)';
      }
    }
    filtered = applyConsoleClearMark('esios', esiosLogs.map(l => (l || '').trim()).filter(Boolean)).slice(-30);
    if (filtered.length === 0) {
      filtered = [esios.online
        ? '[ESIOS] 🟢 En línea. Esperando siguiente ciclo de ingesta.'
        : '[ESIOS] 🔴 Servicio detenido (puerto :8050 no responde).'];
    }
  }

  const finalLogs = filtered.slice(-30).reverse(); // lo más nuevo arriba
  if (logCountEl) logCountEl.textContent = (runner.running || esios.status === 'running') ? 'activo' : 'inactivo';

  if (finalLogs.length === 0) {
    terminal.innerHTML = '<div class="terminal-line placeholder">No hay eventos para el filtro seleccionado. Esperando actividad...</div>';
    return;
  }

  terminal.innerHTML = finalLogs.map(line => {
    let cls = 'terminal-line';
    if (line.includes('ERROR') || line.includes('❌') || line.includes('Falló') || line.includes('⚠️')) {
      cls += ' error';
    } else if (line.includes('[HITO]') || line.includes('✅') || line.includes('200 OK') || line.includes('completada') || line.includes('🟢') || line.includes('[OK]')) {
      cls += ' success';
    } else if (line.includes('Descargando') || line.includes('Insertado/Actualizado') || line.includes('filas afectadas')) {
      cls += ' cyan';
    } else if (line.includes('POTENCIA') || line.includes('Nuclear:') || line.includes('Hidraulica:') || line.includes('Eolica:') || line.includes('Fotovoltaica:') || line.includes('Ciclo_Combinado:')) {
      cls += ' teal';
    } else if (line.includes('[RUNNER]') || line.includes('[PROGRESO]') || line.includes('⚡') || line.includes('▶️') || line.includes('Procesando')) {
      cls += ' info';
    } else if (line.includes('[TAREA]') || line.includes('🚀') || line.includes('PVPC') || line.includes('SPOT')) {
      cls += ' purple';
    } else if (line.includes('[ESIOS]') || line.includes('🔋') || line.includes('TimescaleDB') || line.includes('OneDrive')) {
      cls += ' orange';
    }
    return `<div class="${cls}">${escapeHtml(line)}</div>`;
  }).join('');

  if (autoScroll) {
    terminal.scrollTop = 0; // lo más nuevo está arriba
  }
}

// --------------------------------------------------------------------------
// UTILS & GLOBAL HANDLERS
// --------------------------------------------------------------------------
window.closeModal = function(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) modal.classList.remove('open');
  if (modalId === 'cmdMonitorModal' && cmdMonitorInterval) {
    clearInterval(cmdMonitorInterval);
    cmdMonitorInterval = null;
  }
};

window.openTaskModal = openTaskModal;
window.editTask = editTask;
window.deleteTask = deleteTask;
window.toggleTaskCheck = toggleTaskCheck;
window.openCheckModal = openCheckModal;
window.runAutomatedCheck = runAutomatedCheck;
window.copyTaskPrompt = copyTaskPrompt;
window.openProjectResource = openProjectResource;
window.toggleCommentsDrawer = toggleCommentsDrawer;
window.handleCommentKey = handleCommentKey;
window.addComment = addComment;
window.iterateCompletedTask = iterateCompletedTask;
window.switchFilterTab = switchFilterTab;
window.launchTask = launchTask;
window.openLaunchModal = openLaunchModal;
window.confirmLaunchTask = confirmLaunchTask;
window.executeDirectLaunch = executeDirectLaunch;
window.pauseTask = pauseTask;
window.openProgressModal = openProgressModal;
window.setProgressPreset = setProgressPreset;
window.saveTaskProgress = saveTaskProgress;
window.copyAllLaunchedQueue = copyAllLaunchedQueue;
window.openGlobalQueueModal = openGlobalQueueModal;
window.loadGlobalQueueModal = loadGlobalQueueModal;
window.moveGlobalQueueTask = moveGlobalQueueTask;
window.goToProjectFromQueue = goToProjectFromQueue;
window.pauseFromGlobalQueue = pauseFromGlobalQueue;
window.copyGlobalQueueSequence = copyGlobalQueueSequence;
window.runGlobalQueueNow = runGlobalQueueNow;
window.stopGlobalQueueNow = stopGlobalQueueNow;
window.openModelsModal = openModelsModal;
window.renderModelsModal = renderModelsModal;
window.moveModelSequence = moveModelSequence;
window.clearActivityTerminal = clearActivityTerminal;
window.clearConsoleView = clearConsoleView;
window.setConsoleFilter = setConsoleFilter;
window.setSidebarTopTab = setSidebarTopTab;
window.setTrackingMode = setTrackingMode;
window.onSidebarProjectSelectChange = onSidebarProjectSelectChange;
window.onConsoleProjectFilterChange = onConsoleProjectFilterChange;
window.goToConsoleSelectedProject = goToConsoleSelectedProject;
window.updateActivityConsole = updateActivityConsole;
window.loadCmdTelemetry = updateActivityConsole;
window.renderGlobalQueueLiveDetail = renderGlobalQueueLiveDetail;
window.refreshGlobalQueueBadge = refreshGlobalQueueBadge;
window.openServiceUrl = openServiceUrl;
window.triggerEsiosSync = triggerEsiosSync;
window.startService = startService;
window.openAllServicesInBrowser = openAllServices;

async function showProjectSummary() {
  const projId = state.activeProjectId || 'gestion_proyectos';
  showToast('Generando resumen del proyecto...', 'info');
  try {
    const res = await fetch(`/api/projects/${projId}/summary`);
    const s = await res.json();
    if (!res.ok) { showToast(s.detail || 'No se pudo generar el resumen', 'error'); return; }
    const esc = (v) => String(v == null ? '' : v).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
    const li = (arr) => arr.map(x => `<li>${esc(x)}</li>`).join('') || '<li>—</li>';
    const t = s.tasks;
    const lc = s.last_commit && s.last_commit.hash ? `${esc(s.last_commit.hash)} · ${esc(s.last_commit.date)} · ${esc(s.last_commit.subject)}` : '—';
    let ov = document.getElementById('projectSummaryModal');
    if (ov) ov.remove();
    ov = document.createElement('div');
    ov.id = 'projectSummaryModal';
    ov.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:9999;display:flex;align-items:center;justify-content:center;';
    ov.onclick = (ev) => { if (ev.target === ov) ov.remove(); };
    ov.innerHTML = `<div style="background:var(--bg-card,#1e1e2e);color:var(--text-main,#eee);max-width:720px;width:92%;max-height:85vh;overflow:auto;border-radius:12px;padding:20px;">
      <h3>📊 Resumen · ${esc(s.icon)} ${esc(s.name)}</h3>
      <p>✅ ${t.counts.completed} completadas · 🔄 ${t.counts.in_progress} en curso · ⏳ ${t.counts.pending} pendientes</p>
      <h4>🏁 Últimos hitos</h4><ul>${li(s.milestones)}</ul>
      <h4>📌 Estado</h4><p>${esc(s.state_excerpt) || '—'}</p>
      <h4>🔧 Último commit</h4><p>${lc}</p>
      <h4>📚 Documentación</h4><p>${s.docs.map(d => (d.exists ? '✅ ' : '❌ ') + esc(d.file)).join('<br>')}</p>
      <h4>💡 Notas/ideas</h4><ul>${li(s.notes.map(n => n.title || n.excerpt))}</ul>
      <h4>🚀 Próximos pasos ${s.next_steps_source === 'llm' ? '(IA)' : ''}</h4><ol>${li(s.next_steps)}</ol>
      <button class="btn btn-sm btn-outline" onclick="document.getElementById('projectSummaryModal').remove()">Cerrar</button></div>`;
    document.body.appendChild(ov);
  } catch (e) {
    showToast('Error de conexión al generar el resumen', 'error');
  }
}
window.showProjectSummary = showProjectSummary;

async function syncActiveProjectOneNote() {
  const projId = state.activeProjectId || 'gestion_proyectos';
  showToast('Iniciando sincronización de OneNote mediante JARVIS...', 'info');
  try {
    const res = await fetch(`/api/projects/${projId}/sync-onenote`, { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast('✅ OneNote sincronizado con éxito por JARVIS', 'success');
      updateActivityConsole();
    } else {
      showToast(data.error || 'Aviso en sincronización OneNote', 'warning');
    }
  } catch (e) {
    showToast('Error de conexión al sincronizar OneNote', 'error');
  }
}
window.syncActiveProjectOneNote = syncActiveProjectOneNote;

async function auditActiveProject() {
  const projId = state.activeProjectId || 'gestion_proyectos';
  const btn = document.getElementById('btnAuditProject');
  const origHtml = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '⏳ Auditando...';
  }
  showToast('🔍 Auditando proyecto y generando propuestas de mejora...', 'info');
  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/audit`, { method: 'POST' });
    const data = await res.json();
    if (!res.ok || !data.success) {
      throw new Error(data.detail || data.error || 'No se pudo completar la auditoría');
    }
    if (state.notesSubfilter === 'converted') {
      setNotesSubfilter('active');
    }
    await loadProjectNotes(projId, true);
    const engineLabel = data.engine ? ` (${data.engine})` : '';
    showToast(`🔍 Auditoría completada${engineLabel}: ${data.count || 0} notas creadas y sincronizadas con OneNote`, 'success');
    if (typeof openProjectNotesModal === 'function') {
      openProjectNotesModal();
    }
    updateActivityConsole();
  } catch (e) {
    console.error('Error en auditoría de proyecto:', e);
    showToast(e.message || 'Error de conexión al auditar proyecto', 'error');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml || '🔍 Auditar Proyecto';
    }
  }
}
window.auditActiveProject = auditActiveProject;

function _renderValidationTechOverview(ov) {
  const V = (ov && ov.validation) || {};
  const checks = Object.entries(V.ecosystem_checks || {});
  const protos = V.protocols || [];
  const activeTasks = V.active_tasks || [];
  const tests = V.tests || {};
  const testFiles = tests.files || [];

  const checksHtml = checks.length
    ? `<div style="display:flex; flex-wrap:wrap; gap:0.4rem; margin-bottom:0.8rem;">
        ${checks.map(([k, ok]) => `<span style="padding:0.25rem 0.55rem; border-radius:999px; font-size:0.75rem; font-weight:600; background:${ok ? 'rgba(16,185,129,0.16)' : 'rgba(245,158,11,0.16)'}; border:1px solid ${ok ? 'rgba(16,185,129,0.45)' : 'rgba(245,158,11,0.45)'}; color:${ok ? '#6ee7b7' : '#fcd34d'};">${ok ? '✅' : '⚠️'} ${escapeHtml(k)}</span>`).join('')}
      </div>`
    : '';

  const testsHtml = `
    <div style="background:rgba(15,23,42,0.6); border:1px solid var(--border-subtle); border-radius:10px; padding:0.75rem 0.9rem; margin-bottom:0.8rem;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
        <strong style="font-size:0.86rem; color:var(--text-white);">🧪 Suite Automatizada de Tests</strong>
        <span style="font-size:0.78rem; color:#93c5fd; font-weight:600;">${escapeHtml(String(tests.file_count || 0))} ficheros · ${escapeHtml(String(tests.case_count || 0))} pruebas</span>
      </div>
      ${testFiles.length ? `
        <details style="margin-top:0.45rem;">
          <summary style="cursor:pointer; font-size:0.77rem; color:var(--text-muted);">Ver ficheros de test (${testFiles.length})</summary>
          <ul style="margin:0.45rem 0 0 1.1rem; font-size:0.75rem; color:var(--text-muted); max-height:140px; overflow-y:auto;">
            ${testFiles.map(t => `<li><code>${escapeHtml(t.file || '')}</code> (${escapeHtml(String(t.cases || 0))} tests)</li>`).join('')}
          </ul>
        </details>
      ` : '<div style="font-size:0.77rem; color:var(--text-muted); margin-top:0.35rem;">Sin ficheros de test detectados en /tests.</div>'}
    </div>`;

  const protosHtml = `
    <div style="background:rgba(15,23,42,0.6); border:1px solid var(--border-subtle); border-radius:10px; padding:0.75rem 0.9rem; margin-bottom:0.8rem;">
      <strong style="display:block; font-size:0.86rem; color:var(--text-white); margin-bottom:0.45rem;">📋 Protocolo Obligatorio de 6 Pasos</strong>
      ${protos.length ? `
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(260px, 1fr)); gap:0.4rem;">
          ${protos.map(p => `
            <div style="font-size:0.76rem; padding:0.4rem 0.55rem; border-radius:6px; background:rgba(30,41,59,0.55); border:1px solid var(--border-subtle);">
              <span style="color:${Number(p.is_enabled) ? '#6ee7b7' : 'var(--text-muted)'}; font-weight:600;">${Number(p.is_enabled) ? '☑️' : '⬜'} ${escapeHtml(p.title || '')}</span>
              ${p.description ? `<div style="color:var(--text-muted); font-size:0.72rem; margin-top:0.15rem;">${escapeHtml(p.description)}</div>` : ''}
            </div>
          `).join('')}
        </div>
      ` : '<div style="font-size:0.77rem; color:var(--text-muted);">Protocolo estándar de 6 pasos activo (/docs, OneNote, NotebookLM, Git, Skills, Telegram).</div>'}
    </div>`;

  const activeHtml = activeTasks.length
    ? `<details style="background:rgba(15,23,42,0.6); border:1px solid var(--border-subtle); border-radius:10px; padding:0.65rem 0.9rem;">
        <summary style="cursor:pointer; font-size:0.82rem; font-weight:600; color:var(--text-white);">⏳ Tareas activas y criterio de validación (${activeTasks.length})</summary>
        <div style="margin-top:0.5rem; display:flex; flex-direction:column; gap:0.4rem; max-height:180px; overflow-y:auto;">
          ${activeTasks.slice(0, 12).map(t => `
            <div style="font-size:0.76rem; padding:0.45rem 0.6rem; border-radius:6px; background:rgba(30,41,59,0.65); border:1px solid var(--border-subtle);">
              <strong>#${escapeHtml(String(t.id))} ${escapeHtml(t.title || '')}</strong>
              <div style="color:var(--text-muted); margin-top:0.15rem;">🧪 ${escapeHtml(t.validation || 'Validación técnica estándar')}</div>
            </div>
          `).join('')}
        </div>
      </details>`
    : '';

  return checksHtml + testsHtml + protosHtml + activeHtml;
}

async function openProjectValidationModal() {
  const projId = state.activeProjectId || 'gestion_proyectos';
  const modal = document.getElementById('validationModal');
  if (!modal) return;
  const proj = (state.projects || []).find(p => p.id === projId);
  const titleEl = document.getElementById('validationModalTitle');
  const metaEl = document.getElementById('validationModalMeta');
  const techEl = document.getElementById('validationTechContent');
  const statusEl = document.getElementById('validationAuditStatus');
  const resultsEl = document.getElementById('validationAuditResults');

  if (titleEl) titleEl.textContent = `🧪 Validación Técnica · ${(proj && proj.name) || projId}`;
  if (metaEl) metaEl.textContent = 'Cargando estado de validación, tests, protocolo de 6 pasos y Auditoría de Mejora...';
  if (techEl) techEl.innerHTML = '<span style="color:var(--text-muted);">Analizando estado de validación técnica...</span>';
  if (statusEl) { statusEl.style.display = 'none'; statusEl.innerHTML = ''; }
  if (resultsEl) resultsEl.innerHTML = '';

  modal.classList.add('open');

  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/overview`);
    const ov = await res.json();
    if (!res.ok) throw new Error(ov.detail || 'No se pudo cargar la validación técnica');
    const M = (ov.validation && ov.validation.metrics) || {};
    if (metaEl) {
      metaEl.textContent = `Completado: ${M.completed || 0}/${M.total || 0} (${M.completion_pct || 0}%) · Tests y Auditoría de Mejora integrados`;
    }
    if (techEl) techEl.innerHTML = _renderValidationTechOverview(ov);
  } catch (err) {
    if (metaEl) metaEl.textContent = 'Vista de Validación Técnica y Auditoría de Mejora';
    if (techEl) techEl.innerHTML = `<div style="color:#fca5a5; font-size:0.82rem;">⚠️ ${escapeHtml(err.message || 'Error al cargar detalle de validación')}</div>`;
  }
}
window.openProjectValidationModal = openProjectValidationModal;

async function openValidationLocalReport() {
  const projId = state.activeProjectId || 'gestion_proyectos';
  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/open-resource/validation`, { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      showToast(data.message || 'Informe de validación generado y abierto', 'success');
    } else {
      showToast(data.error || 'No se pudo abrir el informe local', 'error');
    }
  } catch (err) {
    showToast('Error al generar el informe local de validación', 'error');
  }
}
window.openValidationLocalReport = openValidationLocalReport;

async function auditActiveProjectFromValidation() {
  const projId = state.activeProjectId || 'gestion_proyectos';
  const btn = document.getElementById('btnValidationAuditProject');
  const statusEl = document.getElementById('validationAuditStatus');
  const resultsEl = document.getElementById('validationAuditResults');
  const origHtml = btn ? btn.innerHTML : '🔍 Lanzar Auditoría de Mejora';

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '⏳ Auditando proyecto...';
  }
  if (statusEl) {
    statusEl.style.display = 'block';
    statusEl.innerHTML = '⏳ <strong>Ejecutando Auditoría de Mejora:</strong> analizando código, UX, tests y generando 3–6 propuestas en Notas + OneNote...';
  }
  if (resultsEl) resultsEl.innerHTML = '';

  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/audit`, { method: 'POST' });
    const data = await res.json();
    if (!res.ok || !data.success) {
      throw new Error(data.detail || data.error || 'No se pudo completar la auditoría');
    }
    if (state.notesSubfilter === 'converted') {
      setNotesSubfilter('active');
    }
    await loadProjectNotes(projId, true);
    updateActivityConsole();

    const notes = Array.isArray(data.notes) ? data.notes : [];
    const engineLabel = data.engine ? ` (${data.engine})` : '';
    const syncText = data.onenote_sync_triggered ? ' · OneNote (03) sincronizado' : '';
    if (statusEl) {
      statusEl.innerHTML = `✅ <strong>Auditoría completada${escapeHtml(engineLabel)}:</strong> ${escapeHtml(String(data.count || notes.length))} notas de mejora guardadas${escapeHtml(syncText)}.`;
    }
    if (resultsEl) {
      resultsEl.innerHTML = `
        <div style="display:flex; flex-direction:column; gap:0.5rem; margin-top:0.5rem;">
          ${notes.map(n => `
            <div style="background:rgba(30,41,59,0.75); border:1px solid var(--border-subtle); border-radius:8px; padding:0.6rem 0.75rem;">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.5rem; flex-wrap:wrap;">
                <strong style="font-size:0.82rem; color:var(--text-white);">${escapeHtml(n.title || 'Propuesta de mejora')}</strong>
                <div style="display:flex; gap:0.35rem;">
                  <button type="button" class="btn btn-xs btn-primary" onclick="convertNoteToTask(${Number(n.id)}, false)">➡️ Pasar a tarea</button>
                  <button type="button" class="btn btn-xs btn-outline" onclick="convertNoteToTask(${Number(n.id)}, true)">🚀 Pasar y lanzar</button>
                </div>
              </div>
              <div style="font-size:0.76rem; color:var(--text-muted); margin-top:0.25rem; white-space:pre-wrap;">${escapeHtml(n.content || '')}</div>
            </div>
          `).join('')}
        </div>
        <div style="margin-top:0.75rem; display:flex; justify-content:flex-end;">
          <button type="button" class="btn btn-xs btn-primary" onclick="closeModal('validationModal'); openProjectNotesModal();">
            📝 Abrir Notas del Proyecto para gestionarlas
          </button>
        </div>
      `;
    }
    showToast(`🔍 Auditoría completada${engineLabel}: ${data.count || notes.length} notas creadas`, 'success');
  } catch (e) {
    console.error('Error en auditoría desde Validación:', e);
    if (statusEl) {
      statusEl.style.display = 'block';
      statusEl.innerHTML = `❌ <strong>Error en auditoría:</strong> ${escapeHtml(e.message || 'Error de conexión')}`;
    }
    showToast(e.message || 'Error al auditar proyecto', 'error');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml;
    }
  }
}
window.auditActiveProjectFromValidation = auditActiveProjectFromValidation;

function collectProjectAuditPoints() {
  const nodes = Array.from(document.querySelectorAll('[data-audit-point]'));
  return nodes.map((node, idx) => {
    const id = node.getAttribute('data-audit-point') || `punto-${idx + 1}`;
    const titleEl = node.querySelector('strong');
    const descEl = node.querySelector('div');
    const title = titleEl ? titleEl.textContent.trim() : `Punto ${idx + 1}`;
    const description = descEl ? descEl.textContent.trim() : '';
    return { id, title, description };
  });
}

function buildAuditImprovementNotes(points) {
  const suggestionsByPoint = {
    'arquitectura': 'Modularizar lógica compartida y reducir acoplamiento entre vistas y servicios.',
    'ux-flujos': 'Simplificar flujos principales y añadir feedback visual inmediato en cada acción.',
    'tests-seguridad': 'Ampliar cobertura de tests unitarios y reforzar validaciones de entrada.',
    'propuestas': 'Priorizar propuestas por impacto/esfuerzo y vincularlas a hitos medibles.',
    'notas-onenote': 'Verificar sincronización incremental con OneNote y evitar duplicados.',
    'conversion-tarea': 'Permitir conversión directa con previsualización de criterios de aceptación.'
  };
  return (Array.isArray(points) ? points : []).map((pt) => {
    const proposal = suggestionsByPoint[pt.id] || `Revisar y optimizar el punto "${pt.title}" con criterios verificables.`;
    return {
      pointId: pt.id,
      title: `Mejora: ${pt.title}`,
      content: `${pt.description ? pt.description + ' — ' : ''}Propuesta: ${proposal}`
    };
  });
}

function renderClientAuditNotes(notes, container) {
  if (!container) return;
  const items = Array.isArray(notes) ? notes : [];
  if (!items.length) {
    container.innerHTML = '';
    return;
  }
  container.innerHTML = items.map((n) => `
    <div class="audit-improvement-note" data-audit-note-point="${escapeHtml(n.pointId)}">
      <div class="audit-improvement-note-header">
        <strong class="audit-improvement-note-title">${escapeHtml(n.title)}</strong>
        <span class="audit-improvement-note-badge">💡 Nota de mejora</span>
      </div>
      <div class="audit-improvement-note-body">${escapeHtml(n.content)}</div>
    </div>
  `).join('');
}

function handleAuditPointsClientNotes() {
  const container = document.querySelector('[data-audit-notes-container="true"]');
  if (!container) return;
  const points = collectProjectAuditPoints();
  const notes = buildAuditImprovementNotes(points);
  renderClientAuditNotes(notes, container);
}

document.addEventListener('DOMContentLoaded', () => {
  const btnVal = document.getElementById('btnValidationAuditProject');
  if (btnVal) {
    btnVal.addEventListener('click', handleAuditPointsClientNotes);
  }
  const btnTop = document.getElementById('btnAuditProject');
  if (btnTop) {
    btnTop.addEventListener('click', handleAuditPointsClientNotes);
  }
});

window.collectProjectAuditPoints = collectProjectAuditPoints;
window.buildAuditImprovementNotes = buildAuditImprovementNotes;
window.renderClientAuditNotes = renderClientAuditNotes;
window.handleAuditPointsClientNotes = handleAuditPointsClientNotes;

async function syncActiveProjectNotebookLM(force = false) {
  const projId = state.activeProjectId || 'gestion_proyectos';
  const btn = document.getElementById('btnSyncNotebookLM');
  const origHtml = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '⏳ Sincronizando...';
  }
  showToast('Revisando arquitectura y sincronizando NotebookLM...', 'info');
  try {
    const query = force ? '?force=true' : '';
    const res = await fetch(`/api/projects/${projId}/sync-notebooklm${query}`, { method: 'POST' });
    if (res.status === 404) {
      showToast('⚠️ Reinicia el servidor del Robot (:8002) una vez para activar la nueva ruta de NotebookLM', 'warning');
      return;
    }
    const data = await res.json();
    if (data.success) {
      showToast(`✅ ${data.message || 'NotebookLM y arquitectura sincronizados'}`, 'success');
      if (data.notebook_url) {
        const proj = state.projects.find(p => p.id === projId);
        if (proj) proj.notebooklm_url = data.notebook_url;
      }
      updateActivityConsole();
    } else if (data.auth_expired) {
      showToast('⚠️ Arquitectura local actualizada. Sesión de NotebookLM rotada/caducada (renueva cookies con notebooklm-mcp-auth).', 'warning');
    } else {
      showToast(data.message || data.error || 'Aviso al sincronizar NotebookLM', 'warning');
    }
  } catch (e) {
    showToast('Error de conexión al sincronizar NotebookLM', 'error');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml || '📘 Sincronizar NotebookLM';
    }
  }
}
window.syncActiveProjectNotebookLM = syncActiveProjectNotebookLM;

async function openProjectArchitectureModal(refresh = false) {
  const projId = state.activeProjectId || 'gestion_proyectos';
  const modal = document.getElementById('architectureModal');
  const titleEl = document.getElementById('archModalTitle');
  const metaEl = document.getElementById('archModalMeta');
  const mermaidEl = document.getElementById('archMermaidContainer');
  const imgWrap = document.getElementById('archImageContainer');
  const imgEl = document.getElementById('archImageEl');
  const mdEl = document.getElementById('archMarkdownPreview');
  const nbLink = document.getElementById('archNotebookLink');

  if (!modal) return;
  modal.classList.add('open');
  mermaidEl.innerHTML = '<span style="color:var(--text-muted);">Cargando y renderizando esquema de arquitectura...</span>';
  imgWrap.style.display = 'none';

  try {
    const res = await fetch(`/api/projects/${projId}/architecture${refresh ? '?refresh=true' : ''}`);
    if (res.status === 404) {
      mermaidEl.innerHTML = '<div style="padding:1rem; color:#fbbf24;">⚠️ El servidor del Robot (:8002) sigue ejecutando la versión anterior en memoria.<br><br>Reinicia el Robot (<code>Iniciar_RobotOrganizador.bat</code>) una vez para activar el visor interactivo de arquitectura y la sincronización de NotebookLM.</div>';
      return;
    }
    const data = await res.json();
    if (!data.success) {
      mermaidEl.innerHTML = `<span style="color:#f87171;">${data.detail || 'No se pudo cargar la arquitectura'}</span>`;
      return;
    }

    titleEl.textContent = `🗺️ Arquitectura del Proceso — ${data.project_name || projId}`;
    metaEl.textContent = `Última revisión: ${data.updated_at || 'Ahora'} · Archivo: docs/ARQUITECTURA_PROCESO.md`;
    mdEl.textContent = data.markdown || '';
    nbLink.href = data.notebooklm_url || 'https://notebooklm.google.com/';

    const imgLink = document.getElementById('archImageLink');
    const mermaidDetails = document.getElementById('archMermaidDetails');
    if (data.image_url) {
      imgEl.src = data.image_url;
      if (imgLink) imgLink.href = data.image_url;
      imgWrap.style.display = 'block';
      if (mermaidDetails) mermaidDetails.open = false;
    } else if (mermaidDetails) {
      mermaidDetails.open = true;
    }

    if (data.mermaid && window.mermaid) {
      try {
        window.mermaid.initialize({ startOnLoad: false, theme: 'dark', securityLevel: 'loose' });
        const renderId = `archSvg_${Date.now()}`;
        const { svg } = await window.mermaid.render(renderId, data.mermaid);
        mermaidEl.innerHTML = svg;
      } catch (me) {
        mermaidEl.innerHTML = `<pre style="text-align:left; color:var(--text-muted); font-size:0.78rem;">${data.mermaid}</pre>`;
      }
    } else if (data.mermaid) {
      mermaidEl.innerHTML = `<pre style="text-align:left; color:var(--text-muted); font-size:0.78rem;">${data.mermaid}</pre>`;
    } else {
      mermaidEl.innerHTML = '<span style="color:var(--text-muted);">Sin diagrama Mermaid definido aún en docs/PROCESO_PROYECTO.md</span>';
    }

    if (refresh) {
      showToast('✅ Esquema de arquitectura revisado y actualizado', 'success');
    }
  } catch (e) {
    mermaidEl.innerHTML = '<span style="color:#f87171;">Error de conexión al consultar la arquitectura del proyecto.</span>';
  }
}
window.openProjectArchitectureModal = openProjectArchitectureModal;

function _normalizeGitBaseUrl(url) {
  if (!url) return '';
  return String(url).trim().replace(/\/+$/, '').replace(/\.git$/i, '');
}

function _renderColorizedDiff(diffText) {
  if (!diffText) return '<div style="color:var(--text-muted);font-size:.76rem">Sin diff disponible.</div>';
  const lines = String(diffText).split('\n');
  return `<pre style="margin:.45rem 0 0;padding:.65rem;background:rgba(2,6,23,.85);border:1px solid var(--border-subtle);border-radius:8px;overflow:auto;max-height:360px;font-size:.73rem;line-height:1.42;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace">${lines.map(line => {
    const esc = escapeHtml(line);
    if (line.startsWith('diff --git ') || line.startsWith('+++ ') || line.startsWith('--- ')) {
      return `<span style="color:#e2e8f0;font-weight:600">${esc}</span>`;
    }
    if (line.startsWith('@@')) {
      return `<span style="color:#38bdf8">${esc}</span>`;
    }
    if (line.startsWith('+')) {
      return `<span style="color:#4ade80;background:rgba(34,197,94,.12);display:inline-block;min-width:100%">${esc}</span>`;
    }
    if (line.startsWith('-')) {
      return `<span style="color:#f87171;background:rgba(248,113,113,.12);display:inline-block;min-width:100%">${esc}</span>`;
    }
    return `<span style="color:#cbd5e1">${esc}</span>`;
  }).join('\n')}</pre>`;
}

window._changesCache = window._changesCache || {};

async function confirmProjectChange(projId, taskId, confirmed, btnEl) {
  const prevText = btnEl ? btnEl.textContent : '';
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.textContent = confirmed ? '⏳ Confirmando...' : '⏳ Desmarcando...';
  }
  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/changes/${encodeURIComponent(taskId)}/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirmed: !!confirmed }),
    });
    if (res.status === 404) {
      if (btnEl) {
        btnEl.disabled = false;
        btnEl.textContent = prevText;
      }
      showToast('El endpoint de confirmación estará disponible tras el próximo reinicio del servidor :8002.', 'info');
      return;
    }
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    const cached = (window._changesCache || {})[`${projId}:${taskId}`];
    if (cached) {
      cached.user_confirmed = !!data.user_confirmed;
      cached.user_confirmed_at = data.user_confirmed_at || null;
    }
    const stateObj = window._changesModalState;
    if (stateObj && stateObj.data && Array.isArray(stateObj.data.changes)) {
      const item = stateObj.data.changes.find(c => c.id === taskId);
      if (item) {
        item.user_confirmed = !!data.user_confirmed;
        item.user_confirmed_at = data.user_confirmed_at || null;
      }
      _renderChangesModalContent();
    } else if (btnEl) {
      const nextState = !data.user_confirmed;
      btnEl.disabled = false;
      btnEl.setAttribute('onclick', `confirmProjectChange('${escapeHtml(projId)}', ${taskId}, ${nextState}, this)`);
      if (data.user_confirmed) {
        btnEl.textContent = '✅ Confirmado';
        btnEl.style.borderColor = 'rgba(34,197,94,.55)';
        btnEl.style.color = '#86efac';
        btnEl.style.background = 'rgba(20,83,45,.45)';
      } else {
        btnEl.textContent = '☑️ Confirmar resultado';
        btnEl.style.borderColor = 'rgba(250,204,21,.45)';
        btnEl.style.color = '#fde047';
        btnEl.style.background = 'rgba(30,41,59,.7)';
      }
    }
    showToast(data.user_confirmed ? `✅ Cambio #${taskId} confirmado.` : `⏳ Confirmación retirada para #${taskId}.`, data.user_confirmed ? 'success' : 'info');
  } catch (e) {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.textContent = prevText;
    }
    showToast('No se pudo guardar la confirmación: ' + (e.message || e), 'error');
  }
}
window.confirmProjectChange = confirmProjectChange;

async function toggleChangeDetail(projId, taskId, btnEl) {
  const panel = document.getElementById(`change-detail-${taskId}`);
  if (!panel) return;
  if (panel.dataset.open === '1') {
    panel.style.display = 'none';
    panel.dataset.open = '0';
    if (btnEl) btnEl.textContent = '🔍 Ver detalle';
    return;
  }
  panel.style.display = 'block';
  panel.dataset.open = '1';
  if (btnEl) btnEl.textContent = '🔽 Ocultar detalle';
  if (panel.dataset.loaded === '1') return;

  const cached = (window._changesCache || {})[`${projId}:${taskId}`] || {};
  panel.innerHTML = '<div style="font-size:.78rem;color:var(--text-muted)">Cargando detalle técnico y diff de Git...</div>';

  const renderOutcomeBlocks = (solutionText, expectedText, promptText) => {
    const solHtml = solutionText
      ? `<div style="margin-bottom:.55rem;background:rgba(16,185,129,.08);border:1px solid rgba(16,185,129,.25);border-radius:8px;padding:.5rem .65rem"><div style="font-size:.74rem;color:#6ee7b7;font-weight:600">🛠️ Solución implementada</div><div style="font-size:.79rem;white-space:pre-wrap;margin-top:.2rem;color:#e2e8f0">${escapeHtml(solutionText)}</div></div>`
      : '';
    const expHtml = expectedText
      ? `<div style="margin-bottom:.55rem;background:rgba(56,189,248,.08);border:1px solid rgba(56,189,248,.25);border-radius:8px;padding:.5rem .65rem"><div style="font-size:.74rem;color:#7dd3fc;font-weight:600">👀 Qué se debería ver y cómo debería quedar (para confirmar)</div><div style="font-size:.79rem;white-space:pre-wrap;margin-top:.2rem;color:#e2e8f0">${escapeHtml(expectedText)}</div></div>`
      : '';
    const promptHtml = promptText
      ? `<details style="margin-top:.55rem"><summary style="cursor:pointer;font-size:.73rem;color:var(--text-muted)">📝 Petición original (prompt)</summary><div style="font-size:.76rem;white-space:pre-wrap;margin-top:.25rem;color:var(--text-muted)">${escapeHtml(promptText)}</div></details>`
      : '';
    return { solHtml, expHtml, promptHtml };
  };

  const renderFallbackDetail = (extraNote) => {
    const { solHtml, expHtml, promptHtml } = renderOutcomeBlocks(
      cached.solution_summary || cached.summary,
      cached.expected_behavior || cached.validation,
      cached.description
    );
    const filesHtml = (cached.files && cached.files.length)
      ? `<div style="margin-bottom:.5rem"><div style="font-size:.74rem;color:var(--text-muted);font-weight:600">📂 Archivos tocados (${cached.files_changed || cached.files.length})</div><div style="display:flex;flex-wrap:wrap;gap:.3rem;margin-top:.25rem">${cached.files.map(f => `<span style="font-size:.72rem;background:rgba(30,41,59,.85);border:1px solid var(--border-subtle);padding:.15rem .45rem;border-radius:6px;font-family:monospace">${escapeHtml(f.path)} <span style="color:#4ade80">+${f.insertions}</span>/<span style="color:#f87171">-${f.deletions}</span></span>`).join('')}</div></div>`
      : '';
    const noteHtml = extraNote ? `<div style="font-size:.74rem;color:#fbbf24;margin-top:.35rem">${extraNote}</div>` : '';
    panel.innerHTML = `${solHtml}${expHtml}${filesHtml}${noteHtml || (!solHtml && !expHtml && !filesHtml ? '<div style="font-size:.76rem;color:var(--text-muted)">Sin detalle adicional registrado.</div>' : '')}${promptHtml}`;
    panel.dataset.loaded = '1';
  };

  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/changes/${encodeURIComponent(taskId)}/diff?max_lines=260`);
    if (res.status === 404) {
      renderFallbackDetail('ℹ️ El diff inline de Git estará disponible tras el próximo reinicio del servidor :8002. Mientras tanto puedes abrir el historial en GitHub o OneNote con los enlaces de arriba.');
      return;
    }
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const detail = await res.json();
    const git = detail.git || {};
    const { solHtml, expHtml, promptHtml } = renderOutcomeBlocks(
      detail.solution_summary || detail.summary,
      detail.expected_behavior || detail.validation,
      detail.description
    );

    let gitHtml = '';
    if (git.has_commit) {
      const filesList = (git.files || []).map(f =>
        `<span style="font-size:.72rem;background:rgba(30,41,59,.85);border:1px solid var(--border-subtle);padding:.15rem .45rem;border-radius:6px;font-family:monospace">${escapeHtml(f.path)} <span style="color:#4ade80">+${f.insertions}</span>/<span style="color:#f87171">-${f.deletions}</span></span>`
      ).join('');
      const truncNote = git.truncated
        ? `<div style="font-size:.73rem;color:#fbbf24;margin-top:.35rem">Mostrando las primeras 260 de ${git.total_diff_lines} líneas.${detail.commit_url ? ` <a href="${escapeHtml(detail.commit_url)}" target="_blank" rel="noopener" style="color:#60a5fa;text-decoration:underline">Ver diff completo en GitHub ↗</a>` : ''}</div>`
        : '';
      gitHtml = `
        <div style="margin-top:.35rem">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:.4rem;font-size:.75rem">
            <span><b>🔀 Commit:</b> <code style="color:#93c5fd">${escapeHtml(git.commit_short || '')}</code> · ${escapeHtml(git.commit_subject || '')}</span>
            <span style="color:var(--text-muted)">${git.files_changed || 0} archivos · <span style="color:#4ade80">+${git.insertions || 0}</span> / <span style="color:#f87171">-${git.deletions || 0}</span></span>
          </div>
          ${filesList ? `<div style="display:flex;flex-wrap:wrap;gap:.3rem;margin-top:.35rem">${filesList}</div>` : ''}
          ${_renderColorizedDiff(git.diff_text)}
          ${truncNote}
        </div>`;
    } else {
      gitHtml = `<div style="font-size:.75rem;color:var(--text-muted);margin-top:.3rem">ℹ️ ${escapeHtml(git.error || 'No se encontró un commit Git asociado a esta tarea.')}</div>`;
    }

    panel.innerHTML = `${solHtml}${expHtml}${gitHtml}${promptHtml}`;
    panel.dataset.loaded = '1';
  } catch (e) {
    renderFallbackDetail(`⚠️ No se pudo cargar el diff: ${escapeHtml(String(e.message || e))}`);
  }
}
window.toggleChangeDetail = toggleChangeDetail;

function _buildClientChangeOutcome(t, summary) {
  const clean = String(summary || '').split(/\n\s*📋\s*<b>Protocolo Verificado/i)[0].trim();
  const solMatch = clean.match(/(?:^|\n|\.\s+)(?:soluci[oó]n\s+implementada|lo\s+que\s+se\s+ha\s+implementado)\s*:\s*(.+?)(?=(?:(?:\n|\.\s+)\s*(?:qu[eé]\s+se\s+deber[ií]a\s+ver(?:\s+y\s+c[oó]mo\s+deber[ií]a\s+quedar)?|c[oó]mo\s+deber[ií]a\s+quedar|resultado\s+esperado|validaci[oó]n|pruebas)\s*:|$))/is);
  const expMatch = clean.match(/(?:^|\n|\.\s+)(?:qu[eé]\s+se\s+deber[ií]a\s+ver(?:\s+y\s+c[oó]mo\s+deber[ií]a\s+quedar)?|c[oó]mo\s+deber[ií]a\s+quedar|resultado\s+esperado)\s*:\s*(.+?)(?=(?:(?:\n|\.\s+)\s*(?:validaci[oó]n|pruebas|soluci[oó]n\s+implementada)\s*:|$))/is);
  const solutionSummary = (solMatch && solMatch[1].trim()) || clean || 'Tarea completada según el protocolo técnico del proyecto.';
  const rawVal = String(t.validation || t.milestone_description || '').trim();
  const isGenericVal = /^verificar que\s+['"].*?['"]\s+funciona correctamente y cumple con el objetivo descrito\.?$/i.test(rawVal);
  let expectedBehavior = (expMatch && expMatch[1].trim()) || '';
  if (!expectedBehavior) {
    expectedBehavior = (rawVal && !isGenericVal)
      ? rawVal
      : 'Deberías comprobar en la aplicación y en el commit enlazado que el comportamiento descrito en la solución funciona y queda guardado correctamente.';
  }
  return { solution_summary: solutionSummary, expected_behavior: expectedBehavior };
}

function setChangesFilter(filterMode) {
  if (!window._changesModalState) return;
  window._changesModalState.filter = filterMode || 'all';
  document.querySelectorAll('.changes-filter-btn').forEach(btn => {
    const isActive = btn.dataset.filter === window._changesModalState.filter;
    btn.classList.toggle('active', isActive);
    btn.style.borderColor = isActive ? 'rgba(56,189,248,.65)' : '';
    btn.style.color = isActive ? '#7dd3fc' : '';
  });
  _renderChangesModalContent();
}
window.setChangesFilter = setChangesFilter;

function _renderChangesModalContent() {
  const stateObj = window._changesModalState;
  if (!stateObj) return;
  const { projId, data, filter } = stateObj;
  const list = document.getElementById('changesList');
  const meta = document.getElementById('changesModalMeta');

  const allChanges = Array.isArray(data.changes) ? data.changes : [];
  const confirmedCount = allChanges.filter(c => !!c.user_confirmed).length;

  const headerLinks = [];
  if (data.commits_url) headerLinks.push(`<a href="${escapeHtml(data.commits_url)}" target="_blank" rel="noopener" style="color:#93c5fd;text-decoration:none">🐙 GitHub Commits ↗</a>`);
  if (data.docs_hitos_url) headerLinks.push(`<a href="${escapeHtml(data.docs_hitos_url)}" target="_blank" rel="noopener" style="color:#a5b4fc;text-decoration:none">📄 Registro Hitos ↗</a>`);
  if (data.onenote_url) headerLinks.push(`<a href="${escapeHtml(data.onenote_url)}" target="_blank" rel="noopener" style="color:#c4b5fd;text-decoration:none">📓 OneNote ↗</a>`);
  meta.innerHTML = `${data.total} cambios implementados · <span style="color:#4ade80">${confirmedCount}/${allChanges.length} confirmados</span>${headerLinks.length ? ' · ' + headerLinks.join(' · ') : ''}`;

  const filtered = allChanges.filter(c => {
    if (filter === 'pending') return !c.user_confirmed;
    if (filter === 'confirmed') return !!c.user_confirmed;
    return true;
  });

  if (!allChanges.length) {
    list.innerHTML = '<p style="color:var(--text-muted)">Aún no hay tareas completadas en este proyecto.</p>';
    return;
  }
  if (!filtered.length) {
    list.innerHTML = `<p style="color:var(--text-muted)">No hay cambios en el filtro "${filter === 'pending' ? 'Pendientes de confirmar' : 'Confirmados'}".</p>`;
    return;
  }

  window._changesCache = window._changesCache || {};
  const pillStyle = 'display:inline-flex;align-items:center;gap:.25rem;font-size:.73rem;padding:.22rem .55rem;border-radius:999px;border:1px solid var(--border-subtle);background:rgba(30,41,59,.7);color:#e2e8f0;text-decoration:none;cursor:pointer';
  list.innerHTML = filtered.map(c => {
    window._changesCache[`${projId}:${c.id}`] = c;
    const dur = c.duration_min == null ? '' : (c.duration_min >= 60 ? `${Math.floor(c.duration_min / 60)}h ${c.duration_min % 60}m` : `${c.duration_min} min`);
    const solutionText = (c.solution_summary || c.summary || '').trim();
    const summary = solutionText ? escapeHtml(solutionText) : '<em>Sin solución registrada</em>';
    const expectedText = (c.expected_behavior || '').trim();
    const img = c.result_image_url ? `<div style="margin-top:.5rem"><img src="${escapeHtml(c.result_image_url)}" style="max-width:100%;border-radius:8px"></div>` : '';
    const comments = c.comments.length ? `<details style="margin-top:.5rem"><summary style="cursor:pointer;font-size:.78rem">💬 ${c.comments_count} comentarios</summary>${c.comments.map(m => `<div style="font-size:.75rem;color:var(--text-muted);margin-top:.3rem"><b>${escapeHtml(m.author || '')}</b>: ${escapeHtml(m.text || '')}</div>`).join('')}</details>` : '';

    const commitStats = c.files_changed
      ? `<span style="font-size:.72rem;color:var(--text-muted);margin-left:.35rem">(${c.files_changed} arch · <span style="color:#4ade80">+${c.insertions || 0}</span>/<span style="color:#f87171">-${c.deletions || 0}</span>)</span>`
      : '';

    const actionBtns = [];
    actionBtns.push(`<button type="button" onclick="toggleChangeDetail('${escapeHtml(projId)}', ${c.id}, this)" style="${pillStyle};border-color:rgba(56,189,248,.45);color:#7dd3fc">🔍 Ver detalle</button>`);
    if (c.user_confirmed) {
      actionBtns.push(`<button type="button" onclick="confirmProjectChange('${escapeHtml(projId)}', ${c.id}, false, this)" style="${pillStyle};border-color:rgba(34,197,94,.55);color:#86efac;background:rgba(20,83,45,.45)" title="Confirmado por ti (pulsa para desmarcar)">✅ Confirmado</button>`);
    } else {
      actionBtns.push(`<button type="button" onclick="confirmProjectChange('${escapeHtml(projId)}', ${c.id}, true, this)" style="${pillStyle};border-color:rgba(250,204,21,.45);color:#fde047" title="Confirmar que se ve y ha quedado como esperabas">☑️ Confirmar resultado</button>`);
    }
    actionBtns.push(`<button type="button" onclick="iterateCompletedTask(${c.id})" style="${pillStyle};border-color:rgba(59,130,246,.45);color:#93c5fd" title="Comentar y pedir cambios sobre esta tarea realizada">✏️ Pedir cambios</button>`);
    if (c.commit_url) {
      actionBtns.push(`<a href="${escapeHtml(c.commit_url)}" target="_blank" rel="noopener" style="${pillStyle};border-color:rgba(139,92,246,.45);color:#c4b5fd" title="Abrir commit exacto con el diff en GitHub">🐙 Commit ${escapeHtml(c.commit_short || '')} ↗</a>`);
    } else if (c.commits_url) {
      actionBtns.push(`<a href="${escapeHtml(c.commits_url)}" target="_blank" rel="noopener" style="${pillStyle}" title="Abrir historial de commits en GitHub">🐙 Commits GitHub ↗</a>`);
    }
    if (c.onenote_url) {
      actionBtns.push(`<a href="${escapeHtml(c.onenote_url)}" target="_blank" rel="noopener" style="${pillStyle}" title="Abrir bitácora del proyecto en OneNote">📓 OneNote ↗</a>`);
    }
    if (c.docs_hitos_url) {
      actionBtns.push(`<a href="${escapeHtml(c.docs_hitos_url)}" target="_blank" rel="noopener" style="${pillStyle}" title="Abrir docs/REGISTRO_HITOS.md en GitHub">📄 Hitos ↗</a>`);
    }

    return `<div class="change-item" style="background:rgba(15,23,42,.5);border:1px solid ${c.user_confirmed ? 'rgba(34,197,94,.32)' : 'var(--border-subtle)'};border-radius:10px;padding:.75rem .9rem;margin-bottom:.65rem">
      <div style="display:flex;justify-content:space-between;gap:.5rem;flex-wrap:wrap;align-items:center">
        <div><strong>#${c.id} · ${escapeHtml(c.title)}</strong>${commitStats}</div>
        <small style="color:var(--text-muted)">✅ ${c.completed_at ? formatDate(c.completed_at) : ''}${dur ? ' · ⏱ ' + dur : ''}</small>
      </div>
      <div style="font-size:.8rem;margin-top:.45rem;white-space:pre-wrap;background:rgba(16,185,129,.07);border-left:3px solid #10b981;padding:.4rem .6rem;border-radius:6px"><b style="color:#6ee7b7">🛠️ Solución implementada:</b> ${summary}</div>
      ${expectedText ? `<div style="font-size:.78rem;color:#bae6fd;margin-top:.35rem;white-space:pre-wrap;background:rgba(56,189,248,.07);border-left:3px solid #38bdf8;padding:.4rem .6rem;border-radius:6px"><b style="color:#7dd3fc">👀 Qué se debería ver y cómo debería quedar:</b> ${escapeHtml(expectedText)}</div>` : ''}
      <div style="display:flex;flex-wrap:wrap;gap:.4rem;margin-top:.55rem;align-items:center">
        ${actionBtns.join('')}
      </div>
      <div id="change-detail-${c.id}" data-open="0" data-loaded="0" style="display:none;margin-top:.6rem;padding-top:.55rem;border-top:1px dashed var(--border-subtle)"></div>
      ${img}${comments}
    </div>`;
  }).join('');
}

async function openProjectChangesModal() {
  const projId = state.activeProjectId || 'gestion_proyectos';
  const modal = document.getElementById('changesModal');
  const list = document.getElementById('changesList');
  const meta = document.getElementById('changesModalMeta');
  const proj = (state.projects || []).find(p => p.id === projId);
  const projGitBase = _normalizeGitBaseUrl(proj && proj.git_url);
  const projOneNote = (proj && proj.onenote_url) || '';
  document.getElementById('changesModalTitle').textContent = '📈 Seguimiento de Cambios · ' + (proj ? (proj.name || projId) : projId);
  list.innerHTML = '<span style="color:var(--text-muted)">Cargando cambios...</span>';
  meta.textContent = 'Cargando...';
  modal.classList.add('open');
  try {
    let data = null;
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/changes?limit=30`);
    if (res.ok) {
      data = await res.json();
    } else if (res.status === 404) {
      // Fallback automático si el servidor :8002 lleva en marcha desde antes de añadir /changes
      const tRes = await fetch(`/api/projects/${encodeURIComponent(projId)}/tasks`);
      if (!tRes.ok) throw new Error('HTTP ' + tRes.status);
      const allTasks = await tRes.json();
      const completed = (Array.isArray(allTasks) ? allTasks : (allTasks.tasks || []))
        .filter(t => t.status === 'completed')
        .sort((a, b) => String(b.completed_at || b.created_at || '').localeCompare(String(a.completed_at || a.created_at || '')) || (b.id - a.id))
        .slice(0, 30)
        .map(t => {
          const comments = Array.isArray(t.comments) ? t.comments : [];
          let summary = (t.milestone_result || '').trim();
          if (!summary && comments.length) summary = (comments[comments.length - 1].text || '').trim();
          const outcome = _buildClientChangeOutcome(t, summary);
          let duration_min = null;
          const start = t.launched_at || t.created_at;
          if (start && t.completed_at) {
            const ms = new Date(t.completed_at) - new Date(start);
            if (!Number.isNaN(ms) && ms >= 0) duration_min = Math.floor(ms / 60000);
          }
          const commitHash = (t.commit_hash || '').trim();
          const commitUrl = (t.commit_url || '').trim() || (projGitBase && commitHash ? `${projGitBase}/commit/${commitHash}` : null);
          return {
            id: t.id,
            title: t.title,
            description: t.description || '',
            validation: t.validation || t.milestone_description || '',
            summary,
            solution_summary: outcome.solution_summary,
            expected_behavior: outcome.expected_behavior,
            user_confirmed: !!t.user_confirmed,
            user_confirmed_at: t.user_confirmed_at || null,
            result_image_url: t.result_image_url || '',
            priority: t.priority,
            created_at: t.created_at,
            completed_at: t.completed_at,
            duration_min,
            comments_count: comments.length,
            comments,
            commit_hash: commitHash || null,
            commit_short: commitHash ? commitHash.slice(0, 7) : null,
            commit_url: commitUrl,
            commits_url: projGitBase ? `${projGitBase}/commits/main` : null,
            docs_hitos_url: projGitBase ? `${projGitBase}/blob/main/docs/REGISTRO_HITOS.md` : null,
            onenote_url: projOneNote || null,
            files_changed: 0,
            insertions: 0,
            deletions: 0,
            files: [],
          };
        });
      data = {
        project_id: projId,
        git_url: projGitBase || null,
        commits_url: projGitBase ? `${projGitBase}/commits/main` : null,
        docs_hitos_url: projGitBase ? `${projGitBase}/blob/main/docs/REGISTRO_HITOS.md` : null,
        onenote_url: projOneNote || null,
        total: completed.length,
        changes: completed,
      };
    } else {
      throw new Error('HTTP ' + res.status);
    }

    window._changesModalState = { projId, data, filter: 'all' };
    setChangesFilter('all');
  } catch (e) {
    list.innerHTML = `<span style="color:#f87171">Error cargando cambios: ${escapeHtml(String(e.message || e))}</span>`;
  }
}
window.openProjectChangesModal = openProjectChangesModal;

function _formatStatusInlineMd(str) {
  if (!str) return '';
  let out = escapeHtml(String(str));
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong style="color:var(--text-white);">$1</strong>');
  out = out.replace(/\*([^*]+)\*/g, '<em>$1</em>');
  out = out.replace(/`([^`]+)`/g, '<code style="background:rgba(148,163,184,0.16);padding:0.08rem 0.32rem;border-radius:4px;font-size:0.75rem;color:#e2e8f0;">$1</code>');
  return out;
}

function _cleanOutcomeClient(raw) {
  if (!raw) return '';
  let s = String(raw).split('📋')[0].replace(/<[^>]+>/g, '').trim();
  s = s.replace(/^Soluci[óo]n implementada:\s*/i, '');
  s = s.split(/\s+Validaci[óo]n:\s*/i)[0].trim();
  return s.length > 230 ? s.slice(0, 227) + '...' : s;
}

function _mergeLiveTasksIntoStatusDoc(baseData, allTasks, projId) {
  const data = JSON.parse(JSON.stringify(baseData || {}));
  const tasks = Array.isArray(allTasks) ? allTasks : (allTasks && allTasks.tasks ? allTasks.tasks : []);
  if (!tasks.length) return data;

  const completed = tasks.filter(t => t.status === 'completed');
  const inProgress = tasks.filter(t => t.status === 'in_progress' || t.status === 'launched');
  const pending = tasks.filter(t => t.status !== 'completed' && t.status !== 'in_progress' && t.status !== 'launched');
  const total = tasks.length;
  const pct = total ? Math.round((completed.length / total) * 100) : 0;

  data.status_metrics = {
    total,
    completed: completed.length,
    in_progress: inProgress.length,
    pending: pending.length,
    completion_pct: pct
  };

  const sortedCompleted = [...completed].sort(
    (a, b) => String(b.completed_at || b.created_at || '').localeCompare(String(a.completed_at || a.created_at || '')) || (b.id - a.id)
  );
  const evolution = sortedCompleted.slice(0, 8).map(t => ({
    id: t.id,
    title: t.title,
    outcome: _cleanOutcomeClient(t.milestone_result || t.description || ''),
    completed_at: t.completed_at || t.created_at || ''
  }));
  data.recent_milestones = evolution.slice(0, 5);
  data.summary_scope = data.summary_scope || {};
  if (evolution.length) {
    data.summary_scope.living_evolution = evolution;
  }

  const localNote = localStorage.getItem(`jarvis_status_note_${projId}`);
  if (localNote !== null && !data.summary_scope.custom_note) {
    data.summary_scope.custom_note = localNote;
  }

  const prioRank = p => {
    const v = String(p || 'media').toLowerCase();
    if (v === 'alta' || v === 'high' || v === 'urgente') return 0;
    if (v === 'media' || v === 'medium') return 1;
    return 2;
  };
  const taskProposals = [...inProgress, ...pending]
    .sort((a, b) => (a.status === 'in_progress' ? 0 : 1) - (b.status === 'in_progress' ? 0 : 1) || prioRank(a.priority) - prioRank(b.priority) || b.id - a.id)
    .slice(0, 8)
    .map(t => ({
      source: `Tarea #${t.id} · ${t.status === 'in_progress' ? 'En curso' : 'Prioridad ' + (t.priority || 'media')}`,
      title: t.title,
      detail: (t.description || '').trim().slice(0, 190)
    }));

  const docProposals = (data.improvement_proposals || []).filter(p => !String(p.source || '').startsWith('Tarea #'));
  const seen = new Set(taskProposals.map(p => p.title.toLowerCase()));
  const mergedProposals = [...taskProposals];
  for (const dp of docProposals) {
    if (dp.title && !seen.has(dp.title.toLowerCase()) && mergedProposals.length < 12) {
      seen.add(dp.title.toLowerCase());
      mergedProposals.push(dp);
    }
  }
  data.improvement_proposals = mergedProposals;

  if (data.summary_scope.executive_diagnosis) {
    const top = mergedProposals[0];
    if (top) {
      data.summary_scope.executive_diagnosis.recommended_next_step =
        `**${top.title}** [${top.source}]${top.detail ? ' (' + top.detail + ')' : ''}.`;
    }
  }
  return data;
}

function _buildClientStatusDocFallback(projId, allTasks) {
  const proj = (state.projects || []).find(p => p.id === projId) || {};
  const summary = (proj.description || '').trim() || `Proyecto ${proj.name || projId} gestionado en el ecosistema Robot Organizador.`;
  const base = {
    success: true,
    project_id: projId,
    project_name: proj.name || projId,
    doc_path: 'docs/ESTADO_ACTUAL.md',
    updated_at: new Date().toLocaleString('es-ES'),
    summary_scope: {
      category: proj.category || 'General',
      port: proj.port || null,
      folder_path: proj.folder_path || '',
      headline: summary,
      custom_note: localStorage.getItem(`jarvis_status_note_${projId}`) || '',
      executive_summary: summary,
      objective_paragraphs: [summary],
      key_highlights: [],
      process_steps: [],
      detailed_process_steps: [],
      content_inventory: { tech_stack: [], counts: {} },
      living_evolution: [],
      executive_diagnosis: {
        what_we_have_now: `${proj.name || projId} operativo dentro del ecosistema.`,
        recommended_next_step: 'Revisar tareas pendientes del backlog.'
      },
      ecosystem_checks: {
        GitHub: !!proj.git_url,
        OneNote: !!proj.onenote_url,
        NotebookLM: !!proj.notebooklm_url
      }
    },
    status_metrics: { total: 0, completed: 0, in_progress: 0, pending: 0, completion_pct: 0 },
    recent_milestones: [],
    recent_commits: [],
    improvement_proposals: [],
    links: {
      service_url: proj.url || null,
      git_url: _normalizeGitBaseUrl(proj.git_url) || null,
      onenote_url: proj.onenote_url || null,
      notebooklm_url: proj.notebooklm_url || null
    },
    markdown: `# Estado Actual — ${proj.name || projId}\n\n## 1. Descripción Resumida y Alcance\n\n${summary}\n`
  };
  return _mergeLiveTasksIntoStatusDoc(base, allTasks, projId);
}

function _renderInventoryGroup(title, icon, items) {
  if (!items || !items.length) return '';
  return `
    <div style="background:rgba(2,6,23,0.42);border:1px solid var(--border-subtle);border-radius:8px;padding:0.65rem 0.8rem;">
      <div style="font-size:0.78rem;font-weight:700;color:#bfdbfe;margin-bottom:0.35rem;">${icon} ${escapeHtml(title)}</div>
      <ul style="margin:0 0 0 1.05rem;padding:0;display:grid;gap:0.24rem;font-size:0.77rem;line-height:1.42;color:var(--text-secondary);">
        ${items.map(it => `<li>${_formatStatusInlineMd(it)}</li>`).join('')}
      </ul>
    </div>
  `;
}

function _renderProjectStatusModal(data) {
  const titleEl = document.getElementById('statusDocModalTitle');
  const metaEl = document.getElementById('statusDocModalMeta');
  const contentEl = document.getElementById('statusDocContent');
  const mdEl = document.getElementById('statusDocMarkdownPreview');
  const linksEl = document.getElementById('statusDocLinks');
  const noteInput = document.getElementById('statusNoteInput');

  const scope = data.summary_scope || {};
  const metrics = data.status_metrics || {};
  const recent = data.recent_milestones || [];
  const commits = data.recent_commits || [];
  const proposals = data.improvement_proposals || [];
  const links = data.links || {};
  const inv = scope.content_inventory || {};
  const counts = inv.counts || {};
  const diag = scope.executive_diagnosis || {};
  const detailedSteps = scope.detailed_process_steps || [];
  const evolution = scope.living_evolution || recent || [];

  window._currentStatusDocData = data;
  if (noteInput) {
    noteInput.value = scope.custom_note || '';
  }

  titleEl.textContent = `📋 Estado Actual · ${data.project_name || data.project_id}`;
  metaEl.textContent = `Actualizado automáticamente: ${data.updated_at || 'Ahora'} · Categoría: ${scope.category || 'General'} · Archivo vivo: docs/ESTADO_ACTUAL.md`;
  mdEl.textContent = data.markdown || '';
  window._lastStatusDocMarkdown = data.markdown || '';

  const linkBtns = [];
  if (links.service_url) linkBtns.push(`<a href="${escapeHtml(links.service_url)}" target="_blank" class="btn btn-xs btn-outline" style="text-decoration:none;">🔗 Servicio</a>`);
  if (links.git_url) linkBtns.push(`<a href="${escapeHtml(links.git_url)}" target="_blank" class="btn btn-xs btn-outline" style="text-decoration:none;">🐙 GitHub</a>`);
  if (links.onenote_url) linkBtns.push(`<a href="${escapeHtml(links.onenote_url)}" target="_blank" class="btn btn-xs btn-outline" style="text-decoration:none;">📓 OneNote</a>`);
  if (links.notebooklm_url) linkBtns.push(`<a href="${escapeHtml(links.notebooklm_url)}" target="_blank" class="btn btn-xs btn-outline" style="text-decoration:none;">📘 NotebookLM</a>`);
  linksEl.innerHTML = linkBtns.join('');

  const headlineHtml = scope.headline
    ? `<div style="font-size:0.84rem;font-weight:600;color:var(--text-white);padding:0.48rem 0.7rem;background:rgba(59,130,246,0.12);border-left:3px solid #60a5fa;border-radius:6px;margin-bottom:0.65rem;">
         📌 ${escapeHtml(scope.headline)}
       </div>`
    : '';

  const customNoteHtml = scope.custom_note
    ? `<div style="font-size:0.8rem;color:#fef3c7;padding:0.5rem 0.75rem;background:rgba(245,158,11,0.14);border:1px solid rgba(245,158,11,0.35);border-radius:8px;margin-bottom:0.7rem;display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">
         <div><strong>💬 Comentario / Nota del Proyecto:</strong> ${escapeHtml(scope.custom_note)}</div>
         <button type="button" class="btn btn-xs btn-secondary" onclick="toggleStatusNoteEditor(true)" style="flex-shrink:0;">✏️ Editar</button>
       </div>`
    : '';

  const diagHtml = (diag.what_we_have_now || diag.recommended_next_step)
    ? `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:0.6rem;margin-bottom:0.8rem;">
         <div style="background:rgba(16,185,129,0.1);border:1px solid rgba(16,185,129,0.32);border-radius:8px;padding:0.65rem 0.8rem;">
           <div style="font-size:0.75rem;font-weight:700;color:#6ee7b7;margin-bottom:0.28rem;">🟢 ¿QUÉ TENEMOS CONSOLIDADO AHORA?</div>
           <div style="font-size:0.79rem;line-height:1.46;color:var(--text-secondary);">${_formatStatusInlineMd(diag.what_we_have_now || '')}</div>
         </div>
         <div style="background:rgba(245,158,11,0.1);border:1px solid rgba(245,158,11,0.32);border-radius:8px;padding:0.65rem 0.8rem;">
           <div style="font-size:0.75rem;font-weight:700;color:#fcd34d;margin-bottom:0.28rem;">🎯 ¿CUÁL DEBERÍA SER EL SIGUIENTE PASO?</div>
           <div style="font-size:0.79rem;line-height:1.46;color:var(--text-secondary);">${_formatStatusInlineMd(diag.recommended_next_step || '')}</div>
         </div>
       </div>`
    : '';

  const objParas = (scope.objective_paragraphs && scope.objective_paragraphs.length)
    ? scope.objective_paragraphs
    : [scope.executive_summary || ''];
  const objectiveHtml = objParas
    .filter(Boolean)
    .map(p => `<p style="margin:0 0 0.5rem;font-size:0.82rem;line-height:1.54;color:var(--text-secondary);">${_formatStatusInlineMd(p)}</p>`)
    .join('');

  const highlightsHtml = (scope.key_highlights && scope.key_highlights.length)
    ? `<div style="margin-top:0.55rem;background:rgba(2,6,23,0.36);border:1px solid var(--border-subtle);border-radius:8px;padding:0.6rem 0.8rem;">
         <div style="font-size:0.77rem;font-weight:700;color:#c4b5fd;margin-bottom:0.35rem;">✨ Especificaciones, KPIs y Puntos Clave</div>
         <ul style="margin:0 0 0 1.05rem;padding:0;display:grid;gap:0.22rem;font-size:0.77rem;line-height:1.42;color:var(--text-secondary);">
           ${scope.key_highlights.map(h => `<li>${_formatStatusInlineMd(h)}</li>`).join('')}
         </ul>
       </div>`
    : '';

  const techBadges = (inv.tech_stack || []).map(t =>
    `<span style="display:inline-flex;align-items:center;padding:0.18rem 0.52rem;border-radius:999px;font-size:0.71rem;background:rgba(139,92,246,0.16);color:#ddd6fe;border:1px solid rgba(139,92,246,0.35);">⚙️ ${escapeHtml(t)}</span>`
  ).join('');

  const countPills = [];
  if (counts.code_files) countPills.push(`📦 <strong>${counts.code_files}</strong> archivos código`);
  if (counts.api_endpoints) countPills.push(`🔌 <strong>${counts.api_endpoints}</strong> endpoints API`);
  if (counts.ui_views) countPills.push(`🖥️ <strong>${counts.ui_views}</strong> vistas / entregables`);
  if (counts.doc_files) countPills.push(`📚 <strong>${counts.doc_files}</strong> docs técnicos`);
  if (counts.test_files) countPills.push(`🧪 <strong>${counts.test_files}</strong> suites test (${counts.test_cases || 0} pruebas)`);
  const countsBarHtml = countPills.length
    ? `<div style="display:flex;flex-wrap:wrap;gap:0.55rem;margin-top:0.55rem;font-size:0.75rem;color:var(--text-secondary);background:rgba(0,0,0,0.24);padding:0.45rem 0.65rem;border-radius:7px;border:1px solid var(--border-subtle);">
         ${countPills.map(c => `<span>${c}</span>`).join('<span style="opacity:0.35;">|</span>')}
       </div>`
    : '';

  const inventoryGroupsHtml = [
    _renderInventoryGroup('Módulos, Servicios y Lógica Principal', '🧩', inv.backend_modules),
    _renderInventoryGroup('APIs, Endpoints y Automatizaciones', '🔌', inv.api_and_automation),
    _renderInventoryGroup('Interfaz Web, Vistas y Entregables', '🖥️', inv.frontend_and_deliverables),
    _renderInventoryGroup('Documentación Estructural y Fases', '📚', inv.docs_and_phases),
    _renderInventoryGroup('Validación Técnica y Suite de Pruebas', '🧪', inv.tests_and_validation),
  ].filter(Boolean).join('');

  const detailedStepsHtml = detailedSteps.length
    ? `<div style="margin-top:0.75rem;">
         <div style="font-size:0.81rem;font-weight:700;color:#93c5fd;margin-bottom:0.4rem;">🗺️ Flujo Funcional Detallado Paso a Paso (docs/PROCESO_PROYECTO.md)</div>
         <div style="display:grid;gap:0.45rem;">
           ${detailedSteps.map((st, idx) => `
             <div style="background:rgba(2,6,23,0.42);border:1px solid var(--border-subtle);border-radius:8px;padding:0.55rem 0.75rem;">
               <div style="font-size:0.79rem;font-weight:700;color:var(--text-white);">${idx + 1}. ${escapeHtml(st.title || '')}</div>
               ${st.description ? `<div style="font-size:0.77rem;line-height:1.43;color:var(--text-secondary);margin-top:0.2rem;">${_formatStatusInlineMd(st.description)}</div>` : ''}
               ${(st.files || st.skills) ? `<div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-top:0.3rem;font-size:0.71rem;color:var(--text-muted);">
                 ${st.files ? `<span>📂 <code>${escapeHtml(st.files)}</code></span>` : ''}
                 ${st.skills ? `<span style="color:#a7f3d0;">🧠 Skills: <code>${escapeHtml(st.skills)}</code></span>` : ''}
               </div>` : ''}
             </div>
           `).join('')}
         </div>
       </div>`
    : ((scope.process_steps && scope.process_steps.length)
        ? `<div style="margin-top:0.65rem;"><strong style="font-size:0.78rem;color:var(--text-white);">Alcance funcional (pasos del proceso):</strong><ol style="margin:0.35rem 0 0 1.2rem;padding:0;font-size:0.79rem;color:var(--text-secondary);display:grid;gap:0.2rem;">${scope.process_steps.map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ol></div>`
        : '');

  const evolutionHtml = evolution.length
    ? `<div style="margin-top:0.75rem;background:rgba(2,6,23,0.42);border:1px solid var(--border-subtle);border-radius:8px;padding:0.65rem 0.8rem;">
         <div style="font-size:0.8rem;font-weight:700;color:#6ee7b7;margin-bottom:0.35rem;">📈 Evolución Viva Incorporada con las Últimas Modificaciones</div>
         <ul style="margin:0 0 0 1.05rem;padding:0;display:grid;gap:0.3rem;font-size:0.77rem;line-height:1.42;color:var(--text-secondary);">
           ${evolution.map(ev => `
             <li>
               <strong style="color:var(--text-white);">#${escapeHtml(String(ev.id))} ${escapeHtml(ev.title || '')}</strong>
               ${ev.completed_at ? `<span style="font-size:0.7rem;color:var(--text-muted);"> (${escapeHtml(String(ev.completed_at).slice(0, 10))})</span>` : ''}
               ${ev.outcome ? `<span style="color:var(--text-secondary);"> — ${escapeHtml(ev.outcome)}</span>` : ''}
             </li>
           `).join('')}
         </ul>
       </div>`
    : '';

  const ecoEntries = Object.entries(scope.ecosystem_checks || {});
  const ecoBadges = ecoEntries.map(([k, ok]) =>
    `<span style="display:inline-flex;align-items:center;gap:0.25rem;padding:0.2rem 0.5rem;border-radius:999px;font-size:0.72rem;background:${ok ? 'rgba(16,185,129,0.14)' : 'rgba(245,158,11,0.14)'};color:${ok ? '#6ee7b7' : '#fcd34d'};border:1px solid ${ok ? 'rgba(16,185,129,0.35)' : 'rgba(245,158,11,0.35)'};">${ok ? '✅' : '⚠️'} ${escapeHtml(k)}</span>`
  ).join('');

  const recentHtml = recent.length
    ? `<div style="margin-top:0.65rem;"><strong style="font-size:0.78rem;color:var(--text-white);">Últimos hitos verificados:</strong><ul style="margin:0.35rem 0 0 1.1rem;padding:0;font-size:0.79rem;color:var(--text-secondary);display:grid;gap:0.25rem;">${recent.map(r => `<li><strong>#${escapeHtml(String(r.id))} ${escapeHtml(r.title)}</strong>${r.outcome ? ` <span style="color:var(--text-muted);">— ${escapeHtml(r.outcome)}</span>` : ''}</li>`).join('')}</ul></div>`
    : '<p style="margin:0.5rem 0 0;font-size:0.79rem;color:var(--text-muted);">Sin hitos completados aún.</p>';

  const commitsHtml = commits.length
    ? `<div style="margin-top:0.6rem;"><strong style="font-size:0.78rem;color:var(--text-white);">Últimos commits en Git:</strong><ul style="margin:0.3rem 0 0 1.1rem;padding:0;font-size:0.76rem;color:var(--text-muted);display:grid;gap:0.2rem;">${commits.map(c => `<li><code>${escapeHtml(c.short)}</code> ${escapeHtml(c.subject)} (${escapeHtml(c.date)})</li>`).join('')}</ul></div>`
    : '';

  const proposalsHtml = proposals.length
    ? `<ol style="margin:0.4rem 0 0 1.2rem;padding:0;display:grid;gap:0.45rem;font-size:0.81rem;">${proposals.map(p => `<li><span style="display:inline-block;padding:0.1rem 0.4rem;border-radius:4px;font-size:0.68rem;background:rgba(59,130,246,0.18);color:#93c5fd;margin-right:0.35rem;">${escapeHtml(p.source || 'Mejora')}</span><strong style="color:var(--text-white);">${escapeHtml(p.title)}</strong>${p.detail ? `<div style="font-size:0.76rem;color:var(--text-muted);margin-top:0.15rem;">${escapeHtml(p.detail)}</div>` : ''}</li>`).join('')}</ol>`
    : '<p style="margin:0.35rem 0 0;font-size:0.8rem;color:#6ee7b7;">✅ No hay mejoras pendientes detectadas; proyecto al día.</p>';

  contentEl.innerHTML = `
    <div style="display:grid;gap:0.9rem;">
      <section style="background:rgba(15,23,42,0.58);border:1px solid var(--border-subtle);border-radius:10px;padding:0.95rem 1.05rem;">
        <h4 style="margin:0 0 0.6rem;font-size:0.95rem;color:#93c5fd;">1. Descripción Detallada, Contenido Vivo y Alcance del Proyecto</h4>
        ${headlineHtml}
        ${customNoteHtml}
        ${diagHtml}
        <div style="margin-bottom:0.45rem;">
          <div style="font-size:0.8rem;font-weight:700;color:var(--text-white);margin-bottom:0.3rem;">🎯 Propósito, Visión y Objetivo Integral</div>
          ${objectiveHtml}
        </div>
        ${highlightsHtml}
        ${techBadges ? `<div style="display:flex;flex-wrap:wrap;gap:0.35rem;margin-top:0.65rem;">${techBadges}</div>` : ''}
        ${countsBarHtml}
        ${inventoryGroupsHtml ? `<div style="margin-top:0.75rem;"><div style="font-size:0.81rem;font-weight:700;color:#93c5fd;margin-bottom:0.4rem;">📦 Todo lo que Contiene Hoy el Proyecto (Inventario en Vivo)</div><div style="display:grid;gap:0.5rem;">${inventoryGroupsHtml}</div></div>` : ''}
        ${detailedStepsHtml}
        ${evolutionHtml}
        ${ecoBadges ? `<div style="display:flex;flex-wrap:wrap;gap:0.35rem;margin-top:0.75rem;">${ecoBadges}</div>` : ''}
      </section>

      <section style="background:rgba(15,23,42,0.55);border:1px solid var(--border-subtle);border-radius:10px;padding:0.85rem 1rem;">
        <h4 style="margin:0 0 0.5rem;font-size:0.9rem;color:#6ee7b7;">2. Estado Actual Operativo</h4>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:0.5rem;">
          <div style="background:rgba(0,0,0,0.28);padding:0.5rem 0.65rem;border-radius:8px;border:1px solid var(--border-subtle);">
            <div style="font-size:0.68rem;color:var(--text-muted);">Progreso</div>
            <div style="font-size:1.05rem;font-weight:700;color:#6ee7b7;">${metrics.completion_pct ?? 0}%</div>
          </div>
          <div style="background:rgba(0,0,0,0.28);padding:0.5rem 0.65rem;border-radius:8px;border:1px solid var(--border-subtle);">
            <div style="font-size:0.68rem;color:var(--text-muted);">Completadas</div>
            <div style="font-size:1.05rem;font-weight:700;color:var(--text-white);">${metrics.completed ?? 0} / ${metrics.total ?? 0}</div>
          </div>
          <div style="background:rgba(0,0,0,0.28);padding:0.5rem 0.65rem;border-radius:8px;border:1px solid var(--border-subtle);">
            <div style="font-size:0.68rem;color:var(--text-muted);">En Curso</div>
            <div style="font-size:1.05rem;font-weight:700;color:#93c5fd;">${metrics.in_progress ?? 0}</div>
          </div>
          <div style="background:rgba(0,0,0,0.28);padding:0.5rem 0.65rem;border-radius:8px;border:1px solid var(--border-subtle);">
            <div style="font-size:0.68rem;color:var(--text-muted);">Pendientes</div>
            <div style="font-size:1.05rem;font-weight:700;color:#fcd34d;">${metrics.pending ?? 0}</div>
          </div>
        </div>
        ${recentHtml}
        ${commitsHtml}
      </section>

      <section style="background:rgba(15,23,42,0.55);border:1px solid var(--border-subtle);border-radius:10px;padding:0.85rem 1rem;">
        <h4 style="margin:0 0 0.45rem;font-size:0.9rem;color:#fcd34d;">3. Siguientes Propuestas de Mejora</h4>
        ${proposalsHtml}
      </section>
    </div>
  `;
}

function toggleStatusNoteEditor(forceState) {
  const box = document.getElementById('statusNoteEditorBox');
  if (!box) return;
  const show = typeof forceState === 'boolean' ? forceState : (box.style.display === 'none');
  box.style.display = show ? 'block' : 'none';
  if (show) {
    const inp = document.getElementById('statusNoteInput');
    if (inp) inp.focus();
  }
}
window.toggleStatusNoteEditor = toggleStatusNoteEditor;

async function saveProjectStatusNote() {
  const projId = state.activeProjectId || 'gestion_proyectos';
  const inp = document.getElementById('statusNoteInput');
  const note = inp ? inp.value.trim() : '';
  try {
    localStorage.setItem(`jarvis_status_note_${projId}`, note);
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/status-note`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ note })
    });
    if (res.ok) {
      const data = await res.json();
      _renderProjectStatusModal(data);
    } else if (window._currentStatusDocData) {
      window._currentStatusDocData.summary_scope = window._currentStatusDocData.summary_scope || {};
      window._currentStatusDocData.summary_scope.custom_note = note;
      _renderProjectStatusModal(window._currentStatusDocData);
    }
    toggleStatusNoteEditor(false);
    showToast('✅ Comentario guardado en la descripción del proyecto', 'success');
  } catch (e) {
    showToast('Error guardando nota: ' + String(e.message || e), 'error');
  }
}
window.saveProjectStatusNote = saveProjectStatusNote;

async function openProjectStatusModal(refresh = false) {
  const projId = state.activeProjectId || 'gestion_proyectos';
  const modal = document.getElementById('statusDocModal');
  const titleEl = document.getElementById('statusDocModalTitle');
  const metaEl = document.getElementById('statusDocModalMeta');
  const contentEl = document.getElementById('statusDocContent');
  if (!modal) return;

  toggleStatusNoteEditor(false);
  titleEl.textContent = `📋 Estado Actual · ${projId}`;
  metaEl.textContent = 'Generando dossier detallado y vivo...';
  contentEl.innerHTML = '<span style="color:var(--text-muted);">Escaneando contenido actual, flujo funcional, evolución y siguientes pasos...</span>';
  modal.classList.add('open');

  try {
    let data = null;
    const res = await fetch(`/api/projects/${encodeURIComponent(projId)}/status-doc${refresh ? '?refresh=true' : ''}`);
    if (res.ok) {
      data = await res.json();
    } else if (res.status === 404) {
      const [staticRes, tRes] = await Promise.all([
        fetch(`/static/status_docs/${encodeURIComponent(projId)}.json?t=${Date.now()}`),
        fetch(`/api/projects/${encodeURIComponent(projId)}/tasks`)
      ]);
      const allTasks = tRes.ok ? await tRes.json() : [];
      if (staticRes.ok) {
        const staticJson = await staticRes.json();
        data = _mergeLiveTasksIntoStatusDoc(staticJson, allTasks, projId);
      } else {
        data = _buildClientStatusDocFallback(projId, allTasks);
      }
    } else {
      throw new Error('HTTP ' + res.status);
    }
    _renderProjectStatusModal(data);
    if (refresh) {
      showToast('✅ Dossier de Estado Actual regenerado', 'success');
    }
  } catch (e) {
    contentEl.innerHTML = `<span style="color:#f87171">Error cargando estado actual: ${escapeHtml(String(e.message || e))}</span>`;
  }
}
window.openProjectStatusModal = openProjectStatusModal;

async function copyProjectStatusMarkdown() {
  const text = window._lastStatusDocMarkdown || document.getElementById('statusDocMarkdownPreview')?.textContent || '';
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    showToast('📋 Documento Markdown copiado al portapapeles', 'success');
  } catch (e) {
    showToast('No se pudo copiar automáticamente al portapapeles', 'error');
  }
}
window.copyProjectStatusMarkdown = copyProjectStatusMarkdown;

// =========================================================================
// HISTÓRICO GLOBAL DE TAREAS COMPLETADAS (Botón 📜 Histórico en barra derecha)
// =========================================================================
let _completedHistoryItems = [];
let _completedHistoryExpandedId = null;

async function openCompletedHistoryModal() {
  const modal = document.getElementById('completedHistoryModal');
  if (!modal) return;
  modal.classList.add('open');
  await loadCompletedHistoryModal(true);
}

async function loadCompletedHistoryModal(forceRefresh = false) {
  const listEl = document.getElementById('completedHistoryList');
  const metaEl = document.getElementById('completedHistoryMeta');
  if (!listEl) return;

  if (forceRefresh || _completedHistoryItems.length === 0) {
    listEl.innerHTML = '<div style="color:var(--text-muted); padding:1.2rem; text-align:center;">Cargando histórico de tareas completadas...</div>';
  }

  try {
    let tasks = [];
    let res = null;
    try {
      res = await fetch('/api/tasks/completed-history?limit=150');
    } catch (e) {
      res = null;
    }

    if (res && res.ok) {
      const data = await res.json();
      tasks = Array.isArray(data.tasks) ? data.tasks : [];
    } else {
      // Fallback automático si el servidor :8002 aún no se ha reiniciado con el nuevo endpoint
      const projRes = await fetch('/api/projects');
      const projects = projRes.ok ? await projRes.json() : [];
      const allByProj = await Promise.all(
        projects.map(async (p) => {
          try {
            const tr = await fetch(`/api/projects/${encodeURIComponent(p.id)}/tasks`);
            if (!tr.ok) return [];
            const pts = await tr.json();
            return (Array.isArray(pts) ? pts : [])
              .filter(t => t.status === 'completed')
              .map(t => ({ ...t, project_name: p.name, project_icon: p.icon || '📁' }));
          } catch (_) {
            return [];
          }
        })
      );
      tasks = allByProj.flat().sort((a, b) => {
        const da = (a.completed_at || a.created_at || '');
        const db = (b.completed_at || b.created_at || '');
        if (db !== da) return db.localeCompare(da);
        return (b.id || 0) - (a.id || 0);
      });
    }

    _completedHistoryItems = tasks;

    // Rellenar filtro de proyectos conservando selección actual
    const sel = document.getElementById('completedHistoryProjectFilter');
    if (sel) {
      const prev = sel.value || 'all';
      const projMap = new Map();
      tasks.forEach(t => {
        if (t.project_id && !projMap.has(t.project_id)) {
          projMap.set(t.project_id, t.project_name || t.project_id);
        }
      });
      sel.innerHTML = '<option value="all">Todos los proyectos (' + tasks.length + ')</option>' +
        Array.from(projMap.entries())
          .sort((a, b) => a[1].localeCompare(b[1]))
          .map(([pid, pname]) => `<option value="${escapeHtml(pid)}">${escapeHtml(pname)}</option>`)
          .join('');
      if (prev !== 'all' && projMap.has(prev)) {
        sel.value = prev;
      }
    }

    if (metaEl) {
      metaEl.textContent = `${tasks.length} tareas finalizadas disponibles · Haz clic en cualquier tarea para revisar propuesta, implementación y navegar al proyecto`;
    }
    renderCompletedHistoryList();
  } catch (err) {
    console.error('Error cargando histórico de completadas:', err);
    listEl.innerHTML = '<div style="color:#f87171; padding:1rem; text-align:center;">No se pudo cargar el histórico de tareas completadas.</div>';
  }
}

function renderCompletedHistoryList() {
  const listEl = document.getElementById('completedHistoryList');
  if (!listEl) return;

  const projFilter = document.getElementById('completedHistoryProjectFilter')?.value || 'all';
  const query = (document.getElementById('completedHistorySearch')?.value || '').trim().toLowerCase();

  const filtered = _completedHistoryItems.filter(t => {
    if (projFilter !== 'all' && t.project_id !== projFilter) return false;
    if (!query) return true;
    const hay = [
      `#${t.id}`,
      t.title || '',
      t.project_name || '',
      t.description || '',
      t.validation || '',
      t.proposed_model || '',
      t.selected_model || '',
      t.model_selection_reason || '',
      t.final_summary || '',
      t.milestone_result || ''
    ].join(' ').toLowerCase();
    return hay.includes(query);
  });

  if (filtered.length === 0) {
    listEl.innerHTML = '<div style="color:var(--text-muted); padding:1.5rem; text-align:center;">No se encontraron tareas completadas con ese filtro.</div>';
    return;
  }

  listEl.innerHTML = filtered.map(t => {
    const isExpanded = _completedHistoryExpandedId === t.id;
    const dateRaw = t.completed_at || t.created_at || '';
    const dateStr = dateRaw ? dateRaw.replace('T', ' ').slice(0, 16) : 'Sin fecha';
    const snippetSource = (t.final_summary || t.milestone_result || t.description || '').replace(/[#*`>_]/g, '').trim();
    const snippet = snippetSource.length > 180 ? snippetSource.slice(0, 180) + '…' : (snippetSource || 'Sin resumen registrado.');
    const comments = Array.isArray(t.comments) ? t.comments : [];
    const safeRenderMd = (txt) => (typeof renderMarkdownLite === 'function' ? renderMarkdownLite(txt) : escapeHtml(txt).replace(/\n/g, '<br/>'));

    const hEst = estimateClientModelForTask(t);
    const hProposed = (t.proposed_model || '').trim() || hEst.model;
    const hSelected = (t.selected_model || '').trim() || hProposed;
    const hReason = (t.model_selection_reason || '').trim() || hEst.reason;
    const hOverridden = Boolean(hSelected && hProposed && hSelected !== hProposed);

    let detailHtml = '';
    if (isExpanded) {
      const proposalHtml = t.description
        ? `<div class="md-content">${safeRenderMd(t.description)}</div>`
        : '<span style="color:var(--text-muted);">Sin descripción inicial registrada.</span>';
      const validationHtml = (t.validation || t.milestone_description)
        ? `<div class="history-subbox"><strong>✅ Criterio de validación:</strong> ${escapeHtml(t.validation || t.milestone_description)}</div>`
        : '';
      const motorHistoryBox = `
        <div class="history-subbox" style="border-left-color:#a78bfa; background:rgba(139,92,246,0.09);">
          <strong>🤖 Motor IA:</strong> ${escapeHtml(hSelected)}
          ${hOverridden ? ` <em>(✏️ elegido manualmente · IA propuso: ${escapeHtml(hProposed)})</em>` : ' <em>(✨ propuesto por IA)</em>'}
          ${hReason ? `<br><span style="color:var(--text-muted); font-size:0.73rem;">💡 ${escapeHtml(hReason)}</span>` : ''}
        </div>`;
      const implText = t.final_summary || t.milestone_result || (comments.length ? comments[comments.length - 1].content : '');
      const implHtml = implText
        ? `<div class="md-content">${safeRenderMd(implText)}</div>`
        : '<span style="color:var(--text-muted);">Sin resumen de implementación adicional.</span>';
      const commentsHtml = comments.length
        ? `<details class="history-comments-details"><summary>💬 Ver trazabilidad y comentarios (${comments.length})</summary><div class="history-comments-list">${comments.map(c => `<div class="history-comment-item"><div class="history-comment-meta"><strong>${escapeHtml(c.author || 'Sistema')}</strong> · ${escapeHtml((c.created_at || '').replace('T', ' ').slice(0, 16))}</div><div class="md-content">${safeRenderMd(c.content || '')}</div></div>`).join('')}</div></details>`
        : '';

      detailHtml = `
        <div class="history-detail-body">
          <div class="history-detail-section">
            <div class="history-section-title">📝 Qué se proponía</div>
            ${proposalHtml}
            ${validationHtml}
            ${motorHistoryBox}
          </div>
          <div class="history-detail-section history-detail-impl">
            <div class="history-section-title">🚀 Cómo acabó y qué se implementó</div>
            ${implHtml}
          </div>
          ${commentsHtml}
        </div>
      `;
    }

    return `
      <div class="history-task-card ${isExpanded ? 'expanded' : ''}">
        <div class="history-card-top" onclick="toggleCompletedHistoryDetail(${t.id})">
          <div class="history-card-main">
            <div class="history-card-badges">
              <span class="history-proj-badge">${escapeHtml(t.project_icon || '📁')} ${escapeHtml(t.project_name || t.project_id)}</span>
              <span class="history-id-badge">#${t.id}</span>
              <span class="history-motor-badge" title="${escapeHtml(hReason)}">🤖 ${escapeHtml(hSelected)}</span>
              <span class="history-date-badge">✅ ${escapeHtml(dateStr)}</span>
            </div>
            <div class="history-card-title">${escapeHtml(t.title || 'Sin título')}</div>
            ${!isExpanded ? `<div class="history-card-snippet">${escapeHtml(snippet)}</div>` : ''}
          </div>
          <div class="history-card-actions" onclick="event.stopPropagation()">
            <button type="button" class="btn btn-secondary btn-xs" onclick="toggleCompletedHistoryDetail(${t.id})">
              ${isExpanded ? '🔼 Ocultar' : '🔍 Ver detalle'}
            </button>
            <button type="button" class="btn btn-secondary btn-xs" onclick="iterateCompletedTask(${t.id})" title="Hacer comentarios o pedir cambios sobre esta tarea realizada">
              ✏️ Pedir cambios
            </button>
            <button type="button" class="btn btn-primary btn-xs" onclick="navigateToCompletedTask('${escapeHtml(t.project_id)}', ${t.id})" title="Ir al proyecto y abrir esta tarea">
              📂 Ir al proyecto
            </button>
          </div>
        </div>
        ${detailHtml}
      </div>
    `;
  }).join('');
}

function toggleCompletedHistoryDetail(taskId) {
  _completedHistoryExpandedId = (_completedHistoryExpandedId === taskId) ? null : taskId;
  renderCompletedHistoryList();
}

async function navigateToCompletedTask(projectId, taskId) {
  closeModal('completedHistoryModal');
  if (projectId && typeof selectProject === 'function') {
    await selectProject(projectId);
  }
  setTimeout(() => {
    const taskObj = (state.tasks || []).find(t => t.id === taskId) || _completedHistoryItems.find(t => t.id === taskId);
    if (taskObj && typeof openTaskModal === 'function') {
      openTaskModal(taskObj);
    }
  }, 220);
}

window.openCompletedHistoryModal = openCompletedHistoryModal;
window.loadCompletedHistoryModal = loadCompletedHistoryModal;
window.renderCompletedHistoryList = renderCompletedHistoryList;
window.toggleCompletedHistoryDetail = toggleCompletedHistoryDetail;
window.navigateToCompletedTask = navigateToCompletedTask;

// Close modals when clicking outside modal-dialog or on Escape key
document.querySelectorAll('.modal-overlay').forEach(overlay => {
  overlay.addEventListener('click', (e) => {
    if (e.target === overlay) {
      overlay.classList.remove('open');
    }
  });
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    document.querySelectorAll('.modal-overlay.open').forEach(m => m.classList.remove('open'));
  }
});

// ==========================================================================
// PROJECT NOTES & IDEAS (TEXT + VOICE TRANSCRIPTION + HISTORY + TO TASK)
// ==========================================================================
let _voiceNoteRecognition = null;
let _voiceNoteIsRecording = false;
let _voiceNoteOrigin = 'tab';
let _voiceNoteBaseText = '';
let _voiceNoteFinalTranscript = '';
let _voiceNoteInterimTranscript = '';

function showNotesView() {
  if (tasksContainerEl) tasksContainerEl.style.display = 'none';
  if (notesContainerEl) notesContainerEl.style.display = 'flex';
}

function showTasksView() {
  if (notesContainerEl) notesContainerEl.style.display = 'none';
  if (tasksContainerEl) tasksContainerEl.style.display = '';
}

function updateNotesCounters() {
  const notes = state.notes || [];
  const activeCount = notes.filter(n => n.status === 'active').length;
  const convertedCount = notes.filter(n => n.status === 'converted').length;
  const totalCount = notes.length;

  if (countNotesEl) countNotesEl.textContent = totalCount;
  const ids = [
    ['notesCountActive', activeCount],
    ['notesCountAll', totalCount],
    ['notesCountConverted', convertedCount],
    ['generalNotesCount', totalCount],
    ['generalNotesCountActive', activeCount],
    ['generalNotesCountAll', totalCount],
    ['generalNotesCountConverted', convertedCount],
    ['protocolNotesBadge', activeCount],
  ];
  ids.forEach(([id, val]) => {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  });

  const subtitleEl = document.getElementById('protocolNotesSubtitle');
  if (subtitleEl) {
    subtitleEl.textContent = totalCount > 0
      ? `${activeCount} activa${activeCount === 1 ? '' : 's'} · ${totalCount} en total`
      : 'Activas, dictado por voz y paso a tarea';
  }
  const modalMetaEl = document.getElementById('projectNotesModalMeta');
  if (modalMetaEl) {
    modalMetaEl.textContent = `${activeCount} activa${activeCount === 1 ? '' : 's'} · ${convertedCount} convertida${convertedCount === 1 ? '' : 's'} · ${totalCount} en total`;
  }
}

async function openProjectNotesModal() {
  const modal = document.getElementById('projectNotesModal');
  if (!modal) return;
  const proj = (state.projects || []).find(p => p.id === state.activeProjectId);
  const titleEl = document.getElementById('projectNotesModalTitle');
  if (titleEl) {
    titleEl.textContent = proj ? `📝 Notas del Proyecto · ${proj.name}` : '📝 Notas del Proyecto';
  }
  modal.classList.add('open');
  updateNotesCounters();
  renderNotesList();
  if (state.activeProjectId) {
    await loadProjectNotes(state.activeProjectId, true);
  }
}
window.openProjectNotesModal = openProjectNotesModal;

async function loadProjectNotes(projectId, silent = false) {
  if (!projectId) return;
  try {
    const res = await fetch(`/api/projects/${projectId}/notes`);
    if (!res.ok) throw new Error('Error al cargar notas');
    state.notes = await res.json();
    updateNotesCounters();
    renderNotesList();
  } catch (err) {
    console.error('Error cargando notas del proyecto:', err);
    if (!silent) showToast('Error al cargar las notas del proyecto', 'error');
  }
}

function syncNotesSearch(val) {
  const tabSearch = document.getElementById('notesSearchInput');
  const genSearch = document.getElementById('generalNotesSearchInput');
  if (tabSearch && tabSearch.value !== val) tabSearch.value = val;
  if (genSearch && genSearch.value !== val) genSearch.value = val;
  renderNotesList();
}

function setNotesSubfilter(subfilter) {
  state.notesSubfilter = subfilter;
  document.querySelectorAll('.notes-subfilter-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.notesFilter === subfilter);
  });
  renderNotesList();
}

function buildNotesListHtml(filtered, query) {
  if (filtered.length === 0) {
    const emptyMsg = query
      ? 'No hay notas que coincidan con tu búsqueda.'
      : (state.notesSubfilter === 'converted'
        ? 'Aún no has convertido ninguna nota en tarea en este proyecto.'
        : 'Aún no hay ideas guardadas aquí. Escribe una arriba o pulsa «🎙️ Dictar nota».');
    return `
      <div class="empty-state notes-empty-state">
        <div class="empty-icon">📝</div>
        <h3>Sin notas en esta vista</h3>
        <p>${escapeHtml(emptyMsg)}</p>
      </div>
    `;
  }

  return filtered.map(note => {
    const isVoice = note.source === 'voice';
    const isAudit = note.source === 'audit';
    const isOneNote = note.source === 'onenote';
    const isConverted = note.status === 'converted';
    const isArchived = note.status === 'archived';
    const isEditing = state.editingNoteId === note.id;

    const sourceBadge = isVoice
      ? '<span class="note-badge note-badge-voice">🎙️ Nota de voz</span>'
      : isAudit
      ? '<span class="note-badge note-badge-audit">🔍 Auditoría</span>'
      : isOneNote
      ? '<span class="note-badge note-badge-text">📓 OneNote</span>'
      : '<span class="note-badge note-badge-text">✍️ Texto</span>';

    let statusBadge = '<span class="note-badge note-badge-active">💡 Idea activa</span>';
    if (isConverted) {
      statusBadge = `<span class="note-badge note-badge-converted">✅ Convertida en${note.converted_task_id ? ` #${note.converted_task_id}` : ''}</span>`;
    } else if (isArchived) {
      statusBadge = '<span class="note-badge note-badge-archived">📦 Archivada</span>';
    }

    const createdLabel = note.created_at ? formatDate(note.created_at) : '';
    const updatedLabel = (note.updated_at && note.updated_at !== note.created_at)
      ? ` · editada ${formatDate(note.updated_at)}`
      : '';

    if (isEditing) {
      return `
        <article class="note-card note-card-editing" id="note-${note.id}">
          <div class="note-card-meta">
            ${sourceBadge}
            ${statusBadge}
            <span class="note-timestamp">🕒 ${escapeHtml(createdLabel)}</span>
          </div>
          <input type="text" id="edit-note-title-${note.id}" class="notes-title-input" value="${escapeHtml(note.title || '')}" placeholder="Título de la nota">
          <textarea id="edit-note-content-${note.id}" class="notes-content-input" rows="4">${escapeHtml(note.content || '')}</textarea>
          <div class="note-card-actions">
            <button type="button" class="btn btn-xs btn-primary" onclick="saveEditNote(${note.id})">💾 Guardar cambios</button>
            <button type="button" class="btn btn-xs btn-secondary" onclick="cancelEditNote()">Cancelar</button>
          </div>
        </article>
      `;
    }

    return `
      <article class="note-card ${isConverted ? 'note-converted' : ''} ${isArchived ? 'note-archived' : ''}" id="note-${note.id}">
        <div class="note-card-top">
          <div class="note-card-meta">
            ${sourceBadge}
            ${statusBadge}
            <span class="note-timestamp">🕒 ${escapeHtml(createdLabel)}${escapeHtml(updatedLabel)}</span>
          </div>
        </div>
        <h4 class="note-card-title">${escapeHtml(note.title || 'Idea')}</h4>
        <p class="note-card-content">${escapeHtml(note.content || '').replace(/\n/g, '<br>')}</p>
        <div class="note-card-actions">
          ${!isConverted
            ? `<button type="button" class="btn btn-xs btn-primary" onclick="convertNoteToTask(${note.id}, false)" title="Convertir esta nota en una tarea del proyecto con análisis IA">➡️ Pasar a tarea</button>
               <button type="button" class="btn btn-xs btn-launch" onclick="convertNoteToTask(${note.id}, true)" title="Convertir en tarea y lanzarla a la Cola Global">🚀 Pasar y lanzar</button>`
            : `<button type="button" class="btn btn-xs btn-outline" onclick="closeModal('projectNotesModal'); switchFilterTab('pending')" title="Ir a la pestaña de Pendientes">📋 Ver en Pendientes</button>`
          }
          <button type="button" class="btn btn-xs btn-secondary" onclick="startEditNote(${note.id})" title="Editar esta nota">✏️ Editar</button>
          <button type="button" class="btn btn-xs btn-secondary" onclick="toggleArchiveNote(${note.id}, '${note.status}')" title="${isArchived ? 'Restaurar a Ideas Activas' : 'Archivar en Histórico'}">
            ${isArchived ? '♻️ Restaurar' : '📦 Archivar'}
          </button>
          <button type="button" class="btn btn-xs btn-danger" onclick="deleteProjectNote(${note.id})" title="Eliminar nota">🗑️</button>
        </div>
      </article>
    `;
  }).join('');
}

function renderNotesList() {
  const generalNotesListEl = document.getElementById('generalNotesList');
  if (!notesListEl && !generalNotesListEl) return;

  const allNotes = state.notes || [];
  const query = (
    document.getElementById('notesSearchInput')?.value ||
    document.getElementById('generalNotesSearchInput')?.value ||
    ''
  ).trim().toLowerCase();

  let filtered = allNotes;
  if (state.notesSubfilter === 'active') {
    filtered = allNotes.filter(n => n.status === 'active');
  } else if (state.notesSubfilter === 'converted') {
    filtered = allNotes.filter(n => n.status === 'converted');
  }

  if (query) {
    filtered = filtered.filter(n =>
      (n.title || '').toLowerCase().includes(query) ||
      (n.content || '').toLowerCase().includes(query)
    );
  }

  const html = buildNotesListHtml(filtered, query);
  if (notesListEl) notesListEl.innerHTML = html;
  if (generalNotesListEl) generalNotesListEl.innerHTML = html;
}

async function saveQuickNote(overrideContent = null, source = null, origin = 'tab') {
  if (!state.activeProjectId) {
    showToast('Selecciona un proyecto primero', 'error');
    return;
  }
  const titleEl = document.getElementById(origin === 'general' ? 'generalNoteTitle' : 'quickNoteTitle');
  const contentEl = document.getElementById(origin === 'general' ? 'generalNoteInput' : 'quickNoteInput');
  const content = (overrideContent !== null ? overrideContent : (contentEl?.value || '')).trim();
  const title = (overrideContent !== null ? '' : (titleEl?.value || '')).trim();
  const resolvedSource = source || (contentEl?.dataset?.voiceUsed === 'true' ? 'voice' : 'text');

  if (!content) {
    showToast('Escribe una idea o dicta una nota por voz antes de guardar', 'info');
    if (contentEl) contentEl.focus();
    return;
  }

  try {
    const res = await fetch(`/api/projects/${state.activeProjectId}/notes`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, content, source: resolvedSource })
    });
    const data = await res.json();
    if (!res.ok || !data.success) {
      throw new Error(data.detail || 'No se pudo guardar la nota');
    }

    if (overrideContent === null) {
      if (titleEl) titleEl.value = '';
      if (contentEl) {
        contentEl.value = '';
        delete contentEl.dataset.voiceUsed;
      }
    }
    if (state.notesSubfilter === 'converted') {
      setNotesSubfilter('active');
    }
    await loadProjectNotes(state.activeProjectId, true);
    showToast(resolvedSource === 'voice' ? '🎙️ Nota de voz transcrita y guardada' : '💡 Idea guardada en Notas', 'success');
  } catch (err) {
    console.error('Error guardando nota:', err);
    showToast(err.message || 'Error al guardar la nota', 'error');
  }
}

function _getVoiceTargets(origin) {
  if (origin === 'general') {
    return {
      btn: document.getElementById('btnGeneralVoiceNote'),
      label: document.getElementById('btnGeneralVoiceNoteLabel'),
      statusBar: document.getElementById('generalVoiceStatusBar'),
      interimEl: document.getElementById('generalVoiceInterimText'),
      inputEl: document.getElementById('generalNoteInput'),
      idleLabel: '🎙️ Dictar nota',
    };
  }
  return {
    btn: document.getElementById('btnRecordVoiceNote'),
    label: document.getElementById('btnRecordVoiceNoteLabel'),
    statusBar: document.getElementById('voiceNoteStatusBar'),
    interimEl: document.getElementById('voiceNoteInterimText'),
    inputEl: document.getElementById('quickNoteInput'),
    idleLabel: '🎙️ Grabar nota de voz',
  };
}

function updateVoiceNoteUI(recording, interimText = '', origin = _voiceNoteOrigin) {
  const { btn, label, statusBar, interimEl, idleLabel } = _getVoiceTargets(origin);
  if (btn) btn.classList.toggle('recording', recording);
  if (label) label.textContent = recording ? '⏹️ Detener dictado' : idleLabel;
  if (statusBar) statusBar.style.display = recording ? 'flex' : 'none';
  if (interimEl) {
    interimEl.textContent = interimText || 'Habla en español (es-ES); la transcripción aparece en vivo en el campo de texto.';
  }
}

function toggleVoiceNoteRecording(origin = 'tab') {
  if (_voiceNoteIsRecording && _voiceNoteRecognition) {
    _voiceNoteIsRecording = false;
    try {
      _voiceNoteRecognition.stop();
    } catch (e) { /* noop */ }
    return;
  }

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const targets = _getVoiceTargets(origin);
  if (!SpeechRecognition) {
    showToast('Tu navegador no soporta dictado por voz (Web Speech API). Puedes escribir la nota directamente.', 'info');
    if (targets.statusBar && targets.interimEl) {
      targets.statusBar.style.display = 'flex';
      targets.interimEl.textContent = 'ℹ️ Dictado por voz no soportado en este navegador. Escribe tu nota manualmente.';
    }
    if (targets.inputEl) targets.inputEl.focus();
    return;
  }

  _voiceNoteOrigin = origin;
  _voiceNoteBaseText = (targets.inputEl?.value || '').trim();
  _voiceNoteFinalTranscript = '';
  _voiceNoteInterimTranscript = '';

  const recognition = new SpeechRecognition();
  recognition.lang = 'es-ES';
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;
  _voiceNoteRecognition = recognition;
  _voiceNoteIsRecording = true;

  updateVoiceNoteUI(true, 'Escuchando tu idea en es-ES... Pulsa de nuevo para detener.', origin);
  showToast('🎙️ Dictado por voz activo (es-ES). Habla con naturalidad.', 'info');

  recognition.onresult = (event) => {
    let interim = '';
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const chunk = event.results[i][0].transcript;
      if (event.results[i].isFinal) {
        _voiceNoteFinalTranscript += (chunk.trim() + ' ');
      } else {
        interim += chunk;
      }
    }
    _voiceNoteInterimTranscript = interim;
    const spoken = (_voiceNoteFinalTranscript + interim).trim();
    const combined = [_voiceNoteBaseText, spoken].filter(Boolean).join(' ');
    if (targets.inputEl && spoken) {
      targets.inputEl.value = combined;
      targets.inputEl.dataset.voiceUsed = 'true';
    }
    updateVoiceNoteUI(true, spoken || 'Escuchando...', origin);
  };

  recognition.onerror = (event) => {
    console.error('Error en dictado de nota de voz:', event.error);
    _voiceNoteIsRecording = false;
    updateVoiceNoteUI(false, '', origin);
    if (event.error !== 'no-speech' && event.error !== 'aborted') {
      showToast(`Error al dictar voz (${event.error}). Puedes seguir escribiendo la nota.`, 'error');
    }
  };

  recognition.onend = () => {
    _voiceNoteIsRecording = false;
    updateVoiceNoteUI(false, '', origin);
    const spoken = (_voiceNoteFinalTranscript + ' ' + _voiceNoteInterimTranscript).trim();
    if (targets.inputEl && spoken) {
      targets.inputEl.value = [_voiceNoteBaseText, spoken].filter(Boolean).join(' ');
      targets.inputEl.dataset.voiceUsed = 'true';
      targets.inputEl.focus();
      showToast('🎙️ Transcripción lista en el campo. Pulsa «💾 Guardar nota» para guardarla.', 'success');
    } else {
      showToast('No se detectó voz para transcribir.', 'info');
    }
    _voiceNoteFinalTranscript = '';
    _voiceNoteInterimTranscript = '';
    _voiceNoteRecognition = null;
  };

  try {
    recognition.start();
  } catch (err) {
    _voiceNoteIsRecording = false;
    updateVoiceNoteUI(false, '', origin);
    showToast('No se pudo iniciar el micrófono. Revisa los permisos del navegador.', 'error');
  }
}

function startEditNote(noteId) {
  state.editingNoteId = noteId;
  renderNotesList();
}

function cancelEditNote() {
  state.editingNoteId = null;
  renderNotesList();
}

async function saveEditNote(noteId) {
  const modalRoot = document.querySelector('#projectNotesModal.open');
  const titleEl = (modalRoot && modalRoot.querySelector(`#edit-note-title-${noteId}`)) || document.getElementById(`edit-note-title-${noteId}`);
  const contentEl = (modalRoot && modalRoot.querySelector(`#edit-note-content-${noteId}`)) || document.getElementById(`edit-note-content-${noteId}`);
  const title = (titleEl?.value || '').trim();
  const content = (contentEl?.value || '').trim();
  if (!content) {
    showToast('El contenido de la nota no puede quedar vacío', 'error');
    return;
  }
  try {
    const res = await fetch(`/api/notes/${noteId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, content })
    });
    const data = await res.json();
    if (!res.ok || !data.success) throw new Error(data.detail || 'Error al editar');
    state.editingNoteId = null;
    await loadProjectNotes(state.activeProjectId, true);
    showToast('Nota actualizada', 'success');
  } catch (err) {
    showToast(err.message || 'Error al actualizar la nota', 'error');
  }
}

async function toggleArchiveNote(noteId, currentStatus) {
  const targetStatus = currentStatus === 'archived' ? 'active' : 'archived';
  try {
    const res = await fetch(`/api/notes/${noteId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: targetStatus })
    });
    const data = await res.json();
    if (!res.ok || !data.success) throw new Error(data.detail || 'Error al cambiar estado');
    await loadProjectNotes(state.activeProjectId, true);
    showToast(targetStatus === 'archived' ? 'Nota archivada en el histórico' : 'Nota restaurada a Ideas Activas', 'info');
  } catch (err) {
    showToast(err.message || 'Error al actualizar la nota', 'error');
  }
}

async function deleteProjectNote(noteId) {
  if (!confirm('¿Seguro que quieres eliminar esta nota?')) return;
  try {
    const res = await fetch(`/api/notes/${noteId}`, { method: 'DELETE' });
    const data = await res.json();
    if (!res.ok || !data.success) throw new Error(data.detail || 'Error al eliminar');
    await loadProjectNotes(state.activeProjectId, true);
    showToast('Nota eliminada', 'info');
  } catch (err) {
    showToast(err.message || 'Error al eliminar la nota', 'error');
  }
}

async function convertNoteToTask(noteId, autoLaunch = false) {
  if (!state.activeProjectId) {
    showToast('Selecciona un proyecto primero', 'error');
    return;
  }
  const noteButtons = document.querySelectorAll(`#note-${noteId} button`);
  noteButtons.forEach((b) => { b.disabled = true; });
  try {
    const payload = JSON.stringify({ auto_launch: Boolean(autoLaunch) });
    let res = await fetch(`/api/projects/${encodeURIComponent(state.activeProjectId)}/notes/${noteId}/to-task`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: payload
    });
    if (res.status === 404) {
      res = await fetch(`/api/notes/${noteId}/convert-to-task`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: payload
      });
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) throw new Error(data.detail || 'Error al convertir nota');

    if (!data.note_deleted) {
      await fetch(`/api/notes/${noteId}`, { method: 'DELETE' }).catch(() => {});
    }

    await Promise.all([
      loadProjectNotes(state.activeProjectId, true),
      loadTasks(state.activeProjectId, true),
    ]);
    if (autoLaunch && typeof loadQueue === 'function') {
      await loadQueue();
    }
    showToast(
      autoLaunch
        ? `🚀 Nota convertida en Tarea #${data.task_id} y lanzada a la Cola Global`
        : `➡️ Nota convertida en Tarea #${data.task_id} (en Pendientes)`,
      'success'
    );
  } catch (err) {
    noteButtons.forEach((b) => { b.disabled = false; });
    console.error('Error convirtiendo nota a tarea:', err);
    showToast(err.message || 'Error al convertir la nota en tarea', 'error');
  }
}

window.loadProjectNotes = loadProjectNotes;
window.syncNotesSearch = syncNotesSearch;
window.setNotesSubfilter = setNotesSubfilter;
window.renderNotesList = renderNotesList;
window.saveQuickNote = saveQuickNote;
window.toggleVoiceNoteRecording = toggleVoiceNoteRecording;
window.startEditNote = startEditNote;
window.cancelEditNote = cancelEditNote;
window.saveEditNote = saveEditNote;
window.toggleArchiveNote = toggleArchiveNote;
window.deleteProjectNote = deleteProjectNote;
window.convertNoteToTask = convertNoteToTask;

function showToast(message, type = 'info') {
  const container = document.getElementById('toastContainer');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  const icon = type === 'success' ? '✅' : (type === 'error' ? '❌' : 'ℹ️');
  toast.innerHTML = `<span>${icon}</span> <span>${message}</span>`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px)';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}
