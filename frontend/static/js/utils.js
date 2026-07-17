// frontend/static/js/utils.js
// Utilidades compartidas entre todas las páginas de CineAgent

const API_BASE = '';

// ── Toast notifications ────────────────────────────────────────────────────
function showToast(message, type = 'info', duration = 3500) {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }

  const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span>${icons[type] || ''}</span> ${message}`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(20px)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ── API helper ─────────────────────────────────────────────────────────────
async function apiGet(path, params = {}) {
  const url = new URL(API_BASE + path, window.location.origin);
  Object.entries(params).forEach(([k, v]) => v !== undefined && url.searchParams.set(k, v));
  const r = await fetch(url);
  if (!r.ok) throw new Error(`API error ${r.status}: ${await r.text()}`);
  return r.json();
}

async function apiPost(path, body = {}) {
  const r = await fetch(API_BASE + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`API error ${r.status}: ${await r.text()}`);
  return r.json();
}

// ── Rating stars display ───────────────────────────────────────────────────
function ratingBadge(rating) {
  if (!rating) return '';
  const color = rating >= 8 ? '#10b981' : rating >= 6 ? '#f59e0b' : '#ef4444';
  return `<span style="color:${color}; font-weight:700; font-size:0.75rem">★ ${rating}</span>`;
}

// ── Poster placeholder ─────────────────────────────────────────────────────
function posterOrPlaceholder(posterUrl, title) {
  if (posterUrl) {
    return `<img src="${posterUrl}" alt="${escapeHtml(title)}" 
             style="width:100%;height:100%;object-fit:cover"
             onerror="this.parentElement.innerHTML='🎬'">`;
  }
  return `<span style="font-size:2.5rem">🎬</span>`;
}

// ── Content type badge ─────────────────────────────────────────────────────
function typeBadge(contentType) {
  const map = {
    movie: { label: 'Film', color: '#ef4444' },
    series: { label: 'Serie', color: '#3b82f6' },
    anime: { label: 'Anime', color: '#8b5cf6' },
    miniseries: { label: 'Mini', color: '#06b6d4' },
    documentary: { label: 'Doc', color: '#10b981' },
  };
  const t = map[contentType] || { label: contentType || 'Film', color: '#6b7280' };
  return `<span style="
    background:${t.color}; color:#fff; font-size:0.62rem; font-weight:700;
    padding:2px 6px; border-radius:3px; text-transform:uppercase; letter-spacing:0.05em
  ">${t.label}</span>`;
}

// ── Platform badge ─────────────────────────────────────────────────────────
function platformColor(platform) {
  const map = {
    'Netflix': '#e50914', 'Max': '#002be0', 'Disney+': '#113ccf',
    'Apple TV+': '#555', 'Amazon': '#00a8e0', 'Crunchyroll': '#ff640a',
    'Paramount+': '#0064ff', 'Mubi': '#000',
  };
  return map[platform] || '#6b7280';
}

// ── HTML escape ────────────────────────────────────────────────────────────
function escapeHtml(str) {
  return (str || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ── Relative time ──────────────────────────────────────────────────────────
function relativeTime(dateStr) {
  if (!dateStr) return '—';
  const diff = Date.now() - new Date(dateStr).getTime();
  const min = Math.floor(diff / 60000);
  if (min < 1)   return 'ahora mismo';
  if (min < 60)  return `hace ${min}m`;
  const h = Math.floor(min / 60);
  if (h < 24)    return `hace ${h}h`;
  const d = Math.floor(h / 24);
  return `hace ${d}d`;
}

// ── Debounce ───────────────────────────────────────────────────────────────
function debounce(fn, delay = 300) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), delay); };
}

// ── Render movie/series card ───────────────────────────────────────────────
function renderCard(item, onclick) {
  const clickAttr = onclick ? `onclick="${onclick}"` : '';
  return `
    <div class="card-surface card-hover" ${clickAttr} style="overflow:hidden">
      <div style="aspect-ratio:2/3; background:#0d1117; display:flex; align-items:center;
                  justify-content:center; position:relative; overflow:hidden">
        ${posterOrPlaceholder(item.poster_url, item.title)}
        <div style="position:absolute; top:6px; left:6px">
          ${typeBadge(item.content_type || item.item_type)}
        </div>
        ${item.imdb_rating ? `
          <div style="position:absolute; top:6px; right:6px; background:rgba(0,0,0,0.85);
                       padding:2px 6px; border-radius:4px; font-size:0.72rem; font-weight:700; color:#f59e0b">
            ★ ${item.imdb_rating}
          </div>` : ''}
      </div>
      <div style="padding:0.7rem">
        <div style="font-size:0.83rem; font-weight:600; white-space:nowrap; overflow:hidden;
                    text-overflow:ellipsis; color:#f9fafb">${escapeHtml(item.title)}</div>
        <div style="font-size:0.72rem; color:#6b7280; margin-top:0.2rem; display:flex; gap:0.4rem">
          <span>${item.year || item.year_start || '—'}</span>
          ${item.platform ? `<span>·</span><span style="color:${platformColor(item.platform)}">${item.platform}</span>` : ''}
        </div>
      </div>
    </div>
  `;
}

// ── Expose globals ─────────────────────────────────────────────────────────
window.CineUtils = {
  showToast, apiGet, apiPost,
  ratingBadge, posterOrPlaceholder, typeBadge, platformColor,
  escapeHtml, relativeTime, debounce, renderCard,
};
