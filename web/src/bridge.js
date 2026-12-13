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
  if (err instanceof Anthropic.AuthenticationError) return "API 키가 거절됐어요.";
  if (err instanceof Anthropic.PermissionDeniedError) return "이 API 키로는 그 모델을 쓸 수 없어요.";
  if (err instanceof Anthropic.RateLimitError) return "요청이 너무 잦아요. 잠시 뒤 다시 보내 주세요.";
  if (err instanceof Anthropic.APIConnectionError) return "AI 서비스에 닿지 못했어요.";
  if (err instanceof Anthropic.APIError) return `AI 서비스가 오류를 돌려줬어요 (${err.status}).`;
  return "AI와 이야기하다 문제가 생겼어요.";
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
// Python owns the memory and runs the algorithm. This code draws what Python
// sends: the hex header, the 16 cells, the cursor box and the algorithm lines.

function makeCell(address, state) {
  const cell = document.createElement("div");
  cell.className = "cell";
  if (state.writable.includes(address)) {
    cell.classList.add("writable");
    const box = document.createElement("input");
    box.maxLength = 2;
    box.readOnly = true;
    box.setAttribute("aria-label", `${address.toString(16).toUpperCase()}번 칸`);
    box.oninput = () => practiceCommands.push({ do: "set", address, text: box.value });
    cell.append(box);
  } else if (address === state.result) {
    cell.classList.add("result");
  }
  return cell;
}

function buildRow(state) {
  const row = $("row");
  for (let address = 0; address < state.cells.length; address++) {
    const head = document.createElement("div");
    head.className = "head";
    head.textContent = address.toString(16).toUpperCase();
    head.style.gridRow = "1";
    row.append(head);
  }
  for (let address = 0; address < state.cells.length; address++) {
    const cell = makeCell(address, state);
    cell.style.gridRow = "2";
    row.append(cell);
  }
}

function showValue(cell, address, state) {
  const value = state.cells[address];
  const box = cell.querySelector("input");
  if (box) {
    // Do not overwrite what the player is typing.
    if (document.activeElement !== box) box.value = value === null ? "" : value;
  } else if (address === state.result && value === null) {
    cell.textContent = state.goal; // the goal, shown faintly until the algorithm runs
    cell.classList.add("goal");
  } else {
    cell.textContent = value === null ? "" : value;
    cell.classList.remove("goal");
  }
}

// The cursor is a box drawn around the outside of the cells it covers.
function placeCursor(cells, cursor) {
  const box = $("cursor");
  box.hidden = cursor === null;
  if (box.hidden) return;
  const first = cells[cursor.address];
  const last = cells[cursor.address + cursor.size - 1];
  const gap = 5;
  box.style.left = `${first.offsetLeft - gap}px`;
  box.style.top = `${first.offsetTop - gap}px`;
  box.style.width = `${last.offsetLeft + last.offsetWidth - first.offsetLeft + 2 * gap}px`;
  box.style.height = `${first.offsetHeight + 2 * gap}px`;
}

function renderPractice(state) {
  if (!$("row").querySelector(".cell")) buildRow(state);
  const cells = [...$("row").querySelectorAll(".cell")];
  cells.forEach((cell, address) => showValue(cell, address, state));
  placeCursor(cells, state.cursor);
  $("algorithm").replaceChildren(
    ...state.algorithm.map((text, line) => {
      const item = document.createElement("li");
      const number = document.createElement("span");
      number.textContent = line + 1;
      item.append(number, text);
      if (line === state.line) item.className = "current";
      return item;
    }),
  );
  $("prediction").textContent = state.prediction === null ? "" : `AI 예측: F = ${state.prediction}`;
  $("result").textContent = state.message;
  $("start-run").disabled = state.playing;
}

// Without a key the AI is off, and the player types into the writable cells.
function startWithoutKey() {
  $("login").close();
  for (const box of $("row").querySelectorAll("input")) box.readOnly = false;
  show("system", "키 없이 보기: AI는 꺼져 있어요. 흰 칸에 값을 직접 넣고 시작을 눌러 보세요.");
}

$("start-run").onclick = () => practiceCommands.push({ do: "start" });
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
    $("start").textContent = "들어가기";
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
  // {cells, writable, result, goal, algorithm, line, cursor, prediction, message, playing}
  showPractice(json) {
    renderPractice(JSON.parse(json));
  },
};

$("setup").addEventListener("submit", start);
// The login dialog stays until the player starts: Escape must not close it.
$("login").addEventListener("cancel", (event) => event.preventDefault());
$("login").showModal();
$("chat").addEventListener("submit", send);
