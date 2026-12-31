(() => {
  const POLL_MS = 4000;
  let pollTimer = null;
  let cachedProjects = [];
  let selectedDetailProjectId = "";
  let completedHistoryItems = [];
  let isCreatingMobileTask = false;
  let mobileModelPreviewAbort = null;
  let mobileTaskVoiceRec = null;
  let mobileTaskVoiceActive = false;
  let mobileTaskVoiceBase = "";
  let mobileTaskVoiceFinal = "";

  const PROJECT_SHORT_NAMES = {
    gestion_proyectos: "Pro. Gestión",
    videos: "Pro. Vídeos",
    comentarista: "Pro. Comentarista",
    energia_graficos: "Pro. Energía",
    certificado_humano: "Pro. Certificado Humano",
    remoto: "Pro. Remoto",
    gestion_skills: "Pro. Skills",
    reactor: "Pro. Reactor",
    automatizacion: "Pro. Automatización",
    organizador: "Pro. Organizador",
  };

  function formatShortProjectName(project) {
    if (!project) return "";
    if (PROJECT_SHORT_NAMES[project.id]) return PROJECT_SHORT_NAMES[project.id];
    const raw = String(project.name || project.id || "").trim();
    if (/^proyecto\s+/i.test(raw)) return raw.replace(/^proyecto\s+/i, "Pro. ");
    return raw.startsWith("Pro. ") ? raw : `Pro. ${raw}`;
  }

  function isNoisyRunnerLog(line) {
    const low = String(line || "").trim().toLowerCase();
    if (!low) return true;
    if (low.includes("procesando tarea #") && low.includes("en segundo plano")) return true;
    if (low.includes("warning: --mode auto is not available")) return true;
    if (low.includes("root agent idle; waiting for")) return true;
    return false;
  }

  function cleanRunnerLogs(lines) {
    return (lines || [])
      .map((l) => String(typeof l === "string" ? l : l?.message || l?.title || "").trim())
      .filter((l) => !isNoisyRunnerLog(l))
      .filter((l, idx, arr) => idx === 0 || l !== arr[idx - 1]);
  }

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  let toastTimer = null;
  function showToast(msg, type = "success") {
    const el = $("m-toast");
    if (!el) return;
    el.textContent = msg;
    el.className = `m-toast ${type}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 3200);
  }

  function setOnline(online) {
    const badge = $("m-conn-badge");
    const text = $("m-conn-text");
    if (!badge || !text) return;
    badge.classList.toggle("offline", !online);
    badge.classList.toggle("online", online);
    text.textContent = online ? "En línea" : "Sin conexión";
  }

  async function apiFetch(url, options = {}) {
    try {
      const res = await fetch(url, {
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
        ...options,
      });
      setOnline(true);
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || `Error HTTP ${res.status}`);
      }
      return data;
    } catch (err) {
      if (err instanceof TypeError) setOnline(false);
      throw err;
    }
  }

  // Tabs
  function switchTab(tabName) {
    document.querySelectorAll(".m-nav-btn").forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll(".m-tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `panel-${tabName}`);
    });
    localStorage.setItem("jarvis_mobile_tab", tabName);
    if (tabName === "projects") {
      if (!cachedProjects.length) {
        loadProjects()
          .then(() => {
            if (!selectedDetailProjectId && cachedProjects.length) {
              const defId = $("m-project-select")?.value || cachedProjects[0].id;
              if (defId) selectProjectDetail(defId, { autoScroll: false });
            }
          })
          .catch(() => {});
      } else {
        renderProjectsGrid(cachedProjects);
        if (!selectedDetailProjectId && cachedProjects.length) {
          const defId = $("m-project-select")?.value || cachedProjects[0].id;
          if (defId) selectProjectDetail(defId, { autoScroll: false });
        }
      }
    }
  }

  function switchProjectsSubview(subview) {
    const isHist = subview === "history";
    $("subtab-projects")?.classList.toggle("active", !isHist);
    $("subtab-history")?.classList.toggle("active", isHist);
    $("m-projects-view")?.classList.toggle("hidden", isHist);
    $("m-history-view")?.classList.toggle("hidden", !isHist);
    if (isHist) {
      loadCompletedHistory(false).catch(() => {});
    }
  }

  // Projects & Pending Tasks
  async function loadProjects() {
    const sel = $("m-project-select");
    const projects = await apiFetch("/api/projects");
    cachedProjects = Array.isArray(projects) ? projects : [];
    const saved = localStorage.getItem("jarvis_mobile_project");
    if (sel) {
      sel.innerHTML = cachedProjects
        .map(
          (p) =>
            `<option value="${escapeHtml(p.id)}">${escapeHtml(p.icon || "📁")} ${escapeHtml(
              formatShortProjectName(p)
            )} (${p.completed_tasks || 0}/${p.total_tasks || 0})</option>`
        )
        .join("");
      if (saved && cachedProjects.some((p) => String(p.id) === saved)) {
        sel.value = saved;
      }
      if (sel.value) {
        localStorage.setItem("jarvis_mobile_project", sel.value);
        await loadPendingTasks(sel.value);
      }
    }
    renderProjectsGrid(cachedProjects);
  }

  function renderProjectsGrid(projects) {
    const grid = $("m-projects-grid");
    if (!grid) return;
    const list = projects || cachedProjects || [];
    if (!list.length) {
      grid.innerHTML = `<div class="m-empty">No hay proyectos disponibles.</div>`;
      return;
    }
    grid.innerHTML = list
      .map((p) => {
        const pendingCount = Number(p.pending_tasks || 0) + Number(p.in_progress_tasks || 0);
        const activeCls = String(p.id) === String(selectedDetailProjectId) ? " active" : "";
        const badgeCls = pendingCount === 0 ? " zero" : "";
        return `
          <button type="button" class="m-proj-card${activeCls}" data-proj-detail-id="${escapeHtml(p.id)}">
            <div class="m-proj-card-top">
              <span class="m-proj-icon">${escapeHtml(p.icon || "📁")}</span>
              <span class="m-proj-badge${badgeCls}">${pendingCount} pend.</span>
            </div>
            <div class="m-proj-name">${escapeHtml(formatShortProjectName(p))}</div>
            <div class="m-proj-meta">${p.completed_tasks || 0}/${p.total_tasks || 0} completadas</div>
          </button>`;
      })
      .join("");
  }

  let currentStatusDoc = null;

  function renderProjectStatusBox(projectId, statusDoc, projectTasks) {
    const statusBox = $("m-proj-status-box");
    if (!statusBox) return;
    currentStatusDoc = statusDoc || null;
    if (statusDoc) {
      const scope = statusDoc.summary_scope || {};
      const diag = scope.executive_diagnosis || {};
      const metrics = statusDoc.status_metrics || {};
      const headline = scope.headline || "";
      const note = (scope.custom_note ?? currentOverview?.status_note ?? "").trim();
      const nowTxt = (diag.what_we_have_now || statusDoc.what_we_have_now || statusDoc.summary || "").replace(/\*\*/g, "");
      const nextTxt = (diag.recommended_next_step || statusDoc.next_steps || "").replace(/\*\*/g, "");
      const pct = metrics.completion_pct !== undefined ? `${metrics.completion_pct}%` : "";
      statusBox.innerHTML = `
        <div class="m-status-head">
          <h4>📋 Estado Actual ${pct ? `<span class="m-ov-count">${escapeHtml(pct)}</span>` : ""}</h4>
          <div class="m-status-btns">
            <button type="button" class="m-btn m-btn-xs m-btn-ghost" id="btn-edit-status-note">✏️ Nota</button>
            ${statusDoc.markdown ? `<button type="button" class="m-btn m-btn-xs m-btn-ghost" id="btn-open-status-md">📖 Dossier</button>` : ""}
          </div>
        </div>
        ${headline ? `<div class="m-status-headline">${escapeHtml(headline)}</div>` : ""}
        ${note ? `<div class="m-status-note">📌 <strong>Nota ejecutiva:</strong> ${escapeHtml(note)}</div>` : ""}
        <div class="m-status-note-editor hidden" id="m-status-note-editor">
          <textarea class="m-textarea m-textarea-sm" id="m-status-note-input" rows="2" placeholder="Nota o directriz ejecutiva viva del proyecto...">${escapeHtml(note)}</textarea>
          <div class="m-ov-actions" style="margin-top:6px;">
            <button type="button" class="m-btn m-btn-xs m-btn-primary" id="btn-save-status-note">💾 Guardar nota</button>
            <button type="button" class="m-btn m-btn-xs m-btn-ghost" id="btn-cancel-status-note">Cancelar</button>
          </div>
        </div>
        ${nowTxt ? `<p>${escapeHtml(nowTxt)}</p>` : ""}
        ${nextTxt ? `<h4>🎯 Siguiente paso</h4><p>${escapeHtml(nextTxt)}</p>` : ""}
      `;
    } else {
      const completed = (projectTasks || []).filter((t) => t.status === "completed").length;
      const pending = (projectTasks || []).filter((t) => t.status === "pending" || t.status === "in_progress").length;
      statusBox.innerHTML = `<h4>📋 Estado Actual</h4><p>${completed} completadas · ${pending} pendientes/en curso.</p>`;
    }
  }

  async function selectProjectDetail(projectId, opts = {}) {
    const { autoScroll = true, scrollToOverview = false } = opts || {};
    selectedDetailProjectId = projectId;
    renderProjectsGrid(cachedProjects);
    const detail = $("m-project-detail");
    const titleEl = $("m-proj-detail-title");
    const statusBox = $("m-proj-status-box");
    const tasksBox = $("m-proj-detail-tasks");
    if (!detail || !statusBox || !tasksBox) return;

    const proj = cachedProjects.find((p) => String(p.id) === String(projectId));
    if (titleEl) {
      titleEl.textContent = `${proj?.icon || "📁"} ${formatShortProjectName(proj || { id: projectId })}`;
    }
    detail.classList.remove("hidden");
    loadProjectOverview(projectId).catch(() => {});
    loadMobileProjectNotes(projectId).catch(() => {});
    statusBox.innerHTML = `<div class="m-muted">Cargando Estado Actual...</div>`;
    tasksBox.innerHTML = `<div class="m-empty">Cargando tareas...</div>`;

    // 1. Estado Actual (/api/projects/{id}/status-doc con fallback a static json + tasks)
    let statusDoc = null;
    let projectTasks = [];
    try {
      const tData = await apiFetch(`/api/projects/${encodeURIComponent(projectId)}/tasks`);
      projectTasks = Array.isArray(tData) ? tData : tData.tasks || [];
    } catch {
      projectTasks = [];
    }

    try {
      statusDoc = await apiFetch(`/api/projects/${encodeURIComponent(projectId)}/status-doc`);
    } catch {
      try {
        const sRes = await fetch(`/static/status_docs/${encodeURIComponent(projectId)}.json?t=${Date.now()}`);
        if (sRes.ok) statusDoc = await sRes.json();
      } catch {
        statusDoc = null;
      }
    }

    if (String(projectId) !== String(selectedDetailProjectId)) return;
    renderProjectStatusBox(projectId, statusDoc, projectTasks);

    // 2. Tareas pendientes / en progreso del proyecto
    const activeTasks = projectTasks.filter((t) => t.status === "pending" || t.status === "in_progress");
    if (!activeTasks.length) {
      tasksBox.innerHTML = `<div class="m-empty">Sin tareas pendientes ni en progreso en este proyecto.</div>`;
    } else {
      tasksBox.innerHTML = activeTasks
        .slice(0, 20)
        .map((t) => {
          const prop = t.proposed_model || "Gemini 4 Carbon (Medium)";
          const sel = t.selected_model || prop;
          const isProg = t.status === "in_progress";
          return `
            <div class="m-queue-card ${isProg ? "in-progress" : ""}">
              <div class="m-q-head">
                <span class="m-q-badge ${escapeHtml(t.status)}">#${t.id} · ${
                  isProg ? `En curso ${t.progress_pct || 0}%` : escapeHtml(t.priority || "media")
                }</span>
                <span class="m-q-project">${escapeHtml(sel)}</span>
              </div>
              <div class="m-q-title">${escapeHtml(t.title)}</div>
              <div class="m-model-picker-row">
                <select class="m-model-select-inline" data-model-task-id="${t.id}" aria-label="Motor tarea #${t.id}">
                  ${buildMobileModelOptions(sel, prop)}
                </select>
              </div>
              <div class="m-q-actions">
                ${
                  !isProg
                    ? `<button type="button" class="m-btn m-btn-primary" data-launch-id="${t.id}">🚀 Poner en Ejecución</button>`
                    : `<button type="button" class="m-btn m-btn-ghost" data-pause-task-id="${t.id}">⏸ Devolver a Pendientes</button>`
                }
              </div>
            </div>`;
        })
        .join("");
    }
    if (scrollToOverview) {
      $("m-proj-overview")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else if (autoScroll) {
      detail.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  // ==========================================================
  // GENERAL DEL PROYECTO (#373): infografías, OneNote, NotebookLM,
  // skills, validación, cambios y documentación, con gestión real.
  // ==========================================================
  let currentOverview = null;
  let overviewOpenSections = new Set(
    JSON.parse(localStorage.getItem("jarvis_mobile_ov_open") || '["links","infographics"]')
  );

  function safeUrl(u) {
    const s = String(u || "").trim();
    return /^(https?:\/\/|\/)/i.test(s) ? s : "";
  }

  function resolveMobileServiceUrl(rawUrl, port) {
    const s = String(rawUrl || "").trim();
    const host = window.location.hostname || "localhost";
    if (s) {
      if (window.resolveRemoteUrl && /^http:\/\/(?:localhost|127\.0\.0\.1)/i.test(s)) return window.resolveRemoteUrl(s);
      return s.replace(/^(https?:\/\/)(?:localhost|127\.0\.0\.1)(?=[:/]|$)/i, `$1${host}`);
    }
    if (port) {
      if (window.resolveRemoteUrl) return window.resolveRemoteUrl(`http://localhost:${port}`);
      return `${window.location.protocol}//${host}:${port}`;
    }
    return "";
  }

  async function buildOverviewFallback(projectId) {
    const enc = encodeURIComponent(projectId);
    const proj = cachedProjects.find((p) => String(p.id) === String(projectId)) || {};
    const [arch, protocols, statusDoc, tData, changesRes] = await Promise.all([
      apiFetch(`/api/projects/${enc}/architecture`).catch(() => null),
      apiFetch(`/api/projects/${enc}/protocols`).catch(() => []),
      apiFetch(`/api/projects/${enc}/status-doc`).catch(() => null),
      apiFetch(`/api/projects/${enc}/tasks`).catch(() => []),
      apiFetch(`/api/projects/${enc}/changes?limit=8`).catch(() => null),
    ]);
    const scope = statusDoc?.summary_scope || {};
    const steps = scope.detailed_process_steps || [];
    const used = {};
    steps.forEach((st) => {
      String(st.skills || "")
        .replace(/`/g, "")
        .split(/[,;/]/)
        .map((s) => s.trim())
        .filter(Boolean)
        .forEach((sk) => (used[sk] = used[sk] || []).push(`Paso ${st.step_num}: ${st.title}`));
    });
    const tasks = Array.isArray(tData) ? tData : tData?.tasks || [];
    const inv = scope.content_inventory || {};
    const testFiles = (inv.tests_and_validation || []).map((t) => {
      const m = String(t).match(/`([^`]+)`\s*\((\d+)/);
      return { file: m ? m[1] : String(t), cases: m ? Number(m[2]) : 0 };
    });
    const docs = [];
    if (statusDoc?.markdown) docs.push({ name: "ESTADO_ACTUAL.md", path: "docs/ESTADO_ACTUAL.md", group: "Clave", content: statusDoc.markdown });
    if (arch?.markdown) docs.push({ name: "ARQUITECTURA_PROCESO.md", path: "docs/ARQUITECTURA_PROCESO.md", group: "Clave", content: arch.markdown });
    return {
      success: true,
      fallback: true,
      project_id: projectId,
      project_name: proj.name,
      category: proj.category || scope.category,
      description: proj.description,
      status_note: scope.custom_note || "",
      links: {
        onenote_url: proj.onenote_url || statusDoc?.links?.onenote_url,
        notebooklm_url: proj.notebooklm_url || statusDoc?.links?.notebooklm_url,
        notebooklm_synced_at: proj.notebooklm_synced_at,
        git_url: proj.git_url || statusDoc?.links?.git_url,
        service_url: proj.url || statusDoc?.links?.service_url,
        port: proj.port || scope.port,
        summary_links: [],
      },
      infographics: arch?.image_url
        ? [{ name: "Arquitectura del Proceso", path: "docs/arquitectura_proceso", url: arch.image_url, updated_at: arch.updated_at, is_architecture: true }]
        : [],
      architecture: { updated_at: arch?.updated_at || "", mermaid: arch?.mermaid || "" },
      process_steps: steps,
      skills: {
        used: Object.entries(used).map(([skill, st]) => ({ skill, folder: skill, description: "", steps: st, in_catalog: true })),
        catalog: [],
      },
      validation: {
        protocols: Array.isArray(protocols) ? protocols : [],
        active_tasks: tasks
          .filter((t) => t.status === "pending" || t.status === "in_progress")
          .map((t) => ({ ...t, validation: t.validation || t.milestone_description })),
        tests: {
          files: testFiles,
          file_count: inv.counts?.test_files || testFiles.length,
          case_count: inv.counts?.test_cases || testFiles.reduce((a, b) => a + b.cases, 0),
        },
        guides: [],
        ecosystem_checks: scope.ecosystem_checks || {},
        metrics: statusDoc?.status_metrics || { total: tasks.length, completed: tasks.filter((t) => t.status === "completed").length },
      },
      recent_changes: changesRes?.changes || [],
      docs,
    };
  }

  async function loadProjectOverview(projectId, forceToast = false) {
    const body = $("m-ov-body");
    if (!body || !projectId) return;
    body.innerHTML = `<div class="m-muted">Cargando General del Proyecto...</div>`;
    let ov = null;
    try {
      ov = await apiFetch(`/api/projects/${encodeURIComponent(projectId)}/overview`);
    } catch {
      ov = await buildOverviewFallback(projectId).catch(() => null);
    }
    if (String(projectId) !== String(selectedDetailProjectId)) return;
    currentOverview = ov;
    if (!ov) {
      body.innerHTML = `<div class="m-empty">No se pudo cargar el General del proyecto.</div>`;
      return;
    }
    renderProjectOverview(ov);
    if (forceToast) showToast("🧭 General del proyecto actualizado");
  }

  function ovSection(key, title, count, inner) {
    const open = overviewOpenSections.has(key) ? " open" : "";
    const badge = count !== null && count !== undefined ? `<span class="m-ov-count">${escapeHtml(count)}</span>` : "";
    return `<details class="m-ov-section" data-ov-key="${key}"${open}><summary><span>${title}</span>${badge}</summary><div class="m-ov-inner">${inner}</div></details>`;
  }

  function renderProjectOverview(ov) {
    const body = $("m-ov-body");
    if (!body) return;
    const L = ov.links || {};
    const M = ov.validation?.metrics || {};

    // Resumen superior rápido de características generales + editor directo
    const summaryChips = [];
    if (ov.category) summaryChips.push(`🏷️ ${ov.category}`);
    if (L.port) summaryChips.push(`${L.service_online ? "🟢" : "⚪"} Puerto :${L.port}`);
    if (M.total !== undefined) summaryChips.push(`✅ ${M.completed || 0}/${M.total || 0} (${M.completion_pct ?? 0}%)`);
    if (ov.folder_name) summaryChips.push(`📂 ${ov.folder_name}`);

    const generalCardHtml = `
      <div class="m-ov-general-card">
        <div class="m-ov-skill-top">
          <strong class="m-ov-proj-fullname">${escapeHtml(ov.project_name || ov.project_id || "")}</strong>
          <div class="m-status-btns">
            ${
              L.service_id && !L.service_online
                ? `<button type="button" class="m-btn m-btn-xs m-btn-primary" data-ov-start-service="${escapeHtml(L.service_id)}">▶️ Iniciar :${escapeHtml(L.port || "")}</button>`
                : ""
            }
            ${
              !ov.fallback
                ? `<button type="button" class="m-btn m-btn-xs m-btn-ghost" id="btn-ov-edit-general">✏️ Editar General</button>`
                : ""
            }
          </div>
        </div>
        ${summaryChips.length ? `<div class="m-ov-summary-bar">${summaryChips.map((c) => `<span class="m-ov-pill">${escapeHtml(c)}</span>`).join("")}</div>` : ""}
        <p class="m-ov-general-desc">${escapeHtml(ov.description || "Sin descripción general registrada. Pulsa «Editar General» para definirla.")}</p>
        <div class="m-val-editor hidden" id="m-ov-general-editor">
          <label class="m-ov-field-label" for="m-gen-desc">Descripción general del proyecto</label>
          <textarea class="m-textarea m-textarea-sm" id="m-gen-desc" rows="2" placeholder="Objetivo y características generales del proyecto...">${escapeHtml(ov.description || "")}</textarea>
          <label class="m-ov-field-label" for="m-gen-cat">Categoría</label>
          <input type="text" class="m-input-sm" id="m-gen-cat" value="${escapeHtml(ov.category || "")}" placeholder="Ej. Plataforma IA / Automatización / Web">
          <label class="m-ov-field-label" for="m-gen-onenote">URL OneNote</label>
          <input type="url" class="m-input-sm" id="m-gen-onenote" value="${escapeHtml(L.onenote_url || "")}" placeholder="https://onedrive.live.com/...">
          <label class="m-ov-field-label" for="m-gen-notebooklm">URL NotebookLM</label>
          <input type="url" class="m-input-sm" id="m-gen-notebooklm" value="${escapeHtml(L.notebooklm_url || "")}" placeholder="https://notebooklm.google.com/notebook/...">
          <label class="m-ov-field-label" for="m-gen-url">URL Servicio / Web</label>
          <input type="url" class="m-input-sm" id="m-gen-url" value="${escapeHtml(L.service_url || "")}" placeholder="http://localhost:8000 o https://...">
          <div class="m-ov-actions" style="margin-top:8px;">
            <button type="button" class="m-btn m-btn-xs m-btn-primary" id="btn-ov-save-general">💾 Guardar General</button>
            <button type="button" class="m-btn m-btn-xs m-btn-ghost" id="btn-ov-cancel-general">Cancelar</button>
          </div>
        </div>
      </div>`;

    const linkBtn = (url, icon, label, sub) => {
      const u = safeUrl(url);
      return u
        ? `<a class="m-ov-link" href="${escapeHtml(u)}" target="_blank" rel="noopener"><span class="m-ov-link-icon">${icon}</span><span class="m-ov-link-meta"><strong>${escapeHtml(label)}</strong><small>${escapeHtml(sub || "Abrir")}</small></span></a>`
        : `<div class="m-ov-link disabled"><span class="m-ov-link-icon">${icon}</span><span class="m-ov-link-meta"><strong>${escapeHtml(label)}</strong><small>Sin enlazar</small></span></div>`;
    };
    const nbSync = L.notebooklm_synced_at
      ? `Sync ${String(L.notebooklm_synced_at).replace("T", " ").slice(0, 16)}`
      : "Cuaderno vivo";
    const resolvedServiceUrl = resolveMobileServiceUrl(L.service_url, L.port);
    const serviceSub = L.port
      ? `${L.service_online ? "🟢 Activo" : "⚪ Local"} · :${L.port}`
      : L.service_url
      ? "Producción / Web"
      : "";
    const summaryLinks = L.summary_links || [];

    const linksHtml = `
      <div class="m-ov-links">
        ${linkBtn(L.onenote_url, "📓", "OneNote", "Bitácora y Resumen")}
        ${linkBtn(L.notebooklm_url, "📘", "NotebookLM", nbSync)}
        ${linkBtn(L.git_url, "🐙", "GitHub", "Repositorio oficial")}
        ${linkBtn(resolvedServiceUrl, "🌐", "Servicio", serviceSub)}
      </div>
      ${
        summaryLinks.length
          ? `<div class="m-ov-sub">🔗 Entregables y enlaces del Resumen (${summaryLinks.length})</div>
             <div class="m-ov-extra-links">${summaryLinks
               .map(
                 (item) =>
                   `<a class="m-link-chip" href="${escapeHtml(safeUrl(resolveMobileServiceUrl(item.url)))}" target="_blank" rel="noopener">↗️ ${escapeHtml(item.name)}</a>`
               )
               .join("")}</div>`
          : ""
      }
      <div class="m-ov-actions">
        <button type="button" class="m-btn m-btn-sm m-btn-ghost" data-ov-action="sync-onenote">🔄 Sync OneNote</button>
        <button type="button" class="m-btn m-btn-sm m-btn-ghost" data-ov-action="sync-notebooklm">📘 Sync NotebookLM</button>
        <button type="button" class="m-btn m-btn-sm m-btn-ghost" data-ov-action="refresh-status">📋 Regenerar Estado</button>
      </div>`;

    const infos = ov.infographics || [];
    const arch = ov.architecture || {};
    const infoHtml = `
      ${
        infos.length
          ? `<div class="m-ov-gallery">${infos
              .map(
                (i) => `<button type="button" class="m-ov-thumb" data-ov-image="${escapeHtml(safeUrl(i.url))}" data-ov-title="${escapeHtml(i.name)}">
                  <div class="m-ov-thumb-img-wrap">
                    <img src="${escapeHtml(safeUrl(i.url))}" alt="${escapeHtml(i.name)}" loading="lazy">
                  </div>
                  <span class="m-ov-thumb-caption"><strong>${escapeHtml(i.name)}</strong>${i.updated_at ? `<small>${escapeHtml(i.updated_at)}</small>` : ""}</span>
                </button>`
              )
              .join("")}</div>`
          : `<div class="m-muted">Aún no hay infografías generadas en /docs.</div>`
      }
      <div class="m-ov-actions">
        ${arch.mermaid ? `<button type="button" class="m-btn m-btn-sm m-btn-ghost" data-ov-mermaid="1">🧩 Diagrama Mermaid</button>` : ""}
        ${arch.doc_url ? `<button type="button" class="m-btn m-btn-sm m-btn-ghost" data-ov-raw-doc="${escapeHtml(safeUrl(arch.doc_url))}" data-ov-title="ARQUITECTURA_PROCESO.md">📄 Doc Arquitectura</button>` : ""}
        <button type="button" class="m-btn m-btn-sm m-btn-ghost" data-ov-action="review-architecture">🗺️ Revisar arquitectura</button>
        <button type="button" class="m-btn m-btn-sm m-btn-ghost" data-ov-action="generate-infographic">🎨 Generar infografía</button>
      </div>`;

    const used = ov.skills?.used || [];
    const catalog = ov.skills?.catalog || [];
    const steps = ov.process_steps || [];
    const skillsHtml = `
      <div class="m-ov-head-inline">
        <span class="m-ov-sub" style="margin:0;">Skills aplicadas en este proyecto</span>
        <button type="button" class="m-btn m-btn-xs m-btn-ghost" data-ov-skill="00_INDICE_SKILLS_Y_PATRONES.txt">📋 Índice global</button>
      </div>
      ${
        used.length
          ? `<div class="m-ov-skill-list">${used
              .map(
                (s) => `<div class="m-ov-skill">
                  <div class="m-ov-skill-top">
                    <button type="button" class="m-chip" data-ov-skill="${escapeHtml(s.folder || s.skill)}">🧠 ${escapeHtml(s.skill)}</button>
                    <small>${escapeHtml(s.steps.length)} paso(s)</small>
                  </div>
                  ${s.description ? `<p class="m-ov-skill-desc">${escapeHtml(s.description)}</p>` : ""}
                  <small class="m-ov-skill-steps">${escapeHtml(s.steps.join(" · "))}</small>
                </div>`
              )
              .join("")}</div>`
          : `<div class="m-muted">PROCESO_PROYECTO.md aún no declara skills por paso.</div>`
      }
      ${
        steps.length
          ? `<details class="m-ov-nested"><summary>🗺️ Flujo paso a paso del proyecto (${steps.length})</summary><div class="m-ov-nested-body">${steps
              .map(
                (st) => `<div class="m-ov-step"><strong>Paso ${escapeHtml(st.step_num)}: ${escapeHtml(st.title)}</strong>
                  ${st.description ? `<p>${escapeHtml(st.description)}</p>` : ""}
                  ${st.files ? `<small>📂 ${escapeHtml(st.files)}</small>` : ""}
                  ${st.skills ? `<small>🧠 ${escapeHtml(st.skills)}</small>` : ""}</div>`
              )
              .join("")}</div></details>`
          : ""
      }
      ${
        catalog.length
          ? `<details class="m-ov-nested"><summary>📚 Catálogo global 01_Skills (${catalog.length})</summary><div class="m-ov-nested-body">${catalog
              .map(
                (s) => `<div class="m-ov-step"><button type="button" class="m-chip" data-ov-skill="${escapeHtml(s.folder)}">📘 ${escapeHtml(s.folder)}</button>
                  ${s.description ? `<p>${escapeHtml(s.description)}</p>` : ""}
                  ${
                    s.sub_skills?.length
                      ? `<div class="m-ov-extra-links">${s.sub_skills
                          .map(
                            (sub) =>
                              `<button type="button" class="m-chip m-chip-sub" data-ov-skill="${escapeHtml(s.folder)}" data-ov-subskill="${escapeHtml(sub)}">↳ ${escapeHtml(sub)}</button>`
                          )
                          .join("")}</div>`
                      : ""
                  }</div>`
              )
              .join("")}</div></details>`
          : ""
      }`;

    const V = ov.validation || {};
    const checks = Object.entries(V.ecosystem_checks || {});
    const protos = V.protocols || [];
    const act = V.active_tasks || [];
    const tests = V.tests || {};
    const guides = V.guides || [];
    const validationHtml = `
      ${
        checks.length
          ? `<div class="m-ov-sub" style="margin-top:0;">Estado de alineación del ecosistema</div>
             <div class="m-ov-checks">${checks
               .map(([k, ok]) => `<span class="m-ov-check ${ok ? "ok" : "ko"}">${ok ? "✅" : "⚠️"} ${escapeHtml(k)}</span>`)
               .join("")}</div>`
          : ""
      }
      <div class="m-ov-actions">
        <button type="button" class="m-btn m-btn-sm m-btn-ghost" data-ov-action="validation-report">🧾 Actualizar y ver Informe Validación</button>
      </div>
      ${
        guides.length
          ? `<div class="m-ov-extra-links" style="margin-top:8px;">${guides
              .map(
                (g) =>
                  `<button type="button" class="m-chip" data-ov-raw-doc="${escapeHtml(safeUrl(g.url))}" data-ov-title="${escapeHtml(g.name)}">📄 ${escapeHtml(g.name)}</button>`
              )
              .join("")}</div>`
          : ""
      }
      <div class="m-ov-sub">Protocolo obligatorio de cierre${ov.fallback ? " (solo lectura)" : " (activar / desactivar)"}</div>
      ${
        protos.length
          ? `<div class="m-ov-proto-list">${protos
              .map(
                (p) => `<label class="m-ov-proto">
                  <input type="checkbox" data-ov-proto-id="${escapeHtml(p.id)}" ${Number(p.is_enabled) ? "checked" : ""} ${ov.fallback ? "disabled" : ""}>
                  <span><strong>${escapeHtml(p.title)}</strong>${p.description ? `<small>${escapeHtml(p.description)}</small>` : ""}</span>
                </label>`
              )
              .join("")}</div>`
          : `<div class="m-muted">Sin pasos de protocolo definidos.</div>`
      }
      <div class="m-ov-sub">✅ Cómo se van a validar las tareas activas (${act.length})</div>
      ${
        act.length
          ? act
              .slice(0, 15)
              .map(
                (t) => `<div class="m-ov-step" data-val-task-card="${escapeHtml(t.id)}">
                  <div class="m-ov-skill-top">
                    <strong>#${escapeHtml(t.id)} ${escapeHtml(t.title)}</strong>
                    <div style="display:flex;gap:4px;align-items:center;">
                      ${
                        t.status !== "in_progress"
                          ? `<button type="button" class="m-btn m-btn-xs m-btn-primary" data-launch-id="${escapeHtml(t.id)}">🚀 Ejecutar</button>`
                          : ""
                      }
                      <button type="button" class="m-btn m-btn-xs m-btn-ghost" data-ov-edit-val="${escapeHtml(t.id)}">✏️ Editar</button>
                    </div>
                  </div>
                  <small>${t.status === "in_progress" ? `⏳ En curso ${escapeHtml(t.progress_pct || 0)}%` : "⬜ Pendiente"} · 🧪 <span data-val-text="${escapeHtml(t.id)}">${escapeHtml(t.validation || "Validación técnica estándar")}</span></small>
                  <div class="m-val-editor hidden" id="m-val-editor-${escapeHtml(t.id)}">
                    <textarea class="m-textarea m-textarea-sm" rows="2" id="m-val-input-${escapeHtml(t.id)}" placeholder="Define cómo se va a validar esta tarea...">${escapeHtml(t.validation || "")}</textarea>
                    <div class="m-ov-actions" style="margin-top:6px;">
                      <button type="button" class="m-btn m-btn-xs m-btn-primary" data-ov-save-val="${escapeHtml(t.id)}">💾 Guardar validación</button>
                      <button type="button" class="m-btn m-btn-xs m-btn-ghost" data-ov-cancel-val="${escapeHtml(t.id)}">Cancelar</button>
                    </div>
                  </div>
                </div>`
              )
              .join("")
          : `<div class="m-muted">Sin tareas activas pendientes de validar (todas completadas).</div>`
      }
      <div class="m-ov-sub">🧪 Suite automatizada: ${escapeHtml(tests.file_count || 0)} ficheros · ${escapeHtml(tests.case_count || 0)} pruebas</div>
      ${
        (tests.files || []).length
          ? `<details class="m-ov-nested"><summary>Ver suites de pruebas (${tests.files.length})</summary><ul class="m-ov-ul">${tests.files
              .map((t) => `<li><code>${escapeHtml(t.file)}</code> (${escapeHtml(t.cases)} tests)</li>`)
              .join("")}</ul></details>`
          : ""
      }
      <div class="m-ov-audit-box" id="m-val-audit-section" style="margin-top:12px;padding:10px;border-radius:10px;background:rgba(15,23,42,0.55);border:1px solid rgba(139,92,246,0.4);">
        <div class="m-ov-sub" style="margin-top:0;">🔍 Auditoría de Mejora del Proyecto</div>
        <p style="font-size:12px;opacity:0.85;margin:4px 0 8px;">Proceso paso a paso para detectar mejoras, guardarlas como Notas y sincronizar OneNote:</p>
        <ol style="font-size:11.5px;margin:0 0 10px 16px;padding:0;line-height:1.45;opacity:0.9;">
          <li>Revisión de código/arquitectura y deuda técnica.</li>
          <li>Revisión de UX/flujos y enlaces.</li>
          <li>Revisión de tests/calidad y seguridad.</li>
          <li>Generación de 3–6 propuestas concretas.</li>
          <li>Guardado automático como Notas + sync <code>03. Notas y Mejoras Propuestas</code> en OneNote.</li>
          <li>Conversión 1-clic de cualquier nota a Tarea.</li>
        </ol>
        <div class="m-ov-actions">
          <button type="button" class="m-btn m-btn-sm m-btn-ai" id="btn-m-val-audit" data-ov-action="launch-audit">🔍 Lanzar Auditoría de Mejora</button>
        </div>
        <div id="m-val-audit-status" class="m-muted hidden" style="margin-top:8px;font-size:12px;"></div>
        <div id="m-val-audit-results" style="margin-top:8px;"></div>
      </div>`;

    const changes = ov.recent_changes || [];
    const changesHtml = changes.length
      ? `<div class="m-ov-changes">${changes
          .map(
            (ch) => `<div class="m-ov-step">
              <div class="m-ov-skill-top">
                <strong>#${escapeHtml(ch.id)} ${escapeHtml(ch.title)}</strong>
                ${
                  ch.user_confirmed
                    ? `<span class="m-ov-check ok">✅ Confirmado</span>`
                    : `<button type="button" class="m-btn m-btn-xs m-btn-primary" data-ov-confirm-change="${escapeHtml(ch.id)}">✅ Confirmar</button>`
                }
              </div>
              ${ch.solution_summary ? `<p>${escapeHtml(ch.solution_summary)}</p>` : ""}
              ${ch.expected_behavior ? `<small>👀 <strong>Qué comprobar:</strong> ${escapeHtml(ch.expected_behavior)}</small>` : ""}
              <div class="m-ov-extra-links" style="margin-top:6px;">
                ${
                  ch.commit_url
                    ? `<a class="m-link-chip" href="${escapeHtml(safeUrl(ch.commit_url))}" target="_blank" rel="noopener">🐙 Commit ${escapeHtml(ch.commit_short || "")}</a>`
                    : ""
                }
                ${
                  ch.commit_short || ch.commit_url
                    ? `<button type="button" class="m-chip m-chip-sub" data-ov-diff-task="${escapeHtml(ch.id)}" data-ov-diff-title="#${escapeHtml(ch.id)} ${escapeHtml(ch.title)}">🔍 Ver Diff</button>`
                    : ""
                }
                ${ch.completed_at ? `<small style="align-self:center;">🕒 ${escapeHtml(String(ch.completed_at).replace("T", " ").slice(0, 16))}</small>` : ""}
              </div>
            </div>`
          )
          .join("")}</div>`
      : `<div class="m-muted">Sin cambios recientes registrados.</div>`;

    const docs = ov.docs || [];
    const docsHtml = docs.length
      ? `<div class="m-ov-docs">${docs
          .map(
            (d, idx) => `<button type="button" class="m-ov-doc" data-ov-doc-idx="${idx}">
              <span>📄 ${escapeHtml(d.name)}</span><small>${escapeHtml(d.group || "")}${d.updated_at ? ` · ${escapeHtml(d.updated_at)}` : ""}</small>
            </button>`
          )
          .join("")}</div>`
      : `<div class="m-muted">Sin documentación disponible.</div>`;

    body.innerHTML = `
      ${generalCardHtml}
      ${ov.fallback ? `<div class="m-muted">ℹ️ Modo compatibilidad activo.</div>` : ""}
      ${ovSection("links", "🔗 OneNote, NotebookLM y Accesos", 4 + summaryLinks.length, linksHtml)}
      ${ovSection("infographics", "🗺️ Infografías y Arquitectura", infos.length, infoHtml)}
      ${ovSection("skills", "🧠 Skills y Mapa de Proceso", used.length, skillsHtml)}
      ${ovSection("validation", "🧪 Cómo se Valida y Protocolo", protos.length, validationHtml)}
      ${ovSection("changes", "📈 Últimos Cambios", changes.length, changesHtml)}
      ${ovSection("docs", "📚 Documentación (/docs)", docs.length, docsHtml)}
      <div class="m-ov-foot">${ov.generated_at ? `Actualizado ${escapeHtml(ov.generated_at)}` : ""}</div>`;
  }

  function renderMiniMarkdown(text) {
    const lines = String(text || "").split(/\r?\n/);
    let inCode = false;
    const out = [];
    for (const raw of lines) {
      if (/^```/.test(raw.trim())) {
        out.push(inCode ? "</pre>" : '<pre class="m-viewer-pre">');
        inCode = !inCode;
        continue;
      }
      if (inCode) {
        out.push(escapeHtml(raw));
        continue;
      }
      let l = escapeHtml(raw)
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
      const h = l.match(/^(#{1,4})\s+(.*)$/);
      if (h) out.push(`<h${h[1].length + 1}>${h[2]}</h${h[1].length + 1}>`);
      else if (/^\s*[-*]\s+/.test(l)) out.push(`<div class="m-md-li">• ${l.replace(/^\s*[-*]\s+/, "")}</div>`);
      else if (l.trim()) out.push(`<p>${l}</p>`);
    }
    if (inCode) out.push("</pre>");
    return out.join("\n");
  }

  function openViewer(title, html, openUrl = "") {
    $("m-viewer-title").textContent = title;
    $("m-viewer-body").innerHTML = html;
    const a = $("m-viewer-open");
    if (a) {
      a.classList.toggle("hidden", !openUrl);
      if (openUrl) a.href = openUrl;
    }
    $("m-viewer").classList.remove("hidden");
    document.body.classList.add("m-no-scroll");
  }

  function closeViewer() {
    $("m-viewer")?.classList.add("hidden");
    document.body.classList.remove("m-no-scroll");
  }

  async function openRawDocUrl(title, url) {
    const u = safeUrl(url);
    if (!u) return;
    openViewer(title, `<div class="m-muted">Cargando ${escapeHtml(title)}...</div>`, u);
    try {
      const res = await fetch(u);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const txt = await res.text();
      $("m-viewer-body").innerHTML =
        title.toLowerCase().endsWith(".json") || title.toLowerCase().endsWith(".txt")
          ? `<pre class="m-viewer-pre">${escapeHtml(txt)}</pre>`
          : renderMiniMarkdown(txt);
    } catch (err) {
      $("m-viewer-body").innerHTML = `<div class="m-empty">❌ No se pudo abrir: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function openOverviewDoc(idx) {
    const d = (currentOverview?.docs || [])[idx];
    if (!d) return;
    if (d.content) {
      openViewer(d.name, renderMiniMarkdown(d.content));
      return;
    }
    return openRawDocUrl(d.name, d.url);
  }

  async function openSkillDoc(skill, subSkill = "") {
    const catalog = currentOverview?.skills?.catalog || [];
    const match = catalog.find(
      (s) => s.folder.toLowerCase() === skill.toLowerCase() || s.name.toLowerCase() === skill.toLowerCase()
    );
    const folder = match ? match.folder : skill;
    const label = subSkill ? `${folder} / ${subSkill}` : folder;
    openViewer(`🧠 ${label}`, `<div class="m-muted">Cargando skill...</div>`);
    try {
      const qs = subSkill ? `?sub=${encodeURIComponent(subSkill)}` : "";
      const data = await apiFetch(`/api/skills/${encodeURIComponent(folder)}/doc${qs}`);
      $("m-viewer-body").innerHTML = folder.toLowerCase().endsWith(".txt")
        ? `<pre class="m-viewer-pre">${escapeHtml(data.content)}</pre>`
        : renderMiniMarkdown(data.content);
    } catch (err) {
      const steps = (currentOverview?.skills?.used || []).find((s) => s.skill === skill || s.folder === skill)?.steps || [];
      $("m-viewer-body").innerHTML = `<p>No se pudo leer SKILL.md (${escapeHtml(err.message)}).</p>${
        steps.length ? `<h3>Pasos que la usan</h3>${steps.map((s) => `<div class="m-md-li">• ${escapeHtml(s)}</div>`).join("")}` : ""
      }`;
    }
  }

  async function openTaskDiffViewer(taskId, title) {
    const pid = selectedDetailProjectId;
    if (!pid || !taskId) return;
    openViewer(`🔍 Diff · ${title}`, `<div class="m-muted">Cargando diff de Git...</div>`);
    try {
      const data = await apiFetch(`/api/projects/${encodeURIComponent(pid)}/changes/${encodeURIComponent(taskId)}/diff`);
      const files = data.files || [];
      const filesSummary = files.length
        ? `<div class="m-ov-sub" style="margin-top:0;">Archivos modificados (${files.length})</div><ul class="m-ov-ul" style="margin-bottom:10px;">${files
            .slice(0, 25)
            .map((f) => `<li><code>${escapeHtml(f.path || f)}</code>${f.insertions !== undefined ? ` (+${f.insertions}/-${f.deletions})` : ""}</li>`)
            .join("")}</ul>`
        : "";
      const diffTxt = data.diff || data.patch || "Sin diff textual disponible para este commit.";
      $("m-viewer-body").innerHTML = `${filesSummary}<pre class="m-viewer-pre">${escapeHtml(diffTxt)}</pre>`;
    } catch (err) {
      $("m-viewer-body").innerHTML = `<div class="m-empty">❌ No se pudo cargar el diff: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function runOverviewAction(action, btn) {
    const pid = selectedDetailProjectId;
    if (!pid) return;
    if (action === "launch-audit") {
      return auditMobileProjectFromValidation(btn);
    }
    const enc = encodeURIComponent(pid);
    const map = {
      "sync-onenote": [`/api/projects/${enc}/sync-onenote`, "POST", "📓 OneNote sincronizado"],
      "sync-notebooklm": [`/api/projects/${enc}/sync-notebooklm`, "POST", "📘 NotebookLM sincronizado"],
      "review-architecture": [`/api/projects/${enc}/sync-notebooklm?architecture_only=true`, "POST", "🗺️ Arquitectura revisada"],
      "generate-infographic": [`/api/projects/${enc}/sync-notebooklm?generate_infographic=true`, "POST", "🎨 Infografía generada"],
      "refresh-status": [`/api/projects/${enc}/status-doc?refresh=true`, "GET", "📋 Estado Actual regenerado"],
      "validation-report": [`/api/projects/${enc}/validation-report`, "POST", "🧾 Informe de validación actualizado"],
    };
    const cfg = map[action];
    if (!cfg) return;
    const original = btn ? btn.textContent : "";
    if (btn) {
      btn.disabled = true;
      btn.textContent = "⏳ Procesando...";
    }
    try {
      const res = await apiFetch(cfg[0], cfg[1] === "POST" ? { method: "POST", body: "{}" } : {});
      if (res && res.success === false) throw new Error(res.error || res.message || res.detail || "Operación no completada");
      showToast(res?.message ? `${cfg[2]}: ${String(res.message).slice(0, 90)}` : cfg[2]);
      if (action === "validation-report" && res?.content) {
        openViewer("🧾 ESTADO_VALIDACION.txt", `<pre class="m-viewer-pre">${escapeHtml(res.content)}</pre>`, safeUrl(res.report_url));
      }
      if (action === "refresh-status" && res?.markdown) {
        renderProjectStatusBox(pid, res, []);
      }
      await loadProjectOverview(pid);
    } catch (err) {
      showToast(`❌ ${err.message}`, "error");
    } finally {
      if (btn && document.body.contains(btn)) {
        btn.disabled = false;
        btn.textContent = original;
      }
    }
  }

  function wireOverviewEvents() {
    $("btn-goto-proj-overview")?.addEventListener("click", () => {
      const pid = $("m-project-select")?.value || cachedProjects[0]?.id;
      switchTab("projects");
      switchProjectsSubview("projects");
      if (pid) selectProjectDetail(pid, { scrollToOverview: true });
    });
    $("btn-refresh-overview")?.addEventListener("click", () => loadProjectOverview(selectedDetailProjectId, true));
    $("btn-audit-project")?.addEventListener("click", () => auditMobileProject());
    $("btn-viewer-close")?.addEventListener("click", closeViewer);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeViewer();
    });

    // Eventos del cuadro Estado Actual (nota ejecutiva editable + visor de dossier completo)
    $("m-proj-status-box")?.addEventListener("click", async (e) => {
      if (e.target.closest("#btn-open-status-md") && currentStatusDoc?.markdown) {
        openViewer(`📋 Estado Actual · ${currentStatusDoc.project_name || ""}`, renderMiniMarkdown(currentStatusDoc.markdown));
        return;
      }
      if (e.target.closest("#btn-edit-status-note")) {
        $("m-status-note-editor")?.classList.toggle("hidden");
        $("m-status-note-input")?.focus();
        return;
      }
      if (e.target.closest("#btn-cancel-status-note")) {
        $("m-status-note-editor")?.classList.add("hidden");
        return;
      }
      const saveBtn = e.target.closest("#btn-save-status-note");
      if (saveBtn && selectedDetailProjectId) {
        const noteVal = $("m-status-note-input")?.value || "";
        saveBtn.disabled = true;
        try {
          const res = await apiFetch(`/api/projects/${encodeURIComponent(selectedDetailProjectId)}/status-note`, {
            method: "POST",
            body: JSON.stringify({ note: noteVal }),
          });
          showToast("💾 Nota ejecutiva guardada");
          renderProjectStatusBox(selectedDetailProjectId, res, []);
        } catch (err) {
          showToast(`❌ ${err.message}`, "error");
        } finally {
          saveBtn.disabled = false;
        }
      }
    });

    const body = $("m-ov-body");
    if (!body) return;
    body.addEventListener(
      "toggle",
      (e) => {
        const det = e.target;
        if (!det.matches || !det.matches(".m-ov-section")) return;
        if (det.open) overviewOpenSections.add(det.dataset.ovKey);
        else overviewOpenSections.delete(det.dataset.ovKey);
        localStorage.setItem("jarvis_mobile_ov_open", JSON.stringify([...overviewOpenSections]));
      },
      true
    );
    body.addEventListener("click", async (e) => {
      const act = e.target.closest("[data-ov-action]");
      if (act) return runOverviewAction(act.dataset.ovAction, act);

      if (e.target.closest("[data-m-val-goto-notes]")) {
        $("m-proj-notes-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
        return;
      }

      const img = e.target.closest("[data-ov-image]");
      if (img) {
        const u = img.dataset.ovImage;
        return openViewer(
          img.dataset.ovTitle || "Infografía",
          `<div class="m-viewer-img-box"><img class="m-viewer-img" src="${escapeHtml(u)}" alt="${escapeHtml(img.dataset.ovTitle || "")}"></div>`,
          u
        );
      }
      if (e.target.closest("[data-ov-mermaid]")) {
        return openViewer("🧩 Diagrama Mermaid", `<pre class="m-viewer-pre">${escapeHtml(currentOverview?.architecture?.mermaid || "")}</pre>`);
      }
      const rawDoc = e.target.closest("[data-ov-raw-doc]");
      if (rawDoc) {
        return openRawDocUrl(rawDoc.dataset.ovTitle || "Documento", rawDoc.dataset.ovRawDoc);
      }
      const doc = e.target.closest("[data-ov-doc-idx]");
      if (doc) return openOverviewDoc(Number(doc.dataset.ovDocIdx));

      const sk = e.target.closest("[data-ov-skill]");
      if (sk) return openSkillDoc(sk.dataset.ovSkill, sk.dataset.ovSubskill || "");

      const diffBtn = e.target.closest("[data-ov-diff-task]");
      if (diffBtn) return openTaskDiffViewer(diffBtn.dataset.ovDiffTask, diffBtn.dataset.ovDiffTitle || "Cambio");

      if (e.target.closest("#btn-ov-edit-general")) {
        $("m-ov-general-editor")?.classList.toggle("hidden");
        $("m-gen-desc")?.focus();
        return;
      }
      if (e.target.closest("#btn-ov-cancel-general")) {
        $("m-ov-general-editor")?.classList.add("hidden");
        return;
      }
      const saveGenBtn = e.target.closest("#btn-ov-save-general");
      if (saveGenBtn && selectedDetailProjectId) {
        saveGenBtn.disabled = true;
        try {
          await apiFetch(`/api/projects/${encodeURIComponent(selectedDetailProjectId)}/general`, {
            method: "PATCH",
            body: JSON.stringify({
              description: $("m-gen-desc")?.value ?? "",
              category: $("m-gen-cat")?.value ?? "",
              onenote_url: $("m-gen-onenote")?.value ?? "",
              notebooklm_url: $("m-gen-notebooklm")?.value ?? "",
              service_url: $("m-gen-url")?.value ?? "",
            }),
          });
          showToast("💾 Características generales guardadas");
          await Promise.all([loadProjects(), loadProjectOverview(selectedDetailProjectId)]);
        } catch (err) {
          showToast(`❌ ${err.message}`, "error");
        } finally {
          if (document.body.contains(saveGenBtn)) saveGenBtn.disabled = false;
        }
        return;
      }

      const startSvcBtn = e.target.closest("[data-ov-start-service]");
      if (startSvcBtn && selectedDetailProjectId) {
        const svcId = startSvcBtn.dataset.ovStartService;
        startSvcBtn.disabled = true;
        startSvcBtn.textContent = "⏳ Arrancando...";
        try {
          const res = await apiFetch(`/api/services/${encodeURIComponent(svcId)}/start`, { method: "POST", body: "{}" });
          showToast(res?.message || `▶️ Servicio ${svcId} iniciado`);
          await loadProjectOverview(selectedDetailProjectId);
        } catch (err) {
          startSvcBtn.disabled = false;
          startSvcBtn.textContent = "▶️ Iniciar";
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      const editVal = e.target.closest("[data-ov-edit-val]");
      if (editVal) {
        const tid = editVal.dataset.ovEditVal;
        $(`m-val-editor-${tid}`)?.classList.toggle("hidden");
        $(`m-val-input-${tid}`)?.focus();
        return;
      }
      const cancelVal = e.target.closest("[data-ov-cancel-val]");
      if (cancelVal) {
        $(`m-val-editor-${cancelVal.dataset.ovCancelVal}`)?.classList.add("hidden");
        return;
      }
      const saveVal = e.target.closest("[data-ov-save-val]");
      if (saveVal) {
        const tid = saveVal.dataset.ovSaveVal;
        const valInput = $(`m-val-input-${tid}`);
        if (!valInput) return;
        const newVal = valInput.value.trim();
        saveVal.disabled = true;
        try {
          await apiFetch(`/api/tasks/${encodeURIComponent(tid)}`, {
            method: "PUT",
            body: JSON.stringify({ validation: newVal }),
          });
          const spanEl = body.querySelector(`[data-val-text="${CSS.escape(String(tid))}"]`);
          if (spanEl) spanEl.textContent = newVal || "Validación técnica estándar";
          $(`m-val-editor-${tid}`)?.classList.add("hidden");
          showToast(`✅ Validación de #${tid} actualizada`);
        } catch (err) {
          showToast(`❌ ${err.message}`, "error");
        } finally {
          saveVal.disabled = false;
        }
        return;
      }

      const confBtn = e.target.closest("[data-ov-confirm-change]");
      if (confBtn && selectedDetailProjectId) {
        const tid = confBtn.dataset.ovConfirmChange;
        confBtn.disabled = true;
        try {
          await apiFetch(`/api/projects/${encodeURIComponent(selectedDetailProjectId)}/changes/${encodeURIComponent(tid)}/confirm`, {
            method: "POST",
            body: JSON.stringify({ confirmed: true }),
          });
          showToast(`✅ Cambio #${tid} confirmado`);
          await loadProjectOverview(selectedDetailProjectId);
        } catch (err) {
          confBtn.disabled = false;
          showToast(`❌ ${err.message}`, "error");
        }
      }
    });
    body.addEventListener("change", async (e) => {
      const cb = e.target.closest("[data-ov-proto-id]");
      if (!cb) return;
      e.stopPropagation();
      try {
        await apiFetch(`/api/projects/${encodeURIComponent(selectedDetailProjectId)}/protocols/${cb.dataset.ovProtoId}`, {
          method: "PATCH",
          body: JSON.stringify({ is_enabled: cb.checked }),
        });
        showToast(cb.checked ? "✅ Paso de protocolo activado" : "⏸ Paso de protocolo desactivado");
      } catch (err) {
        cb.checked = !cb.checked;
        showToast(`❌ ${err.message}`, "error");
      }
    });
  }

  function extractClickableLinks(task) {
    const urls = new Set();
    const sources = [task.github_url, task.onenote_url, task.docs_url, task.final_summary];
    (task.comments || []).forEach((c) => sources.push(c.content || c.comment || ""));
    sources.forEach((src) => {
      if (!src) return;
      const matches = String(src).match(/https?:\/\/[^\s)>"'\]<]+/g) || [];
      matches.forEach((u) => urls.add(u.replace(/[.,;]+$/, "")));
    });
    return Array.from(urls).slice(0, 6);
  }

  function renderCompletedHistory() {
    const listEl = $("m-completed-history-list");
    const filterEl = $("m-completed-project-filter");
    if (!listEl) return;
    const selectedProj = filterEl ? filterEl.value : "all";
    const filtered =
      selectedProj === "all"
        ? completedHistoryItems
        : completedHistoryItems.filter((t) => String(t.project_id) === String(selectedProj));

    if (!filtered.length) {
      listEl.innerHTML = `<div class="m-empty">No hay tareas completadas para mostrar.</div>`;
      return;
    }

    listEl.innerHTML = filtered
      .slice(0, 50)
      .map((t) => {
        const projLabel = formatShortProjectName({ id: t.project_id, name: t.project_name || t.project_id });
        const dateStr = (t.completed_at || t.created_at || "").slice(0, 16).replace("T", " ");
        const propText = (t.proposal || t.description || "").trim();
        const lastComment =
          t.comments && t.comments.length
            ? t.comments[t.comments.length - 1].content || t.comments[t.comments.length - 1].comment || ""
            : "";
        const finalText = (t.final_summary || lastComment || "Completada sin resumen adicional.").trim();
        const links = extractClickableLinks(t);

        return `
          <article class="m-history-card">
            <div class="m-q-head">
              <span class="m-q-badge">#${t.id} · ${escapeHtml(projLabel)}</span>
              <span class="m-q-project">${escapeHtml(dateStr)}</span>
            </div>
            <div class="m-q-title">${escapeHtml(t.title)}</div>
            ${
              propText
                ? `<div class="m-history-section"><span class="m-history-section-label">Propuesta inicial</span>${escapeHtml(
                    propText.slice(0, 260)
                  )}${propText.length > 260 ? "…" : ""}</div>`
                : ""
            }
            <div class="m-history-section"><span class="m-history-section-label">Resumen implementado</span>${escapeHtml(
              finalText.slice(0, 340)
            )}${finalText.length > 340 ? "…" : ""}</div>
            <div class="m-history-links" style="margin-top:0.45rem;">
              ${links
                .map((u) => {
                  const label = u.includes("github.com")
                    ? "🔗 GitHub"
                    : u.includes("onenote") || u.includes("1drv.ms")
                    ? "📓 OneNote"
                    : "🌐 Enlace";
                  return `<a class="m-link-chip" href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
                })
                .join("")}
              <button type="button" class="m-link-chip" data-iter-task-id="${t.id}" style="cursor:pointer;border:1px solid rgba(59,130,246,0.45);background:rgba(59,130,246,0.16);color:#93c5fd;">💬 Comentar / Pedir cambios</button>
            </div>
          </article>`;
      })
      .join("");
  }

  async function loadCompletedHistory(forceRefresh = false) {
    const listEl = $("m-completed-history-list");
    if (listEl && (forceRefresh || !completedHistoryItems.length)) {
      listEl.innerHTML = `<div class="m-empty">Cargando histórico...</div>`;
    }
    let tasks = [];
    try {
      const data = await apiFetch("/api/tasks/completed-history?limit=80");
      tasks = Array.isArray(data.tasks) ? data.tasks : [];
    } catch {
      const projects = cachedProjects.length ? cachedProjects : await apiFetch("/api/projects").catch(() => []);
      const allByProj = await Promise.all(
        projects.map(async (p) => {
          try {
            const pts = await apiFetch(`/api/projects/${encodeURIComponent(p.id)}/tasks`);
            return (Array.isArray(pts) ? pts : [])
              .filter((t) => t.status === "completed")
              .map((t) => ({ ...t, project_name: p.name, project_icon: p.icon || "📁" }));
          } catch {
            return [];
          }
        })
      );
      tasks = allByProj.flat().sort((a, b) => (b.completed_at || "").localeCompare(a.completed_at || "") || b.id - a.id);
    }

    completedHistoryItems = tasks;
    const filterEl = $("m-completed-project-filter");
    if (filterEl) {
      const prev = filterEl.value || "all";
      const projMap = new Map();
      tasks.forEach((t) => {
        if (t.project_id && !projMap.has(t.project_id)) {
          projMap.set(t.project_id, formatShortProjectName({ id: t.project_id, name: t.project_name || t.project_id }));
        }
      });
      filterEl.innerHTML =
        `<option value="all">Todos los proyectos (${tasks.length})</option>` +
        Array.from(projMap.entries())
          .sort((a, b) => a[1].localeCompare(b[1]))
          .map(([pid, pname]) => `<option value="${escapeHtml(pid)}">${escapeHtml(pname)}</option>`)
          .join("");
      if (prev !== "all" && projMap.has(prev)) filterEl.value = prev;
    }
    renderCompletedHistory();
  }

  const DEFAULT_MOBILE_MODELS = [
    "Claude Opus 5.5 (Medium)",
    "Claude Sonnet 5.5 (Medium)",
    "Gemini 4 Hydrogen (Medium)",
    "Gemini 4 Carbon (Medium)",
    "Gemini 4 Neon (High)",
    "Gemini 4 Neon (Medium)",
    "Gemini 4 Hydrogen (Low)",
  ];
  let cachedWatchdogModels = [];
  let mobileCreateManualOverride = false;
  let mobileCreatePreviewTimer = null;

  function buildMobileModelOptions(selected, proposed, includeAuto = false) {
    const models = cachedWatchdogModels.length
      ? cachedWatchdogModels.map((m) => m.name)
      : DEFAULT_MOBILE_MODELS;
    const chosen = selected || proposed || "Gemini 4 Carbon (Medium)";
    const list = models.includes(chosen) ? models : [chosen, ...models];
    const autoHtml = includeAuto
      ? `<option value=""${!selected ? " selected" : ""}>✨ Propuesto IA: ${escapeHtml(proposed || chosen)}</option>`
      : "";
    return (
      autoHtml +
      list
        .map((name) => {
          const star = proposed && name === proposed ? " ⭐" : "";
          const sel = (!includeAuto || selected) && name === chosen ? " selected" : "";
          return `<option value="${escapeHtml(name)}"${sel}>🤖 ${escapeHtml(name)}${star}</option>`;
        })
        .join("")
    );
  }

  function resetMobileCreateModelBox() {
    mobileCreateManualOverride = false;
    const sel = $("m-create-model-select");
    const rsn = $("m-create-model-reason");
    if (sel) {
      sel.innerHTML = `<option value="">✨ Automático (analizar tarea y proponer el mejor motor)</option>`;
      sel.value = "";
    }
    if (rsn) {
      rsn.textContent = "Al escribir o dictar la tarea se analizará su complejidad y se creará en un único paso.";
    }
  }

  async function refreshMobileCreateModelPreview(forceResetOverride = false) {
    const prompt = ($("m-task-prompt")?.value || "").trim();
    const projectId = $("m-project-select")?.value || "";
    const sel = $("m-create-model-select");
    const rsn = $("m-create-model-reason");
    if (!sel) return;
    if (!prompt) {
      if (mobileModelPreviewAbort) {
        try { mobileModelPreviewAbort.abort(); } catch {}
        mobileModelPreviewAbort = null;
      }
      resetMobileCreateModelBox();
      return;
    }
    if (forceResetOverride) mobileCreateManualOverride = false;
    const manualChosen = mobileCreateManualOverride ? sel.value : "";
    if (mobileModelPreviewAbort) {
      try { mobileModelPreviewAbort.abort(); } catch {}
    }
    const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    mobileModelPreviewAbort = controller;
    try {
      const rec = await apiFetch("/api/tasks/recommend-model", {
        method: "POST",
        signal: controller ? controller.signal : undefined,
        body: JSON.stringify({
          project_id: projectId,
          title: prompt.slice(0, 90),
          description: prompt,
          priority: "media",
        }),
      });
      if (rec.available_models && rec.available_models.length) {
        cachedWatchdogModels = rec.available_models;
      }
      const prop = rec.proposed_model || "Gemini 4 Carbon (Medium)";
      sel.innerHTML = buildMobileModelOptions(manualChosen, prop, true);
      if (rsn) {
        rsn.textContent = `💡 ${rec.reason || prop}`;
      }
    } catch {
      // ignore aborted or offline preview error
    } finally {
      if (mobileModelPreviewAbort === controller) {
        mobileModelPreviewAbort = null;
      }
    }
  }

  async function loadPendingTasks(projectId) {
    const container = $("m-pending-list");
    if (!container || !projectId) return;
    try {
      const data = await apiFetch(`/api/projects/${encodeURIComponent(projectId)}/tasks`);
      const tasks = Array.isArray(data) ? data : data.tasks || [];
      const pending = tasks.filter((t) => t.status === "pending");
      if (!pending.length) {
        container.innerHTML = `<div class="m-empty">No hay tareas pendientes en este proyecto.</div>`;
        return;
      }
      container.innerHTML = pending
        .slice(0, 20)
        .map(
          (t) => {
            const prop = t.proposed_model || "Gemini 4 Carbon (Medium)";
            const sel = t.selected_model || prop;
            return `
          <div class="m-queue-card">
            <div class="m-q-head">
              <span class="m-q-badge">#${t.id} · ${escapeHtml(t.priority || "media")}</span>
              <span class="m-q-project">${sel !== prop ? "✏️ Modificado" : "✨ Propuesto IA"}</span>
            </div>
            <div class="m-q-title">${escapeHtml(t.title)}</div>
            <div class="m-model-picker-row">
              <select class="m-model-select-inline" data-model-task-id="${t.id}" aria-label="Motor tarea #${t.id}">
                ${buildMobileModelOptions(sel, prop)}
              </select>
            </div>
            ${t.model_selection_reason ? `<div class="m-model-reason-hint">💡 ${escapeHtml(t.model_selection_reason)}</div>` : ""}
            <div class="m-q-actions">
              <button type="button" class="m-btn m-btn-primary" data-launch-id="${t.id}">🚀 Poner en Ejecución</button>
            </div>
          </div>`;
          }
        )
        .join("");
    } catch {
      container.innerHTML = `<div class="m-empty">No se pudieron cargar las pendientes.</div>`;
    }
  }

  function setCreateButtonsBusy(busy, autoLaunch = true) {
    const launchBtn = $("btn-smart-create");
    const saveBtn = $("btn-smart-save");
    if (launchBtn) {
      launchBtn.disabled = busy;
      launchBtn.innerHTML = busy && autoLaunch
        ? `<span class="m-spinner" aria-hidden="true"></span> Creando y lanzando...`
        : "🚀 Crear y Lanzar";
    }
    if (saveBtn) {
      saveBtn.disabled = busy;
      saveBtn.innerHTML = busy && !autoLaunch
        ? `<span class="m-spinner" aria-hidden="true"></span> Guardando...`
        : "➕ Solo guardar";
    }
  }

  function stopMobileTaskVoiceIfActive() {
    if (mobileTaskVoiceActive && mobileTaskVoiceRec) {
      mobileTaskVoiceActive = false;
      try {
        mobileTaskVoiceRec.stop();
      } catch {}
    }
  }

  function toggleMobileTaskVoice() {
    const btn = $("btn-m-voice-task");
    const statusEl = $("m-task-voice-status");
    const inputEl = $("m-task-prompt");

    if (mobileTaskVoiceActive && mobileTaskVoiceRec) {
      stopMobileTaskVoiceIfActive();
      return;
    }

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      if (statusEl) {
        statusEl.classList.remove("hidden");
        statusEl.textContent = "ℹ️ Usa el micrófono del teclado del móvil o escribe la tarea directamente.";
      }
      showToast("Usa el micrófono del teclado del móvil para dictar", "error");
      inputEl?.focus();
      return;
    }

    mobileTaskVoiceBase = (inputEl?.value || "").trim();
    mobileTaskVoiceFinal = "";
    const rec = new SpeechRecognition();
    rec.lang = "es-ES";
    rec.continuous = true;
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    mobileTaskVoiceRec = rec;
    mobileTaskVoiceActive = true;

    if (btn) {
      btn.textContent = "⏹️ Detener";
      btn.classList.add("m-btn-voice-active");
    }
    if (statusEl) {
      statusEl.classList.remove("hidden");
      statusEl.textContent = "🎙️ Escuchando tarea (es-ES)...";
    }

    rec.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) mobileTaskVoiceFinal += chunk.trim() + " ";
        else interim += chunk;
      }
      const spoken = (mobileTaskVoiceFinal + interim).trim();
      if (inputEl && spoken) {
        inputEl.value = [mobileTaskVoiceBase, spoken].filter(Boolean).join(" ");
        clearTimeout(mobileCreatePreviewTimer);
        mobileCreatePreviewTimer = setTimeout(() => refreshMobileCreateModelPreview(false), 600);
      }
      if (statusEl) statusEl.textContent = spoken ? `🎙️ ${spoken}` : "🎙️ Escuchando...";
    };

    rec.onerror = (event) => {
      mobileTaskVoiceActive = false;
      if (btn) {
        btn.textContent = "🎙️ Dictar";
        btn.classList.remove("m-btn-voice-active");
      }
      if (statusEl && event.error !== "no-speech" && event.error !== "aborted") {
        statusEl.textContent = `⚠️ Error de micrófono (${event.error}). Puedes usar el micrófono del teclado.`;
      }
    };

    rec.onend = () => {
      mobileTaskVoiceActive = false;
      mobileTaskVoiceRec = null;
      if (btn) {
        btn.textContent = "🎙️ Dictar";
        btn.classList.remove("m-btn-voice-active");
      }
      if (statusEl) statusEl.classList.add("hidden");
      if (($("m-task-prompt")?.value || "").trim()) {
        refreshMobileCreateModelPreview(false);
      }
    };

    try {
      rec.start();
    } catch {
      mobileTaskVoiceActive = false;
      if (btn) {
        btn.textContent = "🎙️ Dictar";
        btn.classList.remove("m-btn-voice-active");
      }
      showToast("No se pudo iniciar el micrófono", "error");
    }
  }

  async function ensureMobileRunnerStarted() {
    try {
      const runRes = await apiFetch("/api/queue/run", { method: "POST", body: "{}" });
      if (runRes && runRes.success === false) {
        return { success: false, error: runRes.error || runRes.detail || "No se pudo arrancar el ejecutor" };
      }
      return runRes || { success: true };
    } catch (err) {
      return { success: false, error: err.message || "Error al arrancar la cola" };
    }
  }

  async function launchTaskToExecution(taskId, selectedModel = "") {
    const launchPayload = { start_runner: true };
    if (selectedModel && String(selectedModel).trim()) {
      launchPayload.selected_model = String(selectedModel).trim();
    }
    const launchRes = await apiFetch(`/api/tasks/${encodeURIComponent(taskId)}/launch`, {
      method: "POST",
      body: JSON.stringify(launchPayload),
    });
    if (!launchRes || launchRes.success === false) {
      throw new Error(launchRes?.error || launchRes?.detail || "No se pudo poner la tarea en ejecución");
    }
    const runRes = launchRes.runner_started
      ? launchRes.runner || { success: true }
      : await ensureMobileRunnerStarted();
    const pid = $("m-project-select")?.value;
    await Promise.all([
      refreshLiveState(),
      loadProjects().catch(() => {}),
      pid ? loadPendingTasks(pid) : Promise.resolve(),
      selectedDetailProjectId ? selectProjectDetail(selectedDetailProjectId, { autoScroll: false }) : Promise.resolve(),
    ]);
    return { launchRes, runRes };
  }

  // Creación siempre con IA en un único paso directo (sin desglose multi-paso)
  async function createSingleTask(projectId, prompt, autoLaunch) {
    if (mobileModelPreviewAbort) {
      try { mobileModelPreviewAbort.abort(); } catch {}
      mobileModelPreviewAbort = null;
    }
    clearTimeout(mobileCreatePreviewTimer);
    const chosenCreateModel = mobileCreateManualOverride
      ? ($("m-create-model-select")?.value || "").trim()
      : "";
    const payload = {
      project_id: projectId,
      prompt,
      selected_model: chosenCreateModel,
      auto_launch: Boolean(autoLaunch),
      start_runner: Boolean(autoLaunch),
    };
    const res = await apiFetch("/api/tasks/smart-create", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res || res.success === false) {
      throw new Error(res?.error || res?.detail || "No se pudo crear la tarea");
    }
    let runRes = res.runner || null;
    if (autoLaunch && res.task_id) {
      if (!res.launched) {
        const lRes = await apiFetch(`/api/tasks/${encodeURIComponent(res.task_id)}/launch`, {
          method: "POST",
          body: JSON.stringify({
            selected_model: chosenCreateModel || res.selected_model || res.proposed_model || "",
            start_runner: true,
          }),
        });
        if (lRes && lRes.success === false) {
          throw new Error(lRes.error || "Tarea creada pero no se pudo poner en ejecución");
        }
        runRes = lRes?.runner || runRes;
      }
      if (!res.runner_started && !runRes?.started && !runRes?.already_running) {
        runRes = await ensureMobileRunnerStarted();
      }
    }
    if ($("m-task-prompt")) $("m-task-prompt").value = "";
    resetMobileCreateModelBox();
    const activeM = res.selected_model || res.proposed_model || "";
    const mHint = activeM ? ` · 🤖 ${activeM}` : "";
    if (autoLaunch) {
      const activeId = runRes?.status?.current_task_id;
      const inQueueMsg =
        runRes?.already_running && activeId && Number(activeId) !== Number(res.task_id)
          ? `🚀 Tarea #${res.task_id} creada y en cola (activa #${activeId})${mHint}`
          : `🚀 Tarea #${res.task_id} creada y en ejecución${mHint}`;
      showToast(inQueueMsg);
    } else {
      showToast(`✅ Tarea #${res.task_id} creada en Pendientes${mHint}`);
    }
    await Promise.all([
      refreshLiveState(),
      loadProjects().catch(() => {}),
      loadPendingTasks(projectId),
      selectedDetailProjectId === projectId
        ? selectProjectDetail(projectId, { autoScroll: false })
        : Promise.resolve(),
    ]);
    if (autoLaunch) switchTab("queue");
  }

  async function handleSmartCreate(autoLaunch = true) {
    if (isCreatingMobileTask) return;
    stopMobileTaskVoiceIfActive();
    const projectId = $("m-project-select")?.value || "";
    const prompt = ($("m-task-prompt")?.value || "").trim();

    if (!projectId) return showToast("Selecciona un proyecto", "error");
    if (!prompt) return showToast("Escribe o dicta la tarea primero", "error");

    isCreatingMobileTask = true;
    setCreateButtonsBusy(true, Boolean(autoLaunch));

    try {
      await createSingleTask(projectId, prompt, Boolean(autoLaunch));
    } catch (err) {
      showToast(`❌ ${err.message}`, "error");
    } finally {
      isCreatingMobileTask = false;
      setCreateButtonsBusy(false, Boolean(autoLaunch));
    }
  }

  // Live State: Queue + Runner + Watchdog
  function updateMilestones(pct, status) {
    const thresholds = [
      { stage: "plan", min: 20 },
      { stage: "development", min: 50 },
      { stage: "validation", min: 80 },
      { stage: "completed", min: 100 },
    ];
    document.querySelectorAll("#m-milestones .m-ms-step").forEach((el) => {
      const cfg = thresholds.find((t) => t.stage === el.dataset.stage);
      if (!cfg) return;
      const done = status === "completed" || pct >= cfg.min;
      const active = !done && pct >= cfg.min - 20 && pct > 0;
      el.classList.toggle("done", done);
      el.classList.toggle("active", active);
    });
  }

  function renderQueue(tasks, runner = {}) {
    $("m-queue-count").textContent = String(tasks.length);
    const list = $("m-queue-list");
    if (!tasks.length) {
      list.innerHTML = `<div class="m-empty">La Cola Global está vacía. Crea o pon en ejecución una tarea.</div>`;
      return;
    }
    const isRunning = Boolean(runner && runner.running);
    const currentId = runner ? Number(runner.current_task_id || 0) : 0;
    list.innerHTML = tasks
      .map(
        (t, idx) => {
          const prop = t.proposed_model || "Gemini 4 Carbon (Medium)";
          const sel = t.selected_model || prop;
          const isCurrent = isRunning && currentId === Number(t.id);
          const badgeLabel = isCurrent
            ? `⚡ Ejecutando ${t.progress_pct || 0}%`
            : isRunning
            ? `⏳ Cola #${idx + 1}`
            : `🚀 Lista #${idx + 1} (${t.progress_pct || 0}%)`;
          const primaryActionBtn = isCurrent
            ? `<button type="button" class="m-btn m-btn-warn" data-pause-runner="1">⏸ Pausar</button>`
            : !isRunning
            ? `<button type="button" class="m-btn m-btn-primary" data-run-task-id="${t.id}" data-queue-idx="${idx}">🚀 Ejecutar</button>`
            : `<button type="button" class="m-btn m-btn-primary" data-prioritize-task-id="${t.id}" data-queue-idx="${idx}" ${
                idx <= 1 ? "disabled" : ""
              }>⏫ Priorizar</button>`;
          const pauseTaskBtn = !isCurrent
            ? `<button type="button" class="m-btn m-btn-ghost" data-pause-task-id="${t.id}" title="Devolver a Pendientes">⏸ Quitar</button>`
            : "";
          return `
        <div class="m-queue-card ${isCurrent || t.status === "in_progress" ? "in-progress" : ""}">
          <div class="m-q-head">
            <span class="m-q-badge ${escapeHtml(t.status)}">#${t.id} · ${escapeHtml(badgeLabel)}</span>
            <span class="m-q-project">${escapeHtml(t.project_icon || "📁")} ${escapeHtml(
          t.project_name || ""
        )}</span>
          </div>
          <div class="m-q-title">${escapeHtml(t.title)}</div>
          <div class="m-model-picker-row">
            <select class="m-model-select-inline" data-model-task-id="${t.id}" aria-label="Motor tarea #${t.id}">
              ${buildMobileModelOptions(sel, prop)}
            </select>
          </div>
          <div class="m-q-actions">
            <button type="button" class="m-btn m-btn-ghost" data-move-id="${t.id}" data-dir="up" ${
          idx === 0 || (isRunning && idx <= 1) ? "disabled" : ""
        }>⬆</button>
            <button type="button" class="m-btn m-btn-ghost" data-move-id="${t.id}" data-dir="down" ${
          idx === tasks.length - 1 || isCurrent ? "disabled" : ""
        }>⬇</button>
            ${primaryActionBtn}
            ${pauseTaskBtn}
          </div>
        </div>`;
        }
      )
      .join("");
  }

  function renderWatchdog(wd) {
    const container = $("m-models-list");
    if (!container || !wd) return;
    const models = wd.models || [];
    if (models.length) cachedWatchdogModels = models;
    if (!models.length) {
      container.innerHTML = `<div class="m-empty">${escapeHtml(wd.label || "Sin datos de cuota")}</div>`;
      return;
    }
    container.innerHTML = models
      .map((m) => {
        const pct = Math.max(0, Math.min(100, Number(m.quota_remaining_pct ?? 100)));
        const color = m.quota_color || (pct > 45 ? "green" : pct > 15 ? "orange" : "red");
        return `
          <div class="m-model-row">
            <div class="m-model-top">
              <span>${m.is_active ? "⚡ " : ""}${escapeHtml(m.name)}</span>
              <span>${pct}%${m.is_exhausted ? " (Agotado)" : ""}</span>
            </div>
            <div class="m-model-bar">
              <div class="m-model-fill ${escapeHtml(color)}" style="width: ${pct}%"></div>
            </div>
          </div>`;
      })
      .join("");
  }

  function renderHistory(runner) {
    const container = $("m-history-list");
    if (!container || !runner) return;
    const cleaned = cleanRunnerLogs(runner.history || []);
    const items = cleaned.slice(-6).reverse();
    if (!items.length) {
      container.innerHTML = `<div class="m-empty">Sin ejecuciones recientes en esta sesión.</div>`;
      return;
    }
    container.innerHTML = items
      .map((text) => `<div class="m-history-row">${escapeHtml(text)}</div>`)
      .join("");
  }

  async function refreshLiveState() {
    try {
      const qData = await apiFetch("/api/queue");
      const tasks = qData.tasks || [];
      const runner = qData.runner || {};
      const wd = qData.watchdog || {};

      const activeTask =
        tasks.find((t) => t.id === runner.current_task_id) ||
        tasks.find((t) => t.status === "in_progress") ||
        tasks[0];

      const pct = activeTask ? Number(activeTask.progress_pct || 0) : 0;
      const tag = $("m-live-tag");
      tag.className = "m-live-tag";
      if (runner.running) {
        tag.textContent = "EN EJECUCIÓN";
        tag.classList.add("running");
      } else if (runner.stop_requested) {
        tag.textContent = "PAUSADO";
        tag.classList.add("paused");
      } else {
        tag.textContent = "EN ESPERA";
      }

      $("m-live-pct").textContent = `${pct}%`;
      $("m-live-bar").style.width = `${pct}%`;
      $("m-live-task-name").textContent = activeTask
        ? `#${activeTask.id} · ${activeTask.title}`
        : "Sin tareas en la Cola Global";
      const cleanHist = cleanRunnerLogs(runner.history || []);
      const lastCleanLog = !isNoisyRunnerLog(runner.last_log)
        ? runner.last_log
        : cleanHist[cleanHist.length - 1] || "";

      $("m-live-step").textContent =
        (activeTask && activeTask.current_step) ||
        lastCleanLog ||
        "Pulsa «Avanzar» para iniciar la cola global.";
      $("m-subtitle").textContent = wd.active_model
        ? `${wd.active_model} · ${wd.quota_remaining_pct ?? "--"}%`
        : "Mando a distancia";
      $("m-runner-log").textContent = lastCleanLog || "En espera. Sin eventos operativos recientes.";

      updateMilestones(pct, activeTask ? activeTask.status : "");
      renderQueue(tasks, runner);
      renderWatchdog(wd);
      renderHistory(runner);
    } catch {
      // Connection badge already updated by apiFetch
    }
  }

  async function triggerRunnerAction(endpoint, okMsg, btn = null) {
    if (btn && btn.disabled) return;
    if (btn) btn.disabled = true;
    try {
      const res = await apiFetch(endpoint, { method: "POST", body: "{}" });
      if (res && res.success === false) {
        throw new Error(res.error || res.detail || "No se pudo ejecutar la acción");
      }
      if (res?.already_running) {
        const curId = res.status?.current_task_id;
        showToast(curId ? `⚡ Ejecución activa en Tarea #${curId}` : "⚡ La Cola Global ya está en ejecución");
      } else {
        showToast(res?.message || okMsg);
      }
      await refreshLiveState();
    } catch (err) {
      showToast(`❌ ${err.message}`, "error");
    } finally {
      if (btn && document.body.contains(btn)) btn.disabled = false;
    }
  }

  function startPolling() {
    stopPolling();
    pollTimer = setInterval(() => {
      if (!document.hidden && document.visibilityState === "visible") {
        refreshLiveState();
      }
    }, POLL_MS);
  }

  function stopPolling() {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  }

  // Event Wiring
  function init() {
    const savedTab = localStorage.getItem("jarvis_mobile_tab");
    if (savedTab && ["create", "queue", "progress", "projects"].includes(savedTab)) {
      switchTab(savedTab);
    }

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw-mobile.js", { scope: "/mobile" }).catch(() => {});
    }

    document.querySelectorAll(".m-nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    $("m-project-select").addEventListener("change", (e) => {
      localStorage.setItem("jarvis_mobile_project", e.target.value);
      loadPendingTasks(e.target.value);
      if (($("m-task-prompt")?.value || "").trim()) {
        refreshMobileCreateModelPreview(false);
      }
    });

    const mPromptEl = $("m-task-prompt");
    if (mPromptEl) {
      mPromptEl.addEventListener("input", () => {
        clearTimeout(mobileCreatePreviewTimer);
        mobileCreatePreviewTimer = setTimeout(() => refreshMobileCreateModelPreview(false), 520);
      });
    }
    const mCreateSel = $("m-create-model-select");
    if (mCreateSel) {
      mCreateSel.addEventListener("change", (e) => {
        mobileCreateManualOverride = Boolean(e.target.value);
      });
    }
    const btnMAnalyze = $("btn-m-analyze-model");
    if (btnMAnalyze) {
      btnMAnalyze.addEventListener("click", () => refreshMobileCreateModelPreview(true));
    }

    $("btn-m-voice-task")?.addEventListener("click", toggleMobileTaskVoice);
    setCreateButtonsBusy(false, true);

    $("subtab-projects")?.addEventListener("click", () => switchProjectsSubview("projects"));
    $("subtab-history")?.addEventListener("click", () => switchProjectsSubview("history"));
    $("btn-goto-history")?.addEventListener("click", () => {
      switchTab("projects");
      switchProjectsSubview("history");
    });
    $("btn-refresh-projects")?.addEventListener("click", async () => {
      await loadProjects();
      if (selectedDetailProjectId) await selectProjectDetail(selectedDetailProjectId);
      showToast("🔄 Proyectos actualizados");
    });
    $("btn-proj-quick-create")?.addEventListener("click", () => {
      if (!selectedDetailProjectId) return;
      const sel = $("m-project-select");
      if (sel) {
        sel.value = selectedDetailProjectId;
        localStorage.setItem("jarvis_mobile_project", selectedDetailProjectId);
        loadPendingTasks(selectedDetailProjectId);
      }
      switchTab("create");
      $("m-task-prompt")?.focus();
    });
    wireOverviewEvents();
    $("btn-refresh-completed-history")?.addEventListener("click", () => loadCompletedHistory(true));
    $("m-completed-project-filter")?.addEventListener("change", renderCompletedHistory);
    $("m-completed-history-list")?.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-iter-task-id]");
      if (!btn) return;
      const tid = Number(btn.dataset.iterTaskId);
      if (!tid) return;
      const text = window.prompt(`💬 Comentario sobre la tarea realizada #${tid}:\n(Puedes guardar solo el comentario o crear una subtarea de cambios)`);
      if (!text || !text.trim()) return;
      const asIter = window.confirm("¿Quieres crear una subtarea de cambios (Iteración) con el contexto de esta tarea?\n\nAceptar = Crear subtarea de cambios · Cancelar = Guardar solo como comentario en la tarea.");
      try {
        btn.disabled = true;
        if (asIter) {
          const launchNow = window.confirm("¿Lanzar ahora la subtarea a la Cola Global?\n\nAceptar = Lanzar ahora · Cancelar = Dejar en Pendientes");
          const data = await apiFetch(`/api/tasks/${tid}/iterate`, {
            method: "POST",
            body: JSON.stringify({ comment: text.trim(), launch: launchNow, start_runner: launchNow }),
          });
          showToast(launchNow ? `🚀 Subtarea #${data.task_id} creada y lanzada` : `📝 Subtarea #${data.task_id} en Pendientes`);
          if (launchNow) await refreshLiveState();
        } else {
          await apiFetch(`/api/tasks/${tid}/comments`, {
            method: "POST",
            body: JSON.stringify({ text: text.trim(), author: "Guillermo (Móvil)" }),
          });
          showToast(`💬 Comentario añadido a la tarea #${tid}`);
        }
        await loadCompletedHistory(true);
      } catch (err) {
        showToast(`❌ ${err.message}`, "error");
      } finally {
        btn.disabled = false;
      }
    });

    $("btn-smart-create")?.addEventListener("click", () => handleSmartCreate(true));
    $("btn-smart-save")?.addEventListener("click", () => handleSmartCreate(false));

    $("btn-advance")?.addEventListener("click", (e) =>
      triggerRunnerAction("/api/queue/advance", "▶ Cola global en ejecución", e.currentTarget)
    );
    $("btn-pause")?.addEventListener("click", (e) =>
      triggerRunnerAction("/api/queue/pause", "⏸ Cola pausada", e.currentTarget)
    );
    $("btn-stop")?.addEventListener("click", (e) =>
      triggerRunnerAction("/api/queue/stop", "⏹ Cola detenida", e.currentTarget)
    );

    $("btn-refresh-queue").addEventListener("click", async () => {
      await refreshLiveState();
      const pid = $("m-project-select").value;
      if (pid) await loadPendingTasks(pid);
      showToast("🔄 Cola actualizada");
    });

    $("btn-refresh-watchdog").addEventListener("click", async () => {
      try {
        const wd = await apiFetch("/api/watchdog/status?refresh=true");
        renderWatchdog(wd);
        showToast("🔄 Cuota IA actualizada");
      } catch (err) {
        showToast(`❌ ${err.message}`, "error");
      }
    });

    // Delegated actions in Queue, Pending & Project Detail lists
    document.addEventListener("click", async (e) => {
      const moveBtn = e.target.closest("[data-move-id]");
      if (moveBtn) {
        if (moveBtn.disabled) return;
        moveBtn.disabled = true;
        const id = moveBtn.dataset.moveId;
        const dir = moveBtn.dataset.dir;
        try {
          const mRes = await apiFetch(`/api/queue/${id}/move/${dir}`, { method: "POST", body: "{}" });
          if (mRes && mRes.success === false) throw new Error(mRes.error || "No se pudo mover");
          await refreshLiveState();
        } catch (err) {
          showToast(`❌ ${err.message}`, "error");
        } finally {
          if (document.body.contains(moveBtn)) moveBtn.disabled = false;
        }
        return;
      }

      const launchBtn = e.target.closest("[data-launch-id]");
      if (launchBtn) {
        if (launchBtn.disabled) return;
        const id = launchBtn.dataset.launchId;
        const origLabel = launchBtn.textContent;
        const card = launchBtn.closest(".m-queue-card, .m-ov-step");
        const inlineModel = card?.querySelector("[data-model-task-id]")?.value || "";
        launchBtn.disabled = true;
        launchBtn.textContent = "⏳ Ejecutando...";
        try {
          const { runRes } = await launchTaskToExecution(id, inlineModel);
          const activeId = runRes?.status?.current_task_id;
          showToast(
            runRes?.already_running && activeId && Number(activeId) !== Number(id)
              ? `🚀 Tarea #${id} subida a ejecución (en cola tras #${activeId})`
              : `🚀 Tarea #${id} puesta en ejecución`
          );
        } catch (err) {
          if (document.body.contains(launchBtn)) {
            launchBtn.disabled = false;
            launchBtn.textContent = origLabel;
          }
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      const runTaskBtn = e.target.closest("[data-run-task-id]");
      if (runTaskBtn) {
        if (runTaskBtn.disabled) return;
        const id = runTaskBtn.dataset.runTaskId;
        const idx = Number(runTaskBtn.dataset.queueIdx || 0);
        runTaskBtn.disabled = true;
        runTaskBtn.textContent = "⏳ Iniciando...";
        try {
          for (let step = 0; step < idx; step++) {
            await apiFetch(`/api/queue/${id}/move/up`, { method: "POST", body: "{}" });
          }
          const runRes = await ensureMobileRunnerStarted();
          if (runRes && runRes.success === false) {
            throw new Error(runRes.error || "No se pudo iniciar la ejecución");
          }
          showToast(`🚀 Ejecutando tarea #${id}`);
          await refreshLiveState();
        } catch (err) {
          if (document.body.contains(runTaskBtn)) {
            runTaskBtn.disabled = false;
            runTaskBtn.textContent = "🚀 Ejecutar";
          }
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      const prioBtn = e.target.closest("[data-prioritize-task-id]");
      if (prioBtn) {
        if (prioBtn.disabled) return;
        const id = prioBtn.dataset.prioritizeTaskId;
        const idx = Number(prioBtn.dataset.queueIdx || 0);
        prioBtn.disabled = true;
        try {
          for (let step = 1; step < idx; step++) {
            await apiFetch(`/api/queue/${id}/move/up`, { method: "POST", body: "{}" });
          }
          showToast(`⏫ Tarea #${id} colocada como siguiente en ejecutar`);
          await refreshLiveState();
        } catch (err) {
          if (document.body.contains(prioBtn)) prioBtn.disabled = false;
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      const pauseTaskBtn = e.target.closest("[data-pause-task-id]");
      if (pauseTaskBtn) {
        if (pauseTaskBtn.disabled) return;
        const id = pauseTaskBtn.dataset.pauseTaskId;
        pauseTaskBtn.disabled = true;
        try {
          const pRes = await apiFetch(`/api/tasks/${encodeURIComponent(id)}/pause`, { method: "POST", body: "{}" });
          if (pRes && pRes.success === false) throw new Error(pRes.error || "No se pudo pausar");
          showToast(`⏸ Tarea #${id} devuelta a Pendientes`);
          const pid = $("m-project-select")?.value;
          await Promise.all([
            refreshLiveState(),
            loadProjects().catch(() => {}),
            pid ? loadPendingTasks(pid) : Promise.resolve(),
            selectedDetailProjectId ? selectProjectDetail(selectedDetailProjectId, { autoScroll: false }) : Promise.resolve(),
          ]);
        } catch (err) {
          if (document.body.contains(pauseTaskBtn)) pauseTaskBtn.disabled = false;
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      const pauseRunnerBtn = e.target.closest("[data-pause-runner]");
      if (pauseRunnerBtn) {
        triggerRunnerAction("/api/queue/pause", "⏸ Cola pausada", pauseRunnerBtn);
        return;
      }

      const advBtn = e.target.closest("[data-advance-btn]");
      if (advBtn) {
        triggerRunnerAction("/api/queue/advance", "▶ Cola global en ejecución", advBtn);
        return;
      }

      const projBtn = e.target.closest("[data-proj-detail-id]");
      if (projBtn) {
        selectProjectDetail(projBtn.dataset.projDetailId);
      }
    });

    // =========================================================================
    // NOTAS DEL PROYECTO (GENERAL MÓVIL: CRUD + DICTADO POR VOZ + A TAREA)
    // =========================================================================
    let mobileNotes = [];
    let mobileNotesFilter = "active";
    let mobileEditingNoteId = null;
    let mobileVoiceRec = null;
    let mobileVoiceActive = false;
    let mobileVoiceBase = "";
    let mobileVoiceFinal = "";

    function updateMobileNotesCount() {
      const el = $("m-notes-count");
      if (el) el.textContent = String(mobileNotes.length);
    }

    function renderMobileNotesList() {
      const listEl = $("m-notes-list");
      if (!listEl) return;
      const q = ($("m-notes-search")?.value || "").trim().toLowerCase();
      let items = mobileNotes;
      if (mobileNotesFilter === "active") items = items.filter((n) => n.status === "active");
      else if (mobileNotesFilter === "converted") items = items.filter((n) => n.status === "converted");
      if (q) {
        items = items.filter(
          (n) => (n.title || "").toLowerCase().includes(q) || (n.content || "").toLowerCase().includes(q)
        );
      }

      if (!items.length) {
        listEl.innerHTML = `<div class="m-muted">${q ? "Sin notas que coincidan." : "Sin notas en esta vista. Usa «🎙️ Dictar nota» o escribe una idea."}</div>`;
        return;
      }

      listEl.innerHTML = items
        .map((n) => {
          const isConverted = n.status === "converted";
          const isVoice = n.source === "voice";
          const isAudit = n.source === "audit";
          const isOneNote = n.source === "onenote";
          const sourceTag = isVoice ? "🎙️ Voz" : isAudit ? "🔍 Auditoría" : isOneNote ? "📓 OneNote" : "✍️ Texto";
          const statusTag = isConverted
            ? `✅ Convertida en #${n.converted_task_id || "?"}`
            : n.status === "archived"
            ? "📦 Archivada"
            : "💡 Activa";

          if (mobileEditingNoteId === n.id) {
            return `
              <div class="m-task-card" data-m-note-id="${n.id}" style="padding:10px;margin-bottom:8px;">
                <input type="text" class="m-input m-input-sm" id="m-edit-note-title-${n.id}" value="${escapeHtml(n.title || "")}" placeholder="Título">
                <textarea class="m-textarea m-textarea-sm" id="m-edit-note-content-${n.id}" rows="3" style="margin-top:6px;">${escapeHtml(n.content || "")}</textarea>
                <div style="display:flex;gap:6px;margin-top:6px;flex-wrap:wrap;">
                  <button type="button" class="m-btn m-btn-xs m-btn-primary" data-m-note-save="${n.id}">💾 Guardar</button>
                  <button type="button" class="m-btn m-btn-xs m-btn-ghost" data-m-note-cancel="${n.id}">Cancelar</button>
                </div>
              </div>
            `;
          }

          return `
            <div class="m-task-card" data-m-note-id="${n.id}" style="padding:10px;margin-bottom:8px;">
              <div style="display:flex;justify-content:space-between;gap:6px;font-size:11px;opacity:0.85;margin-bottom:4px;">
                <span>${sourceTag} · ${statusTag}</span>
              </div>
              <div style="font-weight:600;font-size:13px;margin-bottom:4px;">${escapeHtml(n.title || "Idea")}</div>
              <div style="font-size:12px;white-space:pre-wrap;margin-bottom:8px;">${escapeHtml(n.content || "")}</div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                ${
                  !isConverted
                    ? `<button type="button" class="m-btn m-btn-xs m-btn-primary" data-m-note-to-task="${n.id}" data-launch="0">➡️ Pasar a tarea</button>
                       <button type="button" class="m-btn m-btn-xs m-btn-ai" data-m-note-to-task="${n.id}" data-launch="1">🚀 Pasar y lanzar</button>`
                    : ""
                }
                <button type="button" class="m-btn m-btn-xs m-btn-ghost" data-m-note-edit="${n.id}">✏️ Editar</button>
                <button type="button" class="m-btn m-btn-xs m-btn-ghost" data-m-note-del="${n.id}">🗑️</button>
              </div>
            </div>
          `;
        })
        .join("");
    }

    async function loadMobileProjectNotes(projectId) {
      if (!projectId) return;
      try {
        const data = await apiFetch(`/api/projects/${encodeURIComponent(projectId)}/notes`);
        mobileNotes = Array.isArray(data) ? data : [];
        updateMobileNotesCount();
        renderMobileNotesList();
      } catch (err) {
        const listEl = $("m-notes-list");
        if (listEl) listEl.innerHTML = `<div class="m-muted">No se pudieron cargar las notas.</div>`;
      }
    }

    async function auditMobileProject() {
      const pid = selectedDetailProjectId;
      if (!pid) {
        showToast("Selecciona un proyecto primero", "error");
        return;
      }
      const btn = $("btn-audit-project");
      const origText = btn ? btn.textContent : "🔍 Auditar Proyecto";
      if (btn) {
        btn.disabled = true;
        btn.textContent = "⏳ Auditando...";
      }
      showToast("🔍 Auditando proyecto y generando notas de mejora...");
      try {
        const res = await apiFetch(`/api/projects/${encodeURIComponent(pid)}/audit`, {
          method: "POST",
        });
        mobileNotesFilter = "active";
        document.querySelectorAll("[data-m-notes-filter]").forEach((b) => {
          b.classList.toggle("active", b.dataset.mNotesFilter === "active");
        });
        await loadMobileProjectNotes(pid);
        showToast(`🔍 Auditoría lista: ${res.count || 0} notas creadas`);
        $("m-proj-notes-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
      } catch (err) {
        showToast(`❌ ${err.message || "Error al auditar"}`, "error");
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.textContent = origText;
        }
      }
    }

    async function auditMobileProjectFromValidation(btn) {
      const pid = selectedDetailProjectId;
      if (!pid) {
        showToast("Selecciona un proyecto primero", "error");
        return;
      }
      const statusEl = $("m-val-audit-status");
      const resultsEl = $("m-val-audit-results");
      const origText = btn ? btn.textContent : "🔍 Lanzar Auditoría de Mejora";
      if (btn) {
        btn.disabled = true;
        btn.textContent = "⏳ Auditando...";
      }
      if (statusEl) {
        statusEl.classList.remove("hidden");
        statusEl.textContent = "⏳ Analizando código, UX, tests y guardando 3–6 propuestas en Notas + OneNote...";
      }
      if (resultsEl) resultsEl.innerHTML = "";
      try {
        const res = await apiFetch(`/api/projects/${encodeURIComponent(pid)}/audit`, {
          method: "POST",
        });
        mobileNotesFilter = "active";
        document.querySelectorAll("[data-m-notes-filter]").forEach((b) => {
          b.classList.toggle("active", b.dataset.mNotesFilter === "active");
        });
        await loadMobileProjectNotes(pid);
        const notes = Array.isArray(res.notes) ? res.notes : [];
        const engineLabel = res.engine ? ` (${res.engine})` : "";
        if (statusEl) {
          statusEl.textContent = `✅ Auditoría completada${engineLabel}: ${res.count || notes.length} notas guardadas y sincronizadas con OneNote.`;
        }
        if (resultsEl) {
          resultsEl.innerHTML = `
            ${notes.map((n) => `
              <div class="m-task-card" style="padding:8px;margin-bottom:6px;">
                <div style="font-weight:600;font-size:12px;">${escapeHtml(n.title || "Propuesta")}</div>
                <div style="font-size:11.5px;opacity:0.85;margin-top:2px;">${escapeHtml(n.content || "")}</div>
              </div>
            `).join("")}
            <button type="button" class="m-btn m-btn-xs m-btn-primary" data-m-val-goto-notes="1" style="margin-top:4px;">📝 Ir a Notas del Proyecto para pasar a tarea</button>
          `;
        }
        showToast(`🔍 Auditoría lista: ${res.count || notes.length} notas creadas`);
      } catch (err) {
        if (statusEl) {
          statusEl.classList.remove("hidden");
          statusEl.textContent = `❌ ${err.message || "Error al auditar"}`;
        }
        showToast(`❌ ${err.message || "Error al auditar"}`, "error");
      } finally {
        if (btn && document.body.contains(btn)) {
          btn.disabled = false;
          btn.textContent = origText;
        }
      }
    }

    async function saveMobileNote() {
      if (!selectedDetailProjectId) return showToast("Selecciona un proyecto primero", "error");
      const titleEl = $("m-note-title");
      const inputEl = $("m-note-input");
      const content = (inputEl?.value || "").trim();
      const title = (titleEl?.value || "").trim();
      if (!content) return showToast("Escribe o dicta una idea antes de guardar", "error");
      const source = inputEl?.dataset?.voiceUsed === "true" ? "voice" : "text";
      try {
        await apiFetch(`/api/projects/${encodeURIComponent(selectedDetailProjectId)}/notes`, {
          method: "POST",
          body: JSON.stringify({ title, content, source }),
        });
        if (titleEl) titleEl.value = "";
        if (inputEl) {
          inputEl.value = "";
          delete inputEl.dataset.voiceUsed;
        }
        if (mobileNotesFilter === "converted") {
          mobileNotesFilter = "active";
          document.querySelectorAll("[data-m-notes-filter]").forEach((b) =>
            b.classList.toggle("active", b.dataset.mNotesFilter === "active")
          );
        }
        await loadMobileProjectNotes(selectedDetailProjectId);
        showToast(source === "voice" ? "🎙️ Nota de voz guardada" : "💡 Nota guardada");
      } catch (err) {
        showToast(`❌ ${err.message}`, "error");
      }
    }

    function toggleMobileVoiceNote() {
      const btn = $("btn-m-voice-note");
      const statusEl = $("m-voice-status");
      const inputEl = $("m-note-input");

      if (mobileVoiceActive && mobileVoiceRec) {
        mobileVoiceActive = false;
        try {
          mobileVoiceRec.stop();
        } catch {}
        return;
      }

      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognition) {
        if (statusEl) {
          statusEl.classList.remove("hidden");
          statusEl.textContent = "ℹ️ Tu navegador no soporta dictado por voz. Escribe la nota directamente.";
        }
        showToast("Dictado por voz no soportado en este navegador", "error");
        inputEl?.focus();
        return;
      }

      mobileVoiceBase = (inputEl?.value || "").trim();
      mobileVoiceFinal = "";
      const rec = new SpeechRecognition();
      rec.lang = "es-ES";
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 1;
      mobileVoiceRec = rec;
      mobileVoiceActive = true;

      if (btn) btn.textContent = "⏹️ Detener dictado";
      if (statusEl) {
        statusEl.classList.remove("hidden");
        statusEl.textContent = "🎙️ Escuchando (es-ES)...";
      }

      rec.onresult = (event) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const chunk = event.results[i][0].transcript;
          if (event.results[i].isFinal) mobileVoiceFinal += chunk.trim() + " ";
          else interim += chunk;
        }
        const spoken = (mobileVoiceFinal + interim).trim();
        if (inputEl && spoken) {
          inputEl.value = [mobileVoiceBase, spoken].filter(Boolean).join(" ");
          inputEl.dataset.voiceUsed = "true";
        }
        if (statusEl) statusEl.textContent = spoken ? `🎙️ ${spoken}` : "🎙️ Escuchando...";
      };

      rec.onerror = (event) => {
        mobileVoiceActive = false;
        if (btn) btn.textContent = "🎙️ Dictar nota";
        if (statusEl && event.error !== "no-speech" && event.error !== "aborted") {
          statusEl.textContent = `⚠️ Error de voz (${event.error}). Puedes escribir manualmente.`;
        }
      };

      rec.onend = () => {
        mobileVoiceActive = false;
        mobileVoiceRec = null;
        if (btn) btn.textContent = "🎙️ Dictar nota";
        if (statusEl) statusEl.classList.add("hidden");
      };

      try {
        rec.start();
      } catch {
        mobileVoiceActive = false;
        if (btn) btn.textContent = "🎙️ Dictar nota";
        showToast("No se pudo iniciar el micrófono", "error");
      }
    }

    $("btn-m-voice-note")?.addEventListener("click", toggleMobileVoiceNote);
    $("btn-m-save-note")?.addEventListener("click", saveMobileNote);
    $("m-notes-search")?.addEventListener("input", renderMobileNotesList);
    $("m-notes-filters")?.addEventListener("click", (e) => {
      const fBtn = e.target.closest("[data-m-notes-filter]");
      if (!fBtn) return;
      mobileNotesFilter = fBtn.dataset.mNotesFilter;
      document.querySelectorAll("[data-m-notes-filter]").forEach((b) =>
        b.classList.toggle("active", b.dataset.mNotesFilter === mobileNotesFilter)
      );
      renderMobileNotesList();
    });

    $("m-notes-list")?.addEventListener("click", async (e) => {
      const toTaskBtn = e.target.closest("[data-m-note-to-task]");
      if (toTaskBtn && selectedDetailProjectId) {
        const noteId = Number(toTaskBtn.dataset.mNoteToTask);
        const autoLaunch = toTaskBtn.dataset.launch === "1";
        const cardButtons = toTaskBtn.closest("[data-m-note-id]")?.querySelectorAll("button") || [toTaskBtn];
        cardButtons.forEach((b) => { b.disabled = true; });
        try {
          const reqOpts = { method: "POST", body: JSON.stringify({ auto_launch: autoLaunch }) };
          let res;
          try {
            res = await apiFetch(
              `/api/projects/${encodeURIComponent(selectedDetailProjectId)}/notes/${noteId}/to-task`,
              reqOpts
            );
          } catch (primaryErr) {
            if (String(primaryErr?.message || "").includes("404") || String(primaryErr?.message || "").includes("Not Found")) {
              res = await apiFetch(`/api/notes/${noteId}/convert-to-task`, reqOpts);
            } else {
              throw primaryErr;
            }
          }
          if (!res.note_deleted) {
            await apiFetch(`/api/notes/${noteId}`, { method: "DELETE" }).catch(() => {});
          }
          if (autoLaunch) {
            await ensureMobileRunnerStarted();
          }
          showToast(
            autoLaunch
              ? `🚀 Convertida en Tarea #${res.task_id} y puesta en ejecución`
              : `➡️ Convertida en Tarea #${res.task_id}`
          );
          const pid = $("m-project-select")?.value;
          await Promise.all([
            refreshLiveState(),
            loadProjects().catch(() => {}),
            pid ? loadPendingTasks(pid) : Promise.resolve(),
            loadMobileProjectNotes(selectedDetailProjectId),
            selectProjectDetail(selectedDetailProjectId, { autoScroll: false }),
          ]);
        } catch (err) {
          cardButtons.forEach((b) => { b.disabled = false; });
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      const editBtn = e.target.closest("[data-m-note-edit]");
      if (editBtn) {
        mobileEditingNoteId = Number(editBtn.dataset.mNoteEdit);
        renderMobileNotesList();
        return;
      }

      const cancelBtn = e.target.closest("[data-m-note-cancel]");
      if (cancelBtn) {
        mobileEditingNoteId = null;
        renderMobileNotesList();
        return;
      }

      const saveEditBtn = e.target.closest("[data-m-note-save]");
      if (saveEditBtn) {
        const noteId = Number(saveEditBtn.dataset.mNoteSave);
        const title = ($(`m-edit-note-title-${noteId}`)?.value || "").trim();
        const content = ($(`m-edit-note-content-${noteId}`)?.value || "").trim();
        if (!content) return showToast("El contenido no puede quedar vacío", "error");
        try {
          await apiFetch(`/api/notes/${noteId}`, {
            method: "PUT",
            body: JSON.stringify({ title, content }),
          });
          mobileEditingNoteId = null;
          await loadMobileProjectNotes(selectedDetailProjectId);
          showToast("💾 Nota actualizada");
        } catch (err) {
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      const delBtn = e.target.closest("[data-m-note-del]");
      if (delBtn) {
        const noteId = Number(delBtn.dataset.mNoteDel);
        if (!confirm("¿Eliminar esta nota?")) return;
        try {
          await apiFetch(`/api/notes/${noteId}`, { method: "DELETE" });
          await loadMobileProjectNotes(selectedDetailProjectId);
          showToast("🗑️ Nota eliminada");
        } catch (err) {
          showToast(`❌ ${err.message}`, "error");
        }
      }
    });

    document.addEventListener("change", async (e) => {
      const modelSel = e.target.closest("[data-model-task-id]");
      if (!modelSel) return;
      const taskId = modelSel.dataset.modelTaskId;
      const selectedModel = modelSel.value;
      try {
        await apiFetch(`/api/tasks/${taskId}/model`, {
          method: "PATCH",
          body: JSON.stringify({ selected_model: selectedModel, author: "Móvil" }),
        });
        showToast(`🤖 Tarea #${taskId} → ${selectedModel}`);
        const pid = $("m-project-select").value;
        await Promise.all([refreshLiveState(), pid ? loadPendingTasks(pid) : Promise.resolve()]);
      } catch (err) {
        showToast(`❌ ${err.message}`, "error");
      }
    });

    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") {
        refreshLiveState();
      }
    });

    loadProjects().catch(() => {});
    refreshLiveState();
    startPolling();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
