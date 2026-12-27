const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const MESSAGES = [
  "Consulting the stars...",
  "Checking your questionable decisions...",
  "Calculating your financial destiny...",
  "Negotiating with the universe...",
  "Your future is ready.",
];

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

function forecast(card = "card-1.jpg") {
  return {
    theme: "predictions",
    headline: "YOUR 2027 FORECAST",
    photo_url: "/api/photos/predictions/original.jpg",
    card_url: `/api/predictions/cards/${card}`,
    personality_title: "The Chaotic Millionaire",
    prediction: "You will make a financially irresponsible decision that somehow changes your life for the better.",
    prediction_id: "money-14",
    scores: { love: 82, money: 94, luck: 63, drama: 99 },
    attributes: {
      lucky_number: 69,
      lucky_month: "September",
      lucky_colour: "Gold",
      biggest_threat: "Your online shopping cart",
    },
    selected_attributes: [
      { key: "lucky_number", label: "Lucky number", value: 69 },
      { key: "lucky_month", label: "Lucky month", value: "September" },
      { key: "lucky_colour", label: "Lucky colour", value: "Gold" },
      { key: "biggest_threat", label: "Biggest threat", value: "Your online shopping cart" },
    ],
    reveal: { messages: MESSAGES, duration_seconds: 2.5 },
  };
}

function modeState(state, result = null) {
  const mode = state === "attract" ? null : { id: "predictions", name: "2027 Predictions" };
  return {
    state,
    mode,
    result,
    instructions: state === "intro" ? {
      tagline: "What does 2027 hold for you?",
      prompt: "Look into the camera.",
      details: "The universe has something to tell you.",
      reveal_messages: MESSAGES,
      reveal_duration_seconds: 2.5,
    } : null,
    completed_captures: state === "result" ? 1 : 0,
    capture_count: mode ? 1 : null,
    countdown_remaining: state === "countdown" ? 3 : null,
    selected_frame_id: null,
    frames: [],
    modes: mode ? [mode] : [],
  };
}

async function createHarness() {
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
  let currentState = modeState("attract");
  let intervalCallback;
  let now = 0;
  const requests = [];
  const sandbox = {
    document,
    Date: { now: () => now },
    fetch: async (url, options = {}) => {
      requests.push({ url, options });
      return { json: async () => currentState };
    },
    setInterval: (callback) => {
      intervalCallback = callback;
      return 1;
    },
  };
  vm.createContext(sandbox);
  for (const filename of ["predictions.js", "app.js"]) {
    const source = fs.readFileSync(
      path.join(__dirname, "../photobooth/ui/static", filename),
      "utf8",
    );
    vm.runInContext(source, sandbox, { filename });
  }
  await new Promise((resolve) => setImmediate(resolve));

  return {
    elements,
    requests,
    setNow(value) {
      now = value;
    },
    async render(state) {
      currentState = state;
      await intervalCallback();
    },
    currentState() {
      return currentState;
    },
    bodyClass() {
      return document.body.className;
    },
  };
}

test("predictions intro, countdown, timed reveal, result, and reset preserve preview rules", async () => {
  const harness = await createHarness();
  const { elements } = harness;

  await harness.render(modeState("intro"));
  assert.match(elements.screen.innerHTML, /What does 2027 hold for you\?/);
  assert.match(elements.screen.innerHTML, /Look into the camera\./);
  assert.match(elements.screen.innerHTML, /The universe has something to tell you\./);
  assert.match(elements.screen.innerHTML, /Consult the universe/);
  assert.match(elements.screen.innerHTML, /prediction-crystal/);
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements.preview.getAttribute("src"), null);
  assert.equal(harness.bodyClass(), "theme-predictions");

  await harness.render(modeState("countdown"));
  assert.match(elements.screen.innerHTML, /The stars are aligning/);
  assert.match(elements.screen.innerHTML, /Look into the camera/);
  assert.equal(elements.count.textContent, "3");
  assert.equal(elements.preview.hidden, false);
  assert.equal(elements.preview.getAttribute("src"), "/video_feed");

  harness.setNow(1000);
  const resultState = modeState("result", forecast());
  await harness.render(resultState);
  assert.match(elements.screen.innerHTML, /Consulting the stars\.\.\./);
  assert.doesNotMatch(elements.screen.innerHTML, /The Chaotic Millionaire/);
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements.preview.getAttribute("src"), null);
  assert.equal(harness.currentState().state, "result");

  const firstMessageHtml = elements.screen.innerHTML;
  harness.setNow(1400);
  await harness.render(resultState);
  assert.equal(elements.screen.innerHTML, firstMessageHtml, "polling must not restart or rebuild the reveal");

  const expectedMessages = [
    [1500, "Checking your questionable decisions..."],
    [2000, "Calculating your financial destiny..."],
    [2500, "Negotiating with the universe..."],
    [3000, "Your future is ready."],
  ];
  for (const [time, message] of expectedMessages) {
    harness.setNow(time);
    await harness.render(resultState);
    assert.ok(elements.screen.innerHTML.includes(message), `missing message at ${time}ms: ${message}`);
    assert.doesNotMatch(elements.screen.innerHTML, /The Chaotic Millionaire/);
    assert.equal(elements.preview.hidden, true);
    assert.equal(harness.currentState().state, "result");
  }

  harness.setNow(3500);
  await harness.render(resultState);
  assert.match(elements.screen.innerHTML, /The Chaotic Millionaire/);
  assert.match(elements.screen.innerHTML, /YOUR 2027 FORECAST/);
  assert.ok(elements.screen.innerHTML.includes('src="/api/predictions/cards/card-1.jpg"'));
  assert.ok(elements.screen.innerHTML.includes("Your online shopping cart"));
  assert.ok(elements.screen.innerHTML.includes("September"));
  assert.equal((elements.screen.innerHTML.match(/role="progressbar"/g) || []).length, 4);
  assert.match(elements.screen.innerHTML, /aria-valuenow="94"/);
  assert.match(elements.screen.innerHTML, /--score: 94%/);
  assert.match(elements.screen.innerHTML, /prediction-score-fill money/);
  assert.match(elements.screen.innerHTML, /Save fortune card/);
  assert.match(elements.screen.innerHTML, /download/);
  assert.match(elements.screen.innerHTML, />Done</);
  assert.match(elements.screen.innerHTML, /Auto-resets for the next guest/);
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements.preview.getAttribute("src"), null);
  assert.ok(harness.requests.every((request) => request.url === "/api/state"));
  assert.ok(harness.requests.every((request) => !request.options.method));

  await harness.render(modeState("attract"));
  assert.match(elements.screen.innerHTML, /LIBERTY CITY/);
  assert.equal(elements.preview.hidden, true);

  harness.setNow(4000);
  await harness.render(modeState("result", forecast("card-2.jpg")));
  assert.match(elements.screen.innerHTML, /Consulting the stars\.\.\./);
  assert.doesNotMatch(elements.screen.innerHTML, /The Chaotic Millionaire/);
});

test("backend automatic reset remains authoritative during the client reveal", async () => {
  const harness = await createHarness();
  harness.setNow(500);
  await harness.render(modeState("result", forecast()));
  assert.match(harness.elements.screen.innerHTML, /Consulting the stars/);

  harness.setNow(1000);
  await harness.render(modeState("attract"));
  assert.match(harness.elements.screen.innerHTML, /LIBERTY CITY/);
  assert.doesNotMatch(harness.elements.screen.innerHTML, /Consulting the stars/);
  assert.equal(harness.elements.preview.hidden, true);

  harness.setNow(5000);
  await harness.render(modeState("result", forecast("next-card.jpg")));
  assert.match(harness.elements.screen.innerHTML, /Consulting the stars/);
  assert.doesNotMatch(harness.elements.screen.innerHTML, /The Chaotic Millionaire/);
});

test("the predictions module remains inert for the original classic mode", async () => {
  const harness = await createHarness();
  const mode = { id: "photoboot-classic", name: "Classic Photo Booth" };
  const base = {
    mode,
    modes: [mode],
    selected_frame_id: null,
    frames: [],
    capture_count: 3,
  };

  await harness.render({
    ...base,
    state: "intro",
    instructions: { tagline: "Three photos", details: "Get ready" },
    result: null,
    completed_captures: 0,
    countdown_remaining: null,
  });
  assert.match(harness.elements.screen.innerHTML, /Start countdown/);
  assert.doesNotMatch(harness.elements.screen.innerHTML, /predictions-panel/);
  assert.equal(harness.elements.preview.hidden, true);

  await harness.render({
    ...base,
    state: "countdown",
    instructions: null,
    result: null,
    completed_captures: 0,
    countdown_remaining: 3,
  });
  assert.match(harness.elements.screen.innerHTML, /Smile for the camera/);
  assert.match(harness.elements.screen.innerHTML, /Photo 1 of 3/);
  assert.equal(harness.elements.preview.hidden, false);

  await harness.render({
    ...base,
    state: "result",
    instructions: null,
    result: {
      headline: "Your photo collage",
      photo_urls: ["/photos/1.jpg", "/photos/2.jpg", "/photos/3.jpg"],
    },
    completed_captures: 3,
    countdown_remaining: null,
  });
  assert.match(harness.elements.screen.innerHTML, /Your photo collage/);
  assert.match(harness.elements.screen.innerHTML, /class="photo-collage"/);
  assert.doesNotMatch(harness.elements.screen.innerHTML, /prediction-reading/);
  assert.equal(harness.elements.preview.hidden, true);
});
