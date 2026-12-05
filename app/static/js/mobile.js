(() => {
  const POLL_MS = 4000;
  let pollTimer = null;
  let pendingSubtasks = null;
  let pendingPrompt = "";
  let pendingProjectId = "";
  let cachedProjects = [];
  let selectedDetailProjectId = "";
  let completedHistoryItems = [];
  let analyzedProposalData = null;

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
        loadProjects().catch(() => {});
      } else {
        renderProjectsGrid(cachedProjects);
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

  async function selectProjectDetail(projectId) {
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

    if (statusDoc) {
      const nowTxt = statusDoc.what_we_have_now || statusDoc.summary || "";
      const nextTxt = statusDoc.next_steps || "";
      const mdSnippet = !nowTxt && statusDoc.markdown ? statusDoc.markdown.slice(0, 420) : "";
      statusBox.innerHTML = `
        <h4>📋 Estado Actual</h4>
        ${nowTxt ? `<p>${escapeHtml(nowTxt)}</p>` : ""}
        ${nextTxt ? `<h4>🎯 Siguientes pasos</h4><p>${escapeHtml(nextTxt)}</p>` : ""}
        ${mdSnippet ? `<p>${escapeHtml(mdSnippet)}</p>` : ""}
      `;
    } else {
      const completed = projectTasks.filter((t) => t.status === "completed").length;
      const pending = projectTasks.filter((t) => t.status === "pending" || t.status === "in_progress").length;
      statusBox.innerHTML = `<h4>📋 Estado Actual</h4><p>${completed} completadas · ${pending} pendientes/en curso.</p>`;
    }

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
              ${
                !isProg
                  ? `<div class="m-q-actions"><button type="button" class="m-btn m-btn-primary" data-launch-id="${t.id}">🚀 Lanzar a Cola</button></div>`
                  : ""
              }
            </div>`;
        })
        .join("");
    }
    detail.scrollIntoView({ behavior: "smooth", block: "nearest" });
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
            ${
              links.length
                ? `<div class="m-history-links">${links
                    .map((u) => {
                      const label = u.includes("github.com")
                        ? "🔗 GitHub"
                        : u.includes("onenote") || u.includes("1drv.ms")
                        ? "📓 OneNote"
                        : "🌐 Enlace";
                      return `<a class="m-link-chip" href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
                    })
                    .join("")}</div>`
                : ""
            }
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
      rsn.textContent = "Al escribir la tarea se analizará su complejidad para no desaprovechar los mejores motores.";
    }
  }

  async function refreshMobileCreateModelPreview(forceResetOverride = false) {
    const prompt = ($("m-task-prompt")?.value || "").trim();
    const projectId = $("m-project-select")?.value || "";
    const sel = $("m-create-model-select");
    const rsn = $("m-create-model-reason");
    if (!sel) return;
    if (!prompt) {
      resetMobileCreateModelBox();
      return;
    }
    if (forceResetOverride) mobileCreateManualOverride = false;
    const manualChosen = mobileCreateManualOverride ? sel.value : "";
    try {
      const rec = await apiFetch("/api/tasks/recommend-model", {
        method: "POST",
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
      // ignore offline preview error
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
              <button type="button" class="m-btn m-btn-primary" data-launch-id="${t.id}">🚀 Lanzar a Cola</button>
            </div>
          </div>`;
          }
        )
        .join("");
    } catch {
      container.innerHTML = `<div class="m-empty">No se pudieron cargar las pendientes.</div>`;
    }
  }

  async function analyzeProposalWithAI() {
    const projectId = $("m-project-select")?.value || "gestion_proyectos";
    const prompt = ($("m-task-prompt")?.value || "").trim();
    if (!prompt) return showToast("Escribe o dicta una idea primero", "error");

    const btn = $("btn-analyze-proposal");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "⏳ Analizando...";
    }
    try {
      const data = await apiFetch("/api/tasks/analyze-proposal", {
        method: "POST",
        body: JSON.stringify({ project_id: projectId, prompt }),
      });
      const proposal = data?.proposal;
      if (!proposal || !proposal.markdown) {
        return showToast("No se pudo generar la propuesta", "error");
      }
      analyzedProposalData = data;
      $("m-proposal-title").textContent = data.title || prompt.slice(0, 80);
      $("m-proposal-skills").innerHTML = (proposal.skills || [])
        .map((s) => `<span class="m-skill-chip">🧠 ${escapeHtml(s.name)}</span>`)
        .join("");
      $("m-proposal-steps").innerHTML = (proposal.steps || [])
        .map((st) => `<li>${escapeHtml(typeof st === "string" ? st : st.title || st.step || "")}</li>`)
        .join("");
      $("m-proposal-raw").textContent = proposal.markdown;
      $("m-proposal-preview").classList.remove("hidden");

      if (data.proposed_model && !mobileCreateManualOverride) {
        const sel = $("m-create-model-select");
        if (sel) sel.innerHTML = buildMobileModelOptions("", data.proposed_model, true);
        const rsn = $("m-create-model-reason");
        if (rsn && data.model_selection_reason) rsn.textContent = `💡 ${data.model_selection_reason}`;
      }
      showToast(`🧠 Propuesta lista (${(proposal.steps || []).length} pasos)`);
    } catch (err) {
      showToast(`❌ ${err.message}`, "error");
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = "🧠 Analizar con IA";
      }
    }
  }

  // Smart Create & Decomposition
  async function createSingleTask(projectId, prompt, autoLaunch) {
    const chosenCreateModel = mobileCreateManualOverride
      ? ($("m-create-model-select")?.value || "").trim()
      : "";
    const payload = {
      project_id: projectId,
      prompt,
      selected_model: chosenCreateModel,
      auto_launch: Boolean(autoLaunch),
    };
    if (analyzedProposalData?.proposal?.markdown) {
      payload.proposal = analyzedProposalData.proposal.markdown;
      if (analyzedProposalData.title) payload.title = analyzedProposalData.title;
    }
    const res = await apiFetch("/api/tasks/smart-create", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (autoLaunch && !res.launched && res.task_id) {
      await apiFetch(`/api/tasks/${res.task_id}/launch`, {
        method: "POST",
        body: JSON.stringify({ selected_model: chosenCreateModel || res.selected_model || res.proposed_model || "" }),
      });
    }
    $("m-task-prompt").value = "";
    analyzedProposalData = null;
    $("m-proposal-preview")?.classList.add("hidden");
    resetMobileCreateModelBox();
    $("m-decompose-preview").classList.add("hidden");
    pendingSubtasks = null;
    const activeM = res.selected_model || res.proposed_model || "";
    const mHint = activeM ? ` · 🤖 ${activeM}` : "";
    showToast(
      autoLaunch
        ? `✅ Tarea #${res.task_id} creada y lanzada${mHint}`
        : `✅ Tarea #${res.task_id} creada${mHint}`
    );
    await Promise.all([refreshLiveState(), loadPendingTasks(projectId)]);
    if (autoLaunch) switchTab("queue");
  }

  async function handleSmartCreate() {
    const projectId = $("m-project-select").value;
    const prompt = $("m-task-prompt").value.trim();
    const useDecompose = $("m-toggle-decompose").checked;
    const autoLaunch = $("m-toggle-autolaunch").checked;

    if (!projectId) return showToast("Selecciona un proyecto", "error");
    if (!prompt) return showToast("Escribe o dicta una idea primero", "error");

    const btn = $("btn-smart-create");
    btn.disabled = true;
    btn.textContent = "⏳ Procesando con IA...";

    try {
      if (useDecompose) {
        const analysis = await apiFetch("/api/tasks/analyze-decomposition", {
          method: "POST",
          body: JSON.stringify({ project_id: projectId, prompt }),
        });
        const subtasks = analysis.subtasks || [];
        if (analysis.should_decompose && subtasks.length > 1) {
          pendingSubtasks = subtasks;
          pendingPrompt = prompt;
          pendingProjectId = projectId;
          $("m-decompose-reason").textContent =
            analysis.reason || `Se proponen ${subtasks.length} subtareas ordenadas.`;
          $("m-subtask-list").innerHTML = subtasks
            .map(
              (st, idx) => {
                const stProp = st.proposed_model || "Gemini 4 Carbon (Medium)";
                const stSel = st.selected_model || stProp;
                return `
              <li class="m-subtask-item">
                <div class="m-subtask-title">${idx + 1}. ${escapeHtml(st.title)}</div>
                <div class="m-subtask-desc">${escapeHtml(st.description || "")}</div>
                <div class="m-model-picker-row">
                  <select class="m-model-select-inline" data-subtask-model-idx="${idx}" aria-label="Motor subtarea ${idx + 1}">
                    ${buildMobileModelOptions(stSel, stProp, false)}
                  </select>
                </div>
              </li>`;
              }
            )
            .join("");
          $("m-decompose-preview").classList.remove("hidden");
          showToast(`🧩 IA propone ${subtasks.length} subtareas`);
          return;
        }
      }
      await createSingleTask(projectId, prompt, autoLaunch);
    } catch (err) {
      showToast(`❌ ${err.message}`, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "✨ Crear con IA";
    }
  }

  async function confirmDecompose() {
    if (!pendingSubtasks || !pendingProjectId) return;
    const autoLaunch = $("m-toggle-autolaunch").checked;
    const btn = $("btn-confirm-decompose");
    btn.disabled = true;
    try {
      const subtasksWithModels = pendingSubtasks.map((st, idx) => {
        const picker = document.querySelector(`[data-subtask-model-idx="${idx}"]`);
        return {
          ...st,
          selected_model: picker ? picker.value : st.selected_model || st.proposed_model || "",
        };
      });
      const res = await apiFetch("/api/tasks/decompose", {
        method: "POST",
        body: JSON.stringify({
          project_id: pendingProjectId,
          original_prompt: pendingPrompt,
          subtasks: subtasksWithModels,
        }),
      });
      const ids = res.created_ids || res.task_ids || [];
      if (autoLaunch && ids.length) {
        for (const id of ids) {
          await apiFetch(`/api/tasks/${id}/launch`, { method: "POST", body: "{}" });
        }
      }
      $("m-task-prompt").value = "";
      $("m-decompose-preview").classList.add("hidden");
      pendingSubtasks = null;
      showToast(`✅ ${ids.length || "Varias"} subtareas creadas`);
      await Promise.all([refreshLiveState(), loadPendingTasks(pendingProjectId)]);
      if (autoLaunch) switchTab("queue");
    } catch (err) {
      showToast(`❌ ${err.message}`, "error");
    } finally {
      btn.disabled = false;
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

  function renderQueue(tasks) {
    $("m-queue-count").textContent = String(tasks.length);
    const list = $("m-queue-list");
    if (!tasks.length) {
      list.innerHTML = `<div class="m-empty">La Cola Global está vacía. Crea o lanza una tarea.</div>`;
      return;
    }
    list.innerHTML = tasks
      .map(
        (t, idx) => {
          const prop = t.proposed_model || "Gemini 4 Carbon (Medium)";
          const sel = t.selected_model || prop;
          return `
        <div class="m-queue-card ${t.status === "in_progress" ? "in-progress" : ""}">
          <div class="m-q-head">
            <span class="m-q-badge ${escapeHtml(t.status)}">#${t.id} · ${
          t.status === "in_progress" ? `En curso ${t.progress_pct || 0}%` : "En cola"
        }</span>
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
          idx === 0 ? "disabled" : ""
        }>⬆</button>
            <button type="button" class="m-btn m-btn-ghost" data-move-id="${t.id}" data-dir="down" ${
          idx === tasks.length - 1 ? "disabled" : ""
        }>⬇</button>
            <button type="button" class="m-btn m-btn-primary" data-advance-btn="1">▶ Avanzar</button>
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
      renderQueue(tasks);
      renderWatchdog(wd);
      renderHistory(runner);
    } catch {
      // Connection badge already updated by apiFetch
    }
  }

  async function triggerRunnerAction(endpoint, okMsg) {
    try {
      const res = await apiFetch(endpoint, { method: "POST", body: "{}" });
      showToast(res.message || okMsg);
      await refreshLiveState();
    } catch (err) {
      showToast(`❌ ${err.message}`, "error");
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
        mobileCreatePreviewTimer = setTimeout(() => refreshMobileCreateModelPreview(false), 320);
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

    $("btn-analyze-proposal")?.addEventListener("click", analyzeProposalWithAI);
    $("btn-close-proposal")?.addEventListener("click", () => {
      $("m-proposal-preview")?.classList.add("hidden");
    });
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
    $("btn-refresh-completed-history")?.addEventListener("click", () => loadCompletedHistory(true));
    $("m-completed-project-filter")?.addEventListener("change", renderCompletedHistory);

    $("btn-smart-create").addEventListener("click", handleSmartCreate);
    $("btn-confirm-decompose").addEventListener("click", confirmDecompose);
    $("btn-create-single").addEventListener("click", async () => {
      if (!pendingProjectId || !pendingPrompt) return;
      try {
        await createSingleTask(
          pendingProjectId,
          pendingPrompt,
          $("m-toggle-autolaunch").checked
        );
      } catch (err) {
        showToast(`❌ ${err.message}`, "error");
      }
    });

    $("btn-advance").addEventListener("click", () =>
      triggerRunnerAction("/api/queue/advance", "▶ Cola global iniciada")
    );
    $("btn-pause").addEventListener("click", () =>
      triggerRunnerAction("/api/queue/pause", "⏸ Cola pausada")
    );
    $("btn-stop").addEventListener("click", () =>
      triggerRunnerAction("/api/queue/stop", "⏹ Cola detenida")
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

    // Delegated actions in Queue & Pending lists
    document.addEventListener("click", async (e) => {
      const moveBtn = e.target.closest("[data-move-id]");
      if (moveBtn) {
        const id = moveBtn.dataset.moveId;
        const dir = moveBtn.dataset.dir;
        try {
          await apiFetch(`/api/queue/${id}/move/${dir}`, { method: "POST", body: "{}" });
          await refreshLiveState();
        } catch (err) {
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      const launchBtn = e.target.closest("[data-launch-id]");
      if (launchBtn) {
        const id = launchBtn.dataset.launchId;
        try {
          await apiFetch(`/api/tasks/${id}/launch`, { method: "POST", body: "{}" });
          showToast(`🚀 Tarea #${id} lanzada a la cola`);
          const pid = $("m-project-select").value;
          await Promise.all([refreshLiveState(), pid ? loadPendingTasks(pid) : Promise.resolve()]);
        } catch (err) {
          showToast(`❌ ${err.message}`, "error");
        }
        return;
      }

      if (e.target.closest("[data-advance-btn]")) {
        triggerRunnerAction("/api/queue/advance", "▶ Cola global iniciada");
        return;
      }

      const projBtn = e.target.closest("[data-proj-detail-id]");
      if (projBtn) {
        selectProjectDetail(projBtn.dataset.projDetailId);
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
