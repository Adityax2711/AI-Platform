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
    // Always stop webcam/mic/TTS cleanly if user navigates away from Interview Assistant
    if (viewName !== 'interview' && typeof window.HireAIStopInterviewMedia === 'function') {
        window.HireAIStopInterviewMedia();
    }
    if (viewName === 'skillgap' && typeof window.HireAILoadSkillGapBenchmarks === 'function') {
        window.HireAILoadSkillGapBenchmarks();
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

    // Phase 1B / 2A–2D elements
    const jdTitleInput    = document.getElementById('jd-job-title');
    const jdDescInput     = document.getElementById('jd-description');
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

    // Phase 2A Match Dashboard elements
    const matchPanel       = document.getElementById('match-analysis-panel');
    const genImpBtn        = document.getElementById('generate-improvements-btn');
    const openEditorBtn    = document.getElementById('open-editor-direct-btn');
    const impErrorAlert    = document.getElementById('improvements-error-alert');
    const impErrorText     = document.getElementById('improvements-error-text');

    // Phase 2B Improvements elements
    const impSection       = document.getElementById('improvements-section');
    const impLoading       = document.getElementById('improvements-loading');
    const impOutput        = document.getElementById('improvements-output');
    const optAcceptAllBtn  = document.getElementById('opt-accept-all-btn');
    const gotoBuilderBtn   = document.getElementById('goto-builder-btn');

    // Phase 2C/2D Builder & PDF elements
    const builderSection   = document.getElementById('resume-builder-section');
    const editorContainer  = document.getElementById('resume-editor-container');
    const livePreviewEl    = document.getElementById('live-resume-preview');
    const templateBadge    = document.getElementById('preview-template-badge');
    const builderRestoreBtn = document.getElementById('builder-restore-btn');
    const pdfPreviewBtn    = document.getElementById('pdf-preview-btn');
    const pdfDownloadBtn   = document.getElementById('pdf-download-btn');
    const pdfRegenBtn      = document.getElementById('pdf-regenerate-btn');
    const pdfBackEditBtn   = document.getElementById('pdf-back-edit-btn');
    const pdfDrawer        = document.getElementById('pdf-preview-drawer');
    const pdfIframe        = document.getElementById('pdf-preview-iframe');
    const pdfErrorAlert    = document.getElementById('pdf-error-alert');
    const pdfErrorText     = document.getElementById('pdf-error-text');

    if (!fileInput || !dropzone || !extractBtn) return;

    let selectedFile = null;
    let isExtracting = false;
    let isAnalyzing  = false;
    let isImproving  = false;
    let isGeneratingPdf = false;
    let lastResumeId = null;
    let lastExtractedText = '';
    let originalCandidate = null;
    let editableResume = null;
    let currentJobAnalysis = null;
    let currentMatchAnalysis = null;
    let currentOptimization = null;
    let suggestionDecisions = {};
    let currentPdfBlobUrl = null;

    function deepClone(obj) {
        return JSON.parse(JSON.stringify(obj));
    }

    function revokePdfUrl() {
        if (currentPdfBlobUrl) {
            URL.revokeObjectURL(currentPdfBlobUrl);
            currentPdfBlobUrl = null;
        }
    }

    function resetAIAnalysis() {
        isAnalyzing = false;
        isImproving = false;
        originalCandidate = null;
        editableResume = null;
        currentJobAnalysis = null;
        currentMatchAnalysis = null;
        currentOptimization = null;
        suggestionDecisions = {};
        revokePdfUrl();

        aiErrorAlert?.classList.add('hidden');
        if (aiErrorText) aiErrorText.textContent = '';
        impErrorAlert?.classList.add('hidden');
        pdfErrorAlert?.classList.add('hidden');
        aiSection?.classList.add('hidden');
        aiLoading?.classList.add('hidden');
        aiOutput?.classList.add('hidden');
        matchPanel?.classList.add('hidden');
        impSection?.classList.add('hidden');
        builderSection?.classList.add('hidden');
        pdfDrawer?.classList.add('hidden');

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
            if (window.HireAIResumes) {
                window.HireAIResumes.register({
                    resume_id: lastResumeId,
                    filename: data.filename || selectedFile.name,
                    page_count: data.page_count ?? 0,
                    character_count: data.character_count ?? 0,
                    extracted_text: lastExtractedText
                });
            }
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

    // ── Phase 2A: Render Explainable Job Match Dashboard ──
    function renderMatchAnalysis(match, jobAnalysis) {
        if (!matchPanel || !match) return;

        const titleSub = document.getElementById('match-target-subtitle');
        if (titleSub) {
            titleSub.textContent = jobAnalysis?.job_title
                ? `Explainable evidence alignment for: ${jobAnalysis.job_title}`
                : 'Explainable evidence comparison against target job requirements';
        }

        const scoreEl = document.getElementById('match-score-num');
        const bandEl  = document.getElementById('match-band-label');
        const discEl  = document.getElementById('match-disclaimer');
        if (scoreEl) scoreEl.textContent = `${match.explainable_match_score ?? 0}%`;
        if (bandEl)  bandEl.textContent  = match.match_band || 'Alignment Summary';
        if (discEl)  discEl.textContent  = match.disclaimer || '';

        const critEl = document.getElementById('match-criteria-list');
        if (critEl) {
            const criteria = Array.isArray(match.criteria_breakdown) ? match.criteria_breakdown : [];
            critEl.innerHTML = criteria.map(c => `
                <div class="criteria-row">
                    <div class="criteria-row-head">
                        <span>${escapeHtml(c.criterion)} (${c.weight_pct}%)</span>
                        <span>${c.score}%</span>
                    </div>
                    <div class="criteria-track"><div class="criteria-fill" style="width:${Math.min(100, Math.max(0, c.score))}%"></div></div>
                    <span class="criteria-note">${escapeHtml(c.note)}</span>
                </div>
            `).join('');
        }

        const foundEl = document.getElementById('match-skills-found');
        if (foundEl) {
            const found = Array.isArray(match.relevant_skills_found) ? match.relevant_skills_found : [];
            foundEl.innerHTML = found.length
                ? `<div class="ai-chip-wrap">${found.map(s => `<span class="ai-chip ai-chip-mint">${escapeHtml(s)}</span>`).join('')}</div>`
                : `<p class="ai-empty-note">No direct skill matches detected yet.</p>`;
        }

        const missingEl = document.getElementById('match-missing-skills');
        if (missingEl) {
            const gaps = Array.isArray(match.missing_skills) ? match.missing_skills : [];
            const statusMap = {
                absent: { label: 'Not in Resume', cls: 'gap-absent' },
                not_clearly_demonstrated: { label: 'Not Clearly Demonstrated', cls: 'gap-partial' },
                not_verifiable: { label: 'Not Verifiable from Text', cls: 'gap-unverif' }
            };
            missingEl.innerHTML = gaps.length
                ? `<div class="gap-item-list">${gaps.map(g => {
                    const meta = statusMap[g.status] || statusMap.absent;
                    return `
                        <div class="gap-item">
                            <div class="gap-item-head">
                                <span class="gap-skill-name">${escapeHtml(g.skill)}</span>
                                <span class="gap-status-badge ${meta.cls}">${meta.label}</span>
                            </div>
                            <span class="gap-explanation">${escapeHtml(g.explanation)}</span>
                        </div>
                    `;
                }).join('')}</div>`
                : `<p class="ai-empty-note">No skill gaps flagged for the listed job requirements.</p>`;
        }

        const expRelEl = document.getElementById('match-exp-relevance');
        if (expRelEl) expRelEl.textContent = match.experience_relevance || '';

        const relProjEl = document.getElementById('match-relevant-projects');
        if (relProjEl) {
            const rps = Array.isArray(match.relevant_projects) ? match.relevant_projects : [];
            relProjEl.innerHTML = rps.length
                ? `<ul class="ai-bullet-list">${rps.map(p => `<li>${escapeHtml(p)}</li>`).join('')}</ul>`
                : `<p class="ai-empty-note">No projects explicitly matched job keywords.</p>`;
        }

        const gapsNotesEl = document.getElementById('match-gaps-notes');
        if (gapsNotesEl) {
            const missingSecs = Array.isArray(match.missing_sections) ? match.missing_sections : [];
            const weakDescs   = Array.isArray(match.weak_descriptions) ? match.weak_descriptions : [];
            const combined = [
                ...missingSecs.map(s => `Missing section: ${s}`),
                ...weakDescs
            ];
            gapsNotesEl.innerHTML = combined.length
                ? `<ul class="ai-bullet-list">${combined.map(n => `<li>${escapeHtml(n)}</li>`).join('')}</ul>`
                : `<p class="ai-empty-note">Core sections and descriptions look structurally complete.</p>`;
        }

        const kwEl = document.getElementById('match-keywords');
        if (kwEl) {
            const kws = Array.isArray(match.keyword_recommendations) ? match.keyword_recommendations : [];
            kwEl.innerHTML = kws.length
                ? `<div class="ai-skill-group-title">Keyword Recommendations (Only Add If True)</div><div class="ai-chip-wrap">${kws.map(k => `<span class="ai-chip ai-chip-cyan">${escapeHtml(k)}</span>`).join('')}</div>`
                : '';
        }

        matchPanel.classList.remove('hidden');
    }

    // ── Phase 2C: Initialize Editable Resume State ──
    function initEditableResumeFromCandidate(candidate, targetRole) {
        const base = deepClone(candidate || {});
        return {
            template: 'modern',
            candidate_name: base.candidate_name || '',
            target_role: (targetRole || '').trim(),
            professional_summary: '',
            contact: {
                email: base.contact?.email || '',
                phone: base.contact?.phone || '',
                location: base.contact?.location || '',
                linkedin: base.contact?.linkedin || '',
                github: base.contact?.github || '',
                portfolio: base.contact?.portfolio || ''
            },
            technical_skills: {
                programming_languages: base.technical_skills?.programming_languages || [],
                frameworks: base.technical_skills?.frameworks || [],
                databases: base.technical_skills?.databases || [],
                cloud: base.technical_skills?.cloud || [],
                ai_ml: base.technical_skills?.ai_ml || [],
                tools: base.technical_skills?.tools || [],
                other: base.technical_skills?.other || []
            },
            education: Array.isArray(base.education) ? base.education : [],
            work_experience: Array.isArray(base.work_experience) ? base.work_experience : [],
            internships: Array.isArray(base.internships) ? base.internships : [],
            projects: Array.isArray(base.projects) ? base.projects : [],
            certifications: Array.isArray(base.certifications) ? base.certifications : [],
            achievements: Array.isArray(base.achievements) ? base.achievements : [],
            publications: Array.isArray(base.publications) ? base.publications : [],
            extracurriculars: Array.isArray(base.extracurriculars) ? base.extracurriculars : []
        };
    }

    // ── Phase 2B: Apply / Revert AI Suggestion onto Editable Resume ──
    function applySuggestionToResume(sug) {
        if (!editableResume || !sug) return;
        const sec = sug.section;
        const idx = typeof sug.item_index === 'number' ? sug.item_index : 0;

        if (sec === 'summary') {
            editableResume.professional_summary = sug.improved_content;
        } else if (sec === 'projects' && editableResume.projects[idx]) {
            editableResume.projects[idx].description = sug.improved_content;
        } else if (sec === 'work_experience' && editableResume.work_experience[idx]) {
            editableResume.work_experience[idx].responsibilities = sug.improved_content
                .split(/\n|•|- /).map(s => s.trim()).filter(Boolean);
        } else if (sec === 'internships' && editableResume.internships[idx]) {
            editableResume.internships[idx].responsibilities = sug.improved_content
                .split(/\n|•|- /).map(s => s.trim()).filter(Boolean);
        } else if (sec === 'skills' && currentOptimization?.organized_skills) {
            editableResume.technical_skills = deepClone(currentOptimization.organized_skills);
        } else if (sec === 'achievements') {
            const lines = sug.improved_content.split(/\n|;/).map(s => s.trim()).filter(Boolean);
            if (lines.length) editableResume.achievements = lines;
        }
    }

    function revertSuggestionInResume(sug) {
        if (!editableResume || !originalCandidate || !sug) return;
        const sec = sug.section;
        const idx = typeof sug.item_index === 'number' ? sug.item_index : 0;

        if (sec === 'summary') {
            editableResume.professional_summary = '';
        } else if (sec === 'projects' && originalCandidate.projects?.[idx] && editableResume.projects[idx]) {
            editableResume.projects[idx].description = originalCandidate.projects[idx].description || '';
        } else if (sec === 'work_experience' && originalCandidate.work_experience?.[idx] && editableResume.work_experience[idx]) {
            editableResume.work_experience[idx].responsibilities = deepClone(originalCandidate.work_experience[idx].responsibilities || []);
        } else if (sec === 'internships' && originalCandidate.internships?.[idx] && editableResume.internships[idx]) {
            editableResume.internships[idx].responsibilities = deepClone(originalCandidate.internships[idx].responsibilities || []);
        } else if (sec === 'skills' && originalCandidate.technical_skills) {
            editableResume.technical_skills = deepClone(originalCandidate.technical_skills);
        } else if (sec === 'achievements') {
            editableResume.achievements = deepClone(originalCandidate.achievements || []);
        }
    }

    function renderOptimizationResults(opt) {
        if (!impOutput || !opt) return;

        const learnBox = document.getElementById('opt-skills-to-learn-box');
        const learnWrap = document.getElementById('opt-skills-to-learn');
        const skillsToLearn = Array.isArray(opt.skills_to_learn) ? opt.skills_to_learn : [];
        if (learnBox && learnWrap) {
            if (skillsToLearn.length) {
                learnWrap.innerHTML = skillsToLearn.map(s => `<span class="ai-chip ai-chip-cyan">${escapeHtml(s)}</span>`).join('');
                learnBox.classList.remove('hidden');
            } else {
                learnBox.classList.add('hidden');
            }
        }

        const listEl = document.getElementById('opt-suggestions-list');
        const suggestions = Array.isArray(opt.suggestions) ? opt.suggestions : [];

        // If improved_summary exists and isn't already represented as a summary suggestion, prepend one
        const allSuggestions = [...suggestions];
        if (opt.improved_summary && !allSuggestions.some(s => s.section === 'summary')) {
            allSuggestions.unshift({
                id: 'sug_summary_auto',
                section: 'summary',
                item_index: null,
                field: 'professional_summary',
                original_content: 'No tailored summary present',
                improved_content: opt.improved_summary,
                reason: 'Adds a concise, role-aligned summary built strictly from your verified resume details.',
                supporting_evidence: 'Candidate education, skills, and project/work profile.',
                requires_confirmation: false
            });
        }
        currentOptimization._renderedSuggestions = allSuggestions;

        if (listEl) {
            listEl.innerHTML = allSuggestions.length
                ? allSuggestions.map(s => {
                    const state = suggestionDecisions[s.id] || 'pending';
                    return `
                        <div class="suggestion-card state-${state}" data-sug-id="${escapeHtml(s.id)}">
                            <div class="suggestion-head">
                                <div class="suggestion-badges">
                                    <span class="soft-tag tag-violet">${escapeHtml(s.section.replace('_', ' '))}</span>
                                    ${s.requires_confirmation ? `<span class="confirm-tag">Requires Candidate Confirmation</span>` : `<span class="soft-tag tag-mint">Grounded Polish</span>`}
                                    ${state === 'accepted' ? `<span class="soft-tag tag-mint">Accepted</span>` : ''}
                                    ${state === 'rejected' ? `<span class="soft-tag tag-pink">Rejected</span>` : ''}
                                </div>
                                <div class="suggestion-actions">
                                    <button type="button" class="btn-soft-sm" data-sug-action="accept" data-sug-id="${escapeHtml(s.id)}">Accept</button>
                                    <button type="button" class="btn-ghost-sm" data-sug-action="reject" data-sug-id="${escapeHtml(s.id)}">Reject</button>
                                    <button type="button" class="text-action-btn" data-sug-action="restore" data-sug-id="${escapeHtml(s.id)}">Restore Original</button>
                                </div>
                            </div>
                            <div class="suggestion-diff-grid">
                                <div class="diff-box">
                                    <span class="diff-label">Original Content</span>
                                    ${escapeHtml(s.original_content || 'Not present')}
                                </div>
                                <div class="diff-box diff-box-improved">
                                    <span class="diff-label">Improved Suggestion</span>
                                    ${escapeHtml(s.improved_content)}
                                </div>
                            </div>
                            <div class="suggestion-meta">
                                <div><strong>Reason:</strong> ${escapeHtml(s.reason)}</div>
                                <div><strong>Supporting Evidence:</strong> ${escapeHtml(s.supporting_evidence)}</div>
                            </div>
                        </div>
                    `;
                }).join('')
                : `<p class="ai-empty-note">No specific rewrite suggestions were needed.</p>`;
        }
    }

    // Event delegation for Accept / Reject / Restore on Suggestion Cards
    document.getElementById('opt-suggestions-list')?.addEventListener('click', e => {
        const btn = e.target.closest('[data-sug-action]');
        if (!btn || !currentOptimization?._renderedSuggestions) return;
        const id = btn.dataset.sugId;
        const action = btn.dataset.sugAction;
        const sug = currentOptimization._renderedSuggestions.find(s => s.id === id);
        if (!sug) return;

        if (action === 'accept') {
            suggestionDecisions[id] = 'accepted';
            applySuggestionToResume(sug);
            showToast('Suggestion accepted into Editable Resume', 'success', 2000);
        } else if (action === 'reject') {
            suggestionDecisions[id] = 'rejected';
            revertSuggestionInResume(sug);
            showToast('Suggestion rejected', 'info', 1800);
        } else if (action === 'restore') {
            suggestionDecisions[id] = 'pending';
            revertSuggestionInResume(sug);
            showToast('Original content restored', 'info', 1800);
        }

        renderOptimizationResults(currentOptimization);
        openBuilderSection(false);
    });

    optAcceptAllBtn?.addEventListener('click', () => {
        const list = currentOptimization?._renderedSuggestions || [];
        list.forEach(s => {
            suggestionDecisions[s.id] = 'accepted';
            applySuggestionToResume(s);
        });
        renderOptimizationResults(currentOptimization);
        openBuilderSection(false);
        showToast('All suggestions applied to Editable Resume', 'success', 2200);
    });

    // ── Phase 2C: Interactive Editable Resume Builder & Live Preview ──
    function parseCsvList(str) {
        return String(str || '').split(',').map(s => s.trim()).filter(Boolean);
    }

    function renderLivePreview() {
        if (!livePreviewEl || !editableResume) return;
        const r = editableResume;
        const tpl = r.template || 'modern';
        const labels = {
            modern: 'Modern Professional',
            minimal_ats: 'Minimal ATS-Friendly',
            technical: 'Technical Developer'
        };

        livePreviewEl.className = `resume-paper-sheet tpl-${tpl}`;
        if (templateBadge) templateBadge.textContent = labels[tpl] || 'Modern Professional';

        const contactBits = [r.contact.email, r.contact.phone, r.contact.location, r.contact.linkedin, r.contact.github, r.contact.portfolio].filter(Boolean);

        const skillsHtml = (() => {
            const groups = [
                ['Languages', r.technical_skills.programming_languages],
                ['Frameworks', r.technical_skills.frameworks],
                ['Databases', r.technical_skills.databases],
                ['Cloud', r.technical_skills.cloud],
                ['AI / ML', r.technical_skills.ai_ml],
                ['Tools', r.technical_skills.tools],
                ['Other', r.technical_skills.other]
            ].filter(([, arr]) => Array.isArray(arr) && arr.length > 0);
            if (!groups.length) return '';
            return `<div class="paper-sec-title">Technical Skills</div>` +
                groups.map(([k, arr]) => `<div><strong>${k}:</strong> ${arr.map(escapeHtml).join(', ')}</div>`).join('');
        })();

        const workHtml = r.work_experience.length
            ? `<div class="paper-sec-title">Professional Experience</div>` + r.work_experience.map(w => `
                <div style="margin-bottom:6px;">
                    <div class="paper-row-head"><span>${escapeHtml(w.role || 'Role')}${w.company ? ` — ${escapeHtml(w.company)}` : ''}</span><span class="paper-date">${escapeHtml(w.duration || '')}</span></div>
                    ${(w.responsibilities || []).length ? `<ul class="paper-ul">${w.responsibilities.map(b => `<li>${escapeHtml(b)}</li>`).join('')}</ul>` : ''}
                </div>
            `).join('')
            : '';

        const internHtml = r.internships.length
            ? `<div class="paper-sec-title">Internships</div>` + r.internships.map(i => `
                <div style="margin-bottom:6px;">
                    <div class="paper-row-head"><span>${escapeHtml(i.role || 'Intern')}${i.company ? ` — ${escapeHtml(i.company)}` : ''}</span><span class="paper-date">${escapeHtml(i.duration || '')}</span></div>
                    ${(i.responsibilities || []).length ? `<ul class="paper-ul">${i.responsibilities.map(b => `<li>${escapeHtml(b)}</li>`).join('')}</ul>` : ''}
                </div>
            `).join('')
            : '';

        const projHtml = r.projects.length
            ? `<div class="paper-sec-title">Projects</div>` + r.projects.map(p => `
                <div style="margin-bottom:6px;">
                    <div class="paper-row-head"><span>${escapeHtml(p.name || 'Project')}</span><span class="paper-date">${escapeHtml(p.duration || '')}</span></div>
                    ${(p.technologies || []).length ? `<div class="paper-sub">Technologies: ${p.technologies.map(escapeHtml).join(', ')}</div>` : ''}
                    ${p.description ? `<div>${escapeHtml(p.description)}</div>` : ''}
                </div>
            `).join('')
            : '';

        const eduHtml = r.education.length
            ? `<div class="paper-sec-title">Education</div>` + r.education.map(e => `
                <div style="margin-bottom:5px;">
                    <div class="paper-row-head"><span>${escapeHtml(e.degree || 'Degree')}${e.specialization ? ` in ${escapeHtml(e.specialization)}` : ''}</span><span class="paper-date">${escapeHtml(e.graduation_year || '')}</span></div>
                    <div class="paper-sub">${[e.institution, e.academic_qualifications].filter(Boolean).map(escapeHtml).join(' | ')}</div>
                </div>
            `).join('')
            : '';

        const certHtml = r.certifications.length
            ? `<div class="paper-sec-title">Certifications</div>` + r.certifications.map(c => `
                <div class="paper-row-head"><span>${escapeHtml(c.name || 'Certification')}${c.issuer ? ` — ${escapeHtml(c.issuer)}` : ''}</span><span class="paper-date">${escapeHtml(c.date || '')}</span></div>
            `).join('')
            : '';

        const achHtml = r.achievements.length
            ? `<div class="paper-sec-title">Achievements</div><ul class="paper-ul">${r.achievements.map(a => `<li>${escapeHtml(a)}</li>`).join('')}</ul>`
            : '';

        const orderedBody = tpl === 'technical'
            ? `${skillsHtml}${workHtml}${internHtml}${projHtml}${eduHtml}${certHtml}${achHtml}`
            : `${workHtml}${internHtml}${projHtml}${skillsHtml}${eduHtml}${certHtml}${achHtml}`;

        livePreviewEl.innerHTML = `
            <div class="paper-header">
                <div class="paper-name">${escapeHtml(r.candidate_name || 'Candidate Name')}</div>
                ${r.target_role ? `<div class="paper-role">${escapeHtml(r.target_role)}</div>` : ''}
                ${contactBits.length ? `<div class="paper-contact">${contactBits.map(escapeHtml).join('  |  ')}</div>` : ''}
            </div>
            ${r.professional_summary ? `<div class="paper-sec-title">Professional Summary</div><div>${escapeHtml(r.professional_summary)}</div>` : ''}
            ${orderedBody}
        `;
    }

    function renderEditor() {
        if (!editorContainer || !editableResume) return;
        const r = editableResume;

        const skillRow = (key, label) => `
            <div class="field-group">
                <label>${label} (comma-separated)</label>
                <input type="text" class="text-input" data-edit-skill="${key}" value="${escapeHtml((r.technical_skills[key] || []).join(', '))}">
            </div>
        `;

        editorContainer.innerHTML = `
            <div class="editor-block">
                <div class="editor-block-head"><h4>Personal &amp; Contact</h4></div>
                <div class="editor-grid-2">
                    <div class="field-group"><label>Full Name</label><input type="text" class="text-input" data-edit-root="candidate_name" value="${escapeHtml(r.candidate_name)}"></div>
                    <div class="field-group"><label>Target Role</label><input type="text" class="text-input" data-edit-root="target_role" value="${escapeHtml(r.target_role)}"></div>
                    <div class="field-group"><label>Email</label><input type="text" class="text-input" data-edit-contact="email" value="${escapeHtml(r.contact.email)}"></div>
                    <div class="field-group"><label>Phone</label><input type="text" class="text-input" data-edit-contact="phone" value="${escapeHtml(r.contact.phone)}"></div>
                    <div class="field-group"><label>Location</label><input type="text" class="text-input" data-edit-contact="location" value="${escapeHtml(r.contact.location)}"></div>
                    <div class="field-group"><label>LinkedIn</label><input type="text" class="text-input" data-edit-contact="linkedin" value="${escapeHtml(r.contact.linkedin)}"></div>
                    <div class="field-group"><label>GitHub</label><input type="text" class="text-input" data-edit-contact="github" value="${escapeHtml(r.contact.github)}"></div>
                    <div class="field-group"><label>Portfolio</label><input type="text" class="text-input" data-edit-contact="portfolio" value="${escapeHtml(r.contact.portfolio)}"></div>
                </div>
            </div>

            <div class="editor-block">
                <div class="editor-block-head"><h4>Professional Summary</h4></div>
                <textarea class="textarea-input" rows="3" data-edit-root="professional_summary" placeholder="Write a concise, factual summary...">${escapeHtml(r.professional_summary)}</textarea>
            </div>

            <div class="editor-block">
                <div class="editor-block-head"><h4>Technical Skills</h4></div>
                <div class="editor-grid-2">
                    ${skillRow('programming_languages', 'Programming Languages')}
                    ${skillRow('frameworks', 'Frameworks')}
                    ${skillRow('databases', 'Databases')}
                    ${skillRow('cloud', 'Cloud & DevOps')}
                    ${skillRow('ai_ml', 'AI / ML')}
                    ${skillRow('tools', 'Tools')}
                </div>
            </div>

            <div class="editor-block">
                <div class="editor-block-head">
                    <h4>Professional Experience</h4>
                    <button type="button" class="text-action-btn primary-text" data-add-item="work_experience">+ Add Role</button>
                </div>
                ${r.work_experience.map((w, i) => `
                    <div class="editor-subcard">
                        <div class="editor-subcard-top"><span>Role #${i + 1}</span><button type="button" class="text-action-btn danger-hover" data-remove-item="work_experience" data-index="${i}">Remove</button></div>
                        <div class="editor-grid-2">
                            <input type="text" class="text-input" placeholder="Job Title" data-edit-list="work_experience" data-index="${i}" data-field="role" value="${escapeHtml(w.role || '')}">
                            <input type="text" class="text-input" placeholder="Company" data-edit-list="work_experience" data-index="${i}" data-field="company" value="${escapeHtml(w.company || '')}">
                        </div>
                        <input type="text" class="text-input" placeholder="Duration (e.g. Jul 2022 - Present)" data-edit-list="work_experience" data-index="${i}" data-field="duration" value="${escapeHtml(w.duration || '')}">
                        <textarea class="textarea-input" rows="3" placeholder="Responsibilities (one bullet per line)" data-edit-list="work_experience" data-index="${i}" data-field="responsibilities">${escapeHtml((w.responsibilities || []).join('\n'))}</textarea>
                    </div>
                `).join('') || `<p class="ai-empty-note">No full-time roles added.</p>`}
            </div>

            <div class="editor-block">
                <div class="editor-block-head">
                    <h4>Internships</h4>
                    <button type="button" class="text-action-btn primary-text" data-add-item="internships">+ Add Internship</button>
                </div>
                ${r.internships.map((w, i) => `
                    <div class="editor-subcard">
                        <div class="editor-subcard-top"><span>Internship #${i + 1}</span><button type="button" class="text-action-btn danger-hover" data-remove-item="internships" data-index="${i}">Remove</button></div>
                        <div class="editor-grid-2">
                            <input type="text" class="text-input" placeholder="Role" data-edit-list="internships" data-index="${i}" data-field="role" value="${escapeHtml(w.role || '')}">
                            <input type="text" class="text-input" placeholder="Company" data-edit-list="internships" data-index="${i}" data-field="company" value="${escapeHtml(w.company || '')}">
                        </div>
                        <input type="text" class="text-input" placeholder="Duration" data-edit-list="internships" data-index="${i}" data-field="duration" value="${escapeHtml(w.duration || '')}">
                        <textarea class="textarea-input" rows="2" placeholder="Responsibilities (one bullet per line)" data-edit-list="internships" data-index="${i}" data-field="responsibilities">${escapeHtml((w.responsibilities || []).join('\n'))}</textarea>
                    </div>
                `).join('') || `<p class="ai-empty-note">No internships added.</p>`}
            </div>

            <div class="editor-block">
                <div class="editor-block-head">
                    <h4>Projects</h4>
                    <button type="button" class="text-action-btn primary-text" data-add-item="projects">+ Add Project</button>
                </div>
                ${r.projects.map((p, i) => `
                    <div class="editor-subcard">
                        <div class="editor-subcard-top"><span>Project #${i + 1}</span><button type="button" class="text-action-btn danger-hover" data-remove-item="projects" data-index="${i}">Remove</button></div>
                        <div class="editor-grid-2">
                            <input type="text" class="text-input" placeholder="Project Name" data-edit-list="projects" data-index="${i}" data-field="name" value="${escapeHtml(p.name || '')}">
                            <input type="text" class="text-input" placeholder="Duration" data-edit-list="projects" data-index="${i}" data-field="duration" value="${escapeHtml(p.duration || '')}">
                        </div>
                        <input type="text" class="text-input" placeholder="Technologies (comma-separated)" data-edit-list="projects" data-index="${i}" data-field="technologies" value="${escapeHtml((p.technologies || []).join(', '))}">
                        <textarea class="textarea-input" rows="2" placeholder="Project Description" data-edit-list="projects" data-index="${i}" data-field="description">${escapeHtml(p.description || '')}</textarea>
                    </div>
                `).join('') || `<p class="ai-empty-note">No projects added.</p>`}
            </div>

            <div class="editor-block">
                <div class="editor-block-head">
                    <h4>Education</h4>
                    <button type="button" class="text-action-btn primary-text" data-add-item="education">+ Add Education</button>
                </div>
                ${r.education.map((e, i) => `
                    <div class="editor-subcard">
                        <div class="editor-subcard-top"><span>Education #${i + 1}</span><button type="button" class="text-action-btn danger-hover" data-remove-item="education" data-index="${i}">Remove</button></div>
                        <div class="editor-grid-2">
                            <input type="text" class="text-input" placeholder="Degree" data-edit-list="education" data-index="${i}" data-field="degree" value="${escapeHtml(e.degree || '')}">
                            <input type="text" class="text-input" placeholder="Specialization" data-edit-list="education" data-index="${i}" data-field="specialization" value="${escapeHtml(e.specialization || '')}">
                            <input type="text" class="text-input" placeholder="Institution" data-edit-list="education" data-index="${i}" data-field="institution" value="${escapeHtml(e.institution || '')}">
                            <input type="text" class="text-input" placeholder="Graduation Year" data-edit-list="education" data-index="${i}" data-field="graduation_year" value="${escapeHtml(e.graduation_year || '')}">
                        </div>
                    </div>
                `).join('') || `<p class="ai-empty-note">No education entries added.</p>`}
            </div>

            <div class="editor-block">
                <div class="editor-block-head">
                    <h4>Certifications</h4>
                    <button type="button" class="text-action-btn primary-text" data-add-item="certifications">+ Add Certification</button>
                </div>
                ${r.certifications.map((c, i) => `
                    <div class="editor-subcard">
                        <div class="editor-subcard-top"><span>Certification #${i + 1}</span><button type="button" class="text-action-btn danger-hover" data-remove-item="certifications" data-index="${i}">Remove</button></div>
                        <div class="editor-grid-2">
                            <input type="text" class="text-input" placeholder="Certification Name" data-edit-list="certifications" data-index="${i}" data-field="name" value="${escapeHtml(c.name || '')}">
                            <input type="text" class="text-input" placeholder="Issuer" data-edit-list="certifications" data-index="${i}" data-field="issuer" value="${escapeHtml(c.issuer || '')}">
                        </div>
                        <input type="text" class="text-input" placeholder="Date" data-edit-list="certifications" data-index="${i}" data-field="date" value="${escapeHtml(c.date || '')}">
                    </div>
                `).join('') || `<p class="ai-empty-note">No certifications added.</p>`}
            </div>

            <div class="editor-block">
                <div class="editor-block-head"><h4>Achievements (one per line)</h4></div>
                <textarea class="textarea-input" rows="3" data-edit-lines="achievements" placeholder="List achievements, one per line...">${escapeHtml((r.achievements || []).join('\n'))}</textarea>
            </div>
        `;
    }

    function openBuilderSection(shouldScroll = true) {
        if (!editableResume && originalCandidate) {
            editableResume = initEditableResumeFromCandidate(originalCandidate, jdTitleInput?.value || currentJobAnalysis?.job_title || '');
        }
        if (!editableResume) return;
        builderSection?.classList.remove('hidden');
        renderEditor();
        renderLivePreview();
        if (shouldScroll) builderSection?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    // Live Editor Input Delegation
    editorContainer?.addEventListener('input', e => {
        if (!editableResume) return;
        const t = e.target;
        if (t.dataset.editRoot) {
            editableResume[t.dataset.editRoot] = t.value;
        } else if (t.dataset.editContact) {
            editableResume.contact[t.dataset.editContact] = t.value;
        } else if (t.dataset.editSkill) {
            editableResume.technical_skills[t.dataset.editSkill] = parseCsvList(t.value);
        } else if (t.dataset.editLines) {
            editableResume[t.dataset.editLines] = t.value.split('\n').map(s => s.trim()).filter(Boolean);
        } else if (t.dataset.editList) {
            const listKey = t.dataset.editList;
            const idx = Number(t.dataset.index);
            const field = t.dataset.field;
            const item = editableResume[listKey]?.[idx];
            if (item) {
                if (field === 'responsibilities') {
                    item[field] = t.value.split('\n').map(s => s.trim()).filter(Boolean);
                } else if (field === 'technologies') {
                    item[field] = parseCsvList(t.value);
                } else {
                    item[field] = t.value;
                }
            }
        }
        renderLivePreview();
    });

    editorContainer?.addEventListener('click', e => {
        if (!editableResume) return;
        const addBtn = e.target.closest('[data-add-item]');
        if (addBtn) {
            const key = addBtn.dataset.addItem;
            const defaults = {
                work_experience: { role: '', company: '', duration: '', responsibilities: [] },
                internships: { role: '', company: '', duration: '', responsibilities: [] },
                projects: { name: '', duration: '', technologies: [], description: '' },
                education: { degree: '', specialization: '', institution: '', graduation_year: '' },
                certifications: { name: '', issuer: '', date: '' }
            };
            editableResume[key].push(defaults[key]);
            renderEditor();
            renderLivePreview();
            return;
        }
        const remBtn = e.target.closest('[data-remove-item]');
        if (remBtn) {
            const key = remBtn.dataset.removeItem;
            const idx = Number(remBtn.dataset.index);
            editableResume[key].splice(idx, 1);
            renderEditor();
            renderLivePreview();
        }
    });

    // Template Switcher
    document.querySelectorAll('.template-pill[data-template]').forEach(btn => {
        btn.addEventListener('click', () => {
            if (!editableResume) return;
            editableResume.template = btn.dataset.template;
            document.querySelectorAll('.template-pill[data-template]').forEach(b =>
                b.classList.toggle('active', b === btn)
            );
            renderLivePreview();
        });
    });

    builderRestoreBtn?.addEventListener('click', () => {
        if (!originalCandidate) return;
        editableResume = initEditableResumeFromCandidate(originalCandidate, jdTitleInput?.value || currentJobAnalysis?.job_title || '');
        suggestionDecisions = {};
        if (currentOptimization) renderOptimizationResults(currentOptimization);
        renderEditor();
        renderLivePreview();
        showToast('Restored original extracted resume', 'info', 2000);
    });

    openEditorBtn?.addEventListener('click', () => openBuilderSection(true));
    gotoBuilderBtn?.addEventListener('click', () => openBuilderSection(true));

    // ── Phase 2D: Generate / Preview / Download PDF via ReportLab ──
    async function requestGeneratedPdf(mode) {
        if (!editableResume || isGeneratingPdf) return;
        isGeneratingPdf = true;
        pdfErrorAlert?.classList.add('hidden');
        if (pdfDownloadBtn) pdfDownloadBtn.disabled = true;
        if (pdfPreviewBtn)  pdfPreviewBtn.disabled  = true;
        pdfDownloadBtn?.querySelector('.pdf-btn-label')?.classList.toggle('hidden', mode === 'download');
        pdfDownloadBtn?.querySelector('.pdf-btn-loader')?.classList.toggle('hidden', mode !== 'download');

        try {
            const res = await fetch('/api/resume/generate-pdf', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    resume: editableResume,
                    template: editableResume.template || 'modern',
                    mode
                })
            });

            if (!res.ok) {
                let errMsg = 'Unable to generate PDF resume.';
                try {
                    const errJson = await res.json();
                    if (errJson?.error) errMsg = errJson.error;
                } catch {}
                if (pdfErrorText) pdfErrorText.textContent = errMsg;
                pdfErrorAlert?.classList.remove('hidden');
                showToast(errMsg, 'error', 4000);
                return;
            }

            const blob = await res.blob();
            revokePdfUrl();
            currentPdfBlobUrl = URL.createObjectURL(blob);

            if (mode === 'preview') {
                if (pdfIframe) pdfIframe.src = currentPdfBlobUrl;
                pdfDrawer?.classList.remove('hidden');
                pdfDrawer?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                showToast('PDF preview generated', 'success', 2200);
            } else {
                const a = document.createElement('a');
                const safeName = (editableResume.candidate_name || 'optimized_resume').replace(/[^a-z0-9_-]+/gi, '_');
                a.href = currentPdfBlobUrl;
                a.download = `${safeName}_${editableResume.template || 'modern'}_resume.pdf`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                showToast('PDF resume downloaded', 'success', 2400);
            }
        } catch {
            const msg = 'Could not reach the PDF generation endpoint.';
            if (pdfErrorText) pdfErrorText.textContent = msg;
            pdfErrorAlert?.classList.remove('hidden');
            showToast(msg, 'error', 4000);
        } finally {
            isGeneratingPdf = false;
            if (pdfDownloadBtn) pdfDownloadBtn.disabled = false;
            if (pdfPreviewBtn)  pdfPreviewBtn.disabled  = false;
            pdfDownloadBtn?.querySelector('.pdf-btn-label')?.classList.remove('hidden');
            pdfDownloadBtn?.querySelector('.pdf-btn-loader')?.classList.add('hidden');
        }
    }

    pdfPreviewBtn?.addEventListener('click', () => requestGeneratedPdf('preview'));
    pdfRegenBtn?.addEventListener('click', () => requestGeneratedPdf('preview'));
    pdfDownloadBtn?.addEventListener('click', () => requestGeneratedPdf('download'));
    pdfBackEditBtn?.addEventListener('click', () => {
        pdfDrawer?.classList.add('hidden');
        editorContainer?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });

    // ── Phase 2B: Improve Resume with AI -> POST /api/resume/improve ──
    genImpBtn?.addEventListener('click', async () => {
        if (isImproving || !originalCandidate || !currentJobAnalysis) return;
        isImproving = true;
        genImpBtn.disabled = true;
        genImpBtn.querySelector('.imp-btn-label')?.classList.add('hidden');
        genImpBtn.querySelector('.imp-btn-loader')?.classList.remove('hidden');
        impErrorAlert?.classList.add('hidden');

        impSection?.classList.remove('hidden');
        impLoading?.classList.remove('hidden');
        impOutput?.classList.add('hidden');
        impSection?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });

        try {
            const res = await fetch('/api/resume/improve', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    candidate: originalCandidate,
                    job_analysis: currentJobAnalysis,
                    match_analysis: currentMatchAnalysis || {},
                    resume_text: lastExtractedText,
                    resume_id: lastResumeId
                })
            });

            let data = null;
            try { data = await res.json(); } catch { data = { success: false, error: 'Unexpected AI response.' }; }

            if (!res.ok || !data.success || !data.optimization) {
                const msg = data?.error || 'Unable to generate resume improvements.';
                if (impErrorText) impErrorText.textContent = msg;
                impErrorAlert?.classList.remove('hidden');
                impSection?.classList.add('hidden');
                showToast(msg, 'error', 4200);
                return;
            }

            currentOptimization = data.optimization;
            suggestionDecisions = {};
            renderOptimizationResults(currentOptimization);
            impLoading?.classList.add('hidden');
            impOutput?.classList.remove('hidden');
            showToast('AI improvement suggestions ready for review', 'success');
        } catch {
            const msg = 'Could not reach the resume improvement endpoint.';
            if (impErrorText) impErrorText.textContent = msg;
            impErrorAlert?.classList.remove('hidden');
            impSection?.classList.add('hidden');
            showToast(msg, 'error', 4200);
        } finally {
            isImproving = false;
            genImpBtn.disabled = false;
            genImpBtn.querySelector('.imp-btn-label')?.classList.remove('hidden');
            genImpBtn.querySelector('.imp-btn-loader')?.classList.add('hidden');
        }
    });

    // Analyze Resume with AI (+ optional JD Matching) -> POST /api/resume/analyze
    analyzeBtn?.addEventListener('click', async () => {
        if (isAnalyzing || (!lastResumeId && !lastExtractedText)) return;

        isAnalyzing = true;
        analyzeBtn.disabled = true;
        analyzeLabel?.classList.add('hidden');
        analyzeIcon?.classList.add('hidden');
        analyzeLoader?.classList.remove('hidden');
        aiErrorAlert?.classList.add('hidden');
        matchPanel?.classList.add('hidden');
        impSection?.classList.add('hidden');

        aiSection?.classList.remove('hidden');
        aiLoading?.classList.remove('hidden');
        aiOutput?.classList.add('hidden');
        aiSection?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });

        try {
            const jobTitle = (jdTitleInput?.value || '').trim();
            const jobDesc  = (jdDescInput?.value || '').trim();
            const payload = {
                ...(lastResumeId ? { resume_id: lastResumeId } : {}),
                resume_text: lastExtractedText,
                ...(jobTitle ? { job_title: jobTitle } : {}),
                ...(jobDesc ? { job_description: jobDesc } : {})
            };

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

            originalCandidate = deepClone(data.candidate);
            currentJobAnalysis = data.job_analysis || null;
            currentMatchAnalysis = data.match_analysis || null;
            editableResume = initEditableResumeFromCandidate(
                originalCandidate,
                jobTitle || currentJobAnalysis?.job_title || ''
            );

            renderCandidateProfile(data.candidate);
            aiLoading?.classList.add('hidden');
            aiOutput?.classList.remove('hidden');

            if (currentMatchAnalysis) {
                renderMatchAnalysis(currentMatchAnalysis, currentJobAnalysis);
                matchPanel?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                showToast('Resume & Job Match analysis complete', 'success');
            } else {
                openBuilderSection(false);
                showToast('AI candidate profile extracted', 'success');
            }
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
   9. FEATURE 2 — DEDICATED JOB DESCRIPTION MATCHING
══════════════════════════════════════════════════ */
(function initJobMatchingView() {
    const uploadedResumes = [];

    const fileInput       = document.getElementById('jm-file-input');
    const uploadBtn       = document.getElementById('jm-upload-btn');
    const uploadAnother   = document.getElementById('jm-upload-another-btn');
    const selectWrap      = document.getElementById('jm-select-wrap');
    const resumeSelect    = document.getElementById('jm-resume-select');
    const selectedCard    = document.getElementById('jm-selected-card');
    const selectedName    = document.getElementById('jm-selected-filename');
    const selectedMeta    = document.getElementById('jm-selected-meta');
    const noResumeBox     = document.getElementById('jm-no-resume-box');
    const uploadErr       = document.getElementById('jm-upload-error');
    const uploadErrText   = document.getElementById('jm-upload-error-text');

    const jdTitleInput    = document.getElementById('jm-job-title');
    const jdDescInput     = document.getElementById('jm-job-desc');
    const errAlert        = document.getElementById('jm-error-alert');
    const errText         = document.getElementById('jm-error-text');
    const clearBtn        = document.getElementById('jm-clear-btn');
    const analyzeBtn      = document.getElementById('jm-analyze-btn');

    const loadingState    = document.getElementById('jm-loading-state');
    const emptyState      = document.getElementById('jm-empty-state');
    const resultsSection  = document.getElementById('jm-results-section');
    const improveTopBtn   = document.getElementById('jm-improve-resume-top-btn');
    const improveBtn      = document.getElementById('jm-improve-resume-btn');
    const analyzeAgainBtn = document.getElementById('jm-analyze-again-btn');
    const viewResumeBtn   = document.getElementById('jm-view-resume-btn');
    const viewResumeBot   = document.getElementById('jm-view-resume-bottom-btn');

    if (!analyzeBtn || !jdDescInput) return;

    let activeResume = null;
    let isMatching = false;

    function syncResumeSelector() {
        if (!uploadedResumes.length) {
            selectWrap?.classList.add('hidden');
            selectedCard?.classList.add('hidden');
            noResumeBox?.classList.remove('hidden');
            activeResume = null;
            return;
        }

        noResumeBox?.classList.add('hidden');
        selectedCard?.classList.remove('hidden');

        if (uploadedResumes.length > 1 && selectWrap && resumeSelect) {
            selectWrap.classList.remove('hidden');
            resumeSelect.innerHTML = uploadedResumes.map((r, idx) =>
                `<option value="${idx}" ${r === activeResume ? 'selected' : ''}>${escapeHtml(r.filename)} (${r.page_count}p)</option>`
            ).join('');
        } else {
            selectWrap?.classList.add('hidden');
        }

        if (activeResume) {
            if (selectedName) selectedName.textContent = activeResume.filename;
            if (selectedMeta) selectedMeta.textContent = `${activeResume.page_count} page(s) · ${Number(activeResume.character_count || 0).toLocaleString()} chars`;
        }
    }

    function clearPreviousMatchResults() {
        resultsSection?.classList.add('hidden');
        improveTopBtn?.classList.add('hidden');
        errAlert?.classList.add('hidden');
        emptyState?.classList.remove('hidden');
    }

    function registerResume(rec) {
        if (!rec || (!rec.resume_id && !rec.extracted_text)) return;
        const existingIdx = uploadedResumes.findIndex(r => r.resume_id && r.resume_id === rec.resume_id);
        if (existingIdx >= 0) {
            uploadedResumes[existingIdx] = rec;
            activeResume = rec;
        } else {
            uploadedResumes.unshift(rec);
            activeResume = rec;
        }
        syncResumeSelector();
        clearPreviousMatchResults();
    }

    // Expose shared session registry so uploads in Resume Intelligence auto-appear here
    window.HireAIResumes = {
        register: registerResume,
        getActive: () => activeResume,
        getAll: () => uploadedResumes.slice()
    };

    resumeSelect?.addEventListener('change', () => {
        const idx = Number(resumeSelect.value);
        if (uploadedResumes[idx]) {
            activeResume = uploadedResumes[idx];
            syncResumeSelector();
            clearPreviousMatchResults();
        }
    });

    const openPicker = () => fileInput?.click();
    uploadBtn?.addEventListener('click', openPicker);
    uploadAnother?.addEventListener('click', openPicker);

    fileInput?.addEventListener('change', async () => {
        const file = fileInput.files && fileInput.files[0];
        if (!file) return;
        uploadErr?.classList.add('hidden');

        if (!file.name.toLowerCase().endsWith('.pdf')) {
            if (uploadErrText) uploadErrText.textContent = 'Only PDF (.pdf) resumes are supported.';
            uploadErr?.classList.remove('hidden');
            fileInput.value = '';
            return;
        }
        if (file.size > 5 * 1024 * 1024) {
            if (uploadErrText) uploadErrText.textContent = 'File exceeds the 5 MB maximum limit.';
            uploadErr?.classList.remove('hidden');
            fileInput.value = '';
            return;
        }

        const fd = new FormData();
        fd.append('resume', file);
        showToast('Uploading & extracting PDF resume…', 'info', 2200);

        try {
            const res = await fetch('/api/resume/upload', { method: 'POST', body: fd });
            const data = await res.json();
            if (!res.ok || !data.success) {
                if (uploadErrText) uploadErrText.textContent = data?.error || 'Failed to extract PDF resume.';
                uploadErr?.classList.remove('hidden');
                return;
            }
            registerResume({
                resume_id: data.resume_id,
                filename: data.filename || file.name,
                page_count: data.page_count ?? 0,
                character_count: data.character_count ?? 0,
                extracted_text: data.extracted_text || ''
            });
            showToast(`Loaded ${data.filename || file.name}`, 'success');
        } catch {
            if (uploadErrText) uploadErrText.textContent = 'Could not reach upload endpoint.';
            uploadErr?.classList.remove('hidden');
        } finally {
            fileInput.value = '';
        }
    });

    function renderSkillCards(containerId, items, mode) {
        const el = document.getElementById(containerId);
        if (!el) return;
        if (!items || !items.length) {
            el.innerHTML = `<p class="ai-empty-note">None in this category.</p>`;
            return;
        }
        el.innerHTML = `<div class="gap-item-list">${items.map(item => {
            const impCls = item.importance === 'required' ? 'jm-imp-required' : 'jm-imp-preferred';
            const statusBadge = mode === 'exact'
                ? `<span class="gap-status-badge" style="background:var(--hired-bg);color:var(--hired-text);">Exact Match</span>`
                : mode === 'partial'
                    ? `<span class="gap-status-badge ${item.status === 'related' ? 'gap-unverif' : 'gap-partial'}">${item.status === 'related' ? 'Related Skill' : 'Listed Only'}</span>`
                    : `<span class="gap-status-badge gap-absent">Not Demonstrated</span>`;
            const evHtml = Array.isArray(item.evidence) && item.evidence.length
                ? `<span class="jm-skill-evidence">Evidence: ${item.evidence.map(escapeHtml).join(' · ')}</span>`
                : '';
            return `
                <div class="gap-item">
                    <div class="gap-item-head">
                        <span class="gap-skill-name">${escapeHtml(item.requirement)}</span>
                        <div style="display:flex;gap:6px;align-items:center;">
                            <span class="jm-imp-badge ${impCls}">${escapeHtml(item.importance)}</span>
                            ${statusBadge}
                        </div>
                    </div>
                    <span class="gap-explanation">${escapeHtml(item.explanation)}</span>
                    ${evHtml}
                </div>
            `;
        }).join('')}</div>`;
    }

    function renderBulletList(containerId, items, emptyMsg) {
        const el = document.getElementById(containerId);
        if (!el) return;
        el.innerHTML = Array.isArray(items) && items.length
            ? `<ul class="ai-bullet-list">${items.map(i => `<li>${escapeHtml(i)}</li>`).join('')}</ul>`
            : `<p class="ai-empty-note">${escapeHtml(emptyMsg)}</p>`;
    }

    function renderJobMatchResults(data) {
        const heading = document.getElementById('jm-role-heading');
        if (heading) {
            heading.textContent = data.company_name
                ? `${data.job_title} · ${data.company_name}`
                : (data.job_title || 'Target Role');
        }

        const scoreEl = document.getElementById('jm-score-value');
        if (scoreEl) scoreEl.textContent = `${data.match_score ?? 0}%`;

        const discEl = document.getElementById('jm-disclaimer');
        if (discEl) discEl.textContent = data.scoring_breakdown?.disclaimer || '';

        const barsEl = document.getElementById('jm-breakdown-bars');
        if (barsEl && data.scoring_breakdown?.components) {
            const c = data.scoring_breakdown.components;
            const rows = [
                {
                    label: `Required Skills (${c.required_skills.effective_weight_pct}% weight)`,
                    pct: c.required_skills.component_score_pct,
                    note: `${c.required_skills.exact_count} exact, ${c.required_skills.partial_or_related_count} partial/related of ${c.required_skills.total_count}.`
                }
            ];
            if (c.preferred_skills.total_count > 0) {
                rows.push({
                    label: `Preferred Skills (${c.preferred_skills.effective_weight_pct}% weight)`,
                    pct: c.preferred_skills.component_score_pct ?? 0,
                    note: `${c.preferred_skills.exact_count} exact, ${c.preferred_skills.partial_or_related_count} partial/related of ${c.preferred_skills.total_count}.`
                });
            }
            rows.push({
                label: `Experience & Projects (${c.experience_projects.effective_weight_pct}% weight)`,
                pct: c.experience_projects.component_score_pct,
                note: data.scoring_breakdown.weight_redistributed
                    ? 'No preferred skills in JD; weights redistributed automatically.'
                    : 'Weighted evidence across work, internships, and projects.'
            });

            barsEl.innerHTML = rows.map(r => `
                <div class="criteria-row">
                    <div class="criteria-row-head"><span>${escapeHtml(r.label)}</span><span>${r.pct}%</span></div>
                    <div class="criteria-track"><div class="criteria-fill" style="width:${Math.min(100, Math.max(0, r.pct))}%"></div></div>
                    <span class="criteria-note">${escapeHtml(r.note)}</span>
                </div>
            `).join('');
        }

        const matched = data.matched_skills || [];
        const partial = data.partially_matched_skills || [];
        const missing = data.not_demonstrated_skills || [];

        const setCount = (id, n) => { const e = document.getElementById(id); if (e) e.textContent = String(n); };
        setCount('jm-matched-count', matched.length);
        setCount('jm-partial-count', partial.length);
        setCount('jm-missing-count', missing.length);

        renderSkillCards('jm-matched-list', matched, 'exact');
        renderSkillCards('jm-partial-list', partial, 'partial');
        renderSkillCards('jm-missing-list', missing, 'missing');

        // Experience analysis
        const expEl = document.getElementById('jm-exp-analysis');
        if (expEl && data.experience_analysis) {
            const ea = data.experience_analysis;
            const unv = Array.isArray(ea.unverified_items) && ea.unverified_items.length
                ? `<div class="ai-skill-group-title" style="margin-top:10px;">Unverified / Unknown Details</div><ul class="ai-bullet-list">${ea.unverified_items.map(u => `<li>${escapeHtml(u)}</li>`).join('')}</ul>`
                : '';
            expEl.innerHTML = `
                <p class="ai-entry-desc">${escapeHtml(ea.summary || '')}</p>
                <div class="ai-kv-list" style="margin-top:10px;">
                    <div class="ai-kv-row"><span class="ai-kv-label">Full-Time Roles</span><span class="ai-kv-val">${ea.full_time_roles_count} (${ea.relevant_full_time_roles} relevant)</span></div>
                    <div class="ai-kv-row"><span class="ai-kv-label">Internships</span><span class="ai-kv-val">${ea.internships_count} (${ea.relevant_internships} relevant)</span></div>
                    <div class="ai-kv-row"><span class="ai-kv-label">Education Alignment</span><span class="ai-kv-val">${escapeHtml(String(ea.education_status || 'unknown').replace(/_/g, ' '))}</span></div>
                </div>
                ${unv}
            `;
        }

        // Project analysis
        const projEl = document.getElementById('jm-proj-analysis');
        if (projEl && data.project_analysis) {
            const pa = data.project_analysis;
            const rel = pa.relevant_projects || [];
            projEl.innerHTML = rel.length
                ? `<div class="ai-entry-list">${rel.map(p => `
                    <div class="ai-entry-item">
                        <div class="ai-entry-top">
                            <span class="ai-entry-title">${escapeHtml(p.name)}</span>
                            <span class="soft-tag ${p.has_sufficient_detail ? 'tag-mint' : 'tag-pink'}">${p.has_sufficient_detail ? 'Clear Detail' : 'Brief Description'}</span>
                        </div>
                        <div class="ai-chip-wrap" style="margin-top:6px;">${(p.matched_technologies || []).map(t => `<span class="ai-chip ai-chip-blue">${escapeHtml(t)}</span>`).join('')}</div>
                    </div>
                `).join('')}</div>`
                : `<p class="ai-empty-note">No candidate projects matched the target job technologies.</p>`;
        }

        // AI Explanations
        const aiBadge = document.getElementById('jm-ai-status-badge');
        if (aiBadge) {
            aiBadge.textContent = data.ai_explanation_available
                ? 'AI Explanations Active'
                : 'Python-Only Mode (AI Unavailable)';
        }

        renderBulletList('jm-strengths-list', data.strengths, 'No strengths identified.');
        renderBulletList('jm-gaps-list', [...(data.main_skill_gaps || []), ...(data.weak_sections || [])], 'No major gaps flagged.');
        renderBulletList('jm-recommendations-list', data.recommendations, 'No recommendations generated.');
        renderBulletList('jm-questions-list', data.confirmation_questions, 'No confirmation questions needed.');

        emptyState?.classList.add('hidden');
        resultsSection?.classList.remove('hidden');
        improveTopBtn?.classList.remove('hidden');
    }

    analyzeBtn.addEventListener('click', async () => {
        if (isMatching) return;
        errAlert?.classList.add('hidden');

        if (!activeResume) {
            if (errText) errText.textContent = 'Please upload or select a candidate PDF resume first.';
            errAlert?.classList.remove('hidden');
            return;
        }
        const jdText = (jdDescInput.value || '').trim();
        if (!jdText) {
            if (errText) errText.textContent = 'Please paste a target job description before analyzing.';
            errAlert?.classList.remove('hidden');
            return;
        }

        isMatching = true;
        analyzeBtn.disabled = true;
        analyzeBtn.querySelector('.jm-btn-label')?.classList.add('hidden');
        analyzeBtn.querySelector('.jm-btn-loader')?.classList.remove('hidden');
        emptyState?.classList.add('hidden');
        resultsSection?.classList.add('hidden');
        improveTopBtn?.classList.add('hidden');
        loadingState?.classList.remove('hidden');

        try {
            const res = await fetch('/api/resume/match', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    resume_id: activeResume.resume_id,
                    resume_text: activeResume.extracted_text,
                    job_title: (jdTitleInput?.value || '').trim(),
                    job_description: jdText
                })
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                const msg = data?.error || 'Unable to analyze job match.';
                if (errText) errText.textContent = msg;
                errAlert?.classList.remove('hidden');
                emptyState?.classList.remove('hidden');
                showToast(msg, 'error', 4200);
                return;
            }
            renderJobMatchResults(data);
            showToast(`Job match complete: ${data.match_score}% alignment`, 'success');
        } catch {
            const msg = 'Could not reach the /api/resume/match endpoint.';
            if (errText) errText.textContent = msg;
            errAlert?.classList.remove('hidden');
            emptyState?.classList.remove('hidden');
            showToast(msg, 'error', 4200);
        } finally {
            isMatching = false;
            analyzeBtn.disabled = false;
            analyzeBtn.querySelector('.jm-btn-label')?.classList.remove('hidden');
            analyzeBtn.querySelector('.jm-btn-loader')?.classList.add('hidden');
            loadingState?.classList.add('hidden');
        }
    });

    clearBtn?.addEventListener('click', () => {
        if (jdTitleInput) jdTitleInput.value = '';
        if (jdDescInput) jdDescInput.value = '';
        errAlert?.classList.add('hidden');
        resultsSection?.classList.add('hidden');
        improveTopBtn?.classList.add('hidden');
        emptyState?.classList.remove('hidden');
    });

    analyzeAgainBtn?.addEventListener('click', () => {
        jdDescInput?.focus();
        jdDescInput?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });

    const goToResumeIntelligence = () => {
        const riTitle = document.getElementById('jd-job-title');
        const riDesc  = document.getElementById('jd-description');
        if (riTitle && jdTitleInput?.value) riTitle.value = jdTitleInput.value;
        if (riDesc && jdDescInput?.value)   riDesc.value  = jdDescInput.value;
        navigateTo('resume');
    };

    improveBtn?.addEventListener('click', goToResumeIntelligence);
    improveTopBtn?.addEventListener('click', goToResumeIntelligence);
    viewResumeBtn?.addEventListener('click', () => navigateTo('resume'));
    viewResumeBot?.addEventListener('click', () => navigateTo('resume'));
})();

/* ══════════════════════════════════════════════════
   10. AI INTERVIEW ASSISTANT & MNC MOCK INTERVIEW
══════════════════════════════════════════════════ */
(function initInterviewAssistant() {
    const IV_HISTORY_KEY = 'hireai_interview_history_v1';

    const roleSelect        = document.getElementById('iv-role');
    const customRoleWrap    = document.getElementById('iv-custom-role-wrap');
    const customRoleInput   = document.getElementById('iv-custom-role');
    const companySelect     = document.getElementById('iv-company-style');
    const customCompWrap    = document.getElementById('iv-custom-company-wrap');
    const customCompInput   = document.getElementById('iv-custom-company');
    const senioritySelect   = document.getElementById('iv-seniority');
    const customExpWrap     = document.getElementById('iv-custom-exp-wrap');
    const customExpInput    = document.getElementById('iv-custom-exp');
    const diffSelect        = document.getElementById('iv-difficulty');
    const typeSelect        = document.getElementById('iv-type');
    const durSelect         = document.getElementById('iv-duration');
    const jdInput           = document.getElementById('iv-jd-input');
    const projInput         = document.getElementById('iv-project-input');
    const coachingToggle    = document.getElementById('iv-coaching-toggle');
    const resumeLinkStatus  = document.getElementById('iv-resume-link-status');

    const genPrepBtn        = document.getElementById('iv-gen-prep-btn');
    const startMockBtn      = document.getElementById('iv-start-mock-btn');
    const configErr         = document.getElementById('iv-config-error');
    const configErrText     = document.getElementById('iv-config-error-text');

    const prepEmpty         = document.getElementById('iv-prep-empty');
    const prepLoading       = document.getElementById('iv-prep-loading');
    const prepOutput        = document.getElementById('iv-prep-output');
    const prepFallbackNote  = document.getElementById('iv-prep-fallback-note');
    const prepTipsPanel     = document.getElementById('iv-prep-tips-panel');
    const prepTipsList      = document.getElementById('iv-prep-tips-list');
    const prepDisclaimer    = document.getElementById('iv-prep-disclaimer');
    const prepTopicFilter   = document.getElementById('iv-prep-topic-filter');
    const prepDiffFilter    = document.getElementById('iv-prep-diff-filter');
    const prepRegenBtn      = document.getElementById('iv-prep-regen-btn');

    const roomIdle          = document.getElementById('iv-room-idle');
    const roomActive        = document.getElementById('iv-room-active');
    const roomErr           = document.getElementById('iv-room-error');
    const roomErrText       = document.getElementById('iv-room-error-text');
    const webcamVideo       = document.getElementById('iv-webcam-video');
    const camOffOverlay     = document.getElementById('iv-camera-off-overlay');
    const mediaStatusEl     = document.getElementById('iv-media-status');
    const camToggleBtn      = document.getElementById('iv-cam-toggle-btn');
    const micToggleBtn      = document.getElementById('iv-mic-toggle-btn');
    const handsfreeToggle   = document.getElementById('iv-handsfree-toggle');
    const ttsMuteBtn        = document.getElementById('iv-tts-mute-btn');
    const ttsReplayBtn      = document.getElementById('iv-tts-replay-btn');
    const followUpBtn       = document.getElementById('iv-followup-btn');
    const endBtn            = document.getElementById('iv-end-btn');
    const answerInput       = document.getElementById('iv-answer-input');
    const clearAnswerBtn    = document.getElementById('iv-clear-answer-btn');
    const submitAnswerBtn   = document.getElementById('iv-submit-answer-btn');
    const aiAvatar          = document.getElementById('iv-ai-avatar');
    const aiSpeakingPill    = document.getElementById('iv-ai-speaking-pill');
    const timerDisplay      = document.getElementById('iv-timer-display');
    const convoLog          = document.getElementById('iv-convo-log');

    const historyList       = document.getElementById('iv-history-list');
    const refreshHistBtn    = document.getElementById('iv-refresh-history-btn');
    const repEmpty          = document.getElementById('iv-report-empty');
    const repContent        = document.getElementById('iv-report-content');
    const exportPdfBtn      = document.getElementById('iv-export-pdf-btn');
    const printReportBtn    = document.getElementById('iv-print-report-btn');

    if (!roleSelect || !genPrepBtn || !startMockBtn) return;

    let activeSessionId = null;
    let activeSessionToken = null;
    let currentQuestionText = '';
    let currentReport = null;
    let isMutedTTS = false;
    let isSpeakingAI = false;
    let activeAudioEl = null;
    let activeAudioUrl = null;
    let ttsAbortCtrl = null;
    let cameraStream = null;
    let micStream = null;
    let mediaRecorder = null;
    let recordedChunks = [];
    let recognition = null;
    let isListening = false;
    let isRecordingAudio = false;
    let isTranscribing = false;
    let preferServerStt = Boolean(navigator.brave); // Brave blocks Google's cloud webkitSpeechRecognition
    let micPermissionState = 'idle'; // 'idle' | 'listening' | 'transcribing' | 'denied' | 'unsupported'
    let autoSubmitTimer = null;
    let timerInterval = null;
    let elapsedSec = 0;
    let isBusy = false;
    let isSubmittingAnswer = false;
    let lastPrepQuestions = [];
    let seenPrepQuestionTexts = [];

    function setAiState(state, labelOverride) {
        if (!aiSpeakingPill) return;
        aiSpeakingPill.classList.remove('state-ready', 'state-speaking', 'state-listening', 'state-evaluating');
        aiAvatar?.classList.toggle('speaking', state === 'speaking');
        const map = {
            ready: ['state-ready', 'Ready'],
            speaking: ['state-speaking', 'AI Speaking…'],
            listening: ['state-listening', 'Listening to You…'],
            evaluating: ['state-evaluating', 'Evaluating Answer…'],
        };
        const [cls, defaultLabel] = map[state] || map.ready;
        aiSpeakingPill.classList.add(cls);
        aiSpeakingPill.textContent = labelOverride || defaultLabel;
    }

    function clearAutoSubmitTimer() {
        if (autoSubmitTimer) {
            clearTimeout(autoSubmitTimer);
            autoSubmitTimer = null;
        }
    }

    function scheduleAutoSubmitIfEligible() {
        clearAutoSubmitTimer();
        if (!handsfreeToggle?.checked || !activeSessionId || isSubmittingAnswer || isBusy || isSpeakingAI) return;
        const txt = (answerInput?.value || '').trim();
        if (txt.length < 8) return;
        autoSubmitTimer = setTimeout(() => {
            if (!handsfreeToggle?.checked || !activeSessionId || isSubmittingAnswer || isBusy || isSpeakingAI) return;
            if ((answerInput?.value || '').trim().length >= 8) {
                submitAnswerBtn?.click();
            }
        }, 1800);
    }

    // ── Sub-Tab Switching ──
    function switchIvTab(tabName) {
        document.querySelectorAll('[data-iv-tab]').forEach(b =>
            b.classList.toggle('active', b.dataset.ivTab === tabName)
        );
        ['prep', 'room', 'history', 'report'].forEach(t => {
            document.getElementById(`iv-pane-${t}`)?.classList.toggle('hidden', t !== tabName);
        });
        if (tabName === 'history') loadInterviewHistory();
        if (tabName !== 'room') stopAllMedia();
    }

    document.querySelectorAll('[data-iv-tab]').forEach(btn => {
        btn.addEventListener('click', () => switchIvTab(btn.dataset.ivTab));
    });

    roleSelect.addEventListener('change', () => {
        customRoleWrap?.classList.toggle('hidden', roleSelect.value !== 'Custom');
    });
    companySelect?.addEventListener('change', () => {
        customCompWrap?.classList.toggle('hidden', companySelect.value !== 'Custom company');
    });
    senioritySelect?.addEventListener('change', () => {
        customExpWrap?.classList.toggle('hidden', senioritySelect.value !== 'Custom experience level');
    });

    function getActiveResumeId() {
        const rec = window.HireAIResumes?.getActive?.();
        if (resumeLinkStatus) {
            resumeLinkStatus.textContent = rec?.filename
                ? `Linked Resume: ${rec.filename}`
                : 'No resume linked (optional)';
        }
        return rec?.resume_id || null;
    }

    function buildConfig(extra = {}) {
        const rid = getActiveResumeId();
        return {
            role: roleSelect.value,
            custom_role: (customRoleInput?.value || '').trim() || null,
            company_style: companySelect?.value || 'General Top MNC interview',
            custom_company: (customCompInput?.value || '').trim() || null,
            seniority: senioritySelect.value,
            custom_experience: (customExpInput?.value || '').trim() || null,
            difficulty: diffSelect.value,
            interview_type: typeSelect.value,
            duration_minutes: Number(durSelect.value) || 30,
            coaching_mode: Boolean(coachingToggle?.checked),
            job_description: (jdInput?.value || '').trim() || null,
            project_details: (projInput?.value || '').trim() || null,
            resume_id: rid,
            ...extra,
        };
    }

    function showConfigError(msg) {
        if (configErrText) configErrText.textContent = msg;
        configErr?.classList.remove('hidden');
    }

    function showRoomError(msg) {
        if (roomErrText) roomErrText.textContent = msg;
        roomErr?.classList.remove('hidden');
    }

    // ── Local Webcam & Microphone Controls (100% Local) ──
    function updateMediaStatusBadge() {
        const camOn = Boolean(cameraStream && cameraStream.getVideoTracks().some(t => t.readyState === 'live'));
        const activeMic = isListening || isRecordingAudio;
        const micLabel = isTranscribing
            ? 'Transcribing…'
            : activeMic
                ? 'Mic Listening…'
                : micPermissionState === 'denied'
                    ? 'Mic Denied (Type Mode)'
                    : micPermissionState === 'unsupported'
                        ? 'Mic Unsupported (Type Mode)'
                        : 'Mic Ready';
        if (mediaStatusEl) mediaStatusEl.textContent = `${camOn ? 'Camera On (Local)' : 'Camera Off'} · ${micLabel}`;
        if (camToggleBtn) camToggleBtn.textContent = camOn ? 'Turn Camera Off' : 'Enable Camera';
        if (micToggleBtn) {
            micToggleBtn.disabled = isTranscribing;
            micToggleBtn.textContent = isTranscribing
                ? 'Transcribing…'
                : activeMic
                    ? 'Stop Voice Answer'
                    : 'Start Voice Answer';
        }
        camOffOverlay?.classList.toggle('hidden', camOn);
    }

    async function toggleCamera() {
        roomErr?.classList.add('hidden');
        if (cameraStream) {
            cameraStream.getTracks().forEach(t => t.stop());
            cameraStream = null;
            if (webcamVideo) webcamVideo.srcObject = null;
            updateMediaStatusBadge();
            return;
        }
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            showRoomError('Camera access is not supported in this browser. You can continue with voice or typed answers.');
            return;
        }
        try {
            cameraStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
            cameraStream.getVideoTracks().forEach(track => {
                track.onended = () => {
                    cameraStream = null;
                    if (webcamVideo) webcamVideo.srcObject = null;
                    updateMediaStatusBadge();
                };
            });
            if (webcamVideo) webcamVideo.srcObject = cameraStream;
            updateMediaStatusBadge();
        } catch (err) {
            const name = err?.name || '';
            if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
                showRoomError('Camera permission was denied. You can continue the mock interview without video.');
            } else if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
                showRoomError('No camera device was detected. Continuing in audio/text mode.');
            } else {
                showRoomError('Unable to access camera right now. Continuing in audio/text mode.');
            }
            updateMediaStatusBadge();
        }
    }

    // ── Browser Speech-to-Text + Server Whisper MediaRecorder Fallback (Brave/Firefox/Chrome/Edge) ──
    function releaseMicStream() {
        if (micStream) {
            micStream.getTracks().forEach(t => t.stop());
            micStream = null;
        }
    }

    function stopRecognition() {
        clearAutoSubmitTimer();
        if (recognition) {
            try { recognition.stop(); } catch {}
        }
        if (mediaRecorder && isRecordingAudio) {
            try { mediaRecorder.stop(); } catch {}
        }
        isListening = false;
        if (!isRecordingAudio && !isTranscribing && micPermissionState === 'listening') {
            micPermissionState = 'idle';
        }
        if (!isSpeakingAI && !isSubmittingAnswer) setAiState('ready');
        updateMediaStatusBadge();
    }

    async function startServerAudioRecording() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === 'undefined') {
            micPermissionState = 'unsupported';
            updateMediaStatusBadge();
            showRoomError('Microphone recording is not supported in this browser. Please type your answer below.');
            return;
        }
        try {
            stopSpeaking();
            micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
            recordedChunks = [];
            const mime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
                ? 'audio/webm;codecs=opus'
                : MediaRecorder.isTypeSupported('audio/webm')
                    ? 'audio/webm'
                    : '';
            mediaRecorder = mime ? new MediaRecorder(micStream, { mimeType: mime }) : new MediaRecorder(micStream);

            mediaRecorder.ondataavailable = evt => {
                if (evt.data && evt.data.size > 0) recordedChunks.push(evt.data);
            };

            mediaRecorder.onstop = async () => {
                isRecordingAudio = false;
                releaseMicStream();
                const blob = new Blob(recordedChunks, { type: mediaRecorder?.mimeType || 'audio/webm' });
                recordedChunks = [];
                if (blob.size < 400) {
                    micPermissionState = 'idle';
                    setAiState('ready');
                    updateMediaStatusBadge();
                    showRoomError('Recording was too short. Please speak clearly and click Stop Voice Answer when done.');
                    return;
                }

                isTranscribing = true;
                micPermissionState = 'transcribing';
                setAiState('evaluating', 'Transcribing Audio…');
                updateMediaStatusBadge();

                try {
                    const fd = new FormData();
                    fd.append('audio', blob, 'answer.webm');
                    const res = await fetch('/api/interview/transcribe', { method: 'POST', body: fd });
                    const data = await res.json();
                    if (!res.ok || !data.success || !data.transcript) {
                        showRoomError(data?.error || 'Could not transcribe audio. Please type your answer below.');
                    } else if (answerInput) {
                        const existing = (answerInput.value || '').trim();
                        answerInput.value = existing ? `${existing} ${data.transcript}` : data.transcript;
                        showToast('Voice answer transcribed', 'success', 2000);
                        if (handsfreeToggle?.checked && activeSessionId) {
                            scheduleAutoSubmitIfEligible();
                        }
                    }
                } catch {
                    showRoomError('Network error during voice transcription. Please type your answer below.');
                } finally {
                    isTranscribing = false;
                    micPermissionState = 'idle';
                    if (!isSpeakingAI && !isSubmittingAnswer) setAiState('ready');
                    updateMediaStatusBadge();
                }
            };

            isRecordingAudio = true;
            micPermissionState = 'listening';
            mediaRecorder.start();
            setAiState('listening');
            updateMediaStatusBadge();
            showToast('Recording voice… click "Stop Voice Answer" when finished', 'info', 2600);
        } catch (err) {
            releaseMicStream();
            isRecordingAudio = false;
            const name = err?.name || '';
            if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
                micPermissionState = 'denied';
                showRoomError('Microphone permission denied. Please allow microphone access or type your answer below.');
            } else {
                micPermissionState = 'idle';
                showRoomError('Could not access microphone. Please type your answer below.');
            }
            setAiState('ready');
            updateMediaStatusBadge();
        }
    }

    function startVoiceRecognitionIfIdle() {
        if (isTranscribing || isListening || isRecordingAudio || isSpeakingAI || !activeSessionId) return;
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (preferServerStt || !SpeechRec) {
            startServerAudioRecording();
            return;
        }
        try {
            stopSpeaking();
            recognition = new SpeechRec();
            recognition.lang = 'en-US';
            recognition.continuous = true;
            recognition.interimResults = true;

            const baseText = (answerInput?.value || '').trim();
            let finalSegment = '';

            recognition.onstart = () => {
                isListening = true;
                micPermissionState = 'listening';
                setAiState('listening');
                updateMediaStatusBadge();
            };

            recognition.onresult = event => {
                let interim = '';
                let gotFinal = false;
                for (let i = event.resultIndex; i < event.results.length; i++) {
                    const transcript = event.results[i][0].transcript;
                    if (event.results[i].isFinal) {
                        finalSegment += transcript + ' ';
                        gotFinal = true;
                    } else {
                        interim += transcript;
                    }
                }
                const combined = [baseText, finalSegment.trim(), interim.trim()].filter(Boolean).join(' ');
                if (answerInput) answerInput.value = combined;
                if (gotFinal && !interim.trim()) {
                    scheduleAutoSubmitIfEligible();
                } else {
                    clearAutoSubmitTimer();
                }
            };

            recognition.onerror = event => {
                isListening = false;
                clearAutoSubmitTimer();
                if (event.error === 'network' || event.error === 'service-not-allowed') {
                    preferServerStt = true;
                    updateMediaStatusBadge();
                    startServerAudioRecording();
                    return;
                }
                if (event.error === 'not-allowed') {
                    micPermissionState = 'denied';
                    showRoomError('Microphone permission denied. Please type your answer directly below.');
                } else if (event.error === 'no-speech') {
                    micPermissionState = 'idle';
                    showRoomError('No speech detected. Try speaking closer to the mic or type your answer.');
                } else if (event.error !== 'aborted') {
                    micPermissionState = 'idle';
                    showRoomError(`Speech recognition error (${event.error}). You can edit or type your answer below.`);
                }
                setAiState('ready');
                updateMediaStatusBadge();
            };

            recognition.onend = () => {
                isListening = false;
                if (micPermissionState === 'listening') micPermissionState = 'idle';
                if (!isSpeakingAI && !isSubmittingAnswer) setAiState('ready');
                updateMediaStatusBadge();
            };

            recognition.start();
        } catch {
            preferServerStt = true;
            startServerAudioRecording();
        }
    }

    function toggleVoiceRecognition() {
        roomErr?.classList.add('hidden');
        if (isTranscribing) return;
        if (isRecordingAudio) {
            try { mediaRecorder?.stop(); } catch {}
            return;
        }
        if (isListening) {
            stopRecognition();
            return;
        }
        startVoiceRecognitionIfIdle();
    }

    // ── ElevenLabs TTS (Server Proxy) with Browser speechSynthesis Fallback ──
    function stopSpeaking() {
        isSpeakingAI = false;
        if (ttsAbortCtrl) {
            try { ttsAbortCtrl.abort(); } catch {}
            ttsAbortCtrl = null;
        }
        if (activeAudioEl) {
            try {
                activeAudioEl.pause();
                activeAudioEl.src = '';
            } catch {}
            activeAudioEl = null;
        }
        if (activeAudioUrl) {
            try { URL.revokeObjectURL(activeAudioUrl); } catch {}
            activeAudioUrl = null;
        }
        if ('speechSynthesis' in window) {
            try { window.speechSynthesis.cancel(); } catch {}
        }
        if (!isListening && !isRecordingAudio && !isSubmittingAnswer) {
            setAiState('ready');
        }
    }

    function onTtsFinished(autoRestartMic) {
        isSpeakingAI = false;
        if (activeAudioUrl) {
            try { URL.revokeObjectURL(activeAudioUrl); } catch {}
            activeAudioUrl = null;
        }
        activeAudioEl = null;
        if (!isSubmittingAnswer) setAiState('ready');
        if (autoRestartMic && handsfreeToggle?.checked && activeSessionId && !isSubmittingAnswer && !isBusy && micPermissionState !== 'denied' && micPermissionState !== 'unsupported') {
            setTimeout(() => {
                if (handsfreeToggle?.checked && activeSessionId && !isSpeakingAI && !isSubmittingAnswer) {
                    startVoiceRecognitionIfIdle();
                }
            }, 350);
        }
    }

    function speakWithBrowserFallback(text, autoRestartMic) {
        if (!('speechSynthesis' in window)) {
            onTtsFinished(autoRestartMic);
            return;
        }
        try {
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(text);
            utter.rate = 1.0;
            utter.onstart = () => {
                isSpeakingAI = true;
                setAiState('speaking', 'Speaking (Browser Voice)…');
            };
            utter.onend = utter.onerror = () => onTtsFinished(autoRestartMic);
            window.speechSynthesis.speak(utter);
        } catch {
            onTtsFinished(autoRestartMic);
        }
    }

    let lastTtsNoticeCode = null;

    async function speakText(text, autoRestartMic = false) {
        stopSpeaking();
        if (isMutedTTS || !text) {
            if (autoRestartMic) onTtsFinished(true);
            return;
        }
        // Always pause mic while AI speaks so interviewer voice is never self-transcribed
        if (isListening || isRecordingAudio) stopRecognition();

        isSpeakingAI = true;
        setAiState('speaking', 'AI Speaking (ElevenLabs)…');
        const ctrl = new AbortController();
        ttsAbortCtrl = ctrl;

        try {
            const res = await fetch('/api/interview/tts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text }),
                signal: ctrl.signal,
            });
            if (ctrl.signal.aborted) return;

            const contentType = (res.headers.get('content-type') || '').toLowerCase();
            if (res.ok && contentType.includes('audio/')) {
                const blob = await res.blob();
                if (ctrl.signal.aborted) return;
                if (blob.size < 256) {
                    throw new Error('Empty audio payload');
                }
                lastTtsNoticeCode = null;
                const url = URL.createObjectURL(blob);
                activeAudioUrl = url;
                const audio = new Audio(url);
                activeAudioEl = audio;
                audio.preload = 'auto';
                audio.onplay = () => {
                    isSpeakingAI = true;
                    setAiState('speaking', 'AI Speaking (ElevenLabs)…');
                };
                audio.onended = () => onTtsFinished(autoRestartMic);
                audio.onerror = () => {
                    showRoomError('Audio playback failed in browser. Falling back to built-in voice.');
                    speakWithBrowserFallback(text, autoRestartMic);
                };
                try {
                    await audio.play();
                    return;
                } catch (playErr) {
                    if (playErr?.name === 'NotAllowedError') {
                        showRoomError('Browser blocked autoplay audio. Click "Read Aloud" to hear the ElevenLabs voice.');
                        onTtsFinished(autoRestartMic);
                        return;
                    }
                    throw playErr;
                }
            }

            // Surface actionable non-secret ElevenLabs error once per error code before fallback
            try {
                const errData = await res.json();
                const code = errData?.error_code || `http_${res.status}`;
                if (code !== lastTtsNoticeCode && errData?.error) {
                    lastTtsNoticeCode = code;
                    showRoomError(`${errData.error} Using browser voice fallback.`);
                }
            } catch {}
        } catch (err) {
            if (err?.name === 'AbortError') return;
        } finally {
            if (ttsAbortCtrl === ctrl) ttsAbortCtrl = null;
        }

        // Graceful fallback to browser Web Speech TTS
        speakWithBrowserFallback(text, autoRestartMic);
    }

    function stopAllMedia() {
        clearAutoSubmitTimer();
        stopSpeaking();
        stopRecognition();
        releaseMicStream();
        isRecordingAudio = false;
        if (cameraStream) {
            cameraStream.getTracks().forEach(t => t.stop());
            cameraStream = null;
            if (webcamVideo) webcamVideo.srcObject = null;
        }
        updateMediaStatusBadge();
    }

    window.HireAIStopInterviewMedia = stopAllMedia;
    window.addEventListener('beforeunload', stopAllMedia);

    camToggleBtn?.addEventListener('click', toggleCamera);
    micToggleBtn?.addEventListener('click', toggleVoiceRecognition);
    ttsMuteBtn?.addEventListener('click', () => {
        isMutedTTS = !isMutedTTS;
        ttsMuteBtn.textContent = isMutedTTS ? 'Voice: Muted' : 'Voice: On';
        if (isMutedTTS) stopSpeaking();
    });
    ttsReplayBtn?.addEventListener('click', () => speakText(currentQuestionText, false));
    clearAnswerBtn?.addEventListener('click', () => {
        clearAutoSubmitTimer();
        if (answerInput) answerInput.value = '';
    });

    function startTimer() {
        clearInterval(timerInterval);
        elapsedSec = 0;
        if (timerDisplay) timerDisplay.textContent = '00:00';
        timerInterval = setInterval(() => {
            elapsedSec++;
            const m = String(Math.floor(elapsedSec / 60)).padStart(2, '0');
            const s = String(elapsedSec % 60).padStart(2, '0');
            if (timerDisplay) timerDisplay.textContent = `${m}:${s}`;
        }, 1000);
    }

    // ── Render Upgraded Prep Cards (Coding + System Design + STAR + Evaluation Criteria) ──
    function renderPrepCards(containerId, items) {
        const el = document.getElementById(containerId);
        if (!el) return;
        el.innerHTML = (items || []).map((q, idx) => {
            const cd = q.coding_details;
            const codeHtml = cd && (cd.problem_statement || cd.sample_code)
                ? `<div class="iv-detail-box">
                    <div class="ai-skill-group-title">Coding Breakdown</div>
                    ${cd.problem_statement ? `<p class="iv-prep-detail"><strong>Problem:</strong> ${escapeHtml(cd.problem_statement)}</p>` : ''}
                    ${(cd.examples || []).length ? `<p class="iv-prep-detail"><strong>Examples:</strong> ${cd.examples.map(escapeHtml).join(' | ')}</p>` : ''}
                    ${cd.constraints ? `<p class="iv-prep-detail"><strong>Constraints:</strong> ${escapeHtml(cd.constraints)}</p>` : ''}
                    ${cd.approach ? `<p class="iv-prep-detail"><strong>Approach:</strong> ${escapeHtml(cd.approach)}</p>` : ''}
                    ${(cd.edge_cases || []).length ? `<p class="iv-prep-detail"><strong>Edge Cases:</strong> ${cd.edge_cases.map(escapeHtml).join(' · ')}</p>` : ''}
                    ${cd.sample_code ? `<pre class="iv-code-block">${escapeHtml(cd.sample_code)}</pre>` : ''}
                    <p class="iv-prep-detail"><strong>Complexity:</strong> Time ${escapeHtml(cd.time_complexity || 'N/A')} · Space ${escapeHtml(cd.space_complexity || 'N/A')}</p>
                    ${cd.explanation ? `<p class="iv-prep-detail">${escapeHtml(cd.explanation)}</p>` : ''}
                </div>`
                : '';

            const sd = q.system_design_details;
            const sdHtml = sd && (sd.problem_statement || (sd.architecture_components || []).length)
                ? `<div class="iv-detail-box sd-box">
                    <div class="ai-skill-group-title">System Design Blueprint</div>
                    ${sd.problem_statement ? `<p class="iv-prep-detail"><strong>Problem:</strong> ${escapeHtml(sd.problem_statement)}</p>` : ''}
                    ${(sd.functional_requirements || []).length ? `<p class="iv-prep-detail"><strong>Functional Reqs:</strong> ${sd.functional_requirements.map(escapeHtml).join(' · ')}</p>` : ''}
                    ${(sd.non_functional_requirements || []).length ? `<p class="iv-prep-detail"><strong>Non-Functional Reqs:</strong> ${sd.non_functional_requirements.map(escapeHtml).join(' · ')}</p>` : ''}
                    ${(sd.architecture_components || []).length ? `<p class="iv-prep-detail"><strong>Components:</strong> ${sd.architecture_components.map(escapeHtml).join(' → ')}</p>` : ''}
                    ${sd.data_model ? `<p class="iv-prep-detail"><strong>Data Model:</strong> ${escapeHtml(sd.data_model)}</p>` : ''}
                    ${(sd.api_design || []).length ? `<p class="iv-prep-detail"><strong>API Design:</strong> ${sd.api_design.map(escapeHtml).join(' | ')}</p>` : ''}
                    ${sd.scalability ? `<p class="iv-prep-detail"><strong>Scalability:</strong> ${escapeHtml(sd.scalability)}</p>` : ''}
                    ${sd.reliability ? `<p class="iv-prep-detail"><strong>Reliability:</strong> ${escapeHtml(sd.reliability)}</p>` : ''}
                    ${sd.security ? `<p class="iv-prep-detail"><strong>Security:</strong> ${escapeHtml(sd.security)}</p>` : ''}
                    ${(sd.trade_offs || []).length ? `<p class="iv-prep-detail"><strong>Trade-offs:</strong> ${sd.trade_offs.map(escapeHtml).join(' · ')}</p>` : ''}
                </div>`
                : '';

            const starHtml = q.behavioral_framework
                ? `<div class="iv-detail-box star-box">
                    <div class="ai-skill-group-title">Behavioral Framework (STAR)</div>
                    <p class="iv-prep-detail">${escapeHtml(q.behavioral_framework)}</p>
                </div>`
                : '';

            const concepts = (q.expected_concepts || []).length ? q.expected_concepts : (q.key_concepts || []);
            const timeMin = Math.max(1, Math.round((q.suggested_time_limit_sec || 300) / 60));

            return `
                <div class="iv-prep-card">
                    <div class="suggestion-badges">
                        <span class="soft-tag tag-violet">Q${idx + 1} · ${escapeHtml(q.interview_round || q.category)}</span>
                        <span class="soft-tag tag-cyan">${escapeHtml(q.topic || 'Core')}</span>
                        <span class="soft-tag tag-blue">${escapeHtml(q.difficulty)}</span>
                        <span class="iv-time-limit">~${timeMin} min</span>
                    </div>
                    <div class="iv-prep-q">${escapeHtml(q.question)}</div>
                    ${q.question_intent ? `<div class="iv-prep-detail"><strong>Question Intent:</strong> ${escapeHtml(q.question_intent)}</div>` : ''}
                    ${q.why_asked ? `<div class="iv-prep-detail"><strong>Why Interviewers Ask This:</strong> ${escapeHtml(q.why_asked)}</div>` : ''}
                    ${concepts.length ? `<div class="ai-chip-wrap">${concepts.map(c => `<span class="ai-chip ai-chip-violet">${escapeHtml(c)}</span>`).join('')}</div>` : ''}
                    ${(q.evaluation_criteria || []).length ? `<div><strong class="iv-prep-detail">Evaluation Criteria:</strong><ul class="ai-bullet-list">${q.evaluation_criteria.map(ec => `<li>${escapeHtml(ec)}</li>`).join('')}</ul></div>` : ''}
                    ${q.detailed_explanation ? `<div class="iv-prep-detail"><strong>Explanation:</strong> ${escapeHtml(q.detailed_explanation)}</div>` : ''}
                    ${q.sample_answer ? `<div class="iv-prep-detail"><strong>Sample Answer:</strong> ${escapeHtml(q.sample_answer)}</div>` : ''}
                    ${q.practical_example ? `<div class="iv-prep-detail"><strong>Practical Example:</strong> ${escapeHtml(q.practical_example)}</div>` : ''}
                    ${codeHtml}
                    ${sdHtml}
                    ${starHtml}
                    ${(q.common_mistakes || []).length ? `<div><strong class="iv-prep-detail">Common Mistakes:</strong><ul class="ai-bullet-list">${q.common_mistakes.map(m => `<li>${escapeHtml(m)}</li>`).join('')}</ul></div>` : ''}
                    ${q.follow_up_strategy ? `<div class="iv-prep-detail"><strong>Follow-up Strategy:</strong> ${escapeHtml(q.follow_up_strategy)}</div>` : ''}
                    ${(q.follow_up_questions || []).length ? `<div><strong class="iv-prep-detail">Possible Follow-ups:</strong><ul class="ai-bullet-list">${q.follow_up_questions.map(f => `<li>${escapeHtml(f)}</li>`).join('')}</ul></div>` : ''}
                </div>
            `;
        }).join('') || `<p class="ai-empty-note">No questions match the selected filter.</p>`;
    }

    function applyPrepFilters() {
        const topicVal = (prepTopicFilter?.value || '').toLowerCase();
        const diffVal = (prepDiffFilter?.value || '').toLowerCase();
        const filtered = lastPrepQuestions.filter(q => {
            const matchTopic = !topicVal || (q.topic || '').toLowerCase().includes(topicVal) || (q.interview_round || '').toLowerCase().includes(topicVal);
            const matchDiff = !diffVal || (q.difficulty || '').toLowerCase() === diffVal;
            return matchTopic && matchDiff;
        });
        renderPrepCards('iv-prep-questions-list', filtered);
    }

    prepTopicFilter?.addEventListener('change', applyPrepFilters);
    prepDiffFilter?.addEventListener('change', applyPrepFilters);

    async function runGeneratePrep(isRegen = false) {
        if (isBusy) return;
        configErr?.classList.add('hidden');
        const extra = {};
        if (isRegen && seenPrepQuestionTexts.length) {
            extra.exclude_questions = seenPrepQuestionTexts.slice(-24);
        }
        if (isRegen && prepTopicFilter?.value) {
            extra.topic_filter = prepTopicFilter.value;
        }
        const cfg = buildConfig(extra);
        if (cfg.role === 'Custom' && !cfg.custom_role) {
            showConfigError('Please enter a custom job role title.');
            return;
        }

        isBusy = true;
        genPrepBtn.disabled = true;
        if (prepRegenBtn) prepRegenBtn.disabled = true;
        genPrepBtn.querySelector('.iv-prep-label')?.classList.add('hidden');
        genPrepBtn.querySelector('.iv-prep-loader')?.classList.remove('hidden');
        switchIvTab('prep');
        prepEmpty?.classList.add('hidden');
        prepOutput?.classList.add('hidden');
        prepLoading?.classList.remove('hidden');

        try {
            const res = await fetch('/api/interview/prepare', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(cfg),
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                showConfigError(data?.error || 'Unable to generate preparation guide.');
                prepEmpty?.classList.remove('hidden');
                return;
            }
            const p = data.preparation;
            const head = document.getElementById('iv-prep-heading');
            const sub  = document.getElementById('iv-prep-sub');
            if (head) head.textContent = `${p.role} (${p.seniority}) — Preparation Guide`;
            if (sub)  sub.textContent  = `${p.company_style || ''} · ${p.interview_type} · ${p.difficulty} · ${p.duration_minutes} min (${(p.questions || []).length} questions)`;

            lastPrepQuestions = Array.isArray(p.questions) ? p.questions : [];
            lastPrepQuestions.forEach(q => {
                if (q.question && !seenPrepQuestionTexts.includes(q.question)) {
                    seenPrepQuestionTexts.push(q.question);
                }
            });

            prepFallbackNote?.classList.toggle('hidden', !p.is_fallback);

            if (prepTipsPanel && prepTipsList) {
                const tips = Array.isArray(p.preparation_tips) ? p.preparation_tips : [];
                if (tips.length) {
                    prepTipsList.innerHTML = tips.map(t => `<li>${escapeHtml(t)}</li>`).join('');
                    if (prepDisclaimer) prepDisclaimer.textContent = p.company_disclaimer || '';
                    prepTipsPanel.classList.remove('hidden');
                } else {
                    prepTipsPanel.classList.add('hidden');
                }
            }

            if (prepTopicFilter) {
                const topics = new Set();
                (p.available_topics || []).forEach(t => topics.add(t));
                lastPrepQuestions.forEach(q => { if (q.topic) topics.add(q.topic); });
                const prev = prepTopicFilter.value;
                prepTopicFilter.innerHTML = `<option value="">All Topics</option>` +
                    Array.from(topics).map(t => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`).join('');
                if (prev && topics.has(prev)) prepTopicFilter.value = prev;
            }
            if (prepDiffFilter) prepDiffFilter.value = '';

            applyPrepFilters();

            const projPanel = document.getElementById('iv-prep-projects-panel');
            if (Array.isArray(p.project_questions) && p.project_questions.length) {
                renderPrepCards('iv-prep-projects-list', p.project_questions);
                projPanel?.classList.remove('hidden');
            } else {
                projPanel?.classList.add('hidden');
            }
            prepOutput?.classList.remove('hidden');
            showToast(isRegen ? 'Generated fresh interview questions' : 'Interview preparation guide ready', 'success');
        } catch {
            showConfigError('Could not reach /api/interview/prepare endpoint.');
            prepEmpty?.classList.remove('hidden');
        } finally {
            isBusy = false;
            genPrepBtn.disabled = false;
            if (prepRegenBtn) prepRegenBtn.disabled = false;
            genPrepBtn.querySelector('.iv-prep-label')?.classList.remove('hidden');
            genPrepBtn.querySelector('.iv-prep-loader')?.classList.add('hidden');
            prepLoading?.classList.add('hidden');
        }
    }

    // ── Generate / Regenerate Preparation Guide -> POST /api/interview/prepare ──
    genPrepBtn.addEventListener('click', () => runGeneratePrep(false));
    prepRegenBtn?.addEventListener('click', () => runGeneratePrep(true));

    // ── Start Live Mock Interview -> POST /api/interview/start ──
    startMockBtn.addEventListener('click', async () => {
        if (isBusy) return;
        configErr?.classList.add('hidden');
        const cfg = buildConfig();
        if (cfg.role === 'Custom' && !cfg.custom_role) {
            showConfigError('Please enter a custom job role title.');
            return;
        }

        isBusy = true;
        startMockBtn.disabled = true;
        startMockBtn.querySelector('.iv-start-label')?.classList.add('hidden');
        startMockBtn.querySelector('.iv-start-loader')?.classList.remove('hidden');

        try {
            const res = await fetch('/api/interview/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(cfg),
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                showConfigError(data?.error || 'Unable to start live mock interview.');
                return;
            }

            activeSessionId = data.session_id;
            activeSessionToken = data.session_token || null;
            currentQuestionText = data.current_question?.question || '';
            if (convoLog) convoLog.innerHTML = '';
            if (answerInput) answerInput.value = '';
            roomErr?.classList.add('hidden');

            const timeMin = Math.max(1, Math.round((data.current_question?.suggested_time_limit_sec || 300) / 60));
            const setText = (id, t) => { const e = document.getElementById(id); if (e) e.textContent = t; };
            setText('iv-room-role-badge', `${data.role} · ${data.seniority}`);
            setText('iv-room-company-badge', data.company_style || 'General Top MNC');
            setText('iv-diff-badge', data.adapted_difficulty || data.difficulty);
            setText('iv-progress-text', `Question 1 of ${data.target_questions}`);
            setText('iv-question-topic', data.current_question?.topic || 'Opening');
            setText('iv-question-round', data.current_question?.interview_round || data.interview_type || 'Mixed');
            setText('iv-question-timelimit', `~${timeMin} min target`);
            setText('iv-interviewer-reply', data.welcome_message || '');
            setText('iv-question-text', currentQuestionText);
            document.getElementById('iv-coaching-note')?.classList.add('hidden');
            const pf = document.getElementById('iv-progress-fill');
            if (pf) pf.style.width = `${Math.round((1 / Math.max(1, data.target_questions)) * 100)}%`;

            switchIvTab('room');
            roomIdle?.classList.add('hidden');
            roomActive?.classList.remove('hidden');
            startTimer();
            updateMediaStatusBadge();
            speakText(`${data.welcome_message} ${currentQuestionText}`, true);
            showToast('Live mock interview started', 'success');
        } catch {
            showConfigError('Could not reach /api/interview/start endpoint.');
        } finally {
            isBusy = false;
            startMockBtn.disabled = false;
            startMockBtn.querySelector('.iv-start-label')?.classList.remove('hidden');
            startMockBtn.querySelector('.iv-start-loader')?.classList.add('hidden');
        }
    });

    // ── Submit Candidate Answer -> POST /api/interview/answer ──
    submitAnswerBtn?.addEventListener('click', async () => {
        if (isBusy || isSubmittingAnswer || !activeSessionId) return;
        roomErr?.classList.add('hidden');
        clearAutoSubmitTimer();
        stopRecognition();
        stopSpeaking();

        const answer = (answerInput?.value || '').trim();
        if (!answer) {
            showRoomError('Please speak or type your answer before submitting.');
            return;
        }

        isBusy = true;
        isSubmittingAnswer = true;
        submitAnswerBtn.disabled = true;
        setAiState('evaluating');
        submitAnswerBtn.querySelector('.iv-ans-label')?.classList.add('hidden');
        submitAnswerBtn.querySelector('.iv-ans-loader')?.classList.remove('hidden');

        try {
            const res = await fetch('/api/interview/answer', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: activeSessionId, session_token: activeSessionToken, answer }),
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                showRoomError(data?.error || 'Unable to submit answer. Your transcript is preserved.');
                setAiState('ready');
                return;
            }
            if (data.session_token) activeSessionToken = data.session_token;

            if (convoLog) {
                const bubble = document.createElement('div');
                bubble.className = 'iv-turn-bubble';
                bubble.innerHTML = `<strong>Q:</strong> ${escapeHtml(currentQuestionText)}<br><strong>You:</strong> ${escapeHtml(answer)}`;
                convoLog.appendChild(bubble);
                convoLog.scrollTop = convoLog.scrollHeight;
            }

            if (answerInput) answerInput.value = '';
            const coachEl = document.getElementById('iv-coaching-note');
            if (coachEl) {
                if (data.coaching_tip) {
                    coachEl.textContent = `Coaching Tip: ${data.coaching_tip}`;
                    coachEl.classList.remove('hidden');
                } else {
                    coachEl.classList.add('hidden');
                }
            }

            const diffEl = document.getElementById('iv-diff-badge');
            if (diffEl && data.adapted_difficulty) diffEl.textContent = data.adapted_difficulty;

            const prog = data.progress || { answered: 1, target: 6 };
            const pf = document.getElementById('iv-progress-fill');
            if (pf) pf.style.width = `${Math.min(100, Math.round((prog.answered / Math.max(1, prog.target)) * 100))}%`;

            if (data.interview_complete || !data.next_question) {
                document.getElementById('iv-interviewer-reply').textContent = data.interviewer_reply || 'Thank you! Wrapping up your interview now…';
                document.getElementById('iv-question-text').textContent = 'Generating your final performance report…';
                isSubmittingAnswer = false;
                await speakText(data.interviewer_reply || 'Thank you for completing the interview.', false);
                await finalizeInterview();
                return;
            }

            currentQuestionText = data.next_question.question;
            const timeMin = Math.max(1, Math.round((data.next_question.suggested_time_limit_sec || 300) / 60));
            document.getElementById('iv-progress-text').textContent = `Question ${data.next_question.index} of ${prog.target}`;
            document.getElementById('iv-question-topic').textContent = data.next_question.topic || 'Next Topic';
            const roundEl = document.getElementById('iv-question-round');
            if (roundEl) roundEl.textContent = data.next_question.interview_round || data.next_question.category || 'Next Round';
            const tlEl = document.getElementById('iv-question-timelimit');
            if (tlEl) tlEl.textContent = `~${timeMin} min target`;
            document.getElementById('iv-interviewer-reply').textContent = data.interviewer_reply || '';
            document.getElementById('iv-question-text').textContent = currentQuestionText;

            isSubmittingAnswer = false;
            speakText(`${data.interviewer_reply || ''} ${currentQuestionText}`, true);
        } catch {
            showRoomError('Network error submitting answer. Your text is preserved—please retry.');
            setAiState('ready');
        } finally {
            isBusy = false;
            isSubmittingAnswer = false;
            submitAnswerBtn.disabled = false;
            submitAnswerBtn.querySelector('.iv-ans-label')?.classList.remove('hidden');
            submitAnswerBtn.querySelector('.iv-ans-loader')?.classList.add('hidden');
        }
    });

    // ── Ask Follow-Up -> POST /api/interview/follow-up ──
    followUpBtn?.addEventListener('click', async () => {
        if (isBusy || !activeSessionId) return;
        roomErr?.classList.add('hidden');
        isBusy = true;
        followUpBtn.disabled = true;
        setAiState('evaluating', 'Preparing Follow-up…');
        try {
            const res = await fetch('/api/interview/follow-up', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: activeSessionId, session_token: activeSessionToken }),
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                showRoomError(data?.error || 'Unable to generate a follow-up question yet.');
                setAiState('ready');
                return;
            }
            if (data.session_token) activeSessionToken = data.session_token;
            currentQuestionText = data.current_question.question;
            document.getElementById('iv-question-topic').textContent = data.current_question.topic || 'Follow-up';
            const roundEl = document.getElementById('iv-question-round');
            if (roundEl) roundEl.textContent = 'Follow-up';
            document.getElementById('iv-interviewer-reply').textContent = 'Let us dig a bit deeper into your previous response:';
            document.getElementById('iv-question-text').textContent = currentQuestionText;
            speakText(currentQuestionText, true);
        } catch {
            showRoomError('Could not reach follow-up endpoint.');
            setAiState('ready');
        } finally {
            isBusy = false;
            followUpBtn.disabled = false;
        }
    });

    // ── End Interview & Final Report -> POST /api/interview/end ──
    function saveReportToLocalHistory(report) {
        try {
            const raw = localStorage.getItem(IV_HISTORY_KEY);
            const arr = raw ? JSON.parse(raw) : [];
            const filtered = Array.isArray(arr) ? arr.filter(x => x.session_id !== report.session_id) : [];
            filtered.unshift(report);
            localStorage.setItem(IV_HISTORY_KEY, JSON.stringify(filtered.slice(0, 15)));
        } catch {}
    }

    function renderFinalReport(report) {
        if (!report) return;
        currentReport = report;
        repEmpty?.classList.add('hidden');
        repContent?.classList.remove('hidden');

        const setText = (id, t) => { const e = document.getElementById(id); if (e) e.textContent = t; };
        setText('iv-rep-title', `${report.role} (${report.seniority}) — Performance Report`);
        setText('iv-rep-meta', `${report.company_style || 'General Top MNC'} · ${report.interview_type} · ${report.difficulty} · ${report.duration_minutes || 30} min · ${report.questions_answered}/${report.target_questions} answered`);
        setText('iv-rep-score', `${report.overall_score} / 100`);
        setText('iv-rep-band', report.assessment_band || 'Developing');
        setText('iv-rep-disclaimer', report.disclaimer || '');

        const catEl = document.getElementById('iv-rep-categories');
        if (catEl && report.category_scores) {
            catEl.innerHTML = Object.values(report.category_scores).map(c => `
                <div class="criteria-row">
                    <div class="criteria-row-head"><span>${escapeHtml(c.label)}${c.weight_pct ? ` (${c.weight_pct}%)` : ''}</span><span>${c.average} / 5 (${c.score_100}%)</span></div>
                    <div class="criteria-track"><div class="criteria-fill" style="width:${c.score_100}%"></div></div>
                </div>
            `).join('');
        }

        const roundsEl = document.getElementById('iv-rep-rounds');
        if (roundsEl) {
            const rp = report.round_performance || [];
            roundsEl.innerHTML = rp.length
                ? rp.map(r => `
                    <div class="criteria-row">
                        <div class="criteria-row-head"><span>${escapeHtml(r.round)} (${r.questions}Q)</span><span>${r.avg_score_100}%</span></div>
                        <div class="criteria-track"><div class="criteria-fill" style="width:${r.avg_score_100}%"></div></div>
                    </div>
                `).join('')
                : `<p class="ai-empty-note">No round breakdown available yet.</p>`;
        }

        const topicsEl = document.getElementById('iv-rep-topics');
        if (topicsEl) {
            const st = report.strongest_topics || [];
            const wt = report.weakest_topics || [];
            topicsEl.innerHTML = (st.length || wt.length)
                ? `${st.length ? `<div class="ai-skill-group-title">Strongest Topics</div><div class="iv-topic-row">${st.map(t => `<span class="soft-tag tag-mint">${escapeHtml(t.topic)} (${t.score_100}%)</span>`).join('')}</div>` : ''}
                   ${wt.length ? `<div class="ai-skill-group-title" style="margin-top:8px;">Topics to Strengthen</div><div class="iv-topic-row">${wt.map(t => `<span class="soft-tag tag-pink">${escapeHtml(t.topic)} (${t.score_100}%)</span>`).join('')}</div>` : ''}`
                : `<p class="ai-empty-note">Topic metrics will appear after completing evaluated turns.</p>`;
        }

        const hiEl = document.getElementById('iv-rep-highlights');
        if (hiEl) {
            const strong = (report.strongest_answers || []).map(a => `<li><strong>Strong (Q${a.turn_number}, ${a.score_100}%):</strong> ${escapeHtml(a.question)}</li>`).join('');
            const weak   = (report.weakest_answers || []).map(a => `<li><strong>Needs Depth (Q${a.turn_number}, ${a.score_100}%):</strong> ${escapeHtml(a.question)}</li>`).join('');
            hiEl.innerHTML = (strong || weak) ? `<ul class="ai-bullet-list">${strong}${weak}</ul>` : `<p class="ai-empty-note">No evaluated answers yet.</p>`;
        }

        const gapsEl = document.getElementById('iv-rep-gaps');
        if (gapsEl) {
            const inc = (report.incorrect_concepts || []).map(x => `<li><strong>Incorrect Concept:</strong> ${escapeHtml(x)}</li>`);
            const mg = (report.missed_concepts || []).map(x => `<li><strong>Missed:</strong> ${escapeHtml(x)}</li>`);
            const g = (report.technical_knowledge_gaps || []).map(x => `<li>${escapeHtml(x)}</li>`);
            const rev = (report.revision_topics || []).map(t => `<li><strong>Revise:</strong> ${escapeHtml(t)}</li>`);
            const all = [...inc, ...g, ...mg, ...rev];
            gapsEl.innerHTML = all.length ? `<ul class="ai-bullet-list">${all.join('')}</ul>` : `<p class="ai-empty-note">No major gaps flagged.</p>`;
        }

        const commEl = document.getElementById('iv-rep-comm');
        if (commEl) {
            const c = report.communication_suggestions || [];
            commEl.innerHTML = `
                ${report.project_feedback ? `<p class="ai-entry-desc"><strong>Project Feedback:</strong> ${escapeHtml(report.project_feedback)}</p>` : ''}
                ${c.length ? `<ul class="ai-bullet-list">${c.map(x => `<li>${escapeHtml(x)}</li>`).join('')}</ul>` : ''}
            `;
        }

        const codingSdEl = document.getElementById('iv-rep-coding-sd');
        if (codingSdEl) {
            const cf = report.coding_feedback || '';
            const sf = report.system_design_feedback || '';
            codingSdEl.innerHTML = (cf || sf)
                ? `${cf ? `<p class="ai-entry-desc"><strong>Coding Feedback:</strong> ${escapeHtml(cf)}</p>` : ''}
                   ${sf ? `<p class="ai-entry-desc" style="margin-top:6px;"><strong>System Design Feedback:</strong> ${escapeHtml(sf)}</p>` : ''}`
                : `<p class="ai-empty-note">Not heavily tested in this round type.</p>`;
        }

        const roadEl = document.getElementById('iv-rep-roadmap');
        if (roadEl) {
            const rm = report.learning_roadmap || [];
            roadEl.innerHTML = rm.length
                ? `<ol class="iv-roadmap-list">${rm.map(step => `<li>${escapeHtml(step)}</li>`).join('')}</ol>`
                : `<p class="ai-empty-note">Complete more turns to unlock a personalized study roadmap.</p>`;
        }

        const nextEl = document.getElementById('iv-rep-next');
        if (nextEl) {
            nextEl.innerHTML = `
                ${report.interviewer_notes ? `<p class="ai-entry-desc"><strong>Interviewer Notes:</strong> ${escapeHtml(report.interviewer_notes)}</p>` : ''}
                ${report.next_practice_plan ? `<p class="ai-entry-desc" style="margin-top:6px;"><strong>Next Practice Session:</strong> ${escapeHtml(report.next_practice_plan)}</p>` : ''}
            `;
        }

        const turnsEl = document.getElementById('iv-rep-turns-list');
        if (turnsEl) {
            const turns = report.turns || [];
            turnsEl.innerHTML = turns.length
                ? turns.map(t => {
                    const ev = t.evaluation || {};
                    const incorrectChips = (ev.incorrect_concepts || []).map(m => `<span class="ai-chip">${escapeHtml('✗ ' + m)}</span>`).join('');
                    const missingChips = (ev.missing_concepts || []).map(m => `<span class="ai-chip ai-chip-violet">${escapeHtml('Missing: ' + m)}</span>`).join('');
                    return `
                        <div class="iv-prep-card">
                            <div class="suggestion-head">
                                <div class="suggestion-badges">
                                    <span class="soft-tag tag-violet">Q${t.turn_number} · ${escapeHtml(t.interview_round || t.topic || 'General')}</span>
                                    <span class="soft-tag tag-cyan">${escapeHtml(t.topic || 'General')}</span>
                                </div>
                                <span class="soft-tag ${t.turn_score_100 >= 70 ? 'tag-mint' : 'tag-pink'}">Score: ${t.turn_score_100}/100</span>
                            </div>
                            <div class="iv-prep-q">${escapeHtml(t.question)}</div>
                            <div class="iv-prep-detail"><strong>Your Answer:</strong> ${escapeHtml(t.answer)}</div>
                            ${(incorrectChips || missingChips) ? `<div class="ai-chip-wrap">${incorrectChips}${missingChips}</div>` : ''}
                            <div class="iv-prep-detail"><strong>Suggested Improvement:</strong> ${escapeHtml(ev.suggested_improvement || '')}</div>
                            ${ev.stronger_answer_example ? `<div class="iv-prep-detail"><strong>Stronger Answer Example:</strong> ${escapeHtml(ev.stronger_answer_example)}</div>` : ''}
                        </div>
                    `;
                }).join('')
                : `<p class="ai-empty-note">No answers were recorded during this session.</p>`;
        }
    }

    async function finalizeInterview() {
        if (!activeSessionId) return;
        clearInterval(timerInterval);
        stopAllMedia();

        try {
            const res = await fetch('/api/interview/end', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: activeSessionId, session_token: activeSessionToken }),
            });
            const data = await res.json();
            if (res.ok && data.success && data.report) {
                saveReportToLocalHistory(data.report);
                renderFinalReport(data.report);
                roomActive?.classList.add('hidden');
                roomIdle?.classList.remove('hidden');
                activeSessionId = null;
                activeSessionToken = null;
                switchIvTab('report');
                showToast('Final interview report generated', 'success');
            } else {
                showRoomError(data?.error || 'Could not finalize report.');
            }
        } catch {
            showRoomError('Network error finalizing interview.');
        }
    }

    endBtn?.addEventListener('click', finalizeInterview);

    // ── Interview History ──
    async function loadInterviewHistory() {
        if (!historyList) return;
        let combined = [];
        try {
            const res = await fetch('/api/interview/history');
            const data = await res.json();
            if (res.ok && data.success && Array.isArray(data.history)) {
                combined = data.history;
            }
        } catch {}

        try {
            const localRaw = localStorage.getItem(IV_HISTORY_KEY);
            const localArr = localRaw ? JSON.parse(localRaw) : [];
            if (Array.isArray(localArr)) {
                const ids = new Set(combined.map(x => x.session_id));
                localArr.forEach(item => { if (!ids.has(item.session_id)) combined.push(item); });
            }
        } catch {}

        if (!combined.length) {
            historyList.innerHTML = `<p class="ai-empty-note">No completed mock interviews yet. Complete a session to see your history here.</p>`;
            return;
        }

        historyList.innerHTML = combined.map(h => `
            <div class="iv-history-item">
                <div>
                    <div class="activity-role">${escapeHtml(h.role)} (${escapeHtml(h.seniority || '')})</div>
                    <div class="activity-meta">${escapeHtml(h.company_style || 'General Top MNC')} · ${escapeHtml(h.interview_type || 'Mixed')} · ${escapeHtml(h.difficulty || '')} · ${h.questions_answered ?? 0} answered · ${new Date(h.created_at).toLocaleString()}</div>
                </div>
                <div style="display:flex;align-items:center;gap:10px;">
                    <span class="soft-tag ${h.overall_score >= 65 ? 'tag-mint' : 'tag-pink'}">${h.overall_score}/100 · ${escapeHtml(h.assessment_band || '')}</span>
                    <button type="button" class="btn-secondary btn-sm" data-open-report="${escapeHtml(h.session_id)}">Open Report</button>
                </div>
            </div>
        `).join('');
    }

    historyList?.addEventListener('click', async e => {
        const btn = e.target.closest('[data-open-report]');
        if (!btn) return;
        const sid = btn.dataset.openReport;
        try {
            const res = await fetch(`/api/interview/report/${encodeURIComponent(sid)}`);
            const data = await res.json();
            if (res.ok && data.success && data.report) {
                renderFinalReport(data.report);
                switchIvTab('report');
                return;
            }
        } catch {}
        try {
            const localArr = JSON.parse(localStorage.getItem(IV_HISTORY_KEY) || '[]');
            const found = localArr.find(x => x.session_id === sid);
            if (found) {
                renderFinalReport(found);
                switchIvTab('report');
            }
        } catch {}
    });

    refreshHistBtn?.addEventListener('click', loadInterviewHistory);
    printReportBtn?.addEventListener('click', () => window.print());
    exportPdfBtn?.addEventListener('click', async () => {
        if (!currentReport?.session_id) return;
        try {
            const res = await fetch(`/api/interview/report/${encodeURIComponent(currentReport.session_id)}/pdf`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_token: currentReport.session_token || null }),
            });
            if (!res.ok) {
                showToast('Unable to export PDF report right now.', 'error');
                return;
            }
            const blob = await res.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            const safeRole = (currentReport.role || 'interview').replace(/[^a-z0-9_-]+/gi, '_');
            a.href = url;
            a.download = `HireAI_${safeRole}_Interview_Report.pdf`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            URL.revokeObjectURL(url);
            showToast('Interview scorecard PDF downloaded', 'success');
        } catch {
            showToast('Network error exporting PDF scorecard.', 'error');
        }
    });

    getActiveResumeId();
})();

/* ══════════════════════════════════════════════════
   10B. SKILL GAP ANALYSIS — PHASE 1 BENCHMARK EXPLORER
══════════════════════════════════════════════════ */
(function initSkillGapBenchmarks() {
    const roleSelect     = document.getElementById('sg-role-select');
    const senioritySel   = document.getElementById('sg-seniority-select');
    const categorySel    = document.getElementById('sg-category-select');
    const typePills      = document.querySelectorAll('[data-sg-type]');
    const refreshBtn     = document.getElementById('sg-refresh-btn');
    const versionMeta    = document.getElementById('sg-version-meta');
    const roleDescEl     = document.getElementById('sg-role-desc');
    const tableHeadEl    = document.getElementById('sg-table-heading');
    const tableSubEl     = document.getElementById('sg-table-sub');
    const activeBadgeEl  = document.getElementById('sg-active-badge');
    const errorBox       = document.getElementById('sg-error-box');
    const errorText      = document.getElementById('sg-error-text');
    const loadingState   = document.getElementById('sg-loading-state');
    const emptyState     = document.getElementById('sg-empty-state');
    const emptyTitle     = document.getElementById('sg-empty-title');
    const emptyDesc      = document.getElementById('sg-empty-desc');
    const tableWrap      = document.getElementById('sg-table-wrap');
    const tableBody      = document.getElementById('sg-table-body');

    if (!roleSelect || !senioritySel || !tableBody) return;

    let rolesLoaded = false;
    let selectedType = '';
    let activeRequestToken = 0;

    function showError(msg) {
        if (errorText) errorText.textContent = msg;
        errorBox?.classList.remove('hidden');
    }

    function clearError() {
        errorBox?.classList.add('hidden');
    }

    function setSummary(summary, version) {
        const setText = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = v; };
        setText('sg-stat-total', summary ? summary.total_skills : '—');
        setText('sg-stat-filtered', summary ? `Showing ${summary.filtered_skills} skill${summary.filtered_skills === 1 ? '' : 's'}` : 'Showing —');
        setText('sg-stat-must', summary ? `${summary.must_have_weight_pct}%` : '—');
        setText('sg-stat-must-count', summary ? `${summary.must_have_count} core skills` : '— core skills');
        setText('sg-stat-pref', summary ? `${summary.preferred_weight_pct}%` : '—');
        setText('sg-stat-pref-count', summary ? `${summary.preferred_count} preferred skills` : '— preferred skills');
        setText('sg-stat-weight', summary ? Number(summary.weight_sum || 0).toFixed(2) : '—');
        if (version && versionMeta) versionMeta.textContent = `Version ${version}`;
    }

    function renderProficiencyBars(level, label) {
        const segs = [1, 2, 3, 4, 5].map(n =>
            `<span class="sg-prof-seg${n <= level ? ' filled' : ''}"></span>`
        ).join('');
        return `<div class="sg-prof-cell"><span class="sg-prof-bars" aria-hidden="true">${segs}</span><span class="sg-prof-label">${level}/5 · ${escapeHtml(label || '')}</span></div>`;
    }

    async function fetchRoles(force = false) {
        if (rolesLoaded && !force) return true;
        clearError();
        try {
            const res = await fetch('/api/skill-gap/roles');
            const data = await res.json();
            if (!res.ok || !data.success) {
                showError(data?.error || 'Unable to load supported roles from backend.');
                return false;
            }
            const roles = Array.isArray(data.roles) ? data.roles : [];
            const prevVal = roleSelect.value;
            roleSelect.innerHTML = roles.map(r =>
                `<option value="${escapeHtml(r.role_id)}">${escapeHtml(r.role_name)}${r.is_custom ? ' (Extension Ready)' : ` (${r.skill_count} skills)`}</option>`
            ).join('');

            if (prevVal && roles.some(r => r.role_id === prevVal)) {
                roleSelect.value = prevVal;
            } else if (roles.some(r => r.role_id === 'ai_engineer')) {
                roleSelect.value = 'ai_engineer';
            }

            if (versionMeta && data.benchmark_version) {
                versionMeta.textContent = `Version ${data.benchmark_version}`;
            }

            if (Array.isArray(data.seniority_levels) && data.seniority_levels.length) {
                const prevSen = senioritySel.value;
                senioritySel.innerHTML = data.seniority_levels.map(s =>
                    `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`
                ).join('');
                senioritySel.value = data.seniority_levels.includes(prevSen) ? prevSen : 'Junior';
            }

            rolesLoaded = true;
            return true;
        } catch {
            showError('Could not connect to /api/skill-gap/roles. Verify the Flask server is running.');
            return false;
        }
    }

    async function fetchBenchmark(updateCategoryOptions = false) {
        const roleId = roleSelect.value;
        const seniority = senioritySel.value;
        if (!roleId || !seniority) return;

        const reqId = ++activeRequestToken;
        clearError();
        loadingState?.classList.remove('hidden');
        emptyState?.classList.add('hidden');
        tableWrap?.classList.add('hidden');

        const params = new URLSearchParams();
        if (categorySel?.value) params.set('category', categorySel.value);
        if (selectedType) params.set('skill_type', selectedType);
        const qs = params.toString();
        const url = `/api/skill-gap/benchmarks/${encodeURIComponent(roleId)}/${encodeURIComponent(seniority)}${qs ? '?' + qs : ''}`;

        try {
            const res = await fetch(url);
            const data = await res.json();
            if (reqId !== activeRequestToken) return;

            if (!res.ok || !data.success) {
                setSummary(null, data?.benchmark_version);
                showError(data?.error || 'Unable to load benchmark data.');
                return;
            }

            if (roleDescEl) roleDescEl.textContent = data.role_description || '';
            if (tableHeadEl) tableHeadEl.textContent = `${data.role_name} — ${data.seniority_level}`;
            if (tableSubEl) {
                tableSubEl.textContent = data.benchmarks_available
                    ? `Benchmark v${data.benchmark_version} · Backend-normalized competency requirements`
                    : (data.message || 'No benchmark data available for this role yet.');
            }
            if (activeBadgeEl) {
                activeBadgeEl.textContent = data.benchmarks_available ? 'Active Benchmark' : 'Extension Ready';
                activeBadgeEl.className = `soft-tag ${data.benchmarks_available ? 'tag-mint' : 'tag-lavender'}`;
            }

            setSummary(data.summary, data.benchmark_version);

            if (updateCategoryOptions && categorySel) {
                const cats = Array.isArray(data.available_categories) ? data.available_categories : [];
                const prevCat = categorySel.value;
                categorySel.innerHTML = `<option value="">All Categories</option>` +
                    cats.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
                if (prevCat && cats.includes(prevCat)) categorySel.value = prevCat;
            }

            const skills = Array.isArray(data.skills) ? data.skills : [];
            if (!skills.length) {
                if (emptyTitle) {
                    emptyTitle.textContent = data.is_custom
                        ? 'Custom Role — No Arbitrary Benchmarks Generated'
                        : 'No skills match the active filters';
                }
                if (emptyDesc) {
                    emptyDesc.textContent = data.is_custom
                        ? 'This validated extension slot is ready for future custom recruiter benchmarks.'
                        : 'Reset the category or skill type filter to view all competencies for this role.';
                }
                emptyState?.classList.remove('hidden');
                return;
            }

            tableBody.innerHTML = skills.map(s => {
                const impCls = `sg-imp-${String(s.importance || 'medium').toLowerCase()}`;
                const typeTagCls = s.skill_type === 'Must Have' ? 'tag-violet' : 'tag-blue';
                return `
                    <tr>
                        <td><strong>${escapeHtml(s.skill_name)}</strong></td>
                        <td><span class="soft-tag tag-lavender">${escapeHtml(s.skill_category)}</span></td>
                        <td><span class="soft-tag ${typeTagCls}">${escapeHtml(s.skill_type)}</span></td>
                        <td>${renderProficiencyBars(s.required_proficiency, s.proficiency_label)}</td>
                        <td><span class="sg-imp-badge ${impCls}">${escapeHtml(s.importance)}</span></td>
                        <td><span class="sg-weight-mono">${Number(s.weight_pct).toFixed(1)}%</span></td>
                    </tr>
                `;
            }).join('');
            tableWrap?.classList.remove('hidden');
        } catch {
            if (reqId !== activeRequestToken) return;
            setSummary(null);
            showError('Network error fetching benchmark data from the Flask backend.');
        } finally {
            if (reqId === activeRequestToken) loadingState?.classList.add('hidden');
        }
    }

    async function loadSkillGapView(forceRoles = false) {
        const ok = await fetchRoles(forceRoles);
        if (ok) await fetchBenchmark(true);
    }

    roleSelect.addEventListener('change', () => {
        if (categorySel) categorySel.value = '';
        fetchBenchmark(true);
    });
    senioritySel.addEventListener('change', () => fetchBenchmark(false));
    categorySel?.addEventListener('change', () => fetchBenchmark(false));
    typePills.forEach(btn => {
        btn.addEventListener('click', () => {
            selectedType = btn.dataset.sgType || '';
            typePills.forEach(p => p.classList.toggle('active', p === btn));
            fetchBenchmark(false);
        });
    });
    refreshBtn?.addEventListener('click', () => loadSkillGapView(true));

    window.HireAILoadSkillGapBenchmarks = () => loadSkillGapView(false);
})();

/* ══════════════════════════════════════════════════
   10C. SKILL GAP ANALYSIS — PHASE 2 SKILL EXTRACTION & EVIDENCE
══════════════════════════════════════════════════ */
(function initSkillGapExtraction() {
    const resumeSel     = document.getElementById('sg-resume-select');
    const candIdInput   = document.getElementById('sg-candidate-id-input');
    const histSel       = document.getElementById('sg-history-select');
    const pdfInput      = document.getElementById('sg-pdf-input');
    const uploadBtn     = document.getElementById('sg-upload-pdf-btn');
    const extractBtn    = document.getElementById('sg-extract-btn');
    const errBox        = document.getElementById('sg-ext-error-box');
    const errText       = document.getElementById('sg-ext-error-text');
    const loadingBox    = document.getElementById('sg-ext-loading');
    const emptyBox      = document.getElementById('sg-ext-empty');
    const resultsBox    = document.getElementById('sg-ext-results');
    const warningsBox   = document.getElementById('sg-ext-warnings-box');
    const warningsList  = document.getElementById('sg-ext-warnings-list');
    const tbody         = document.getElementById('sg-ext-table-body');
    const unmatchedWrap = document.getElementById('sg-unmatched-wrap');
    const unmatchedChips = document.getElementById('sg-unmatched-chips');

    if (!resumeSel || !extractBtn || !tbody) return;

    let isExtracting = false;

    function showExtError(msg) {
        if (errText) errText.textContent = msg;
        errBox?.classList.remove('hidden');
    }

    function clearExtError() {
        errBox?.classList.add('hidden');
    }

    function syncResumeDropdown() {
        const list = window.HireAIResumes?.getAll?.() || [];
        const active = window.HireAIResumes?.getActive?.();
        const prev = resumeSel.value;
        if (!list.length) {
            resumeSel.innerHTML = `<option value="">No resume uploaded yet</option>`;
            return;
        }
        resumeSel.innerHTML = list.map(r =>
            `<option value="${escapeHtml(r.resume_id)}">${escapeHtml(r.filename)}</option>`
        ).join('');
        if (prev && list.some(r => r.resume_id === prev)) resumeSel.value = prev;
        else if (active?.resume_id && list.some(r => r.resume_id === active.resume_id)) resumeSel.value = active.resume_id;
    }

    async function loadExtractionHistory() {
        if (!histSel) return;
        try {
            const res = await fetch('/api/skill-gap/extractions');
            const data = await res.json();
            if (!res.ok || !data.success) return;
            const items = Array.isArray(data.extractions) ? data.extractions : [];
            const prev = histSel.value;
            histSel.innerHTML = `<option value="">Recent saved profiles…</option>` +
                items.map(x => `<option value="${escapeHtml(x.extraction_id)}">${escapeHtml(x.source_filename || x.candidate_id)} · ${x.extracted_skill_count} skills</option>`).join('');
            if (prev && items.some(x => x.extraction_id === prev)) histSel.value = prev;
        } catch {}
    }

    function renderProfile(profile) {
        if (!profile) return;
        const s = profile.extraction_summary || {};
        const setText = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = v; };
        setText('sg-ext-total', s.extracted_skill_count ?? 0);
        setText('sg-ext-evfound', s.evidence_found_count ?? 0);
        setText('sg-ext-mapped', s.benchmark_mapped_count ?? 0);
        setText('sg-ext-unmatched', s.unmatched_skill_count ?? 0);
        const srcName = profile.source_file?.filename || profile.candidate_id || 'Profile';
        setText('sg-ext-meta', `${srcName} · ${profile.extraction_status}`);

        const warns = Array.isArray(profile.extraction_warnings) ? profile.extraction_warnings : [];
        if (warningsBox && warningsList) {
            if (warns.length) {
                warningsList.innerHTML = warns.map(w => `<li>${escapeHtml(w)}</li>`).join('');
                warningsBox.classList.remove('hidden');
            } else {
                warningsBox.classList.add('hidden');
            }
        }

        const skills = Array.isArray(profile.extracted_skills) ? profile.extracted_skills : [];
        tbody.innerHTML = skills.map(sk => {
            const diffOrig = sk.original_resume_term && sk.original_resume_term.toLowerCase() !== sk.normalized_skill_name.toLowerCase();
            const mapBadge = sk.benchmark_mapped
                ? `<span class="soft-tag tag-violet">Mapped (${Math.round((sk.mapping_confidence || 0) * 100)}%)</span>`
                : `<span class="soft-tag tag-blue">Additional</span>`;
            const stCls = sk.verification_status === 'Evidence Found'
                ? 'sg-status-found'
                : sk.verification_status === 'Mentioned'
                    ? 'sg-status-mentioned'
                    : 'sg-status-verify';
            return `
                <tr>
                    <td><strong>${escapeHtml(sk.normalized_skill_name)}</strong>${diffOrig ? `<span class="sg-orig-term">Resume: "${escapeHtml(sk.original_resume_term)}"</span>` : ''}</td>
                    <td><span class="soft-tag tag-lavender">${escapeHtml(sk.skill_category)}</span></td>
                    <td>${mapBadge}</td>
                    <td>${escapeHtml(sk.evidence_type)}</td>
                    <td><div class="sg-ev-snippet">${escapeHtml(sk.evidence_text)}${sk.source_location ? `<div><span class="sg-ev-loc">${escapeHtml(sk.source_location)}</span></div>` : ''}</div></td>
                    <td>${escapeHtml(sk.evidence_strength)}</td>
                    <td><span class="sg-status-pill ${stCls}">${escapeHtml(sk.verification_status)}</span></td>
                </tr>
            `;
        }).join('') || `<tr><td colspan="7" class="table-empty">No verifiable skills found in this resume.</td></tr>`;

        const unmatched = Array.isArray(profile.unmatched_skills) ? profile.unmatched_skills : [];
        if (unmatchedWrap && unmatchedChips) {
            if (unmatched.length) {
                unmatchedChips.innerHTML = unmatched.map(u => `<span class="ai-chip">${escapeHtml(u.skill_name)}</span>`).join('');
                unmatchedWrap.classList.remove('hidden');
            } else {
                unmatchedWrap.classList.add('hidden');
            }
        }

        emptyBox?.classList.add('hidden');
        resultsBox?.classList.remove('hidden');
    }

    uploadBtn?.addEventListener('click', () => pdfInput?.click());
    pdfInput?.addEventListener('change', async () => {
        const file = pdfInput.files && pdfInput.files[0];
        if (!file) return;
        clearExtError();
        if (!file.name.toLowerCase().endsWith('.pdf')) {
            showExtError('Only PDF (.pdf) files are accepted.');
            pdfInput.value = '';
            return;
        }
        if (file.size > 5 * 1024 * 1024) {
            showExtError('File exceeds the maximum allowed size of 5 MB.');
            pdfInput.value = '';
            return;
        }
        const fd = new FormData();
        fd.append('resume', file);
        uploadBtn.disabled = true;
        uploadBtn.textContent = 'Uploading…';
        try {
            // Reuse existing Phase 1A upload endpoint (zero duplicate upload pipeline)
            const res = await fetch('/api/resume/upload', { method: 'POST', body: fd });
            const data = await res.json();
            if (!res.ok || !data.success) {
                showExtError(data?.error || 'Unable to parse uploaded PDF.');
                return;
            }
            window.HireAIResumes?.register?.({
                resume_id: data.resume_id,
                filename: data.filename,
                page_count: data.page_count,
                character_count: data.character_count,
                extracted_text: data.extracted_text,
            });
            syncResumeDropdown();
            resumeSel.value = data.resume_id;
            showToast('PDF uploaded — ready to extract skills', 'success', 2200);
        } catch {
            showExtError('Network error uploading PDF resume.');
        } finally {
            uploadBtn.disabled = false;
            uploadBtn.textContent = 'Upload PDF';
            pdfInput.value = '';
        }
    });

    extractBtn.addEventListener('click', async () => {
        if (isExtracting) return;
        clearExtError();
        const rid = resumeSel.value;
        if (!rid) {
            showExtError('Please upload a PDF resume or select an existing session resume first.');
            return;
        }
        isExtracting = true;
        extractBtn.disabled = true;
        extractBtn.querySelector('.sg-ext-label')?.classList.add('hidden');
        extractBtn.querySelector('.sg-ext-loader')?.classList.remove('hidden');
        emptyBox?.classList.add('hidden');
        resultsBox?.classList.add('hidden');
        loadingBox?.classList.remove('hidden');

        try {
            const res = await fetch('/api/skill-gap/extract', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    resume_id: rid,
                    candidate_id: (candIdInput?.value || '').trim() || null,
                }),
            });
            const data = await res.json();
            if (!res.ok || !data.success || !data.profile) {
                showExtError(data?.error || 'Unable to extract candidate skills right now.');
                emptyBox?.classList.remove('hidden');
                return;
            }
            renderProfile(data.profile);
            await loadExtractionHistory();
            if (histSel) histSel.value = data.extraction_id;
            if (typeof window.HireAIRefreshGapSelectors === 'function') window.HireAIRefreshGapSelectors();
            showToast(`Extracted ${data.extracted_skill_count} evidence-backed skills`, 'success');
        } catch {
            showExtError('Network error calling /api/skill-gap/extract.');
            emptyBox?.classList.remove('hidden');
        } finally {
            isExtracting = false;
            extractBtn.disabled = false;
            extractBtn.querySelector('.sg-ext-label')?.classList.remove('hidden');
            extractBtn.querySelector('.sg-ext-loader')?.classList.add('hidden');
            loadingBox?.classList.add('hidden');
        }
    });

    histSel?.addEventListener('change', async () => {
        const eid = histSel.value;
        if (!eid) return;
        clearExtError();
        try {
            const res = await fetch(`/api/skill-gap/extractions/${encodeURIComponent(eid)}`);
            const data = await res.json();
            if (res.ok && data.success && data.profile) {
                renderProfile(data.profile);
            } else {
                showExtError(data?.error || 'Could not load saved extraction profile.');
            }
        } catch {
            showExtError('Network error loading extraction profile.');
        }
    });

    const origLoader = window.HireAILoadSkillGapBenchmarks;
    window.HireAILoadSkillGapBenchmarks = () => {
        syncResumeDropdown();
        loadExtractionHistory();
        if (typeof origLoader === 'function') origLoader();
        if (typeof window.HireAIRefreshGapSelectors === 'function') window.HireAIRefreshGapSelectors();
    };
})();

/* ══════════════════════════════════════════════════
   10D. SKILL GAP ANALYSIS — PHASE 3 DETERMINISTIC GAP REPORT
══════════════════════════════════════════════════ */
(function initSkillGapPhase3() {
    const candSel        = document.getElementById('sg-gap-candidate-select');
    const roleSel        = document.getElementById('sg-gap-role-select');
    const senSel         = document.getElementById('sg-gap-seniority-select');
    const analyzeBtn     = document.getElementById('sg-analyze-btn');
    const errBox         = document.getElementById('sg-gap-error-box');
    const errText        = document.getElementById('sg-gap-error-text');
    const loadingBox     = document.getElementById('sg-gap-loading');
    const emptyBox       = document.getElementById('sg-gap-empty');
    const resultsBox     = document.getElementById('sg-gap-results');
    const honestyBanner  = document.getElementById('sg-gap-honesty-banner');
    const aiBox          = document.getElementById('sg-gap-ai-box');
    const tbody          = document.getElementById('sg-gap-table-body');
    const addWrap        = document.getElementById('sg-gap-additional-wrap');
    const addChips       = document.getElementById('sg-gap-additional-chips');

    if (!candSel || !roleSel || !analyzeBtn || !tbody) return;

    let isAnalyzing = false;

    function showErr(msg) {
        if (errText) errText.textContent = msg;
        errBox?.classList.remove('hidden');
    }

    function clearErr() {
        errBox?.classList.add('hidden');
    }

    async function refreshGapSelectors() {
        try {
            const [rExt, rRoles] = await Promise.all([
                fetch('/api/skill-gap/extractions'),
                fetch('/api/skill-gap/roles'),
            ]);
            const dExt = await rExt.json();
            const dRoles = await rRoles.json();

            if (rExt.ok && dExt.success && Array.isArray(dExt.extractions)) {
                const seen = new Set();
                const uniqueCands = [];
                dExt.extractions.forEach(item => {
                    if (!seen.has(item.candidate_id)) {
                        seen.add(item.candidate_id);
                        uniqueCands.push(item);
                    }
                });
                const prev = candSel.value;
                candSel.innerHTML = uniqueCands.length
                    ? uniqueCands.map(c => `<option value="${escapeHtml(c.candidate_id)}">${escapeHtml(c.candidate_id)} (${escapeHtml(c.source_filename || 'resume')})</option>`).join('')
                    : `<option value="">Extract a resume first…</option>`;
                if (prev && uniqueCands.some(c => c.candidate_id === prev)) candSel.value = prev;
            }

            if (rRoles.ok && dRoles.success && Array.isArray(dRoles.roles)) {
                const activeRoles = dRoles.roles.filter(r => !r.is_custom && r.benchmarks_available);
                const prevR = roleSel.value;
                roleSel.innerHTML = activeRoles.map(r =>
                    `<option value="${escapeHtml(r.role_id)}">${escapeHtml(r.role_name)}</option>`
                ).join('');
                if (prevR && activeRoles.some(r => r.role_id === prevR)) roleSel.value = prevR;
                else if (activeRoles.some(r => r.role_id === 'ai_engineer')) roleSel.value = 'ai_engineer';
            }
        } catch {}
    }

    function severityClass(sev) {
        const s = String(sev || '').toLowerCase();
        if (s === 'meets') return 'sg-sev-meets';
        if (s === 'low') return 'sg-sev-low';
        if (s === 'moderate') return 'sg-sev-moderate';
        if (s === 'critical') return 'sg-sev-critical';
        if (s.includes('missing')) return 'sg-sev-missing';
        return 'sg-sev-assess';
    }

    function renderGapReport(report) {
        if (!report) return;
        const setText = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = v; };
        const hasScore = report.overall_verified_match_pct !== null && report.overall_verified_match_pct !== undefined;

        setText('sg-gap-score', hasScore ? `${report.overall_verified_match_pct}%` : 'Not Verified');
        setText('sg-gap-eval-w', `${report.evaluated_weight_pct ?? 0}% of benchmark weight verified`);
        setText('sg-gap-evcov', `${report.evidence_coverage_pct ?? 0}%`);
        setText(
            'sg-gap-counts',
            `${(report.meets_expectations || []).length} / ${(report.low_gaps || []).length} / ${(report.moderate_gaps || []).length} / ${(report.critical_gaps || []).length}`
        );
        setText(
            'sg-gap-unver-counts',
            `${(report.missing_skills || []).length} / ${(report.unverified_skills || []).length}`
        );

        honestyBanner?.classList.toggle('hidden', hasScore);

        if (aiBox) {
            const expl = report.ai_explanation;
            if (expl && (expl.strengths_summary || expl.verified_gaps_summary || (expl.unverified_areas_to_assess || []).length)) {
                setText('sg-gap-ai-strengths', expl.strengths_summary ? `Strengths: ${expl.strengths_summary}` : '');
                setText('sg-gap-ai-gaps', expl.verified_gaps_summary ? `Verified Gaps: ${expl.verified_gaps_summary}` : '');
                const assessEl = document.getElementById('sg-gap-ai-assess');
                if (assessEl) {
                    const areas = expl.unverified_areas_to_assess || [];
                    assessEl.innerHTML = areas.length
                        ? `<div class="ai-chip-wrap">${areas.map(a => `<span class="ai-chip ai-chip-violet">Assess: ${escapeHtml(a)}</span>`).join('')}</div>`
                        : '';
                }
                setText('sg-gap-ai-note', expl.role_relevance_notes || '');
                aiBox.classList.remove('hidden');
            } else {
                aiBox.classList.add('hidden');
            }
        }

        const rows = Array.isArray(report.skill_comparison) ? report.skill_comparison : [];
        tbody.innerHTML = rows.map(r => {
            const candTxt = r.candidate_proficiency !== null && r.candidate_proficiency !== undefined
                ? `${r.candidate_proficiency}/5 (${escapeHtml(r.candidate_proficiency_label || '')})`
                : `<span class="sg-orig-term">Not verified</span>`;
            const gapTxt = r.gap !== null && r.gap !== undefined ? String(r.gap) : '—';
            const evHtml = r.evidence_text
                ? `<div class="sg-ev-snippet">${escapeHtml(r.evidence_text)}${r.source_location ? `<div><span class="sg-ev-loc">${escapeHtml(r.source_location)}</span></div>` : ''}</div>`
                : `<span class="sg-orig-term">${escapeHtml(r.assessment_source || 'No evidence')}</span>`;
            return `
                <tr>
                    <td><strong>${escapeHtml(r.skill_name)}</strong>${r.candidate_original_skill && r.candidate_original_skill.toLowerCase() !== r.skill_name.toLowerCase() ? `<span class="sg-orig-term">From: "${escapeHtml(r.candidate_original_skill)}" (${escapeHtml(r.match_type)})</span>` : ''}</td>
                    <td><span class="soft-tag ${r.skill_type === 'Must Have' ? 'tag-violet' : 'tag-blue'}">${escapeHtml(r.skill_type)}</span><span class="sg-orig-term">${Number(r.weight_pct).toFixed(1)}% wt</span></td>
                    <td>${r.required_proficiency}/5</td>
                    <td>${candTxt}</td>
                    <td>${escapeHtml(r.evidence_state)}</td>
                    <td><span class="sg-weight-mono">${gapTxt}</span></td>
                    <td><span class="sg-sev-pill ${severityClass(r.severity)}">${escapeHtml(r.severity)}</span></td>
                    <td>${evHtml}</td>
                </tr>
            `;
        }).join('') || `<tr><td colspan="8" class="table-empty">No benchmark skills available.</td></tr>`;

        const addSkills = Array.isArray(report.additional_candidate_skills) ? report.additional_candidate_skills : [];
        if (addWrap && addChips) {
            if (addSkills.length) {
                addChips.innerHTML = addSkills.map(a => `<span class="ai-chip">${escapeHtml(a.skill_name)}</span>`).join('');
                addWrap.classList.remove('hidden');
            } else {
                addWrap.classList.add('hidden');
            }
        }

        emptyBox?.classList.add('hidden');
        resultsBox?.classList.remove('hidden');
    }

    analyzeBtn.addEventListener('click', async () => {
        if (isAnalyzing) return;
        clearErr();
        const cid = candSel.value;
        const rid = roleSel.value;
        const sen = senSel.value;
        if (!cid) {
            showErr('Please extract a candidate resume in Phase 2 first.');
            return;
        }
        if (!rid) {
            showErr('Please select a target job role.');
            return;
        }

        isAnalyzing = true;
        analyzeBtn.disabled = true;
        analyzeBtn.querySelector('.sg-an-label')?.classList.add('hidden');
        analyzeBtn.querySelector('.sg-an-loader')?.classList.remove('hidden');
        emptyBox?.classList.add('hidden');
        resultsBox?.classList.add('hidden');
        loadingBox?.classList.remove('hidden');

        try {
            const res = await fetch('/api/skill-gap/analyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    candidate_id: cid,
                    role_id: rid,
                    seniority: sen,
                    include_ai_explanation: true,
                }),
            });
            const data = await res.json();
            if (!res.ok || !data.success || !data.report) {
                showErr(data?.error || 'Unable to complete skill gap analysis.');
                emptyBox?.classList.remove('hidden');
                return;
            }
            renderGapReport(data.report);
            showToast(
                data.overall_verified_match_pct !== null
                    ? `Gap analysis complete (${data.overall_verified_match_pct}% verified match)`
                    : `Evidence coverage: ${data.evidence_coverage_pct}% (awaiting verified proficiency)`,
                'success'
            );
        } catch {
            showErr('Network error calling /api/skill-gap/analyze.');
            emptyBox?.classList.remove('hidden');
        } finally {
            isAnalyzing = false;
            analyzeBtn.disabled = false;
            analyzeBtn.querySelector('.sg-an-label')?.classList.remove('hidden');
            analyzeBtn.querySelector('.sg-an-loader')?.classList.add('hidden');
            loadingBox?.classList.add('hidden');
        }
    });

    window.HireAIRefreshGapSelectors = refreshGapSelectors;
})();

/* ══════════════════════════════════════════════════
   11. BOOTSTRAP
══════════════════════════════════════════════════ */
initCharts();
syncAllViews();
updateFormProgress();
updateStrengthPreview();
