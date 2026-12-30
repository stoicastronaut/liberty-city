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

test("stream and frame overlays render correctly in every mode", async () => {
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
  for (const filename of ["gif-booth.js", "app.js"]) {
    const source = fs.readFileSync(
      path.join(__dirname, "../photobooth/ui/static", filename),
      "utf8",
    );
    vm.runInNewContext(source, sandbox, { filename });
  }
  await new Promise((resolve) => setImmediate(resolve));
  assert.match(elements.screen.innerHTML, /LIBERTY CITY/);

  async function render(state) {
    currentState = state;
    await intervalCallback();
  }

  await render({
    state: "mode_select",
    mode: null,
    result: null,
    completed_captures: 0,
    capture_count: null,
    modes: [
      { id: "gta", name: "Which GTA character are you?" },
      { id: "photoboot-classic", name: "Classic Photo Booth" },
      { id: "frames", name: "Frames" },
      { id: "busted", name: "Busted!" },
      { id: "gif-booth", name: "GIF Booth" },
      { id: "predictions", name: "2027 Predictions" },
    ],
  });
  assert.match(elements.screen.innerHTML, /class="mode-grid mode-grid-expanded"/);
  assert.equal(
    (elements.screen.innerHTML.match(/class="mode-card"/g) || []).length,
    6,
  );

  await render({
    state: "intro",
    mode: { id: "photoboot-classic", name: "Classic Photo Booth" },
    instructions: { tagline: "Three photos", details: "Get ready" },
    result: null,
    completed_captures: 0,
    capture_count: 3,
    countdown_remaining: null,
    modes: [],
  });
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements.preview.getAttribute("src"), null);

  await render({
    state: "countdown",
    mode: { id: "photoboot-classic", name: "Classic Photo Booth" },
    result: null,
    completed_captures: 0,
    capture_count: 3,
    countdown_remaining: 3,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Get ready/);
  assert.match(elements.screen.innerHTML, /Photo 1 of 3/);
  assert.equal(elements.count.textContent, "3");
  assert.equal(elements.preview.hidden, false);
  assert.equal(elements.preview.getAttribute("src"), "/video_feed");
  assert.doesNotMatch(elements.screen.innerHTML, /capture-feedback/);

  await render({
    state: "countdown",
    mode: { id: "photoboot-classic", name: "Classic Photo Booth" },
    result: null,
    completed_captures: 1,
    capture_count: 3,
    countdown_remaining: 3,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Photo 2 of 3/);
  assert.match(elements.screen.innerHTML, /Photo 1 of 3 taken!/);
  assert.match(elements.screen.innerHTML, /class="capture-flash"/);

  await render({
    state: "countdown",
    mode: { id: "photoboot-classic", name: "Classic Photo Booth" },
    result: null,
    completed_captures: 2,
    capture_count: 3,
    countdown_remaining: 3,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Photo 3 of 3/);
  assert.match(elements.screen.innerHTML, /Photo 2 of 3 taken!/);

  await render({
    state: "result",
    mode: { id: "photoboot-classic", name: "Classic Photo Booth" },
    result: {
      headline: "Your photo collage",
      photo_urls: ["/photos/1.jpg", "/photos/2.jpg", "/photos/3.jpg"],
    },
    completed_captures: 3,
    capture_count: 3,
    countdown_remaining: null,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Your photo collage/);
  assert.match(elements.screen.innerHTML, /Photo 3 of 3 taken!/);
  assert.match(elements.screen.innerHTML, /class="photo-collage"/);
  assert.match(elements.screen.innerHTML, /collage-result/);
  assert.doesNotMatch(elements.screen.innerHTML, /photo-strip/);
  assert.equal(
    (elements.screen.innerHTML.match(/alt="photo /g) || []).length,
    3,
  );
  assert.doesNotMatch(elements.screen.innerHTML, /class="character/);

  await render({
    state: "intro",
    mode: { id: "gta", name: "Which GTA character are you?" },
    instructions: {
      tagline: "Strike a pose.",
      details: "One photo",
    },
    result: null,
    completed_captures: 0,
    capture_count: 1,
    countdown_remaining: null,
    modes: [],
  });
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements.preview.getAttribute("src"), null);

  assert.doesNotMatch(elements.screen.innerHTML, /name="cast"/);
  assert.match(elements.screen.innerHTML, /Start countdown/);
  await render({
    state: "countdown",
    mode: { id: "gta", name: "Which GTA character are you?" },
    result: null,
    completed_captures: 0,
    capture_count: 1,
    countdown_remaining: 3,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Get ready/);
  assert.equal(elements.preview.hidden, false);
  assert.equal(elements.preview.getAttribute("src"), "/video_feed");

  await render({
    state: "result",
    mode: { id: "gta", name: "Which GTA character are you?" },
    result: {
      headline: "You are...",
      photo_url: "/photos/gta.jpg",
      character: { name: "Niko Bellic", game: "GTA IV", quote: "Hello" },
    },
    completed_captures: 1,
    capture_count: 1,
    countdown_remaining: null,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Niko Bellic/);
  assert.match(elements.screen.innerHTML, /alt="your photo"/);
  assert.doesNotMatch(elements.screen.innerHTML, /class="photo-collage"/);

  await render({
    state: "result",
    mode: { id: "gta", name: "Which GTA character are you?" },
    result: {
      headline: "You are...",
      photo_url: "/photos/guest.jpg",
      character: {
        name: "Roxy", game: "GTA VI", image_url: "/static/img/gta-vi/roxy.jpg", quote: "Party!",
      },
    },
    completed_captures: 1,
    capture_count: 1,
  });
  assert.match(elements.screen.innerHTML, /class="match-photos"/);
  assert.ok(elements.screen.innerHTML.includes('src="/photos/guest.jpg"'));
  assert.ok(elements.screen.innerHTML.includes('src="/static/img/gta-vi/roxy.jpg" alt="Roxy"'));
  assert.match(elements.screen.innerHTML, />Done</);

  const frames = [
    { id: "2027", name: "2027" },
    { id: "fireworks", name: "Fireworks" },
  ];
  await render({
    state: "intro",
    mode: { id: "frames", name: "Frames" },
    instructions: { tagline: "Choose your frame", details: "One photo" },
    frames,
    selected_frame_id: "2027",
    result: null,
    completed_captures: 0,
    capture_count: 1,
    countdown_remaining: null,
    modes: [],
  });
  assert.equal((elements.screen.innerHTML.match(/class="frame-card/g) || []).length, 2);
  assert.match(elements.screen.innerHTML, /2027 frame preview/);
  assert.match(elements.screen.innerHTML, /frame-card selected/);
  assert.doesNotMatch(elements.screen.innerHTML, /Virtual background/);
  const sceneState = {
    ...currentState,
    background_available: true,
    virtual_background: false,
  };
  await render(sceneState);
  assert.match(elements.screen.innerHTML, /background\/on/);
  await render({ ...sceneState, virtual_background: true });
  assert.match(elements.screen.innerHTML, /aria-checked="true"/);
  assert.match(elements.screen.innerHTML, /background\/off/);
  assert.match(elements.screen.innerHTML, /backgrounds\/2027-preview.jpg/);
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements.preview.getAttribute("src"), null);
  assert.equal(elements["frame-overlay"].hidden, true);
  assert.equal(elements["frame-overlay"].getAttribute("src"), null);

  await render({
    state: "intro",
    mode: { id: "frames", name: "Frames" },
    instructions: { tagline: "Choose your frame", details: "One photo" },
    frames,
    selected_frame_id: "fireworks",
    result: null,
    completed_captures: 0,
    capture_count: 1,
    countdown_remaining: null,
    modes: [],
  });
  assert.match(
    elements.screen.innerHTML,
    /class="frame-card selected"[\s\S]*?Fireworks frame preview/,
  );

  await render({
    state: "countdown",
    mode: { id: "frames", name: "Frames" },
    frames,
    selected_frame_id: "fireworks",
    result: null,
    completed_captures: 0,
    capture_count: 1,
    countdown_remaining: 3,
    modes: [],
  });
  assert.equal(elements.preview.hidden, false);
  assert.equal(elements.preview.getAttribute("src"), "/video_feed");
  assert.equal(elements["frame-overlay"].hidden, false);
  assert.equal(
    elements["frame-overlay"].getAttribute("src"),
    "/static/frames/fireworks.png",
  );

  await render({
    state: "result",
    mode: { id: "frames", name: "Frames" },
    frames,
    selected_frame_id: "fireworks",
    result: {
      headline: "Your framed photo",
      frame_name: "Fireworks",
      photo_url: "/photos/framed.jpg",
    },
    completed_captures: 1,
    capture_count: 1,
    countdown_remaining: null,
    modes: [],
  });
  assert.match(elements.screen.innerHTML, /Your framed photo/);
  assert.match(elements.screen.innerHTML, /class="game">Fireworks/);
  assert.equal(elements.preview.hidden, true);
  assert.equal(elements["frame-overlay"].hidden, true);
  assert.equal(elements["frame-overlay"].getAttribute("src"), null);

  const gif = {
    mode: { id: "gif-booth", name: "GIF Booth" },
    challenge: "Dance!",
    recording_options: { style: "boomerang", stamp: false },
    completed_captures: 0,
    capture_count: 1,
  };
  await render({
    ...gif,
    state: "intro",
    instructions: {
      duration: 3,
      styles: [{ id: "boomerang", name: "Boomerang", description: "Forward and back" }],
    },
  });
  assert.match(elements.screen.innerHTML, /value="boomerang"\s+checked/);
  await render({ ...gif, state: "countdown", countdown_remaining: 3 });
  assert.match(elements.screen.innerHTML, /Dance!/);
  assert.equal(elements.preview.src, "/video_feed");
  await render({ ...gif, state: "recording", recording: { duration: 3, elapsed: 0 } });
  assert.equal(elements.preview.hidden, false);
  assert.match(elements.screen.innerHTML, /Keep moving/);
  await render({ ...gif, state: "encoding" });
  assert.equal(elements.preview.src, "");
  assert.match(elements.screen.innerHTML, /Making your GIF/);
  await render({
    ...gif, state: "result", completed_captures: 1,
    result: { style_name: "Boomerang", gif_url: "/example.gif" },
  });
  assert.match(elements.screen.innerHTML, /example\.gif/);
  assert.match(elements.screen.innerHTML, /Record again/);
  assert.doesNotMatch(elements.screen.innerHTML, /Photo taken/);
});
