const issueContainer = document.getElementById('issue-container');
const logConsole = document.getElementById('log-console');
const errorDisplay = document.getElementById('error-display');
const pathInput = document.getElementById('project-path');
const workingPathDisplay = document.getElementById('working-path');
const counts = {
    refs: document.getElementById('count-refs'),
    tex: document.getElementById('count-tex'),
    naming: document.getElementById('count-naming')
};

let allIssues = [];
let currentPlatform = 'maya';
let activeFilter = 'all';

function logMessage(msg, type = 'info') {
    const entry = document.createElement('div');
    entry.className = `log-entry log-${type}`;
    const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    entry.innerHTML = `[${time}] ${msg}`;
    logConsole.prepend(entry);
}

function showError(msg) {
    errorDisplay.innerText = msg;
    errorDisplay.style.display = 'block';
    logMessage(`ERROR: ${msg}`, 'error');
    setTimeout(() => { errorDisplay.style.display = 'none'; }, 5000);
}

function updateCounts() {
    counts.refs.innerText = allIssues.filter(i => i.type === 'Reference').length;
    counts.tex.innerText = allIssues.filter(i => i.type === 'Texture').length;
    counts.naming.innerText = allIssues.filter(i => i.type === 'Naming').length;
}

function renderIssues(filter = activeFilter) {
    activeFilter = filter;
    issueContainer.innerHTML = '';
    
    // Actualizar estados de botones
    document.querySelectorAll('.filter-bar .btn').forEach(btn => {
        if (btn.dataset.filter === activeFilter) {
            btn.style.background = 'var(--primary-maya)';
            btn.style.color = '#000';
        } else {
            btn.style.background = 'rgba(255, 255, 255, 0.1)';
            btn.style.color = '#fff';
        }
    });

    const filtered = activeFilter === 'all' ? allIssues : allIssues.filter(i => i.type === activeFilter);

    if (filtered.length === 0) {
        issueContainer.innerHTML = `<div style="text-align: center; padding: 3rem; color: var(--text-dim);">No issues found in category: ${activeFilter}</div>`;
    } else if (activeFilter === 'Texture') {
        renderGroupedTextures(filtered);
    } else {
        filtered.forEach((issue, index) => renderIssueItem(issue, index));
    }
    updateCounts();
}

function renderIssueItem(issue, index) {
    const item = document.createElement('div');
    item.className = 'issue-item';
    const badgeClass = issue.type === 'Reference' ? 'badge-ref' : (issue.type === 'Texture' ? 'badge-tex' : 'badge-name');
    
    item.innerHTML = `
        <div class="badge ${badgeClass}">${issue.type.toUpperCase()}</div>
        <div style="overflow: hidden;">
            <div class="node-name">${issue.node}</div>
            <div class="node-path">${issue.path}</div>
        </div>
        <div class="suggestion">${issue.suggestion || '—'}</div>
        <div style="text-align: right;">
            <button class="btn btn-ghost" onclick="fixIssue('${issue.node}', '${issue.suggestion || ''}', '${issue.type}', '${issue.path}')">Fix</button>
        </div>
    `;
    issueContainer.appendChild(item);
}

function renderGroupedTextures(textures) {
    const groups = {};
    textures.forEach(t => {
        const folder = t.path.substring(0, Math.max(t.path.lastIndexOf('/'), t.path.lastIndexOf('\\')) + 1) || 'Unknown Folder';
        if (!groups[folder]) groups[folder] = [];
        groups[folder].push(t);
    });

    Object.keys(groups).forEach(folder => {
        const header = document.createElement('div');
        header.className = 'folder-group-header';
        header.innerHTML = `
            <div style="flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                <span class="badge badge-tex">FOLDER</span> ${folder}
            </div>
            <button class="btn btn-primary" style="font-size: 0.7rem; margin-left: 10px;" onclick="batchFixFolder('${folder.replace(/\\/g, '\\\\')}')">Batch Relink</button>
        `;
        issueContainer.appendChild(header);
        groups[folder].forEach((t, idx) => renderIssueItem(t, idx));
    });
}

async function batchFixFolder(oldFolder) {
    const newFolder = prompt(`New folder path:\n${oldFolder}`, oldFolder);
    if (!newFolder) return;
    const related = allIssues.filter(i => i.type === 'Texture' && i.path.includes(oldFolder));
    logMessage(`Batch fixing ${related.length} items...`);
    for (const t of related) {
        const newPath = t.path.replace(oldFolder, newFolder);
        await fixIssue(t.node, newPath, t.type, t.path, true);
    }
}

function getPort(platform) {
    if (platform === 'maya') return 8001;
    if (platform === 'unreal') return 8003; // Actualizado a 8003
    return 8000;
}

async function scan(platform = currentPlatform) {
    currentPlatform = platform;
    const path = pathInput.value;
    if (!path && platform === 'standalone') { showError("Please enter a path."); return; }

    logMessage(`Scanning ${platform}...`, 'info');
    allIssues = [];
    renderIssues();

    const port = getPort(platform);
    // Para Maya/Unreal ignoramos el path si no se provee, escaneando la escena activa
    const url = `http://localhost:${port}/scan?path=${encodeURIComponent(path || 'active')}`;

    try {
        const response = await fetch(url);
        if (!response.ok) throw new Error("Server error");
        allIssues = await response.json();
        logMessage(`Found ${allIssues.length} issues in ${platform}`, 'success');
        renderIssues();
    } catch (err) {
        showError(`Could not connect to ${platform} on port ${port}`);
    }
}

async function fixIssue(node, suggestion, type, oldPath, silent = false) {
    let finalSuggestion = suggestion;
    if (!silent && (type === 'Reference' || type === 'Texture')) {
        const userPath = prompt(`Correct path for ${node}:`, oldPath);
        if (!userPath) return false;
        finalSuggestion = userPath;
    }
    const port = getPort(currentPlatform);
    const url = `http://localhost:${port}/fix?node=${encodeURIComponent(node)}&suggestion=${encodeURIComponent(finalSuggestion)}&type=${type}`;
    try {
        const response = await fetch(url);
        if (response.ok) {
            if (!silent) logMessage(`Fixed: ${node}`, 'success');
            allIssues = allIssues.filter(i => i.node !== node);
            renderIssues();
            return true;
        }
    } catch (err) {
        logMessage(`Failed to fix ${node}`, 'error');
    }
}

async function fixAll() {
    const toFix = allIssues.filter(i => i.suggestion && i.suggestion !== '—');
    logMessage(`Fixing ${toFix.length} issues...`);
    for (const issue of toFix) {
        await fixIssue(issue.node, issue.suggestion, issue.type, issue.path, true);
    }
    renderIssues();
}

// Event Listeners
document.getElementById('scan-maya').addEventListener('click', () => scan('maya'));
document.getElementById('scan-unreal').addEventListener('click', () => scan('unreal'));
document.getElementById('fix-all').addEventListener('click', fixAll);
document.getElementById('refresh-path').addEventListener('click', () => scan());
document.getElementById('clear-log').addEventListener('click', () => logConsole.innerHTML = '');
pathInput.addEventListener('keypress', (e) => { if (e.key === 'Enter') scan(); });

document.querySelectorAll('.filter-bar .btn').forEach(btn => {
    btn.onclick = () => renderIssues(btn.dataset.filter);
});

async function checkConnections() {
    const platforms = [{ port: 8001, dot: document.getElementById('status-maya') }, { port: 8003, dot: document.getElementById('status-unreal') }];
    for (const p of platforms) {
        try { await fetch(`http://localhost:${p.port}/scan?path=ping`); p.dot.classList.add('status-online'); }
        catch { p.dot.classList.remove('status-online'); }
    }
}
setInterval(checkConnections, 3000);
checkConnections();
logMessage("Health Dashboard Ready.");
renderIssues();
