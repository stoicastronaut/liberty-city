(() => {
  const DEFAULT_MESSAGES = [
    "Consulting the stars...",
    "Checking your questionable decisions...",
    "Calculating your financial destiny...",
    "Negotiating with the universe...",
    "Your future is ready.",
  ];
  const DEFAULT_DURATION_MS = 2500;
  let activeResultKey = null;
  let revealStartedAt = 0;

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[character]);
  }

  function revealConfig(result) {
    const reveal = result.reveal || {};
    const messages = Array.isArray(reveal.messages) && reveal.messages.length
      ? reveal.messages
      : DEFAULT_MESSAGES;
    const configuredDuration = Number(reveal.duration_seconds);
    const durationMs = Number.isFinite(configuredDuration) && configuredDuration > 0
      ? configuredDuration * 1000
      : DEFAULT_DURATION_MS;
    return { messages, durationMs };
  }

  function presentation(state, now = Date.now()) {
    if (!state || state.state !== "result" || state.mode?.id !== "predictions") {
      activeResultKey = null;
      return { active: false };
    }

    const result = state.result || {};
    const key = result.card_url || result.prediction_id || JSON.stringify(result);
    if (key !== activeResultKey) {
      activeResultKey = key;
      revealStartedAt = now;
    }

    const { messages, durationMs } = revealConfig(result);
    const elapsed = Math.max(0, now - revealStartedAt);
    const messageDuration = durationMs / messages.length;
    const messageIndex = Math.min(
      messages.length - 1,
      Math.floor(elapsed / messageDuration),
    );
    return {
      active: true,
      key,
      messages,
      durationMs,
      messageIndex,
      revealed: elapsed >= durationMs,
    };
  }

  function crystalBall() {
    return `
      <div class="prediction-crystal" aria-hidden="true">
        <span class="prediction-crystal-star">✦</span>
        <span class="prediction-crystal-moon">☾</span>
      </div>`;
  }

  function introScreen(state) {
    const instructions = state.instructions || {};
    const modeId = encodeURIComponent(state.mode.id);
    return `
      <section class="screen intro predictions-intro">
        <div class="panel predictions-panel">
          <p class="overline">Liberty City celestial readings</p>
          ${crystalBall()}
          <p class="prediction-mode-name">${escapeHtml(state.mode.name)}</p>
          <h1>${escapeHtml(instructions.tagline)}</h1>
          <p class="prediction-prompt">${escapeHtml(instructions.prompt)}</p>
          <p class="details">${escapeHtml(instructions.details)}</p>
          <div class="prediction-constellation" aria-hidden="true">✦ &nbsp; · &nbsp; ☾ &nbsp; · &nbsp; ✦</div>
          <div class="actions">
            <button type="button" class="big-button" onclick="post('/api/modes/${modeId}/begin')">Consult the universe</button>
            <button type="button" class="link-button" onclick="post('/api/reset')">Back</button>
          </div>
        </div>
      </section>`;
  }

  function countdownScreen(state, feedback = "") {
    const count = Math.max(1, Math.ceil(Number(state.countdown_remaining) || 1));
    return `
      <section class="screen countdown predictions-countdown">
        <p class="overline">The stars are aligning</p>
        <div id="count" class="count prediction-count">${count}</div>
        <p class="hint">Look into the camera</p>
        ${feedback}
      </section>`;
  }

  function fortuneScreen(presentation) {
    const message = presentation.messages[presentation.messageIndex];
    const dots = presentation.messages.map((_, index) => `
      <span class="prediction-reveal-dot${index === presentation.messageIndex ? " active" : ""}"></span>
    `).join("");
    return `
      <section class="screen predictions-reveal" aria-label="Reading your fortune">
        ${crystalBall()}
        <p class="overline">Your 2027 forecast</p>
        <p class="prediction-fortune-message" role="status" aria-live="polite" aria-atomic="true">${escapeHtml(message)}</p>
        <div class="prediction-reveal-dots" aria-hidden="true">${dots}</div>
      </section>`;
  }

  function scoreRow(name, value) {
    const numericValue = Math.max(0, Math.min(100, Math.round(Number(value) || 0)));
    const label = name.charAt(0).toUpperCase() + name.slice(1);
    return `
      <div class="prediction-score-row">
        <span class="prediction-score-label">${escapeHtml(label)}</span>
        <div class="prediction-score-track" role="progressbar" aria-label="${escapeHtml(label)} score"
          aria-valuemin="0" aria-valuemax="100" aria-valuenow="${numericValue}">
          <span class="prediction-score-fill ${escapeHtml(name)}" style="--score: ${numericValue}%" aria-hidden="true"></span>
        </div>
        <span class="prediction-score-value">${numericValue}%</span>
      </div>`;
  }

  function revealedScreen(result, share) {
    const sharePanel = globalThis.ShareUI ? globalThis.ShareUI.panel(share) : "";
    const scores = result.scores || {};
    const attributes = (result.selected_attributes || []).map((attribute) => `
      <div class="prediction-attribute">
        <dt>${escapeHtml(attribute.label)}</dt>
        <dd>${escapeHtml(attribute.value)}</dd>
      </div>
    `).join("");
    const cardUrl = result.card_url || result.photo_url || "";
    const download = result.card_url
      ? `<a class="link-button prediction-download" href="${escapeHtml(result.card_url)}" download>Save fortune card</a>`
      : "";
    const downloadActions = download
      ? `<div class="actions predictions-actions predictions-save-actions">${download}</div>`
      : "";

    return `
      <section class="screen result predictions-result">
        <div class="predictions-share-layout result-share-layout">
          <div class="predictions-share-main result-share-main">
            <header class="prediction-result-header">
              <p class="overline">The universe has spoken</p>
              <h1>${escapeHtml(result.headline || "YOUR 2027 FORECAST")}</h1>
              <div class="prediction-constellation" aria-hidden="true">✦ &nbsp; ☾ &nbsp; ✦</div>
            </header>
            <div class="predictions-layout">
              <figure class="prediction-card-frame">
                <img src="${escapeHtml(cardUrl)}" alt="Your photo and personalised 2027 fortune card" draggable="false">
                <figcaption>Your saved celestial forecast</figcaption>
              </figure>
              <div class="prediction-reading">
                <p class="prediction-eyebrow">The universe sees you as</p>
                <h2 class="prediction-personality">${escapeHtml(result.personality_title)}</h2>
                <div class="prediction-scores" aria-label="Your 2027 scores">
                  ${scoreRow("love", scores.love)}
                  ${scoreRow("money", scores.money)}
                  ${scoreRow("luck", scores.luck)}
                  ${scoreRow("drama", scores.drama)}
                </div>
                <blockquote class="prediction-text">${escapeHtml(result.prediction)}</blockquote>
                <dl class="prediction-attributes">${attributes}</dl>
              </div>
            </div>
            ${downloadActions}
          </div>
          <div class="result-share-sidebar">
            ${sharePanel}
            <div class="actions predictions-actions">
              <button type="button" class="big-button" onclick="post('/api/reset')">Done</button>
            </div>
            <p class="hint">Auto-resets for the next guest</p>
          </div>
        </div>
      </section>`;
  }

  function resultScreen(result, currentPresentation, share) {
    if (currentPresentation && currentPresentation.active && !currentPresentation.revealed) {
      return fortuneScreen(currentPresentation);
    }
    return revealedScreen(result, share);
  }

  globalThis.PredictionsUI = Object.freeze({
    introScreen,
    countdownScreen,
    resultScreen,
    presentation,
    escapeHtml,
  });
})();
