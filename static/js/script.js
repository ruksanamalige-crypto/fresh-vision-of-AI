(() => {
  "use strict";

  const dropZone = document.getElementById("dropZone");
  const imageInput = document.getElementById("imageInput");
  const dropPrompt = document.getElementById("dropPrompt");
  const previewWrapper = document.getElementById("previewWrapper");
  const imagePreview = document.getElementById("imagePreview");
  const fileNameLabel = document.getElementById("fileNameLabel");
  const fileSizeLabel = document.getElementById("fileSizeLabel");
  const clearPreviewBtn = document.getElementById("clearPreviewBtn");
  const predictForm = document.getElementById("predictForm");
  const analyzeBtn = document.getElementById("analyzeBtn");
  const loadingBar = document.getElementById("loadingBar");
  const toastArea = document.getElementById("toastArea");

  let confidenceChartInstance = null;
  let selectedFile = null;
  const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

  function showAlert(message, type = "danger") {
    if (!toastArea) return;
    toastArea.innerHTML = `
      <div class="alert alert-${type} alert-dismissible fade show shadow-sm border-0" role="alert">
        <i class="fa-solid ${type === "success" ? "fa-circle-check" : "fa-circle-exclamation"} me-2"></i>
        <span>${escapeHtml(message)}</span>
        <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
      </div>`;
  }

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function isValidImageFile(file) {
    if (!file) return false;
    const allowedTypes = ["image/jpeg", "image/png"];
    const nameLower = (file.name || "").toLowerCase();
    const hasAllowedExt =
      nameLower.endsWith(".jpg") || nameLower.endsWith(".jpeg") || nameLower.endsWith(".png");
    if (file.type && !allowedTypes.includes(file.type) && !hasAllowedExt) {
      showAlert("Unsupported file type. Please upload a JPG, JPEG, or PNG image.", "danger");
      return false;
    }
    if (!file.type && !hasAllowedExt) {
      showAlert("Unsupported file type. Please upload a JPG, JPEG, or PNG image.", "danger");
      return false;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      showAlert("File is too large. Maximum allowed size is 10 MB.", "danger");
      return false;
    }
    return true;
  }

  function showPreview(file) {
    if (!isValidImageFile(file)) {
      clearSelection();
      return;
    }

    selectedFile = file;
    const reader = new FileReader();
    reader.onload = (e) => {
      if (imagePreview) imagePreview.src = e.target.result;
      if (fileNameLabel) fileNameLabel.textContent = file.name;
      if (fileSizeLabel) fileSizeLabel.textContent = formatBytes(file.size);
      dropPrompt?.classList.add("d-none");
      previewWrapper?.classList.remove("d-none");
      clearPreviewBtn?.classList.remove("d-none");
      if (analyzeBtn) analyzeBtn.disabled = false;
    };
    reader.onerror = () => {
      showAlert("Failed to read the selected image file.", "danger");
      clearSelection();
    };
    reader.readAsDataURL(file);
  }

  function clearSelection() {
    selectedFile = null;
    if (imageInput) imageInput.value = "";
    if (imagePreview) imagePreview.src = "#";
    dropPrompt?.classList.remove("d-none");
    previewWrapper?.classList.add("d-none");
    clearPreviewBtn?.classList.add("d-none");
    if (analyzeBtn) analyzeBtn.disabled = true;
  }

  // Prevent browser from opening dropped files outside the drop zone
  window.addEventListener("dragover", (e) => e.preventDefault());
  window.addEventListener("drop", (e) => e.preventDefault());

  if (dropZone && imageInput) {
    dropZone.addEventListener("click", (e) => {
      if (e.target !== imageInput) {
        imageInput.click();
      }
    });
    dropZone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        imageInput.click();
      }
    });

    dropZone.addEventListener("dragenter", (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.add("drag-over");
    });

    dropZone.addEventListener("dragover", (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";
      dropZone.classList.add("drag-over");
    });

    dropZone.addEventListener("dragleave", (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (!dropZone.contains(e.relatedTarget)) {
        dropZone.classList.remove("drag-over");
      }
    });

    dropZone.addEventListener("drop", (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.remove("drag-over");
      const files = e.dataTransfer?.files;
      if (files && files.length > 0) {
        try {
          const dt = new DataTransfer();
          dt.items.add(files[0]);
          imageInput.files = dt.files;
        } catch (_err) {
          // Fallback: selectedFile variable still holds the dropped file
        }
        showPreview(files[0]);
      }
    });

    imageInput.addEventListener("change", () => {
      if (imageInput.files && imageInput.files.length > 0) {
        showPreview(imageInput.files[0]);
      }
    });
  }

  clearPreviewBtn?.addEventListener("click", clearSelection);

  function renderConfidenceDoughnut(canvasEl, confidence, freshness) {
    if (!canvasEl || typeof Chart === "undefined") return null;
    const isFresh = String(freshness).toLowerCase() === "fresh";
    const primaryColor = isFresh ? "#2d6a4f" : "#c62828";
    const remaining = Math.max(0, 100 - confidence);

    return new Chart(canvasEl, {
      type: "doughnut",
      data: {
        labels: ["Confidence", "Remaining"],
        datasets: [
          {
            data: [confidence, remaining],
            backgroundColor: [primaryColor, "#e5e7eb"],
            borderWidth: 0,
          },
        ],
      },
      options: {
        cutout: "72%",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => `${ctx.label}: ${ctx.parsed.toFixed(2)}%`,
            },
          },
        },
      },
    });
  }

  function renderPredictionResult(result, stats) {
    document.getElementById("emptyResultState")?.classList.add("d-none");
    document.getElementById("resultPanel")?.classList.remove("d-none");
    document.getElementById("gradcamSection")?.classList.remove("d-none");

    document.getElementById("resInspectionId").textContent = `ID: ${result.inspection_id}`;
    document.getElementById("resPredictedClass").textContent = result.predicted_class;
    document.getElementById("resProduceType").textContent = result.produce_type;
    document.getElementById("resFreshness").textContent = result.freshness;
    document.getElementById("resConfidence").textContent = `${Number(result.confidence).toFixed(2)}%`;
    document.getElementById("resQualityStatus").textContent = result.quality_status;
    document.getElementById("resTimestamp").textContent = result.created_at || result.timestamp;

    const badge = document.getElementById("resFreshBadge");
    const isFresh = String(result.freshness).toLowerCase() === "fresh";
    badge.textContent = result.freshness;
    badge.className = `badge fs-6 px-3 py-2 rounded-pill ${isFresh ? "bg-success" : "bg-danger"}`;

    const statusEl = document.getElementById("resQualityStatus");
    statusEl.className = `fw-bold fs-6 ${
      result.quality_status === "GOOD"
        ? "text-success"
        : result.quality_status === "POOR"
        ? "text-danger"
        : "text-warning"
    }`;

    const uncAlert = document.getElementById("resUncertaintyAlert");
    const uncText = document.getElementById("resUncertaintyText");
    if (result.uncertainty_warning) {
      uncText.textContent = result.uncertainty_warning;
      uncAlert.classList.remove("d-none");
    } else {
      uncAlert.classList.add("d-none");
    }

    // Top-3 predictions progress bars
    const topList = document.getElementById("topPredictionsList");
    if (topList) {
      topList.innerHTML = "";
      (result.top_predictions || []).forEach((item) => {
        const barColor = String(item.freshness).toLowerCase() === "fresh" ? "bg-success" : "bg-danger";
        const rowHtml = `
          <div>
            <div class="d-flex justify-content-between small mb-1">
              <span class="fw-semibold">${escapeHtml(item.class_name)}</span>
              <span>${Number(item.confidence).toFixed(2)}%</span>
            </div>
            <div class="progress" style="height: 6px;">
              <div class="progress-bar ${barColor}" style="width: ${Math.min(100, item.confidence)}%"></div>
            </div>
          </div>`;
        topList.insertAdjacentHTML("beforeend", rowHtml);
      });
    }

    // Chart.js Doughnut
    const chartCanvas = document.getElementById("confidenceChart");
    if (confidenceChartInstance) {
      confidenceChartInstance.destroy();
    }
    confidenceChartInstance = renderConfidenceDoughnut(chartCanvas, Number(result.confidence), result.freshness);

    // Visual analysis cards
    const va = result.visual_analysis || {};
    const resColors = document.getElementById("resColors");
    const resShape = document.getElementById("resShape");
    const resSurface = document.getElementById("resSurface");
    const resDefects = document.getElementById("resDefects");
    const resExplanation = document.getElementById("resExplanation");
    const resDisclaimer = document.getElementById("resDisclaimer");
    if (resColors) resColors.textContent = va.main_color ? `${va.main_color} / ${va.secondary_color || va.main_color}` : "-";
    if (resShape) resShape.textContent = va.shape || "-";
    if (resSurface) resSurface.textContent = va.surface_condition || "-";
    if (resDefects) resDefects.textContent = va.visible_defects || "-";
    if (resExplanation) resExplanation.textContent = va.explanation || "-";
    if (resDisclaimer && va.disclaimer) resDisclaimer.textContent = va.disclaimer;

    // Download / detail links
    document.getElementById("downloadPdfBtn").href = result.pdf_url;
    document.getElementById("viewDetailBtn").href = result.detail_url;

    // Grad-CAM images (cache-busted with inspection timestamp)
    const bust = `?t=${Date.now()}`;
    document.getElementById("gradOrigImg").src = result.original_url + bust;
    document.getElementById("gradHeatmapImg").src = result.heatmap_url + bust;
    document.getElementById("gradOverlayImg").src = result.overlay_url + bust;

    // Update live dashboard stats
    if (stats) {
      document.getElementById("statTotal").textContent = stats.total_inspections;
      document.getElementById("statFresh").textContent = stats.fresh_count;
      document.getElementById("statRotten").textContent = stats.rotten_count;
      if (stats.latest_inspection) {
        document.getElementById("statLatestClass").textContent = stats.latest_inspection.predicted_class;
        document.getElementById("statLatestTime").textContent = stats.latest_inspection.created_at;
      }
    }

    // Prepend row to Recent Inspections table
    const tbody = document.getElementById("recentHistoryBody");
    if (tbody) {
      document.getElementById("emptyHistoryRow")?.remove();
      const condClass = isFresh ? "bg-success-subtle text-success" : "bg-danger-subtle text-danger";
      const statusBadge =
        result.quality_status === "GOOD"
          ? "bg-success"
          : result.quality_status === "POOR"
          ? "bg-danger"
          : "bg-warning text-dark";

      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="fw-semibold small">${escapeHtml(result.inspection_id)}</td>
        <td class="small text-truncate" style="max-width: 160px;">${escapeHtml(result.original_filename)}</td>
        <td>${escapeHtml(result.produce_type)}</td>
        <td><span class="badge ${condClass}">${escapeHtml(result.freshness)}</span></td>
        <td>${Number(result.confidence).toFixed(2)}%</td>
        <td><span class="badge ${statusBadge}">${escapeHtml(result.quality_status)}</span></td>
        <td class="small text-muted">${escapeHtml(result.created_at)}</td>
        <td class="text-end">
          <a href="${result.detail_url}" class="btn btn-sm btn-outline-secondary" title="View report"><i class="fa-solid fa-eye"></i></a>
          <a href="${result.pdf_url}" class="btn btn-sm btn-outline-success" title="Download PDF"><i class="fa-solid fa-file-pdf"></i></a>
        </td>`;
      tbody.prepend(tr);
      while (tbody.rows.length > 5) {
        tbody.deleteRow(tbody.rows.length - 1);
      }
    }
  }

  if (predictForm) {
    predictForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fileToSend = selectedFile || (imageInput?.files && imageInput.files[0]) || null;
      if (!fileToSend) {
        showAlert("Please select a JPG, JPEG, or PNG produce image before analyzing.", "warning");
        return;
      }

      const formData = new FormData(predictForm);
      formData.set("image", fileToSend, fileToSend.name);
      if (analyzeBtn) analyzeBtn.disabled = true;
      loadingBar?.classList.remove("d-none");
      if (toastArea) toastArea.innerHTML = "";

      try {
        const response = await fetch(predictForm.action, {
          method: "POST",
          body: formData,
          headers: {
            Accept: "application/json",
            "X-Requested-With": "XMLHttpRequest",
          },
        });
        const payload = await response.json();
        if (!response.ok || !payload.success) {
          showAlert(payload.error || "Inspection failed. Please verify the image and try again.", "danger");
          return;
        }
        renderPredictionResult(payload.result, payload.stats);
        showAlert(`Inspection ${payload.result.inspection_id} completed successfully.`, "success");
      } catch (err) {
        showAlert("Network or server error while analyzing the image.", "danger");
      } finally {
        if (analyzeBtn) analyzeBtn.disabled = false;
        loadingBar?.classList.add("d-none");
      }
    });
  }

  // Detail page chart initialization
  const detailChartCanvas = document.getElementById("detailConfidenceChart");
  if (detailChartCanvas) {
    const conf = parseFloat(detailChartCanvas.dataset.confidence || "0");
    const fresh = detailChartCanvas.dataset.freshness || "Fresh";
    renderConfidenceDoughnut(detailChartCanvas, conf, fresh);
  }

  // History page live search & filter
  const historySearch = document.getElementById("historySearch");
  const historyConditionFilter = document.getElementById("historyConditionFilter");
  const historyTable = document.getElementById("historyTable");

  function filterHistoryRows() {
    if (!historyTable) return;
    const query = (historySearch?.value || "").trim().toLowerCase();
    const cond = historyConditionFilter?.value || "all";

    const rows = historyTable.querySelectorAll("tbody tr");
    rows.forEach((row) => {
      const rowCond = row.dataset.condition || "";
      const rowSearch = row.dataset.search || "";
      const matchesCond = cond === "all" || rowCond === cond;
      const matchesText = !query || rowSearch.includes(query);
      row.style.display = matchesCond && matchesText ? "" : "none";
    });
  }

  historySearch?.addEventListener("input", filterHistoryRows);
  historyConditionFilter?.addEventListener("change", filterHistoryRows);
})();
