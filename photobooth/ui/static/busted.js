/* Busted! screens are kept separate from the shared booth screens. */

function bustedEscape(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function bustedPose(state) {
  const instructions = state.instructions || {};
  return instructions.pose || instructions.instruction || "Look like you just got caught.";
}

function bustedIntroScreen(state) {
  const instructions = state.instructions || {};
  const pose = bustedPose(state);
  document.getElementById("screen").innerHTML = `
    <section class="screen intro busted-intro">
      <div class="busted-intro-panel">
        <div class="busted-badge" aria-hidden="true">★</div>
        <p class="busted-department">Liberty City Police Department</p>
        <h1 class="busted-title">BUSTED!</h1>
        <p class="busted-subtitle">Party Crimes Division · NYE 2027</p>
        <p class="busted-tagline">${bustedEscape(instructions.tagline || "You have the right to remain ridiculous.")}</p>
        <p class="busted-details">${bustedEscape(instructions.details || "One mugshot. Hold your pose through the countdown.")}</p>
        <div class="busted-pose-card">
          <span>Your instruction</span>
          <strong id="busted-pose">${bustedEscape(pose)}</strong>
        </div>
        <div class="actions busted-actions">
          <button type="button" class="big-button busted-button" onclick="post('/api/modes/busted/begin')">Start countdown</button>
          <button type="button" class="link-button busted-back" onclick="post('/api/reset')">Back</button>
        </div>
      </div>
    </section>`;
}

function bustedCountdownScreen(state, feedback = "") {
  const remaining = Number.isFinite(Number(state.countdown_remaining))
    ? Number(state.countdown_remaining)
    : 3;
  const count = Math.max(1, Math.ceil(remaining));
  document.getElementById("screen").innerHTML = `
    <section class="screen countdown busted-countdown">
      <p class="overline busted-countdown-overline">LCPD · Mugshot sequence</p>
      <p class="busted-countdown-pose">${bustedEscape(bustedPose(state))}</p>
      <div id="count" class="count busted-count">${count}</div>
      <p class="hint busted-countdown-hint">Hold that pose · one photo</p>
      ${feedback}
    </section>`;
}

function bustedResultScreen(state, feedback = "") {
  const record = state.result || {};
  const share = globalThis.ShareUI ? globalThis.ShareUI.panel(state.share) : "";
  const photoUrl = record.photo_url || record.mugshot_url || "";
  const recordUrl = record.record_url || "";
  const caseNumber = record.case_number || "2027-UNKNOWN";
  const wantedStars = record.wanted_stars || "☆☆☆☆☆";
  const bail = record.bail_formatted || `€${Number(record.bail || 0).toLocaleString("en-US")}`;
  const savedLink = recordUrl
    ? `<a class="big-button busted-button busted-record-link" href="${bustedEscape(recordUrl)}" target="_blank" rel="noopener noreferrer"><img class="busted-saved-thumbnail" src="${bustedEscape(recordUrl)}" alt="Complete saved criminal record JPEG"><span>View saved JPEG</span></a>`
    : "";
  const savedActions = savedLink
    ? `<div class="actions busted-actions busted-save-actions">${savedLink}</div>`
    : "";
  const mugshot = photoUrl
    ? `<img class="busted-mugshot-image" src="${bustedEscape(photoUrl)}" alt="Desaturated guest mugshot">`
    : `<div class="busted-mugshot-missing">Mugshot unavailable</div>`;

  document.getElementById("screen").innerHTML = `
    <section class="screen result busted-result">
      <div class="busted-emergency-light busted-light-red" aria-hidden="true"></div>
      <div class="busted-emergency-light busted-light-blue" aria-hidden="true"></div>
      <div class="busted-share-layout result-share-layout">
        <div class="busted-share-main result-share-main">
          <header class="busted-result-header">
            <p>Liberty City Police Department</p>
            <h1>Criminal record</h1>
            <span>Party Crimes Division · NYE 2027</span>
          </header>
          <div class="busted-result-grid">
            <figure class="busted-mugshot-frame">
              <div class="busted-height-lines" aria-hidden="true"></div>
              ${mugshot}
              <figcaption>MUGSHOT · CASE #${bustedEscape(caseNumber)}</figcaption>
            </figure>
            <article class="busted-paper" aria-label="Criminal record details">
              <p class="busted-case">CASE #${bustedEscape(caseNumber)}</p>
              <div class="busted-wanted"><span>WANTED LEVEL</span><strong>${bustedEscape(wantedStars)}</strong></div>
              <div class="busted-bail"><span>BAIL</span><strong>${bustedEscape(bail)}</strong></div>
              <section class="busted-record-section">
                <h2>CHARGES</h2>
                <p>${bustedEscape(record.crime || record.charges || "")}</p>
              </section>
              <section class="busted-record-section">
                <h2>SENTENCE</h2>
                <p>${bustedEscape(record.sentence || "")}</p>
              </section>
              <p class="busted-result-pose">POSE: ${bustedEscape(record.pose || bustedPose(state))}</p>
              <div class="busted-stamp" role="img" aria-label="Busted stamp">BUSTED!</div>
            </article>
          </div>
          ${savedActions}
        </div>
        <div class="result-share-sidebar">
          ${share}
          <div class="actions busted-actions">
            <button type="button" class="big-button busted-button" onclick="post('/api/reset')">Done</button>
          </div>
          <p class="hint busted-auto-reset">Auto-resets for the next guest</p>
        </div>
      </div>
      ${feedback}
    </section>`;
}
