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
  document.body.classList.remove("no-key");
  $("message").placeholder = "AI에게 어떻게 풀지 말해 주세요";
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
const LABEL = 44; // room left of the cells for the row names and 결과/목표
const PER_ROW = 16;
const GAP = 5; // how far the cursor box stays outside its cell; also the right margin
const ROWS_GAP = 30; // space between the memory and the result row
const phone = window.matchMedia("(max-width: 900px)");

let board = null; // the last state Python sent

const hex = (number) => number.toString(16).toUpperCase().padStart(2, "0");
const command = (body) => practiceCommands.push(body);

function svg(name, attributes, text) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

// Where everything goes on the board at zoom 1. The result row and the target row sit
// under the memory, each target cell under its own column.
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
  // The result row shows the target cells as they are now, each with its address over it;
  // the target row shows what they must become.
  parts.push(label(LABEL - 10, place.resultY + CELL / 2, "결과", "label"));
  parts.push(label(LABEL - 10, place.answerY + CELL / 2, "목표", "label"));
  state.answers.forEach((address, index) => {
    const x = LABEL + place.under[index] * CELL;
    const where = { class: "head address", x: x + CELL / 2, y: place.resultY - 9, "text-anchor": "middle" };
    parts.push(svg("text", where, hex(address)));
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

// ---- The select screen ----
// The stages on the game's memory board: stage n is in cell n, and a cell shows only
// the stage's number. Clicking a cell moves the cursor to it, the stage's title shows
// where the caption goes, and ▶ goes into that stage. A stage not yet open looks like a
// read-only cell and cannot be chosen; a cleared stage has a green number.

const SELECT_ROW = 8; // cells in a row of the select board
let selectCursor = null; // the index of the stage the cursor is on

// Top-left corner of a cell on the select board.
function selectCorner(address) {
  return { x: LABEL + (address % SELECT_ROW) * CELL, y: HEAD + Math.floor(address / SELECT_ROW) * CELL };
}

function drawSelect(state) {
  const stages = state.stages;
  if (selectCursor === null || !stages[selectCursor].open) {
    const next = stages.findIndex((stage) => stage.open && !stage.cleared);
    selectCursor = next >= 0 ? next : 0;
  }
  // Cell 00 stays empty, and empty cells fill the last row, so the board keeps its shape.
  const count = Math.ceil((stages.length + 1) / SELECT_ROW) * SELECT_ROW;
  const parts = [];
  for (let column = 0; column < SELECT_ROW; column++) {
    const x = LABEL + column * CELL + CELL / 2;
    parts.push(svg("text", { class: "head", x, y: HEAD / 2 - 2, "text-anchor": "middle", "dominant-baseline": "central" }, column.toString(16).toUpperCase()));
  }
  for (let row = 0; row < count / SELECT_ROW; row++) {
    parts.push(label(LABEL - 10, HEAD + row * CELL + CELL / 2, hex(row * SELECT_ROW), "head"));
  }
  for (let address = 0; address < count; address++) {
    const { x, y } = selectCorner(address);
    const stage = stages[address - 1];
    if (address === 0 || !stage) {
      parts.push(drawBox(x, y, "", []));
      continue;
    }
    const kinds = [];
    if (!stage.open) kinds.push("readonly");
    if (stage.cleared) kinds.push("cleared");
    if (stage.open) kinds.push("choosable");
    const cell = drawBox(x, y, stage.number, kinds);
    cell.dataset.stage = stage.number;
    cell.setAttribute("aria-label", `${stage.number} ${stage.title}${stage.open ? "" : " (아직 열리지 않음)"}`);
    if (stage.open) {
      cell.onclick = () => {
        selectCursor = address - 1;
        drawSelect(board);
      };
    }
    parts.push(cell);
  }
  const { x, y } = selectCorner(selectCursor + 1);
  parts.push(svg("rect", { class: "cursor-box", x: x - GAP, y: y - GAP, width: CELL + 2 * GAP, height: CELL + 2 * GAP }));
  const width = LABEL + SELECT_ROW * CELL + GAP;
  const height = HEAD + (count / SELECT_ROW) * CELL + GAP;
  $("stage-board").setAttribute("viewBox", `0 0 ${width} ${height}`);
  $("stage-board").setAttribute("width", width);
  $("stage-board").replaceChildren(...parts);
  const chosen = stages[selectCursor];
  $("select-line").textContent = `${chosen.number} ${chosen.title}`;
  $("enter").disabled = false;
}

function showSelect(on) {
  document.body.classList.toggle("selecting", on);
  if (on) {
    leaveFull();
    if (board) drawSelect(board);
  } else {
    placeChat(null);
  }
}

// ▶ starts the stage from the beginning. 뒤로 gives the stage up and goes back here.
$("enter").onclick = () => {
  command({ do: "stage", index: selectCursor });
  showSelect(false);
};
$("back-select").onclick = () => {
  command({ do: "stop" });
  showSelect(true);
};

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
  if (document.body.classList.contains("selecting")) drawSelect(state);
  $("stage-name").textContent = state.title;
  const limited = state.limits !== null;
  $("limits").textContent = limited ? `남은 메시지 ${state.left} / ${state.limits.messages} · 메시지당 ${state.limits.tokens}토큰` : "제한 없음";
  $("left").textContent = limited ? `메시지 ${state.left}/${state.limits.messages} · ${state.limits.tokens}토큰` : "제한 없음";
  drawMemory(state);
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  $("no-logic").hidden = state.logic.length > 0;
  $("seek").max = state.total;
  $("seek").value = state.position;
  $("step").textContent = `${state.position} / ${state.total}`;
  $("count").textContent = `스텝 ${state.position} / ${state.total}`;
  $("held").textContent = `읽은 값 ${state.held === null ? "없음" : state.held}`;
  $("where").textContent = lineName(state);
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
  if (state.error) [kind, word, text] = ["failed", "멈춤", state.stop];
  else if (state.verdict === "passed") [kind, word, text] = ["passed", "성공", "결과 줄이 목표 줄과 같아요"];
  else if (state.verdict === "failed") [kind, word] = ["failed", "일치하지 않아요"];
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
  $("phone-verdict").textContent = [word, text].filter(Boolean).join(" · ");
}

// The running logic line as it is written, like "4 쓰기". The page never explains
// what a line does: reading the logic is the player's and the AI's part.
function lineName(state) {
  const line = state.line === null ? null : state.logic[state.line];
  return line ? `${state.line + 1} ${line.text}` : "";
}

// The caption: the running logic line.
function drawCaption(state) {
  $("caption-line").textContent = lineName(state);
}

// Without a key the AI is off. The chat stays, but sending needs a key: trying to
// write opens the login dialog again.
function startWithoutKey() {
  $("login").close();
  document.body.classList.add("no-key");
  $("message").disabled = false;
  $("message").readOnly = true;
  $("message").placeholder = "AI와 대화하려면 로그인이 필요해요";
  $("send").disabled = true;
  show("system", "키 없이 보기: AI는 꺼져 있어요. 로직은 AI만 적을 수 있어서 화면만 둘러볼 수 있어요.");
}

function askToLogIn(event) {
  if (!document.body.classList.contains("no-key")) return;
  event.preventDefault();
  $("message").blur();
  const last = $("log").lastElementChild;
  const notice = "AI와 대화하려면 로그인이 필요해요.";
  if (!last || last.textContent !== notice) show("system", notice);
  $("login").showModal();
}
$("message").addEventListener("pointerdown", askToLogIn);
$("message").addEventListener("keydown", askToLogIn);

// ---- Memory view: size, following the cursor, dragging, full screen ----
// The board keeps its size on a wide screen. On a phone and in full screen it fills its
// box. The wheel (or a trackpad pinch) and two fingers change the size anywhere. A board
// bigger than its box is dragged with the mouse or moved with a finger. While the view
// follows the cursor, the cursor's cell is kept in sight; moving the board by hand stops
// that until 따라가기 or 실행.

let userZoom = null; // the size the wheel or two fingers chose; null uses the default size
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

// The default size: as drawn on a wide screen, filling the box on a phone and in full screen.
function defaultZoom() {
  if (inFull()) return 0.94 * fitZoom();
  if (phone.matches) return clamp($("view").clientWidth / boardSize().width, 0.85, 2.2);
  return 1;
}

function currentZoom() {
  return userZoom === null ? defaultZoom() : clamp(userZoom, 0.4, 3);
}

const MIN_MEMORY = 90; // the phone's memory never gets smaller than this

// On a phone the memory takes the top: tall enough for the whole board, at most 42% of the
// screen. When the chat needs the room, the memory gets smaller, down to MIN_MEMORY.
function placeScreen() {
  if (!phone.matches || !board) return;
  const { width, height } = boardSize();
  const fill = height * Math.min($("view").clientWidth / width, 2.2);
  // A short screen (sideways) gives the memory less, so the logic and the input still fit.
  const share = window.innerHeight < 520 ? 0.3 : 0.42;
  const wanted = screenHeight ?? Math.min(fill, window.innerHeight * share);
  const room = $("app").clientHeight - underMemory() - $("chat").offsetHeight;
  const memory = Math.max(MIN_MEMORY, Math.min(wanted, room));
  document.documentElement.style.setProperty("--screen-height", `${Math.round(memory)}px`);
}

function sizeBoard() {
  if (!board) return;
  placeScreen();
  const { width, height } = boardSize();
  const view = $("view");
  // On a wide screen the view keeps the board's drawn height, so zooming happens inside it.
  view.style.height = inFull() || phone.matches ? "" : `${height + 16}px`;
  const z = currentZoom();
  $("memory").setAttribute("width", width * z);
  $("memory").setAttribute("height", height * z);
  const over = view.scrollWidth > view.clientWidth + 1 || view.scrollHeight > view.clientHeight + 1;
  view.classList.toggle("grab", over);
  showFollowButton();
}

// 따라가기 shows when the view is not where it would be by itself: not following the
// cursor, or, before there is a cursor, moved or resized away from the start.
function showFollowButton() {
  const view = $("view");
  const over = view.classList.contains("grab");
  const atStart = userZoom === null && view.scrollLeft < 2 && view.scrollTop < 2;
  $("to-cursor").hidden = $("cursor") ? following || !over : atStart;
}

// 따라가기 follows the cursor, or goes back to the start when there is no cursor yet.
function followOrReset() {
  if ($("cursor")) {
    setFollowing(true);
    return;
  }
  userZoom = null;
  following = true;
  sizeBoard();
  $("view").scrollTo(0, 0);
  showFollowButton();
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

// Change the size, keeping the point (x, y) of the view where it was.
function setZoom(next, x, y) {
  const view = $("view");
  const before = currentZoom();
  userZoom = clamp(next, 0.4, 3);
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
let byHand = false; // a finger is moving the view, so scrolling is the player's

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
// The wheel, or a trackpad pinch, changes the size around the mouse.
$("view").addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    const point = viewPoint(event.clientX, event.clientY);
    setZoom(currentZoom() * (event.deltaY < 0 ? 1.1 : 1 / 1.1), point.x, point.y);
  },
  { passive: false },
);
$("view").addEventListener("scroll", () => {
  if (byHand && following) setFollowing(false);
  showFollowButton();
});
$("to-cursor").onclick = followOrReset;

// Full screen: the memory and its two rows fill the screen. The device decides the orientation.
let barTimer = null;
let swipe = null;

function enterFull() {
  $("screen").classList.add("full", "show-bar");
  document.body.classList.add("in-full");
  userZoom = null;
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
  userZoom = null;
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
  screenHeight = clamp(screenDrag.height + event.clientY - screenDrag.y, MIN_MEMORY, window.innerHeight * 0.6);
  sizeBoard();
  followCursor(false);
});
$("screen-handle").addEventListener("pointerup", () => (screenDrag = null));

// The chat sits under the logic and folds to its head, its last line and the input.
// Dragged, it follows the finger and stays where it is let go; let go near its folded
// height, it folds. Taller, it first folds the logic away and then makes the memory
// smaller, so nothing covers anything.
let foldedHeight = 0; // the chat's height folded, measured whenever it is folded

// The height of what always stays between the top and the chat besides the memory.
function underMemory() {
  return $("screen-handle").offsetHeight + $("caption").offsetHeight + $("player").offsetHeight;
}

// The tallest the chat may be: everything but the smallest memory.
function chatRoom() {
  return Math.max(foldedHeight, $("app").clientHeight - MIN_MEMORY - underMemory());
}

// Give the chat a height, or fold it (null, or close to folded).
function placeChat(height) {
  const chat = $("chat");
  if (!phone.matches || height === null || height < foldedHeight + 16) {
    chat.dataset.sheet = "line";
    chat.style.height = "";
  } else {
    chat.dataset.sheet = "open";
    chat.style.height = `${Math.round(Math.min(height, chatRoom()))}px`;
    $("log").scrollTop = $("log").scrollHeight;
  }
  sizeBoard();
}

// The memory and the chat change size together; the folded height is measured when folded.
const sizeTogether = new ResizeObserver(() => {
  const chat = $("chat");
  if (chat.dataset.sheet === "line" && !chat.style.height) foldedHeight = chat.offsetHeight;
  if (phone.matches) sizeBoard();
});
sizeTogether.observe($("chat"));
sizeTogether.observe($("app"));

let sheetDrag = null;
function startSheetDrag(event) {
  if (event.target.closest("button")) return;
  sheetDrag = { y: event.clientY, height: $("chat").offsetHeight, moved: false };
  $("chat").classList.add("dragging");
  event.currentTarget.setPointerCapture(event.pointerId);
}
function moveSheet(event) {
  if (!sheetDrag) return;
  const pulled = sheetDrag.y - event.clientY;
  if (Math.abs(pulled) > 6) sheetDrag.moved = true;
  $("chat").style.height = `${clamp(sheetDrag.height + pulled, foldedHeight, chatRoom())}px`;
  sizeBoard();
}
function endSheetDrag() {
  if (!sheetDrag) return;
  const chat = $("chat");
  chat.classList.remove("dragging");
  const moved = sheetDrag.moved;
  sheetDrag = null;
  if (moved) placeChat(chat.offsetHeight);
  else toggleChat();
}
// A tap opens the folded chat halfway and folds an open one.
function toggleChat() {
  if ($("chat").dataset.sheet === "line") placeChat((foldedHeight + chatRoom()) / 2);
  else placeChat(null);
}
for (const grip of [$("chat-handle"), $("chat-head")]) {
  grip.addEventListener("pointerdown", startSheetDrag);
  grip.addEventListener("pointermove", moveSheet);
  grip.addEventListener("pointerup", endSheetDrag);
  grip.addEventListener("pointercancel", endSheetDrag);
}
$("recent").onclick = toggleChat;

// Typing does not open the chat: the memory, the caption and the logic stay above the keyboard.
$("message").addEventListener("focus", () => {
  const typing = phone.matches && !document.body.classList.contains("no-key");
  $("app").classList.toggle("typing", typing);
});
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
  const chat = $("chat");
  placeChat(chat.dataset.sheet === "open" ? chat.offsetHeight : null);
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
