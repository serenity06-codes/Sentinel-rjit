/* ==========================================================================
   Admin console — authentication, analytics, triage, and case management
   ========================================================================== */

(() => {
    "use strict";

    const {
        api,
        clearAdminToken,
        copyText,
        downloadCsv,
        escapeHtml,
        formatDate,
        formatHours,
        formatNumber,
        getAdminToken,
        icon,
        initials,
        onReady,
        priorityBadge,
        qs,
        qsa,
        setAdminToken,
        statusBadge,
        statusIcon,
        timeAgo,
        titleCase,
        toast,
        toneForStatus,
        truncate,
    } = window.RJIT;

    const STATUS_ORDER = ["Pending", "Acknowledged", "In Progress", "Resolved", "Rejected", "Reopened"];
    const STATUS_COLORS = {
        Pending: "#f59e0b",
        Acknowledged: "#38bdf8",
        "In Progress": "#818cf8",
        Resolved: "#34d399",
        Rejected: "#fb7185",
        Reopened: "#fbbf24",
    };

    const state = {
        stats: null,
        categories: [],
        currentView: "overview",
        filters: {
            status: "",
            category: "",
            priority: "",
            q: "",
            page: 1,
            per_page: 10,
        },
        feedbackPage: 1,
        feedbackPerPage: 6,
        drawerTracking: null,
    };

    const dom = {};

    onReady(() => {
        cacheDom();
        bindLogin();
        bindNavigation();
        bindFilters();
        bindTables();
        bindFeedback();
        bindDrawer();
        bindTopbar();
        if (getAdminToken()) {
            verifySession();
        } else {
            showLogin();
        }
    });

    function cacheDom() {
        dom.authView = qs("#authView");
        dom.appView = qs("#appView");

        dom.loginForm = qs("#loginForm");
        dom.adminToken = qs("#adminToken");
        dom.loginBtn = qs("#loginBtn");
        dom.loginError = qs("#loginError");
        dom.toggleToken = qs("#toggleToken");
        dom.fillDemoToken = qs("#fillDemoToken");

        dom.sidebar = qs("#sidebar");
        dom.sidebarToggle = qs("#sidebarToggle");
        dom.sidebarScrim = qs("#sidebarScrim");
        dom.logoutBtn = qs("#logoutBtn");
        dom.navOpenCount = qs("#navOpenCount");
        dom.viewTitle = qs("#viewTitle");

        dom.viewOverview = qs("#view-overview");
        dom.viewComplaints = qs("#view-complaints");
        dom.viewFeedback = qs("#view-feedback");

        dom.kpiTotal = qs("#kpiTotal");
        dom.kpiTotalSub = qs("#kpiTotalSub");
        dom.kpiOpen = qs("#kpiOpen");
        dom.kpiOpenSub = qs("#kpiOpenSub");
        dom.kpiResolved = qs("#kpiResolved");
        dom.kpiResolvedSub = qs("#kpiResolvedSub");
        dom.kpiAvg = qs("#kpiAvg");
        dom.kpiAvgSub = qs("#kpiAvgSub");
        dom.kpiCsat = qs("#kpiCsat");
        dom.kpiCsatSub = qs("#kpiCsatSub");
        dom.overviewStamp = qs("#overviewStamp");
        dom.lastSync = qs("#lastSync");

        dom.trendChart = qs("#trendChart");
        dom.trendTotal = qs("#trendTotal");
        dom.statusDonut = qs("#statusDonut");
        dom.donutTotal = qs("#donutTotal");
        dom.statusLegend = qs("#statusLegend");
        dom.categoryBars = qs("#categoryBars");
        dom.recentList = qs("#recentList");

        dom.statusChips = qs("#statusChips");
        dom.categoryFilter = qs("#categoryFilter");
        dom.priorityFilter = qs("#priorityFilter");
        dom.clearFilters = qs("#clearFilters");
        dom.resultCount = qs("#resultCount");
        dom.complaintsTableWrap = qs("#complaintsTableWrap");
        dom.complaintsTable = qs("#complaintsTable");
        dom.complaintsEmpty = qs("#complaintsEmpty");
        dom.complaintsPagination = qs("#complaintsPagination");

        dom.feedbackAverage = qs("#feedbackAverage");
        dom.feedbackStars = qs("#feedbackStars");
        dom.feedbackCount = qs("#feedbackCount");
        dom.feedbackDistribution = qs("#feedbackDistribution");
        dom.feedbackList = qs("#feedbackList");
        dom.feedbackPagination = qs("#feedbackPagination");
        dom.feedbackStamp = qs("#feedbackStamp");

        dom.globalSearchForm = qs("#globalSearchForm");
        dom.globalSearch = qs("#globalSearch");
        dom.exportBtn = qs("#exportBtn");
        dom.refreshBtn = qs("#refreshBtn");

        dom.detailDrawer = qs("#detailDrawer");
        dom.drawerTitle = qs("#drawerTitle");
        dom.drawerBody = qs("#drawerBody");
        dom.closeDrawer = qs("#closeDrawer");
        dom.drawerBackdrop = qs("#drawerBackdrop");
    }

    /* ======================================================================
       Authentication
       ====================================================================== */

    function bindLogin() {
        dom.loginForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            hideAlert(dom.loginError);
            const token = dom.adminToken.value.trim();
            if (!token) {
                showAlert(dom.loginError, "Enter the admin token to continue.");
                return;
            }

            setLoading(dom.loginBtn, true, "Checking…");
            try {
                await api("/admin/session", { method: "POST", body: { token } });
                setAdminToken(token);
                dom.adminToken.value = "";
                await enterApp();
                toast("Welcome back. Dashboard loaded.", "success");
            } catch (error) {
                showAlert(dom.loginError, error.message || "Could not verify that token.");
            } finally {
                setLoading(dom.loginBtn, false);
            }
        });

        dom.toggleToken.addEventListener("click", () => {
            const visible = dom.adminToken.type === "text";
            dom.adminToken.type = visible ? "password" : "text";
            updateTokenToggle(!visible);
        });

        dom.fillDemoToken.addEventListener("click", () => {
            dom.adminToken.value = "admin@123";
            dom.adminToken.type = "text";
            updateTokenToggle(true);
            dom.adminToken.focus();
        });
    }

    function updateTokenToggle(visible) {
        dom.toggleToken.innerHTML = icon(visible ? "eye-off" : "eye", 17);
        dom.toggleToken.setAttribute("aria-label", visible ? "Hide token" : "Show token");
    }

    async function verifySession() {
        try {
            await api("/admin/session", { auth: true });
            await enterApp();
        } catch (error) {
            clearAdminToken();
            showLogin(
                error.status === 401
                    ? "Your admin session expired. Sign in again."
                    : error.message,
            );
        }
    }

    async function enterApp() {
        dom.authView.hidden = true;
        dom.appView.hidden = false;
        await Promise.allSettled([loadCategories(), switchView("overview")]);
    }

    function showLogin(message = "") {
        closeDrawer();
        closeSidebar();
        dom.appView.hidden = true;
        dom.authView.hidden = false;
        if (message) {
            showAlert(dom.loginError, message);
        } else {
            hideAlert(dom.loginError);
        }
        dom.adminToken.value = "";
        dom.adminToken.type = "password";
        updateTokenToggle(false);
        setTimeout(() => dom.adminToken.focus(), 80);
    }

    function handleApiError(error, fallback = "Something went wrong.") {
        if (error && error.status === 401) {
            clearAdminToken();
            showLogin("Your admin session expired. Sign in again.");
            return true;
        }
        toast(error?.message || fallback, "danger");
        return false;
    }

    /* ======================================================================
       Navigation
       ====================================================================== */

    function bindNavigation() {
        qsa("[data-view]").forEach((button) => {
            button.addEventListener("click", () => switchView(button.dataset.view));
        });

        qsa("[data-goto]").forEach((button) => {
            button.addEventListener("click", () => switchView(button.dataset.goto));
        });

        dom.sidebarToggle.addEventListener("click", () => {
            const open = dom.appView.classList.toggle("sidebar-open");
            dom.sidebarToggle.setAttribute("aria-expanded", String(open));
            dom.sidebarToggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
            dom.sidebarScrim.hidden = !open;
        });

        dom.sidebarScrim.addEventListener("click", closeSidebar);

        dom.logoutBtn.addEventListener("click", () => {
            clearAdminToken();
            state.stats = null;
            state.categories = [];
            showLogin();
            toast("Signed out of the console.", "success");
        });
    }

    async function switchView(view) {
        const valid = ["overview", "complaints", "feedback"];
        if (!valid.includes(view)) view = "overview";
        state.currentView = view;

        qsa("[data-view]").forEach((button) => {
            button.classList.toggle("active", button.dataset.view === view);
        });

        dom.viewOverview.hidden = view !== "overview";
        dom.viewComplaints.hidden = view !== "complaints";
        dom.viewFeedback.hidden = view !== "feedback";

        dom.viewTitle.textContent =
            { overview: "Overview", complaints: "Complaints", feedback: "Feedback" }[view];
        closeSidebar();

        if (view === "overview") {
            await loadStats();
        } else if (view === "complaints") {
            await loadComplaints();
        } else {
            await ensureStats();
            await loadFeedback();
        }
    }

    function closeSidebar() {
        dom.appView.classList.remove("sidebar-open");
        dom.sidebarToggle.setAttribute("aria-expanded", "false");
        dom.sidebarToggle.setAttribute("aria-label", "Open navigation");
        dom.sidebarScrim.hidden = true;
    }

    /* ======================================================================
       Top bar actions
       ====================================================================== */

    function bindTopbar() {
        dom.globalSearchForm.addEventListener("submit", (event) => {
            event.preventDefault();
            state.filters.q = dom.globalSearch.value.trim();
            state.filters.page = 1;
            switchView("complaints");
        });

        dom.refreshBtn.addEventListener("click", async () => {
            const iconElement = dom.refreshBtn.querySelector(".icon");
            iconElement?.classList.add("spin");
            dom.refreshBtn.disabled = true;
            try {
                await loadStats();
                if (state.currentView === "complaints") await loadComplaints();
                if (state.currentView === "feedback") await loadFeedback();
                toast("Dashboard refreshed.", "success");
            } finally {
                iconElement?.classList.remove("spin");
                dom.refreshBtn.disabled = false;
            }
        });

        dom.exportBtn.addEventListener("click", async () => {
            const original = dom.exportBtn.innerHTML;
            dom.exportBtn.disabled = true;
            dom.exportBtn.textContent = "Exporting…";
            try {
                const filename = await downloadCsv(`/admin/export.csv${buildComplaintQuery(false)}`);
                toast(`Exported ${filename}.`, "success");
            } catch (error) {
                handleApiError(error, "Could not export complaints.");
            } finally {
                dom.exportBtn.disabled = false;
                dom.exportBtn.innerHTML = original;
            }
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape") {
                if (dom.detailDrawer.classList.contains("open")) closeDrawer();
                else closeSidebar();
            }
        });
    }

    /* ======================================================================
       Categories & filters
       ====================================================================== */

    async function loadCategories() {
        try {
            const payload = await api("/categories");
            state.categories = payload.data.categories || [];
            dom.categoryFilter.innerHTML =
                `<option value="">All categories</option>` +
                state.categories
                    .map(
                        (category) =>
                            `<option value="${escapeHtml(category.slug)}">${escapeHtml(category.label)}</option>`,
                    )
                    .join("");
            dom.categoryFilter.value = state.filters.category;
        } catch {
            /* The admin dashboard still works without the category filter. */
        }
    }

    function bindFilters() {
        dom.statusChips.addEventListener("click", (event) => {
            const chip = event.target.closest(".chip");
            if (!chip) return;
            qsa(".chip", dom.statusChips).forEach((button) => button.classList.remove("active"));
            chip.classList.add("active");
            state.filters.status = chip.dataset.status || "";
            state.filters.page = 1;
            loadComplaints();
        });

        dom.categoryFilter.addEventListener("change", () => {
            state.filters.category = dom.categoryFilter.value;
            state.filters.page = 1;
            loadComplaints();
        });

        dom.priorityFilter.addEventListener("change", () => {
            state.filters.priority = dom.priorityFilter.value;
            state.filters.page = 1;
            loadComplaints();
        });

        dom.clearFilters.addEventListener("click", () => {
            state.filters = { status: "", category: "", priority: "", q: "", page: 1, per_page: 10 };
            qsa(".chip", dom.statusChips).forEach((button) => {
                button.classList.toggle("active", !button.dataset.status);
            });
            dom.categoryFilter.value = "";
            dom.priorityFilter.value = "";
            dom.globalSearch.value = "";
            loadComplaints();
        });
    }

    function buildComplaintQuery(paged = true) {
        const params = new URLSearchParams();
        if (state.filters.status) params.set("status", state.filters.status);
        if (state.filters.category) params.set("category", state.filters.category);
        if (state.filters.priority) params.set("priority", state.filters.priority);
        if (state.filters.q) params.set("q", state.filters.q);
        if (paged) {
            params.set("page", String(state.filters.page));
            params.set("per_page", String(state.filters.per_page));
        }
        const query = params.toString();
        return query ? `?${query}` : "";
    }

    /* ======================================================================
       Analytics & overview
       ====================================================================== */

    async function loadStats() {
        dom.overviewStamp.textContent = "Refreshing…";
        try {
            const payload = await api("/admin/stats", { auth: true });
            state.stats = payload.data;
            renderStats(state.stats);
            setLastSync();
        } catch (error) {
            dom.overviewStamp.textContent = "Unavailable";
            handleApiError(error, "Could not load dashboard stats.");
        }
    }

    function renderStats(stats) {
        const totals = stats.totals || {};
        const feedback = stats.feedback || {};

        dom.kpiTotal.textContent = formatNumber(totals.all);
        dom.kpiTotalSub.textContent = `${formatNumber(totals.today)} reported today`;

        dom.kpiOpen.textContent = formatNumber(totals.open);
        dom.kpiOpenSub.textContent = totals.overdue
            ? `${formatNumber(totals.overdue)} overdue by SLA`
            : "No overdue cases";
        dom.kpiOpenSub.classList.toggle("text-danger", Number(totals.overdue) > 0);

        dom.kpiResolved.textContent = formatNumber(totals.resolved);
        dom.kpiResolvedSub.textContent = `${Math.round(Number(stats.resolution_rate || 0))}% resolution rate`;

        dom.kpiAvg.textContent = stats.avg_resolution_hours
            ? formatHours(stats.avg_resolution_hours)
            : "—";
        dom.kpiAvgSub.textContent = `${Math.round(Number(stats.sla_compliance || 0))}% within SLA`;

        dom.kpiCsat.textContent = feedback.average ? Number(feedback.average).toFixed(1) : "—";
        dom.kpiCsatSub.textContent = feedback.count
            ? `${formatNumber(feedback.count)} rating${Number(feedback.count) === 1 ? "" : "s"}`
            : "No feedback yet";

        dom.navOpenCount.textContent = formatNumber(totals.open);
        dom.overviewStamp.textContent = "Live snapshot";

        renderTrend(stats.trend || []);
        renderDonut(stats.by_status || {}, Number(totals.all || 0));
        renderCategoryBars(stats.by_category || []);
        renderRecent(stats.recent || []);
        renderFeedbackSummary(feedback);
    }

    function renderTrend(trend) {
        const rows = trend.length
            ? trend
            : Array.from({ length: 14 }, (_, index) => ({
                  date: "",
                  label: `Day ${index + 1}`,
                  count: 0,
              }));
        const max = Math.max(...rows.map((row) => Number(row.count) || 0), 1);
        const totalReports = rows.reduce((sum, row) => sum + (Number(row.count) || 0), 0);
        dom.trendTotal.textContent = `${formatNumber(totalReports)} report${totalReports === 1 ? "" : "s"}`;

        dom.trendChart.innerHTML = `<div class="trend-bars">${rows
            .map((row, index) => {
                const height = Math.max(4, Math.round((Number(row.count) / max) * 100));
                const day = row.date ? row.date.slice(8) : "";
                return `
                    <div class="trend-col">
                        <div class="trend-bar-wrap">
                            <span class="trend-bar" style="height:${height}%"
                                  title="${escapeHtml(row.label)}: ${formatNumber(row.count)} report${Number(row.count) === 1 ? "" : "s"}"></span>
                        </div>
                        <span class="trend-label">${index % 2 === 0 ? escapeHtml(day) : ""}</span>
                    </div>`;
            })
            .join("")}</div>`;
        dom.trendChart.setAttribute(
            "aria-label",
            `Complaint volume over the last ${rows.length} days: ${rows.map((row) => row.count).join(", ")}`,
        );
    }

    function renderDonut(byStatus, total) {
        const segments = [];
        let cursor = 0;
        STATUS_ORDER.forEach((status) => {
            const count = Number(byStatus[status] || 0);
            if (!count || !total) return;
            const start = (cursor / total) * 360;
            cursor += count;
            const end = (cursor / total) * 360;
            segments.push(`${STATUS_COLORS[status]} ${start.toFixed(2)}deg ${end.toFixed(2)}deg`);
        });

        dom.statusDonut.style.background = segments.length
            ? `conic-gradient(${segments.join(", ")})`
            : "var(--surface-2)";
        dom.donutTotal.textContent = formatNumber(total);

        const present = STATUS_ORDER.filter((status) => Number(byStatus[status] || 0) > 0);
        dom.statusLegend.innerHTML = present.length
            ? present
                  .map(
                      (status) => `
                      <div class="legend-item">
                          <span class="legend-dot" style="background:${STATUS_COLORS[status]}"></span>
                          <span>${escapeHtml(status)}</span>
                          <strong>${formatNumber(byStatus[status])}</strong>
                      </div>`,
                  )
                  .join("")
            : `<p class="muted" style="font-size:0.72rem">No complaints yet.</p>`;
    }

    function renderCategoryBars(categories) {
        if (!categories.length) {
            dom.categoryBars.innerHTML = emptyState("bar-chart", "No category data", "Reports will appear here.");
            return;
        }
        const max = Math.max(...categories.map((category) => Number(category.count) || 0), 1);
        dom.categoryBars.innerHTML = categories
            .map((category) => {
                const count = Number(category.count) || 0;
                const width = count ? Math.max(2, Math.round((count / max) * 100)) : 0;
                return `
                    <div class="cat-row">
                        <div class="cat-meta">
                            <span class="cat-name">${icon(category.icon || "help", 14)} ${escapeHtml(category.short_label || category.label)}</span>
                            <span class="cat-count">${formatNumber(count)} total${category.open ? ` · ${formatNumber(category.open)} open` : ""}</span>
                        </div>
                        <div class="cat-track"><span style="width:${width}%"></span></div>
                    </div>`;
            })
            .join("");
    }

    function renderRecent(recent) {
        if (!recent.length) {
            dom.recentList.innerHTML = emptyState("inbox", "No reports yet", "New complaints will appear here.");
            return;
        }
        dom.recentList.innerHTML = recent
            .map(
                (complaint) => `
                <button class="recent-item tone-${toneForStatus(complaint.status)}" type="button" data-open="${escapeHtml(complaint.tracking_id)}">
                    <span class="recent-dot"></span>
                    <span class="recent-main">
                        <strong>${escapeHtml(complaint.category.short_label)} · ${escapeHtml(complaint.tracking_id)}</strong>
                        <small>${escapeHtml(truncate(complaint.complaint, 64))}</small>
                    </span>
                    <span class="recent-side">
                        ${statusBadge(complaint.status)}
                        <time>${timeAgo(complaint.created_at)}</time>
                    </span>
                </button>`,
            )
            .join("");
    }

    function renderFeedbackSummary(feedback) {
        const average = Number(feedback.average || 0);
        dom.feedbackAverage.textContent = average ? average.toFixed(1) : "0.0";
        dom.feedbackStars.innerHTML = starDisplay(average);
        dom.feedbackCount.textContent = feedback.count
            ? `${formatNumber(feedback.count)} rating${Number(feedback.count) === 1 ? "" : "s"}`
            : "No ratings yet";

        const distribution = feedback.distribution || {};
        const max = Math.max(...Object.values(distribution).map((value) => Number(value) || 0), 1);
        dom.feedbackDistribution.innerHTML = [5, 4, 3, 2, 1]
            .map((score) => {
                const count = Number(distribution[String(score)] || 0);
                return `
                    <div class="dist-row">
                        <span>${score}</span>
                        <div class="dist-track"><span style="width:${Math.round((count / max) * 100)}%"></span></div>
                        <strong>${formatNumber(count)}</strong>
                    </div>`;
            })
            .join("");
    }

    function starDisplay(value) {
        const filled = Math.max(0, Math.min(5, Math.round(Number(value) || 0)));
        return Array.from({ length: 5 }, (_, index) => {
            return `<span style="opacity:${index < filled ? 1 : 0.25}">${icon("star", 14)}</span>`;
        }).join("");
    }

    async function ensureStats() {
        if (!state.stats) {
            await loadStats();
        } else {
            renderFeedbackSummary(state.stats.feedback || {});
        }
    }

    function setLastSync() {
        dom.lastSync.textContent = `Synced ${new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
        })}`;
    }

    /* ======================================================================
       Complaints table
       ====================================================================== */

    async function loadComplaints() {
        dom.complaintsTableWrap.hidden = false;
        dom.complaintsEmpty.hidden = true;
        dom.complaintsTable.innerHTML = skeletonRows(6);
        dom.complaintsPagination.innerHTML = "";

        try {
            const payload = await api(`/admin/complaints${buildComplaintQuery(true)}`, { auth: true });
            const items = payload.data || [];
            const meta = payload.meta || {};

            dom.resultCount.textContent = `${formatNumber(meta.total || 0)} complaint${Number(meta.total) === 1 ? "" : "s"}`;

            if (!items.length) {
                dom.complaintsTableWrap.hidden = true;
                dom.complaintsEmpty.hidden = false;
                dom.complaintsEmpty.innerHTML = emptyState(
                    "search",
                    "No complaints match these filters",
                    "Try clearing the filters or searching for a different tracking ID.",
                );
                return;
            }

            dom.complaintsEmpty.hidden = true;
            dom.complaintsTableWrap.hidden = false;
            dom.complaintsTable.innerHTML = items.map(complaintRow).join("");
            renderPagination(dom.complaintsPagination, meta);
        } catch (error) {
            dom.complaintsTableWrap.hidden = true;
            dom.complaintsEmpty.hidden = false;
            dom.complaintsEmpty.innerHTML = emptyState(
                "alert-circle",
                "Could not load complaints",
                error.message || "Please try again.",
            );
            handleApiError(error, "Could not load complaints.");
        }
    }

    function complaintRow(complaint) {
        const who = complaint.is_anonymous ? "Anonymous" : complaint.name;
        return `
            <tr data-tracking="${escapeHtml(complaint.tracking_id)}" tabindex="0" aria-label="Open complaint ${escapeHtml(complaint.tracking_id)}">
                <td>
                    <div class="cell-title">${escapeHtml(complaint.tracking_id)}</div>
                    <div class="cell-sub">${escapeHtml(who)} · ${escapeHtml(truncate(complaint.complaint, 82))}</div>
                </td>
                <td>
                    <span class="category-pill">${icon(complaint.category.icon || "help", 14)} ${escapeHtml(complaint.category.short_label)}</span>
                </td>
                <td>${priorityBadge(complaint.priority)}</td>
                <td>${statusBadge(complaint.status)}</td>
                <td>
                    <div>${formatDate(complaint.created_at, { short: true })}</div>
                    <div class="cell-sub">${timeAgo(complaint.created_at)}</div>
                </td>
                <td>
                    ${
                        complaint.sla?.overdue
                            ? `<span class="badge tone-danger">Overdue</span>`
                            : `<span class="sla-target">${escapeHtml(String(complaint.category.sla_hours))}h target</span>`
                    }
                </td>
                <td><span class="row-chevron">${icon("chevron-right", 16)}</span></td>
            </tr>`;
    }

    function renderPagination(container, meta) {
        if (!meta || !meta.total) {
            container.innerHTML = "";
            return;
        }
        const start = (meta.page - 1) * meta.per_page + 1;
        const end = Math.min(meta.page * meta.per_page, meta.total);
        container.innerHTML = `
            <span>Showing <strong>${formatNumber(start)}–${formatNumber(end)}</strong> of <strong>${formatNumber(meta.total)}</strong></span>
            <div class="page-controls">
                <button class="page-btn" type="button" data-page="${meta.page - 1}" ${meta.has_prev ? "" : "disabled"}>Prev</button>
                <span class="page-current">Page ${meta.page} of ${meta.pages}</span>
                <button class="page-btn" type="button" data-page="${meta.page + 1}" ${meta.has_next ? "" : "disabled"}>Next</button>
            </div>`;
    }

    function skeletonRows(count) {
        const cell = `<td><div class="skeleton" style="height:12px;width:70%"></div></td>`;
        return Array.from({ length: count }, () => `<tr>${cell.repeat(7)}</tr>`).join("");
    }

    function bindTables() {
        dom.complaintsTable.addEventListener("click", (event) => {
            const row = event.target.closest("tr[data-tracking]");
            if (row) openDrawer(row.dataset.tracking);
        });

        dom.complaintsTable.addEventListener("keydown", (event) => {
            if (event.key !== "Enter" && event.key !== " ") return;
            const row = event.target.closest("tr[data-tracking]");
            if (row) {
                event.preventDefault();
                openDrawer(row.dataset.tracking);
            }
        });

        dom.recentList.addEventListener("click", (event) => {
            const item = event.target.closest("[data-open]");
            if (item) openDrawer(item.dataset.open);
        });

        dom.complaintsPagination.addEventListener("click", (event) => {
            const button = event.target.closest("[data-page]");
            if (!button || button.disabled) return;
            state.filters.page = Number(button.dataset.page);
            loadComplaints();
            dom.complaintsTableWrap.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    }

    /* ======================================================================
       Feedback
       ====================================================================== */

    async function loadFeedback() {
        dom.feedbackList.innerHTML = Array.from(
            { length: 4 },
            () => `<div class="panel feedback-item"><div class="skeleton" style="height:16px;width:40%"></div><div class="skeleton" style="height:12px;width:90%"></div><div class="skeleton" style="height:12px;width:70%"></div></div>`,
        ).join("");

        try {
            const payload = await api(
                `/admin/feedback?page=${state.feedbackPage}&per_page=${state.feedbackPerPage}`,
                { auth: true },
            );
            const items = payload.data || [];
            const meta = payload.meta || {};
            dom.feedbackStamp.textContent = `${formatNumber(meta.total || 0)} feedback item${Number(meta.total) === 1 ? "" : "s"}`;

            if (!items.length) {
                dom.feedbackList.innerHTML = `<div class="panel" style="grid-column:1/-1">${emptyState(
                    "message",
                    "No feedback yet",
                    "Ratings and comments will appear here once students respond.",
                )}</div>`;
                dom.feedbackPagination.innerHTML = "";
                return;
            }

            dom.feedbackList.innerHTML = items.map(feedbackCard).join("");
            renderPagination(dom.feedbackPagination, meta);
        } catch (error) {
            dom.feedbackList.innerHTML = `<div class="panel" style="grid-column:1/-1">${emptyState(
                "alert-circle",
                "Could not load feedback",
                error.message || "Please try again.",
            )}</div>`;
            handleApiError(error, "Could not load feedback.");
        }
    }

    function feedbackCard(item) {
        const rating = Math.max(0, Math.min(5, Number(item.rating) || 0));
        const stars = "★".repeat(rating) + "☆".repeat(5 - rating);
        const linked = item.tracking_id
            ? `<button class="badge tone-brand plain" type="button" data-open="${escapeHtml(item.tracking_id)}">${escapeHtml(item.tracking_id)}</button>`
            : `<span class="badge tone-neutral plain">General feedback</span>`;

        return `
            <article class="panel feedback-item">
                <div class="feedback-item-head">
                    <div class="feedback-user">
                        <span class="avatar">${escapeHtml(initials(item.name))}</span>
                        <div>
                            <strong>${escapeHtml(item.name || "Anonymous")}</strong>
                            <small>${formatDate(item.created_at)}</small>
                        </div>
                    </div>
                    <span class="stars" aria-label="${rating} out of 5 stars">${stars}</span>
                </div>
                <p>${escapeHtml(item.message)}</p>
                <div class="feedback-item-foot">
                    ${linked}
                    ${
                        item.category
                            ? `<span class="badge tone-neutral plain">${escapeHtml(item.category.short_label)}</span>`
                            : ""
                    }
                    ${
                        item.complaint_status
                            ? `<span class="badge tone-${toneForStatus(item.complaint_status)} plain">${escapeHtml(item.complaint_status)}</span>`
                            : ""
                    }
                </div>
            </article>`;
    }

    function bindFeedback() {
        dom.feedbackList.addEventListener("click", (event) => {
            const item = event.target.closest("[data-open]");
            if (item) openDrawer(item.dataset.open);
        });

        dom.feedbackPagination.addEventListener("click", (event) => {
            const button = event.target.closest("[data-page]");
            if (!button || button.disabled) return;
            state.feedbackPage = Number(button.dataset.page);
            loadFeedback();
        });
    }

    /* ======================================================================
       Detail drawer
       ====================================================================== */

    function bindDrawer() {
        dom.closeDrawer.addEventListener("click", closeDrawer);
        dom.drawerBackdrop.addEventListener("click", closeDrawer);

        dom.drawerBody.addEventListener("click", async (event) => {
            const copyButton = event.target.closest("[data-copy-tracking]");
            if (copyButton) {
                const copied = await copyText(copyButton.dataset.copyTracking);
                toast(copied ? "Tracking ID copied." : "Could not copy.", copied ? "success" : "warning");
            }
        });
    }

    async function openDrawer(trackingId) {
        state.drawerTracking = trackingId;
        dom.detailDrawer.classList.add("open");
        dom.drawerBackdrop.classList.add("open");
        dom.detailDrawer.setAttribute("aria-hidden", "false");
        document.body.classList.add("drawer-open");
        dom.drawerTitle.textContent = "Loading…";
        dom.drawerBody.innerHTML = `
            <div class="track-loading">
                <div class="skeleton" style="height:18px;width:45%"></div>
                <div class="skeleton" style="height:12px;width:80%"></div>
                <div class="skeleton" style="height:80px;width:100%"></div>
                <div class="skeleton" style="height:12px;width:60%"></div>
            </div>`;

        try {
            const payload = await api(`/admin/complaints/${encodeURIComponent(trackingId)}`, {
                auth: true,
            });
            renderDrawer(payload.data);
        } catch (error) {
            dom.drawerBody.innerHTML = emptyState(
                "alert-circle",
                "Could not open this complaint",
                error.message || "Please try again.",
            );
            handleApiError(error, "Could not open this complaint.");
        }
    }

    function closeDrawer() {
        dom.detailDrawer.classList.remove("open");
        dom.drawerBackdrop.classList.remove("open");
        dom.detailDrawer.setAttribute("aria-hidden", "true");
        document.body.classList.remove("drawer-open");
        state.drawerTracking = null;
    }

    function renderDrawer(complaint) {
        dom.drawerTitle.textContent = complaint.category.label;

        const timeline = (complaint.history || [])
            .map(
                (item) => `
                <li class="tone-${item.tone || toneForStatus(item.status)}">
                    <span class="timeline-dot">${icon(statusIcon(item.status), 13)}</span>
                    <div class="timeline-body">
                        <strong>${escapeHtml(item.label || item.status)}</strong>
                        ${item.note ? `<p>${escapeHtml(item.note)}</p>` : ""}
                        <time datetime="${escapeHtml(item.created_at)}">
                            ${formatDate(item.created_at)}
                            ${item.changed_by ? ` · ${escapeHtml(titleCase(item.changed_by))}` : ""}
                        </time>
                    </div>
                </li>`,
            )
            .join("");

        const details = [
            ["Submitted by", complaint.is_anonymous ? "Anonymous" : complaint.name],
            ["Category", complaint.category.label],
            ["Department", complaint.category.department],
            ["Priority", complaint.priority],
            ["Location", complaint.location || "—"],
            ["Reported", formatDate(complaint.created_at)],
            ["Last updated", formatDate(complaint.updated_at)],
            ["Resolved", complaint.resolved_at ? formatDate(complaint.resolved_at) : "Not yet"],
        ];

        const sla = complaint.sla || {};
        const transitions = complaint.available_transitions || [];
        const statusOptions = transitions
            .map((status) => `<option value="${escapeHtml(status)}">${escapeHtml(status)}</option>`)
            .join("");

        const updatePanel = transitions.length
            ? `
                <div class="drawer-section update-panel">
                    <h3>Update status</h3>
                    <form id="statusForm">
                        <label class="field" for="statusSelect">
                            <span class="label">New status</span>
                            <span class="select-wrap">
                                <select id="statusSelect">${statusOptions}</select>
                                ${icon("chevron-down", 15)}
                            </span>
                        </label>
                        <label class="field" for="statusNote">
                            <span class="label">Note <span class="optional">optional</span></span>
                            <textarea id="statusNote" rows="3" maxlength="500" placeholder="Add context for the student and the audit trail…"></textarea>
                        </label>
                        <button class="btn btn-primary btn-block" id="statusSubmit" type="submit">Update status</button>
                    </form>
                </div>`
            : `<div class="drawer-section"><p class="muted" style="font-size:0.8rem">No further status transitions are available.</p></div>`;

        const feedback = complaint.feedback
            ? `<div class="drawer-section">
                   <h3>Student feedback</h3>
                   <div class="sla-bar">
                       ${icon("star", 15)}
                       <span><strong>${"★".repeat(Number(complaint.feedback.rating) || 0)}${"☆".repeat(5 - (Number(complaint.feedback.rating) || 0))}</strong></span>
                       <span>${escapeHtml(complaint.feedback.message)}</span>
                   </div>
               </div>`
            : "";

        dom.drawerBody.innerHTML = `
            <div class="drawer-badges">
                <span class="badge tone-neutral plain">${escapeHtml(complaint.tracking_id)}</span>
                ${statusBadge(complaint.status)}
                ${priorityBadge(complaint.priority)}
                <button class="icon-btn small" type="button" data-copy-tracking="${escapeHtml(complaint.tracking_id)}" aria-label="Copy tracking ID">
                    ${icon("copy", 15)}
                </button>
            </div>

            <p class="drawer-desc">${escapeHtml(complaint.complaint)}</p>

            <div class="detail-grid drawer-grid">
                ${details
                    .map(
                        ([label, value]) => `
                        <div class="detail-item">
                            <span>${escapeHtml(label)}</span>
                            <strong>${escapeHtml(value || "—")}</strong>
                        </div>`,
                    )
                    .join("")}
            </div>

            <div class="sla-bar ${sla.overdue ? "overdue" : ""}">
                ${icon(sla.overdue ? "alert-circle" : "clock", 15)}
                <span>
                    Target: <strong>${escapeHtml(String(sla.hours ?? complaint.category.sla_hours))} hours</strong>
                    · due ${formatDate(sla.due_at)}
                </span>
                <span class="badge tone-${sla.overdue ? "danger" : complaint.status === "Resolved" ? "success" : "neutral"} plain">
                    ${sla.overdue ? "Overdue" : complaint.status === "Resolved" ? "Closed" : "On track"}
                </span>
            </div>

            <div class="drawer-section">
                <h3>Timeline</h3>
                ${
                    timeline
                        ? `<ol class="timeline">${timeline}</ol>`
                        : emptyState("layers", "No history yet", "Status changes will be recorded here.")
                }
            </div>

            ${feedback}
            ${updatePanel}
        `;

        const form = qs("#statusForm", dom.drawerBody);
        if (form) {
            form.addEventListener("submit", async (event) => {
                event.preventDefault();
                const status = qs("#statusSelect", form).value;
                const note = qs("#statusNote", form).value.trim();
                const submitButton = qs("#statusSubmit", form);
                setLoading(submitButton, true, "Updating…");
                try {
                    const payload = await api(
                        `/admin/complaints/${encodeURIComponent(complaint.tracking_id)}`,
                        { method: "PATCH", auth: true, body: { status, note } },
                    );
                    toast(`Complaint moved to ${payload.data.status}.`, "success");
                    renderDrawer(payload.data);
                    loadComplaints();
                    loadStats();
                } catch (error) {
                    handleApiError(error, "Could not update the complaint.");
                } finally {
                    setLoading(submitButton, false);
                }
            });
        }
    }

    /* ======================================================================
       Helpers
       ====================================================================== */

    function emptyState(iconName, title, message) {
        return `
            <div class="empty-state">
                <span class="empty-icon">${icon(iconName, 24)}</span>
                <h3>${escapeHtml(title)}</h3>
                <p>${escapeHtml(message)}</p>
            </div>`;
    }

    function showAlert(element, message) {
        element.hidden = false;
        element.innerHTML = `${icon("alert-circle", 16)}<span>${escapeHtml(message)}</span>`;
    }

    function hideAlert(element) {
        element.hidden = true;
        element.innerHTML = "";
    }

    function setLoading(button, loading, label = "Working…") {
        if (!button) return;
        if (loading) {
            button.dataset.original = button.innerHTML;
            button.disabled = true;
            button.innerHTML = `<span class="spinner"></span>${escapeHtml(label)}`;
        } else {
            button.disabled = false;
            if (button.dataset.original) {
                button.innerHTML = button.dataset.original;
                delete button.dataset.original;
            }
        }
    }
})();
