/* ── DOM references ─────────────────────────────── */
const form          = document.getElementById('searchForm');
const movieInput    = document.getElementById('movieInput');
const userInput     = document.getElementById('userInput');
const searchBtn     = document.getElementById('searchBtn');
const emptyState    = document.getElementById('emptyState');
const loadingEl     = document.getElementById('loading');
const errorBox      = document.getElementById('errorBox');
const errorMsg      = document.getElementById('errorMsg');
const resultsSection= document.getElementById('resultsSection');
const grid          = document.getElementById('grid');
const resultCount   = document.getElementById('resultCount');

/* ── State helpers ──────────────────────────────── */
function setView(view) {
  emptyState.classList.remove('active');
  loadingEl.classList.remove('active');
  errorBox.classList.remove('active');
  resultsSection.classList.remove('active');

  if (view === 'empty')   emptyState.classList.add('active');
  if (view === 'loading') loadingEl.classList.add('active');
  if (view === 'error')   errorBox.classList.add('active');
  if (view === 'results') resultsSection.classList.add('active');
}

/* ── Genre colour mapping (visual variety) ──────── */
const genreColors = {
  Action:    '#e50914', Adventure: '#ff6b35', Animation: '#f5c518',
  Comedy:    '#4ade80', Crime:     '#a78bfa', Documentary:'#38bdf8',
  Drama:     '#fb7185', Fantasy:   '#c084fc', Horror:    '#f97316',
  Mystery:   '#818cf8', Romance:   '#f472b6', 'Sci-Fi':  '#22d3ee',
  Thriller:  '#fb923c', Western:   '#d97706',
};

function genreTagHTML(genre) {
  const col = genreColors[genre] || '#6b7a99';
  return `<span class="genre-tag" style="color:${col};border-color:${col}22;background:${col}11">${genre}</span>`;
}

/* ── Score bar fill (deferred for animation) ────── */
function animateBar(card, pct) {
  setTimeout(() => {
    const fill = card.querySelector('.score-bar-fill');
    if (fill) fill.style.width = pct + '%';
  }, 120);
}

/* ── Build a single card ────────────────────────── */
function buildCard(movie, index, maxScore) {
  // Normalise score to 0–100 for the bar
  const rawScore = movie.score ?? movie.recommendation_score ?? 0;
  const scorePct = maxScore ? (rawScore / maxScore) * 100 : 0;
  const scoreDisp = rawScore.toFixed(2);

  // Genres
  const genres = Array.isArray(movie.genres)
    ? movie.genres
    : typeof movie.genres === 'string'
        ? movie.genres.split(' ').map(g => g.trim())
        : [];

  // Poster initial letters
  const initials = (movie.title || 'MV').slice(0, 3).toUpperCase();

  const card = document.createElement('div');
  card.className = 'card';
  card.style.animationDelay = `${index * 0.06}s`;

  card.innerHTML = `
    <div class="card-poster">
      <div class="poster-char">${initials}</div>
    </div>
    <div class="card-rank">${index + 1}</div>
    <div class="card-score-chip">
      <span class="star">⭐</span>
      <span class="score-val">${scoreDisp}</span>
    </div>
    <div class="card-body">
      <div class="card-title">${movie.title || 'Unknown Title'}</div>
      <div class="card-genres">
        ${genres.length ? genres.map(genreTagHTML).join('') : '<span class="genre-tag">Unknown</span>'}
      </div>
      <div class="score-bar-wrap">
        <div class="score-bar-track">
          <div class="score-bar-fill" style="width:0%"></div>
        </div>
        <span class="score-label">${scorePct.toFixed(0)}%</span>
      </div>
    </div>
  `;

  animateBar(card, scorePct);
  return card;
}

/* ── Render results ─────────────────────────────── */
function renderResults(movies) {
  grid.innerHTML = '';

  if (!movies || movies.length === 0) {
    showError('No recommendations found for this movie and user combination.');
    return;
  }

  resultCount.textContent = `${movies.length} film${movies.length !== 1 ? 's' : ''}`;
  const maxScore = Math.max(...movies.map(m => m.score || 0));

  movies.forEach((movie, i) => {
  grid.appendChild(buildCard(movie, i, maxScore));
  });
  setView('results');
}

/* ── Show error ─────────────────────────────────── */
function showError(msg) {
  errorMsg.textContent = msg;
  setView('error');
}

/* ── Fetch recommendations ──────────────────────── */
async function fetchRecommendations(userId, movieTitle) {
  const url = `http://127.0.0.1:8000/recommend/${userId}/${encodeURIComponent(movieTitle)}`;

  const response = await fetch(url);

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error(`Movie "${movieTitle}" not found. Try a different title.`);
    }
    throw new Error(`Server error (${response.status}). Please try again.`);
  }

  const data = await response.json();

  // Handle both { recommendations: [...] } and plain array responses
  return Array.isArray(data) ? data : (data.recommendations ?? data.results ?? []);
}

/* ── Form submit ────────────────────────────────── */
form.addEventListener('submit', async (e) => {
  e.preventDefault();

  const movieTitle = movieInput.value.trim();
  const userId     = userInput.value.trim();

  if (!movieTitle || !userId) return;

  setView('loading');
  searchBtn.disabled = true;
  searchBtn.innerHTML = '<span>⏳</span> Loading…';

  try {
    const movies = await fetchRecommendations(userId, movieTitle);
    renderResults(movies);
  } catch (err) {
    showError(err.message || 'Failed to reach the recommendation API. Is the server running?');
  } finally {
    searchBtn.disabled = false;
    searchBtn.innerHTML = '<span>▶</span> Find Films';
  }
});