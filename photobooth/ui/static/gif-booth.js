function gifBoothScreen(state) {
  switch (state.state) {
    case "intro":
      return gifIntro(state);
    case "countdown":
      screenEl.innerHTML = `
        <section class="screen countdown gif-viewfinder">
          <p class="gif-cue">${state.challenge}</p>
          <div id="count" class="count gradient-text">${Math.ceil(state.countdown_remaining)}</div>
          <p class="gif-prompt">Get ready</p>
        </section>`;
      break;
    case "recording":
      screenEl.innerHTML = `
        <section class="screen gif-viewfinder">
          <div class="gif-status">
            <span class="gif-rec">REC</span>
            <time id="gif-time">00:00.0</time>
          </div>
          <p class="gif-prompt">Keep moving!</p>
          <progress id="gif-progress" max="${state.recording.duration}" value="0"
            aria-label="Recording progress"></progress>
        </section>`;
      break;
    case "encoding":
      screenEl.innerHTML = `
        <section class="screen gif-stage" role="status">
          <div class="gif-loader"></div>
          <h1>Making your GIF…</h1>
        </section>`;
      break;
    case "result":
      return gifResult(state.result, state.share);
  }
}

function gifIntro(state) {
  const options = state.recording_options;
  const styles = state.instructions.styles.map((style) => `
    <label class="gif-style">
      <input type="radio" name="style" value="${style.id}"
        ${style.id === options.style ? "checked" : ""}>
      <span class="gif-card">
        <span class="gif-demo ${style.id}" aria-hidden="true"><i></i></span>
        <strong>${style.name}</strong>
        <span>${style.description}</span>
      </span>
    </label>`).join("");

  screenEl.innerHTML = `
    <section class="screen gif-stage">
      <form class="gif-form" onsubmit="event.preventDefault(); post('/api/modes/gif-booth/begin', new FormData(this))">
        <h1>GIF Booth</h1>
        <p class="gif-challenge">${state.challenge}</p>
        <div class="gif-styles" role="radiogroup" aria-label="Playback style">${styles}</div>
        <label class="gif-stamp">
          <input type="checkbox" name="stamp" ${options.stamp ? "checked" : ""}>
          Add NYE 2027 stamp
        </label>
        <div class="gif-actions">
          <button type="button" class="link-button" onclick="post('/api/reset')">Back</button>
          <button type="submit" class="big-button">Start countdown</button>
        </div>
        <p class="gif-note">Record for ${state.instructions.duration} seconds after the countdown</p>
      </form>
    </section>`;
}

// Interpolate between booth polls without replacing the live video element.
function updateRecordingClock(recording) {
  const timer = document.getElementById("gif-time");
  const progress = document.getElementById("gif-progress");
  if (!timer || !progress) return;
  const start = performance.now() - recording.elapsed * 1000;
  if (timer.frame) cancelAnimationFrame(timer.frame);
  function tick() {
    if (!timer.isConnected) return;
    const elapsed = Math.min(recording.duration, (performance.now() - start) / 1000);
    progress.value = elapsed;
    timer.textContent = "00:" + elapsed.toFixed(1).padStart(4, "0");
    if (elapsed < recording.duration) timer.frame = requestAnimationFrame(tick);
  }
  tick();
}

function gifResult(result, share) {
  const sharePanel = globalThis.ShareUI ? globalThis.ShareUI.panel(share) : "";
  const content = result.error
    ? `<p class="gif-challenge" role="alert">${result.error}</p>`
    : `<p class="overline">Liberty City &nbsp; / &nbsp; ${result.style_name}</p>
       <div class="gif-playback"><img src="${result.gif_url}" alt="Your looping GIF"></div>`;
  screenEl.innerHTML = `
    <section class="screen result gif-stage gif-result share-result">
      <div class="gif-share-layout result-share-layout">
        <div class="gif-share-main result-share-main">
          ${content}
          <div class="gif-actions gif-secondary-actions">
            <button class="link-button" onclick="post('/api/modes/gif-booth/again')">Record again</button>
          </div>
        </div>
        <div class="result-share-sidebar">
          ${sharePanel}
          <div class="gif-actions">
            <button class="big-button" onclick="post('/api/reset')">Done</button>
          </div>
          <p class="gif-note hint">Auto-resets for the next guest</p>
        </div>
      </div>
    </section>`;
}
