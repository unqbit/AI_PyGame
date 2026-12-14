// Browser side of the game: the login dialog, the chat panel, sending requests to
// the AI provider, and the memory game's board and playback controls.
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
  // Python shows the message once it passes the limits.
  playerMessages.push(text);
}

// ---- Memory game ----
// Python owns the play, runs the logic and grades it. This code only draws what
// Python sends (the memory board as one SVG grid, the logic, the playback) and
// queues the player's clicks as commands.

const SVG = "http://www.w3.org/2000/svg";
const CELL = 52; // width and height of one cell
const HEAD = 22; // room for the 0~F header above the grid
const LABEL = 34; // room for the row addresses (00, 10, ...) left of the grid
const PER_ROW = 16;
const GAP = 5; // how far the cursor box stays outside the cells

let noKey = false;
let stagesListed = false;
let board = null; // the last state Python sent

const hex = (number) => number.toString(16).toUpperCase().padStart(2, "0");
const command = (body) => practiceCommands.push(body);

function svg(name, attributes, text) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

// Top-left corner of a cell on the board.
function corner(address) {
  return { x: LABEL + (address % PER_ROW) * CELL, y: HEAD + Math.floor(address / PER_ROW) * CELL };
}

// The one function that draws a cell: its box and its value in the middle.
function drawCell(address, state) {
  const { x, y } = corner(address);
  const group = svg("g", { class: "cell", "data-address": hex(address) });
  if (state.readonly.includes(address)) group.classList.add("readonly");
  if (state.answers.includes(address)) group.classList.add("answer");
  if (state.wrong.includes(address)) group.classList.add("wrong");
  group.append(svg("rect", { class: "box", x, y, width: CELL, height: CELL }));
  group.append(
    svg(
      "text",
      { class: "value", x: x + CELL / 2, y: y + CELL / 2, "text-anchor": "middle", "dominant-baseline": "central" },
      String(state.cells[address]),
    ),
  );
  return group;
}

function drawMemory(state) {
  const memory = $("memory");
  const rows = Math.ceil(state.cells.length / PER_ROW);
  const columns = Math.min(state.cells.length, PER_ROW);
  const width = LABEL + columns * CELL + GAP;
  const height = HEAD + rows * CELL + GAP;
  // The board scales down to fit a phone, and never grows past its natural size.
  memory.style.maxWidth = `${width}px`;
  memory.setAttribute("viewBox", `0 0 ${width} ${height}`);
  const parts = [];
  for (let column = 0; column < columns; column++) {
    const x = LABEL + column * CELL + CELL / 2;
    parts.push(svg("text", { class: "head", x, y: HEAD / 2, "text-anchor": "middle", "dominant-baseline": "central" }, column.toString(16).toUpperCase()));
  }
  for (let row = 0; row < rows; row++) {
    const y = HEAD + row * CELL + CELL / 2;
    parts.push(svg("text", { class: "head", x: LABEL - 8, y, "text-anchor": "end", "dominant-baseline": "central" }, hex(row * PER_ROW)));
  }
  // Plain cells first, so their thin borders do not cover the thick ones drawn after.
  const special = [...state.answers, ...state.wrong];
  for (let address = 0; address < state.cells.length; address++) {
    if (!special.includes(address)) parts.push(drawCell(address, state));
  }
  for (const address of new Set(special)) parts.push(drawCell(address, state));
  if (state.cursor !== null) {
    const { x, y } = corner(state.cursor);
    parts.push(svg("rect", { id: "cursor", x: x - GAP, y: y - GAP, width: CELL + 2 * GAP, height: CELL + 2 * GAP }));
  }
  memory.replaceChildren(...parts);
}

function listStages(state) {
  if (stagesListed) return;
  stagesListed = true;
  $("stage").replaceChildren(...state.stages.map((name, index) => new Option(name, index)));
  $("stage").onchange = () => command({ do: "stage", index: Number($("stage").value) });
}

// Without a key: one button per feature, and the address the address features use.
function drawBuilder(state) {
  $("builder").hidden = !noKey;
  if (!noKey) return;
  const chosen = $("address").value;
  $("address").replaceChildren(...state.cells.map((_, address) => new Option(hex(address), hex(address))));
  if (chosen) $("address").value = chosen;
  $("features").replaceChildren(
    ...state.features.map((feature) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "feature";
      button.textContent = feature.name;
      button.onclick = () => {
        const text = feature.address ? `${feature.name} ${$("address").value}` : feature.name;
        command({ do: "add", text });
      };
      return button;
    }),
  );
}

// A logic line: its number, its text and the steps it took. Clicking it goes to just before it.
function drawLine(line, index, state) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "line";
  const number = document.createElement("span");
  number.className = "num";
  number.textContent = index + 1;
  const range = document.createElement("span");
  range.className = "range";
  if (line.from === null) range.textContent = "실행 안 됨";
  else if (line.from === line.to) range.textContent = `스텝 ${line.from}`;
  else range.textContent = `스텝 ${line.from}~${line.to}`;
  button.append(number, line.text, range);
  button.onclick = () => command({ do: "line", index });
  if (index === state.line) item.className = "current";
  item.append(button);
  if (noKey) {
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove";
    remove.textContent = "✕";
    remove.setAttribute("aria-label", `${index + 1}줄 지우기`);
    remove.onclick = () => command({ do: "remove", index });
    item.append(remove);
  }
  return item;
}

function drawTests(state) {
  $("tests").replaceChildren(
    ...state.tests.map((passed, index) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = `테스트 ${index + 1} ${passed ? "✓" : "✗"}`;
      button.className = passed ? "pass" : "fail";
      if (index === state.test) button.classList.add("chosen");
      button.onclick = () => command({ do: "test", index });
      item.append(button);
      return item;
    }),
  );
}

function limitsText(state) {
  if (state.limits === null) return "제한 없음";
  return `메시지 ${state.left}/${state.limits.messages}번 남음 · 메시지당 ${state.limits.tokens}토큰`;
}

function renderPractice(state) {
  board = state;
  listStages(state);
  $("stage").value = state.index;
  $("title").textContent = state.title;
  $("problem-text").textContent = state.text;
  $("limits").textContent = limitsText(state);
  drawMemory(state);
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  $("no-logic").hidden = state.logic.length > 0;
  drawBuilder(state);
  drawTests(state);
  $("no-tests").hidden = state.tests.length > 0;
  $("seek").max = state.total;
  $("seek").value = state.position;
  $("step").textContent = `스텝 ${state.position} / ${state.total}`;
  $("held").textContent = `읽은 값 ${state.held === null ? "없음" : state.held}`;
  $("where").textContent = state.doing;
  $("where").classList.toggle("error", state.error);
  $("speed").textContent = `${state.speed}배`;
  $("speed").onclick = () => {
    const next = state.speeds[(state.speeds.indexOf(state.speed) + 1) % state.speeds.length];
    command({ do: "speed", value: next });
  };
  $("result").textContent = state.message;
  $("run").hidden = state.playing;
  $("stop").hidden = !state.playing;
  $("run").disabled = false;
  $("retry").disabled = false;
}

// Without a key the AI is off, and the player writes the logic in the small form.
function startWithoutKey() {
  $("login").close();
  noKey = true;
  document.body.classList.add("no-key");
  $("chat").querySelector(".row").hidden = true;
  show("system", "키 없이 보기: AI는 꺼져 있어요. 로직 칸의 기능 버튼으로 줄을 더하고 실행을 눌러 보세요.");
  if (board) renderPractice(board);
}

const seek = (to) => command({ do: "seek", to });
$("run").onclick = () => command({ do: "run" });
$("stop").onclick = () => command({ do: "stop" });
$("retry").onclick = () => command({ do: "retry" });
$("first").onclick = () => seek(0);
$("back").onclick = () => seek(board.position - 1);
$("forward").onclick = () => seek(board.position + 1);
$("last").onclick = () => seek(board.total);
$("seek").oninput = () => seek(Number($("seek").value));
$("no-key").onclick = startWithoutKey;
$("clear").onclick = () => command({ do: "clear" });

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
  clearLog: () => $("log").replaceChildren(),
  // A refused message goes back into the chat box.
  giveBack(json) {
    $("message").value = JSON.parse(json);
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
  // The play on screen; the keys are listed in Practice.show (game/practice.py).
  showPractice(json) {
    renderPractice(JSON.parse(json));
  },
};

$("setup").addEventListener("submit", start);
// The login dialog stays until the player starts: Escape must not close it.
$("login").addEventListener("cancel", (event) => event.preventDefault());
$("login").showModal();
$("chat").addEventListener("submit", send);
