(() => {
  const STORAGE_KEY = "belegflow_ai_settings_v1";

  const state = {
    samples: [],
    invoices: [],
    currentWarnings: [],
    currentRecommendedStatus: "Geprüft",
    currentExtractionMode: "Smart Demo Mode",
    hasExtractedResult: false,
    selectedFile: null,
    statusFilter: "",
    searchQuery: "",
    envKeys: { openai: false, gemini: false },
    settings: {
      provider: "auto",
      openaiKey: "",
      geminiKey: "",
    },
  };

  // DOM Elements
  const el = {
    engineStatusPill: document.getElementById("engineStatusPill"),
    engineStatusText: document.getElementById("engineStatusText"),
    openSettingsBtn: document.getElementById("openSettingsBtn"),
    exportCsvTopBtn: document.getElementById("exportCsvTopBtn"),
    exportCsvTableBtn: document.getElementById("exportCsvTableBtn"),

    kpiTotalBrutto: document.getElementById("kpiTotalBrutto"),
    kpiTotalNetto: document.getElementById("kpiTotalNetto"),
    kpiChecked: document.getElementById("kpiChecked"),
    kpiTotalCount: document.getElementById("kpiTotalCount"),
    kpiApproved: document.getElementById("kpiApproved"),
    kpiWarnings: document.getElementById("kpiWarnings"),
    kpiClarification: document.getElementById("kpiClarification"),
    kpiWarningCard: document.getElementById("kpiWarningCard"),

    samplesRow: document.getElementById("samplesRow"),
    dropZone: document.getElementById("dropZone"),
    fileInput: document.getElementById("fileInput"),
    uploadedFileBadge: document.getElementById("uploadedFileBadge"),
    rawInvoiceText: document.getElementById("rawInvoiceText"),
    analyzeBtn: document.getElementById("analyzeBtn"),
    clearInputBtn: document.getElementById("clearInputBtn"),

    resultModeBadge: document.getElementById("resultModeBadge"),
    validationBanner: document.getElementById("validationBanner"),
    revalidateBtn: document.getElementById("revalidateBtn"),
    toggleJsonBtn: document.getElementById("toggleJsonBtn"),
    saveInvoiceBtn: document.getElementById("saveInvoiceBtn"),
    jsonPreview: document.getElementById("jsonPreview"),

    fRechnungsnummer: document.getElementById("fRechnungsnummer"),
    fDatum: document.getElementById("fDatum"),
    fLieferant: document.getElementById("fLieferant"),
    fIban: document.getElementById("fIban"),
    fNetto: document.getElementById("fNetto"),
    fMwstSatz: document.getElementById("fMwstSatz"),
    fMwstBetrag: document.getElementById("fMwstBetrag"),
    fBrutto: document.getElementById("fBrutto"),
    fZahlungsziel: document.getElementById("fZahlungsziel"),
    fKategorie: document.getElementById("fKategorie"),

    searchInput: document.getElementById("searchInput"),
    statusFilterPills: document.getElementById("statusFilterPills"),
    invoicesTableBody: document.getElementById("invoicesTableBody"),
    emptyTableState: document.getElementById("emptyTableState"),

    settingsModal: document.getElementById("settingsModal"),
    closeSettingsBtn: document.getElementById("closeSettingsBtn"),
    settingProvider: document.getElementById("settingProvider"),
    settingOpenaiKey: document.getElementById("settingOpenaiKey"),
    settingGeminiKey: document.getElementById("settingGeminiKey"),
    clearKeysBtn: document.getElementById("clearKeysBtn"),
    saveSettingsBtn: document.getElementById("saveSettingsBtn"),

    detailModal: document.getElementById("detailModal"),
    detailTitle: document.getElementById("detailTitle"),
    detailSubtitle: document.getElementById("detailSubtitle"),
    detailBody: document.getElementById("detailBody"),
    closeDetailBtn: document.getElementById("closeDetailBtn"),
    closeDetailFooterBtn: document.getElementById("closeDetailFooterBtn"),

    toastContainer: document.getElementById("toastContainer"),
  };

  function formatEUR(amount) {
    return new Intl.NumberFormat("de-DE", {
      style: "currency",
      currency: "EUR",
    }).format(Number(amount || 0));
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(message, type = "info") {
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    el.toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3600);
  }

  function loadSettings() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      state.settings = {
        provider: saved.provider || "auto",
        openaiKey: saved.openaiKey || "",
        geminiKey: saved.geminiKey || "",
      };
    } catch {
      // ignore storage errors
    }
    syncSettingsUI();
  }

  function syncSettingsUI() {
    el.settingProvider.value = state.settings.provider;
    el.settingOpenaiKey.value = state.settings.openaiKey;
    el.settingGeminiKey.value = state.settings.geminiKey;

    const hasOpenai = Boolean(state.settings.openaiKey.trim() || state.envKeys.openai);
    const hasGemini = Boolean(state.settings.geminiKey.trim() || state.envKeys.gemini);
    const p = state.settings.provider;

    let label = "Smart Demo Mode";
    let isLive = false;

    if (p === "openai" && hasOpenai) {
      label = "Live AI (OpenAI)";
      isLive = true;
    } else if (p === "gemini" && hasGemini) {
      label = "Live AI (Gemini)";
      isLive = true;
    } else if (p === "auto") {
      if (hasOpenai) {
        label = "Live AI (OpenAI)";
        isLive = true;
      } else if (hasGemini) {
        label = "Live AI (Gemini)";
        isLive = true;
      }
    }

    el.engineStatusText.textContent = label;
    el.engineStatusPill.classList.toggle("live", isLive);
  }

  function getFormFieldsPayload() {
    return {
      Rechnungsnummer: el.fRechnungsnummer.value.trim(),
      Datum: el.fDatum.value.trim(),
      Lieferant: el.fLieferant.value.trim(),
      IBAN: el.fIban.value.trim(),
      Nettobetrag: Number(el.fNetto.value || 0),
      MwSt_Satz: Number(el.fMwstSatz.value || 0),
      MwSt_Betrag: Number(el.fMwstBetrag.value || 0),
      Bruttobetrag: Number(el.fBrutto.value || 0),
      Zahlungsziel: el.fZahlungsziel.value.trim(),
      Kategorie: el.fKategorie.value || "Sonstiges",
    };
  }

  function populateFormFields(fields) {
    el.fRechnungsnummer.value = fields.Rechnungsnummer || "";
    el.fDatum.value = fields.Datum || "";
    el.fLieferant.value = fields.Lieferant || "";
    el.fIban.value = fields.IBAN || "";
    el.fNetto.value = fields.Nettobetrag ?? "";
    el.fMwstSatz.value = fields.MwSt_Satz ?? 19;
    el.fMwstBetrag.value = fields.MwSt_Betrag ?? "";
    el.fBrutto.value = fields.Bruttobetrag ?? "";
    el.fZahlungsziel.value = fields.Zahlungsziel || "";

    const cat = fields.Kategorie || "Sonstiges";
    const exists = Array.from(el.fKategorie.options).some((opt) => opt.value === cat);
    if (!exists && cat) {
      const opt = document.createElement("option");
      opt.value = cat;
      opt.textContent = cat;
      el.fKategorie.appendChild(opt);
    }
    el.fKategorie.value = cat;
    updateJsonPreview();
  }

  function updateJsonPreview() {
    const payload = getFormFieldsPayload();
    el.jsonPreview.textContent = JSON.stringify(payload, null, 2);
  }

  function renderValidationBanner(warnings, modeLabel = null) {
    state.currentWarnings = warnings || [];
    state.currentRecommendedStatus = state.currentWarnings.length > 0 ? "Klärungsbedarf" : "Geprüft";

    if (modeLabel) {
      el.resultModeBadge.textContent = modeLabel;
      el.resultModeBadge.className = `badge ${
        modeLabel.startsWith("Live AI") ? "badge-Freigegeben" : "badge-ok"
      }`;
    }

    if (!state.hasExtractedResult) {
      el.validationBanner.className = "validation-banner validation-idle";
      el.validationBanner.innerHTML = `
        <div class="validation-title">Noch kein Beleg analysiert</div>
        <div class="validation-sub">Laden Sie ein Beispiel oder analysieren Sie einen Beleg auf der linken Seite.</div>
      `;
      return;
    }

    if (state.currentWarnings.length === 0) {
      el.validationBanner.className = "validation-banner validation-ok";
      el.validationBanner.innerHTML = `
        <div class="validation-title">Alle Geschäftsregeln bestanden</div>
        <div class="validation-sub">Netto + MwSt. = Brutto, IBAN-Prüfung und Duplikatskontrolle ohne Beanstandung. Empfohlener Status: <strong>Geprüft</strong>.</div>
      `;
    } else {
      const items = state.currentWarnings.map((w) => `<li>${escapeHtml(w)}</li>`).join("");
      el.validationBanner.className = "validation-banner validation-warn";
      el.validationBanner.innerHTML = `
        <div class="validation-title">${state.currentWarnings.length} Prüfwarnung(en) erkannt – Status: Klärungsbedarf</div>
        <ul class="validation-list">${items}</ul>
      `;
    }
  }

  async function fetchHealth() {
    try {
      const res = await fetch("/api/health");
      if (res.ok) {
        const data = await res.json();
        state.envKeys = data.env_keys || { openai: false, gemini: false };
        syncSettingsUI();
      }
    } catch {
      // ignore
    }
  }

  async function fetchSamples() {
    const res = await fetch("/api/samples");
    const data = await res.json();
    state.samples = data.samples || [];
    el.samplesRow.innerHTML = state.samples
      .map(
        (s) => `
        <button class="sample-btn" data-sample-id="${escapeHtml(s.id)}" type="button" title="${escapeHtml(s.description)}">
          <div class="sample-btn-top">
            <span>${escapeHtml(s.label)}</span>
            <span class="badge ${s.badge === "Warnung" ? "badge-warn" : "badge-ok"}">${escapeHtml(s.badge)}</span>
          </div>
          <div class="sample-btn-sub">${escapeHtml(s.description)}</div>
        </button>
      `
      )
      .join("");

    el.samplesRow.querySelectorAll(".sample-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sample = state.samples.find((s) => s.id === btn.dataset.sampleId);
        if (!sample) return;
        clearUploadedFile();
        el.rawInvoiceText.value = sample.text;
        showToast(`Beispiel „${sample.label}“ geladen. Analyse wird gestartet...`, "info");
        analyzeCurrentInput();
      });
    });
  }

  function clearUploadedFile() {
    state.selectedFile = null;
    el.fileInput.value = "";
    el.uploadedFileBadge.classList.add("hidden");
    el.uploadedFileBadge.textContent = "";
  }

  function handleSelectedFile(file) {
    if (!file) return;
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".txt")) {
      showToast("Bitte nur .pdf oder .txt Dateien auswählen.", "error");
      return;
    }
    state.selectedFile = file;
    el.uploadedFileBadge.textContent = `Ausgewählt: ${file.name} (${Math.max(1, Math.round(file.size / 1024))} KB)`;
    el.uploadedFileBadge.classList.remove("hidden");
    showToast(`Datei „${file.name}“ bereit zur Analyse.`, "info");
  }

  async function analyzeCurrentInput() {
    const rawText = el.rawInvoiceText.value.trim();
    if (!state.selectedFile && rawText.length < 5) {
      showToast("Bitte eine Datei auswählen oder Rechnungstext einfügen.", "warning");
      return;
    }

    el.analyzeBtn.disabled = true;
    const origText = el.analyzeBtn.innerHTML;
    el.analyzeBtn.textContent = "Analysiere Beleg...";

    try {
      let res;
      if (state.selectedFile) {
        const formData = new FormData();
        formData.append("file", state.selectedFile);
        formData.append("provider", state.settings.provider);
        if (state.settings.openaiKey.trim()) {
          formData.append("openai_api_key", state.settings.openaiKey.trim());
        }
        if (state.settings.geminiKey.trim()) {
          formData.append("gemini_api_key", state.settings.geminiKey.trim());
        }
        res = await fetch("/api/extract-file", { method: "POST", body: formData });
      } else {
        res = await fetch("/api/extract", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text: rawText,
            provider: state.settings.provider,
            openai_api_key: state.settings.openaiKey.trim() || null,
            gemini_api_key: state.settings.geminiKey.trim() || null,
          }),
        });
      }

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Analyse fehlgeschlagen.");
      }

      if (data.raw_text && !rawText) {
        el.rawInvoiceText.value = data.raw_text;
      }

      state.hasExtractedResult = true;
      state.currentExtractionMode = data.extraction_mode || "Smart Demo Mode";
      populateFormFields(data.fields || {});
      renderValidationBanner(data.warnings || [], state.currentExtractionMode);
      el.saveInvoiceBtn.disabled = false;

      if ((data.warnings || []).length > 0) {
        showToast("Beleg extrahiert – Prüfwarnungen erkannt!", "warning");
      } else {
        showToast("Beleg erfolgreich extrahiert & validiert.", "success");
      }
    } catch (err) {
      showToast(err.message || "Fehler bei der Beleg-Analyse.", "error");
    } finally {
      el.analyzeBtn.disabled = false;
      el.analyzeBtn.innerHTML = origText;
    }
  }

  async function revalidateFields() {
    const payload = getFormFieldsPayload();
    try {
      const res = await fetch("/api/validate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Validierung fehlgeschlagen.");
      state.hasExtractedResult = true;
      el.saveInvoiceBtn.disabled = false;
      updateJsonPreview();
      renderValidationBanner(data.warnings || [], state.currentExtractionMode);
      showToast("Geschäftsregeln aktualisiert.", "info");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function saveCurrentInvoice() {
    const payload = {
      ...getFormFieldsPayload(),
      extraction_mode: state.currentExtractionMode,
      raw_text: el.rawInvoiceText.value.trim(),
    };
    el.saveInvoiceBtn.disabled = true;
    try {
      const res = await fetch("/api/invoices", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Speichern fehlgeschlagen.");
      showToast(`Beleg ${data.invoice.rechnungsnummer || ""} gespeichert.`, "success");
      await loadInvoices();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      el.saveInvoiceBtn.disabled = false;
    }
  }

  function updateKPIs(kpis) {
    el.kpiTotalBrutto.textContent = formatEUR(kpis.total_brutto);
    el.kpiTotalNetto.textContent = `Netto: ${formatEUR(kpis.total_netto)}`;
    el.kpiChecked.textContent = String(kpis.checked_count ?? 0);
    el.kpiTotalCount.textContent = `von ${kpis.total_invoices ?? 0} gespeicherten Belegen`;
    el.kpiApproved.textContent = String(kpis.approved_count ?? 0);
    el.kpiWarnings.textContent = String(kpis.warning_count ?? 0);
    el.kpiClarification.textContent = `${kpis.clarification_count ?? 0} Belege mit Klärungsbedarf`;
    el.kpiWarningCard.classList.toggle("has-warnings", (kpis.warning_count || 0) > 0);
  }

  async function loadInvoices() {
    const params = new URLSearchParams();
    if (state.statusFilter) params.set("status", state.statusFilter);
    if (state.searchQuery) params.set("search", state.searchQuery);

    const res = await fetch(`/api/invoices?${params.toString()}`);
    const data = await res.json();
    state.invoices = data.invoices || [];
    updateKPIs(data.kpis || {});
    renderInvoicesTable();
  }

  function renderInvoicesTable() {
    if (state.invoices.length === 0) {
      el.invoicesTableBody.innerHTML = "";
      el.emptyTableState.classList.remove("hidden");
      return;
    }
    el.emptyTableState.classList.add("hidden");

    el.invoicesTableBody.innerHTML = state.invoices
      .map((inv) => {
        const warnings = inv.warnings || [];
        const warningHtml =
          warnings.length === 0
            ? `<span class="badge badge-ok">Ohne Befund</span>`
            : `<button class="badge badge-danger" style="cursor:pointer" data-detail-id="${inv.id}" title="${escapeHtml(warnings.join(" | "))}">
                 ${warnings.length} Warnung${warnings.length > 1 ? "en" : ""}
               </button>`;

        return `
          <tr>
            <td>
              <div class="cell-primary">${escapeHtml(inv.rechnungsnummer || "—")}</div>
              <div class="cell-sub">${escapeHtml(inv.datum || "Kein Datum")}</div>
            </td>
            <td>
              <div class="cell-primary">${escapeHtml(inv.lieferant || "Unbekannt")}</div>
              <div class="cell-sub">${escapeHtml(inv.kategorie || "Sonstiges")}</div>
            </td>
            <td class="mono-cell">
              <div>${escapeHtml(inv.iban || "—")}</div>
              <div class="cell-sub">${escapeHtml(inv.zahlungsziel || "")}</div>
            </td>
            <td class="num-col">${formatEUR(inv.nettobetrag)}</td>
            <td class="num-col">
              <div>${formatEUR(inv.mwst_betrag)}</div>
              <div class="cell-sub">${Number(inv.mwst_satz || 0)}%</div>
            </td>
            <td class="num-col"><strong>${formatEUR(inv.bruttobetrag)}</strong></td>
            <td>
              <select class="status-select status-${escapeHtml(inv.status)}" data-status-id="${inv.id}" aria-label="Status ändern">
                <option value="Geprüft" ${inv.status === "Geprüft" ? "selected" : ""}>Geprüft</option>
                <option value="Freigegeben" ${inv.status === "Freigegeben" ? "selected" : ""}>Freigegeben</option>
                <option value="Klärungsbedarf" ${inv.status === "Klärungsbedarf" ? "selected" : ""}>Klärungsbedarf</option>
              </select>
            </td>
            <td>${warningHtml}</td>
            <td class="actions-col">
              <button class="icon-action" data-detail-id="${inv.id}" type="button" title="Details anzeigen" aria-label="Details">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path>
                  <circle cx="12" cy="12" r="3"></circle>
                </svg>
              </button>
              <button class="icon-action delete" data-delete-id="${inv.id}" type="button" title="Beleg löschen" aria-label="Löschen">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="3 6 5 6 21 6"></polyline>
                  <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path>
                  <path d="M10 11v6"></path>
                  <path d="M14 11v6"></path>
                </svg>
              </button>
            </td>
          </tr>
        `;
      })
      .join("");

    el.invoicesTableBody.querySelectorAll(".status-select").forEach((sel) => {
      sel.addEventListener("change", async (e) => {
        const id = Number(sel.dataset.statusId);
        const newStatus = e.target.value;
        try {
          const res = await fetch(`/api/invoices/${id}/status`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: newStatus }),
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || "Status-Update fehlgeschlagen.");
          showToast(`Status auf „${newStatus}“ aktualisiert.`, "success");
          await loadInvoices();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    el.invoicesTableBody.querySelectorAll("[data-detail-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const inv = state.invoices.find((i) => i.id === Number(btn.dataset.detailId));
        if (inv) openDetailModal(inv);
      });
    });

    el.invoicesTableBody.querySelectorAll("[data-delete-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.deleteId);
        const res = await fetch(`/api/invoices/${id}`, { method: "DELETE" });
        if (res.ok) {
          showToast("Beleg aus Datenbank entfernt.", "info");
          await loadInvoices();
        }
      });
    });
  }

  function openDetailModal(inv) {
    el.detailTitle.textContent = `Beleg ${inv.rechnungsnummer || "#" + inv.id}`;
    el.detailSubtitle.textContent = `${inv.lieferant || "Unbekannt"} · ${inv.extraction_mode || "Smart Demo Mode"}`;

    const warnings = inv.warnings || [];
    const warningSection =
      warnings.length > 0
        ? `<div class="validation-banner validation-warn">
             <div class="validation-title">Erkannte Prüfhinweise</div>
             <ul class="validation-list">${warnings.map((w) => `<li>${escapeHtml(w)}</li>`).join("")}</ul>
           </div>`
        : `<div class="validation-banner validation-ok">
             <div class="validation-title">Alle automatischen Geschäftsregeln erfüllt</div>
           </div>`;

    el.detailBody.innerHTML = `
      ${warningSection}
      <div class="detail-grid">
        <div class="detail-item"><div class="detail-item-label">Rechnungsnummer</div><div class="detail-item-val">${escapeHtml(inv.rechnungsnummer || "—")}</div></div>
        <div class="detail-item"><div class="detail-item-label">Datum</div><div class="detail-item-val">${escapeHtml(inv.datum || "—")}</div></div>
        <div class="detail-item"><div class="detail-item-label">Lieferant</div><div class="detail-item-val">${escapeHtml(inv.lieferant || "—")}</div></div>
        <div class="detail-item"><div class="detail-item-label">Kategorie</div><div class="detail-item-val">${escapeHtml(inv.kategorie || "—")}</div></div>
        <div class="detail-item"><div class="detail-item-label">IBAN</div><div class="detail-item-val mono-cell">${escapeHtml(inv.iban || "—")}</div></div>
        <div class="detail-item"><div class="detail-item-label">Zahlungsziel</div><div class="detail-item-val">${escapeHtml(inv.zahlungsziel || "—")}</div></div>
        <div class="detail-item"><div class="detail-item-label">Nettobetrag</div><div class="detail-item-val">${formatEUR(inv.nettobetrag)}</div></div>
        <div class="detail-item"><div class="detail-item-label">MwSt. (${Number(inv.mwst_satz || 0)}%)</div><div class="detail-item-val">${formatEUR(inv.mwst_betrag)}</div></div>
        <div class="detail-item"><div class="detail-item-label">Bruttobetrag</div><div class="detail-item-val">${formatEUR(inv.bruttobetrag)}</div></div>
        <div class="detail-item"><div class="detail-item-label">Status</div><div class="detail-item-val">${escapeHtml(inv.status)}</div></div>
      </div>
      <div class="form-group">
        <label>Originaler Belegtext</label>
        <textarea rows="8" readonly>${escapeHtml(inv.raw_text || "Kein Rohtext gespeichert.")}</textarea>
      </div>
    `;
    el.detailModal.classList.remove("hidden");
  }

  function exportDatevCsv() {
    const params = new URLSearchParams();
    if (state.statusFilter) params.set("status", state.statusFilter);
    const url = `/api/export/csv${params.toString() ? "?" + params.toString() : ""}`;
    window.location.href = url;
    showToast("DATEV-CSV-Export gestartet.", "success");
  }

  function bindEvents() {
    // Drag & Drop + File Input
    el.dropZone.addEventListener("click", () => el.fileInput.click());
    el.dropZone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        el.fileInput.click();
      }
    });
    el.fileInput.addEventListener("change", (e) => {
      handleSelectedFile(e.target.files[0]);
    });
    ["dragenter", "dragover"].forEach((evt) => {
      el.dropZone.addEventListener(evt, (e) => {
        e.preventDefault();
        el.dropZone.classList.add("drag-over");
      });
    });
    ["dragleave", "drop"].forEach((evt) => {
      el.dropZone.addEventListener(evt, (e) => {
        e.preventDefault();
        el.dropZone.classList.remove("drag-over");
      });
    });
    el.dropZone.addEventListener("drop", (e) => {
      const file = e.dataTransfer?.files?.[0];
      if (file) handleSelectedFile(file);
    });

    el.analyzeBtn.addEventListener("click", analyzeCurrentInput);
    el.revalidateBtn.addEventListener("click", revalidateFields);
    el.saveInvoiceBtn.addEventListener("click", saveCurrentInvoice);

    el.clearInputBtn.addEventListener("click", () => {
      clearUploadedFile();
      el.rawInvoiceText.value = "";
      state.hasExtractedResult = false;
      el.saveInvoiceBtn.disabled = true;
      el.resultModeBadge.textContent = "Bereit";
      el.resultModeBadge.className = "badge badge-neutral";
      populateFormFields({});
      renderValidationBanner([]);
    });

    el.toggleJsonBtn.addEventListener("click", () => {
      updateJsonPreview();
      el.jsonPreview.classList.toggle("hidden");
    });

    [
      el.fRechnungsnummer,
      el.fDatum,
      el.fLieferant,
      el.fIban,
      el.fNetto,
      el.fMwstSatz,
      el.fMwstBetrag,
      el.fBrutto,
      el.fZahlungsziel,
      el.fKategorie,
    ].forEach((input) => {
      input.addEventListener("input", updateJsonPreview);
    });

    // Filters & Search
    let searchTimer = null;
    el.searchInput.addEventListener("input", (e) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.searchQuery = e.target.value.trim();
        loadInvoices();
      }, 220);
    });

    el.statusFilterPills.querySelectorAll(".pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        el.statusFilterPills.querySelectorAll(".pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        state.statusFilter = pill.dataset.status || "";
        loadInvoices();
      });
    });

    // Export
    el.exportCsvTopBtn.addEventListener("click", exportDatevCsv);
    el.exportCsvTableBtn.addEventListener("click", exportDatevCsv);

    // Settings Modal
    const openSettings = () => el.settingsModal.classList.remove("hidden");
    const closeSettings = () => el.settingsModal.classList.add("hidden");
    el.openSettingsBtn.addEventListener("click", openSettings);
    el.engineStatusPill.addEventListener("click", openSettings);
    el.closeSettingsBtn.addEventListener("click", closeSettings);

    el.saveSettingsBtn.addEventListener("click", () => {
      state.settings = {
        provider: el.settingProvider.value,
        openaiKey: el.settingOpenaiKey.value.trim(),
        geminiKey: el.settingGeminiKey.value.trim(),
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.settings));
      syncSettingsUI();
      closeSettings();
      showToast("KI-Einstellungen gespeichert.", "success");
    });

    el.clearKeysBtn.addEventListener("click", () => {
      state.settings = { provider: "auto", openaiKey: "", geminiKey: "" };
      localStorage.removeItem(STORAGE_KEY);
      syncSettingsUI();
      showToast("Gespeicherte API-Keys entfernt (Smart Demo Mode aktiv).", "info");
    });

    // Detail Modal
    const closeDetail = () => el.detailModal.classList.add("hidden");
    el.closeDetailBtn.addEventListener("click", closeDetail);
    el.closeDetailFooterBtn.addEventListener("click", closeDetail);
    el.detailModal.addEventListener("click", (e) => {
      if (e.target === el.detailModal) closeDetail();
    });
    el.settingsModal.addEventListener("click", (e) => {
      if (e.target === el.settingsModal) closeSettings();
    });
  }

  async function init() {
    loadSettings();
    bindEvents();
    await Promise.all([fetchHealth(), fetchSamples(), loadInvoices()]);
  }

  init();
})();
