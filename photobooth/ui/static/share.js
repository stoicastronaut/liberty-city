(() => {
  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[character]);
  }

  function panel(share) {
    if (!share || !share.qr_url) return "";
    return `
      <aside class="share-panel" aria-label="Save this photo on your phone">
        <img class="share-qr" src="${escapeHtml(share.qr_url)}" alt="QR code linking to this guest's photo">
        <div class="share-copy">
          <strong>Scan to save</strong>
          <span>Open your photo on your phone</span>
          <small>Phone must be on this Wi-Fi</small>
        </div>
      </aside>`;
  }

  globalThis.ShareUI = Object.freeze({ panel, escapeHtml });
})();
