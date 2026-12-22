/* ════════════════════════════════════════════════════════════
   HireAI — Light Pastel AI Recruitment SaaS Controller
   - Sidebar & SPA Navigation
   - Real-Data Dashboard & Analytics (Chart.js)
   - Live Flask /predict Integration (Preserving All Form IDs)
   - LocalStorage Persistence & CSV Export
   ════════════════════════════════════════════════════════════ */

'use strict';

const STORAGE_KEY = 'hireai_predictions_v1';
const FORM_FIELDS = ['experience', 'salary', 'projects', 'ai_score', 'education', 'job_role'];

const PALETTE = {
    violet:   '#8B72E8',
    lavender: '#B9A7FF',
    softBlue: '#8EB2FF',
    skyCyan:  '#83D8E8',
    softPink: '#F6B8D0',
    pinkDeep: '#E28AAE',
    mint:     '#A9DEC8',
    mintDeep: '#5CC39A',
    navy:     '#253858',
    muted:    '#7E8FA8',
    gridLine: 'rgba(37, 56, 88, 0.07)'
};

let predictions = loadPredictions();
let toastsEnabled = true;

// Chart.js instances
const charts = {
    dist: null,
    analytics: null,
    education: null,
    trend: null
};

/* ══════════════════════════════════════════════════
   1. STORAGE HELPERS
══════════════════════════════════════════════════ */
function loadPredictions() {
    try {
        const raw = localStorage.getItem(STORAGE_KEY);
        const parsed = raw ? JSON.parse(raw) : [];
        return Array.isArray(parsed) ? parsed : [];
    } catch {
        return [];
    }
}

function savePredictions() {
    try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(predictions));
    } catch {
        // Ignore storage quota errors
    }
}

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

/* ══════════════════════════════════════════════════
   2. TOAST NOTIFICATIONS
══════════════════════════════════════════════════ */
function showToast(message, type = 'info', duration = 3400) {
    if (!toastsEnabled) return;
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.classList.add('toast-out');
        setTimeout(() => toast.remove(), 260);
    }, duration);
}

/* ══════════════════════════════════════════════════
   3. NAVIGATION & RESPONSIVE SIDEBAR
══════════════════════════════════════════════════ */
const sidebar        = document.getElementById('sidebar');
const sidebarOverlay = document.getElementById('sidebar-overlay');
const topbarTitle    = document.getElementById('topbar-title');
const topbarSubtitle = document.getElementById('topbar-subtitle');

function closeMobileSidebar() {
    sidebar?.classList.remove('open');
    sidebarOverlay?.classList.remove('active');
}

function navigateTo(viewName) {
    const targetSection = document.getElementById(`view-${viewName}`);
    if (!targetSection) return;

    document.querySelectorAll('.view-section').forEach(sec => sec.classList.remove('active'));
    targetSection.classList.add('active');

    document.querySelectorAll('.nav-item[data-nav]').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.nav === viewName);
    });

    if (topbarTitle)    topbarTitle.textContent    = targetSection.dataset.title || 'HireAI';
    if (topbarSubtitle) topbarSubtitle.textContent = targetSection.dataset.subtitle || '';

    closeMobileSidebar();
    window.scrollTo({ top: 0, behavior: 'smooth' });

    // Resize charts cleanly when switching into Dashboard or Analytics
    if (viewName === 'dashboard' || viewName === 'analytics') {
        requestAnimationFrame(() => updateAllCharts());
    }
}

document.addEventListener('click', e => {
    const navTrigger = e.target.closest('[data-nav]');
    if (!navTrigger) return;
    if (navTrigger.tagName === 'A') e.preventDefault();
    navigateTo(navTrigger.dataset.nav);
});

document.getElementById('mobile-menu-btn')?.addEventListener('click', () => {
    sidebar?.classList.add('open');
    sidebarOverlay?.classList.add('active');
});

document.getElementById('sidebar-close-btn')?.addEventListener('click', closeMobileSidebar);
sidebarOverlay?.addEventListener('click', closeMobileSidebar);

/* ══════════════════════════════════════════════════
   4. REAL-DATA DASHBOARD, CHARTS & LEDGER
══════════════════════════════════════════════════ */
function updateKPIs() {
    const total    = predictions.length;
    const hired    = predictions.filter(p => p.verdict === 'Hired').length;
    const rejected = total - hired;
    const hireRate = total ? Math.round((hired / total) * 100) : 0;
    const rejRate  = total ? Math.round((rejected / total) * 100) : 0;
    const avgScoreNum = total
        ? predictions.reduce((sum, p) => sum + Number(p.ai_score || 0), 0) / total
        : null;
    const avgScore = avgScoreNum !== null ? avgScoreNum.toFixed(1) : '—';

    const setText = (id, val) => {
        const el = document.getElementById(id);
        if (el) el.textContent = val;
    };

    setText('kpi-total', total);
    setText('kpi-total-sub', total === 1 ? '1 candidate evaluated' : `${total} evaluated in workspace`);
    setText('kpi-hired', hired);
    setText('kpi-hired-sub', `${hireRate}% approval rate`);
    setText('kpi-rejected', rejected);
    setText('kpi-rejected-sub', `${rejRate}% rejection rate`);
    setText('kpi-avg-score', avgScore);
    setText('kpi-avg-sub', total ? 'Mean across evaluated profiles' : 'Across evaluated profiles');
    setText('ledger-count', `${total} ${total === 1 ? 'record' : 'records'}`);

    // Compact editorial welcome session metadata
    setText(
        'workspace-session-status',
        total ? `${total} ${total === 1 ? 'evaluation' : 'evaluations'} · Last at ${predictions[0].timeLabel}` : 'No evaluations yet'
    );

    // Dominant metric pipeline ratio bar
    const hireSeg = document.getElementById('pipeline-seg-hire');
    const rejSeg  = document.getElementById('pipeline-seg-reject');
    const legend  = document.getElementById('pipeline-bar-legend');
    if (hireSeg) hireSeg.style.width = total ? `${hireRate}%` : '0%';
    if (rejSeg)  rejSeg.style.width  = total ? `${rejRate}%`  : '0%';
    if (legend) {
        legend.innerHTML = total
            ? `<span>${hired} Hired (${hireRate}%)</span><span>${rejected} Rejected (${rejRate}%)</span>`
            : `<span>Awaiting first candidate evaluation</span>`;
    }

    // Compact mean AI score mini-bar
    const avgBar = document.getElementById('kpi-avg-bar');
    if (avgBar) avgBar.style.width = avgScoreNum !== null ? `${Math.min(100, Math.round(avgScoreNum))}%` : '0%';
}

function renderRolePipelines() {
    const container = document.getElementById('role-pipeline-list');
    if (!container) return;

    const roles = [
        { name: 'AI Researcher',         color: PALETTE.violet },
        { name: 'Data Scientist',        color: PALETTE.skyCyan },
        { name: 'Software Engineer',     color: PALETTE.mintDeep },
        { name: 'Cybersecurity Analyst', color: PALETTE.pinkDeep }
    ];

    container.innerHTML = roles.map(r => {
        const roleItems = predictions.filter(p => p.job_role === r.name);
        const count = roleItems.length;
        const hiredCount = roleItems.filter(p => p.verdict === 'Hired').length;
        const countLabel = count
            ? `${count} eval · ${hiredCount} hired`
            : '0 evaluated';
        return `
            <button type="button" class="role-pipeline-btn" data-prefill-role="${escapeHtml(r.name)}">
                <span class="role-pipeline-left">
                    <span class="role-accent-dot" style="background:${r.color};"></span>
                    <span class="role-pipeline-name">${escapeHtml(r.name)}</span>
                </span>
                <span class="role-pipeline-right">
                    <span class="role-pipeline-count">${escapeHtml(countLabel)}</span>
                    <span class="role-pipeline-arrow" aria-hidden="true">→</span>
                </span>
            </button>
        `;
    }).join('');
}

// Prefill job_role and jump straight to Candidate Analysis when a role pipeline is clicked
document.addEventListener('click', e => {
    const roleBtn = e.target.closest('[data-prefill-role]');
    if (!roleBtn) return;
    const roleName = roleBtn.dataset.prefillRole;
    const roleSelect = document.getElementById('job_role');
    showForm();
    navigateTo('analysis');
    if (roleSelect) {
        roleSelect.value = roleName;
        updateFormProgress();
        updateStrengthPreview();
    }
    showToast(`Role pre-selected: ${roleName}`, 'info', 2200);
});

function renderSessionInsights() {
    const body = document.getElementById('recruitment-insights-body');
    if (!body) return;

    if (!predictions.length) {
        body.innerHTML = `<p class="insights-empty-copy">Evaluate candidates to surface top-scoring roles, education patterns, and hire-rate summaries.</p>`;
        return;
    }

    // Highest AI score candidate
    const topCandidate = predictions.reduce((best, cur) =>
        Number(cur.ai_score) > Number(best.ai_score) ? cur : best
    , predictions[0]);

    // Most evaluated role
    const roleCounts = {};
    predictions.forEach(p => { roleCounts[p.job_role] = (roleCounts[p.job_role] || 0) + 1; });
    const topRole = Object.entries(roleCounts).sort((a, b) => b[1] - a[1])[0];

    // Average experience
    const avgExp = (predictions.reduce((s, p) => s + Number(p.experience || 0), 0) / predictions.length).toFixed(1);

    body.innerHTML = `
        <div class="insight-row">
            <span class="insight-label">Highest AI Score</span>
            <span class="insight-val">${escapeHtml(topCandidate.ai_score)}/100 · ${escapeHtml(topCandidate.job_role)}</span>
        </div>
        <div class="insight-row">
            <span class="insight-label">Most Evaluated Role</span>
            <span class="insight-val">${escapeHtml(topRole[0])} (${topRole[1]})</span>
        </div>
        <div class="insight-row">
            <span class="insight-label">Average Experience</span>
            <span class="insight-val">${escapeHtml(avgExp)} years</span>
        </div>
    `;
}

function renderActivityFeeds() {
    const dashList = document.getElementById('dashboard-activity-list');
    const miniList = document.getElementById('history-list');
    const tableBody = document.getElementById('analytics-table-body');

    // Dashboard Recent Activity (latest 6)
    if (dashList) {
        if (!predictions.length) {
            dashList.innerHTML = `
                <div class="editorial-empty">
                    <div class="editorial-empty-icon">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M19 8v6M22 11h-6"/></svg>
                    </div>
                    <h4>No candidate evaluations yet</h4>
                    <p>Run your first prediction to review candidate profiles, AI scores, and hiring verdicts here.</p>
                    <button class="btn-primary btn-sm" data-nav="analysis">Evaluate First Candidate</button>
                </div>
            `;
        } else {
            dashList.innerHTML = predictions.slice(0, 6).map(item => {
                const cls = item.verdict.toLowerCase();
                const initials = item.job_role.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();
                return `
                    <div class="activity-item">
                        <div class="activity-avatar ${cls}">${escapeHtml(initials)}</div>
                        <div class="activity-main">
                            <div class="activity-role">${escapeHtml(item.job_role)}</div>
                            <div class="activity-meta">${escapeHtml(item.education)} · ${escapeHtml(item.experience)} yrs exp · ${escapeHtml(item.projects)} projects</div>
                        </div>
                        <span class="activity-score-chip">AI ${escapeHtml(item.ai_score)}</span>
                        <span class="verdict-pill ${cls}">${escapeHtml(item.verdict)}</span>
                        <span class="activity-time">${escapeHtml(item.timeLabel)}</span>
                    </div>
                `;
            }).join('');
        }
    }

    // Candidate Analysis Side Mini History (latest 5)
    if (miniList) {
        if (!predictions.length) {
            miniList.innerHTML = `<p class="history-empty">No predictions yet. Submit a candidate to start.</p>`;
        } else {
            miniList.innerHTML = predictions.slice(0, 5).map(item => {
                const cls = item.verdict.toLowerCase();
                return `
                    <div class="history-item">
                        <div>
                            <div class="history-role">${escapeHtml(item.job_role)}</div>
                            <div class="history-meta">${escapeHtml(item.education)} · ${escapeHtml(item.experience)}y · AI ${escapeHtml(item.ai_score)}</div>
                        </div>
                        <span class="verdict-pill ${cls}">${escapeHtml(item.verdict)}</span>
                    </div>
                `;
            }).join('');
        }
    }

    // Analytics Ledger Table
    if (tableBody) {
        if (!predictions.length) {
            tableBody.innerHTML = `<tr><td colspan="8" class="table-empty">No evaluations recorded yet.</td></tr>`;
        } else {
            tableBody.innerHTML = predictions.map(item => {
                const cls = item.verdict.toLowerCase();
                const salFormatted = `$${Number(item.salary).toLocaleString()}`;
                return `
                    <tr>
                        <td><strong>${escapeHtml(item.job_role)}</strong></td>
                        <td>${escapeHtml(item.education)}</td>
                        <td>${escapeHtml(item.experience)} yrs</td>
                        <td>${escapeHtml(item.projects)}</td>
                        <td>${escapeHtml(salFormatted)}</td>
                        <td>${escapeHtml(item.ai_score)} / 100</td>
                        <td><span class="verdict-pill ${cls}">${escapeHtml(item.verdict)}</span></td>
                        <td>${escapeHtml(item.timeLabel)}</td>
                    </tr>
                `;
            }).join('');
        }
    }
}

function toggleChartVisibility(wrapId, emptyId, hasData) {
    const wrap  = document.getElementById(wrapId);
    const empty = document.getElementById(emptyId);
    if (wrap)  wrap.classList.toggle('hidden', !hasData);
    if (empty) empty.classList.toggle('hidden', hasData);
}

function initCharts() {
    if (typeof Chart === 'undefined') return;

    Chart.defaults.font.family = "'Inter', sans-serif";
    Chart.defaults.color = PALETTE.muted;

    // 1. Hiring Distribution (Doughnut)
    const distCtx = document.getElementById('hiring-dist-chart');
    if (distCtx) {
        charts.dist = new Chart(distCtx, {
            type: 'doughnut',
            data: {
                labels: ['Hired', 'Rejected'],
                datasets: [{
                    data: [0, 0],
                    backgroundColor: [PALETTE.mintDeep, PALETTE.pinkDeep],
                    borderColor: '#FFFFFF',
                    borderWidth: 4,
                    hoverOffset: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '68%',
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { usePointStyle: true, padding: 18, color: PALETTE.navy, font: { weight: '600', size: 12 } }
                    }
                }
            }
        });
    }

    // 2. Candidate Analytics by Role (Bar)
    const roleCtx = document.getElementById('candidate-analytics-chart');
    if (roleCtx) {
        charts.analytics = new Chart(roleCtx, {
            type: 'bar',
            data: {
                labels: [],
                datasets: [
                    {
                        label: 'Avg AI Score',
                        data: [],
                        backgroundColor: PALETTE.violet,
                        borderRadius: 8,
                        maxBarThickness: 34
                    },
                    {
                        label: 'Hired Count',
                        data: [],
                        backgroundColor: PALETTE.skyCyan,
                        borderRadius: 8,
                        maxBarThickness: 34
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        grid: { color: PALETTE.gridLine },
                        border: { display: false }
                    },
                    x: {
                        grid: { display: false },
                        border: { display: false }
                    }
                },
                plugins: {
                    legend: {
                        position: 'top',
                        align: 'end',
                        labels: { usePointStyle: true, color: PALETTE.navy, font: { weight: '600', size: 12 } }
                    }
                }
            }
        });
    }

    // 3. Outcomes by Education (Stacked/Grouped Bar)
    const eduCtx = document.getElementById('education-chart');
    if (eduCtx) {
        charts.education = new Chart(eduCtx, {
            type: 'bar',
            data: {
                labels: [],
                datasets: [
                    {
                        label: 'Hired',
                        data: [],
                        backgroundColor: PALETTE.mintDeep,
                        borderRadius: 7,
                        maxBarThickness: 28
                    },
                    {
                        label: 'Rejected',
                        data: [],
                        backgroundColor: PALETTE.softPink,
                        borderRadius: 7,
                        maxBarThickness: 28
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: PALETTE.gridLine }, border: { display: false } },
                    x: { grid: { display: false }, border: { display: false } }
                },
                plugins: {
                    legend: { position: 'bottom', labels: { usePointStyle: true, color: PALETTE.navy } }
                }
            }
        });
    }

    // 4. AI Score Trend (Line)
    const trendCtx = document.getElementById('score-trend-chart');
    if (trendCtx) {
        charts.trend = new Chart(trendCtx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'AI Score',
                    data: [],
                    borderColor: PALETTE.violet,
                    backgroundColor: 'rgba(139, 114, 232, 0.12)',
                    fill: true,
                    tension: 0.35,
                    pointRadius: 5,
                    pointHoverRadius: 7,
                    pointBackgroundColor: []
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { min: 0, max: 100, grid: { color: PALETTE.gridLine }, border: { display: false } },
                    x: { grid: { display: false }, border: { display: false } }
                },
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }
}

function updateAllCharts() {
    const hasData = predictions.length > 0;
    toggleChartVisibility('dist-chart-wrap', 'dist-empty', hasData);
    toggleChartVisibility('analytics-chart-wrap', 'analytics-empty', hasData);
    toggleChartVisibility('edu-chart-wrap', 'edu-empty', hasData);
    toggleChartVisibility('trend-chart-wrap', 'trend-empty', hasData);

    if (!hasData) return;

    // 1. Hiring Distribution
    if (charts.dist) {
        const hired    = predictions.filter(p => p.verdict === 'Hired').length;
        const rejected = predictions.length - hired;
        charts.dist.data.datasets[0].data = [hired, rejected];
        charts.dist.resize();
        charts.dist.update();
    }

    // 2. Role Analytics
    if (charts.analytics) {
        const roles = ['AI Researcher', 'Data Scientist', 'Cybersecurity Analyst', 'Software Engineer'];
        const activeRoles = roles.filter(r => predictions.some(p => p.job_role === r));
        const avgScores = activeRoles.map(role => {
            const items = predictions.filter(p => p.job_role === role);
            return Math.round(items.reduce((s, p) => s + Number(p.ai_score), 0) / items.length);
        });
        const hiredCounts = activeRoles.map(role =>
            predictions.filter(p => p.job_role === role && p.verdict === 'Hired').length
        );

        charts.analytics.data.labels = activeRoles.map(r => r.replace(' ', '\n'));
        charts.analytics.data.datasets[0].data = avgScores;
        charts.analytics.data.datasets[1].data = hiredCounts;
        charts.analytics.resize();
        charts.analytics.update();
    }

    // 3. Education Outcomes
    if (charts.education) {
        const degrees = ['B.Sc', 'B.Tech', 'MBA', 'M.Tech', 'PhD'];
        const activeDegrees = degrees.filter(d => predictions.some(p => p.education === d));
        charts.education.data.labels = activeDegrees;
        charts.education.data.datasets[0].data = activeDegrees.map(d =>
            predictions.filter(p => p.education === d && p.verdict === 'Hired').length
        );
        charts.education.data.datasets[1].data = activeDegrees.map(d =>
            predictions.filter(p => p.education === d && p.verdict === 'Rejected').length
        );
        charts.education.resize();
        charts.education.update();
    }

    // 4. Chronological Score Trend (oldest -> newest, up to 15)
    if (charts.trend) {
        const chronological = predictions.slice(0, 15).reverse();
        charts.trend.data.labels = chronological.map((_, idx) => `#${idx + 1}`);
        charts.trend.data.datasets[0].data = chronological.map(p => Number(p.ai_score));
        charts.trend.data.datasets[0].pointBackgroundColor = chronological.map(p =>
            p.verdict === 'Hired' ? PALETTE.mintDeep : PALETTE.pinkDeep
        );
        charts.trend.resize();
        charts.trend.update();
    }
}

function syncAllViews() {
    updateKPIs();
    renderRolePipelines();
    renderSessionInsights();
    renderActivityFeeds();
    updateAllCharts();
}

/* ══════════════════════════════════════════════════
   5. FORM PROGRESS, SCORE BAR & LIVE STRENGTH INDEX
══════════════════════════════════════════════════ */
function updateFormProgress() {
    const filled = FORM_FIELDS.filter(id => {
        const el = document.getElementById(id);
        return el && String(el.value).trim() !== '';
    }).length;

    const pct = (filled / FORM_FIELDS.length) * 100;
    const bar   = document.getElementById('form-progress-bar');
    const label = document.getElementById('form-progress-label');
    if (bar)   bar.style.width = `${pct}%`;
    if (label) label.textContent = `${filled} / ${FORM_FIELDS.length} fields`;
}

function updateScoreBar() {
    const aiInput  = document.getElementById('ai_score');
    const barWrap  = document.getElementById('score-bar-wrap');
    const barFill  = document.getElementById('score-bar-fill');
    const barLabel = document.getElementById('score-bar-label');
    if (!aiInput || !barWrap) return;

    if (aiInput.value === '') {
        barWrap.classList.remove('visible');
        return;
    }

    const val = Math.min(100, Math.max(0, parseFloat(aiInput.value) || 0));
    barWrap.classList.add('visible');
    barFill.style.width = `${val}%`;
    barLabel.textContent = `${val}/100`;
    barFill.style.background = val >= 75
        ? 'linear-gradient(90deg, #5CC39A, #83D8E8)'
        : val >= 50
            ? 'linear-gradient(90deg, #8B72E8, #8EB2FF)'
            : 'linear-gradient(90deg, #E28AAE, #F6B8D0)';
}

function updateStrengthPreview() {
    const exp    = parseFloat(document.getElementById('experience')?.value) || 0;
    const salary = parseFloat(document.getElementById('salary')?.value) || 0;
    const proj   = parseFloat(document.getElementById('projects')?.value) || 0;
    const ai     = parseFloat(document.getElementById('ai_score')?.value) || 0;
    const edu    = document.getElementById('education')?.value || '';
    const role   = document.getElementById('job_role')?.value || '';

    const eduScore  = { 'B.Sc': 58, 'B.Tech': 68, 'MBA': 72, 'M.Tech': 80, 'PhD': 92 };
    const roleScore = { 'Software Engineer': 65, 'Data Scientist': 74, 'Cybersecurity Analyst': 70, 'AI Researcher': 80 };

    const expVal  = exp > 0 ? Math.min(100, (exp / 10) * 100) : 0;
    const projVal = proj > 0 ? Math.min(100, (proj / 15) * 100) : 0;
    const salVal  = salary > 0 ? Math.max(20, Math.min(100, 100 - Math.abs(salary - 85000) / 2200)) : 0;
    const eduVal  = eduScore[edu] || 0;
    const roleVal = roleScore[role] || 0;
    const aiVal   = Math.min(100, Math.max(0, ai));

    const active = [expVal, projVal, salVal, eduVal, roleVal, aiVal].filter(v => v > 0);
    const scoreEl = document.getElementById('strength-score');
    const fillEl  = document.getElementById('strength-fill');
    const badgeEl = document.getElementById('strength-badges');

    if (!active.length) {
        if (scoreEl) scoreEl.textContent = '—';
        if (fillEl)  fillEl.style.width = '0%';
        if (badgeEl) badgeEl.innerHTML = `<span class="hint-text">Fill candidate fields to preview profile signals.</span>`;
        return;
    }

    const avg = Math.round(active.reduce((a, b) => a + b, 0) / active.length);
    if (scoreEl) scoreEl.textContent = `${avg}%`;
    if (fillEl) {
        fillEl.style.width = `${avg}%`;
        fillEl.style.background = avg >= 75
            ? 'linear-gradient(90deg, #5CC39A, #83D8E8)'
            : avg >= 50
                ? 'linear-gradient(90deg, #8B72E8, #8EB2FF)'
                : 'linear-gradient(90deg, #E28AAE, #F6B8D0)';
    }

    const badges = [];
    if (exp >= 5) badges.push({ text: `${exp} yrs experience`, cls: 'badge-good' });
    else if (exp > 0) badges.push({ text: 'Early career', cls: 'badge-ok' });
    if (proj >= 8) badges.push({ text: `${proj} projects`, cls: 'badge-good' });
    if (ai >= 75) badges.push({ text: 'High AI score', cls: 'badge-good' });
    else if (ai > 0 && ai < 50) badges.push({ text: 'Low AI score', cls: 'badge-weak' });
    if (edu === 'PhD' || edu === 'M.Tech') badges.push({ text: edu, cls: 'badge-good' });
    if (salary > 130000) badges.push({ text: 'Premium salary ask', cls: 'badge-ok' });

    if (badgeEl) {
        badgeEl.innerHTML = badges.length
            ? badges.map(b => `<span class="strength-badge ${b.cls}">${escapeHtml(b.text)}</span>`).join('')
            : `<span class="hint-text">Keep completing fields for more profile signals.</span>`;
    }
}

FORM_FIELDS.forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    const handler = () => {
        updateFormProgress();
        if (id === 'ai_score') updateScoreBar();
        updateStrengthPreview();
    };
    el.addEventListener('input', handler);
    el.addEventListener('change', handler);
});

/* ══════════════════════════════════════════════════
   6. FORM SUBMISSION & RESULT PANEL
══════════════════════════════════════════════════ */
const form        = document.getElementById('prediction-form');
const submitBtn   = document.getElementById('submit-btn');
const btnText     = submitBtn?.querySelector('.btn-text');
const btnIcon     = submitBtn?.querySelector('.btn-icon');
const btnLoader   = submitBtn?.querySelector('.btn-loader');
const formCard    = document.getElementById('form-card');
const resultPanel = document.getElementById('result-panel');
const predText    = document.getElementById('prediction-text');
const resultMsg   = document.getElementById('result-message');
const rerunBtn    = document.getElementById('rerun-btn');
const resetBtn    = document.getElementById('reset-form-btn');

function setLoading(on) {
    if (!submitBtn) return;
    btnText?.classList.toggle('hidden', on);
    btnIcon?.classList.toggle('hidden', on);
    btnLoader?.classList.toggle('hidden', !on);
    submitBtn.disabled = on;
}

function renderBreakdown(data) {
    const container = document.getElementById('breakdown-bars');
    if (!container) return;

    const eduMap  = { 'B.Sc': 58, 'B.Tech': 68, 'MBA': 72, 'M.Tech': 80, 'PhD': 92 };
    const roleMap = { 'Software Engineer': 65, 'Data Scientist': 74, 'Cybersecurity Analyst': 70, 'AI Researcher': 80 };

    const items = [
        { label: 'AI Score',   val: Math.min(100, Math.max(0, Number(data.ai_score) || 0)) },
        { label: 'Experience', val: Math.min(100, (Number(data.experience) / 10) * 100) },
        { label: 'Projects',   val: Math.min(100, (Number(data.projects) / 15) * 100) },
        { label: 'Education',  val: eduMap[data.education] || 0 },
        { label: 'Role Bench', val: roleMap[data.job_role] || 0 }
    ];

    container.innerHTML = items.map(item => {
        const bg = item.val >= 75
            ? 'linear-gradient(90deg, #5CC39A, #83D8E8)'
            : item.val >= 50
                ? 'linear-gradient(90deg, #8B72E8, #8EB2FF)'
                : 'linear-gradient(90deg, #E28AAE, #F6B8D0)';
        return `
            <div class="breakdown-bar-row">
                <span class="breakdown-bar-label">${item.label}</span>
                <div class="breakdown-bar-track">
                    <div class="breakdown-bar-fill" style="background:${bg};" data-target="${Math.round(item.val)}"></div>
                </div>
                <span class="breakdown-bar-val">${Math.round(item.val)}%</span>
            </div>
        `;
    }).join('');

    requestAnimationFrame(() => {
        container.querySelectorAll('.breakdown-bar-fill').forEach(el => {
            el.style.width = `${el.dataset.target}%`;
        });
    });
}

function showResult(verdict, data) {
    const isHired = verdict === 'Hired';
    if (resultPanel) resultPanel.className = `surface-card result-panel ${isHired ? 'hired' : 'rejected'}`;
    if (predText)    predText.textContent  = verdict;

    const iconEl = document.getElementById('result-icon');
    if (iconEl) iconEl.textContent = isHired ? '✓' : '✕';

    if (resultMsg) {
        resultMsg.textContent = isHired
            ? 'This candidate meets the ML model criteria for a positive hiring recommendation.'
            : 'This candidate profile fell below the ML model hiring threshold for the selected role.';
    }

    const summaryGrid = document.getElementById('result-summary-grid');
    if (summaryGrid) {
        summaryGrid.innerHTML = `
            <div class="summary-chip">
                <div class="summary-chip-label">Job Role</div>
                <div class="summary-chip-val">${escapeHtml(data.job_role)}</div>
            </div>
            <div class="summary-chip">
                <div class="summary-chip-label">Education</div>
                <div class="summary-chip-val">${escapeHtml(data.education)}</div>
            </div>
            <div class="summary-chip">
                <div class="summary-chip-label">AI Score</div>
                <div class="summary-chip-val">${escapeHtml(data.ai_score)} / 100</div>
            </div>
            <div class="summary-chip">
                <div class="summary-chip-label">Experience</div>
                <div class="summary-chip-val">${escapeHtml(data.experience)} Years</div>
            </div>
            <div class="summary-chip">
                <div class="summary-chip-label">Projects</div>
                <div class="summary-chip-val">${escapeHtml(data.projects)} Completed</div>
            </div>
            <div class="summary-chip">
                <div class="summary-chip-label">Salary Ask</div>
                <div class="summary-chip-val">$${Number(data.salary).toLocaleString()}</div>
            </div>
        `;
    }

    renderBreakdown(data);

    formCard?.classList.add('hidden');
    resultPanel?.classList.remove('hidden');

    showToast(
        isHired ? 'Prediction complete: Candidate Hired' : 'Prediction complete: Candidate Rejected',
        isHired ? 'success' : 'error'
    );
}

function showForm() {
    resultPanel?.classList.add('hidden');
    formCard?.classList.remove('hidden');
}

form?.addEventListener('submit', async e => {
    e.preventDefault();

    const unfilled = FORM_FIELDS.filter(id => !document.getElementById(id)?.value);
    if (unfilled.length) {
        showToast(`Please complete: ${unfilled.join(', ')}`, 'error');
        return;
    }

    setLoading(true);
    const payload = {
        experience: document.getElementById('experience').value,
        salary:     document.getElementById('salary').value,
        projects:   document.getElementById('projects').value,
        ai_score:   document.getElementById('ai_score').value,
        education:  document.getElementById('education').value,
        job_role:   document.getElementById('job_role').value
    };

    try {
        const res = await fetch('/predict', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const json = await res.json();

        if (!res.ok || json.error) {
            showToast(json.error || 'Prediction request failed.', 'error', 4500);
            return;
        }

        if (json.prediction) {
            const record = {
                id: Date.now(),
                ...payload,
                verdict: json.prediction,
                timestamp: new Date().toISOString(),
                timeLabel: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            };
            predictions.unshift(record);
            savePredictions();
            syncAllViews();
            showResult(json.prediction, payload);
        }
    } catch {
        showToast('Could not reach Flask /predict endpoint. Check server status.', 'error', 4500);
    } finally {
        setLoading(false);
    }
});

rerunBtn?.addEventListener('click', () => {
    showForm();
});

resetBtn?.addEventListener('click', () => {
    form?.reset();
    document.getElementById('score-bar-wrap')?.classList.remove('visible');
    updateFormProgress();
    updateStrengthPreview();
    showToast('Form fields cleared', 'info', 2000);
});

/* ══════════════════════════════════════════════════
   7. HISTORY CLEAR, CSV EXPORT & SETTINGS
══════════════════════════════════════════════════ */
function clearAllHistory() {
    predictions = [];
    savePredictions();
    syncAllViews();
    showToast('Evaluation history cleared', 'info');
}

function exportCSV() {
    if (!predictions.length) {
        showToast('No evaluations to export yet', 'info');
        return;
    }
    const headers = ['Job Role', 'Education', 'Experience', 'Projects', 'Salary', 'AI Score', 'Verdict', 'Timestamp'];
    const rows = predictions.map(p => [
        p.job_role, p.education, p.experience, p.projects, p.salary, p.ai_score, p.verdict, p.timestamp
    ].map(v => `"${String(v).replace(/"/g, '""')}"`).join(','));

    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `hireai-evaluations-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('CSV exported successfully', 'success');
}

document.getElementById('history-clear')?.addEventListener('click', clearAllHistory);
document.getElementById('dashboard-clear-btn')?.addEventListener('click', clearAllHistory);
document.getElementById('settings-clear-btn')?.addEventListener('click', clearAllHistory);
document.getElementById('export-csv-btn')?.addEventListener('click', exportCSV);
document.getElementById('settings-export-btn')?.addEventListener('click', exportCSV);

document.getElementById('setting-toasts')?.addEventListener('change', e => {
    toastsEnabled = e.target.checked;
});

/* ══════════════════════════════════════════════════
   8. RESUME INTELLIGENCE (PHASE 1A — PDF EXTRACTION)
══════════════════════════════════════════════════ */
(function initResumeIntelligence() {
    const MAX_RESUME_BYTES = 5 * 1024 * 1024; // 5 MB

    const fileInput       = document.getElementById('resume-file-input');
    const dropzone        = document.getElementById('resume-dropzone');
    const browseBtn       = document.getElementById('resume-browse-btn');
    const fileCard        = document.getElementById('resume-file-card');
    const fileNameEl      = document.getElementById('resume-file-name');
    const fileSizeEl      = document.getElementById('resume-file-size');
    const replaceBtn      = document.getElementById('resume-replace-btn');
    const removeBtn       = document.getElementById('resume-remove-btn');
    const errorAlert      = document.getElementById('resume-error-alert');
    const errorText       = document.getElementById('resume-error-text');
    const extractBtn      = document.getElementById('resume-extract-btn');
    const btnLabel        = extractBtn?.querySelector('.resume-btn-label');
    const btnArrow        = extractBtn?.querySelector('.resume-btn-arrow');
    const btnLoader       = extractBtn?.querySelector('.resume-btn-loader');

    const emptyState      = document.getElementById('resume-empty-state');
    const loadingState    = document.getElementById('resume-loading-state');
    const outputState     = document.getElementById('resume-output-state');
    const resultActions   = document.getElementById('resume-result-actions');
    const uploadAnotherTop = document.getElementById('resume-upload-another-top');
    const uploadAnotherBtn = document.getElementById('resume-upload-another-btn');
    const copyBtn         = document.getElementById('resume-copy-btn');

    const metaFilename    = document.getElementById('resume-meta-filename');
    const metaPages       = document.getElementById('resume-meta-pages');
    const metaChars       = document.getElementById('resume-meta-chars');
    const textPreview     = document.getElementById('resume-text-preview');

    // Phase 1B AI Analysis elements
    const analyzeBtn      = document.getElementById('resume-analyze-btn');
    const analyzeLabel    = analyzeBtn?.querySelector('.analyze-btn-label');
    const analyzeIcon     = analyzeBtn?.querySelector('.analyze-btn-icon');
    const analyzeLoader   = analyzeBtn?.querySelector('.analyze-btn-loader');
    const aiErrorAlert    = document.getElementById('resume-ai-error-alert');
    const aiErrorText     = document.getElementById('resume-ai-error-text');
    const aiSection       = document.getElementById('resume-ai-section');
    const aiLoading       = document.getElementById('resume-ai-loading');
    const aiOutput        = document.getElementById('resume-ai-output');
    const aiWarningsBox   = document.getElementById('ai-warnings-box');
    const aiWarningsList  = document.getElementById('ai-warnings-list');

    if (!fileInput || !dropzone || !extractBtn) return;

    let selectedFile = null;
    let isExtracting = false;
    let isAnalyzing  = false;
    let lastResumeId = null;
    let lastExtractedText = '';

    function resetAIAnalysis() {
        isAnalyzing = false;
        aiErrorAlert?.classList.add('hidden');
        if (aiErrorText) aiErrorText.textContent = '';
        aiSection?.classList.add('hidden');
        aiLoading?.classList.add('hidden');
        aiOutput?.classList.add('hidden');
        if (analyzeBtn) analyzeBtn.disabled = false;
        analyzeLabel?.classList.remove('hidden');
        analyzeIcon?.classList.remove('hidden');
        analyzeLoader?.classList.add('hidden');
    }

    function formatFileSize(bytes) {
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    function showResumeError(msg) {
        if (errorText) errorText.textContent = msg;
        errorAlert?.classList.remove('hidden');
    }

    function clearResumeError() {
        if (errorText) errorText.textContent = '';
        errorAlert?.classList.add('hidden');
    }

    function setResultView(mode) {
        emptyState?.classList.toggle('hidden', mode !== 'empty');
        loadingState?.classList.toggle('hidden', mode !== 'loading');
        outputState?.classList.toggle('hidden', mode !== 'output');
        resultActions?.classList.toggle('hidden', mode !== 'output');
        uploadAnotherTop?.classList.toggle('hidden', mode !== 'output');
    }

    function setExtractingUI(active) {
        isExtracting = active;
        extractBtn.disabled = active || !selectedFile;
        btnLabel?.classList.toggle('hidden', active);
        btnArrow?.classList.toggle('hidden', active);
        btnLoader?.classList.toggle('hidden', !active);
        if (replaceBtn) replaceBtn.disabled = active;
        if (removeBtn)  removeBtn.disabled  = active;
    }

    function clearSelectedFile(resetResults = false) {
        selectedFile = null;
        fileInput.value = '';
        fileCard?.classList.add('hidden');
        dropzone.classList.remove('hidden');
        extractBtn.disabled = true;
        clearResumeError();
        if (resetResults) {
            lastResumeId = null;
            lastExtractedText = '';
            if (textPreview) textPreview.textContent = '';
            setResultView('empty');
            resetAIAnalysis();
        }
    }

    function handleFileSelection(file) {
        clearResumeError();
        if (!file) return;

        if (!file.name.toLowerCase().endsWith('.pdf')) {
            clearSelectedFile(false);
            showResumeError('Invalid file type. Please upload a PDF (.pdf) resume.');
            showToast('Only PDF files are supported', 'error');
            return;
        }

        if (file.size === 0) {
            clearSelectedFile(false);
            showResumeError('The selected PDF file is empty (0 bytes).');
            showToast('Selected file is empty', 'error');
            return;
        }

        if (file.size > MAX_RESUME_BYTES) {
            clearSelectedFile(false);
            showResumeError(`File size (${formatFileSize(file.size)}) exceeds the 5 MB limit.`);
            showToast('PDF exceeds the 5 MB maximum size', 'error');
            return;
        }

        selectedFile = file;
        if (fileNameEl) fileNameEl.textContent = file.name;
        if (fileSizeEl) fileSizeEl.textContent = formatFileSize(file.size);
        fileCard?.classList.remove('hidden');
        dropzone.classList.add('hidden');
        extractBtn.disabled = false;
    }

    // Open file picker
    browseBtn?.addEventListener('click', e => {
        e.stopPropagation();
        if (!isExtracting) fileInput.click();
    });

    dropzone.addEventListener('click', () => {
        if (!isExtracting) fileInput.click();
    });

    dropzone.addEventListener('keydown', e => {
        if ((e.key === 'Enter' || e.key === ' ') && !isExtracting) {
            e.preventDefault();
            fileInput.click();
        }
    });

    replaceBtn?.addEventListener('click', () => {
        if (!isExtracting) fileInput.click();
    });

    removeBtn?.addEventListener('click', () => {
        if (!isExtracting) {
            clearSelectedFile(true);
            showToast('Resume removed', 'info', 2000);
        }
    });

    const resetForAnother = () => {
        if (isExtracting) return;
        clearSelectedFile(true);
        fileInput.click();
    };
    uploadAnotherBtn?.addEventListener('click', resetForAnother);
    uploadAnotherTop?.addEventListener('click', resetForAnother);

    fileInput.addEventListener('change', () => {
        const file = fileInput.files && fileInput.files[0];
        if (file) handleFileSelection(file);
    });

    // Drag-and-drop handlers
    ['dragenter', 'dragover'].forEach(evtName => {
        dropzone.addEventListener(evtName, e => {
            e.preventDefault();
            e.stopPropagation();
            if (!isExtracting) dropzone.classList.add('drag-over');
        });
    });

    ['dragleave', 'drop'].forEach(evtName => {
        dropzone.addEventListener(evtName, e => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('drag-over');
        });
    });

    dropzone.addEventListener('drop', e => {
        if (isExtracting) return;
        const files = e.dataTransfer?.files;
        if (files && files.length > 0) {
            handleFileSelection(files[0]);
        }
    });

    // Extract Resume -> POST /api/resume/upload
    extractBtn.addEventListener('click', async () => {
        if (!selectedFile || isExtracting) return;

        clearResumeError();
        setExtractingUI(true);
        setResultView('loading');

        const formData = new FormData();
        formData.append('resume', selectedFile);

        try {
            const response = await fetch('/api/resume/upload', {
                method: 'POST',
                body: formData
            });

            let data = null;
            try {
                data = await response.json();
            } catch {
                data = { success: false, error: 'Unexpected server response while extracting PDF.' };
            }

            if (!response.ok || !data.success) {
                const errMsg = data?.error || 'Unable to extract text from this PDF.';
                showResumeError(errMsg);
                setResultView('empty');
                showToast(errMsg, 'error', 4200);
                return;
            }

            if (metaFilename) {
                metaFilename.textContent = data.filename || selectedFile.name;
                metaFilename.title = data.filename || selectedFile.name;
            }
            if (metaPages) metaPages.textContent = String(data.page_count ?? 0);
            if (metaChars) metaChars.textContent = Number(data.character_count ?? 0).toLocaleString();
            if (textPreview) textPreview.textContent = data.extracted_text || '';

            lastResumeId = data.resume_id || null;
            lastExtractedText = data.extracted_text || '';
            resetAIAnalysis();

            setResultView('output');
            showToast('Resume text extracted successfully', 'success');
        } catch {
            const msg = 'Could not reach the server. Please verify Flask is running and try again.';
            showResumeError(msg);
            setResultView('empty');
            showToast(msg, 'error', 4200);
        } finally {
            setExtractingUI(false);
        }
    });

    // Copy extracted text
    copyBtn?.addEventListener('click', async () => {
        const text = textPreview?.textContent || '';
        if (!text) return;
        try {
            await navigator.clipboard.writeText(text);
            showToast('Extracted text copied to clipboard', 'success', 2200);
        } catch {
            showToast('Unable to copy to clipboard in this browser', 'error', 2600);
        }
    });

    // ── Phase 1B: Render Structured Candidate Profile ──
    function renderCandidateProfile(candidate) {
        const c = candidate || {};
        const contact = c.contact || {};
        const skills = c.technical_skills || {};

        // Warnings
        const warnings = Array.isArray(c.extraction_warnings) ? c.extraction_warnings : [];
        if (aiWarningsBox && aiWarningsList) {
            if (warnings.length) {
                aiWarningsList.innerHTML = warnings.map(w => `<li>${escapeHtml(w)}</li>`).join('');
                aiWarningsBox.classList.remove('hidden');
            } else {
                aiWarningsBox.classList.add('hidden');
            }
        }

        // 1. Personal Information
        const personalEl = document.getElementById('ai-personal-content');
        if (personalEl) {
            const rows = [
                ['Name', c.candidate_name],
                ['Email', contact.email],
                ['Phone', contact.phone],
                ['Location', contact.location],
                ['LinkedIn', contact.linkedin],
                ['GitHub', contact.github],
                ['Portfolio', contact.portfolio]
            ];
            personalEl.innerHTML = `<div class="ai-kv-list">${rows.map(([label, val]) => `
                <div class="ai-kv-row">
                    <span class="ai-kv-label">${label}</span>
                    <span class="ai-kv-val ${val ? '' : 'is-missing'}">${val ? escapeHtml(val) : 'Not specified'}</span>
                </div>
            `).join('')}</div>`;
        }

        // 2. Education
        const eduEl = document.getElementById('ai-education-content');
        if (eduEl) {
            const eduList = Array.isArray(c.education) ? c.education : [];
            eduEl.innerHTML = eduList.length
                ? `<div class="ai-entry-list">${eduList.map(e => `
                    <div class="ai-entry-item">
                        <div class="ai-entry-top">
                            <span class="ai-entry-title">${escapeHtml(e.degree || 'Degree not specified')}${e.specialization ? ` · ${escapeHtml(e.specialization)}` : ''}</span>
                            ${e.graduation_year ? `<span class="ai-entry-date">${escapeHtml(e.graduation_year)}</span>` : ''}
                        </div>
                        ${e.institution ? `<div class="ai-entry-sub">${escapeHtml(e.institution)}</div>` : ''}
                        ${e.academic_qualifications ? `<div class="ai-entry-desc">${escapeHtml(e.academic_qualifications)}</div>` : ''}
                    </div>
                `).join('')}</div>`
                : `<p class="ai-empty-note">No education details found in resume.</p>`;
        }

        // 3. Technical Skills
        const skillsEl = document.getElementById('ai-skills-content');
        if (skillsEl) {
            const groups = [
                ['Programming Languages', skills.programming_languages, 'ai-chip-violet'],
                ['Frameworks', skills.frameworks, 'ai-chip-blue'],
                ['Databases', skills.databases, 'ai-chip-cyan'],
                ['Cloud', skills.cloud, 'ai-chip-mint'],
                ['AI / ML', skills.ai_ml, 'ai-chip-violet'],
                ['Tools', skills.tools, ''],
                ['Other Technical', skills.other, '']
            ].filter(([, list]) => Array.isArray(list) && list.length > 0);

            skillsEl.innerHTML = groups.length
                ? `<div class="ai-skill-groups">${groups.map(([title, list, cls]) => `
                    <div>
                        <div class="ai-skill-group-title">${title}</div>
                        <div class="ai-chip-wrap">${list.map(s => `<span class="ai-chip ${cls}">${escapeHtml(s)}</span>`).join('')}</div>
                    </div>
                `).join('')}</div>`
                : `<p class="ai-empty-note">No technical skills listed in resume.</p>`;
        }

        // 4. Professional Experience
        const expPill = document.getElementById('ai-exp-years-pill');
        if (expPill) {
            expPill.textContent = c.experience_years !== null && c.experience_years !== undefined
                ? `${c.experience_years} ${Number(c.experience_years) === 1 ? 'year' : 'years'}`
                : 'Not specified';
        }
        const expEl = document.getElementById('ai-experience-content');
        if (expEl) {
            const workList = Array.isArray(c.work_experience) ? c.work_experience : [];
            expEl.innerHTML = workList.length
                ? `<div class="ai-entry-list">${workList.map(w => `
                    <div class="ai-entry-item">
                        <div class="ai-entry-top">
                            <span class="ai-entry-title">${escapeHtml(w.role || 'Role not specified')}</span>
                            ${w.duration ? `<span class="ai-entry-date">${escapeHtml(w.duration)}</span>` : ''}
                        </div>
                        ${w.company ? `<div class="ai-entry-sub">${escapeHtml(w.company)}</div>` : ''}
                        ${Array.isArray(w.responsibilities) && w.responsibilities.length
                            ? `<ul class="ai-bullet-list">${w.responsibilities.map(r => `<li>${escapeHtml(r)}</li>`).join('')}</ul>`
                            : ''}
                    </div>
                `).join('')}</div>`
                : `<p class="ai-empty-note">No professional full-time experience listed.</p>`;
        }

        // 5. Internships
        const internEl = document.getElementById('ai-internships-content');
        if (internEl) {
            const interns = Array.isArray(c.internships) ? c.internships : [];
            internEl.innerHTML = interns.length
                ? `<div class="ai-entry-list">${interns.map(i => `
                    <div class="ai-entry-item">
                        <div class="ai-entry-top">
                            <span class="ai-entry-title">${escapeHtml(i.role || 'Intern')}</span>
                            ${i.duration ? `<span class="ai-entry-date">${escapeHtml(i.duration)}</span>` : ''}
                        </div>
                        ${i.company ? `<div class="ai-entry-sub">${escapeHtml(i.company)}</div>` : ''}
                        ${Array.isArray(i.responsibilities) && i.responsibilities.length
                            ? `<ul class="ai-bullet-list">${i.responsibilities.map(r => `<li>${escapeHtml(r)}</li>`).join('')}</ul>`
                            : ''}
                    </div>
                `).join('')}</div>`
                : `<p class="ai-empty-note">No internships listed in resume.</p>`;
        }

        // 6. Projects
        const projEl = document.getElementById('ai-projects-content');
        if (projEl) {
            const projects = Array.isArray(c.projects) ? c.projects : [];
            projEl.innerHTML = projects.length
                ? `<div class="ai-entry-list">${projects.map(p => `
                    <div class="ai-entry-item">
                        <div class="ai-entry-top">
                            <span class="ai-entry-title">${escapeHtml(p.name || 'Untitled Project')}</span>
                            ${p.duration ? `<span class="ai-entry-date">${escapeHtml(p.duration)}</span>` : ''}
                        </div>
                        ${p.description ? `<div class="ai-entry-desc">${escapeHtml(p.description)}</div>` : ''}
                        ${Array.isArray(p.technologies) && p.technologies.length
                            ? `<div class="ai-chip-wrap" style="margin-top:8px;">${p.technologies.map(t => `<span class="ai-chip ai-chip-blue">${escapeHtml(t)}</span>`).join('')}</div>`
                            : ''}
                    </div>
                `).join('')}</div>`
                : `<p class="ai-empty-note">No projects listed in resume.</p>`;
        }

        // 7. Certifications
        const certEl = document.getElementById('ai-certifications-content');
        if (certEl) {
            const certs = Array.isArray(c.certifications) ? c.certifications : [];
            certEl.innerHTML = certs.length
                ? `<div class="ai-entry-list">${certs.map(cert => `
                    <div class="ai-entry-item">
                        <div class="ai-entry-top">
                            <span class="ai-entry-title">${escapeHtml(cert.name || 'Certification')}</span>
                            ${cert.date ? `<span class="ai-entry-date">${escapeHtml(cert.date)}</span>` : ''}
                        </div>
                        ${cert.issuer ? `<div class="ai-entry-sub">${escapeHtml(cert.issuer)}</div>` : ''}
                    </div>
                `).join('')}</div>`
                : `<p class="ai-empty-note">No certifications listed in resume.</p>`;
        }

        // 8. Achievements, Publications & Extracurriculars
        const achEl = document.getElementById('ai-achievements-content');
        if (achEl) {
            const sections = [
                ['Achievements', c.achievements],
                ['Publications', c.publications],
                ['Extracurricular Activities', c.extracurriculars]
            ].filter(([, list]) => Array.isArray(list) && list.length > 0);

            achEl.innerHTML = sections.length
                ? sections.map(([label, list]) => `
                    <div style="margin-bottom:10px;">
                        <div class="ai-skill-group-title">${label}</div>
                        <ul class="ai-bullet-list">${list.map(item => `<li>${escapeHtml(item)}</li>`).join('')}</ul>
                    </div>
                `).join('')
                : `<p class="ai-empty-note">No achievements, publications, or extracurriculars listed.</p>`;
        }
    }

    // Analyze Resume with AI -> POST /api/resume/analyze
    analyzeBtn?.addEventListener('click', async () => {
        if (isAnalyzing || (!lastResumeId && !lastExtractedText)) return;

        isAnalyzing = true;
        analyzeBtn.disabled = true;
        analyzeLabel?.classList.add('hidden');
        analyzeIcon?.classList.add('hidden');
        analyzeLoader?.classList.remove('hidden');
        aiErrorAlert?.classList.add('hidden');

        aiSection?.classList.remove('hidden');
        aiLoading?.classList.remove('hidden');
        aiOutput?.classList.add('hidden');
        aiSection?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });

        try {
            const payload = lastResumeId
                ? { resume_id: lastResumeId, resume_text: lastExtractedText }
                : { resume_text: lastExtractedText };

            const res = await fetch('/api/resume/analyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            let data = null;
            try {
                data = await res.json();
            } catch {
                data = { success: false, error: 'Unexpected server response during AI analysis.' };
            }

            if (!res.ok || !data.success || !data.candidate) {
                const msg = data?.error || 'Unable to analyze resume with AI.';
                if (aiErrorText) aiErrorText.textContent = msg;
                aiErrorAlert?.classList.remove('hidden');
                aiSection?.classList.add('hidden');
                showToast(msg, 'error', 4200);
                return;
            }

            renderCandidateProfile(data.candidate);
            aiLoading?.classList.add('hidden');
            aiOutput?.classList.remove('hidden');
            showToast('AI candidate profile extracted', 'success');
        } catch {
            const msg = 'Could not reach the AI analysis endpoint. Check server status.';
            if (aiErrorText) aiErrorText.textContent = msg;
            aiErrorAlert?.classList.remove('hidden');
            aiSection?.classList.add('hidden');
            showToast(msg, 'error', 4200);
        } finally {
            isAnalyzing = false;
            analyzeBtn.disabled = false;
            analyzeLabel?.classList.remove('hidden');
            analyzeIcon?.classList.remove('hidden');
            analyzeLoader?.classList.add('hidden');
        }
    });
})();

/* ══════════════════════════════════════════════════
   9. BOOTSTRAP
══════════════════════════════════════════════════ */
initCharts();
syncAllViews();
updateFormProgress();
updateStrengthPreview();
