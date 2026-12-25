const screenEl = document.getElementById("screen");
const previewEl = document.getElementById("preview");
let lastKey = null;

async function post(url) {
  await fetch(url, { method: "POST" });
  lastKey = null;
  await poll();
}

async function poll() {
  try {
    const res = await fetch("/api/state");
    const state = await res.json();
    render(state);
  } catch (err) {
    lastKey = null;
    setPreview(false);
    screenEl.innerHTML =
      '<section class="screen"><p class="error">Backend connection lost. Retrying...</p></section>';
  }
}

function render(state) {
  const key = JSON.stringify([state.state, state.mode, state.result]);
  if (key !== lastKey) {
    lastKey = key;
    buildScreen(state);
  }
  if (state.state === "countdown") {
    const el = document.getElementById("count");
    if (el) el.textContent = Math.max(1, Math.ceil(state.countdown_remaining));
  }
}

function setPreview(visible) {
  if (visible) {
    previewEl.hidden = false;
    if (!previewEl.getAttribute("src")) previewEl.src = "/video_feed";
  } else {
    previewEl.hidden = true;
    previewEl.removeAttribute("src");
  }
}

function buildScreen(state) {
  document.body.className = "theme-" + (state.mode ? state.mode.id : "default");
  setPreview(state.state === "intro" || state.state === "countdown");
  if (state.state === "attract") return attractScreen();
  if (state.state === "mode_select") return modeSelectScreen(state);
  if (state.state === "intro") return introScreen(state);
  if (state.state === "countdown") return countdownScreen(state);
  if (state.state === "result") return resultScreen(state);
}

function attractScreen() {
  screenEl.innerHTML = `
    <section class="screen attract" onclick="post('/api/start')">
      <h1 class="logo">LIBERTY CITY</h1>
      <h2 class="subtitle">PHOTO BOOTH</h2>
      <p class="tap">Tap anywhere to start</p>
    </section>`;
}

function modeSelectScreen(state) {
  const cards = state.modes
    .map(
      (m) => `
      <button class="mode-card" onclick="post('/api/modes/${m.id}/select')">
        <span class="mode-name">${m.name}</span>
        <span class="mode-cta">Tap to play</span>
      </button>`
    )
    .join("");
  screenEl.innerHTML = `
    <section class="screen">
      <h1>Choose your mode</h1>
      <div class="mode-grid">${cards}</div>
    </section>`;
}

function introScreen(state) {
  const i = state.instructions || {};
  screenEl.innerHTML = `
    <section class="screen intro over-preview">
      <div class="panel">
        <h1>${state.mode.name}</h1>
        <p class="tagline">${i.tagline || ""}</p>
        <p class="details">${i.details || ""}</p>
        <button class="big-button" onclick="post('/api/modes/${state.mode.id}/begin')">Start countdown</button>
        <button class="link-button" onclick="post('/api/reset')">Back</button>
      </div>
    </section>`;
}

function countdownScreen(state) {
  screenEl.innerHTML = `
    <section class="screen countdown over-preview">
      <div id="count" class="count">${Math.max(1, Math.ceil(state.countdown_remaining))}</div>
    </section>`;
}

function resultScreen(state) {
  const r = state.result;
  const c = r.character || {};
  screenEl.innerHTML = `
    <section class="screen result">
      <p class="headline">${r.headline || ""}</p>
      <div class="photo-frame"><img src="${r.photo_url}" alt="your photo"></div>
      <h1 class="character">${c.name || ""}</h1>
      <p class="game">${c.game || ""}</p>
      <p class="quote">&ldquo;${c.quote || ""}&rdquo;</p>
      <button class="big-button" onclick="post('/api/reset')">Done</button>
    </section>`;
}

poll();
setInterval(poll, 500);
