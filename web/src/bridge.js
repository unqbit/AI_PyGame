// Browser side of the game: the login dialog, the chat panel, sending requests to
// the AI provider, and the memory game's board and playback controls.
//
// Python (running in WebAssembly) builds every request body and reads every
// response. This file only moves strings between Python, the page and the
// provider's official SDK. Every value crossing to or from Python is JSON with
// only ASCII characters, so non-ASCII text cannot be garbled on the way. The API key lives in this module's memory and is
// never handed to Python, stored in the browser, or sent anywhere but the provider.

import Anthropic from "@anthropic-ai/sdk";
// The address of each provider. The build allows the page to connect to these only.
import AI_HOSTS from "../ai-hosts.json";

const $ = (id) => document.getElementById(id);

let apiKey = null;
let settings = null;
const playerMessages = [];
let response = null;
let stopRequest = null; // ends the request on its way, when its key is erased
const practiceCommands = [];

// One sender per provider. Each takes a request body and resolves to a response object.
// `signal` stops the request.
const senders = {
  anthropic: async (body, signal) => {
    const client = new Anthropic({ apiKey, baseURL: AI_HOSTS.anthropic, dangerouslyAllowBrowser: true });
    return client.beta.messages.create(body, { signal });
  },
};

function describeError(err) {
  if (err instanceof Anthropic.APIUserAbortError) return "키를 지워서 AI에게 보내던 것을 멈췄어요.";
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
  $("chat").classList.toggle("busy", busy);
  // Without a key the chat stays locked.
  if (!apiKey) return;
  // Read-only rather than disabled, so a phone keeps its keyboard open while the AI answers.
  $("message").disabled = false;
  $("message").readOnly = busy;
  $("send").disabled = busy;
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
  $("key-problem").textContent = "";
  $("forget-key").hidden = false;
  document.body.classList.remove("no-key");
  $("message").placeholder = "AI에게 어떻게 풀지 말해 주세요";
  setBusy(false);
}

// The button only fills the field; the player still presses 들어가기.
async function pasteKey() {
  $("key-problem").textContent = "";
  try {
    $("key").value = (await navigator.clipboard.readText()).trim();
  } catch {
    $("key-problem").textContent = "브라우저가 붙여 넣기를 막았어요. 키 칸에 직접 붙여 넣어 주세요.";
    $("key").focus();
  }
}

// Erase the key at once, also from a request on its way, and ask for a key again.
// Everything the player did in the stage stays.
function forgetKey() {
  apiKey = null;
  settings = null;
  playerMessages.length = 0;
  if (stopRequest) stopRequest.abort();
  $("key").value = "";
  $("forget-key").hidden = true;
  lockChat();
  $("login").showModal();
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
const CORNER = 14; // length of each arm of the cursor's corner brackets
const GAP = 5; // margin right of and under the board, so the cursor is not cut off there
const ROWS_GAP = 30; // space between the memory and the result row
const phone = window.matchMedia("(max-width: 900px)");

let latest = null; // the last state Python sent
let board = null; // what the screen shows: that state, or the select screen made from it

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
  const bottom = state.answers.length > 0 ? answerY + CELL : HEAD + rows * CELL;
  const under = [];
  for (const address of state.answers) {
    let column = address % PER_ROW;
    while (under.includes(column)) column = (column + 1) % columns;
    under.push(column);
  }
  return { columns, rows, resultY, answerY, under, width: LABEL + columns * CELL + GAP, height: bottom + GAP };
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

// The cursor: a bracket on each corner of its cell, so it never looks like the full
// frame of a matching result cell.
function drawCursor(x, y) {
  const right = x + CELL;
  const bottom = y + CELL;
  const corners = [
    `M${x} ${y + CORNER}V${y}H${x + CORNER}`,
    `M${right - CORNER} ${y}H${right}V${y + CORNER}`,
    `M${right} ${bottom - CORNER}V${bottom}H${right - CORNER}`,
    `M${x + CORNER} ${bottom}H${x}V${bottom - CORNER}`,
  ];
  return svg("path", { id: "cursor", d: corners.join("") });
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
    if (address === state.cursor) kinds.push("pointed");
    const { x, y } = corner(address);
    const cell = drawBox(x, y, state.cells[address], kinds);
    cell.dataset.address = hex(address);
    parts.push(cell);
  }
  // The result row shows the target cells as they are now, each with its address over it;
  // the target row shows what they must become.
  if (state.answers.length > 0) {
    parts.push(label(LABEL - 10, place.resultY + CELL / 2, "결과", "label"));
    parts.push(label(LABEL - 10, place.answerY + CELL / 2, "목표", "label"));
  }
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
    parts.push(drawCursor(x, y));
  }
  $("memory").setAttribute("viewBox", `0 0 ${place.width} ${place.height}`);
  $("memory").replaceChildren(...parts);
  sizeBoard();
}

// ---- The select screen ----
// The game's own screen without the chat: the same board, cursor, caption, player and
// list, drawn from the stages instead of a run. The first stage is in cell 00 and every
// cell shows its number. A number without a stage, or a stage that cannot start, is gray
// like a read-only cell. Nothing can be changed here: a cell, a line or the player only
// moves the cursor, and ▶ goes into the stage under it when that stage is open.

const STAGE_ROW = 8; // the board has whole rows of this many cells
let chosen = null; // the stage the cursor is on; null puts it on the last cleared one

const selecting = () => document.body.classList.contains("selecting");

// The select screen in the shape of a game state, so the same code draws both.
function selectState(state) {
  const stages = state.stages;
  if (chosen === null) chosen = state.lastCleared ?? 0;
  const count = Math.ceil(stages.length / STAGE_ROW) * STAGE_ROW;
  const cells = [];
  const gray = [];
  for (let address = 0; address < count; address++) {
    const stage = stages[address];
    cells.push(hex(address));
    if (!stage || !stage.open) gray.push(address);
  }
  const logic = stages.map((stage) => {
    let note = "";
    if (!stage.open) note = "잠김";
    else if (stage.cleared) note = "성공";
    return { number: stage.number, text: stage.title, note };
  });
  return {
    ...state,
    cells,
    readonly: gray,
    answers: [],
    goal: [],
    cursor: chosen,
    held: null,
    logic,
    line: chosen,
    position: chosen,
    total: stages.length - 1,
    stop: "",
    error: false,
    playing: false,
    verdict: null,
    message: "",
  };
}

// Cells with a stage can be clicked, and cleared ones have a green number.
function markStages(stages) {
  const cells = $("memory").querySelectorAll("g[data-address]");
  stages.forEach((stage, index) => {
    cells[index].classList.add("choosable");
    cells[index].classList.toggle("cleared", stage.cleared);
    cells[index].onclick = () => choose(index);
  });
}

// Move the cursor to a stage. The ends of the board stop it.
function choose(index) {
  chosen = clamp(index, 0, latest.stages.length - 1);
  renderPractice(latest);
}

function showSelect(on) {
  document.body.classList.toggle("selecting", on);
  if (on) chosen = null;
  // The two screens have boards of different heights, so a dragged height stays on its own.
  screenHeight = null;
  leaveFull();
  resetView();
  if (latest) renderPractice(latest);
  placeChat(null);
}

// ▶ starts the stage from the beginning.
function enterStage() {
  if (!latest.stages[chosen].open) return;
  command({ do: "stage", index: chosen });
  showSelect(false);
}

// 포기 asks first. Only a yes gives the stage up and goes back to the select screen.
$("back-select").onclick = () => $("give-up").showModal();
$("give-up-no").onclick = () => $("give-up").close();
$("give-up-yes").onclick = () => {
  $("give-up").close();
  command({ do: "stop" });
  showSelect(true);
};

// The small lock beside a stage that cannot start.
function drawLock() {
  const lock = svg("svg", { class: "lock", viewBox: "0 0 24 24", "aria-hidden": "true" });
  lock.append(svg("path", { d: "M5 10h14v11H5z" }));
  lock.append(svg("path", { class: "ring", d: "M8 10V7a4 4 0 0 1 8 0v3" }));
  return lock;
}

// A logic line: its number, its text and the steps it took. Clicking it goes to just before it.
function drawLine(line, index, state) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "line";
  const number = document.createElement("span");
  number.className = "num";
  number.textContent = line.number ?? index + 1;
  const range = document.createElement("span");
  range.className = "range";
  if (line.note !== undefined) range.textContent = line.note;
  else if (line.from === null) range.textContent = "실행 안 됨";
  else if (line.from === line.to) range.textContent = `스텝 ${line.from}`;
  else range.textContent = `스텝 ${line.from}~${line.to}`;
  button.append(number, line.text, range);
  if (line.note === "잠김") {
    button.classList.add("locked");
    range.prepend(drawLock());
  }
  button.onclick = () => (selecting() ? choose(index) : command({ do: "line", index }));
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

function renderPractice(sent) {
  latest = sent;
  const state = selecting() ? selectState(sent) : sent;
  board = state;
  $("stage-name").textContent = state.title;
  const limited = state.limits !== null;
  $("limits").textContent = limited ? `남은 메시지 ${state.left} / ${state.limits.messages} · 메시지당 ${state.limits.tokens}토큰` : "제한 없음";
  $("left").textContent = limited ? `메시지 ${state.left}/${state.limits.messages} · ${state.limits.tokens}토큰` : "제한 없음";
  drawMemory(state);
  if (selecting()) markStages(state.stages);
  $("logic-title").textContent = selecting() ? "단계" : "로직";
  $("logic-note").textContent = selecting() ? "고르고 ▶를 누르면 시작" : "AI가 적음 · 줄을 누르면 그 줄 직전으로";
  $("run").setAttribute("aria-label", selecting() ? "들어가기" : "실행");
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  $("no-logic").hidden = state.logic.length > 0;
  $("seek").max = state.total;
  $("seek").value = state.position;
  $("step").textContent = progressText(state);
  $("count").textContent = countText(state);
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
  const canRun = !selecting() || state.stages[chosen].open;
  $("run").disabled = !canRun;
  $("full-run").disabled = !canRun;
  $("retry").disabled = false;
  drawVerdict(state);
  drawCaption(state);
  drawFullBar(state);
  followCursor(state.playing);
  showCurrentLine();
}

// Where the player is: the step of the run, or the stage on the select screen.
function progressText(state) {
  if (selecting()) return `${state.position + 1} / ${state.stages.length}`;
  return `${state.position} / ${state.total}`;
}
const countText = (state) => `${selecting() ? "단계" : "스텝"} ${progressText(state)}`;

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
  return line ? `${line.number ?? state.line + 1} ${line.text}` : "";
}

// The caption: the running logic line.
function drawCaption(state) {
  $("caption-line").textContent = lineName(state);
}

// Without a key the AI is off. The chat stays, but sending needs a key: trying to
// write opens the login dialog again.
function lockChat() {
  document.body.classList.add("no-key");
  $("message").disabled = false;
  $("message").readOnly = true;
  $("message").placeholder = "AI와 대화하려면 로그인이 필요해요";
  $("send").disabled = true;
}

function startWithoutKey() {
  // A key typed but not used does not stay in the field.
  $("key").value = "";
  $("login").close();
  lockChat();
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
// box. The wheel (or a trackpad pinch) and two fingers change the size, and the mouse or
// one finger moves the board anywhere, whatever its size. While the view follows the
// cursor, the cursor's cell is kept in sight; moving the board by hand stops that until
// 따라가기 or 실행.

let userZoom = null; // the size the wheel or two fingers chose; null uses the default size
let pan = null; // where the board's top left corner was moved to; null is its usual place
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
  if (phone.matches) return clamp($("view").clientWidth / boardSize().width, 0.7, 2.2);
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
  // On a wide screen the view keeps the board's drawn height, so zooming happens inside it.
  $("view").style.height = inFull() || phone.matches ? "" : `${height + 2 * TOP}px`;
  const z = currentZoom();
  $("memory").setAttribute("width", width * z);
  $("memory").setAttribute("height", height * z);
  placeBoard(false);
}

const TOP = 8; // space over the board on a wide screen

// The size of the board and of its view, across and down.
function sizes() {
  const { width, height } = boardSize();
  const z = currentZoom();
  const view = $("view");
  return { width: width * z, height: height * z, viewWidth: view.clientWidth, viewHeight: view.clientHeight };
}

// The board's usual place: the top left on a wide screen, else the middle if it fits.
function home() {
  if (!phone.matches && !inFull()) return { x: 0, y: TOP };
  const { width, height, viewWidth, viewHeight } = sizes();
  return { x: Math.max(0, (viewWidth - width) / 2), y: Math.max(0, (viewHeight - height) / 2) };
}

// The board goes anywhere, as long as a cell's width of it stays in the view.
function keepInView({ x, y }) {
  const { width, height, viewWidth, viewHeight } = sizes();
  return { x: clamp(x, CELL - width, viewWidth - CELL), y: clamp(y, CELL - height, viewHeight - CELL) };
}

const boardPlace = () => (pan === null ? home() : keepInView(pan));

function placeBoard(smooth) {
  const { x, y } = boardPlace();
  $("memory").classList.toggle("glide", smooth);
  $("memory").style.transform = `translate(${x}px, ${y}px)`;
  showFollowButton();
}

function moveBoard(x, y) {
  pan = keepInView({ x, y });
  placeBoard(false);
}

// Back to the usual size and place.
function resetView() {
  userZoom = null;
  pan = null;
  following = true;
  sizeBoard();
}

// 따라가기 shows once the player moved or resized the board.
function showFollowButton() {
  $("to-cursor").hidden = following && userZoom === null;
}

// 따라가기 brings everything back at once: the usual size, and the cursor in sight.
function followAgain() {
  resetView();
  followCursor(true, true);
}

// Along one way: the middle of the view for a cell, without leaving an empty edge.
function centered(cell, size, view, usual) {
  return size > view ? clamp(view / 2 - cell, view - size, 0) : usual;
}

// Move the board so the cursor's cell is in sight, in the middle of the view. `always`
// tidies the board's place even when the cell is already in sight.
function followCursor(smooth, always = false) {
  if (!following || !$("cursor")) return;
  const z = currentZoom();
  const { width, height, viewWidth, viewHeight } = sizes();
  const cell = corner(board.cursor);
  const now = boardPlace();
  const left = now.x + cell.x * z;
  const top = now.y + cell.y * z;
  const seen = left >= 0 && top >= 0 && left + CELL * z <= viewWidth && top + CELL * z <= viewHeight;
  if (seen && !always) return;
  const usual = home();
  pan = {
    x: centered((cell.x + CELL / 2) * z, width, viewWidth, usual.x),
    y: centered((cell.y + CELL / 2) * z, height, viewHeight, usual.y),
  };
  placeBoard(smooth);
}

function setFollowing(on) {
  following = on;
  if (on) followCursor(true, true);
  showFollowButton();
}

// Change the size, keeping the point (x, y) of the view where it was.
function setZoom(next, x, y) {
  const before = currentZoom();
  const now = boardPlace();
  userZoom = clamp(next, 0.4, 3);
  const scale = currentZoom() / before;
  pan = { x: x - (x - now.x) * scale, y: y - (y - now.y) * scale };
  sizeBoard();
  pan = boardPlace();
}

// Fingers, mouse drags and taps on the view.
const touches = new Map();
let pinch = null;
let press = null;

function viewPoint(x, y) {
  const rect = $("view").getBoundingClientRect();
  return { x: x - rect.left, y: y - rect.top };
}

// The distance between two fingers and the point between them.
function twoFingers() {
  const [a, b] = [...touches.values()];
  return { distance: Math.hypot(a.x - b.x, a.y - b.y), middle: viewPoint((a.x + b.x) / 2, (a.y + b.y) / 2) };
}

// One finger or the mouse starts moving the board from where it is now.
function startPress(x, y, dragging) {
  press = { x, y, dragging, from: boardPlace() };
}

function onPointerDown(event) {
  if (event.button !== 0) return;
  // A first finger starts afresh, so a finger whose end was missed is not kept.
  if (event.isPrimary) touches.clear();
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  startPress(event.clientX, event.clientY, false);
  // On the select screen a cell is a button of its own.
  press.onCell = selecting() && event.target.closest("g[data-address]") !== null;
  if (touches.size === 2) {
    pinch = { ...twoFingers(), zoom: currentZoom() };
    press = null;
  }
}

function onPointerMove(event) {
  if (!touches.has(event.pointerId)) return;
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (pinch && touches.size === 2) {
    // Two fingers change the size and carry the board along.
    const { distance, middle } = twoFingers();
    setZoom((pinch.zoom * distance) / pinch.distance, pinch.middle.x, pinch.middle.y);
    const now = boardPlace();
    moveBoard(now.x + middle.x - pinch.middle.x, now.y + middle.y - pinch.middle.y);
    pinch.middle = middle;
    return;
  }
  if (!press) return;
  const dx = event.clientX - press.x;
  const dy = event.clientY - press.y;
  if (!press.dragging) {
    // A small shake is still a click or a tap.
    if (Math.hypot(dx, dy) < 5) return;
    press.dragging = true;
    $("view").classList.add("dragging");
    $("view").setPointerCapture(event.pointerId);
  }
  following = false;
  moveBoard(press.from.x + dx, press.from.y + dy);
}

function onPointerUp(event) {
  if (!touches.delete(event.pointerId)) return;
  if (pinch && touches.size === 1) {
    // The finger that stays goes on moving the board.
    const [rest] = [...touches.values()];
    startPress(rest.x, rest.y, true);
  }
  if (touches.size < 2) pinch = null;
  if (touches.size > 0) return;
  $("view").classList.remove("dragging");
  const tapped = press && !press.dragging && !press.onCell && event.type === "pointerup";
  press = null;
  // A finger's tap in full screen shows or hides the bar. Moving and resizing leave it alone.
  if (tapped && inFull() && event.pointerType !== "mouse") toggleBar();
}

$("view").addEventListener("pointerdown", onPointerDown);
$("view").addEventListener("pointermove", onPointerMove);
// The whole page, because the board may be drawn again under a finger that is still down.
document.addEventListener("pointerup", onPointerUp);
document.addEventListener("pointercancel", onPointerUp);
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
$("to-cursor").onclick = followAgain;

// Full screen: the memory and its two rows fill the screen. The device decides the orientation.
let barTimer = null;
let swipe = null;

function enterFull() {
  $("screen").classList.add("full", "show-bar");
  document.body.classList.add("in-full");
  const screen = $("screen");
  if (document.fullscreenEnabled && screen.requestFullscreen) screen.requestFullscreen().catch(() => {});
  resetView();
  followCursor(false);
  hideBarSoon();
}

function leaveFull() {
  if (!inFull()) return;
  $("screen").classList.remove("full", "show-bar", "hide-pointer");
  document.body.classList.remove("in-full");
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  resetView();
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

// The bar gets out of the way when the mouse rests. With fingers it does so only while the
// logic plays; otherwise it changes only by a tap.
function hideBarSoon() {
  clearTimeout(barTimer);
  barTimer = setTimeout(() => {
    if (!inFull()) return;
    // A tapped button keeps :hover after the finger left, so only the mouse asks for it.
    if (mouseInFull ? $("full-bar").matches(":hover") : !board.playing) return;
    $("screen").classList.remove("show-bar");
    $("screen").classList.toggle("hide-pointer", mouseInFull);
  }, 2500);
}

let mouseInFull = false;
$("screen").addEventListener("pointerdown", (event) => {
  mouseInFull = event.pointerType === "mouse";
});
$("screen").addEventListener("pointermove", (event) => {
  if (!inFull() || event.pointerType !== "mouse") return;
  mouseInFull = true;
  showBar();
});

function drawFullBar(state) {
  $("full-seek").max = state.total;
  $("full-seek").value = state.position;
  $("full-step").textContent = countText(state);
  $("full-run").classList.toggle("playing", state.playing);
  $("full-run").setAttribute("aria-label", state.playing ? "중지" : "실행");
}

$("full").onclick = enterFull;
$("exit").onclick = leaveFull;
$("full-bar").addEventListener("pointerdown", hideBarSoon);
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement) leaveFull();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") leaveFull();
});
// A quick swipe down in full screen leaves it, unless the board was made bigger: then a
// finger only moves the board.
$("screen").addEventListener("touchstart", (event) => {
  const one = event.touches.length === 1 && userZoom === null;
  swipe = one ? { x: event.touches[0].clientX, y: event.touches[0].clientY, time: event.timeStamp } : null;
});
$("screen").addEventListener("touchend", (event) => {
  if (!swipe || !inFull()) return;
  const end = event.changedTouches[0];
  const quick = event.timeStamp - swipe.time < 300;
  if (quick && end.clientY - swipe.y > 90 && Math.abs(end.clientX - swipe.x) < 60) leaveFull();
  swipe = null;
});

// ---- Phone: the memory's height, the chat sheet and typing ----

// Dragging the handle under the memory up makes the memory smaller and the logic bigger.
let screenDrag = null;
$("screen-handle").addEventListener("pointerdown", (event) => {
  screenDrag = { y: event.clientY, height: $("view").clientHeight };
  $("screen-handle").classList.add("held");
  $("screen-handle").setPointerCapture(event.pointerId);
});
$("screen-handle").addEventListener("pointermove", (event) => {
  if (!screenDrag) return;
  screenHeight = clamp(screenDrag.height + event.clientY - screenDrag.y, MIN_MEMORY, window.innerHeight * 0.6);
  sizeBoard();
  followCursor(false);
});
function endScreenDrag() {
  screenDrag = null;
  $("screen-handle").classList.remove("held");
}
$("screen-handle").addEventListener("pointerup", endScreenDrag);
$("screen-handle").addEventListener("pointercancel", endScreenDrag);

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
  // On a wide screen the chat has its own place and is not dragged.
  if (!phone.matches || event.target.closest("button")) return;
  const height = $("chat").offsetHeight;
  sheetDrag = { y: event.clientY, height, moved: false };
  // Keep this height while the messages appear; without it the chat jumps to its full height.
  $("chat").style.height = `${height}px`;
  $("chat").classList.add("dragging");
  $("chat-handle").classList.add("held");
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
  $("chat-handle").classList.remove("held");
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

// On a phone the page itself never scrolls. Without this, a finger on a part with nothing
// to scroll moves the page: the address bar comes down and covers the top bar.
function canScroll(element) {
  for (let box = element; box; box = box.parentElement) {
    const scrolls = ["auto", "scroll"].includes(getComputedStyle(box).overflowY);
    // One pixel over is only rounding: there is nothing to scroll to.
    if (scrolls && box.scrollHeight > box.clientHeight + 1) return true;
  }
  return false;
}

function holdPage(event) {
  // While a handle is held, the whole gesture is its own, also past its end and back.
  if (screenDrag || sheetDrag) {
    if (event.cancelable) event.preventDefault();
    return;
  }
  // Two fingers, or a page already made bigger, belong to the browser's own zoom.
  const zooming = event.touches.length > 1 || (window.visualViewport?.scale ?? 1) > 1;
  if (!phone.matches || zooming || !event.cancelable) return;
  // Inputs need the finger: the progress bar is dragged and a long text slides sideways.
  if (event.target.closest("input") || canScroll(event.target)) return;
  event.preventDefault();
}
document.addEventListener("touchmove", holdPage, { passive: false });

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

// On the select screen the player moves the cursor between the stages, and ▶ goes in.
const seek = (to) => (selecting() ? choose(to) : command({ do: "seek", to }));
const run = () => {
  if (selecting()) {
    enterStage();
    return;
  }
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
$("paste-key").onclick = pasteKey;
$("forget-key").onclick = forgetKey;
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
    if (!apiKey) {
      response = toPython({ ok: false, error: "API 키가 없어서 AI에게 보내지 않았어요." });
      return;
    }
    stopRequest = new AbortController();
    senders[settings.provider](JSON.parse(json), stopRequest.signal)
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
