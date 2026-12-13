// Browser side of the game: the login dialog, the chat panel, sending requests to
// the AI provider, and the practice pad's tabs (experimental).
//
// Python (running in WebAssembly) builds every request body and reads every
// response. This file only moves strings between Python, the page and the
// provider's official SDK. Every value crossing to or from Python is JSON with
// only ASCII characters, so non-ASCII text cannot be garbled on the way. The API key lives in this module's memory and is
// never handed to Python, stored in the browser, or sent anywhere but the provider.

import Anthropic from "@anthropic-ai/sdk";

const $ = (id) => document.getElementById(id);

let apiKey = null;
let settings = null;
const playerMessages = [];
let response = null;
let view = "map";
let practice = null; // the last practice pad state Python sent
const practiceCommands = [];

// One sender per provider. Each takes a request body and resolves to a response object.
const senders = {
  anthropic: async (body) => {
    const client = new Anthropic({ apiKey, dangerouslyAllowBrowser: true });
    return client.beta.messages.create(body);
  },
};

function describeError(err) {
  if (err instanceof Anthropic.AuthenticationError) return "The API key was rejected.";
  if (err instanceof Anthropic.PermissionDeniedError) return "This API key is not allowed to use that model.";
  if (err instanceof Anthropic.RateLimitError) return "Too many requests. Wait a moment and try again.";
  if (err instanceof Anthropic.APIConnectionError) return "Could not reach the AI service.";
  if (err instanceof Anthropic.APIError) return `The AI service returned an error (${err.status}).`;
  return "Something went wrong while talking to the AI.";
}

// JSON with every non-ASCII UTF-16 unit written as \uXXXX. Surrogate pairs stay
// pairs of escapes, which JSON decoders join back into one character.
function toPython(value) {
  return JSON.stringify(value).replace(
    /[\u007f-\uffff]/g,
    (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
  );
}

function show(speaker, text) {
  const line = document.createElement("div");
  line.className = `msg ${speaker}`;
  line.textContent = text;
  $("log").append(line);
  $("log").scrollTop = $("log").scrollHeight;
}

function setBusy(busy) {
  $("message").disabled = busy;
  $("send").disabled = busy;
  $("chat").classList.toggle("busy", busy);
  if (!busy) $("message").focus();
}

function start(event) {
  event.preventDefault();
  const key = $("key").value.trim();
  if (!key) return;
  apiKey = key;
  $("key").value = "";
  settings = { provider: $("provider").value, model: $("model").value };
  $("login").close();
  setBusy(false);
}

function send(event) {
  event.preventDefault();
  const text = $("message").value.trim();
  if (!text) return;
  $("message").value = "";
  // Hints only matter until the player starts talking.
  for (const hint of $("log").querySelectorAll(".msg.hint")) hint.remove();
  show("player", text);
  playerMessages.push(text);
}

// ---- Practice pad (experimental) ----
// Python owns the pad. Buttons only queue commands; Python sends back the whole
// state, and this code draws it: blocks, the cursor and the arrows.

function setView(next) {
  view = next;
  for (const tab of $("tabs").querySelectorAll("button")) {
    tab.setAttribute("aria-selected", String(tab.dataset.view === view));
  }
  $("screen").className = view;
  $("tally").hidden = view === "map";
  renderPractice();
}

function command(cmd) {
  practiceCommands.push(cmd);
}

// Reads a whole number from an input box, or shows a message and returns null.
function readNumber(id) {
  const n = Number($(id).value);
  if (!Number.isInteger(n)) {
    $("practice-message").textContent = "Enter a whole number.";
    return null;
  }
  return n;
}

const BLOCK_TEXT = { step: "→", jump: "⤴", "wall?": "wall?", "hole?": "hole?" };
const ARROW_COLOR = { next: "#9aa0b0", yes: "#58c882", no: "#e8705a" };

function makeBlock(value, address) {
  const block = document.createElement("button");
  block.type = "button";
  block.className = "block";
  if (value === null) block.classList.add("garbage");
  if (value === "wall?" || value === "hole?") block.classList.add("question");
  if (practice.visited.includes(address)) block.classList.add("visited");
  const addr = document.createElement("span");
  addr.className = "addr";
  addr.textContent = address;
  const text = document.createElement("span");
  text.textContent = value === null ? "·" : (BLOCK_TEXT[value] ?? String(value));
  block.append(addr, text);
  block.title = value === null ? `${address}: empty (garbage)` : `${address}: ${value}`;
  block.onclick = () => command({ do: "move", to: address });
  return block;
}

function placeCursor(blocks) {
  const cursor = $("cursor");
  cursor.hidden = practice.cursor === null;
  if (cursor.hidden) return;
  const first = blocks[practice.cursor];
  const last = blocks[practice.cursor + practice.cursor_size - 1];
  cursor.style.left = `${first.offsetLeft - 4}px`;
  cursor.style.top = `${first.offsetTop - 4}px`;
  cursor.style.width = `${last.offsetLeft + last.offsetWidth - first.offsetLeft + 8}px`;
  cursor.style.height = `${first.offsetHeight + 8}px`;
}

// One curved arrow. next and yes arrows bend above the row, no arrows below it.
function makeArrow(blocks, from, label, to) {
  const a = blocks[from];
  const b = blocks[to];
  const below = label === "no";
  const y = below ? a.offsetTop + a.offsetHeight : a.offsetTop;
  let x1 = a.offsetLeft + a.offsetWidth / 2;
  let x2 = b.offsetLeft + b.offsetWidth / 2;
  if (from === to) {
    x1 -= 12;
    x2 += 12;
  }
  const lift = Math.min(25 + 8 * Math.abs(from - to), 60) * (below ? -1 : 1);
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", `M ${x1} ${y} C ${x1} ${y - lift}, ${x2} ${y - lift}, ${x2} ${y}`);
  path.setAttribute("stroke", ARROW_COLOR[label]);
  path.setAttribute("marker-end", `url(#head-${label})`);
  path.dataset.arrow = `${from}-${label}-${to}`;
  return path;
}

function drawArrows(blocks) {
  const svg = $("arrows");
  for (const old of svg.querySelectorAll("path[data-arrow]")) old.remove();
  for (const [from, labels] of Object.entries(practice.links)) {
    for (const [label, to] of Object.entries(labels)) {
      svg.append(makeArrow(blocks, Number(from), label, to));
    }
  }
}

function renderPractice() {
  if (!practice) return;
  const blocks = practice.blocks.map(makeBlock);
  $("blocks").replaceChildren(...blocks);
  placeCursor(blocks);
  drawArrows(blocks);
  $("actions").textContent = practice.actions;
  $("runs").textContent = practice.runs;
  $("practice-message").textContent = practice.message;
  $("stage-message").textContent = practice.message;
  $("run").disabled = practice.playing;
  $("run-stage").disabled = practice.playing;
  const pick = $("stage-pick");
  if (pick.options.length !== practice.stages) {
    const options = [];
    for (let i = 0; i < practice.stages; i++) options.push(new Option(`Stage ${i + 1}`, i));
    pick.replaceChildren(...options);
  }
  pick.value = practice.stage;
}

function runProgram() {
  setView("stage");
  command({ do: "run" });
}

$("tabs").addEventListener("click", (event) => {
  const tab = event.target.closest("button[data-view]");
  if (tab) setView(tab.dataset.view);
});
$("call-cursor").onclick = () => command({ do: "cursor" });
$("cursor-left").onclick = () => command({ do: "move", to: (practice?.cursor ?? 0) - 1 });
$("cursor-right").onclick = () => command({ do: "move", to: (practice?.cursor ?? 0) + 1 });
$("cursor-smaller").onclick = () => command({ do: "size", size: (practice?.cursor_size ?? 1) - 1 });
$("cursor-bigger").onclick = () => command({ do: "size", size: (practice?.cursor_size ?? 1) + 1 });
for (const button of document.querySelectorAll("button[data-write]")) {
  button.onclick = () => command({ do: "write", value: button.dataset.write });
}
$("write-number").onclick = () => {
  const n = readNumber("number");
  if (n !== null) command({ do: "write", value: n });
};
$("erase").onclick = () => command({ do: "erase" });
$("connect").onclick = () => {
  const to = readNumber("link-target");
  if (to !== null) command({ do: "connect", to, label: $("link-label").value });
};
$("disconnect").onclick = () => command({ do: "disconnect", label: $("link-label").value });
$("run").onclick = runProgram;
$("run-stage").onclick = () => command({ do: "run" });
$("stage-pick").onchange = () => command({ do: "stage", index: Number($("stage-pick").value) });
window.addEventListener("resize", renderPractice);

// Called from Python. Arguments and return values are ASCII-only JSON strings
// (or null), so nothing depends on how strings are converted at the boundary.
window.aipg = {
  // Python lists the providers and models it supports, as JSON: {provider: [models]}.
  offer(json) {
    const offered = JSON.parse(json);
    const provider = $("provider");
    const model = $("model");
    provider.replaceChildren(...Object.keys(offered).map((p) => new Option(p, p)));
    const fillModels = () =>
      model.replaceChildren(...offered[provider.value].map((m) => new Option(m, m)));
    provider.onchange = fillModels;
    fillModels();
    $("start").disabled = false;
    $("start").textContent = "Start";
  },
  settings: () => (settings ? toPython(settings) : null),
  takePlayerMessage() {
    const text = playerMessages.shift();
    return text === undefined ? null : toPython(text);
  },
  // {speaker, text}
  say(json) {
    const { speaker, text } = JSON.parse(json);
    show(speaker, text);
  },
  setBusy: (json) => setBusy(JSON.parse(json)),
  request(json) {
    response = null;
    senders[settings.provider](JSON.parse(json))
      .then((message) => {
        response = toPython({ ok: true, message });
      })
      .catch((err) => {
        console.warn("AI request failed:", err?.status ?? "", err?.name ?? "");
        response = toPython({ ok: false, error: describeError(err) });
      });
  },
  takeResponse() {
    const r = response;
    response = null;
    return r;
  },
  // Which tab is shown: "map", "memory" or "stage".
  view: () => toPython(view),
  takePracticeCommand() {
    const cmd = practiceCommands.shift();
    return cmd === undefined ? null : toPython(cmd);
  },
  showPractice(json) {
    practice = JSON.parse(json);
    renderPractice();
  },
};

$("setup").addEventListener("submit", start);
// The login dialog stays until the player starts: Escape must not close it.
$("login").addEventListener("cancel", (event) => event.preventDefault());
$("login").showModal();
$("chat").addEventListener("submit", send);
