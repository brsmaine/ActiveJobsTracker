let statusTimeout;
let deadlinesOnly = false;
let overdueOnly = false;
let selectedRowSid = null;
let currentSortCol = 1;
let sortAsc = true;
const dbName = document.body.dataset.dbName || "";
const POLL_INTERVAL_MS = 30000;
const pendingDeactivatedSids = new Set();

const BOOL_COL_DEFS = [
    ["active", ""],
    ["drone", ""],
    ["wetlands", ""],
    ["schedule_chris", "col-green"],
    ["res_dept", "col-blue"],
    ["field_work", "col-green"],
    ["cad", "col-pink"],
    ["res_dept_2", "col-blue"],
    ["chris_2nd_visit", "col-green"],
    ["cad_changes", "col-pink"],
    ["review_by_nick", "col-orange"],
    ["back_to_cad_or_research", ""],
    ["nicholas_review_2", "col-orange"],
    ["prelim_to_client", ""],
    ["response_client", ""],
    ["remove_prelim", ""],
    ["invoicing", "col-yellow"],
    ["finalize_plan", ""],
    ["close_case_gis", ""],
    ["three_copies", ""],
    ["file_w_registry", ""]
];

function showStatus(type, msg) {
    const statusEl = document.getElementById("status-msg");
    if (!statusEl) return;
    clearTimeout(statusTimeout);
    statusEl.className = "visible " + type;
    statusEl.textContent = msg;
    if (type === "success") {
        statusTimeout = setTimeout(() => {
            statusEl.classList.remove("visible");
        }, 2200);
    }
}

function setSelectedRow(tr) {
    if (!tr) return;
    const tbody = tr.closest("tbody");
    if (!tbody) return;

    tbody.querySelectorAll("tr.row-selected").forEach(row => row.classList.remove("row-selected"));
    tr.classList.add("row-selected");
    selectedRowSid = tr.dataset.sid || null;
}

function initRowSelection() {
    const tbody = document.querySelector("#jobs-table tbody");
    if (!tbody) return;

    const selectRow = (event) => {
        const tr = event.target.closest("tr");
        if (!tr || !tbody.contains(tr)) return;
        setSelectedRow(tr);
    };
    tbody.addEventListener("click", selectRow);
    tbody.addEventListener("focusin", selectRow);
}

function selectLinkedJob() {
    const jobId = new URLSearchParams(window.location.search).get("job");
    if (jobId === null) return;

    const rows = document.querySelectorAll("#jobs-table tbody tr");
    const row = Array.from(rows).find(candidate => candidate.dataset.sid === jobId);
    if (!row) {
        showStatus("error-toast", "The linked job is not available in the active tracker.");
        return;
    }

    setSelectedRow(row);
    row.scrollIntoView({ block: "center", inline: "nearest" });
}

function updateLastSyncLabel() {
    const el = document.getElementById("last-sync");
    if (!el) return;
    const now = new Date();
    el.textContent = "Updated " + now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function classifyDeadlineInput(inputEl) {
    const val = inputEl.value;
    inputEl.classList.remove("has-deadline", "soon-deadline", "overdue-deadline", "future-deadline");
    const tr = inputEl.closest("tr");
    if (tr) {
        tr.dataset.hasDeadline = val ? "1" : "0";
        tr.dataset.isOverdue = "0";
    }
    if (!val) return;

    inputEl.classList.add("has-deadline");
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const parts = val.split("-").map(Number);
    const due = new Date(parts[0], parts[1] - 1, parts[2]);
    const diffDays = Math.round((due - today) / 86400000);

    if (diffDays < 0) {
        inputEl.classList.add("overdue-deadline");
        if (tr) tr.dataset.isOverdue = "1";
    } else if (diffDays > 14) {
        inputEl.classList.add("future-deadline");
    } else {
        inputEl.classList.add("soon-deadline");
    }
}

function classifyAllDeadlines() {
    document.querySelectorAll('input[data-field="is_there_a_deadline"]').forEach(classifyDeadlineInput);
}

function rebuildOwnerFilter() {
    const select = document.getElementById("owner-filter");
    if (!select) return;
    const currentVal = select.value;
    const owners = new Set();

    document.querySelectorAll("#jobs-table tbody tr").forEach(tr => {
        if (pendingDeactivatedSids.has(tr.dataset.sid)) return;
        const inp = tr.querySelector("input.owner-input");
        const val = inp ? inp.value.trim() : "";
        if (val) owners.add(val);
    });

    const sortedOwners = Array.from(owners).sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base" }));
    select.innerHTML = '<option value="">All Owners</option>';
    sortedOwners.forEach(owner => {
        const opt = document.createElement("option");
        opt.value = owner;
        opt.textContent = owner;
        select.appendChild(opt);
    });

    if (currentVal && owners.has(currentVal)) {
        select.value = currentVal;
    }
}

function askConfirmation(title, htmlMessage) {
    return new Promise(resolve => {
        const modal = document.getElementById("confirm-modal");
        const titleEl = document.getElementById("confirm-modal-title");
        const bodyEl = document.getElementById("confirm-modal-body");
        const cancelBtn = document.getElementById("confirm-cancel-btn");
        const okBtn = document.getElementById("confirm-ok-btn");

        titleEl.textContent = title;
        bodyEl.innerHTML = htmlMessage;
        modal.classList.add("open");
        cancelBtn.focus();

        function cleanup(result) {
            modal.classList.remove("open");
            cancelBtn.removeEventListener("click", onCancel);
            okBtn.removeEventListener("click", onConfirm);
            modal.removeEventListener("click", onBackdrop);
            document.removeEventListener("keydown", onKeyDown);
            resolve(result);
        }

        function onCancel() { cleanup(false); }
        function onConfirm() { cleanup(true); }
        function onBackdrop(e) { if (e.target === modal) cleanup(false); }
        function onKeyDown(e) { if (e.key === "Escape") cleanup(false); }

        cancelBtn.addEventListener("click", onCancel);
        okBtn.addEventListener("click", onConfirm);
        modal.addEventListener("click", onBackdrop);
        document.addEventListener("keydown", onKeyDown);
    });
}

function rebuildRowSearchText(tr) {
    const jobNo = tr.querySelector(".job-col")?.textContent.trim() || "";
    const clientName = tr.querySelector(".client-col")?.textContent.trim() || "";
    const revNo = tr.children[4]?.textContent.trim() || "";
    const owner = tr.querySelector("input.owner-input")?.value.trim() || "";
    const locusAddr = tr.children[6]?.textContent.trim() || "";
    const town = tr.children[7]?.textContent.trim() || "";
    tr.dataset.search = `${jobNo} ${clientName} ${revNo} ${owner} ${locusAddr} ${town}`;
}

function initOverflowTooltips() {
    const tbody = document.querySelector("#jobs-table tbody");
    const tooltip = document.getElementById("overflow-tooltip");
    if (!tbody || !tooltip) return;

    let activeCell = null;
    let tooltipFadeTimeout;

    function hideTooltip() {
        clearTimeout(tooltipFadeTimeout);
        tooltip.classList.remove("visible");
        activeCell = null;
    }

    tbody.addEventListener("mouseover", (e) => {
        const cell = e.target.closest("td.truncate-cell");
        if (!cell || !tbody.contains(cell) || cell === activeCell) return;
        hideTooltip();
        const text = cell.textContent.trim();
        if (!text || (cell.scrollWidth <= cell.clientWidth && cell.scrollHeight <= cell.clientHeight)) return;

        activeCell = cell;
        tooltip.textContent = text;
        tooltip.classList.add("visible");
        positionTooltip(tooltip, e);
        tooltipFadeTimeout = setTimeout(hideTooltip, 3000);
    });

    tbody.addEventListener("mousemove", (e) => {
        if (activeCell) positionTooltip(tooltip, e);
    });
    tbody.addEventListener("mouseout", (e) => {
        if (activeCell && !activeCell.contains(e.relatedTarget)) hideTooltip();
    });
    document.querySelector(".table-wrapper").addEventListener("scroll", hideTooltip);
    window.addEventListener("resize", hideTooltip);
}

function applyDeactivatedRowVisuals(tr, rowSid) {
    if (!tr) return;
    pendingDeactivatedSids.add(String(rowSid));
    tr.dataset.deactivated = "1";

    Array.from(tr.children).forEach(td => {
        td.style.transition = "opacity 0.25s ease";
        td.style.opacity = "0.35";
    });

    const activeCell = tr.querySelector('td.check-cell[data-col="active"]');
    if (!activeCell) return;

    activeCell.style.opacity = "1";
    const cb = activeCell.querySelector('input[type="checkbox"]');
    if (cb) {
        cb.checked = false;
        cb.style.display = "none";
    }

    let undoBtn = activeCell.querySelector(".undo-deactivate-btn");
    if (!undoBtn) {
        undoBtn = document.createElement("button");
        undoBtn.type = "button";
        undoBtn.className = "undo-deactivate-btn";
        undoBtn.textContent = "Undo";
        undoBtn.title = "Restore job to active status";
        undoBtn.style.opacity = "1";
        undoBtn.style.backgroundColor = "#f59e0b";
        undoBtn.style.color = "#090d16";
        undoBtn.style.border = "1px solid #fbbf24";
        undoBtn.style.borderRadius = "5px";
        undoBtn.style.padding = "2px 8px";
        undoBtn.style.fontSize = "0.75rem";
        undoBtn.style.fontWeight = "700";
        undoBtn.style.cursor = "pointer";
        undoBtn.style.boxShadow = "0 0 10px rgba(245, 158, 11, 0.45)";
        undoBtn.onclick = (e) => {
            e.stopPropagation();
            undoDeactivateJob(rowSid);
        };
        activeCell.appendChild(undoBtn);
    }
}

function restoreDeactivatedRowVisuals(tr, rowSid) {
    if (!tr) return;
    pendingDeactivatedSids.delete(String(rowSid));
    delete tr.dataset.deactivated;

    Array.from(tr.children).forEach(td => {
        td.style.opacity = "";
    });

    const activeCell = tr.querySelector('td.check-cell[data-col="active"]');
    if (!activeCell) return;

    const undoBtn = activeCell.querySelector(".undo-deactivate-btn");
    if (undoBtn) undoBtn.remove();

    const cb = activeCell.querySelector('input[type="checkbox"]');
    if (cb) {
        cb.style.display = "";
        cb.checked = true;
    }
}

async function undoDeactivateJob(rowSid) {
    const tr = document.querySelector(`#jobs-table tbody tr[data-sid="${rowSid}"]`);
    showStatus("saving", "Restoring job...");

    try {
        const response = await fetch("update", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sid: Number(rowSid), field: "active", value: true })
        });
        const result = await response.json();

        if (result.success) {
            restoreDeactivatedRowVisuals(tr, rowSid);
            rebuildOwnerFilter();
            applyFilters();
            showStatus("success", `Restored job (SID ${rowSid})`);
        } else {
            showStatus("error-toast", `Error: ${result.error}`);
        }
    } catch (err) {
        showStatus("error-toast", "Network error restoring job.");
    }
}

async function saveOwner(inputEl, rowSid) {
    const newValue = inputEl.value.trim();
    const originalValue = inputEl.dataset.original || "";
    if (newValue === originalValue) return;

    const tr = inputEl.closest("tr");
    showStatus("saving", "Saving...");

    try {
        const response = await fetch("update", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sid: rowSid, field: "owner", value: newValue })
        });
        const result = await response.json();

        if (result.success) {
            inputEl.dataset.original = newValue;
            if (tr) rebuildRowSearchText(tr);
            rebuildOwnerFilter();
            applyFilters();
            showStatus("success", `Saved owner (SID ${rowSid})`);
        } else {
            inputEl.value = originalValue;
            showStatus("error-toast", `Error: ${result.error}`);
        }
    } catch (err) {
        inputEl.value = originalValue;
        showStatus("error-toast", "Network error saving owner.");
    }
}

async function handleCellClick(event, cell, rowSid, colName) {
    if (event.target.tagName === "INPUT" || event.target.tagName === "BUTTON") return;

    const tr = cell.closest("tr");
    const wasHighlighted = cell.classList.contains("highlighted");
    const prevHighlightedCell = tr.querySelector("td.check-cell.highlighted");

    tr.querySelectorAll("td.check-cell.highlighted").forEach(c => c.classList.remove("highlighted"));
    const newColValue = wasHighlighted ? null : colName;
    if (!wasHighlighted) {
        cell.classList.add("highlighted");
    }

    try {
        const response = await fetch("update", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sid: rowSid, field: "highlighted_col", value: newColValue })
        });
        const result = await response.json();
        if (!result.success) {
            cell.classList.remove("highlighted");
            if (prevHighlightedCell) prevHighlightedCell.classList.add("highlighted");
            showStatus("error-toast", `Highlight error: ${result.error}`);
        }
    } catch (err) {
        cell.classList.remove("highlighted");
        if (prevHighlightedCell) prevHighlightedCell.classList.add("highlighted");
        showStatus("error-toast", "Network error saving highlight.");
    }
}

async function updateDeadline(inputEl, rowSid, newValue) {
    classifyDeadlineInput(inputEl);
    applyFilters();
    await updateField(inputEl, rowSid, "is_there_a_deadline", newValue);
}

async function updateField(element, rowSid, field, newValue) {
    if (field === "active" && !newValue) {
        const tr = element.closest("tr");
        const jobNo = tr?.querySelector(".job-col")?.textContent.trim() || `SID ${rowSid}`;
        const confirmed = await askConfirmation(
            "Remove Job from Active Tracker?",
            `Unchecking <strong>Active</strong> will remove job <strong>${jobNo}</strong> from the active tracker view.<br><br>Are you sure you want to continue?`
        );
        if (!confirmed) {
            element.checked = true;
            return;
        }
    }

    showStatus("saving", "Saving...");

    try {
        const response = await fetch("update", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sid: rowSid, field: field, value: newValue })
        });
        const result = await response.json();

        if (result.success) {
            showStatus("success", `Saved ${field} (SID ${rowSid})`);
            if (field === "active" && !newValue) {
                const tr = element.closest("tr");
                applyDeactivatedRowVisuals(tr, rowSid);
                rebuildOwnerFilter();
                applyFilters();
            }
        } else {
            if (element.type === "checkbox") element.checked = !newValue;
            showStatus("error-toast", `Error: ${result.error}`);
        }
    } catch (err) {
        if (element.type === "checkbox") element.checked = !newValue;
        showStatus("error-toast", "Network error saving update.");
    }
}

function toggleDeadlineFilter() {
    deadlinesOnly = !deadlinesOnly;
    document.getElementById("deadline-filter-btn").classList.toggle("active", deadlinesOnly);
    applyFilters();
}

function toggleOverdueFilter() {
    overdueOnly = !overdueOnly;
    document.getElementById("overdue-filter-btn").classList.toggle("overdue-active", overdueOnly);
    applyFilters();
}

function clearSearch() {
    const input = document.getElementById("search-input");
    input.value = "";
    applyFilters();
    input.focus();
}

function applyFilters() {
    const input = document.getElementById("search-input");
    const clearBtn = document.getElementById("clear-search");
    const ownerSelect = document.getElementById("owner-filter");
    const query = input ? input.value.trim().toLowerCase() : "";
    const selectedOwner = ownerSelect ? ownerSelect.value : "";

    if (clearBtn) clearBtn.style.display = query ? "block" : "none";

    const rows = document.querySelectorAll("#jobs-table tbody tr");
    let activeTotal = 0;
    let visibleCount = 0;

    rows.forEach(row => {
        const isPendingDeactivated = pendingDeactivatedSids.has(row.dataset.sid);
        if (!isPendingDeactivated) {
            activeTotal++;
        }

        const searchText = (row.dataset.search || "").toLowerCase();
        const hasDeadline = row.dataset.hasDeadline === "1";
        const isOverdue = row.dataset.isOverdue === "1";
        const rowOwner = row.querySelector("input.owner-input")?.value.trim() || "";

        const matchesSearch = !query || searchText.includes(query);
        const matchesOwner = !selectedOwner || rowOwner === selectedOwner;
        const matchesDeadline = !deadlinesOnly || hasDeadline;
        const matchesOverdue = !overdueOnly || isOverdue;

        if (matchesSearch && matchesOwner && matchesDeadline && matchesOverdue) {
            row.style.display = "";
            if (!isPendingDeactivated) {
                visibleCount++;
            }
        } else {
            row.style.display = "none";
        }
    });

    const counter = document.getElementById("row-counter");
    if (counter) {
        counter.innerHTML = `Showing ${visibleCount} of ${activeTotal} active jobs &bull; ${dbName}`;
    }
}

function updateTrackerRowDisplay(tr, job) {
    const link = tr.children[0].querySelector("a");
    link.textContent = job.job_no == null ? "" : job.job_no;
    link.href = `priority?job=${encodeURIComponent(job.sid)}`;
    const priority = tr.children[1].querySelector(".priority-badge");
    priority.textContent = job.priority == null ? "" : String(job.priority);
    priority.dataset.level = Number.isInteger(job.priority) && job.priority >= 1 && job.priority <= 20 ? String(job.priority) : "";
    tr.children[2].textContent = job.client_name || "";
    tr.children[4].textContent = job.rev_no || "";
    tr.children[6].textContent = job.locus_addr || "";
    tr.children[7].textContent = job.town || "";
}

function createRowElement(job) {
    const tr = document.createElement("tr");
    tr.dataset.sid = job.sid;
    if (selectedRowSid !== null && String(selectedRowSid) === String(job.sid)) {
        tr.classList.add("row-selected");
    }

    let boolCellsHtml = "";
    BOOL_COL_DEFS.forEach(([col, colClass]) => {
        const isHl = job.highlighted_col === col ? "highlighted" : "";
        const isChecked = job[col] ? "checked" : "";
        boolCellsHtml += `
            <td class="center check-cell ${colClass} ${isHl}"
                data-col="${col}"
                onclick="handleCellClick(event, this, ${job.sid}, '${col}')">
                <input type="checkbox"
                       data-field="${col}"
                       ${isChecked}
                       onchange="updateField(this, ${job.sid}, '${col}', this.checked)">
            </td>`;
    });

    tr.innerHTML = `
        <td class="mono job-col sticky-col-1"><a></a></td>
        <td class="priority-col sticky-col-2"><span class="priority-select priority-badge" data-level=""></span></td>
        <td class="client-col truncate-cell sticky-col-3"></td>
        <td>
            <input type="date" data-field="start_date" value="${job.start_date || ""}"
                   onchange="updateField(this, ${job.sid}, 'start_date', this.value)">
        </td>
        <td class="mono"></td>
        <td>
            <input type="text" class="owner-input" data-field="owner"
                   value="" data-original="" placeholder="Enter owner..."
                   onchange="saveOwner(this, ${job.sid})"
                   onkeydown="if(event.key==='Enter'){this.blur();}">
        </td>
        <td class="locus-col truncate-cell"></td>
        <td></td>
        <td>
            <input type="date" data-field="is_there_a_deadline" value="${job.is_there_a_deadline || ""}"
                   onchange="updateDeadline(this, ${job.sid}, this.value)">
        </td>
        ${boolCellsHtml}
        <td>
            <input type="date" data-field="date_file_closed" value="${job.date_file_closed || ""}"
                   onchange="updateField(this, ${job.sid}, 'date_file_closed', this.value)">
        </td>
    `;

    updateTrackerRowDisplay(tr, job);
    const ownerInp = tr.querySelector("input.owner-input");
    ownerInp.value = job.owner || "";
    ownerInp.dataset.original = job.owner || "";

    classifyDeadlineInput(tr.querySelector('input[data-field="is_there_a_deadline"]'));
    rebuildRowSearchText(tr);
    return tr;
}

async function syncJobsFromServer(isManual = false) {
    const tbody = document.querySelector("#jobs-table tbody");
    if (!tbody) return;

    if (isManual) {
        pendingDeactivatedSids.clear();
    }

    try {
        const response = await fetch("api/jobs");
        const data = await response.json();
        if (!data.success || !Array.isArray(data.rows)) return;

        const activeEl = document.activeElement;
        const incomingSids = new Set(data.rows.map(r => String(r.sid)));

        if (selectedRowSid !== null && !incomingSids.has(String(selectedRowSid))) {
            selectedRowSid = null;
        }

        Array.from(tbody.querySelectorAll("tr")).forEach(tr => {
            const sidStr = tr.dataset.sid;
            if (!isManual && pendingDeactivatedSids.has(sidStr)) {
                return;
            }
            if (!incomingSids.has(sidStr)) {
                tr.remove();
            }
        });

        data.rows.forEach(job => {
            const sidStr = String(job.sid);
            if (!isManual && pendingDeactivatedSids.has(sidStr)) {
                return;
            }

            let tr = tbody.querySelector(`tr[data-sid="${sidStr}"]`);
            if (!tr) {
                tr = createRowElement(job);
                tbody.prepend(tr);
                return;
            }

            updateTrackerRowDisplay(tr, job);

            const startInp = tr.querySelector('input[data-field="start_date"]');
            if (startInp && activeEl !== startInp) startInp.value = job.start_date || "";

            const ownerInp = tr.querySelector('input[data-field="owner"]');
            if (ownerInp && activeEl !== ownerInp) {
                ownerInp.value = job.owner || "";
                ownerInp.dataset.original = job.owner || "";
            }

            const deadlineInp = tr.querySelector('input[data-field="is_there_a_deadline"]');
            if (deadlineInp && activeEl !== deadlineInp) {
                deadlineInp.value = job.is_there_a_deadline || "";
                classifyDeadlineInput(deadlineInp);
            }

            const closedInp = tr.querySelector('input[data-field="date_file_closed"]');
            if (closedInp && activeEl !== closedInp) closedInp.value = job.date_file_closed || "";

            BOOL_COL_DEFS.forEach(([col]) => {
                const cell = tr.querySelector(`td.check-cell[data-col="${col}"]`);
                if (!cell) return;
                cell.classList.toggle("highlighted", job.highlighted_col === col);
                const cb = cell.querySelector('input[type="checkbox"]');
                if (cb && activeEl !== cb) cb.checked = Boolean(job[col]);
            });

            rebuildRowSearchText(tr);
        });

        sortTrackerRows();
        rebuildOwnerFilter();
        applyFilters();
        updateLastSyncLabel();
        if (isManual) showStatus("success", "Synced latest jobs");
    } catch (err) {
        if (isManual) showStatus("error-toast", "Failed to refresh jobs.");
    }
}

function exportVisibleCSV() {
    const table = document.getElementById("jobs-table");
    if (!table) return;

    const headers = Array.from(table.querySelectorAll("thead th")).map(th =>
        `"${th.textContent.replace(/[▲▼]/g, "").trim().replace(/"/g, '""')}"`
    );
    const csvLines = [headers.join(",")];

    const visibleRows = Array.from(table.querySelectorAll("tbody tr")).filter(
        tr => tr.style.display !== "none" && !pendingDeactivatedSids.has(tr.dataset.sid)
    );
    visibleRows.forEach(tr => {
        const cols = Array.from(tr.children).map(td => {
            const cb = td.querySelector('input[type="checkbox"]');
            if (cb) return cb.checked ? "Yes" : "No";
            const inp = td.querySelector("input");
            const raw = inp ? inp.value.trim() : td.textContent.trim();
            return `"${raw.replace(/"/g, '""')}"`;
        });
        csvLines.push(cols.join(","));
    });

    const blob = new Blob([csvLines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const dateStamp = new Date().toISOString().slice(0, 10);
    a.href = url;
    a.download = `BRS_Active_Jobs_${dateStamp}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    showStatus("success", `Exported ${visibleRows.length} rows`);
}

function getCellSortValue(row, colIndex) {
    const cell = row.children[colIndex];
    if (!cell) return "";

    const checkbox = cell.querySelector('input[type="checkbox"]');
    if (checkbox) {
        return checkbox.checked ? 1 : 0;
    }

    const input = cell.querySelector("input");
    if (input) {
        return input.value.trim();
    }

    return cell.textContent.trim();
}

function initHeaderTooltips() {
    const tooltip = document.getElementById("header-tooltip");
    const ttTitle = document.getElementById("tt-title");
    const ttBody = document.getElementById("tt-body");
    if (!tooltip) return;

    let tooltipFadeTimeout;

    function scheduleTooltipFade() {
        clearTimeout(tooltipFadeTimeout);
        tooltipFadeTimeout = setTimeout(() => {
            tooltip.classList.remove("visible");
        }, 5000);
    }

    document.querySelectorAll("#jobs-table thead th[data-tip]").forEach(th => {
        th.addEventListener("mouseenter", (e) => {
            ttTitle.textContent = th.dataset.tipTitle || th.textContent.trim();
            ttBody.textContent = th.dataset.tip || "";
            tooltip.classList.add("visible");
            positionTooltip(tooltip, e);
            scheduleTooltipFade();
        });

        th.addEventListener("mousemove", (e) => positionTooltip(tooltip, e));

        th.addEventListener("mouseleave", () => {
            clearTimeout(tooltipFadeTimeout);
            tooltip.classList.remove("visible");
        });
    });
}

function positionTooltip(tooltip, e) {
    const pad = 12;
    const rect = tooltip.getBoundingClientRect();
    let left = e.clientX + pad;
    let top = e.clientY + 18;

    if (left + rect.width > window.innerWidth - pad) {
        left = window.innerWidth - rect.width - pad;
    }
    if (top + rect.height > window.innerHeight - pad) {
        top = e.clientY - rect.height - pad;
    }
    tooltip.style.left = `${Math.max(pad, left)}px`;
    tooltip.style.top = `${Math.max(pad, top)}px`;
}

function sortTrackerRows() {
    const tbody = document.querySelector("#jobs-table tbody");
    if (!tbody) return;

    const rows = Array.from(tbody.querySelectorAll("tr"));
    rows.sort((rowA, rowB) => {
        const valA = getCellSortValue(rowA, currentSortCol);
        const valB = getCellSortValue(rowB, currentSortCol);

        if (valA === "" && valB === "") return 0;
        if (valA === "") return 1;
        if (valB === "") return -1;

        if (currentSortCol === 1) {
            const priorityA = Number(valA);
            const priorityB = Number(valB);
            const groupA = priorityA >= 1 && priorityA <= 20 ? 0 : 1;
            const groupB = priorityB >= 1 && priorityB <= 20 ? 0 : 1;
            if (groupA !== groupB) return groupA - groupB;
            return sortAsc ? priorityA - priorityB : priorityB - priorityA;
        }
        if (typeof valA === "number" && typeof valB === "number") {
            return sortAsc ? valA - valB : valB - valA;
        }
        const comparison = String(valA).localeCompare(String(valB), undefined, {
            numeric: true,
            sensitivity: "base"
        });
        return sortAsc ? comparison : -comparison;
    });

    const fragment = document.createDocumentFragment();
    rows.forEach(row => fragment.appendChild(row));
    tbody.appendChild(fragment);
}

function initTableSorting() {
    const table = document.getElementById("jobs-table");
    if (!table) return;

    const headers = Array.from(table.querySelectorAll("thead th"));
    headers.forEach((th, colIndex) => {
        th.classList.add("sortable");
        th.addEventListener("click", () => {
            if (currentSortCol === colIndex) {
                sortAsc = !sortAsc;
            } else {
                currentSortCol = colIndex;
                sortAsc = true;
            }
            headers.forEach(header => {
                header.classList.remove("sort-asc", "sort-desc");
                header.removeAttribute("aria-sort");
            });
            th.classList.add(sortAsc ? "sort-asc" : "sort-desc");
            th.setAttribute("aria-sort", sortAsc ? "ascending" : "descending");
            sortTrackerRows();
        });
    });
}

document.addEventListener("DOMContentLoaded", () => {
    classifyAllDeadlines();
    rebuildOwnerFilter();
    initOverflowTooltips();
    initRowSelection();
    initHeaderTooltips();
    initTableSorting();
    selectLinkedJob();
    updateLastSyncLabel();
    setInterval(() => syncJobsFromServer(false), POLL_INTERVAL_MS);
});
