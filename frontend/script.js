/* ==========================================================================
   Student experience — complaints, tracking, and feedback
   ========================================================================== */

(() => {
    "use strict";

    const {
        api,
        copyText,
        escapeHtml,
        formatDate,
        formatHours,
        formatNumber,
        icon,
        onReady,
        priorityBadge,
        qs,
        qsa,
        statusBadge,
        statusIcon,
        timeAgo,
        titleCase,
        toast,
        toneForStatus,
        truncate,
    } = window.RJIT;

    const FALLBACK_CATEGORIES = [
        { slug: "hostel", label: "Hostel & Infrastructure", short_label: "Hostel", department: "Estate & Maintenance", sla_hours: 48, default_priority: "Medium", description: "Rooms, water, electricity, repairs, and campus facilities." },
        { slug: "academics", label: "Academics", short_label: "Academics", department: "Academic Office", sla_hours: 72, default_priority: "Medium", description: "Classes, exams, faculty, timetable, and course concerns." },
        { slug: "safety", label: "Safety & Ragging", short_label: "Safety", department: "Discipline & Safety Cell", sla_hours: 4, default_priority: "High", description: "Harassment, ragging, unsafe areas, or urgent security issues." },
        { slug: "sanitation", label: "Sanitation & Hygiene", short_label: "Sanitation", department: "Housekeeping", sla_hours: 24, default_priority: "Medium", description: "Cleanliness, washrooms, waste management, and pest control." },
        { slug: "food", label: "Mess & Food Quality", short_label: "Food", department: "Mess Committee", sla_hours: 12, default_priority: "Medium", description: "Meal quality, hygiene, pricing, and mess service." },
        { slug: "transport", label: "Transport", short_label: "Transport", department: "Transport Office", sla_hours: 48, default_priority: "Low", description: "Buses, routes, timings, and campus commuting." },
        { slug: "it", label: "IT & Digital Services", short_label: "IT Support", department: "IT Helpdesk", sla_hours: 24, default_priority: "Medium", description: "Wi-Fi, portals, labs, accounts, and software access." },
        { slug: "other", label: "Other", short_label: "Other", department: "Student Welfare Office", sla_hours: 72, default_priority: "Low", description: "Anything that does not fit the categories above." },
    ];

    const CATEGORY_ICONS = {
        hostel: "building",
        academics: "book",
        safety: "shield",
        sanitation: "sparkles",
        food: "utensils",
        transport: "bus",
        it: "laptop",
        other: "help",
    };

    const LAST_TRACKING_KEY = "rjit.sentinel.lastTrackingId";

    const state = {
        categories: [],
        selectedCategory: "",
        rating: 0,
        apiOffline: false,
        lastStatsAt: 0,
    };

    const dom = {};
    let successOpenedAt = 0;

    onReady(() => {
        cacheDom();
        restoreLastTracking();
        bindHeader();
        bindMobileMenu();
        bindComplaintForm();
        bindTracking();
        bindFeedback();
        bindDialog();
        dom.year.textContent = String(new Date().getFullYear());
        Promise.allSettled([loadCategories(), loadStats()]);
    });

    function cacheDom() {
        dom.header = qs("#siteHeader");
        dom.menuToggle = qs("#menuToggle");
        dom.mobileMenu = qs("#mobileMenu");

        dom.form = qs("#complaintForm");
        dom.categoryGrid = qs("#categoryGrid");
        dom.categoryInput = qs("#category");
        dom.priority = qs("#priority");
        dom.location = qs("#location");
        dom.complaint = qs("#complaint");
        dom.charCount = qs("#charCount");
        dom.anonymous = qs("#anonymous");
        dom.nameField = qs("#nameField");
        dom.name = qs("#name");
        dom.submitBtn = qs("#submitBtn");
        dom.formAlert = qs("#formAlert");

        dom.trackForm = qs("#trackForm");
        dom.trackId = qs("#trackId");
        dom.trackBtn = qs("#trackBtn");
        dom.trackResult = qs("#trackResult");
        dom.trackReceipt = qs("#trackReceipt");
        dom.trackReceiptId = qs("#trackReceiptId");
        dom.copyReceipt = qs("#copyReceipt");
        dom.trackReceiptBtn = qs("#trackReceiptBtn");

        dom.feedbackForm = qs("#feedbackForm");
        dom.ratingStars = qs("#ratingStars");
        dom.ratingInput = qs("#rating");
        dom.feedbackMessage = qs("#feedbackMessage");
        dom.feedbackTracking = qs("#feedbackTracking");
        dom.feedbackBtn = qs("#feedbackBtn");
        dom.feedbackAlert = qs("#feedbackAlert");

        dom.heroResolved = qs("#heroResolved");
        dom.heroRate = qs("#heroRate");
        dom.heroTotal = qs("#heroTotal");
        dom.heroOpen = qs("#heroOpen");
        dom.heroRating = qs("#heroRating");
        dom.heroTrend = qs("#heroTrend");
        dom.statTotal = qs("#statTotal");
        dom.statResolved = qs("#statResolved");
        dom.statResolution = qs("#statResolution");
        dom.statAvg = qs("#statAvg");
        dom.statRating = qs("#statRating");
        dom.statFeedback = qs("#statFeedback");

        dom.successDialog = qs("#successDialog");
        dom.successTracking = qs("#successTracking");
        dom.successMeta = qs("#successMeta");
        dom.copyTracking = qs("#copyTracking");
        dom.closeSuccess = qs("#closeSuccess");
        dom.trackSuccess = qs("#trackSuccess");

        dom.year = qs("#year");
    }

    /* ---------- Header & mobile menu ---------- */

    function bindHeader() {
        const update = () => dom.header.classList.toggle("scrolled", window.scrollY > 10);
        update();
        window.addEventListener("scroll", update, { passive: true });
    }

    function bindMobileMenu() {
        dom.menuToggle.addEventListener("click", () => {
            const open = dom.mobileMenu.classList.toggle("open");
            dom.menuToggle.setAttribute("aria-expanded", String(open));
            dom.menuToggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
            dom.menuToggle.innerHTML = icon(open ? "x" : "menu", 20);
        });
        dom.mobileMenu.addEventListener("click", (event) => {
            if (event.target.closest("a")) closeMobileMenu();
        });
        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape") closeMobileMenu();
        });
    }

    function closeMobileMenu() {
        dom.mobileMenu.classList.remove("open");
        dom.menuToggle.setAttribute("aria-expanded", "false");
        dom.menuToggle.setAttribute("aria-label", "Open menu");
        dom.menuToggle.innerHTML = icon("menu", 20);
    }

    /* ---------- Categories ---------- */

    async function loadCategories() {
        try {
            const payload = await api("/categories");
            state.categories = payload.data.categories;
        } catch {
            state.categories = FALLBACK_CATEGORIES;
            state.apiOffline = true;
            toast("Using the offline category list. Start the Flask server to submit reports.", "warning", 6500);
        }
        renderCategories();
    }

    function renderCategories() {
        dom.categoryGrid.innerHTML = state.categories
            .map(
                (category) => `
                <button class="category-option" type="button" role="radio" aria-checked="false"
                        data-slug="${escapeHtml(category.slug)}"
                        title="${escapeHtml(category.description || category.label)}">
                    ${icon(CATEGORY_ICONS[category.slug] || "help", 17)}
                    <span>${escapeHtml(category.short_label || category.label)}</span>
                </button>`,
            )
            .join("");

        dom.categoryGrid.addEventListener("click", (event) => {
            const button = event.target.closest(".category-option");
            if (!button) return;
            selectCategory(button.dataset.slug);
        });
    }

    function selectCategory(slug) {
        state.selectedCategory = slug;
        dom.categoryInput.value = slug;
        qsa(".category-option", dom.categoryGrid).forEach((button) => {
            const active = button.dataset.slug === slug;
            button.classList.toggle("active", active);
            button.setAttribute("aria-checked", String(active));
        });
        const category = state.categories.find((item) => item.slug === slug);
        if (category && category.default_priority) {
            dom.priority.value = category.default_priority;
        }
    }

    /* ---------- Complaint form ---------- */

    function bindComplaintForm() {
        dom.complaint.addEventListener("input", () => {
            dom.charCount.textContent = String(dom.complaint.value.length);
        });

        dom.anonymous.addEventListener("change", syncAnonymous);

        dom.form.addEventListener("submit", async (event) => {
            event.preventDefault();
            hideAlert(dom.formAlert);

            const description = dom.complaint.value.trim();
            const anonymous = dom.anonymous.checked;
            const name = dom.name.value.trim();

            if (!state.selectedCategory) {
                return failForm("Choose a category for your complaint.");
            }
            if (description.length < 10) {
                return failForm("Please describe the issue in at least 10 characters.");
            }
            if (!anonymous && !name) {
                return failForm("Enter your name or turn on anonymous submission.");
            }

            setLoading(dom.submitBtn, true, "Submitting…");
            try {
                const payload = await api("/complaints", {
                    method: "POST",
                    body: {
                        category: state.selectedCategory,
                        complaint: description,
                        location: dom.location.value.trim(),
                        priority: dom.priority.value,
                        anonymous,
                        name: anonymous ? "" : name,
                    },
                });
                const { complaint, remaining } = payload.data;
                showSuccess(complaint, remaining);
                toast("Complaint submitted successfully.", "success");
                resetComplaintForm();
                loadStats();
            } catch (error) {
                failForm(error.message);
                toast(error.message, "danger");
            } finally {
                setLoading(dom.submitBtn, false);
            }
        });
    }

    function syncAnonymous() {
        const anonymous = dom.anonymous.checked;
        dom.nameField.hidden = anonymous;
        dom.name.required = !anonymous;
        if (anonymous) dom.name.value = "";
    }

    function failForm(message) {
        showAlert(dom.formAlert, message);
        dom.formAlert.scrollIntoView({ behavior: "smooth", block: "nearest" });
        return false;
    }

    function resetComplaintForm() {
        dom.form.reset();
        state.selectedCategory = "";
        dom.categoryInput.value = "";
        qsa(".category-option", dom.categoryGrid).forEach((button) => {
            button.classList.remove("active");
            button.setAttribute("aria-checked", "false");
        });
        dom.priority.value = "Medium";
        dom.charCount.textContent = "0";
        dom.anonymous.checked = true;
        syncAnonymous();
    }

    /* ---------- Success dialog ---------- */

    function bindDialog() {
        dom.copyTracking.addEventListener("click", async () => {
            const copied = await copyText(dom.successTracking.textContent);
            toast(copied ? "Tracking ID copied." : "Could not copy. Select it manually.", copied ? "success" : "warning");
        });

        dom.closeSuccess.addEventListener("click", closeSuccessDialog);

        dom.trackSuccess.addEventListener("click", () => {
            const trackingId = dom.successTracking.textContent;
            closeSuccessDialog();
            dom.trackId.value = trackingId;
            qs("#track").scrollIntoView({ behavior: "smooth", block: "start" });
            setTimeout(() => dom.trackForm.requestSubmit(), 420);
        });

        dom.successDialog.addEventListener("click", (event) => {
            if (event.target !== dom.successDialog) return;
            // Ignore the click that opened the dialog (or a stray mobile ghost
            // click) so the tracking ID cannot vanish before it is read.
            if (Date.now() - successOpenedAt < 500) return;
            const rect = dom.successDialog.getBoundingClientRect();
            const outside =
                event.clientX < rect.left ||
                event.clientX > rect.right ||
                event.clientY < rect.top ||
                event.clientY > rect.bottom;
            if (outside) closeSuccessDialog();
        });
    }

    function showSuccess(complaint, remaining) {
        const trackingId = complaint.tracking_id;
        dom.successTracking.textContent = trackingId;
        rememberTracking(trackingId);
        dom.successMeta.innerHTML = [
            statusBadge(complaint.status),
            priorityBadge(complaint.priority),
            `<span class="badge tone-neutral plain">${escapeHtml(complaint.category.short_label)}</span>`,
            remaining !== null && remaining !== undefined
                ? `<span class="badge tone-info plain">${escapeHtml(String(remaining))} submissions left this month</span>`
                : "",
        ].join("");
        successOpenedAt = Date.now();
        try {
            if (typeof dom.successDialog.showModal === "function") {
                dom.successDialog.showModal();
            } else {
                dom.successDialog.setAttribute("open", "");
            }
        } catch {
            // Older browsers can reject showModal(); fall back to an inline
            // dialog that the CSS still renders as a centered overlay.
            dom.successDialog.setAttribute("open", "");
        }
    }

    function closeSuccessDialog() {
        if (typeof dom.successDialog.close === "function") {
            dom.successDialog.close();
        } else {
            dom.successDialog.removeAttribute("open");
        }
    }

    /* ---------- Tracking ---------- */

    function bindTracking() {
        dom.trackForm.addEventListener("submit", (event) => {
            event.preventDefault();
            trackComplaint(dom.trackId.value);
        });

        dom.trackResult.addEventListener("click", async (event) => {
            const copyButton = event.target.closest("[data-copy-tracking]");
            if (copyButton) {
                const copied = await copyText(copyButton.dataset.copyTracking);
                toast(copied ? "Tracking ID copied." : "Could not copy.", copied ? "success" : "warning");
                return;
            }
            const feedbackButton = event.target.closest("[data-prefill-feedback]");
            if (feedbackButton) {
                dom.feedbackTracking.value = feedbackButton.dataset.prefillFeedback;
                qs("#feedback").scrollIntoView({ behavior: "smooth", block: "start" });
                setTimeout(() => dom.feedbackMessage.focus(), 450);
            }
        });

        if (dom.copyReceipt) {
            dom.copyReceipt.addEventListener("click", async () => {
                const copied = await copyText(dom.trackReceiptId.textContent);
                toast(copied ? "Tracking ID copied." : "Could not copy.", copied ? "success" : "warning");
            });
        }

        if (dom.trackReceiptBtn) {
            dom.trackReceiptBtn.addEventListener("click", () => {
                const trackingId = dom.trackReceiptId.textContent.trim();
                dom.trackId.value = trackingId;
                trackComplaint(trackingId);
            });
        }
    }

    function readLastTracking() {
        try {
            return localStorage.getItem(LAST_TRACKING_KEY) || "";
        } catch {
            return "";
        }
    }

    function rememberTracking(trackingId) {
        const id = String(trackingId || "").trim();
        if (!id) return;
        try {
            localStorage.setItem(LAST_TRACKING_KEY, id);
        } catch {
            /* storage can be unavailable in private modes */
        }
        renderTrackingReceipt(id);
    }

    function renderTrackingReceipt(trackingId) {
        if (!dom.trackReceipt) return;
        const id = String(trackingId || "").trim();
        dom.trackReceipt.hidden = !id;
        if (id) dom.trackReceiptId.textContent = id;
    }

    function restoreLastTracking() {
        const last = readLastTracking();
        if (!last) return;
        if (!dom.trackId.value) dom.trackId.value = last;
        renderTrackingReceipt(last);
    }

    function extractTracking(value) {
        const text = String(value || "").trim();
        if (!text) return "";
        const match = text.match(/RJIT-\d{4}-[A-Z0-9]+/i);
        return match ? match[0].toUpperCase() : text.toUpperCase();
    }

    async function trackComplaint(rawValue) {
        const trackingId = extractTracking(rawValue);
        if (!trackingId) {
            renderTrackError("Enter the tracking ID from your submission receipt.");
            return;
        }
        dom.trackId.value = trackingId;
        hideAlert(dom.formAlert);
        setLoading(dom.trackBtn, true, "Checking…");
        dom.trackResult.innerHTML = `
            <div class="track-loading" aria-live="polite">
                <div class="skeleton" style="height:16px;width:38%"></div>
                <div class="skeleton" style="height:12px;width:70%"></div>
                <div class="skeleton" style="height:74px;width:100%"></div>
                <div class="skeleton" style="height:12px;width:54%"></div>
            </div>`;
        try {
            const payload = await api(`/complaints/${encodeURIComponent(trackingId)}`);
            rememberTracking(payload.data.tracking_id || trackingId);
            renderTrackResult(payload.data);
        } catch (error) {
            renderTrackError(error.message);
        } finally {
            setLoading(dom.trackBtn, false);
        }
    }

    function renderTrackResult(complaint) {
        const history =
            Array.isArray(complaint.history) && complaint.history.length
                ? complaint.history
                : [
                      {
                          status: complaint.status,
                          label: "Complaint submitted",
                          note: null,
                          changed_by: "student",
                          created_at: complaint.created_at,
                          tone: toneForStatus(complaint.status),
                      },
                  ];

        const timeline = history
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

        const sla = complaint.sla || {};
        const slaTone = sla.overdue ? "danger" : complaint.status === "Resolved" ? "success" : "neutral";
        const slaLabel = sla.overdue
            ? "Overdue"
            : complaint.status === "Resolved"
              ? "Closed"
              : "On track";

        const detailItems = [
            ["Department", complaint.category.department],
            ["Priority", complaint.priority],
            ["Reported", formatDate(complaint.created_at)],
            complaint.location ? ["Location", complaint.location] : null,
            complaint.resolved_at ? ["Resolved", formatDate(complaint.resolved_at)] : null,
            ["SLA target", `${complaint.category.sla_hours}h`],
        ].filter(Boolean);

        const feedback = complaint.feedback
            ? `<div class="sla-bar">
                   ${icon("star", 15)}
                   <span>Your feedback: <strong>${"★".repeat(Number(feedbackSafe(complaint.feedback.rating)) || 0)}${"☆".repeat(5 - (Number(feedbackSafe(complaint.feedback.rating)) || 0))}</strong></span>
                   <span>${escapeHtml(truncate(complaint.feedback.message, 120))}</span>
               </div>`
            : "";

        dom.trackResult.innerHTML = `
            <div class="complaint-result">
                <div class="complaint-head">
                    <div>
                        <span class="tracking-meta">${escapeHtml(complaint.tracking_id)}</span>
                        <h3>${escapeHtml(complaint.category.label)}</h3>
                        <div class="meta-row">
                            ${statusBadge(complaint.status)}
                            ${priorityBadge(complaint.priority)}
                            <span class="badge tone-neutral plain">${escapeHtml(complaint.category.short_label)}</span>
                        </div>
                    </div>
                    <div class="complaint-actions">
                        <button class="icon-btn small" type="button" data-copy-tracking="${escapeHtml(complaint.tracking_id)}" aria-label="Copy tracking ID">
                            ${icon("copy", 15)}
                        </button>
                    </div>
                </div>
                <div class="complaint-body">
                    <p class="complaint-desc">${escapeHtml(complaint.complaint)}</p>
                    <div class="detail-grid">
                        ${detailItems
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
                        <span class="badge tone-${slaTone} plain">${slaLabel}</span>
                    </div>
                    ${feedback}
                    <div class="timeline-wrap">
                        <h4>Timeline</h4>
                        <ol class="timeline">${timeline}</ol>
                    </div>
                    <div class="track-feedback-cta">
                        <span>Was this resolved well?</span>
                        <button class="btn btn-soft btn-sm" type="button" data-prefill-feedback="${escapeHtml(complaint.tracking_id)}">
                            Leave feedback
                        </button>
                    </div>
                </div>
            </div>`;
    }

    function feedbackSafe(value) {
        return Math.min(5, Math.max(0, Number(value) || 0));
    }

    function renderTrackError(message) {
        dom.trackResult.innerHTML = `
            <div class="empty-state">
                <span class="empty-icon">${icon("alert-circle", 25)}</span>
                <h3>We couldn't open that complaint</h3>
                <p>${escapeHtml(message)}</p>
            </div>`;
    }

    /* ---------- Feedback form ---------- */

    function bindFeedback() {
        dom.ratingStars.addEventListener("click", (event) => {
            const button = event.target.closest(".star-btn");
            if (!button) return;
            setRating(Number(button.dataset.rating));
        });

        dom.feedbackForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            hideAlert(dom.feedbackAlert);

            const message = dom.feedbackMessage.value.trim();
            if (!state.rating) {
                return failFeedback("Choose a rating from 1 to 5 stars.");
            }
            if (message.length < 3) {
                return failFeedback("Write a short message so we know what to improve.");
            }

            const body = { rating: state.rating, message };
            const rawTracking = dom.feedbackTracking.value.trim();
            if (rawTracking) body.tracking_id = extractTracking(rawTracking);

            setLoading(dom.feedbackBtn, true, "Sending…");
            try {
                await api("/feedback", { method: "POST", body });
                dom.feedbackForm.reset();
                setRating(0);
                dom.feedbackTracking.value = "";
                showAlert(dom.feedbackAlert, "Thank you — your feedback was recorded.", "success");
                toast("Thank you for the feedback.", "success");
                loadStats();
            } catch (error) {
                failFeedback(error.message);
                toast(error.message, "danger");
            } finally {
                setLoading(dom.feedbackBtn, false);
            }
        });
    }

    function setRating(value) {
        state.rating = value;
        dom.ratingInput.value = String(value);
        qsa(".star-btn", dom.ratingStars).forEach((button) => {
            const score = Number(button.dataset.rating);
            button.classList.toggle("active", score <= value);
            button.setAttribute("aria-checked", String(score === value));
        });
    }

    function failFeedback(message) {
        showAlert(dom.feedbackAlert, message);
        return false;
    }

    /* ---------- Stats ---------- */

    async function loadStats() {
        try {
            const payload = await api("/stats");
            state.lastStatsAt = Date.now();
            renderStats(payload.data);
        } catch {
            if (!state.apiOffline) {
                state.apiOffline = true;
                toast("Live stats are unavailable. Start the Flask server to see campus metrics.", "warning", 6000);
            }
        }
    }

    function renderStats(stats) {
        const feedback = stats.feedback || {};
        const total = Number(stats.total_complaints || 0);
        const resolved = Number(stats.resolved || 0);
        const open = Number(stats.open || 0);
        const rate = Number(stats.resolution_rate || 0);
        const average = Number(feedback.average || 0);

        dom.heroResolved.textContent = formatNumber(resolved);
        dom.heroRate.textContent = `${Math.round(rate)}%`;
        dom.heroTotal.textContent = formatNumber(total);
        dom.heroOpen.textContent = formatNumber(open);
        dom.heroRating.textContent = average ? average.toFixed(1) : "—";

        dom.statTotal.textContent = formatNumber(total);
        dom.statResolved.textContent = formatNumber(resolved);
        dom.statResolution.textContent = `${Math.round(rate)}% resolution rate`;
        dom.statAvg.textContent = stats.avg_resolution_hours ? formatHours(stats.avg_resolution_hours) : "—";
        dom.statRating.textContent = average ? average.toFixed(1) : "—";
        dom.statFeedback.textContent = feedback.count
            ? `${formatNumber(feedback.count)} rating${Number(feedback.count) === 1 ? "" : "s"}`
            : "No feedback yet";

        renderSpark(stats.trend || []);
    }

    function renderSpark(trend) {
        const rows = trend.length
            ? trend
            : Array.from({ length: 7 }, (_, index) => ({ label: `Day ${index + 1}`, count: 0 }));
        const max = Math.max(...rows.map((row) => Number(row.count) || 0), 1);
        dom.heroTrend.innerHTML = rows
            .map((row) => {
                const height = Math.max(8, Math.round((Number(row.count) / max) * 100));
                return `<span class="spark-bar" style="height:${height}%" title="${escapeHtml(row.label)}: ${row.count} report${Number(row.count) === 1 ? "" : "s"}"></span>`;
            })
            .join("");
        dom.heroTrend.setAttribute(
            "aria-label",
            `Complaint volume over the last ${rows.length} days: ${rows.map((row) => row.count).join(", ")}`,
        );
    }

    /* ---------- UI helpers ---------- */

    function showAlert(element, message, tone = "error") {
        element.hidden = false;
        element.className = `form-alert${tone === "success" ? " success" : ""}`;
        element.innerHTML = `${icon(tone === "success" ? "check-circle" : "alert-circle", 16)}<span>${escapeHtml(message)}</span>`;
    }

    function hideAlert(element) {
        element.hidden = true;
        element.innerHTML = "";
    }

    function setLoading(button, loading, label = "Working…") {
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
