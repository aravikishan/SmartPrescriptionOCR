/**
 * Smart Prescription OCR - SPA Frontend Application
 *
 * Client-side routing with hash-based navigation.
 * Views: Dashboard, Upload, Prescription Detail, History
 */

// ---- Utility Functions ------------------------------------------------

const API_BASE = '/api';

async function apiGet(path) {
    const resp = await fetch(`${API_BASE}${path}`);
    if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: resp.statusText }));
        throw new Error(err.detail || 'Request failed');
    }
    return resp.json();
}

async function apiPost(path, body, isFormData = false) {
    const opts = { method: 'POST' };
    if (isFormData) {
        opts.body = body;
    } else {
        opts.headers = { 'Content-Type': 'application/json' };
        opts.body = JSON.stringify(body);
    }
    const resp = await fetch(`${API_BASE}${path}`, opts);
    if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: resp.statusText }));
        throw new Error(err.detail || 'Request failed');
    }
    return resp.json();
}

async function apiPut(path, body) {
    const resp = await fetch(`${API_BASE}${path}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
    });
    if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: resp.statusText }));
        throw new Error(err.detail || 'Request failed');
    }
    return resp.json();
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

function confidenceBadge(score) {
    if (score >= 0.85) return '<span class="badge badge-high">High</span>';
    if (score >= 0.55) return '<span class="badge badge-medium">Medium</span>';
    return '<span class="badge badge-low">Low</span>';
}

function confidenceBar(score) {
    const pct = Math.round(score * 100);
    let cls = 'low';
    if (score >= 0.85) cls = 'high';
    else if (score >= 0.55) cls = 'medium';
    return `<div class="confidence-bar"><div class="fill ${cls}" style="width:${pct}%"></div></div>`;
}

function statusBadge(status) {
    return `<span class="badge badge-${status}">${status}</span>`;
}

function formatDate(dt) {
    if (!dt) return '-';
    const d = new Date(dt);
    return d.toLocaleDateString() + ' ' + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// ---- Router -----------------------------------------------------------

const routes = {
    '/': renderDashboard,
    '/upload': renderUpload,
    '/history': renderHistory,
};

function getRoute() {
    const hash = window.location.hash.slice(1) || '/';
    return hash;
}

function navigate(path) {
    window.location.hash = '#' + path;
}

async function handleRoute() {
    const path = getRoute();
    const main = document.getElementById('main-content');

    // Update active nav link
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.toggle('active', link.dataset.route === path ||
            (path.startsWith('/prescription/') && link.dataset.route === '/history'));
    });

    // Match exact routes first
    if (routes[path]) {
        await routes[path](main);
        return;
    }

    // Match /prescription/:id pattern
    const prescMatch = path.match(/^\/prescription\/(\d+)$/);
    if (prescMatch) {
        await renderPrescriptionDetail(main, parseInt(prescMatch[1]));
        return;
    }

    // 404
    main.innerHTML = `
        <div class="empty-state">
            <div class="empty-icon">&#x1F50D;</div>
            <h3>Page Not Found</h3>
            <p>The page you're looking for doesn't exist.</p>
            <button class="btn btn-primary" onclick="navigate('/')">Go to Dashboard</button>
        </div>`;
}

window.addEventListener('hashchange', handleRoute);
window.addEventListener('DOMContentLoaded', handleRoute);

// ---- Dashboard View ---------------------------------------------------

async function renderDashboard(container) {
    container.innerHTML = '<div class="loading-overlay"><span class="spinner"></span> Loading dashboard...</div>';
    try {
        const [stats, recent] = await Promise.all([
            apiGet('/stats'),
            apiGet('/prescriptions?limit=5'),
        ]);
        container.innerHTML = `
            <h1 style="margin-bottom:1.5rem;font-size:1.5rem;color:var(--gray-900)">Dashboard</h1>

            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-value">${stats.total_prescriptions}</div>
                    <div class="stat-label">Total Prescriptions</div>
                </div>
                <div class="stat-card success">
                    <div class="stat-value">${stats.by_status.approved}</div>
                    <div class="stat-label">Approved</div>
                </div>
                <div class="stat-card warning">
                    <div class="stat-value">${stats.by_status.draft + stats.by_status.reviewed}</div>
                    <div class="stat-label">Pending Review</div>
                </div>
                <div class="stat-card danger">
                    <div class="stat-value">${stats.by_status.rejected}</div>
                    <div class="stat-label">Rejected</div>
                </div>
                <div class="stat-card info">
                    <div class="stat-value">${stats.total_medications}</div>
                    <div class="stat-label">Total Medications</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">${Math.round(stats.recognition_rate * 100)}%</div>
                    <div class="stat-label">Recognition Rate</div>
                </div>
                <div class="stat-card info">
                    <div class="stat-value">${stats.drug_dictionary_size}</div>
                    <div class="stat-label">Drugs in Dictionary</div>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <h2>Recent Prescriptions</h2>
                    <button class="btn btn-primary btn-sm" onclick="navigate('/upload')">+ Upload New</button>
                </div>
                <div class="table-wrapper">
                    ${renderPrescriptionTable(recent)}
                </div>
            </div>
        `;
    } catch (err) {
        container.innerHTML = `<div class="empty-state"><h3>Error loading dashboard</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
}

function renderPrescriptionTable(items) {
    if (!items || items.length === 0) {
        return `<div class="empty-state"><div class="empty-icon">&#x1F4CB;</div><h3>No prescriptions yet</h3><p>Upload your first prescription to get started.</p></div>`;
    }
    const rows = items.map(item => `
        <tr onclick="navigate('/prescription/${item.id}')" style="cursor:pointer">
            <td>#${item.id}</td>
            <td>${escapeHtml(item.patient_name) || '<em>Unknown</em>'}</td>
            <td>${escapeHtml(item.doctor_name) || '<em>Unknown</em>'}</td>
            <td>${item.medication_count}</td>
            <td>${confidenceBadge(item.overall_confidence)} ${Math.round(item.overall_confidence * 100)}%</td>
            <td>${statusBadge(item.status)}</td>
            <td>${formatDate(item.created_at)}</td>
        </tr>`).join('');
    return `<table><thead><tr><th>ID</th><th>Patient</th><th>Doctor</th><th>Meds</th><th>Confidence</th><th>Status</th><th>Date</th></tr></thead><tbody>${rows}</tbody></table>`;
}

// ---- Upload View ------------------------------------------------------

async function renderUpload(container) {
    container.innerHTML = `
        <h1 style="margin-bottom:1.5rem;font-size:1.5rem;color:var(--gray-900)">Upload Prescription</h1>

        <div class="section-grid">
            <div class="card">
                <div class="card-header"><h3>Paste Prescription Text</h3></div>
                <div class="form-group">
                    <label for="rx-text">Enter or paste the prescription text below:</label>
                    <textarea id="rx-text" class="form-control" placeholder="Dr. John Smith, M.D.&#10;License: MD-12345&#10;Clinic: Springfield Medical Center&#10;&#10;Patient: Jane Doe&#10;Age: 45 years  Gender: Female&#10;&#10;Rx:&#10;1. Amoxicillin 500mg PO TID for 7 days&#10;2. Ibuprofen 400mg PO BID PRN for pain&#10;3. Omeprazole 20mg PO QD for 14 days&#10;&#10;Notes: Take with food. Follow up in 2 weeks."></textarea>
                </div>
                <button id="btn-parse" class="btn btn-primary btn-lg" onclick="submitText()">Parse Prescription</button>
            </div>

            <div class="card">
                <div class="card-header"><h3>Upload Text File</h3></div>
                <div class="upload-zone" id="upload-zone" onclick="document.getElementById('file-input').click()">
                    <div class="upload-icon">&#x1F4C4;</div>
                    <div class="upload-text">Click or drag a .txt file here</div>
                    <div class="upload-hint">Max 5MB, plain text files only</div>
                    <input type="file" id="file-input" accept=".txt" onchange="handleFileSelect(event)">
                </div>
                <div id="file-info" style="display:none;margin-top:0.5rem;font-size:0.85rem;color:var(--gray-600)"></div>
                <button id="btn-upload" class="btn btn-primary btn-lg" style="margin-top:1rem;display:none" onclick="submitFile()">Upload & Parse</button>
            </div>
        </div>

        <div id="parse-result" style="margin-top:2rem"></div>
    `;

    // Drag and drop
    const zone = document.getElementById('upload-zone');
    zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('dragover'); });
    zone.addEventListener('dragleave', () => zone.classList.remove('dragover'));
    zone.addEventListener('drop', e => {
        e.preventDefault();
        zone.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            document.getElementById('file-input').files = files;
            handleFileSelect({ target: { files } });
        }
    });
}

let selectedFile = null;

function handleFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;
    if (!file.name.endsWith('.txt')) {
        showToast('Only .txt files are supported', 'error');
        return;
    }
    selectedFile = file;
    document.getElementById('file-info').style.display = 'block';
    document.getElementById('file-info').textContent = `Selected: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
    document.getElementById('btn-upload').style.display = 'inline-flex';
}

async function submitText() {
    const text = document.getElementById('rx-text').value.trim();
    if (!text) { showToast('Please enter prescription text', 'warning'); return; }
    const btn = document.getElementById('btn-parse');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Parsing...';
    try {
        const result = await apiPost('/parse', { raw_text: text });
        showToast('Prescription parsed successfully!', 'success');
        renderParseResult(result);
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = 'Parse Prescription';
    }
}

async function submitFile() {
    if (!selectedFile) { showToast('No file selected', 'warning'); return; }
    const btn = document.getElementById('btn-upload');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Uploading...';
    try {
        const formData = new FormData();
        formData.append('file', selectedFile);
        const result = await apiPost('/upload', formData, true);
        showToast('File uploaded and parsed!', 'success');
        renderParseResult(result);
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = 'Upload & Parse';
    }
}

function renderParseResult(result) {
    const container = document.getElementById('parse-result');
    const warnings = result.warnings.length > 0
        ? `<div class="card" style="border-color:var(--warning);margin-bottom:1rem"><div class="card-body" style="padding:1rem"><strong style="color:var(--warning)">Warnings:</strong><ul style="margin:0.5rem 0 0 1rem">${result.warnings.map(w => `<li>${escapeHtml(w)}</li>`).join('')}</ul></div></div>`
        : '';

    container.innerHTML = `
        ${warnings}
        <div class="card">
            <div class="card-header">
                <h2>Parse Results (ID: #${result.prescription_id})</h2>
                <div>
                    ${confidenceBadge(result.overall_confidence)}
                    <span style="margin-left:0.5rem;font-size:0.9rem">${Math.round(result.overall_confidence * 100)}% overall</span>
                </div>
            </div>

            <div class="stats-grid" style="margin-bottom:1rem">
                <div class="stat-card info">
                    <div class="stat-value">${result.parsing_stats.total_medications || 0}</div>
                    <div class="stat-label">Medications Found</div>
                </div>
                <div class="stat-card success">
                    <div class="stat-value">${result.parsing_stats.recognized_drugs || 0}</div>
                    <div class="stat-label">Recognized Drugs</div>
                </div>
                <div class="stat-card warning">
                    <div class="stat-value">${result.parsing_stats.unrecognized_drugs || 0}</div>
                    <div class="stat-label">Unrecognized</div>
                </div>
            </div>

            <div class="btn-group" style="margin-top:1rem">
                <button class="btn btn-primary" onclick="navigate('/prescription/${result.prescription_id}')">View & Edit Details</button>
                <button class="btn btn-outline" onclick="navigate('/upload')">Parse Another</button>
            </div>
        </div>
    `;
}

// ---- Prescription Detail View -----------------------------------------

async function renderPrescriptionDetail(container, id) {
    container.innerHTML = '<div class="loading-overlay"><span class="spinner"></span> Loading prescription...</div>';
    try {
        const [rx, audit] = await Promise.all([
            apiGet(`/prescriptions/${id}`),
            apiGet(`/prescriptions/${id}/audit`),
        ]);

        const doc = rx.doctor_info || {};
        const pat = rx.patient_info || {};
        const meds = rx.medications || [];

        container.innerHTML = `
            <div class="prescription-header">
                <div>
                    <h1 style="font-size:1.5rem;color:var(--gray-900)">Prescription #${rx.id}</h1>
                    <p style="color:var(--gray-500);font-size:0.9rem">Created: ${formatDate(rx.created_at)}</p>
                </div>
                <div class="btn-group">
                    ${rx.status !== 'approved' ? `
                        <button class="btn btn-success" onclick="approvePrescription(${rx.id}, 'approve')">Approve</button>
                        <button class="btn btn-danger" onclick="approvePrescription(${rx.id}, 'reject')">Reject</button>
                    ` : ''}
                    <button class="btn btn-outline" onclick="exportPrescription(${rx.id}, 'json')">Export JSON</button>
                    <button class="btn btn-outline" onclick="exportPrescription(${rx.id}, 'csv')">Export CSV</button>
                </div>
            </div>

            <div style="margin-bottom:1rem">
                ${statusBadge(rx.status)}
                ${confidenceBadge(rx.overall_confidence)}
                <span style="font-size:0.85rem;color:var(--gray-500);margin-left:0.5rem">${Math.round(rx.overall_confidence * 100)}% confidence</span>
                ${confidenceBar(rx.overall_confidence)}
            </div>

            <div class="tabs">
                <button class="tab active" data-tab="details" onclick="switchTab(event, 'details')">Details</button>
                <button class="tab" data-tab="medications" onclick="switchTab(event, 'medications')">Medications (${meds.length})</button>
                <button class="tab" data-tab="raw" onclick="switchTab(event, 'raw')">Raw Text</button>
                <button class="tab" data-tab="audit" onclick="switchTab(event, 'audit')">Audit Log (${audit.length})</button>
            </div>

            <div id="tab-details" class="tab-content active">
                <div class="section-grid">
                    <div class="card">
                        <div class="card-header"><h3>Doctor Information</h3><span>${confidenceBadge(doc.confidence || 0)}</span></div>
                        <div class="info-row"><span class="info-label">Name</span><span class="info-value">${escapeHtml(doc.name) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">License</span><span class="info-value">${escapeHtml(doc.license_number) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Specialization</span><span class="info-value">${escapeHtml(doc.specialization) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Clinic</span><span class="info-value">${escapeHtml(doc.clinic_name) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Address</span><span class="info-value">${escapeHtml(doc.clinic_address) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Phone</span><span class="info-value">${escapeHtml(doc.phone) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Email</span><span class="info-value">${escapeHtml(doc.email) || '-'}</span></div>
                    </div>
                    <div class="card">
                        <div class="card-header"><h3>Patient Information</h3><span>${confidenceBadge(pat.confidence || 0)}</span></div>
                        <div class="info-row"><span class="info-label">Name</span><span class="info-value">${escapeHtml(pat.name) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Age</span><span class="info-value">${pat.age || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Gender</span><span class="info-value">${escapeHtml(pat.gender) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Weight</span><span class="info-value">${pat.weight ? pat.weight + ' kg' : '-'}</span></div>
                        <div class="info-row"><span class="info-label">Allergies</span><span class="info-value">${escapeHtml(pat.allergies) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">MRN</span><span class="info-value">${escapeHtml(pat.medical_record_number) || '-'}</span></div>
                        <div class="info-row"><span class="info-label">Phone</span><span class="info-value">${escapeHtml(pat.phone) || '-'}</span></div>
                    </div>
                </div>
                ${rx.notes ? `<div class="card"><div class="card-header"><h3>Notes</h3></div><p style="color:var(--gray-600);font-size:0.9rem">${escapeHtml(rx.notes)}</p></div>` : ''}
            </div>

            <div id="tab-medications" class="tab-content">
                <div class="card">
                    <div class="card-header"><h3>Medications</h3></div>
                    ${meds.length > 0 ? renderMedicationsList(meds) : '<div class="empty-state"><p>No medications parsed</p></div>'}
                </div>
            </div>

            <div id="tab-raw" class="tab-content">
                <div class="card">
                    <div class="card-header"><h3>Raw Prescription Text</h3></div>
                    <div class="raw-text-box">${escapeHtml(rx.raw_text)}</div>
                </div>
            </div>

            <div id="tab-audit" class="tab-content">
                <div class="card">
                    <div class="card-header"><h3>Audit Trail</h3></div>
                    ${audit.length > 0 ? renderAuditLog(audit) : '<div class="empty-state"><p>No audit entries</p></div>'}
                </div>
            </div>
        `;
    } catch (err) {
        container.innerHTML = `<div class="empty-state"><h3>Error</h3><p>${escapeHtml(err.message)}</p><button class="btn btn-primary" onclick="navigate('/history')">Back to History</button></div>`;
    }
}

function renderMedicationsList(meds) {
    return meds.map((med, i) => `
        <div class="med-card">
            <div>
                <div class="drug-name">${escapeHtml(med.drug_name)}${med.is_recognized ? ' &#x2705;' : ' &#x2753;'}</div>
                <div class="drug-category">${escapeHtml(med.category) || 'Uncategorized'}</div>
                ${med.drug_name_matched && med.drug_name_matched !== med.drug_name ? `<div style="font-size:0.75rem;color:var(--gray-400)">Matched: ${escapeHtml(med.drug_name_matched)}</div>` : ''}
            </div>
            <div>
                <div style="font-size:0.8rem;color:var(--gray-500)">Strength</div>
                <div>${med.strength || '-'} ${med.strength_unit || ''}</div>
            </div>
            <div>
                <div style="font-size:0.8rem;color:var(--gray-500)">Route</div>
                <div>${escapeHtml(med.route) || '-'}</div>
            </div>
            <div>
                <div style="font-size:0.8rem;color:var(--gray-500)">Frequency</div>
                <div>${escapeHtml(med.frequency) || '-'}</div>
            </div>
            <div>
                <div style="font-size:0.8rem;color:var(--gray-500)">Duration</div>
                <div>${escapeHtml(med.duration) || '-'}</div>
            </div>
            <div>
                ${confidenceBadge(med.confidence)}
                ${confidenceBar(med.confidence)}
            </div>
        </div>
    `).join('');
}

function renderAuditLog(logs) {
    return logs.map(log => `
        <div class="audit-entry">
            <span class="audit-time">${formatDate(log.created_at)}</span>
            <span class="audit-action">${escapeHtml(log.action)}</span>
            <span class="audit-details">${escapeHtml(log.details || '')}${log.field_name ? ` (${escapeHtml(log.field_name)})` : ''}</span>
        </div>
    `).join('');
}

function switchTab(event, tabId) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    event.target.classList.add('active');
    document.getElementById('tab-' + tabId).classList.add('active');
}

async function approvePrescription(id, action) {
    if (!confirm(`Are you sure you want to ${action} this prescription?`)) return;
    try {
        await apiPut(`/prescriptions/${id}/approve?action=${action}&approved_by=pharmacist`, {});
        showToast(`Prescription ${action}d!`, action === 'approve' ? 'success' : 'warning');
        handleRoute();  // Re-render
    } catch (err) {
        showToast(err.message, 'error');
    }
}

async function exportPrescription(id, fmt) {
    try {
        const result = await apiGet(`/export/${id}/${fmt}`);
        // Download the file
        const blob = new Blob([result.data], { type: fmt === 'json' ? 'application/json' : 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = result.filename;
        a.click();
        URL.revokeObjectURL(url);
        showToast(`Exported as ${fmt.toUpperCase()}`, 'success');
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// ---- History View -----------------------------------------------------

async function renderHistory(container) {
    container.innerHTML = '<div class="loading-overlay"><span class="spinner"></span> Loading history...</div>';
    try {
        const items = await apiGet('/prescriptions?limit=100');
        container.innerHTML = `
            <h1 style="margin-bottom:1.5rem;font-size:1.5rem;color:var(--gray-900)">Prescription History</h1>

            <div class="card" style="margin-bottom:1rem">
                <div style="display:flex;gap:0.75rem;flex-wrap:wrap;align-items:center">
                    <label style="font-weight:500;font-size:0.9rem;color:var(--gray-700)">Filter:</label>
                    <button class="btn btn-sm btn-outline filter-btn active" data-status="" onclick="filterHistory(event, '')">All (${items.length})</button>
                    <button class="btn btn-sm btn-outline filter-btn" data-status="draft" onclick="filterHistory(event, 'draft')">Draft</button>
                    <button class="btn btn-sm btn-outline filter-btn" data-status="reviewed" onclick="filterHistory(event, 'reviewed')">Reviewed</button>
                    <button class="btn btn-sm btn-outline filter-btn" data-status="approved" onclick="filterHistory(event, 'approved')">Approved</button>
                    <button class="btn btn-sm btn-outline filter-btn" data-status="rejected" onclick="filterHistory(event, 'rejected')">Rejected</button>
                </div>
            </div>

            <div class="card">
                <div class="table-wrapper" id="history-table">
                    ${renderPrescriptionTable(items)}
                </div>
            </div>
        `;
        window._allHistoryItems = items;
    } catch (err) {
        container.innerHTML = `<div class="empty-state"><h3>Error</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
}

function filterHistory(event, status) {
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    event.target.classList.add('active');
    const items = window._allHistoryItems || [];
    const filtered = status ? items.filter(i => i.status === status) : items;
    document.getElementById('history-table').innerHTML = renderPrescriptionTable(filtered);
}
