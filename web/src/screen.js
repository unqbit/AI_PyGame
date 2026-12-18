// 메모리 화면이다. 보드 페이지와 메모리 페이지가 같은 코드로 그린다.
//
// 그리는 것: SVG 메모리, 커서, 결과 줄과 기대값 줄, 오른쪽(휴대폰은 아래) 목록,
// 재생 막대, 자막, 전체 화면. 다루는 것: 휠과 두 손가락으로 크기 바꾸기, 마우스와
// 한 손가락으로 메모리 옮기기, 커서 따라가기, 휴대폰의 메모리 높이 손잡이.
//
// 페이지는 setupScreen으로 버튼이 할 일을 한 번 주고, 그릴 것이 바뀔 때마다
// drawScreen에 화면 상태를 넘긴다. 이 파일은 그 상태만 보고 그린다.

import { $, clamp, hex, phone } from "./util.js";

let board = null; // 지금 그린 화면 상태
// 페이지가 준 버튼의 할 일: run, stop, seek(to), line(index), speed(), cell(index), runLabel
let actions = null;
// 손잡이(메모리 높이, 대화창)를 잡고 있는가. 잡고 있는 동안은 페이지가 움직이지 않는다.
export const grip = { held: false };

const SVG = "http://www.w3.org/2000/svg";
const CELL = 52; // 배율 1에서 칸 하나의 너비와 높이
const HEAD = 28; // 칸 위에 열 머리글을 적을 자리
const LABEL = 50; // 칸 왼쪽에 행 이름과 결과/기대값을 적을 자리
const PER_ROW = 16;
const CORNER = 14; // 커서 모서리 꺾쇠의 팔 길이
const GAP = 5; // 메모리 오른쪽과 아래의 여백. 없으면 그쪽에서 커서가 잘린다
const ROWS_GAP = 30; // 메모리와 결과 줄 사이 간격

function svg(name, attributes, text) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

// 배율 1에서 메모리 위 모든 것의 자리를 정한다. 결과 줄과 기대값 줄은 메모리 아래에
// 있고, 기대값 칸은 저마다 자기 열 아래에 놓인다.
function layout(state) {
  const columns = Math.min(state.cells.length, PER_ROW);
  const rows = Math.ceil(state.cells.length / PER_ROW);
  const resultY = HEAD + rows * CELL + ROWS_GAP;
  const expectedY = resultY + CELL + 8;
  const bottom = state.expected_addresses.length > 0 ? expectedY + CELL : HEAD + rows * CELL;
  const under = [];
  for (const address of state.expected_addresses) {
    let column = address % PER_ROW;
    while (under.includes(column)) column = (column + 1) % columns;
    under.push(column);
  }
  return { columns, rows, resultY, expectedY, under, width: LABEL + columns * CELL + GAP, height: bottom + GAP };
}

// 메모리 칸의 왼쪽 위 모서리를 돌려준다.
function corner(address) {
  return { x: LABEL + (address % PER_ROW) * CELL, y: HEAD + Math.floor(address / PER_ROW) * CELL };
}

// 가운데에 값이 있는 상자를 그린다. 상자는 모두 이 함수로 그린다.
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

// 커서를 그린다. 칸의 네 모서리에 꺾쇠만 그려서, 맞은 결과 칸의 테두리와
// 헷갈리지 않게 한다.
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
  // 쓰기가 거절되면 그 칸에서 중단하고, 그 칸이 빨개진다.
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
  // 결과 줄은 기대값 칸의 지금 값(결과값)을 위에 주소를 달아 보여 주고,
  // 기대값 줄은 그 칸이 되어야 할 값을 보여 준다.
  if (state.expected_addresses.length > 0) {
    parts.push(label(LABEL - 10, place.resultY + CELL / 2, "결과", "label"));
    parts.push(label(LABEL - 10, place.expectedY + CELL / 2, "기대값", "label"));
  }
  state.expected_addresses.forEach((address, index) => {
    const x = LABEL + place.under[index] * CELL;
    const where = { class: "head address", x: x + CELL / 2, y: place.resultY - 9, "text-anchor": "middle" };
    parts.push(svg("text", where, hex(address)));
    const value = state.cells[address];
    const kinds = ["result"];
    if (state.verdict) kinds.push(value === state.expected[index] ? "match" : "mismatch");
    parts.push(drawBox(x, place.resultY, value, kinds));
    parts.push(drawBox(x, place.expectedY, state.expected[index], ["expected"]));
  });
  if (state.cursor !== null) {
    const { x, y } = corner(state.cursor);
    parts.push(drawCursor(x, y));
  }
  $("memory").setAttribute("viewBox", `0 0 ${place.width} ${place.height}`);
  $("memory").replaceChildren(...parts);
  sizeBoard();
}

// 시작할 수 없는 메모리 옆에 그리는 작은 자물쇠.
function drawLock() {
  const lock = svg("svg", { class: "lock", viewBox: "0 0 24 24", "aria-hidden": "true" });
  lock.append(svg("path", { d: "M5 10h14v11H5z" }));
  lock.append(svg("path", { class: "ring", d: "M8 10V7a4 4 0 0 1 8 0v3" }));
  return lock;
}

// 로직 한 줄. 번호, 글, 그 줄이 걸린 스텝을 보여 준다. 누르면 그 줄 바로 앞으로 간다.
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
  button.onclick = () => actions.line(index);
  if (index === state.line) item.classList.add(state.error ? "stopped" : "current");
  item.append(button);
  return item;
}

// 로직 목록 안에서 실행 중인 줄이 보이게 스크롤한다.
function showCurrentLine() {
  const item = $("logic").querySelector("li.current, li.stopped");
  if (!item) return;
  const list = $("logic-card");
  const top = item.offsetTop - list.offsetTop;
  if (top < list.scrollTop || top + item.offsetHeight > list.scrollTop + list.clientHeight) {
    list.scrollTop = top - (list.clientHeight - item.offsetHeight) / 2;
  }
}

// 실행이 끝난 결과를 게임처럼 점수 없이 보여 준다. 초록이나 빨강의 한 줄이다.
function drawVerdict(state) {
  let kind = "";
  let word = "";
  let text = "";
  if (state.error) [kind, word, text] = ["mismatch", "중단", state.stop];
  else if (state.verdict === "match") [kind, word, text] = ["match", "성공", "결과 줄이 기대값 줄과 같아요"];
  else if (state.verdict === "mismatch") [kind, word] = ["mismatch", "일치하지 않아요"];
  $("app").classList.toggle("match", kind === "match");
  $("app").classList.toggle("mismatch", kind === "mismatch");
  $("app").classList.toggle("stopped", state.error);
  const verdict = $("verdict");
  verdict.className = kind;
  verdict.replaceChildren();
  if (kind) {
    const strong = document.createElement("b");
    strong.textContent = word;
    verdict.append(strong, text);
  }
  // 보드 페이지에는 레지스터가 없다.
  $("register").hidden = kind !== "" || state.register === undefined;
  $("phone-verdict").textContent = [word, text].filter(Boolean).join(" · ");
}

// 실행 중인 로직 줄을 적힌 그대로 돌려준다("4 쓰기" 꼴). 페이지는 줄이 무엇을
// 하는지 풀어 주지 않는다. 로직을 읽는 것은 플레이어와 AI의 몫이다.
function lineName(state) {
  const line = state.line === null ? null : state.logic[state.line];
  return line ? `${line.number ?? state.line + 1} ${line.text}` : "";
}

// ---- 메모리 보기: 크기, 커서 따라가기, 끌기, 전체 화면 ----
// 넓은 화면에서는 메모리가 크기를 그대로 지킨다. 휴대폰과 전체 화면에서는 상자를 채운다.
// 휠(또는 트랙패드 핀치)과 두 손가락은 크기를 바꾸고, 마우스나 한 손가락은 크기와
// 상관없이 메모리를 어디로든 옮긴다. 커서를 따라가는 동안에는 커서 칸이 늘 보인다.
// 손으로 메모리를 옮기면 따라가기나 실행을 누를 때까지 따라가지 않는다.

let userZoom = null; // 휠이나 두 손가락으로 고른 크기. null이면 기본 크기를 쓴다
let pan = null; // 메모리의 왼쪽 위 모서리를 옮긴 자리. null이면 원래 자리다
let following = true;
let screenHeight = null; // 플레이어가 손잡이를 끈 뒤의 휴대폰 메모리 높이

const inFull = () => $("screen").classList.contains("full");

function boardSize() {
  const box = $("memory").viewBox.baseVal;
  return { width: box.width, height: box.height };
}

// 메모리 전체가 상자 안에 다 보이는 크기.
function fitZoom() {
  const { width, height } = boardSize();
  const view = $("view");
  return Math.min(view.clientWidth / width, view.clientHeight / height);
}

// 기본 크기. 넓은 화면에서는 그린 그대로, 휴대폰과 전체 화면에서는 상자를 채운다.
function defaultZoom() {
  if (inFull()) return 0.94 * fitZoom();
  if (phone.matches) return clamp($("view").clientWidth / boardSize().width, 0.7, 2.2);
  return 1;
}

function currentZoom() {
  return userZoom === null ? defaultZoom() : clamp(userZoom, 0.4, 3);
}

export const MIN_MEMORY = 90; // 휴대폰의 메모리는 이보다 작아지지 않는다

// 휴대폰에서는 메모리가 위쪽을 차지한다. 메모리 전체가 들어갈 만큼 높되 화면의 42%를
// 넘지 않는다. 대화창이 자리를 쓰면 메모리는 MIN_MEMORY까지 작아진다.
function placeScreen() {
  if (!phone.matches || !board) return;
  const { width, height } = boardSize();
  const fill = height * Math.min($("view").clientWidth / width, 2.2);
  // 짧은 화면(가로로 든 휴대폰)에서는 메모리를 줄여, 로직과 입력칸이 들어가게 한다.
  const share = window.innerHeight < 520 ? 0.3 : 0.42;
  const wanted = screenHeight ?? Math.min(fill, window.innerHeight * share);
  const room = $("app").clientHeight - underMemory() - ($("chat")?.offsetHeight ?? 0);
  const memory = Math.max(MIN_MEMORY, Math.min(wanted, room));
  document.documentElement.style.setProperty("--screen-height", `${Math.round(memory)}px`);
}

export function sizeBoard() {
  if (!board) return;
  placeScreen();
  const { width, height } = boardSize();
  // 넓은 화면에서는 보기 영역이 메모리의 그린 높이를 지켜서, 확대가 그 안에서 일어난다.
  $("view").style.height = inFull() || phone.matches ? "" : `${height + 2 * TOP}px`;
  const z = currentZoom();
  $("memory").setAttribute("width", width * z);
  $("memory").setAttribute("height", height * z);
  placeBoard(false);
}

const TOP = 8; // 넓은 화면에서 메모리 위의 여백

// 메모리와 보기 영역의 가로세로 크기.
function sizes() {
  const { width, height } = boardSize();
  const z = currentZoom();
  const view = $("view");
  return { width: width * z, height: height * z, viewWidth: view.clientWidth, viewHeight: view.clientHeight };
}

// 메모리의 원래 자리. 넓은 화면에서는 왼쪽 위, 아니면 들어갈 때 가운데다.
function home() {
  if (!phone.matches && !inFull()) return { x: 0, y: TOP };
  const { width, height, viewWidth, viewHeight } = sizes();
  return { x: Math.max(0, (viewWidth - width) / 2), y: Math.max(0, (viewHeight - height) / 2) };
}

// 메모리는 어디로든 갈 수 있지만, 칸 하나만큼은 보기 영역 안에 남긴다.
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

// 원래 크기와 자리로 되돌린다.
export function resetView() {
  userZoom = null;
  pan = null;
  following = true;
  sizeBoard();
}

// 플레이어가 메모리를 옮기거나 크기를 바꾸면 따라가기 버튼이 나온다.
function showFollowButton() {
  $("to-cursor").hidden = following && userZoom === null;
}

// 따라가기는 한 번에 다 되돌린다. 원래 크기로 돌리고 커서가 보이게 한다.
function followAgain() {
  resetView();
  followCursor(true, true);
}

// 한 방향으로, 빈 가장자리를 남기지 않고 칸을 보기 영역 가운데에 둔다.
function centered(cell, size, view, usual) {
  return size > view ? clamp(view / 2 - cell, view - size, 0) : usual;
}

// 커서 칸이 보기 영역 가운데에 보이게 메모리를 옮긴다. `always`면 칸이 이미 보여도
// 메모리 자리를 다시 맞춘다.
export function followCursor(smooth, always = false) {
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

// 커서를 다시 따라간다. 실행을 누를 때 쓴다.
export function startFollowing() {
  following = true;
  followCursor(true, true);
  showFollowButton();
}

// 보기 영역의 점 (x, y)를 제자리에 둔 채 크기를 바꾼다.
function setZoom(next, x, y) {
  const before = currentZoom();
  const now = boardPlace();
  userZoom = clamp(next, 0.4, 3);
  const scale = currentZoom() / before;
  pan = { x: x - (x - now.x) * scale, y: y - (y - now.y) * scale };
  sizeBoard();
  pan = boardPlace();
}

// 보기 영역 위의 손가락, 마우스 끌기, 탭을 다룬다.
const touches = new Map();
let pinch = null;
let press = null;

function viewPoint(x, y) {
  const rect = $("view").getBoundingClientRect();
  return { x: x - rect.left, y: y - rect.top };
}

// 두 손가락 사이 거리와 그 가운데 점.
function twoFingers() {
  const [a, b] = [...touches.values()];
  return { distance: Math.hypot(a.x - b.x, a.y - b.y), middle: viewPoint((a.x + b.x) / 2, (a.y + b.y) / 2) };
}

// 한 손가락이나 마우스가 메모리의 지금 자리에서 옮기기를 시작한다.
function startPress(x, y, dragging) {
  press = { x, y, dragging, from: boardPlace() };
}

function onPointerDown(event) {
  if (event.button !== 0) return;
  // 첫 손가락이면 새로 시작한다. 그래야 떼는 것을 놓친 손가락이 남지 않는다.
  if (event.isPrimary) touches.clear();
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  startPress(event.clientX, event.clientY, false);
  // 보드 페이지에서는 칸이 따로 버튼 노릇을 한다.
  press.onCell = actions.cell !== undefined && event.target.closest("g[data-address]") !== null;
  if (touches.size === 2) {
    pinch = { ...twoFingers(), zoom: currentZoom() };
    press = null;
  }
}

function onPointerMove(event) {
  if (!touches.has(event.pointerId)) return;
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (pinch && touches.size === 2) {
    // 두 손가락은 크기를 바꾸고 메모리도 함께 옮긴다.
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
    // 조금 흔들린 것은 아직 클릭이나 탭이다.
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
    // 남은 손가락이 이어서 메모리를 옮긴다.
    const [rest] = [...touches.values()];
    startPress(rest.x, rest.y, true);
  }
  if (touches.size < 2) pinch = null;
  if (touches.size > 0) return;
  $("view").classList.remove("dragging");
  const tapped = press && !press.dragging && !press.onCell && event.type === "pointerup";
  press = null;
  // 전체 화면에서 손가락으로 탭하면 막대를 보이거나 숨긴다. 옮기기와 크기 바꾸기는 막대를 건드리지 않는다.
  if (tapped && inFull() && event.pointerType !== "mouse") toggleBar();
}

$("view").addEventListener("pointerdown", onPointerDown);
$("view").addEventListener("pointermove", onPointerMove);
// 페이지 전체에 단다. 손가락이 아직 닿아 있는 동안 메모리가 다시 그려질 수 있기 때문이다.
document.addEventListener("pointerup", onPointerUp);
document.addEventListener("pointercancel", onPointerUp);
// 휠이나 트랙패드 핀치는 마우스 자리를 중심으로 크기를 바꾼다.
$("view").addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    const point = viewPoint(event.clientX, event.clientY);
    setZoom(currentZoom() * (event.deltaY < 0 ? 1.1 : 1 / 1.1), point.x, point.y);
  },
  { passive: false },
);

// 전체 화면. 메모리와 그 아래 두 줄이 화면을 채운다. 화면 방향은 기기가 정한다.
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

export function leaveFull() {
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

// 마우스가 멈추면 막대가 비켜 준다. 손가락일 때는 로직이 재생되는 동안만 그렇고,
// 그 밖에는 탭으로만 바뀐다.
function hideBarSoon() {
  clearTimeout(barTimer);
  barTimer = setTimeout(() => {
    if (!inFull()) return;
    // 탭한 버튼은 손가락을 뗀 뒤에도 :hover가 남아서, 마우스일 때만 :hover를 본다.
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
  $("full-step").textContent = state.count;
  $("full-run").classList.toggle("playing", state.playing);
  $("full-run").setAttribute("aria-label", state.playing ? "일시정지" : actions.runLabel);
}

$("full-bar").addEventListener("pointerdown", hideBarSoon);
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement) leaveFull();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") leaveFull();
});
// 전체 화면에서 아래로 빠르게 쓸면 나간다. 메모리를 키웠을 때는 예외로,
// 손가락은 메모리만 옮긴다.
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

// 메모리 아래 손잡이를 위로 끌면 메모리가 작아지고 로직이 커진다.
let screenDrag = null;
$("screen-handle").addEventListener("pointerdown", (event) => {
  screenDrag = { y: event.clientY, height: $("view").clientHeight };
  grip.held = true;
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
  grip.held = false;
  $("screen-handle").classList.remove("held");
}
$("screen-handle").addEventListener("pointerup", endScreenDrag);
$("screen-handle").addEventListener("pointercancel", endScreenDrag);

// 휴대폰에서는 페이지 자체가 스크롤되지 않는다. 이것이 없으면 스크롤할 것이 없는 곳에
// 손가락을 대도 페이지가 움직여, 주소창이 내려와 위쪽 막대를 가린다.
function canScroll(element) {
  for (let box = element; box; box = box.parentElement) {
    const scrolls = ["auto", "scroll"].includes(getComputedStyle(box).overflowY);
    // 1픽셀 넘는 것은 반올림일 뿐이고, 스크롤할 것이 없다.
    if (scrolls && box.scrollHeight > box.clientHeight + 1) return true;
  }
  return false;
}

function holdPage(event) {
  // 손잡이를 잡고 있는 동안은 끝을 지나갔다 돌아와도 그 동작 전체가 손잡이 몫이다.
  if (grip.held) {
    if (event.cancelable) event.preventDefault();
    return;
  }
  // 두 손가락이나 이미 확대된 페이지는 브라우저 자체 확대에 맡긴다.
  const zooming = event.touches.length > 1 || (window.visualViewport?.scale ?? 1) > 1;
  if (!phone.matches || zooming || !event.cancelable) return;
  // 입력 요소에는 손가락이 필요하다. 진행바는 끌고, 긴 글은 옆으로 민다.
  if (event.target.closest("input") || canScroll(event.target)) return;
  event.preventDefault();
}
document.addEventListener("touchmove", holdPage, { passive: false });

// 페이지를 키보드가 남긴 화면 부분에 맞춘다.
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
window.addEventListener("resize", sizeBoard);
fitPage();
// 메모리 말고 위쪽과 대화창 사이에 늘 남는 것들의 높이.
export function underMemory() {
  return $("screen-handle").offsetHeight + $("caption").offsetHeight + $("player").offsetHeight;
}

// 버튼이 할 일을 단다. 페이지마다 한 번 부른다.
export function setupScreen(given) {
  actions = given;
  $("run").setAttribute("aria-label", actions.runLabel);
  $("run").onclick = actions.run;
  $("stop").onclick = actions.stop;
  $("first").onclick = () => actions.seek(0);
  $("back").onclick = () => actions.seek((board?.position ?? 0) - 1);
  $("forward").onclick = () => actions.seek((board?.position ?? 0) + 1);
  $("last").onclick = () => actions.seek(board?.total ?? 0);
  $("seek").oninput = () => actions.seek(Number($("seek").value));
  $("full-run").onclick = () => (board && board.playing ? actions.stop() : actions.run());
  $("full-back").onclick = () => actions.seek((board?.position ?? 0) - 1);
  $("full-forward").onclick = () => actions.seek((board?.position ?? 0) + 1);
  $("full-seek").oninput = () => actions.seek(Number($("full-seek").value));
  $("speed").onclick = () => actions.speed();
  $("full").onclick = enterFull;
  $("exit").onclick = leaveFull;
  $("to-cursor").onclick = followAgain;
}

// 화면 상태 하나를 그린다. 상태에 있는 것:
//   cells, readonly, expected_addresses, expected, cursor, register, logic, line, position, total,
//   stop, error, playing, verdict, notice  — 메모리와 목록과 재생
//   step, count  — 위쪽과 재생 막대에 보일 진행 글("1 / 8", "메모리 1 / 8")
//   speed  — 재생 속도. 없으면 속도 버튼을 숨긴다
//   canRun  — 재생(보드에서는 들어가기) 버튼을 누를 수 있는가
export function drawScreen(state) {
  board = state;
  drawMemory(state);
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  $("no-logic").hidden = state.logic.length > 0;
  $("seek").max = state.total;
  $("seek").value = state.position;
  $("step").textContent = state.step;
  $("count").textContent = state.count;
  $("register").textContent = `레지스터 ${state.register ?? "없음"}`;
  $("where").textContent = lineName(state);
  $("where").classList.toggle("error", state.error);
  $("speed").hidden = state.speed === undefined;
  $("speed").textContent = `${state.speed}×`;
  $("notice").textContent = state.notice;
  $("run").hidden = state.playing;
  $("stop").hidden = !state.playing;
  $("run").disabled = !state.canRun;
  $("full-run").disabled = !state.canRun;
  drawVerdict(state);
  $("caption-line").textContent = lineName(state); // 자막에 실행 중인 로직 줄
  drawFullBar(state);
  followCursor(state.playing);
  showCurrentLine();
}
