(function () {
  const STATUS_LABELS = {
    DRAFT: "Draft",
    REGISTRATION_OPEN: "Registration Open",
    REGISTRATION_CLOSED: "Registration Closed",
    DRAW_GENERATED: "Draw Generated",
    FINALIZED: "Finalized",
    COMPLETED: "Completed",
  };
  const SPINNER_LABELS = {
    LOCKED: "Locked by Admin",
    SCHEDULED: "Countdown Scheduled",
    ACTIVE_NOW: "Active Now",
  };

  let activeTab = "dashboard";
  let currentEvent = null;
  let stats = null;
  let employees = [];
  let empPage = 1;
  let empTotalPages = 1;
  let assignments = [];
  let eligibleParticipants = [];
  let validation = null;
  let history = [];
  let emailLogs = [];
  let editingEmp = null;
  let editGiverId = "";
  let showSecretPartners = false;
  let availableVersions = [];
  let previousVersion = null;
  let unassignedParticipants = [];
  let rdPreviewRows = [];
  let rdShowNames = true;

  function syncPartnerVisibilityUI() {
    const label = showSecretPartners
      ? "Hide Secret Partners"
      : "Show Secret Partners";
    const repBtn = document.getElementById("btn-toggle-report-partners");
    const empBtn = document.getElementById("btn-toggle-emp-partners");
    if (repBtn) repBtn.textContent = label;
    if (empBtn) empBtn.textContent = label;

    document
      .getElementById("th-rep-partner")
      ?.classList.toggle("hidden", !showSecretPartners);
    document
      .getElementById("th-emp-partner")
      ?.classList.toggle("hidden", !showSecretPartners);
    document.querySelectorAll(".col-rep-partner").forEach((el) => {
      el.classList.toggle("hidden", !showSecretPartners);
    });
    document.querySelectorAll(".col-emp-partner").forEach((el) => {
      el.classList.toggle("hidden", !showSecretPartners);
    });
  }

  function esc(val) {
    return String(val ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  async function withBusy(btn, fn) {
    if (!btn) return fn();
    if (btn.disabled) return;
    const prevText = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Working...";
    try {
      return await fn();
    } finally {
      btn.disabled = false;
      btn.textContent = prevText;
    }
  }

  function toDatetimeLocalValue(iso) {
    const d = new Date(iso);
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function showBanner(type, text) {
    const box = document.getElementById("admin-banner");
    if (!box) return;
    box.className =
      "flex items-center justify-between rounded-xl border px-4 py-3 text-sm font-medium " +
      (type === "ok"
        ? "border-forest-700/30 bg-forest-50 text-forest-900"
        : "border-crimson-600/30 bg-crimson-100 text-crimson-700");
    box.innerHTML = `<span>${esc(text)}</span><button type="button" id="banner-dismiss" class="text-xs underline">Dismiss</button>`;
    box.classList.remove("hidden");
    document
      .getElementById("banner-dismiss")
      ?.addEventListener("click", () => box.classList.add("hidden"));
  }

  async function loadDashboard() {
    const res = await window.kgsApiFetch("/api/admin/dashboard");
    if (res.status === 401) {
      window.location.href = "/admin/login";
      return;
    }
    const data = await res.json();
    currentEvent = data.event || null;
    stats = data.stats || null;
    if (currentEvent) {
      const titleEl = document.getElementById("admin-event-title");
      if (titleEl) titleEl.textContent = currentEvent.eventName;

      const unlockInput = document.getElementById("spinner-unlock-input");
      if (unlockInput) {
        unlockInput.value = currentEvent.spinnerUnlockAt
          ? toDatetimeLocalValue(currentEvent.spinnerUnlockAt)
          : toDatetimeLocalValue(
              new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString()
            );
      }
      const evName = document.getElementById("ev-name");
      const evVenue = document.getElementById("ev-venue");
      const evBudget = document.getElementById("ev-budget");
      const evContact = document.getElementById("ev-contact");
      if (evName) evName.value = currentEvent.eventName || "";
      if (evVenue) evVenue.value = currentEvent.venue || "";
      if (evBudget) evBudget.value = currentEvent.budgetGuidance || "";
      if (evContact) evContact.value = currentEvent.coordinatorContact || "";
    }
  }

  async function loadAssignmentsAndLogs() {
    if (!currentEvent) return;
    const [aRes, eRes] = await Promise.all([
      window.kgsApiFetch(`/api/admin/events/${currentEvent.id}/assignments`),
      window.kgsApiFetch(`/api/admin/events/${currentEvent.id}/email-logs`),
    ]);
    if (aRes.ok) {
      const aData = await aRes.json();
      assignments = aData.assignments || [];
      eligibleParticipants = aData.eligibleParticipants || [];
      validation = aData.validation || null;
      history = aData.history || [];
      availableVersions = aData.availableVersions || [];
      previousVersion = aData.previousVersion ?? null;
      unassignedParticipants = aData.unassignedParticipants || [];
    }
    if (eRes.ok) {
      const eData = await eRes.json();
      emailLogs = eData.logs || [];
    }
  }

  async function loadEmployees() {
    const q = document.getElementById("emp-search")?.value || "";
    const dept = document.getElementById("emp-dept")?.value || "ALL";
    const status = document.getElementById("emp-status")?.value || "";
    const params = new URLSearchParams({
      page: String(empPage),
      pageSize: "20",
      q,
      department: dept,
      status,
    });
    const res = await window.kgsApiFetch(`/api/admin/employees?${params.toString()}`);
    if (res.ok) {
      const data = await res.json();
      employees = data.employees || [];
      empTotalPages = data.totalPages || 1;
    }
  }

  async function refreshAll() {
    await loadDashboard();
    await Promise.all([loadAssignmentsAndLogs(), loadEmployees()]);
    renderActiveTab();
  }

  function renderDashboardTab() {
    const spunCount = assignments.filter((a) => Boolean(a.revealedAt)).length;
    const isFinalized =
      currentEvent &&
      (currentEvent.status === "FINALIZED" || currentEvent.status === "COMPLETED");

    document.getElementById("stat-eligible").textContent =
      stats?.totalEligibleEmployees ?? 0;
    document.getElementById("stat-confirmed").textContent =
      stats?.confirmedParticipants ?? 0;
    document.getElementById("stat-assigned").textContent =
      stats?.assignmentCount ?? 0;
    document.getElementById("stat-spun").textContent = `${spunCount} / ${assignments.length}`;

    const meta = document.getElementById("report-meta");
    if (meta && currentEvent) {
      meta.innerHTML = `Event Status: <strong>${esc(STATUS_LABELS[currentEvent.status] || currentEvent.status)}</strong> • Emails Sent: <strong>${stats?.emailsSent ?? 0}</strong> • Failed: <strong>${stats?.emailsFailed ?? 0}</strong>`;
    }

    const spinTitle = document.getElementById("spinner-mode-title");
    if (spinTitle && currentEvent) {
      spinTitle.textContent = `Spin Activation & Countdown (${SPINNER_LABELS[currentEvent.spinnerMode] || currentEvent.spinnerMode})`;
    }

    const sendBtn = document.getElementById("btn-send-emails");
    if (sendBtn) sendBtn.classList.toggle("hidden", !isFinalized);

    const retryBtn = document.getElementById("btn-retry-emails");
    if (retryBtn) {
      const failed = stats?.emailsFailed ?? 0;
      retryBtn.classList.toggle("hidden", failed <= 0);
      retryBtn.textContent = `Retry Failed Emails (${failed})`;
    }

    const tbody = document.getElementById("report-table-body");
    if (tbody) {
      if (assignments.length === 0) {
        tbody.innerHTML = `<tr><td colspan="${showSecretPartners ? 5 : 4}" class="px-4 py-8 text-center text-sm text-forest-900/60">No Secret Santa partners assigned yet. Go to <strong>2. Employee Details</strong> and click <strong>Auto-Assign Secret Partners</strong>.</td></tr>`;
      } else {
        tbody.innerHTML = assignments
          .map(
            (row) => `
            <tr class="hover:bg-forest-50/50">
              <td class="px-4 py-3 font-mono text-xs font-bold">${row.drawNumber ?? "—"}</td>
              <td class="px-4 py-3">
                <div class="font-semibold text-forest-950">${esc(row.giver.fullName)}</div>
                <div class="text-xs text-forest-900/65">${esc(row.giver.employeeCode)} • ${esc(row.giver.batch || row.giver.department)}${row.giver.gender ? ` • ${esc(row.giver.gender)}` : ""}</div>
              </td>
              <td class="col-rep-partner ${showSecretPartners ? "" : "hidden "}px-4 py-3">
                <div class="font-semibold text-forest-900">${esc(row.recipient.fullName)}</div>
                <div class="text-xs text-forest-900/65">${esc(row.recipient.employeeCode)} • ${esc(row.recipient.batch || row.recipient.department)}${row.recipient.gender ? ` • ${esc(row.recipient.gender)}` : ""}</div>
              </td>
              <td class="px-4 py-3 text-xs">
                <span class="rounded-full px-2.5 py-1 font-semibold ${row.isFinalized ? "bg-forest-100 text-forest-800" : "bg-gold-100 text-gold-600"}">
                  ${row.isFinalized ? "Finalized" : "Draft"}
                </span>
              </td>
              <td class="px-4 py-3 text-xs">
                ${
                  row.revealedAt
                    ? `<span class="font-semibold text-forest-800">Spun (${new Date(row.revealedAt).toLocaleDateString("en-IN")})</span>`
                    : `<span class="text-forest-900/55">Not Spun Yet</span>`
                }
              </td>
            </tr>`
          )
          .join("");
      }
    }

    const logsWrap = document.getElementById("logs-audit-grid");
    if (logsWrap) {
      logsWrap.classList.toggle(
        "hidden",
        emailLogs.length === 0 && history.length === 0
      );
      const emailList = document.getElementById("recent-email-logs");
      if (emailList) {
        emailList.innerHTML = emailLogs
          .slice(0, 10)
          .map(
            (l) => `
          <div class="flex items-center justify-between rounded-lg bg-forest-50 px-3 py-2">
            <div><span class="font-semibold">${esc(l.employee.fullName)}</span> <span class="text-forest-900/60">(${esc(l.emailType)})</span></div>
            <span class="font-bold">${esc(l.deliveryStatus)}</span>
          </div>`
          )
          .join("");
      }
      const histList = document.getElementById("recent-audit-logs");
      if (histList) {
        histList.innerHTML = history
          .slice(0, 10)
          .map(
            (h) => `
          <div class="rounded-lg bg-forest-50 px-3 py-2">
            <div class="font-semibold">${esc(h.actionType)} (v${h.assignmentVersion})</div>
            <div class="text-forest-900/75">${
              h.giver
                ? `${esc(h.giver.fullName)}: ${esc(h.oldRecipient?.fullName || "—")} → ${esc(h.newRecipient?.fullName || "—")}`
                : esc(h.changeReason)
            }</div>
          </div>`
          )
          .join("");
      }
    }
    syncPartnerVisibilityUI();
  }

  function renderEmployeesTab() {
    const isFinalized =
      currentEvent &&
      (currentEvent.status === "FINALIZED" || currentEvent.status === "COMPLETED");

    const draftBanner = document.getElementById("draft-finalize-banner");
    if (draftBanner) {
      draftBanner.classList.toggle(
        "hidden",
        !(currentEvent && currentEvent.status === "DRAW_GENERATED")
      );
    }

    const autoBtn = document.getElementById("btn-auto-assign");
    if (autoBtn) {
      autoBtn.classList.toggle("hidden", Boolean(isFinalized));
      autoBtn.textContent =
        assignments.length > 0
          ? "Re-Shuffle Secret Partners"
          : "Auto-Assign Secret Partners";
    }

    const spinAgainBtn = document.getElementById("btn-spin-again");
    if (spinAgainBtn) {
      spinAgainBtn.classList.toggle(
        "hidden",
        !(isFinalized && assignments.length > 0)
      );
    }

    const hasPrevDraw = availableVersions.length > 1;
    const prevLabel = previousVersion
      ? `Before Partners / Undo (v${previousVersion})`
      : "Before Partners / Restore Draw";
    const restoreEmpBtn = document.getElementById("btn-restore-previous");
    if (restoreEmpBtn) {
      restoreEmpBtn.classList.toggle("hidden", !hasPrevDraw);
      restoreEmpBtn.textContent = prevLabel;
    }
    const restoreRepBtn = document.getElementById("btn-open-restore-from-report");
    if (restoreRepBtn) {
      restoreRepBtn.classList.toggle("hidden", !hasPrevDraw);
      restoreRepBtn.textContent = prevLabel;
    }

    const hasNewUnassigned =
      assignments.length > 0 && unassignedParticipants.length > 0;
    const newBanner = document.getElementById("new-unassigned-banner");
    const newBannerTxt = document.getElementById("unassigned-banner-text");
    const assignNewBannerBtn = document.getElementById("btn-assign-new-banner");
    const assignNewBarBtn = document.getElementById("btn-assign-new-bar");
    if (newBanner) newBanner.classList.toggle("hidden", !hasNewUnassigned);
    if (newBannerTxt && hasNewUnassigned) {
      const namesPreview = unassignedParticipants
        .slice(0, 4)
        .map((p) => p.fullName)
        .join(", ");
      const extra =
        unassignedParticipants.length > 4
          ? ` +${unassignedParticipants.length - 4} more`
          : "";
      newBannerTxt.innerHTML = `<strong>${unassignedParticipants.length} Newly Registered Employee(s):</strong> ${esc(namesPreview)}${esc(extra)}. Click to assign Secret Partners among them without changing any existing locked partners!`;
    }
    if (assignNewBannerBtn) {
      assignNewBannerBtn.textContent = `Assign ${unassignedParticipants.length} New Joiner(s) Only`;
    }
    if (assignNewBarBtn) {
      assignNewBarBtn.classList.toggle("hidden", !hasNewUnassigned);
      assignNewBarBtn.textContent = `Assign New Only (${unassignedParticipants.length})`;
    }

    const finBtn = document.getElementById("btn-finalize-bar");
    if (finBtn) {
      finBtn.classList.toggle(
        "hidden",
        !(
          currentEvent &&
          currentEvent.status === "DRAW_GENERATED" &&
          assignments.length > 0
        )
      );
    }

    const lockedBadge = document.getElementById("badge-finalized-locked");
    if (lockedBadge) lockedBadge.classList.toggle("hidden", !isFinalized);

    const tbody = document.getElementById("employees-table-body");
    if (tbody) {
      if (employees.length === 0) {
        tbody.innerHTML = `<tr><td colspan="${showSecretPartners ? 6 : 5}" class="px-4 py-8 text-center text-sm text-forest-900/60">No employees match your filter.</td></tr>`;
      } else {
        tbody.innerHTML = employees
          .map((emp) => {
            const beforeHtml = emp.beforeSecretPartner
              ? `<div class="mt-0.5 text-[11px] text-gold-600">Before (v${emp.beforeSecretPartner.version}): ${esc(emp.beforeSecretPartner.fullName)}</div>`
              : "";
            const partnerHtml = emp.secretPartner
              ? `<button type="button" data-edit-partner-id="${emp.id}" title="Click to edit Secret Partner" class="group text-left">
                  <div class="flex items-center gap-1.5 font-bold text-forest-900 group-hover:text-forest-700 group-hover:underline">
                    <span>${esc(emp.secretPartner.fullName)}</span>
                  </div>
                  <div class="text-[11px] text-forest-900/60">${esc(emp.secretPartner.employeeCode)} • ${esc(emp.secretPartner.batch || emp.secretPartner.department)}${emp.secretPartner.revealedAt ? " • Spun" : ""}</div>
                  ${beforeHtml}
                </button>`
              : `<span class="text-xs text-forest-900/45">Not assigned yet</span>${beforeHtml}`;

            const contactLine = [emp.phone, emp.email].filter(Boolean).join(" • ") || "—";
            const metaLine = [emp.gender, emp.designation].filter(Boolean).join(" • ") || "Participant";

            return `
              <tr class="hover:bg-forest-50/50">
                <td class="px-4 py-3 font-mono text-xs font-semibold">${esc(emp.employeeCode)}</td>
                <td class="px-4 py-3">
                  <div class="font-semibold text-forest-950">${esc(emp.fullName)}</div>
                  <div class="text-xs text-forest-900/65">${esc(contactLine)}</div>
                </td>
                <td class="px-4 py-3">
                  <div class="text-forest-950">${esc(emp.batch || emp.department)}</div>
                  <div class="text-xs text-forest-900/60">${esc(metaLine)}</div>
                </td>
                <td class="px-4 py-3 text-xs">
                  <span class="rounded-full px-2.5 py-0.5 font-semibold ${emp.isRegistered && emp.emailVerifiedAt ? "bg-forest-100 text-forest-800" : "bg-gold-100 text-gold-600"}">
                    ${emp.isRegistered ? (emp.emailVerifiedAt ? "Verified" : "Unverified") : "Allowlisted"}
                  </span>
                </td>
                <td class="col-emp-partner ${showSecretPartners ? "" : "hidden "}px-4 py-3">${partnerHtml}</td>
                <td class="px-4 py-3 text-right">
                  <div class="inline-flex items-center justify-end gap-2">
                    <button type="button" data-edit-emp-id="${emp.id}" class="rounded-lg border border-forest-900/15 px-2.5 py-1 text-xs font-semibold text-forest-900 hover:bg-forest-50">
                      Edit Details
                    </button>
                    <button type="button" data-delete-emp-id="${emp.id}" class="rounded-lg border border-crimson-600/30 bg-crimson-100 px-2.5 py-1 text-xs font-semibold text-crimson-700 transition hover:bg-crimson-100/80">
                      Delete
                    </button>
                  </div>
                </td>
              </tr>`;
          })
          .join("");

        tbody.querySelectorAll("[data-edit-partner-id]").forEach((btn) => {
          btn.addEventListener("click", () => {
            openEditPartnerModal(Number(btn.getAttribute("data-edit-partner-id")));
          });
        });

        tbody.querySelectorAll("[data-edit-emp-id]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const id = Number(btn.getAttribute("data-edit-emp-id"));
            const emp = employees.find((e) => e.id === id);
            if (emp) openEditEmployeeModal(emp);
          });
        });

        tbody.querySelectorAll("[data-delete-emp-id]").forEach((btn) => {
          btn.addEventListener("click", (e) =>
            withBusy(e.currentTarget, async () => {
              const id = Number(btn.getAttribute("data-delete-emp-id"));
              const emp = employees.find((item) => item.id === id);
              if (!emp) return;
              if (
                !window.confirm(
                  `Delete employee ${emp.fullName} (${emp.employeeCode})?`
                )
              ) {
                return;
              }
              const res = await window.kgsApiFetch(`/api/admin/employees/${emp.id}`, {
                method: "DELETE",
              });
              const data = await res.json();
              if (!res.ok) return showBanner("err", data.error || "Delete failed.");
              showBanner("ok", data.message || "Employee deleted.");
              await refreshAll();
            })
          );
        });
      }
    }
    syncPartnerVisibilityUI();

    const pageLbl = document.getElementById("emp-page-label");
    if (pageLbl) pageLbl.textContent = `Page ${empPage} of ${empTotalPages}`;
    const prevBtn = document.getElementById("btn-emp-prev");
    const nextBtn = document.getElementById("btn-emp-next");
    if (prevBtn) prevBtn.disabled = empPage <= 1;
    if (nextBtn) nextBtn.disabled = empPage >= empTotalPages;
  }

  function renderActiveTab() {
    document
      .getElementById("panel-dashboard")
      ?.classList.toggle("hidden", activeTab !== "dashboard");
    document
      .getElementById("panel-employees")
      ?.classList.toggle("hidden", activeTab !== "employees");

    const tabDash = document.getElementById("tab-dashboard");
    const tabEmp = document.getElementById("tab-employees");
    if (tabDash) {
      tabDash.className =
        "inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-bold transition " +
        (activeTab === "dashboard"
          ? "bg-gold-400 text-forest-950 shadow"
          : "text-ivory/80 hover:text-white");
    }
    if (tabEmp) {
      tabEmp.className =
        "inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-bold transition " +
        (activeTab === "employees"
          ? "bg-gold-400 text-forest-950 shadow"
          : "text-ivory/80 hover:text-white");
    }

    if (activeTab === "dashboard") renderDashboardTab();
    else renderEmployeesTab();
  }

  function openEditPartnerModal(giverId) {
    editGiverId = String(giverId);
    const modal = document.getElementById("modal-edit-partner");
    const giverSelect = document.getElementById("ep-giver-select");
    const recSelect = document.getElementById("ep-recipient-select");
    const reasonInput = document.getElementById("ep-reason");
    const previewBox = document.getElementById("ep-preview");
    const saveBtn = document.getElementById("ep-save-btn");

    const isFinalized =
      currentEvent &&
      (currentEvent.status === "FINALIZED" || currentEvent.status === "COMPLETED");

    if (giverSelect) {
      giverSelect.innerHTML = assignments
        .map(
          (a) =>
            `<option value="${a.giverId}">${esc(a.giver.fullName)} (${esc(a.giver.employeeCode)}) — Current: ${esc(a.recipient.fullName)}</option>`
        )
        .join("");
      giverSelect.value = editGiverId;
    }

    const populateRecipients = () => {
      const currentAssign = assignments.find(
        (a) => String(a.giverId) === String(editGiverId)
      );
      if (recSelect) {
        recSelect.innerHTML =
          `<option value="">-- Choose new Secret Partner --</option>` +
          eligibleParticipants
            .filter(
              (p) =>
                String(p.id) !== String(editGiverId) &&
                String(p.id) !== String(currentAssign?.recipientId)
            )
            .map(
              (p) =>
                `<option value="${p.id}">${esc(p.fullName)} (${esc(p.employeeCode)} • ${esc(p.batch || p.department)})</option>`
            )
            .join("");
      }
      if (previewBox) previewBox.classList.add("hidden");
      if (saveBtn) saveBtn.disabled = true;
    };

    populateRecipients();
    if (reasonInput) {
      reasonInput.value = isFinalized ? "Admin secret partner adjustment" : "";
      reasonInput.required = Boolean(isFinalized);
    }

    if (giverSelect) {
      giverSelect.onchange = () => {
        editGiverId = giverSelect.value;
        populateRecipients();
      };
    }

    if (recSelect) {
      recSelect.onchange = async () => {
        if (!recSelect.value || !currentEvent) return;
        const res = await window.kgsApiFetch(
          `/api/admin/events/${currentEvent.id}/assignments/preview-edit`,
          {
            method: "POST",
            body: JSON.stringify({
              giverId: Number(editGiverId),
              newRecipientId: Number(recSelect.value),
            }),
          }
        );
        const data = await res.json();
        if (previewBox) {
          previewBox.classList.remove("hidden");
          if (!data.ok) {
            previewBox.className =
              "rounded-xl border border-crimson-600/30 bg-crimson-100 p-3 text-xs text-crimson-700";
            previewBox.textContent = data.error || "Invalid reassignment.";
            if (saveBtn) saveBtn.disabled = true;
          } else {
            previewBox.className =
              "rounded-xl border border-forest-700/25 bg-forest-50 p-4 text-xs";
            previewBox.innerHTML =
              `<div class="font-bold text-forest-900">Affected Swap Preview (${esc(data.strategy)})</div><ul class="mt-2 space-y-1.5">` +
              data.affectedChanges
                .map(
                  (c) =>
                    `<li><strong>${esc(c.giverName)}</strong>: ${esc(c.oldRecipientName)} → <strong>${esc(c.newRecipientName)}</strong></li>`
                )
                .join("") +
              `</ul>`;
            if (saveBtn) saveBtn.disabled = false;
          }
        }
      };
    }

    modal?.classList.remove("hidden");
  }

  function openEditEmployeeModal(emp) {
    editingEmp = emp;
    document.getElementById("ee-title").textContent = `Edit Employee (${emp.employeeCode})`;
    document.getElementById("ee-name").value = emp.fullName;
    document.getElementById("ee-email").value = emp.email || "";
    const eePhone = document.getElementById("ee-phone");
    if (eePhone) eePhone.value = emp.phone || "";
    document.getElementById("ee-dept").value = emp.batch || emp.department || "General";
    const eeGender = document.getElementById("ee-gender");
    if (eeGender) eeGender.value = emp.gender || "";
    document.getElementById("ee-desig").value = emp.designation || "";
    document.getElementById("ee-part-status").value = emp.participationStatus;
    document.getElementById("ee-active").checked = Boolean(emp.isActive);
    document.getElementById("modal-edit-emp")?.classList.remove("hidden");
  }

  // Event bindings
  document.getElementById("tab-dashboard")?.addEventListener("click", () => {
    activeTab = "dashboard";
    renderActiveTab();
  });
  document.getElementById("tab-employees")?.addEventListener("click", () => {
    activeTab = "employees";
    renderActiveTab();
  });

  const togglePartnerColumn = () => {
    showSecretPartners = !showSecretPartners;
    renderActiveTab();
  };
  document
    .getElementById("btn-toggle-report-partners")
    ?.addEventListener("click", togglePartnerColumn);
  document
    .getElementById("btn-toggle-emp-partners")
    ?.addEventListener("click", togglePartnerColumn);

  function renderRestorePreviewRows() {
    const tbody = document.getElementById("rd-preview-body");
    const toggleBtn = document.getElementById("btn-rd-toggle-names");
    if (toggleBtn) toggleBtn.textContent = rdShowNames ? "Hide Names" : "Show Names";
    if (!tbody) return;
    if (rdPreviewRows.length === 0) {
      tbody.innerHTML = `<tr><td colspan="3" class="px-3 py-6 text-center text-forest-900/60">No assignments found for this version.</td></tr>`;
      return;
    }
    tbody.innerHTML = rdPreviewRows
      .map(
        (r) => `
        <tr>
          <td class="px-3 py-2">
            <div class="font-semibold text-forest-950">${esc(r.giver.fullName)}</div>
            <div class="text-[11px] text-forest-900/60">${esc(r.giver.employeeCode)} • ${esc(r.giver.batch)}</div>
          </td>
          <td class="px-3 py-2">
            ${
              rdShowNames
                ? `<div class="font-semibold text-gold-600">${esc(r.recipient.fullName)}</div>
                   <div class="text-[11px] text-forest-900/60">${esc(r.recipient.employeeCode)} • ${esc(r.recipient.batch)}</div>`
                : `<span class="font-mono text-forest-900/55">•••••• (Hidden)</span>`
            }
          </td>
          <td class="px-3 py-2 text-[11px]">
            ${r.revealedAt ? `<span class="font-semibold text-forest-800">Already Spun</span>` : `<span class="text-forest-900/55">Not Spun</span>`}
          </td>
        </tr>`
      )
      .join("");
  }

  async function loadRestorePreview(version) {
    if (!currentEvent || !version) return;
    const res = await window.kgsApiFetch(
      `/api/admin/events/${currentEvent.id}/assignments?version=${encodeURIComponent(version)}`
    );
    if (res.ok) {
      const data = await res.json();
      rdPreviewRows = data.previewAssignments || [];
      renderRestorePreviewRows();
    }
  }

  async function openRestoreDrawModal() {
    if (!currentEvent || availableVersions.length <= 1) return;
    const sel = document.getElementById("rd-version-select");
    const resetBox = document.getElementById("rd-reset-spins");
    const confirmBtn = document.getElementById("btn-confirm-restore-draw");
    if (resetBox) resetBox.checked = false;

    const restorable = availableVersions.filter((v) => !v.isCurrent);
    if (sel) {
      sel.innerHTML = restorable
        .map(
          (v) =>
            `<option value="${v.version}">Draw v${v.version} (${v.count} pairs • ${v.spunCount} spun)</option>`
        )
        .join("");
      const defaultVer = previousVersion || restorable[0]?.version;
      if (defaultVer) sel.value = String(defaultVer);
      if (confirmBtn) confirmBtn.textContent = `Restore Draw v${sel.value}`;
    }

    document.getElementById("modal-restore-draw")?.classList.remove("hidden");
    if (sel?.value) await loadRestorePreview(sel.value);
  }

  document
    .getElementById("btn-restore-previous")
    ?.addEventListener("click", openRestoreDrawModal);
  document
    .getElementById("btn-open-restore-from-report")
    ?.addEventListener("click", openRestoreDrawModal);
  document.getElementById("btn-rd-toggle-names")?.addEventListener("click", () => {
    rdShowNames = !rdShowNames;
    renderRestorePreviewRows();
  });
  document.getElementById("rd-version-select")?.addEventListener("change", async (e) => {
    const ver = e.target.value;
    const confirmBtn = document.getElementById("btn-confirm-restore-draw");
    if (confirmBtn) confirmBtn.textContent = `Restore Draw v${ver}`;
    await loadRestorePreview(ver);
  });
  document.getElementById("btn-cancel-restore-draw")?.addEventListener("click", () => {
    document.getElementById("modal-restore-draw")?.classList.add("hidden");
  });
  document.getElementById("btn-confirm-restore-draw")?.addEventListener("click", (e) =>
    withBusy(e.currentTarget, async () => {
      if (!currentEvent) return;
      const version = Number(document.getElementById("rd-version-select")?.value);
      const resetSpins = Boolean(document.getElementById("rd-reset-spins")?.checked);
      const res = await window.kgsApiFetch(
        `/api/admin/events/${currentEvent.id}/restore-draw`,
        {
          method: "POST",
          body: JSON.stringify({ version, resetSpins }),
        }
      );
      const data = await res.json();
      if (!res.ok) return showBanner("err", data.error || "Failed to restore draw.");
      document.getElementById("modal-restore-draw")?.classList.add("hidden");
      showBanner("ok", data.message);
      await refreshAll();
    })
  );

  const runAssignNewOnly = (e) =>
    withBusy(e.currentTarget, async () => {
      if (!currentEvent) return;
      const res = await window.kgsApiFetch(
        `/api/admin/events/${currentEvent.id}/assign-new`,
        { method: "POST", body: JSON.stringify({}) }
      );
      const data = await res.json();
      if (!res.ok) return showBanner("err", data.error || "Assigning new employees failed.");
      showBanner("ok", data.message);
      await refreshAll();
    });
  document
    .getElementById("btn-assign-new-banner")
    ?.addEventListener("click", runAssignNewOnly);
  document
    .getElementById("btn-assign-new-bar")
    ?.addEventListener("click", runAssignNewOnly);

  document.getElementById("btn-admin-logout")?.addEventListener("click", async () => {
    await window.kgsApiFetch("/api/auth/logout", { method: "POST" });
    window.location.href = "/admin/login";
  });

  document.getElementById("btn-auto-assign")?.addEventListener("click", (e) =>
    withBusy(e.currentTarget, async () => {
      if (!currentEvent) return;
      const res = await window.kgsApiFetch(
        `/api/admin/events/${currentEvent.id}/generate`,
        { method: "POST", body: JSON.stringify({ autoClose: true }) }
      );
      const data = await res.json();
      if (!res.ok) return showBanner("err", data.error || "Auto-assign failed.");
      showBanner("ok", data.message);
      await refreshAll();
    })
  );

  document.getElementById("btn-spin-again")?.addEventListener("click", (e) =>
    withBusy(e.currentTarget, async () => {
      if (!currentEvent) return;
      const res = await window.kgsApiFetch(
        `/api/admin/events/${currentEvent.id}/reset-spins`,
        { method: "POST", body: JSON.stringify({}) }
      );
      const data = await res.json();
      if (!res.ok) return showBanner("err", data.error || "Spin Again failed.");
      showBanner("ok", data.message);
      await refreshAll();
    })
  );

  async function updateSpinnerMode(mode, unlockOverride) {
    if (!currentEvent) return;
    const inputVal = document.getElementById("spinner-unlock-input")?.value;
    const res = await window.kgsApiFetch(`/api/admin/events/${currentEvent.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        spinnerMode: mode,
        spinnerUnlockAt:
          mode === "SCHEDULED"
            ? unlockOverride ||
              (inputVal
                ? new Date(inputVal).toISOString()
                : new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString())
            : currentEvent.spinnerUnlockAt,
      }),
    });
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "Failed to update spinner.");
    showBanner("ok", `Employee spinner updated: ${SPINNER_LABELS[mode]}.`);
    await refreshAll();
  }

  document
    .getElementById("btn-spin-activate-now")
    ?.addEventListener("click", () => updateSpinnerMode("ACTIVE_NOW"));
  document
    .getElementById("btn-spin-lock")
    ?.addEventListener("click", () => updateSpinnerMode("LOCKED"));
  document
    .getElementById("btn-spin-next-day")
    ?.addEventListener("click", () => {
      const nextDay = new Date(Date.now() + 24 * 60 * 60 * 1000);
      const inp = document.getElementById("spinner-unlock-input");
      if (inp) inp.value = toDatetimeLocalValue(nextDay.toISOString());
      updateSpinnerMode("SCHEDULED", nextDay.toISOString());
    });
  document
    .getElementById("btn-spin-save-schedule")
    ?.addEventListener("click", () => updateSpinnerMode("SCHEDULED"));

  document.getElementById("btn-send-emails")?.addEventListener("click", async () => {
    if (!currentEvent) return;
    const res = await window.kgsApiFetch(
      `/api/admin/events/${currentEvent.id}/send-emails`,
      { method: "POST", body: JSON.stringify({ mode: "all" }) }
    );
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "Email dispatch failed.");
    showBanner("ok", data.message);
    await refreshAll();
  });

  document.getElementById("btn-retry-emails")?.addEventListener("click", async () => {
    if (!currentEvent) return;
    const res = await window.kgsApiFetch(
      `/api/admin/events/${currentEvent.id}/send-emails`,
      { method: "POST", body: JSON.stringify({ mode: "retry_failed" }) }
    );
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "Retry failed.");
    showBanner("ok", data.message);
    await refreshAll();
  });

  document.getElementById("btn-toggle-ev-settings")?.addEventListener("click", () => {
    document.getElementById("event-settings-card")?.classList.toggle("hidden");
  });
  document.getElementById("btn-close-ev-settings")?.addEventListener("click", () => {
    document.getElementById("event-settings-card")?.classList.add("hidden");
  });

  document.getElementById("form-event-settings")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!currentEvent) return;
    const res = await window.kgsApiFetch(`/api/admin/events/${currentEvent.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        eventName: document.getElementById("ev-name").value,
        venue: document.getElementById("ev-venue").value,
        budgetGuidance: document.getElementById("ev-budget").value,
        coordinatorContact: document.getElementById("ev-contact").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "Failed to save event.");
    document.getElementById("event-settings-card")?.classList.add("hidden");
    showBanner("ok", "Event details saved.");
    await refreshAll();
  });

  const openFinalizeModal = () => {
    document.getElementById("fin-elig-count").textContent =
      eligibleParticipants.length;
    document.getElementById("fin-assign-count").textContent = assignments.length;
    document.getElementById("fin-self-check").textContent =
      validation?.checks?.noSelfAssignments ? "Passed" : "Failed";
    document.getElementById("fin-dup-check").textContent =
      validation?.checks?.noDuplicateRecipients ? "Passed" : "Failed";
    document.getElementById("modal-finalize")?.classList.remove("hidden");
  };
  document.getElementById("btn-finalize-bar")?.addEventListener("click", openFinalizeModal);
  document
    .getElementById("btn-finalize-banner")
    ?.addEventListener("click", openFinalizeModal);
  document.getElementById("btn-cancel-finalize")?.addEventListener("click", () => {
    document.getElementById("modal-finalize")?.classList.add("hidden");
  });
  document.getElementById("btn-confirm-finalize")?.addEventListener("click", async () => {
    if (!currentEvent) return;
    const res = await window.kgsApiFetch(
      `/api/admin/events/${currentEvent.id}/finalize`,
      { method: "POST" }
    );
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "Finalization failed.");
    document.getElementById("modal-finalize")?.classList.add("hidden");
    showBanner("ok", data.message);
    await refreshAll();
  });

  document.getElementById("form-edit-partner")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!currentEvent || !editGiverId) return;
    const newRecipientId = document.getElementById("ep-recipient-select").value;
    const reason = document.getElementById("ep-reason").value;
    const res = await window.kgsApiFetch(
      `/api/admin/events/${currentEvent.id}/assignments/${editGiverId}`,
      {
        method: "PATCH",
        body: JSON.stringify({ newRecipientId: Number(newRecipientId), reason }),
      }
    );
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "Failed to update partner.");
    document.getElementById("modal-edit-partner")?.classList.add("hidden");
    showBanner("ok", data.message);
    await refreshAll();
  });
  document.getElementById("ep-cancel-btn")?.addEventListener("click", () => {
    document.getElementById("modal-edit-partner")?.classList.add("hidden");
  });

  document.getElementById("btn-open-add-emp")?.addEventListener("click", () => {
    document.getElementById("modal-add-emp")?.classList.remove("hidden");
  });
  document.getElementById("btn-cancel-add-emp")?.addEventListener("click", () => {
    document.getElementById("modal-add-emp")?.classList.add("hidden");
  });
  document.getElementById("form-add-emp")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await window.kgsApiFetch("/api/admin/employees", {
      method: "POST",
      body: JSON.stringify({
        employeeCode: document.getElementById("ae-code").value,
        fullName: document.getElementById("ae-name").value,
        email: document.getElementById("ae-email").value,
        phone: document.getElementById("ae-phone").value,
        batch: document.getElementById("ae-dept").value,
        department: document.getElementById("ae-dept").value,
        gender: document.getElementById("ae-gender")?.value || "",
        designation: document.getElementById("ae-desig").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "Failed to add employee.");
    document.getElementById("modal-add-emp")?.classList.add("hidden");
    e.target.reset();
    showBanner("ok", "Employee added to approved list.");
    await refreshAll();
  });

  document.getElementById("btn-open-import-csv")?.addEventListener("click", () => {
    document.getElementById("modal-import-csv")?.classList.remove("hidden");
  });
  document.getElementById("btn-clear-all-emp")?.addEventListener("click", (e) =>
    withBusy(e.currentTarget, async () => {
      if (
        !window.confirm(
          "Delete ALL employees, secret partner pairs, and reset the event to Registration Open?"
        )
      ) {
        return;
      }
      const res = await window.kgsApiFetch("/api/admin/employees/clear-all", {
        method: "POST",
      });
      const data = await res.json();
      if (!res.ok) return showBanner("err", data.error || "Failed to clear employees.");
      showBanner("ok", data.message || "All employee data cleared.");
      await refreshAll();
    })
  );
  document.getElementById("btn-cancel-import-csv")?.addEventListener("click", () => {
    document.getElementById("modal-import-csv")?.classList.add("hidden");
  });
  document.getElementById("form-import-csv")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await window.kgsApiFetch("/api/admin/employees/import", {
      method: "POST",
      body: JSON.stringify({
        csvText: document.getElementById("csv-import-text").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "CSV import failed.");
    document.getElementById("modal-import-csv")?.classList.add("hidden");
    showBanner(
      "ok",
      `Imported ${data.imported} employee(s), skipped ${data.skipped} duplicate(s).`
    );
    await refreshAll();
  });

  document.getElementById("btn-cancel-edit-emp")?.addEventListener("click", () => {
    document.getElementById("modal-edit-emp")?.classList.add("hidden");
  });
  document.getElementById("btn-delete-emp")?.addEventListener("click", (e) =>
    withBusy(e.currentTarget, async () => {
      if (!editingEmp) return;
      if (!window.confirm(`Delete employee ${editingEmp.fullName} (${editingEmp.employeeCode})?`)) {
        return;
      }
      const res = await window.kgsApiFetch(`/api/admin/employees/${editingEmp.id}`, {
        method: "DELETE",
      });
      const data = await res.json();
      if (!res.ok) return showBanner("err", data.error || "Delete failed.");
      document.getElementById("modal-edit-emp")?.classList.add("hidden");
      showBanner("ok", data.message || "Employee deleted.");
      await refreshAll();
    })
  );
  document.getElementById("form-edit-emp")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!editingEmp) return;
    const partStatus = document.getElementById("ee-part-status").value;
    const res = await window.kgsApiFetch(`/api/admin/employees/${editingEmp.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        fullName: document.getElementById("ee-name").value,
        email: document.getElementById("ee-email").value,
        phone: document.getElementById("ee-phone")?.value ?? "",
        batch: document.getElementById("ee-dept").value,
        department: document.getElementById("ee-dept").value,
        gender: document.getElementById("ee-gender")?.value ?? "",
        designation: document.getElementById("ee-desig").value,
        isActive: document.getElementById("ee-active").checked,
        participationStatus:
          partStatus !== "NOT_ENROLLED" ? partStatus : undefined,
      }),
    });
    const data = await res.json();
    if (!res.ok) return showBanner("err", data.error || "Update failed.");
    document.getElementById("modal-edit-emp")?.classList.add("hidden");
    showBanner("ok", "Employee record updated.");
    await refreshAll();
  });

  ["emp-search", "emp-dept", "emp-status"].forEach((id) => {
    document.getElementById(id)?.addEventListener("input", async () => {
      empPage = 1;
      await loadEmployees();
      renderEmployeesTab();
    });
  });
  document.getElementById("btn-emp-prev")?.addEventListener("click", async () => {
    if (empPage > 1) {
      empPage--;
      await loadEmployees();
      renderEmployeesTab();
    }
  });
  document.getElementById("btn-emp-next")?.addEventListener("click", async () => {
    if (empPage < empTotalPages) {
      empPage++;
      await loadEmployees();
      renderEmployeesTab();
    }
  });

  refreshAll();
})();
