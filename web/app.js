/**
 * VNeGP Agent — Frontend Application
 * Handles real-time monitoring, download history, and settings management.
 */

(function () {
    "use strict";

    // ── Configuration ────────────────────────────────────────────
    const API_BASE = window.location.origin;
    const POLL_INTERVAL = 3000; // 3 seconds
    const HEALTH_INTERVAL = 5000; // 5 seconds

    // ── DOM References ───────────────────────────────────────────
    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => document.querySelectorAll(sel);

    const statusBadge = $("#statusBadge");
    const statusText = statusBadge.querySelector(".status-text");
    const statTotal = $("#statTotal");
    const statSuccess = $("#statSuccess");
    const statErrors = $("#statErrors");
    const statSize = $("#statSize");
    const downloadList = $("#downloadList");
    const emptyState = $("#emptyState");
    const uptimeDisplay = $("#uptimeDisplay");
    const portDisplay = $("#portDisplay");
    const dirDisplay = $("#dirDisplay");
    const settingsModal = $("#settingsModal");
    const downloadDirInput = $("#downloadDirInput");
    const toastContainer = $("#toastContainer");

    // ── State ────────────────────────────────────────────────────
    let isOnline = false;
    let lastHistoryLength = 0;
    let pollTimer = null;
    let healthTimer = null;

    // ── Utility Functions ────────────────────────────────────────

    function formatSize(bytes) {
        if (bytes === 0) return "0 B";
        const units = ["B", "KB", "MB", "GB", "TB"];
        const i = Math.floor(Math.log(bytes) / Math.log(1024));
        return (bytes / Math.pow(1024, i)).toFixed(1) + " " + units[i];
    }

    function formatUptime(seconds) {
        if (seconds < 60) return `${seconds}s`;
        if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        return `${h}h ${m}m`;
    }

    function formatTime(isoString) {
        const d = new Date(isoString);
        return d.toLocaleTimeString("vi-VN", {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
        });
    }

    function getFileIcon(filename) {
        const ext = filename.split(".").pop().toLowerCase();
        const iconMap = {
            pdf: "📄",
            doc: "📝", docx: "📝",
            xls: "📊", xlsx: "📊",
            zip: "📦", rar: "📦", "7z": "📦",
            jpg: "🖼️", jpeg: "🖼️", png: "🖼️", gif: "🖼️",
        };
        return iconMap[ext] || "📎";
    }

    // ── Toast Notifications ──────────────────────────────────────

    function showToast(message, type = "success") {
        const toast = document.createElement("div");
        toast.className = `toast ${type}`;

        const iconSvg =
            type === "success"
                ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`
                : `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>`;

        toast.innerHTML = `
            <div class="toast-icon">${iconSvg}</div>
            <span class="toast-message">${message}</span>
        `;

        toastContainer.appendChild(toast);

        // Auto-remove after 4 seconds
        setTimeout(() => {
            toast.style.animation = "toastOut 0.3s ease-in forwards";
            setTimeout(() => toast.remove(), 300);
        }, 4000);
    }

    // ── API Calls ────────────────────────────────────────────────

    async function fetchHealth() {
        try {
            const res = await fetch(`${API_BASE}/api/health`, { signal: AbortSignal.timeout(3000) });
            if (!res.ok) throw new Error("Not OK");
            const data = await res.json();

            if (!isOnline) {
                isOnline = true;
                statusBadge.className = "status-badge online";
                statusText.textContent = "Đang hoạt động";
            }

            // Update stats
            statTotal.textContent = data.totalDownloads;
            statSuccess.textContent = data.successCount;
            statErrors.textContent = data.errorCount;
            statSize.textContent = formatSize(data.totalBytes);

            // Update footer
            uptimeDisplay.textContent = `Thời gian chạy: ${formatUptime(data.uptime)}`;
            portDisplay.textContent = `Port: ${data.port}`;
            dirDisplay.textContent = data.downloadDir;

            return data;
        } catch (e) {
            if (isOnline) {
                isOnline = false;
                statusBadge.className = "status-badge offline";
                statusText.textContent = "Mất kết nối";
            }
            return null;
        }
    }

    async function fetchHistory() {
        try {
            const res = await fetch(`${API_BASE}/api/history?limit=100`, { signal: AbortSignal.timeout(3000) });
            if (!res.ok) return [];
            return await res.json();
        } catch {
            return [];
        }
    }

    async function clearHistory() {
        try {
            await fetch(`${API_BASE}/api/history/clear`, { method: "POST" });
            showToast("Đã xoá lịch sử");
            renderHistory([]);
            await fetchHealth();
        } catch {
            showToast("Không thể xoá lịch sử", "error");
        }
    }

    async function openFolder() {
        try {
            await fetch(`${API_BASE}/api/open-folder`, { method: "POST" });
        } catch {
            showToast("Không thể mở thư mục", "error");
        }
    }

    async function updateSettings(downloadDir) {
        try {
            const res = await fetch(`${API_BASE}/api/settings`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ downloadDir }),
            });
            const data = await res.json();
            if (res.ok) {
                showToast(`Đã cập nhật thư mục: ${data.downloadDir}`);
                settingsModal.classList.remove("open");
            } else {
                showToast(data.error || "Lỗi cập nhật", "error");
            }
        } catch {
            showToast("Không thể cập nhật cài đặt", "error");
        }
    }

    // ── Render Functions ─────────────────────────────────────────

    function renderHistory(history) {
        // Remove all items except the empty state
        const items = downloadList.querySelectorAll(".download-item");
        items.forEach((item) => item.remove());

        if (history.length === 0) {
            emptyState.style.display = "flex";
            return;
        }

        emptyState.style.display = "none";

        history.forEach((item, idx) => {
            const el = document.createElement("div");
            el.className = "download-item";
            if (idx === 0 && history.length > lastHistoryLength && lastHistoryLength > 0) {
                el.style.animationDelay = "0s";
            }

            const isSuccess = item.status === "success";
            const iconSvg = isSuccess
                ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>`
                : `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>`;

            el.innerHTML = `
                <div class="dl-icon ${item.status}">
                    ${iconSvg}
                </div>
                <div class="dl-info">
                    <div class="dl-filename" title="${item.filename}">
                        ${getFileIcon(item.filename)} ${item.filename}
                    </div>
                    <div class="dl-meta">
                        <span>${formatTime(item.timestamp)}</span>
                        ${isSuccess ? `<span>•</span><span>${formatSize(item.size)}</span>` : ""}
                        ${item.error ? `<span>•</span><span style="color: var(--error)">${item.error.substring(0, 60)}...</span>` : ""}
                    </div>
                </div>
                <span class="dl-status ${item.status}">
                    ${isSuccess ? "Thành công" : "Lỗi"}
                </span>
            `;

            downloadList.appendChild(el);
        });

        lastHistoryLength = history.length;
    }

    // ── Polling Loop ─────────────────────────────────────────────

    async function poll() {
        const history = await fetchHistory();
        if (history.length !== lastHistoryLength) {
            // Show toast for new downloads
            if (lastHistoryLength > 0 && history.length > lastHistoryLength) {
                const newest = history[0];
                if (newest.status === "success") {
                    showToast(`✅ Đã tải: ${newest.filename}`);
                } else {
                    showToast(`❌ Lỗi: ${newest.filename}`, "error");
                }
            }
            renderHistory(history);
        }
    }

    // ── Event Handlers ───────────────────────────────────────────

    function setupEventListeners() {
        // Settings modal
        $("#settingsBtn").addEventListener("click", async () => {
            settingsModal.classList.add("open");
            try {
                const res = await fetch(`${API_BASE}/api/settings`);
                const data = await res.json();
                downloadDirInput.value = data.downloadDir;
                $("#infoPort").textContent = data.port;
            } catch {}
            try {
                const health = await fetchHealth();
                if (health) {
                    $("#infoPlatform").textContent = health.platform;
                    $("#infoVersion").textContent = health.version;
                }
            } catch {}
        });

        $("#closeSettingsBtn").addEventListener("click", () => {
            settingsModal.classList.remove("open");
        });

        settingsModal.addEventListener("click", (e) => {
            if (e.target === settingsModal) {
                settingsModal.classList.remove("open");
            }
        });

        // Save settings
        $("#saveDirBtn").addEventListener("click", () => {
            const dir = downloadDirInput.value.trim();
            if (dir) updateSettings(dir);
        });

        // Toolbar buttons
        $("#refreshBtn").addEventListener("click", async () => {
            await fetchHealth();
            await poll();
            showToast("Đã làm mới dữ liệu");
        });

        $("#clearHistoryBtn").addEventListener("click", () => {
            if (confirm("Bạn có chắc chắn muốn xoá toàn bộ lịch sử tải xuống?")) {
                clearHistory();
            }
        });

        $("#openFolderBtn").addEventListener("click", openFolder);

        // Keyboard shortcut
        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape") {
                settingsModal.classList.remove("open");
            }
        });
    }

    // ── Initialization ───────────────────────────────────────────

    async function init() {
        setupEventListeners();

        // Initial fetch
        await fetchHealth();
        await poll();

        // Start polling
        healthTimer = setInterval(fetchHealth, HEALTH_INTERVAL);
        pollTimer = setInterval(poll, POLL_INTERVAL);
    }

    // Boot
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
