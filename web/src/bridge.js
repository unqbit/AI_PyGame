// Browser side of the game: the login dialog, the chat panel, sending requests to
// the AI provider, and the practice area's memory view (experimental).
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

// ---- Practice area (experimental) ----
// Python owns the memory and runs the logic. This code draws what Python sends:
// the 16 cells, the logic lines, the cursor and the result line.

const INPUT_CELLS = [0, 1, 2, 3];
const RESULT_CELLS = [12, 13, 14, 15];

function makeCell(address) {
  const cell = document.createElement("div");
  cell.className = "cell";
  const addr = document.createElement("span");
  addr.className = "addr";
  addr.textContent = address;
  cell.append(addr);
  if (INPUT_CELLS.includes(address)) {
    cell.classList.add("input");
    const box = document.createElement("input");
    box.inputMode = "numeric";
    box.maxLength = 2;
    box.readOnly = true;
    box.setAttribute("aria-label", `Cell ${address}`);
    box.oninput = () => setInput(address, box.value.trim());
    cell.append(box);
  } else {
    if (RESULT_CELLS.includes(address)) cell.classList.add("result");
    cell.append(document.createElement("span"));
  }
  return cell;
}

// Without a key, the player types into cells 0-3. Python checks the value.
function setInput(address, text) {
  const value = text === "" ? null : Number(text);
  if (value !== null && !Number.isInteger(value)) {
    $("result").textContent = "A cell holds a whole number.";
    return;
  }
  practiceCommands.push({ do: "set", address, value });
}

function showText(cell, address, state) {
  const value = state.cells[address];
  const box = cell.querySelector("input");
  if (box) {
    // Do not overwrite what the player is typing.
    if (document.activeElement !== box) box.value = value === null ? "" : value;
    return;
  }
  const text = cell.lastChild;
  const goalIndex = RESULT_CELLS.indexOf(address);
  text.className = "";
  if (value === null && goalIndex >= 0) {
    text.textContent = state.goal[goalIndex]; // the goal, shown faintly until a value arrives
    text.className = "goal";
  } else {
    text.textContent = value === null ? "" : value;
  }
}

function renderPractice(state) {
  if (!$("memory").children.length) {
    $("memory").replaceChildren(...state.cells.map((_, address) => makeCell(address)));
  }
  [...$("memory").children].forEach((cell, address) => {
    showText(cell, address, state);
    cell.classList.toggle("cursor", state.cursor === address);
  });
  $("logic").replaceChildren(
    ...state.logic.map((text, line) => {
      const item = document.createElement("li");
      item.textContent = text;
      if (line === state.line) item.className = "current";
      return item;
    }),
  );
  $("writes").textContent = state.writes;
  $("max-writes").textContent = state.max_writes;
  $("prediction").textContent = state.prediction ? `AI prediction: ${state.prediction.join(" ")}` : "";
  $("result").textContent = state.message;
  $("run").disabled = state.playing;
}

function startWithoutKey() {
  $("login").close();
  for (const box of $("memory").querySelectorAll("input")) box.readOnly = false;
  show("system", "No-key mode: the AI is off. Type numbers into cells 0 to 3, then press Run.");
}

$("run").onclick = () => practiceCommands.push({ do: "run" });
$("no-key").onclick = startWithoutKey;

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
    $("no-key").disabled = false;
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
  takePracticeCommand() {
    const cmd = practiceCommands.shift();
    return cmd === undefined ? null : toPython(cmd);
  },
  // {cells, goal, logic, line, cursor, writes, max_writes, prediction, message, playing}
  showPractice(json) {
    renderPractice(JSON.parse(json));
  },
};

$("setup").addEventListener("submit", start);
// The login dialog stays until the player starts: Escape must not close it.
$("login").addEventListener("cancel", (event) => event.preventDefault());
$("login").showModal();
$("chat").addEventListener("submit", send);
