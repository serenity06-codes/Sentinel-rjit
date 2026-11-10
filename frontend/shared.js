/* ==========================================================================
   RJIT Sentinel — shared browser utilities
   API client, icons, theme, formatting, toasts, and small DOM helpers.
   ========================================================================== */

(() => {
    "use strict";

    // The Flask backend serves this frontend at http://127.0.0.1:5000.
    // VS Code Live Server (5500/5501) only serves static files and answers POST
    // with 405 Method Not Allowed, so point the API at Flask in that case too.
    const isFileMode = window.location.protocol === "file:";
    const STATIC_DEV_PORTS = new Set(["5500", "5501"]);
    const isStaticDevMode = !isFileMode && STATIC_DEV_PORTS.has(window.location.port);
    const BACKEND_ORIGIN = "http://127.0.0.1:5000";
    const API_BASE =
        isFileMode || isStaticDevMode
            ? `${BACKEND_ORIGIN}/api/v1`
            : `${window.location.origin}/api/v1`;

    const TOKEN_KEY = "rjit.sentinel.adminToken";
    const THEME_KEY = "rjit.sentinel.theme";

    /* ---------- Icons (stroke-based, Lucide-style) ---------- */

    const ICONS = {
        shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
        building:
            '<path d="M3 21h18"/><path d="M5 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16"/><path d="M15 9h2a2 2 0 0 1 2 2v10"/><path d="M9 7h2"/><path d="M9 11h2"/><path d="M9 15h2"/>',
        book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
        sparkles:
            '<path d="M12 3l1.5 4.5L18 9l-4.5 1.5L12 15l-1.5-4.5L6 9l4.5-1.5L12 3z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15z"/>',
        utensils:
            '<path d="M7 2v11"/><path d="M4 2v5a3 3 0 0 0 6 0V2"/><path d="M17 2c-2 2-3 5-3 8 0 2 1 3 3 3s3-1 3-3c0-3-1-6-3-8z"/><path d="M17 13v9"/>',
        bus: '<path d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9H4V6z"/><path d="M4 15h16"/><path d="M7 19a1 1 0 1 0 0-2 1 1 0 0 0 0 2z"/><path d="M17 19a1 1 0 1 0 0-2 1 1 0 0 0 0 2z"/><path d="M5 9h14"/>',
        laptop:
            '<path d="M20 16V7a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9"/><path d="M2 16h20"/><path d="M4 20h16"/>',
        help: '<circle cx="12" cy="12" r="9"/><path d="M9.1 9a3 3 0 1 1 5.8 1c0 2-3 2-3 4"/><path d="M12 17h.01"/>',
        "arrow-right": '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
        "arrow-up-right": '<path d="M7 17 17 7"/><path d="M7 7h10v10"/>',
        search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.35-4.35"/>',
        filter: '<path d="M4 6h16"/><path d="M7 12h10"/><path d="M10 18h4"/>',
        download:
            '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
        refresh:
            '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
        copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
        check: '<path d="m5 12 4 4L19 6"/>',
        "check-circle": '<circle cx="12" cy="12" r="9"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
        clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        "alert-circle": '<circle cx="12" cy="12" r="9"/><path d="M12 8v4"/><path d="M12 16h.01"/>',
        x: '<path d="M6 6l12 12"/><path d="M18 6 6 18"/>',
        "chevron-left": '<path d="m15 18-6-6 6-6"/>',
        "chevron-right": '<path d="m9 18 6-6-6-6"/>',
        "chevron-down": '<path d="m6 9 6 6 6-6"/>',
        menu: '<path d="M4 7h16"/><path d="M4 12h16"/><path d="M4 17h16"/>',
        sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="M4.9 4.9l1.4 1.4"/><path d="M17.7 17.7l1.4 1.4"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="M4.9 19.1l1.4-1.4"/><path d="M17.7 6.3l1.4-1.4"/>',
        moon: '<path d="M21 12.8A8.5 8.5 0 1 1 11.2 3 6.5 6.5 0 0 0 21 12.8z"/>',
        logout:
            '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
        user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
        star: '<path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9L12 3z"/>',
        message:
            '<path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10z"/>',
        send: '<path d="m22 2-7 20-4-9-9-4 20-7z"/><path d="M22 2 11 13"/>',
        "map-pin":
            '<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0z"/><circle cx="12" cy="10" r="3"/>',
        activity:
            '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
        "trending-up":
            '<path d="m3 17 6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
        inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.5 5.1 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.5-6.9A2 2 0 0 0 16.8 4H7.2a2 2 0 0 0-1.7 1.1z"/>',
        layout:
            '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/><path d="M9 9h12"/>',
        "bar-chart":
            '<path d="M3 3v18h18"/><path d="M7 16v-4"/><path d="M12 16V8"/><path d="M17 16v-7"/>',
        sliders:
            '<path d="M4 21v-7"/><path d="M4 10V3"/><path d="M12 21v-9"/><path d="M12 8V3"/><path d="M20 21v-5"/><path d="M20 12V3"/><path d="M1 14h6"/><path d="M9 8h6"/><path d="M17 16h6"/>',
        lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
        eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
        "eye-off":
            '<path d="M3 3l18 18"/><path d="M10.6 10.6a2 2 0 0 0 2.8 2.8"/><path d="M9.9 5.2A10.5 10.5 0 0 1 12 5c6.5 0 10 7 10 7a17.8 17.8 0 0 1-2.1 3.2"/><path d="M6.6 6.6C3.6 8.7 2 12 2 12s3.5 7 10 7a10.6 10.6 0 0 0 5.4-1.6"/>',
        "external-link":
            '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M21 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5"/>',
        plus: '<path d="M12 5v14"/><path d="M5 12h14"/>',
        calendar:
            '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4"/><path d="M8 3v4"/><path d="M3 11h18"/>',
        layers:
            '<path d="m12 2 9 5-9 5-9-5 9-5z"/><path d="m3 12 9 5 9-5"/><path d="m3 17 9 5 9-5"/>',
        "file-text":
            '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/>',
        circle: '<circle cx="12" cy="12" r="9"/>',
        dot: '<circle cx="12" cy="12" r="4" fill="currentColor" stroke="none"/>',
    };

    function icon(name, size = 18, className = "") {
        const body = ICONS[name] || ICONS.circle;
        return `<svg class="icon ${className}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${body}</svg>`;
    }

    function hydrateIcons(root = document) {
        root.querySelectorAll("[data-icon]").forEach((element) => {
            const name = element.dataset.icon;
            const size = Number(element.dataset.iconSize || 18);
            element.innerHTML = icon(name, size, element.dataset.iconClass || "");
        });
    }

    /* ---------- Errors & API ---------- */

    class ApiClientError extends Error {
        constructor(message, status = 0, code = "error", details = null, payload = null) {
            super(message);
            this.name = "ApiClientError";
            this.status = status;
            this.code = code;
            this.details = details;
            this.payload = payload;
        }
    }

    function getAdminToken() {
        try {
            return sessionStorage.getItem(TOKEN_KEY) || "";
        } catch {
            return "";
        }
    }

    function setAdminToken(token) {
        try {
            sessionStorage.setItem(TOKEN_KEY, token);
        } catch {
            /* session storage can be unavailable in private modes */
        }
    }

    function clearAdminToken() {
        try {
            sessionStorage.removeItem(TOKEN_KEY);
        } catch {
            /* ignore */
        }
    }

    async function api(path, options = {}) {
        const { method = "GET", body, auth = false, headers: extraHeaders } = options;
        const headers = { Accept: "application/json", ...(extraHeaders || {}) };
        if (body !== undefined) headers["Content-Type"] = "application/json";
        if (auth) {
            const token = getAdminToken();
            if (token) headers.Authorization = `Bearer ${token}`;
        }

        let response;
        try {
            response = await fetch(`${API_BASE}${path}`, {
                method,
                headers,
                body: body !== undefined ? JSON.stringify(body) : undefined,
            });
        } catch {
            throw new ApiClientError(
                "Cannot reach the server. Is the Flask app running?",
                0,
                "network_error",
            );
        }

        const contentType = response.headers.get("content-type") || "";
        let payload = null;
        if (contentType.includes("application/json")) {
            payload = await response.json().catch(() => null);
        }

        if (!response.ok) {
            const error = (payload && payload.error) || {};
            throw new ApiClientError(
                error.message || response.statusText || "Request failed.",
                response.status,
                error.code || "request_failed",
                error.details || null,
                payload,
            );
        }
        return payload;
    }

    async function downloadCsv(path) {
        const token = getAdminToken();
        const response = await fetch(`${API_BASE}${path}`, {
            headers: token ? { Authorization: `Bearer ${token}`, Accept: "text/csv" } : { Accept: "text/csv" },
        });
        if (!response.ok) {
            let message = "Export failed.";
            try {
                const payload = await response.json();
                message = payload.error?.message || message;
            } catch {
                /* ignore */
            }
            throw new ApiClientError(message, response.status, "export_failed");
        }
        const blob = await response.blob();
        const disposition = response.headers.get("content-disposition") || "";
        const match = disposition.match(/filename="?([^";]+)"?/i);
        const filename = match ? match[1] : "rjit-complaints.csv";
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1200);
        return filename;
    }

    /* ---------- Formatting ---------- */

    function escapeHtml(value) {
        return String(value ?? "")
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;")
            .replaceAll('"', "&quot;")
            .replaceAll("'", "&#39;");
    }

    function formatNumber(value) {
        const number = Number(value);
        if (!Number.isFinite(number)) return "—";
        return new Intl.NumberFormat().format(number);
    }

    function formatDate(value, options = {}) {
        if (!value) return "—";
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return escapeHtml(String(value));
        const { dateOnly = false, short = false } = options;
        const formatOptions = dateOnly
            ? { day: "2-digit", month: "short", year: "numeric" }
            : short
              ? { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }
              : {
                    day: "2-digit",
                    month: "short",
                    year: "numeric",
                    hour: "2-digit",
                    minute: "2-digit",
                };
        return new Intl.DateTimeFormat(undefined, formatOptions).format(date);
    }

    function timeAgo(value) {
        if (!value) return "—";
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return "—";
        const seconds = Math.max(1, Math.floor((Date.now() - date.getTime()) / 1000));
        if (seconds < 60) return "just now";
        const minutes = Math.floor(seconds / 60);
        if (minutes < 60) return `${minutes}m ago`;
        const hours = Math.floor(minutes / 60);
        if (hours < 24) return `${hours}h ago`;
        const days = Math.floor(hours / 24);
        if (days < 7) return `${days}d ago`;
        return formatDate(value, { dateOnly: true });
    }

    function formatHours(hours) {
        const number = Number(hours);
        if (!Number.isFinite(number)) return "—";
        if (number <= 0) return "—";
        if (number < 1) return `${Math.max(1, Math.round(number * 60))}m`;
        if (number < 24) return `${Math.round(number)}h`;
        return `${(number / 24).toFixed(1)}d`;
    }

    function titleCase(value) {
        return String(value || "")
            .toLowerCase()
            .replace(/\b\w/g, (letter) => letter.toUpperCase());
    }

    function truncate(value, length = 90) {
        const text = String(value || "");
        return text.length > length ? `${text.slice(0, length - 1)}…` : text;
    }

    function initials(name) {
        const words = String(name || "Anonymous")
            .trim()
            .split(/\s+/)
            .filter(Boolean);
        if (!words.length || words[0].toLowerCase() === "anonymous") return "AN";
        return words
            .slice(0, 2)
            .map((word) => word[0].toUpperCase())
            .join("");
    }

    /* ---------- Status & priority presentation ---------- */

    const STATUS_TONES = {
        Pending: "warning",
        Acknowledged: "info",
        "In Progress": "brand",
        Resolved: "success",
        Rejected: "danger",
        Reopened: "warning",
    };

    function toneForStatus(status) {
        return STATUS_TONES[status] || "neutral";
    }

    function statusBadge(status) {
        return `<span class="badge tone-${toneForStatus(status)}">${escapeHtml(status)}</span>`;
    }

    function priorityBadge(priority) {
        const tone = priority === "High" ? "danger" : priority === "Medium" ? "warning" : "neutral";
        return `<span class="badge tone-${tone} plain">${escapeHtml(priority)}</span>`;
    }

    function statusIcon(status) {
        return (
            {
                Pending: "clock",
                Acknowledged: "inbox",
                "In Progress": "refresh",
                Resolved: "check-circle",
                Rejected: "x",
                Reopened: "refresh",
            }[status] || "circle"
        );
    }

    function categoryIcon(slug) {
        return (
            {
                hostel: "building",
                academics: "book",
                safety: "shield",
                sanitation: "sparkles",
                food: "utensils",
                transport: "bus",
                it: "laptop",
                other: "help",
            }[slug] || "help"
        );
    }

    /* ---------- Toasts & clipboard ---------- */

    let toastStack = null;

    function toast(message, tone = "success", timeout = 4200) {
        if (!toastStack) {
            toastStack = document.createElement("div");
            toastStack.className = "toast-stack";
            document.body.appendChild(toastStack);
        }
        const element = document.createElement("div");
        element.className = `toast tone-${tone}`;
        element.setAttribute("role", tone === "danger" ? "alert" : "status");
        const iconName =
            tone === "danger" ? "alert-circle" : tone === "warning" ? "clock" : "check-circle";
        element.innerHTML = `${icon(iconName, 18)}<span>${escapeHtml(message)}</span>`;
        toastStack.appendChild(element);
        const dismiss = () => {
            element.classList.add("leaving");
            setTimeout(() => element.remove(), 220);
        };
        setTimeout(dismiss, timeout);
        return element;
    }

    async function copyText(text) {
        try {
            await navigator.clipboard.writeText(text);
            return true;
        } catch {
            const textarea = document.createElement("textarea");
            textarea.value = text;
            textarea.style.position = "fixed";
            textarea.style.opacity = "0";
            document.body.appendChild(textarea);
            textarea.select();
            let copied = false;
            try {
                copied = document.execCommand("copy");
            } catch {
                copied = false;
            }
            textarea.remove();
            return copied;
        }
    }

    /* ---------- Theme ---------- */

    function getStoredTheme() {
        try {
            return localStorage.getItem(THEME_KEY) || "";
        } catch {
            return "";
        }
    }

    function currentTheme() {
        return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
    }

    function applyTheme(theme, persist = true) {
        const next = theme === "dark" ? "dark" : "light";
        document.documentElement.dataset.theme = next;
        if (persist) {
            try {
                localStorage.setItem(THEME_KEY, next);
            } catch {
                /* ignore */
            }
        }
        document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
            button.innerHTML = icon(next === "dark" ? "sun" : "moon", 18);
            button.setAttribute("aria-label", `Switch to ${next === "dark" ? "light" : "dark"} theme`);
            button.setAttribute("title", `Switch to ${next === "dark" ? "light" : "dark"} theme`);
        });
        window.dispatchEvent(new CustomEvent("rjit:theme", { detail: next }));
    }

    function toggleTheme() {
        applyTheme(currentTheme() === "dark" ? "light" : "dark");
    }

    function initTheme() {
        const stored = getStoredTheme();
        const systemDark =
            window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
        applyTheme(stored || document.documentElement.dataset.theme || (systemDark ? "dark" : "light"), false);
    }

    /* ---------- DOM helpers ---------- */

    function qs(selector, root = document) {
        return root.querySelector(selector);
    }

    function qsa(selector, root = document) {
        return Array.from(root.querySelectorAll(selector));
    }

    function debounce(fn, delay = 250) {
        let timer;
        return (...args) => {
            clearTimeout(timer);
            timer = setTimeout(() => fn(...args), delay);
        };
    }

    function onReady(fn) {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", fn, { once: true });
        } else {
            fn();
        }
    }

    /* ---------- Boot ---------- */

    initTheme();
    hydrateIcons();
    onReady(() => {
        hydrateIcons();
        document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
            button.addEventListener("click", toggleTheme);
        });

        // When previewing through Live Server, /admin belongs to Flask, not the static server.
        if (isStaticDevMode) {
            document.querySelectorAll('a[href="/admin"], a[href="/admin/"]').forEach((link) => {
                link.setAttribute("href", `${BACKEND_ORIGIN}/admin`);
            });
            document.querySelectorAll('a[href="/"]').forEach((link) => {
                link.setAttribute("href", `${BACKEND_ORIGIN}/`);
            });
        }
    });

    window.RJIT = {
        API_BASE,
        BACKEND_ORIGIN,
        ApiClientError,
        ICONS,
        api,
        applyTheme,
        categoryIcon,
        clearAdminToken,
        copyText,
        currentTheme,
        debounce,
        downloadCsv,
        escapeHtml,
        formatDate,
        formatHours,
        formatNumber,
        getAdminToken,
        hydrateIcons,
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
        toggleTheme,
        truncate,
    };
})();
