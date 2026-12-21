/* VaultPDF Web — 100% client-side PDF & image merger using self-hosted pdf-lib + pdf.js */
(() => {
  "use strict";

  const DOC_ACCENTS = [
    "#5C6BC0", "#00897B", "#8E24AA", "#D84315",
    "#039BE5", "#7CB342", "#FB8C00", "#C2185B",
  ];
  const PALETTE_SWATCHES = {
    indigo: "#4355B9",
    teal: "#006A66",
    violet: "#6750A4",
    coral: "#9C4233",
  };
  const A4_PT = [595.28, 841.89];
  const LETTER_PT = [612.0, 792.0];
  const PREFS_KEY = "vaultpdf_ui_prefs_v1";
  const COUNTER_BASE = "https://abacus.jasoncameron.dev";
  const COUNTER_NS = "priyanshu011-vaultpdf";
  const VISIT_SESSION_KEY = "vaultpdf_visit_counted_v1";
  const MAX_UNDO = 40;

  if (window.pdfjsLib) {
    window.pdfjsLib.GlobalWorkerOptions.workerSrc = "vendor/pdf.worker.min.js";
  }

  const state = {
    sourcesOrder: [],
    sources: new Map(), // id -> SourceDoc
    pages: [],          // PageItem[]
    selectedUid: null,
    draggedUid: null,
    accentCursor: 0,
    thumbCache: new Map(), // key -> dataURL
    undoStack: [],
    redoStack: [],
    previewIndex: 0,
    prefs: loadPrefs(),
  };

  const els = {
    root: document.documentElement,
    fileInput: document.getElementById("fileInput"),
    addFilesBtn: document.getElementById("addFilesBtn"),
    railAddBtn: document.getElementById("railAddBtn"),
    heroAddBtn: document.getElementById("heroAddBtn"),
    clearBtn: document.getElementById("clearBtn"),
    undoBtn: document.getElementById("undoBtn"),
    redoBtn: document.getElementById("redoBtn"),
    paletteBtn: document.getElementById("paletteBtn"),
    paletteMenu: document.getElementById("paletteMenu"),
    currentSwatch: document.getElementById("currentSwatch"),
    privacyInfoBtn: document.getElementById("privacyInfoBtn"),
    privacyModal: document.getElementById("privacyModal"),
    privacyClose: document.getElementById("privacyClose"),
    privacyOk: document.getElementById("privacyOk"),
    docCountChip: document.getElementById("docCountChip"),
    pageCountChip: document.getElementById("pageCountChip"),
    sourceList: document.getElementById("sourceList"),
    dropzoneHero: document.getElementById("dropzoneHero"),
    canvasPane: document.getElementById("canvasPane"),
    pageGrid: document.getElementById("pageGrid"),
    zoomSlider: document.getElementById("zoomSlider"),
    stripMetadataToggle: document.getElementById("stripMetadataToggle"),
    imageFitSelect: document.getElementById("imageFitSelect"),
    exportSummary: document.getElementById("exportSummary"),
    usageVisits: document.getElementById("usageVisits"),
    usageMerges: document.getElementById("usageMerges"),
    progressWrap: document.getElementById("progressWrap"),
    progressBar: document.getElementById("progressBar"),
    mergeBtn: document.getElementById("mergeBtn"),
    snackbar: document.getElementById("snackbar"),
    snackbarText: document.getElementById("snackbarText"),
    snackbarClose: document.getElementById("snackbarClose"),
    previewModal: document.getElementById("previewModal"),
    previewTitle: document.getElementById("previewTitle"),
    previewImg: document.getElementById("previewImg"),
    previewRotL: document.getElementById("previewRotL"),
    previewRotR: document.getElementById("previewRotR"),
    previewPrev: document.getElementById("previewPrev"),
    previewNext: document.getElementById("previewNext"),
    previewClose: document.getElementById("previewClose"),
  };

  let snackTimer = null;

  function loadPrefs() {
    try {
      const raw = JSON.parse(localStorage.getItem(PREFS_KEY) || "{}");
      const themeMode = ["system", "light", "dark"].includes(raw.themeMode) ? raw.themeMode : "system";
      const palette = Object.hasOwn(PALETTE_SWATCHES, raw.palette) ? raw.palette : "indigo";
      return { themeMode, palette };
    } catch {
      return { themeMode: "system", palette: "indigo" };
    }
  }

  function savePrefs() {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify({
        themeMode: state.prefs.themeMode,
        palette: state.prefs.palette,
      }));
    } catch {
      // Ignore storage quota errors in restricted/private mode
    }
  }

  function applyTheme() {
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const resolved = state.prefs.themeMode === "system"
      ? (prefersDark ? "dark" : "light")
      : state.prefs.themeMode;
    els.root.dataset.theme = state.prefs.themeMode;
    els.root.dataset.resolved = resolved;
    els.root.dataset.palette = state.prefs.palette;
    els.currentSwatch.style.background = PALETTE_SWATCHES[state.prefs.palette];

    document.querySelectorAll("[data-theme-choice]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.themeChoice === state.prefs.themeMode);
    });
  }

  function uid() {
    return (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`);
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function showSnackbar(message, durationMs = 5200) {
    els.snackbarText.textContent = message;
    els.snackbar.classList.remove("hidden");
    if (snackTimer) clearTimeout(snackTimer);
    snackTimer = setTimeout(() => els.snackbar.classList.add("hidden"), durationMs);
  }

  function parsePageRange(expr, totalPages) {
    if (totalPages <= 0) throw new Error("Document has no pages.");
    const cleaned = String(expr || "").trim();
    if (!cleaned || cleaned.toLowerCase() === "all") {
      return Array.from({ length: totalPages }, (_, i) => i);
    }
    const indices = [];
    for (const rawPart of cleaned.split(",")) {
      const part = rawPart.trim();
      if (!part) throw new Error("Empty segment in page range.");
      if (part.includes("-")) {
        const bounds = part.split("-");
        if (bounds.length !== 2 || !bounds[0].trim() || !bounds[1].trim()) {
          throw new Error(`Invalid range '${part}'. Expected 'start-end'.`);
        }
        const start = parsePosInt(bounds[0].trim());
        const end = parsePosInt(bounds[1].trim());
        if (start > totalPages || end > totalPages) {
          throw new Error(`Page out of bounds (1-${totalPages}).`);
        }
        const step = start <= end ? 1 : -1;
        for (let p = start; step > 0 ? p <= end : p >= end; p += step) {
          indices.push(p - 1);
        }
      } else {
        const page = parsePosInt(part);
        if (page > totalPages) throw new Error(`Page ${page} exceeds total (${totalPages}).`);
        indices.push(page - 1);
      }
    }
    return indices;
  }

  function parsePosInt(token) {
    if (!/^\d+$/.test(token)) throw new Error(`Invalid page number '${token}'.`);
    const num = Number(token);
    if (num < 1) throw new Error("Page numbers must be >= 1.");
    return num;
  }

  function snapshot() {
    return {
      sourcesOrder: [...state.sourcesOrder],
      sources: new Map([...state.sources.entries()].map(([k, v]) => [k, { ...v }])),
      pages: state.pages.map((p) => ({ ...p })),
    };
  }

  function pushUndo() {
    state.undoStack.push(snapshot());
    if (state.undoStack.length > MAX_UNDO) state.undoStack.shift();
    state.redoStack = [];
  }

  function restoreSnapshot(snap) {
    state.sourcesOrder = [...snap.sourcesOrder];
    state.sources = new Map([...snap.sources.entries()].map(([k, v]) => [k, { ...v }]));
    state.pages = snap.pages.map((p) => ({ ...p }));
    renderAll();
  }

  function undo() {
    if (!state.undoStack.length) return;
    state.redoStack.push(snapshot());
    restoreSnapshot(state.undoStack.pop());
  }

  function redo() {
    if (!state.redoStack.length) return;
    state.undoStack.push(snapshot());
    restoreSnapshot(state.redoStack.pop());
  }

  async function addFiles(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) return;

    const addedDocs = [];
    const errors = [];

    for (const file of files) {
      const lower = file.name.toLowerCase();
      try {
        if (lower.endsWith(".pdf") || file.type === "application/pdf") {
          const bytes = new Uint8Array(await file.arrayBuffer());
          const pdfDoc = await window.PDFLib.PDFDocument.load(bytes, { ignoreEncryption: false });
          const totalPages = pdfDoc.getPageCount();
          if (totalPages < 1) throw new Error("PDF has no pages.");
          const firstSize = pdfDoc.getPage(0).getSize();
          const pdfJsDoc = await window.pdfjsLib.getDocument({ data: bytes.slice() }).promise;
          addedDocs.push({
            id: uid(),
            name: file.name,
            kind: "pdf",
            bytes,
            pdfJsDoc,
            mimeType: "application/pdf",
            totalPages,
            pageRangeExpr: "all",
            firstSizePt: [firstSize.width, firstSize.height],
            sizeBytes: file.size,
            accentIndex: state.accentCursor++,
          });
        } else if (/\.(png|jpe?g|webp)$/i.test(lower) || /^image\/(png|jpeg|webp)$/.test(file.type)) {
          const bytes = new Uint8Array(await file.arrayBuffer());
          const dataUrl = await bytesToDataUrl(bytes, file.type || guessImageMime(lower));
          const dims = await measureImage(dataUrl);
          addedDocs.push({
            id: uid(),
            name: file.name,
            kind: "image",
            bytes,
            dataUrl,
            mimeType: file.type || guessImageMime(lower),
            totalPages: 1,
            pageRangeExpr: "all",
            firstSizePt: [dims.w * 0.48, dims.h * 0.48],
            sizeBytes: file.size,
            accentIndex: state.accentCursor++,
          });
        } else {
          errors.push(`Unsupported: ${file.name}`);
        }
      } catch (err) {
        const msg = String(err && err.message ? err.message : err);
        if (/encrypt|password/i.test(msg)) {
          errors.push(`${file.name} is encrypted — use the Windows Desktop App to unlock it.`);
        } else {
          errors.push(`Could not read ${file.name}`);
        }
      }
    }

    if (addedDocs.length) {
      pushUndo();
      for (const doc of addedDocs) {
        state.sourcesOrder.push(doc.id);
        state.sources.set(doc.id, doc);
        for (let i = 0; i < doc.totalPages; i++) {
          state.pages.push({
            uid: uid(),
            sourceId: doc.id,
            sourcePageIndex: i,
            rotationDeg: 0,
          });
        }
      }
      renderAll();
    }

    if (errors.length) {
      showSnackbar(errors.slice(0, 2).join(" • "), 7500);
    } else if (addedDocs.length) {
      const noun = addedDocs.length === 1 ? "file" : "files";
      showSnackbar(`Added ${addedDocs.length} ${noun} locally in browser RAM.`);
    }
  }

  function guessImageMime(lowerName) {
    if (lowerName.endsWith(".png")) return "image/png";
    if (lowerName.endsWith(".webp")) return "image/webp";
    return "image/jpeg";
  }

  function bytesToDataUrl(bytes, mime) {
    return new Promise((resolve, reject) => {
      const blob = new Blob([bytes], { type: mime });
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });
  }

  function measureImage(src) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve({ w: img.naturalWidth, h: img.naturalHeight });
      img.onerror = reject;
      img.src = src;
    });
  }

  async function getThumbUrl(doc, pageIndex, rotationDeg, maxPx = 300) {
    const rot = ((rotationDeg % 360) + 360) % 360;
    const key = `${doc.id}:${pageIndex}:${rot}:${maxPx}`;
    if (state.thumbCache.has(key)) return state.thumbCache.get(key);

    if (doc.kind === "image") {
      if (rot === 0) {
        state.thumbCache.set(key, doc.dataUrl);
        return doc.dataUrl;
      }
      const img = new Image();
      await new Promise((res, rej) => { img.onload = res; img.onerror = rej; img.src = doc.dataUrl; });
      const canvas = document.createElement("canvas");
      const swap = rot === 90 || rot === 270;
      canvas.width = swap ? img.naturalHeight : img.naturalWidth;
      canvas.height = swap ? img.naturalWidth : img.naturalHeight;
      const ctx = canvas.getContext("2d");
      ctx.translate(canvas.width / 2, canvas.height / 2);
      ctx.rotate((rot * Math.PI) / 180);
      ctx.drawImage(img, -img.naturalWidth / 2, -img.naturalHeight / 2);
      const url = canvas.toDataURL("image/png");
      state.thumbCache.set(key, url);
      return url;
    }

    const page = await doc.pdfJsDoc.getPage(pageIndex + 1);
    const baseVp = page.getViewport({ scale: 1, rotation: rot });
    const scale = Math.max(0.2, Math.min(3.5, maxPx / Math.max(baseVp.width, baseVp.height, 1)));
    const vp = page.getViewport({ scale, rotation: rot });
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(vp.width));
    canvas.height = Math.max(1, Math.round(vp.height));
    const ctx = canvas.getContext("2d");
    await page.render({ canvasContext: ctx, viewport: vp }).promise;
    const url = canvas.toDataURL("image/jpeg", 0.86);
    state.thumbCache.set(key, url);
    return url;
  }

  function renderAll() {
    const docs = state.sourcesOrder.map((id) => state.sources.get(id)).filter(Boolean);
    const pageCount = state.pages.length;

    els.docCountChip.textContent = String(docs.length);
    els.pageCountChip.textContent = `${pageCount} ${pageCount === 1 ? "page" : "pages"}`;
    els.exportSummary.textContent = `${pageCount} ${pageCount === 1 ? "page" : "pages"} from ${docs.length} ${docs.length === 1 ? "file" : "files"}`;
    els.mergeBtn.disabled = pageCount === 0;
    els.clearBtn.disabled = docs.length === 0;
    els.undoBtn.disabled = state.undoStack.length === 0;
    els.redoBtn.disabled = state.redoStack.length === 0;

    renderSourceRail(docs);
    renderPageGrid();
  }

  function renderSourceRail(docs) {
    els.sourceList.innerHTML = "";
    if (!docs.length) {
      const p = document.createElement("p");
      p.className = "empty-hint";
      p.innerHTML = "Added PDFs and images appear here.<br><br>Filter page ranges (e.g. <code>1-3, 5</code>) or reorder whole documents anytime.";
      els.sourceList.appendChild(p);
      return;
    }

    const activeCounts = {};
    for (const pg of state.pages) activeCounts[pg.sourceId] = (activeCounts[pg.sourceId] || 0) + 1;

    docs.forEach((doc, idx) => {
      const card = document.createElement("div");
      card.className = "m3-card";

      const top = document.createElement("div");
      top.className = "source-card-top";
      const dot = document.createElement("span");
      dot.className = "doc-dot";
      dot.style.background = DOC_ACCENTS[doc.accentIndex % DOC_ACCENTS.length];
      const name = document.createElement("span");
      name.className = "source-name";
      name.textContent = doc.name;
      name.title = `${doc.name} (${formatBytes(doc.sizeBytes)})`;
      const badge = document.createElement("span");
      badge.className = "tonal-badge";
      badge.textContent = doc.kind === "pdf" ? "PDF" : "IMG";
      top.append(dot, name, badge);

      const mid = document.createElement("div");
      mid.className = "source-card-mid";
      const count = activeCounts[doc.id] || 0;
      const summary = document.createElement("span");
      summary.className = "muted-text";
      summary.style.flex = "1";
      summary.textContent = count === doc.totalPages
        ? `All ${doc.totalPages} ${doc.totalPages === 1 ? "page" : "pages"} • ${formatBytes(doc.sizeBytes)}`
        : `${count} of ${doc.totalPages} pages • ${formatBytes(doc.sizeBytes)}`;
      const upBtn = makeIconBtn("↑", "Move document up", idx === 0, () => moveSource(doc.id, -1));
      const downBtn = makeIconBtn("↓", "Move document down", idx === docs.length - 1, () => moveSource(doc.id, 1));
      const delBtn = makeIconBtn("✕", "Remove document", false, () => removeSource(doc.id), true);
      mid.append(summary, upBtn, downBtn, delBtn);

      card.append(top, mid);

      if (doc.totalPages > 1 || doc.pageRangeExpr.toLowerCase() !== "all") {
        const row = document.createElement("div");
        row.className = "range-row";
        const input = document.createElement("input");
        input.className = "range-input";
        input.value = doc.pageRangeExpr;
        input.placeholder = "e.g. 1-3, 5 or all";
        const applyBtn = document.createElement("button");
        applyBtn.className = "m3-btn m3-btn-tonal";
        applyBtn.style.height = "30px";
        applyBtn.style.padding = "0 12px";
        applyBtn.textContent = "Apply";
        const errEl = document.createElement("div");
        errEl.className = "error-text hidden";

        const apply = () => {
          const expr = input.value.trim() || "all";
          try {
            const indices = parsePageRange(expr, doc.totalPages);
            input.classList.remove("invalid");
            errEl.classList.add("hidden");
            applyPageRange(doc.id, expr, indices);
          } catch (err) {
            input.classList.add("invalid");
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        };
        applyBtn.addEventListener("click", apply);
        input.addEventListener("keydown", (e) => { if (e.key === "Enter") apply(); });
        row.append(input, applyBtn);
        card.append(row, errEl);
      }

      els.sourceList.appendChild(card);
    });
  }

  function makeIconBtn(symbol, title, disabled, onClick, isDanger = false) {
    const btn = document.createElement("button");
    btn.className = `icon-btn${isDanger ? " danger" : ""}`;
    btn.style.width = "26px";
    btn.style.height = "26px";
    btn.style.fontSize = "13px";
    btn.textContent = symbol;
    btn.title = title;
    btn.disabled = disabled;
    btn.addEventListener("click", (e) => { e.stopPropagation(); onClick(); });
    return btn;
  }

  function renderPageGrid() {
    if (!state.pages.length) {
      els.dropzoneHero.classList.remove("hidden");
      els.pageGrid.classList.add("hidden");
      els.pageGrid.innerHTML = "";
      return;
    }

    els.dropzoneHero.classList.add("hidden");
    els.pageGrid.classList.remove("hidden");
    els.pageGrid.style.setProperty("--card-w", `${els.zoomSlider.value}px`);
    els.pageGrid.innerHTML = "";

    state.pages.forEach((item, idx) => {
      const doc = state.sources.get(item.sourceId);
      if (!doc) return;

      const card = document.createElement("div");
      card.className = `page-card${item.uid === state.selectedUid ? " selected" : ""}`;
      card.draggable = true;
      card.dataset.uid = item.uid;
      card.setAttribute("role", "listitem");

      card.addEventListener("click", () => {
        state.selectedUid = item.uid;
        els.pageGrid.querySelectorAll(".page-card").forEach((c) => {
          c.classList.toggle("selected", c.dataset.uid === item.uid);
        });
      });
      card.addEventListener("dblclick", () => openPreview(idx));

      card.addEventListener("dragstart", (e) => {
        state.draggedUid = item.uid;
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", item.uid);
      });
      card.addEventListener("dragover", (e) => {
        if (state.draggedUid && state.draggedUid !== item.uid) {
          e.preventDefault();
          card.classList.add("drag-over");
        }
      });
      card.addEventListener("dragleave", () => card.classList.remove("drag-over"));
      card.addEventListener("drop", (e) => {
        card.classList.remove("drag-over");
        if (state.draggedUid && state.draggedUid !== item.uid) {
          e.preventDefault();
          e.stopPropagation();
          movePage(state.draggedUid, idx);
          state.draggedUid = null;
        }
      });
      card.addEventListener("dragend", () => { state.draggedUid = null; });

      const head = document.createElement("div");
      head.className = "page-card-head";
      const dot = document.createElement("span");
      dot.className = "doc-dot";
      dot.style.background = DOC_ACCENTS[doc.accentIndex % DOC_ACCENTS.length];
      const title = document.createElement("span");
      title.className = "page-card-title";
      title.textContent = `${doc.name} • p.${item.sourcePageIndex + 1}`;
      const badge = document.createElement("span");
      badge.className = item.rotationDeg ? "tonal-badge" : "muted-text";
      badge.textContent = item.rotationDeg ? `${item.rotationDeg}°` : `#${idx + 1}`;
      head.append(dot, title, badge);

      const thumbBox = document.createElement("div");
      thumbBox.className = "thumb-box";
      const placeholder = document.createElement("span");
      placeholder.className = "muted-text";
      placeholder.textContent = "Rendering...";
      thumbBox.appendChild(placeholder);

      getThumbUrl(doc, item.sourcePageIndex, item.rotationDeg, 300)
        .then((url) => {
          const img = document.createElement("img");
          img.src = url;
          img.alt = `${doc.name} page ${item.sourcePageIndex + 1}`;
          thumbBox.innerHTML = "";
          thumbBox.appendChild(img);
        })
        .catch(() => { placeholder.textContent = "Preview unavailable"; });

      const actions = document.createElement("div");
      actions.className = "page-card-actions";
      const rotL = makeIconBtn("↺", "Rotate left", false, () => rotatePage(item.uid, -90));
      const rotR = makeIconBtn("↻", "Rotate right", false, () => rotatePage(item.uid, 90));
      const spacer = document.createElement("span");
      spacer.className = "spacer";
      const prev = makeIconBtn("⌕", "Full preview", false, () => openPreview(idx));
      const del = makeIconBtn("✕", "Remove page", false, () => removePage(item.uid), true);
      actions.append(rotL, rotR, spacer, prev, del);

      card.append(head, thumbBox, actions);
      els.pageGrid.appendChild(card);
    });
  }

  function moveSource(sourceId, dir) {
    const idx = state.sourcesOrder.indexOf(sourceId);
    const nextIdx = idx + dir;
    if (idx < 0 || nextIdx < 0 || nextIdx >= state.sourcesOrder.length) return;
    pushUndo();
    const copy = [...state.sourcesOrder];
    [copy[idx], copy[nextIdx]] = [copy[nextIdx], copy[idx]];
    state.sourcesOrder = copy;

    const grouped = new Map(copy.map((id) => [id, []]));
    for (const pg of state.pages) {
      if (grouped.has(pg.sourceId)) grouped.get(pg.sourceId).push(pg);
    }
    state.pages = copy.flatMap((id) => grouped.get(id));
    renderAll();
  }

  function removeSource(sourceId) {
    pushUndo();
    state.sourcesOrder = state.sourcesOrder.filter((id) => id !== sourceId);
    state.sources.delete(sourceId);
    state.pages = state.pages.filter((p) => p.sourceId !== sourceId);
    renderAll();
  }

  function applyPageRange(sourceId, expr, indices) {
    const doc = state.sources.get(sourceId);
    if (!doc) return;
    pushUndo();
    doc.pageRangeExpr = expr;
    const newItems = indices.map((idx) => ({
      uid: uid(),
      sourceId,
      sourcePageIndex: idx,
      rotationDeg: 0,
    }));
    const insertAt = state.pages.findIndex((p) => p.sourceId === sourceId);
    const remaining = state.pages.filter((p) => p.sourceId !== sourceId);
    const pos = insertAt < 0 ? remaining.length : Math.min(insertAt, remaining.length);
    state.pages = [...remaining.slice(0, pos), ...newItems, ...remaining.slice(pos)];
    renderAll();
  }

  function movePage(fromUid, targetIndex) {
    const srcIdx = state.pages.findIndex((p) => p.uid === fromUid);
    if (srcIdx < 0 || srcIdx === targetIndex) return;
    pushUndo();
    const [moved] = state.pages.splice(srcIdx, 1);
    const insertIdx = Math.max(0, Math.min(targetIndex, state.pages.length));
    state.pages.splice(insertIdx, 0, moved);
    renderAll();
  }

  function rotatePage(pageUid, deltaDeg) {
    const pg = state.pages.find((p) => p.uid === pageUid);
    if (!pg) return;
    pushUndo();
    pg.rotationDeg = ((pg.rotationDeg + deltaDeg) % 360 + 360) % 360;
    renderAll();
  }

  function removePage(pageUid) {
    const idx = state.pages.findIndex((p) => p.uid === pageUid);
    if (idx < 0) return;
    pushUndo();
    const [removed] = state.pages.splice(idx, 1);
    if (!state.pages.some((p) => p.sourceId === removed.sourceId)) {
      state.sourcesOrder = state.sourcesOrder.filter((id) => id !== removed.sourceId);
      state.sources.delete(removed.sourceId);
    }
    renderAll();
  }

  async function openPreview(idx) {
    if (idx < 0 || idx >= state.pages.length) return;
    state.previewIndex = idx;
    const item = state.pages[idx];
    const doc = state.sources.get(item.sourceId);
    const rotText = item.rotationDeg ? ` • ${item.rotationDeg}°` : "";
    els.previewTitle.textContent = `#${idx + 1} of ${state.pages.length} — ${doc.name} (p.${item.sourcePageIndex + 1})${rotText}`;
    els.previewPrev.disabled = idx === 0;
    els.previewNext.disabled = idx === state.pages.length - 1;
    els.previewModal.classList.remove("hidden");
    const url = await getThumbUrl(doc, item.sourcePageIndex, item.rotationDeg, 1400);
    els.previewImg.src = url;
  }

  async function mergeAndDownload() {
    if (!state.pages.length) return;
    els.mergeBtn.disabled = true;
    els.progressWrap.classList.remove("hidden");
    els.progressBar.style.width = "0%";

    try {
      const { PDFDocument, degrees } = window.PDFLib;
      const merged = await PDFDocument.create();
      const pdfCache = new Map();
      const imageFit = els.imageFitSelect.value;

      const firstPdfPage = state.pages.find((p) => state.sources.get(p.sourceId)?.kind === "pdf");
      const firstPdfSize = firstPdfPage ? state.sources.get(firstPdfPage.sourceId).firstSizePt : A4_PT;

      for (let i = 0; i < state.pages.length; i++) {
        const item = state.pages[i];
        const doc = state.sources.get(item.sourceId);
        if (doc.kind === "pdf") {
          let srcPdf = pdfCache.get(doc.id);
          if (!srcPdf) {
            srcPdf = await PDFDocument.load(doc.bytes);
            pdfCache.set(doc.id, srcPdf);
          }
          const [copied] = await merged.copyPages(srcPdf, [item.sourcePageIndex]);
          if (item.rotationDeg) {
            const cur = copied.getRotation().angle || 0;
            copied.setRotation(degrees((cur + item.rotationDeg) % 360));
          }
          merged.addPage(copied);
        } else {
          const embedded = await embedImage(merged, doc);
          const dims = embedded.scale(1);
          const [tw, th] = resolveTargetSize(imageFit, dims.width, dims.height, firstPdfSize);
          const page = merged.addPage([tw, th]);
          const scale = Math.min(tw / Math.max(1, dims.width), th / Math.max(1, dims.height));
          const dw = dims.width * scale;
          const dh = dims.height * scale;
          page.drawImage(embedded, {
            x: (tw - dw) / 2,
            y: (th - dh) / 2,
            width: dw,
            height: dh,
          });
          if (item.rotationDeg) page.setRotation(degrees(item.rotationDeg));
        }

        const pct = Math.round(((i + 1) / state.pages.length) * 100);
        els.progressBar.style.width = `${pct}%`;
      }

      if (els.stripMetadataToggle.checked) {
        merged.setTitle("");
        merged.setAuthor("");
        merged.setSubject("");
        merged.setKeywords([]);
        merged.setProducer("");
        merged.setCreator("");
      }

      const outBytes = await merged.save();
      const blob = new Blob([outBytes], { type: "application/pdf" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "merged_vaultpdf.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);

      const scrubNote = els.stripMetadataToggle.checked ? " (metadata scrubbed)" : "";
      showSnackbar(`Downloaded ${state.pages.length} page(s) • ${formatBytes(outBytes.length)}${scrubNote}`, 7000);
      incrementMergeCounter();
    } catch (err) {
      showSnackbar(`Merge failed: ${err && err.message ? err.message : err}`, 7000);
    } finally {
      els.progressWrap.classList.add("hidden");
      els.mergeBtn.disabled = state.pages.length === 0;
    }
  }

  async function embedImage(pdfDoc, doc) {
    if (doc.mimeType === "image/png") {
      return pdfDoc.embedPng(doc.bytes);
    }
    if (doc.mimeType === "image/jpeg") {
      return pdfDoc.embedJpg(doc.bytes);
    }
    // Convert WebP via offscreen canvas to PNG in memory
    const img = new Image();
    await new Promise((res, rej) => { img.onload = res; img.onerror = rej; img.src = doc.dataUrl; });
    const canvas = document.createElement("canvas");
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    canvas.getContext("2d").drawImage(img, 0, 0);
    const pngBytes = await new Promise((res) => canvas.toBlob(async (b) => res(new Uint8Array(await b.arrayBuffer())), "image/png"));
    return pdfDoc.embedPng(pngBytes);
  }

  function resolveTargetSize(fitMode, imgW, imgH, firstPdfSize) {
    const isLandscape = imgW > imgH;
    if (fitMode === "fit_a4") return isLandscape ? [A4_PT[1], A4_PT[0]] : A4_PT;
    if (fitMode === "fit_letter") return isLandscape ? [LETTER_PT[1], LETTER_PT[0]] : LETTER_PT;
    if (fitMode === "match_first_pdf") return firstPdfSize;
    return [Math.max(1, imgW * 0.48), Math.max(1, imgH * 0.48)];
  }

  // Event bindings
  [els.addFilesBtn, els.railAddBtn, els.heroAddBtn].forEach((btn) =>
    btn.addEventListener("click", () => els.fileInput.click())
  );
  els.fileInput.addEventListener("change", (e) => {
    addFiles(e.target.files);
    e.target.value = "";
  });

  els.clearBtn.addEventListener("click", () => {
    if (!state.pages.length && !state.sources.size) return;
    pushUndo();
    state.sourcesOrder = [];
    state.sources.clear();
    state.pages = [];
    state.thumbCache.clear();
    renderAll();
    showSnackbar("Session cleared from browser memory.");
  });

  els.undoBtn.addEventListener("click", undo);
  els.redoBtn.addEventListener("click", redo);
  els.zoomSlider.addEventListener("input", () => {
    els.pageGrid.style.setProperty("--card-w", `${els.zoomSlider.value}px`);
  });
  els.mergeBtn.addEventListener("click", mergeAndDownload);
  els.snackbarClose.addEventListener("click", () => els.snackbar.classList.add("hidden"));

  // Drag & drop external files onto canvas or hero
  [els.canvasPane, els.dropzoneHero].forEach((zone) => {
    zone.addEventListener("dragover", (e) => {
      if (state.draggedUid) return;
      if (e.dataTransfer && Array.from(e.dataTransfer.types).includes("Files")) {
        e.preventDefault();
        els.dropzoneHero.classList.add("drag-active");
      }
    });
    zone.addEventListener("dragleave", () => els.dropzoneHero.classList.remove("drag-active"));
    zone.addEventListener("drop", (e) => {
      els.dropzoneHero.classList.remove("drag-active");
      if (state.draggedUid) return;
      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
        e.preventDefault();
        addFiles(e.dataTransfer.files);
      }
    });
  });

  // Theme & Palette
  document.querySelectorAll("[data-theme-choice]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.prefs.themeMode = btn.dataset.themeChoice;
      savePrefs();
      applyTheme();
    });
  });
  els.paletteBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const isHidden = els.paletteMenu.classList.toggle("hidden");
    els.paletteBtn.setAttribute("aria-expanded", String(!isHidden));
  });
  els.paletteMenu.querySelectorAll("[data-palette]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.prefs.palette = btn.dataset.palette;
      savePrefs();
      applyTheme();
      els.paletteMenu.classList.add("hidden");
    });
  });
  document.addEventListener("click", () => els.paletteMenu.classList.add("hidden"));
  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
      if (state.prefs.themeMode === "system") applyTheme();
    });
  }

  // Modals
  els.privacyInfoBtn.addEventListener("click", () => els.privacyModal.classList.remove("hidden"));
  [els.privacyClose, els.privacyOk].forEach((b) =>
    b.addEventListener("click", () => els.privacyModal.classList.add("hidden"))
  );
  els.previewClose.addEventListener("click", () => els.previewModal.classList.add("hidden"));
  els.previewPrev.addEventListener("click", () => openPreview(state.previewIndex - 1));
  els.previewNext.addEventListener("click", () => openPreview(state.previewIndex + 1));
  els.previewRotL.addEventListener("click", () => {
    const pg = state.pages[state.previewIndex];
    if (pg) { rotatePage(pg.uid, -90); openPreview(state.previewIndex); }
  });
  els.previewRotR.addEventListener("click", () => {
    const pg = state.pages[state.previewIndex];
    if (pg) { rotatePage(pg.uid, 90); openPreview(state.previewIndex); }
  });

  // Keyboard shortcuts
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); undo(); }
    else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") { e.preventDefault(); redo(); }
    else if (e.key === "Escape") {
      els.previewModal.classList.add("hidden");
      els.privacyModal.classList.add("hidden");
    } else if (state.selectedUid && (e.key === "Delete" || e.key === "Backspace")) {
      removePage(state.selectedUid);
    } else if (state.selectedUid && e.key.toLowerCase() === "r") {
      rotatePage(state.selectedUid, e.shiftKey ? -90 : 90);
    }
  });

  async function pingCounter(action, key) {
    try {
      const resp = await fetch(`${COUNTER_BASE}/${action}/${COUNTER_NS}/${key}`, {
        method: "GET",
        mode: "cors",
        cache: "no-store",
      });
      if (!resp.ok) return null;
      const data = await resp.json();
      return typeof data.value === "number" ? data.value : null;
    } catch {
      return null;
    }
  }

  function formatCount(val) {
    if (typeof val !== "number") return "—";
    return val.toLocaleString();
  }

  async function initUsageCounters() {
    let alreadyCounted = false;
    try {
      alreadyCounted = sessionStorage.getItem(VISIT_SESSION_KEY) === "1";
    } catch {
      alreadyCounted = false;
    }

    const visitAction = alreadyCounted ? "get" : "hit";
    const [visits, merges] = await Promise.all([
      pingCounter(visitAction, "visits"),
      pingCounter("get", "merges"),
    ]);

    if (!alreadyCounted && visits !== null) {
      try { sessionStorage.setItem(VISIT_SESSION_KEY, "1"); } catch { /* ignore */ }
    }
    if (els.usageVisits) els.usageVisits.textContent = formatCount(visits);
    if (els.usageMerges) els.usageMerges.textContent = formatCount(merges !== null ? merges : 0);
  }

  async function incrementMergeCounter() {
    const merges = await pingCounter("hit", "merges");
    if (merges !== null && els.usageMerges) {
      els.usageMerges.textContent = formatCount(merges);
    }
  }

  applyTheme();
  renderAll();
  initUsageCounters();
})();
