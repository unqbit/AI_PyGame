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

const SPEAKERS = { ai: "AI", player: "나", system: "알림", hint: "알림" };
let freshTimer = null;

function show(speaker, text) {
  const line = document.createElement("div");
  line.className = `msg ${speaker}`;
  line.textContent = text;
  $("log").append(line);
  $("log").scrollTop = $("log").scrollHeight;
  // The phone's chat shows the last message in one line while it is folded. A new
  // AI reply also shows for a moment over the input while the player types.
  $("recent-who").textContent = SPEAKERS[speaker] ?? "";
  $("recent-text").textContent = text;
  if (speaker === "ai") {
    $("recent").classList.add("fresh");
    clearTimeout(freshTimer);
    freshTimer = setTimeout(() => $("recent").classList.remove("fresh"), 6000);
  }
}

function setBusy(busy) {
  // Read-only rather than disabled, so a phone keeps its keyboard open while the AI answers.
  $("message").disabled = false;
  $("message").readOnly = busy;
  $("send").disabled = busy;
  $("chat").classList.toggle("busy", busy);
  // On a phone focusing would open the keyboard over the board, so the player taps the input.
  if (!busy && !phone.matches) $("message").focus();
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
  if (!text || $("send").disabled) return;
  $("message").value = "";
  // Hints only matter until the player starts talking.
  for (const hint of $("log").querySelectorAll(".msg.hint")) hint.remove();
  // Python shows the message once it passes the limits.
  playerMessages.push(text);
}

// ---- Memory game ----
// Python owns the play, runs the logic and judges it. This code only draws what
// Python sends (the memory board as one SVG picture, the logic, the playback) and
// queues the player's clicks as commands.

const SVG = "http://www.w3.org/2000/svg";
const CELL = 52; // width and height of one cell at zoom 1
const HEAD = 28; // room for the column header above the cells
const LABEL = 44; // room left of the cells for the row names and 결과/정답
const PER_ROW = 16;
const GAP = 5; // how far the cursor box stays outside its cell; also the right margin
const ROWS_GAP = 30; // space between the memory and the result row
const phone = window.matchMedia("(max-width: 900px)");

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

// Where everything goes on the board at zoom 1. The result row and the answer row sit
// under the memory, each answer cell under its own column.
function layout(state) {
  const columns = Math.min(state.cells.length, PER_ROW);
  const rows = Math.ceil(state.cells.length / PER_ROW);
  const resultY = HEAD + rows * CELL + ROWS_GAP;
  const answerY = resultY + CELL + 8;
  const under = [];
  for (const address of state.answers) {
    let column = address % PER_ROW;
    while (under.includes(column)) column = (column + 1) % columns;
    under.push(column);
  }
  return { columns, rows, resultY, answerY, under, width: LABEL + columns * CELL + GAP, height: answerY + CELL + GAP };
}

// Top-left corner of a memory cell.
function corner(address) {
  return { x: LABEL + (address % PER_ROW) * CELL, y: HEAD + Math.floor(address / PER_ROW) * CELL };
}

// The one function that draws a box with a value in the middle.
function drawBox(x, y, value, kinds) {
  const group = svg("g", { class: ["cell", ...kinds].join(" ") });
  if (value === 0) group.classList.add("zero");
  group.append(svg("rect", { class: "box", x, y, width: CELL, height: CELL }));
  group.append(
    svg(
      "text",
      { class: "value", x: x + CELL / 2, y: y + CELL / 2, "text-anchor": "middle", "dominant-baseline": "central" },
      String(value),
    ),
  );
  return group;
}

function label(x, y, text, kind) {
  return svg("text", { class: kind, x, y, "text-anchor": "end", "dominant-baseline": "central" }, text);
}

function drawMemory(state) {
  const place = layout(state);
  const parts = [];
  for (let column = 0; column < place.columns; column++) {
    const x = LABEL + column * CELL + CELL / 2;
    parts.push(svg("text", { class: "head", x, y: HEAD / 2 - 2, "text-anchor": "middle", "dominant-baseline": "central" }, column.toString(16).toUpperCase()));
  }
  for (let row = 0; row < place.rows; row++) {
    parts.push(label(LABEL - 10, HEAD + row * CELL + CELL / 2, hex(row * PER_ROW), "head"));
  }
  // A refused write stops on its cell, and that cell turns red.
  const stopped = state.error && state.cursor !== null ? state.cursor : null;
  for (let address = 0; address < state.cells.length; address++) {
    const kinds = [];
    if (state.readonly.includes(address)) kinds.push("readonly");
    if (address === stopped) kinds.push("stopped");
    const { x, y } = corner(address);
    const cell = drawBox(x, y, state.cells[address], kinds);
    cell.dataset.address = hex(address);
    parts.push(cell);
  }
  // The result row shows the answer cells as they are now; the answer row shows what they must be.
  parts.push(label(LABEL - 10, place.resultY + CELL / 2, "결과", "label"));
  parts.push(label(LABEL - 10, place.answerY + CELL / 2, "정답", "label"));
  state.answers.forEach((address, index) => {
    const x = LABEL + place.under[index] * CELL;
    const value = state.cells[address];
    const kinds = ["result"];
    if (state.verdict) kinds.push(value === state.goal[index] ? "match" : "miss");
    parts.push(drawBox(x, place.resultY, value, kinds));
    parts.push(drawBox(x, place.answerY, state.goal[index], ["goal"]));
  });
  if (state.cursor !== null) {
    const { x, y } = corner(state.cursor);
    parts.push(svg("rect", { id: "cursor", x: x - GAP, y: y - GAP, width: CELL + 2 * GAP, height: CELL + 2 * GAP }));
  }
  $("memory").setAttribute("viewBox", `0 0 ${place.width} ${place.height}`);
  $("memory").replaceChildren(...parts);
  sizeBoard();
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
  if (index === state.line) item.classList.add(state.error ? "stopped" : "current");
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

// Keep the running line in sight inside the logic list.
function showCurrentLine() {
  const item = $("logic").querySelector("li.current, li.stopped");
  if (!item) return;
  const list = $("logic-card");
  const top = item.offsetTop - list.offsetTop;
  if (top < list.scrollTop || top + item.offsetHeight > list.scrollTop + list.clientHeight) {
    list.scrollTop = top - (list.clientHeight - item.offsetHeight) / 2;
  }
}

function renderPractice(state) {
  board = state;
  listStages(state);
  $("stage").value = state.index;
  $("problem-text").textContent = state.text;
  const limited = state.limits !== null;
  $("limits").textContent = limited ? `남은 메시지 ${state.left} / ${state.limits.messages} · 메시지당 ${state.limits.tokens}토큰` : "제한 없음";
  $("left").textContent = limited ? `메시지 ${state.left}/${state.limits.messages}` : "";
  drawMemory(state);
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  $("no-logic").hidden = state.logic.length > 0;
  drawBuilder(state);
  $("seek").max = state.total;
  $("seek").value = state.position;
  $("step").textContent = `${state.position} / ${state.total}`;
  $("count").textContent = `스텝 ${state.position} / ${state.total}`;
  $("held").textContent = `읽은 값 ${state.held === null ? "없음" : state.held}`;
  $("where").textContent = state.doing;
  $("where").classList.toggle("error", state.error);
  $("speed").textContent = `${state.speed}×`;
  $("speed").onclick = () => {
    const next = state.speeds[(state.speeds.indexOf(state.speed) + 1) % state.speeds.length];
    command({ do: "speed", value: next });
  };
  $("notice").textContent = state.message;
  $("run").hidden = state.playing;
  $("stop").hidden = !state.playing;
  $("run").disabled = false;
  $("retry").disabled = false;
  drawVerdict(state);
  drawCaption(state);
  drawFullBar(state);
  followCursor(state.playing);
  showCurrentLine();
}

// The end of a run, the way a game shows it, with no score: one line, green or red.
function drawVerdict(state) {
  let kind = "";
  let word = "";
  let text = "";
  if (state.error) [kind, word, text] = ["failed", "멈춤", state.doing];
  else if (state.verdict === "passed") [kind, word, text] = ["passed", "성공", "결과 줄이 정답 줄과 같아요"];
  else if (state.verdict === "failed") [kind, word, text] = ["failed", "불일치", "결과 줄이 정답 줄과 달라요"];
  $("app").classList.toggle("passed", kind === "passed");
  $("app").classList.toggle("failed", kind === "failed");
  $("app").classList.toggle("stopped", state.error);
  const verdict = $("verdict");
  verdict.className = kind;
  verdict.replaceChildren();
  if (kind) {
    const strong = document.createElement("b");
    strong.textContent = word;
    verdict.append(strong, text);
  }
  $("held").hidden = kind !== "";
  $("phone-verdict").textContent = kind ? `${word} · ${text}` : "";
}

// The caption: the running logic line, and on a phone what it does.
function drawCaption(state) {
  const line = state.line === null ? null : state.logic[state.line];
  $("caption-line").textContent = line ? `${state.line + 1} ${line.text}` : "";
  $("caption-doing").textContent = state.doing;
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

// ---- Memory view: size, following the cursor, dragging, full screen ----
// The board keeps its size on a wide screen. On a phone and in full screen it fills its
// box, and two fingers change its size. A board bigger than its box is dragged with the
// mouse or moved with a finger. While the view follows the cursor, the cursor's cell is
// kept in sight; moving the board by hand stops that until 커서로 or 실행.

let pinchZoom = null; // the size two fingers chose; null uses the size that fills the box
let following = true;
let screenHeight = null; // the phone's memory height, once the player drags its handle

const inFull = () => $("screen").classList.contains("full");
const clamp = (value, low, high) => Math.min(Math.max(value, low), high);

function boardSize() {
  const box = $("memory").viewBox.baseVal;
  return { width: box.width, height: box.height };
}

// The size that shows the whole board in its box.
function fitZoom() {
  const { width, height } = boardSize();
  const view = $("view");
  return Math.min(view.clientWidth / width, view.clientHeight / height);
}

function currentZoom() {
  if (inFull()) return clamp(pinchZoom ?? 0.94 * fitZoom(), 0.7, 3);
  if (phone.matches) return clamp(pinchZoom ?? fitZoom(), 0.85, 2.2);
  return 1;
}

// On a phone the memory takes the top: tall enough for the whole board, at most 42% of the screen.
function placeScreen() {
  if (!phone.matches || !board) return;
  const { width, height } = boardSize();
  const fill = height * Math.min($("view").clientWidth / width, 2.2);
  // A short screen (sideways) gives the memory less, so the logic and the input still fit.
  const share = window.innerHeight < 520 ? 0.3 : 0.42;
  const wanted = screenHeight ?? Math.min(fill, window.innerHeight * share);
  document.documentElement.style.setProperty("--screen-height", `${Math.round(wanted)}px`);
}

function sizeBoard() {
  if (!board) return;
  placeScreen();
  const z = currentZoom();
  const { width, height } = boardSize();
  $("memory").setAttribute("width", width * z);
  $("memory").setAttribute("height", height * z);
  const view = $("view");
  const over = view.scrollWidth > view.clientWidth + 1 || view.scrollHeight > view.clientHeight + 1;
  view.classList.toggle("grab", over);
  $("to-cursor").hidden = following || !over;
}

// Scroll so the cursor's cell is in sight, in the middle of the view.
function followCursor(smooth) {
  const cursor = $("cursor");
  if (!following || !cursor) return;
  const view = $("view").getBoundingClientRect();
  const cell = cursor.getBoundingClientRect();
  let left = 0;
  let top = 0;
  if (cell.left < view.left || cell.right > view.right) left = cell.left + cell.width / 2 - (view.left + view.width / 2);
  if (cell.top < view.top || cell.bottom > view.bottom) top = cell.top + cell.height / 2 - (view.top + view.height / 2);
  if (left || top) $("view").scrollBy({ left, top, behavior: smooth ? "smooth" : "auto" });
}

function setFollowing(on) {
  following = on;
  sizeBoard();
  if (on) followCursor(true);
}

// Change the size with two fingers, keeping the point (x, y) of the view where it was.
function setZoom(next, x, y) {
  const view = $("view");
  const before = currentZoom();
  pinchZoom = next;
  const scale = currentZoom() / before;
  const left = (view.scrollLeft + x) * scale - x;
  const top = (view.scrollTop + y) * scale - y;
  sizeBoard();
  view.scrollTo(left, top);
}

// Fingers, mouse drags and taps on the view.
const touches = new Map();
let pinch = null;
let press = null;
let byHand = false; // a finger or the wheel is moving the view, so scrolling is the player's

function viewPoint(x, y) {
  const rect = $("view").getBoundingClientRect();
  return { x: x - rect.left, y: y - rect.top };
}

function onPointerDown(event) {
  const view = $("view");
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  press = { x: event.clientX, y: event.clientY, time: event.timeStamp, left: view.scrollLeft, top: view.scrollTop };
  if (event.pointerType !== "mouse") byHand = true;
  if (touches.size === 2) {
    const [a, b] = [...touches.values()];
    pinch = { distance: Math.hypot(a.x - b.x, a.y - b.y), zoom: currentZoom() };
    press = null;
  }
  if (event.pointerType === "mouse" && view.classList.contains("grab")) view.setPointerCapture(event.pointerId);
}

function onPointerMove(event) {
  if (!touches.has(event.pointerId)) return;
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (pinch && touches.size === 2 && (phone.matches || inFull())) {
    const [a, b] = [...touches.values()];
    const middle = viewPoint((a.x + b.x) / 2, (a.y + b.y) / 2);
    setZoom((pinch.zoom * Math.hypot(a.x - b.x, a.y - b.y)) / pinch.distance, middle.x, middle.y);
    return;
  }
  // A mouse drags a board bigger than its view; a finger scrolls it by itself.
  const view = $("view");
  if (event.pointerType === "mouse" && press && event.buttons === 1 && view.classList.contains("grab")) {
    const dx = event.clientX - press.x;
    const dy = event.clientY - press.y;
    if (Math.hypot(dx, dy) < 4) return;
    view.classList.add("dragging");
    if (following) setFollowing(false);
    view.scrollTo(press.left - dx, press.top - dy);
  }
}

function onPointerUp(event) {
  touches.delete(event.pointerId);
  $("view").classList.remove("dragging");
  if (touches.size < 2) pinch = null;
  if (touches.size === 0) setTimeout(() => (byHand = touches.size > 0), 600); // a flick keeps moving a moment
  if (!press || event.type === "pointercancel") return;
  const moved = Math.hypot(event.clientX - press.x, event.clientY - press.y);
  const quick = event.timeStamp - press.time < 300;
  press = null;
  // A tap in full screen shows or hides the bar.
  if (moved < 10 && quick && inFull() && event.pointerType !== "mouse") toggleBar();
}

$("view").addEventListener("pointerdown", onPointerDown);
$("view").addEventListener("pointermove", onPointerMove);
$("view").addEventListener("pointerup", onPointerUp);
$("view").addEventListener("pointercancel", onPointerUp);
$("view").addEventListener("wheel", () => {
  byHand = true;
  setTimeout(() => (byHand = false), 600);
});
$("view").addEventListener("scroll", () => {
  if (byHand && following) setFollowing(false);
});
$("to-cursor").onclick = () => setFollowing(true);

// Full screen: the memory and its two rows fill the screen. The device decides the orientation.
let barTimer = null;
let swipe = null;

function enterFull() {
  $("screen").classList.add("full", "show-bar");
  document.body.classList.add("in-full");
  pinchZoom = null;
  const screen = $("screen");
  if (document.fullscreenEnabled && screen.requestFullscreen) screen.requestFullscreen().catch(() => {});
  sizeBoard();
  followCursor(false);
  hideBarSoon();
}

function leaveFull() {
  if (!inFull()) return;
  $("screen").classList.remove("full", "show-bar", "hide-pointer");
  document.body.classList.remove("in-full");
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  pinchZoom = null;
  sizeBoard();
  followCursor(false);
}

function showBar() {
  $("screen").classList.add("show-bar");
  $("screen").classList.remove("hide-pointer");
  hideBarSoon();
}

function toggleBar() {
  if ($("screen").classList.contains("show-bar")) $("screen").classList.remove("show-bar");
  else showBar();
}

// The bar gets out of the way when the mouse rests, or after a moment while the logic plays.
function hideBarSoon() {
  clearTimeout(barTimer);
  barTimer = setTimeout(() => {
    if (!inFull() || $("full-bar").matches(":hover")) return;
    if (mouseInFull || (board && board.playing)) $("screen").classList.remove("show-bar");
    if (mouseInFull) $("screen").classList.add("hide-pointer");
  }, 2500);
}

let mouseInFull = false;
$("screen").addEventListener("pointermove", (event) => {
  if (!inFull() || event.pointerType !== "mouse") return;
  mouseInFull = true;
  showBar();
});

function drawFullBar(state) {
  $("full-seek").max = state.total;
  $("full-seek").value = state.position;
  $("full-step").textContent = `스텝 ${state.position} / ${state.total}`;
  $("full-run").classList.toggle("playing", state.playing);
  $("full-run").setAttribute("aria-label", state.playing ? "중지" : "실행");
}

function toggleCaptions() {
  const on = !$("screen").classList.contains("captions");
  $("screen").classList.toggle("captions", on);
  $("captions").setAttribute("aria-pressed", String(on));
}

$("full").onclick = enterFull;
$("exit").onclick = leaveFull;
$("captions").onclick = toggleCaptions;
$("full-bar").addEventListener("pointerdown", hideBarSoon);
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement) leaveFull();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") leaveFull();
});
// Swiping down in full screen leaves it.
$("screen").addEventListener("touchstart", (event) => {
  const one = event.touches.length === 1 && $("view").scrollTop === 0;
  swipe = one ? { x: event.touches[0].clientX, y: event.touches[0].clientY } : null;
});
$("screen").addEventListener("touchend", (event) => {
  if (!swipe || !inFull() || pinch) return;
  const end = event.changedTouches[0];
  if (end.clientY - swipe.y > 90 && Math.abs(end.clientX - swipe.x) < 60) leaveFull();
  swipe = null;
});

// ---- Phone: the memory's height, the chat sheet and typing ----

// Dragging the handle under the memory up makes the memory smaller and the logic bigger.
let screenDrag = null;
$("screen-handle").addEventListener("pointerdown", (event) => {
  screenDrag = { y: event.clientY, height: $("view").clientHeight };
  $("screen-handle").setPointerCapture(event.pointerId);
});
$("screen-handle").addEventListener("pointermove", (event) => {
  if (!screenDrag) return;
  screenHeight = clamp(screenDrag.height + event.clientY - screenDrag.y, 90, window.innerHeight * 0.6);
  pinchZoom = null;
  sizeBoard();
  followCursor(false);
});
$("screen-handle").addEventListener("pointerup", () => (screenDrag = null));

// The chat folds to its last line and the input. Pulled up it opens to half, then to
// everything under the memory; pulled down it folds again.
const SHEETS = ["line", "half", "full"];

function placeSheet(sheet) {
  const chat = $("chat");
  chat.dataset.sheet = sheet;
  $("app").classList.toggle("sheet-full", sheet === "full");
  if (sheet === "half") {
    const below = $("app").getBoundingClientRect().bottom - $("screen").getBoundingClientRect().bottom;
    chat.style.setProperty("--sheet-height", `${Math.round(below / 2)}px`);
  }
  if (sheet !== "line") $("log").scrollTop = $("log").scrollHeight;
}

let sheetDrag = null;
$("chat-handle").addEventListener("pointerdown", (event) => {
  sheetDrag = event.clientY;
  $("chat-handle").setPointerCapture(event.pointerId);
});
$("chat-handle").addEventListener("pointerup", (event) => {
  if (sheetDrag === null) return;
  const moved = event.clientY - sheetDrag;
  sheetDrag = null;
  const now = SHEETS.indexOf($("chat").dataset.sheet);
  if (moved < -30) placeSheet(SHEETS[Math.min(now + 1, 2)]);
  else if (moved > 30) placeSheet("line");
  else placeSheet(now === 0 ? "half" : "line");
});
$("recent").onclick = () => placeSheet("half");

// Typing does not open the chat: the memory, the caption and the logic stay above the keyboard.
$("message").addEventListener("focus", () => $("app").classList.toggle("typing", phone.matches));
$("message").addEventListener("blur", () => $("app").classList.remove("typing"));
// Tapping 보내기 keeps the input focused, so the keyboard stays open for the next message.
$("send").addEventListener("pointerdown", (event) => {
  if (phone.matches && document.activeElement === $("message")) event.preventDefault();
});

// The page fits the part of the screen the keyboard leaves.
function fitPage() {
  const seen = window.visualViewport;
  if (!seen) return;
  document.documentElement.style.setProperty("--view-height", `${seen.height}px`);
  document.documentElement.style.setProperty("--view-top", `${seen.offsetTop}px`);
}

if (window.visualViewport) {
  window.visualViewport.addEventListener("resize", fitPage);
  window.visualViewport.addEventListener("scroll", fitPage);
}
window.addEventListener("resize", () => {
  sizeBoard();
  if ($("chat").dataset.sheet === "half") placeSheet("half");
});
fitPage();

const seek = (to) => command({ do: "seek", to });
const run = () => {
  setFollowing(true);
  command({ do: "run" });
};
$("run").onclick = run;
$("stop").onclick = () => command({ do: "stop" });
$("retry").onclick = () => command({ do: "retry" });
$("first").onclick = () => seek(0);
$("back").onclick = () => seek(board.position - 1);
$("forward").onclick = () => seek(board.position + 1);
$("last").onclick = () => seek(board.total);
$("seek").oninput = () => seek(Number($("seek").value));
$("no-key").onclick = startWithoutKey;
$("clear").onclick = () => command({ do: "clear" });
$("full-run").onclick = () => (board && board.playing ? command({ do: "stop" }) : run());
$("full-back").onclick = () => seek(board.position - 1);
$("full-forward").onclick = () => seek(board.position + 1);
$("full-seek").oninput = () => seek(Number($("full-seek").value));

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
