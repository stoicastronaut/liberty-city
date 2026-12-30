const screenEl = document.getElementById("screen");
const previewEl = document.getElementById("preview");
const frameOverlayEl = document.getElementById("frame-overlay");
let lastKey = null;
let previousState = null;
let pollPending = false;

async function post(url, body) {
  await fetch(url, { method: "POST", body });
  lastKey = null;
  await poll();
}

async function poll() {
  if (pollPending) return;
  pollPending = true;
  try {
    const res = await fetch("/api/state");
    const state = await res.json();
    render(state);
  } catch (err) {
    lastKey = null;
    previousState = null;
    setPreview(false);
    screenEl.innerHTML =
      '<section class="screen"><p class="error">Backend connection lost. Retrying...</p></section>';
  } finally {
    pollPending = false;
  }
}

function render(state) {
  const captureJustCompleted = Boolean(
    previousState &&
      previousState.mode?.id === state.mode?.id &&
      state.completed_captures > previousState.completed_captures,
  );
  const predictionPresentation = globalThis.PredictionsUI
    ? globalThis.PredictionsUI.presentation(state)
    : { active: false };
  const predictionPhase = predictionPresentation.active
    ? `${predictionPresentation.revealed ? "result" : "reveal"}-${predictionPresentation.messageIndex}`
    : null;
  const key = JSON.stringify([
    state.state,
    state.mode,
    state.instructions,
    state.result,
    state.share,
    state.completed_captures,
    state.capture_count,
    state.selected_frame_id,
    state.virtual_background,
    state.background_available,
    state.challenge,
    state.recording_options,
    predictionPhase,
  ]);
  if (key !== lastKey) {
    lastKey = key;
    buildScreen(state, captureJustCompleted, predictionPresentation);
  }
  if (state.state === "countdown") {
    const el = document.getElementById("count");
    if (el) {
      const next = String(Math.max(1, Math.ceil(state.countdown_remaining)));
      if (el.textContent !== next) {
        el.textContent = next;
        el.classList.remove("tick");
        void el.offsetWidth;
        el.classList.add("tick");
      }
    }
  }
  if (state.state === "recording") updateRecordingClock(state.recording);
  previousState = state;
}

function setPreview(visible, frameId = null) {
  previewEl.hidden = !visible;
  if (visible) {
    if (!previewEl.getAttribute("src")) previewEl.src = "/video_feed";
  } else {
    previewEl.removeAttribute("src");
  }

  if (!frameOverlayEl) return;
  const showFrame = visible && Boolean(frameId);
  frameOverlayEl.hidden = !showFrame;
  if (showFrame) {
    const src = `/static/frames/${frameId}.png`;
    if (frameOverlayEl.getAttribute("src") !== src) frameOverlayEl.src = src;
  } else {
    frameOverlayEl.removeAttribute("src");
  }
}

function buildScreen(state, captureJustCompleted = false, predictionPresentation = null) {
  document.body.className = "theme-" + (state.mode ? state.mode.id : "default");
  setPreview(["countdown", "recording"].includes(state.state), state.selected_frame_id);
  if (state.mode?.id === "gif-booth") return gifBoothScreen(state);
  const feedback = captureJustCompleted ? captureFeedbackScreen(state) : "";
  if (state.state === "attract") return attractScreen();
  if (state.state === "mode_select") return modeSelectScreen(state);
  if (state.state === "intro") return introScreen(state);
  if (state.state === "countdown") return countdownScreen(state, feedback);
  if (state.state === "result") {
    return resultScreen(state, feedback, predictionPresentation);
  }
}

function attractScreen() {
  screenEl.innerHTML = `
    <section class="screen attract" onclick="post('/api/start')">
      <p class="overline">Welcome to</p>
      <h1 class="wordmark gradient-text">LIBERTY CITY</h1>
      <div class="divider"><span class="diamond"></span></div>
      <p class="subtitle">Photo Booth</p>
      <p class="tap">Tap anywhere to begin</p>
    </section>`;
}

function modeSelectScreen(state) {
  const cards = state.modes
    .map(
      (m, i) => `
      <button class="mode-card" onclick="post('/api/modes/${m.id}/select')">
        <span class="mode-index">${String(i + 1).padStart(2, "0")}</span>
        <span class="mode-name">${m.name}</span>
        <span class="mode-cta">Tap to play</span>
      </button>`
    )
    .join("");
  screenEl.innerHTML = `
    <section class="screen">
      <p class="overline">Select an experience</p>
      <div class="mode-grid${state.modes.length >= 4 ? " mode-grid-expanded" : ""}">${cards}</div>
    </section>`;
}

function framePicker(state) {
  const frames = state.frames || [];
  if (!frames.length) return "";
  const cards = frames.map((frame) => {
    const preview = state.virtual_background
      ? `/static/backgrounds/${frame.id}-preview.jpg`
      : `/static/frames/${frame.id}.jpg`;
    const selected = frame.id === state.selected_frame_id;
    return `
      <button type="button" class="frame-card${selected ? " selected" : ""}"
        onclick="post('/api/modes/${state.mode.id}/frames/${frame.id}/select')"
        aria-pressed="${selected}">
        <img src="${preview}" alt="${frame.name} frame preview" draggable="false">
        <span>${frame.name}</span>
      </button>`;
  }).join("");
  return `
    <div class="frame-picker">
      ${state.background_available ? `
        <button type="button" class="background-switch" role="switch"
          aria-checked="${state.virtual_background}" aria-label="Virtual background"
          onclick="post('/api/modes/frames/background/${state.virtual_background ? "off" : "on"}')">
          Virtual background <strong>${state.virtual_background ? "On" : "Off"}</strong>
        </button>` : '<p class="frame-picker-label">Choose your frame</p>'}
      <div class="frame-grid" role="group" aria-label="Available frames">${cards}</div>
    </div>`;
}

function introScreen(state) {
  const i = state.instructions || {};
  if (state.mode.id === "predictions" && globalThis.PredictionsUI) {
    screenEl.innerHTML = globalThis.PredictionsUI.introScreen(state);
    return;
  }
  if (state.mode.id === "busted" && typeof bustedIntroScreen === "function") {
    return bustedIntroScreen(state);
  }
  if (state.mode.id === "gta") return gtaIntroScreen(state);
  const picker = framePicker(state);
  screenEl.innerHTML = `
    <section class="screen intro">
      <div class="${picker ? "panel frames-panel" : "panel"}">
        <p class="overline">Now playing</p>
        <h1>${state.mode.name}</h1>
        <p class="tagline gradient-text">${i.tagline || ""}</p>
        <p class="details">${i.details || ""}</p>
        ${picker}
        <div class="actions">
          <button class="big-button" onclick="post('/api/modes/${state.mode.id}/begin')">Start countdown</button>
          <button class="link-button" onclick="post('/api/reset')">Back</button>
        </div>
      </div>
    </section>`;
}

function gtaIntroScreen(state) {
  const { tagline, details } = state.instructions;
  screenEl.innerHTML = `
    <section class="screen intro">
      <div class="panel gta-panel">
        <div class="gta-poster"></div>
        <div class="gta-options">
          <p class="overline">${tagline}</p>
          <h1>${state.mode.name}</h1>
          <p class="details">${details}</p>
          <button class="big-button" onclick="post('/api/modes/gta/begin')">Start countdown</button>
          <button type="button" class="link-button" onclick="post('/api/reset')">Back</button>
        </div>
      </div>
    </section>`;
}

function countdownScreen(state, feedback = "") {
  if (state.mode.id === "predictions" && globalThis.PredictionsUI) {
    screenEl.innerHTML = globalThis.PredictionsUI.countdownScreen(state, feedback);
    return;
  }
  if (state.mode.id === "busted" && typeof bustedCountdownScreen === "function") {
    return bustedCountdownScreen(state, feedback);
  }
  const progress = state.capture_count > 1
    ? `<p class="shot-progress">Photo ${state.completed_captures + 1} of ${state.capture_count}</p>`
    : "";
  screenEl.innerHTML = `
    <section class="screen countdown">
      <p class="overline">Get ready</p>
      ${progress}
      <div id="count" class="count gradient-text">${Math.max(1, Math.ceil(state.countdown_remaining))}</div>
      <p class="hint">Smile for the camera</p>
      ${feedback}
    </section>`;
}

function captureFeedbackScreen(state) {
  const message = state.capture_count > 1
    ? `Photo ${state.completed_captures} of ${state.capture_count} taken!`
    : "Photo taken!";
  return `
    <div class="capture-feedback" role="status" aria-live="assertive">
      <div class="capture-flash"></div>
      <p class="capture-message">${message}</p>
    </div>`;
}

function resultScreen(state, feedback = "", predictionPresentation = null) {
  if (state.mode?.id === "busted" && typeof bustedResultScreen === "function") {
    return bustedResultScreen(state, feedback);
  }
  if (state.mode?.id === "predictions" && globalThis.PredictionsUI) {
    screenEl.innerHTML = globalThis.PredictionsUI.resultScreen(
      state.result,
      predictionPresentation,
      state.share,
    );
    return;
  }
  const share = globalThis.ShareUI ? globalThis.ShareUI.panel(state.share) : "";
  const r = state.result;
  const c = r.character || {};
  if (c.image_url && r.photo_url) {
    if (r.match_url) {
      screenEl.innerHTML = `
        <section class="screen result gta-result gta-result-with-card">
          <div class="gta-result-layout result-share-layout">
            <div class="result-share-main">
              <div class="gta-match-card">
                <img src="${r.match_url}" alt="Your GTA character match card">
              </div>
            </div>
            <div class="gta-result-sidebar result-share-sidebar">
              ${share}
              <button class="big-button" onclick="post('/api/reset')">Done</button>
              <p class="hint">Auto-resets for the next guest</p>
            </div>
          </div>
          ${feedback}
        </section>`;
      return;
    }
    screenEl.innerHTML = `
      <section class="screen result gta-result share-result">
        <div class="gta-result-layout result-share-layout">
          <div class="result-share-main">
            <header>
              <p class="overline">${r.headline}</p>
              <h1 class="character gradient-text">${c.name}</h1>
            </header>
            <div class="match-photos">
              <figure>
                <img src="${r.photo_url}" alt="your photo">
                <figcaption>You</figcaption>
              </figure>
              <figure>
                <img src="${c.image_url}" alt="${c.name}">
                <figcaption>${c.game}</figcaption>
              </figure>
            </div>
            <p class="quote">${c.quote}</p>
          </div>
          <div class="gta-result-sidebar result-share-sidebar">
            ${share}
            <button class="big-button" onclick="post('/api/reset')">Done</button>
            <p class="hint">Auto-resets for the next guest</p>
          </div>
        </div>
        ${feedback}
      </section>`;
    return;
  }
  const photoUrls = r.photo_urls || (r.photo_url ? [r.photo_url] : []);
  const isCollage = photoUrls.length > 1;
  const photos = photoUrls.length === 1
    ? `<div class="photo-frame"><img src="${photoUrls[0]}" alt="your photo"></div>`
    : isCollage
      ? `<div class="photo-collage" aria-label="Your photo collage">${photoUrls.map((url, index) =>
          `<div class="photo-frame"><img src="${url}" alt="photo ${index + 1} of ${photoUrls.length}"></div>`
        ).join("")}</div>`
      : "";
  const character = c.name
    ? `<h1 class="character gradient-text">${c.name}</h1><p class="game">${c.game || ""}</p>`
    : "";
  const frameName = r.frame_name ? `<p class="game">${r.frame_name}</p>` : "";
  const quote = c.quote ? `<p class="quote">&ldquo;${c.quote}&rdquo;</p>` : "";
  screenEl.innerHTML = `
    <section class="screen result share-result${isCollage ? " collage-result" : ""}">
      <div class="result-share-layout">
        <div class="result-share-main">
          <p class="overline">${r.headline || ""}</p>
          ${photos}
          ${frameName}
          ${character}
          ${quote}
        </div>
        <div class="result-share-sidebar">
          ${share}
          <div class="actions">
            <button class="big-button" onclick="post('/api/reset')">Done</button>
          </div>
          <p class="hint">Auto-resets for the next guest</p>
        </div>
      </div>
      ${feedback}
    </section>`;
}

poll();
setInterval(poll, 500);
