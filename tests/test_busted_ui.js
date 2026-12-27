const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function element() {
  return {
    innerHTML: "",
    textContent: "",
    hidden: false,
    offsetWidth: 100,
    attributes: {},
    classList: { add() {}, remove() {} },
    getAttribute(name) {
      return this.attributes[name] ?? null;
    },
    setAttribute(name, value) {
      this.attributes[name] = String(value);
    },
    removeAttribute(name) {
      delete this.attributes[name];
    },
    get src() {
      return this.getAttribute("src") ?? "";
    },
    set src(value) {
      this.setAttribute("src", value);
    },
  };
}

test("Busted intro, countdown, and result keep the correct preview and record UI", async () => {
  const elements = {
    screen: element(),
    preview: element(),
    "frame-overlay": element(),
    count: element(),
  };
  const document = {
    body: { className: "" },
    getElementById(id) {
      return elements[id] || null;
    },
  };
  let currentState = {
    state: "attract",
    mode: null,
    result: null,
    completed_captures: 0,
    capture_count: null,
    modes: [],
  };
  let intervalCallback;
  const sandbox = {
    document,
    fetch: async () => ({ json: async () => currentState }),
    setInterval: (callback) => {
      intervalCallback = callback;
      return 1;
    },
  };
  vm.createContext(sandbox);
  for (const filename of ["busted.js", "app.js"]) {
    const source = fs.readFileSync(
      path.join(__dirname, "../photobooth/ui/static", filename),
      "utf8",
    );
    vm.runInContext(source, sandbox, { filename });
  }
  await new Promise((resolve) => setImmediate(resolve));

  async function render(state) {
    currentState = state;
    await intervalCallback();
  }

  const pose = "Pretend you're completely innocent.";
  await render({
    state: "intro",
    mode: { id: "busted", name: "Busted!" },
    instructions: { tagline: "You have the right to remain ridiculous.", details: "One mugshot", pose },
    result: null,
    completed_captures: 0,
    capture_count: 1,
    countdown_remaining: null,
    modes: [],
  });
  assert.equal(document.body.className, "theme-busted");
  assert.match(elements.screen.innerHTML, /BUSTED!/);
  assert.match(elements.screen.innerHTML, /Pretend you&#39;re completely innocent./);
  assert.match(elements.screen.innerHTML, /Start countdown/);
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements.preview.getAttribute("src"), null);

  await render({
    state: "countdown",
    mode: { id: "busted", name: "Busted!" },
    instructions: { pose },
    result: null,
    completed_captures: 0,
    capture_count: 1,
    countdown_remaining: 2.2,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /busted-countdown/);
  assert.match(elements.screen.innerHTML, /Pretend you&#39;re completely innocent./);
  assert.match(elements.screen.innerHTML, /Hold that pose · one photo/);
  assert.equal(elements.preview.hidden, false);
  assert.equal(elements.preview.getAttribute("src"), "/video_feed");

  await render({
    state: "result",
    mode: { id: "busted", name: "Busted!" },
    instructions: null,
    result: {
      theme: "busted",
      case_number: "2027-0042",
      photo_url: "/api/photos/busted/original.jpg",
      record_url: "/api/busted/records/case.jpg",
      wanted_stars: "★★★☆☆",
      bail_formatted: "€69,420",
      crime: "Double-dipping the nachos",
      sentence: "Three mandatory shots of water.",
      pose,
    },
    completed_captures: 1,
    capture_count: 1,
    countdown_remaining: null,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Criminal record/);
  assert.match(elements.screen.innerHTML, /CASE #2027-0042/);
  assert.match(elements.screen.innerHTML, /CHARGES/);
  assert.match(elements.screen.innerHTML, /Double-dipping the nachos/);
  assert.match(elements.screen.innerHTML, /SENTENCE/);
  assert.match(elements.screen.innerHTML, /Three mandatory shots of water./);
  assert.match(elements.screen.innerHTML, /class="busted-stamp"/);
  assert.match(elements.screen.innerHTML, /src="\/api\/photos\/busted\/original.jpg"/);
  assert.match(elements.screen.innerHTML, /href="\/api\/busted\/records\/case.jpg"/);
  assert.match(elements.screen.innerHTML, /src="\/api\/busted\/records\/case.jpg"/);
  assert.match(elements.screen.innerHTML, />Done</);
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements.preview.getAttribute("src"), null);

  await render({
    state: "intro",
    mode: { id: "busted", name: "Busted!" },
    instructions: { pose: "Show us your worst passport face." },
    result: null,
    completed_captures: 0,
    capture_count: 1,
    countdown_remaining: null,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Show us your worst passport face./);
  assert.doesNotMatch(elements.screen.innerHTML, /Pretend you&#39;re completely innocent./);
  assert.equal(elements.preview.hidden, true);
});
