// 메모리 화면이다. 보드 페이지와 메모리 페이지가 같은 코드로 그린다.
//
// 그리는 것: SVG 메모리, 커서, 목적지 칸의 색, 발자국, 레지스터 줄(판정), 목록(줄 번호와
// 명령), 두 줄 재생 막대(챕터 바, 버튼과 스텝 글), 전체 화면과 그 아래 세 줄 로직. 읽기, 쓰기,
// 더하기 때는 건드릴 칸이 잠깐 드러나고, 값이 칸과 레지스터 사이를 옮겨 가는 모습을 보인다. 다루는 것: 휠과 두 손가락으로
// 크기 바꾸기, 마우스와 한 손가락으로 메모리 옮기기, 커서 따라가기, 휴대폰의 메모리 높이 손잡이,
// 넓은 화면의 경계선 끌기. 전체 화면도 같은 재생 막대를 쓴다.
//
// 페이지는 setupScreen으로 버튼이 할 일을 한 번 주고, 그릴 것이 바뀔 때마다
// drawScreen에 화면 상태를 넘긴다. 이 파일은 그 상태만 보고 그린다.

import { $, clamp, hex, phone } from "./util.js";

let board = null; // 지금 그린 화면 상태
// ◀, ▶로 보냈지만 아직 화면에 오지 않은 자리. 없으면 여러 번 빨리 누를 때 같은 자리를 또 보낸다.
let sent = null;
// 페이지가 준 버튼의 할 일: run, stop, seek(to), line(index), speed(), cell(index), runLabel
let actions = null;
// 메모리 높이 손잡이를 잡고 있는가. 잡고 있는 동안은 페이지가 움직이지 않는다.
const grip = { held: false };

const SVG = "http://www.w3.org/2000/svg";
const CELL = 52; // 배율 1에서 칸 하나의 너비와 높이
const HEAD = 28; // 칸 위에 열 머리글을 적을 자리
const LABEL = 36; // 칸 왼쪽에 행 이름을 적을 자리
const CORNER = 14; // 커서 모서리 꺾쇠의 팔 길이
const GAP = 5; // 메모리 오른쪽과 아래의 여백. 없으면 그쪽에서 커서가 잘린다

function svg(name, attributes, text) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

// 한 줄의 칸 수. 넓은 화면은 16칸, 좁은 화면은 8칸이다.
const perRow = () => (phone.matches ? 8 : 16);

// 배율 1에서 메모리의 열 수, 줄 수, 너비, 높이를 정한다.
function layout(state) {
  const columns = Math.min(state.cells.length, perRow());
  const rows = Math.ceil(state.cells.length / perRow());
  return { columns, rows, width: LABEL + columns * CELL + GAP, height: HEAD + rows * CELL + GAP };
}

// 메모리 칸의 왼쪽 위 모서리를 돌려준다.
function corner(address) {
  return { x: LABEL + (address % perRow()) * CELL, y: HEAD + Math.floor(address / perRow()) * CELL };
}

// 가운데에 값이 있는 칸을 그린다. `foot`이 있으면 왼쪽 위 모서리에 작게 발자국 번호를 적는다.
function drawBox(x, y, value, kinds, foot) {
  const group = svg("g", { class: ["cell", ...kinds].join(" ") });
  if (value === 0) group.classList.add("zero");
  group.append(svg("rect", { class: "box", x, y, width: CELL, height: CELL }));
  group.append(
    svg("text", { class: "value", x: x + CELL / 2, y: y + CELL / 2, "text-anchor": "middle", "dominant-baseline": "central" }, String(value)),
  );
  if (foot !== undefined) {
    group.append(svg("text", { class: "foot", x: x + 7, y: y + 13, "dominant-baseline": "central" }, String(foot)));
  }
  return group;
}

function label(x, y, text, kind) {
  return svg("text", { class: kind, x, y, "text-anchor": "end", "dominant-baseline": "central" }, text);
}

// 커서를 그린다. 칸의 네 모서리에 꺾쇠만 그려서, 클리어한 칸의 테두리와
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
  // 줄 앞에는 그 줄 첫 칸의 주소를 적는다(00, 10, 20 또는 00, 08, 10).
  for (let row = 0; row < place.rows; row++) {
    parts.push(label(LABEL - 10, HEAD + row * CELL + CELL / 2, hex(row * perRow()), "head"));
  }
  // 목적지 칸은 늘 색으로 칠하고, 클리어하면 초록이 된다. 기대값과 틀린 칸은 보이지 않는다.
  // 목적지 칸의 굵은 테두리는 이웃 칸이 덮지 않게 모든 칸 뒤에 따로 그린다.
  const footprints = state.footprints ?? [];
  const outlines = [];
  for (let address = 0; address < state.cells.length; address++) {
    const kinds = [];
    if (state.readonly.includes(address)) kinds.push("readonly");
    if (address === state.cursor) kinds.push("pointed");
    // 명령의 주소 사이클: 그 명령이 건드릴 칸이 잠깐 드러난다.
    if (address === state.aim && !state.move) kinds.push("aimed");
    const { x, y } = corner(address);
    if (state.expected_addresses.includes(address)) {
      const kind = state.verdict === "match" ? "won" : "goal";
      kinds.push(kind);
      outlines.push(svg("rect", { class: `outline ${kind}`, x, y, width: CELL, height: CELL }));
    }
    const step = footprints.indexOf(address);
    const cell = drawBox(x, y, state.cells[address], kinds, step >= 0 ? step + 1 : undefined);
    cell.dataset.address = hex(address);
    parts.push(cell);
  }
  parts.push(...outlines);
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

// 목록 한 줄. 번호와 글을 보여 준다. 보드의 잠긴 메모리는 자물쇠와 `잠김`이, 로그인 판에서
// 깬 메모리는 `클리어`가 붙는다.
// 누르면 그 줄 바로 앞으로 간다.
function drawLine(line, index, state) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "line";
  const number = document.createElement("span");
  number.className = "num";
  number.textContent = line.number ?? index + 1;
  button.append(number, line.text);
  if (line.note === "잠김") {
    const range = document.createElement("span");
    range.className = "range";
    range.append(drawLock(), line.note);
    button.append(range);
    button.classList.add("locked");
  } else if (line.note === "클리어") {
    const range = document.createElement("span");
    range.className = "range cleared";
    range.textContent = line.note;
    button.append(range);
  }
  button.onclick = () => actions.line(index);
  // 지금 줄만 굵게 보인다. 지나간 줄과 남은 줄, 실행되지 않은 줄은 따로 표시하지 않는다.
  if (index === state.line) item.classList.add("current");
  item.append(button);
  return item;
}

// 로직 목록 안에서 실행 중인 줄이 보이게 스크롤한다.
function showCurrentLine() {
  const item = $("logic").querySelector("li.current");
  if (!item) return;
  const list = $("logic-card");
  const top = item.offsetTop - list.offsetTop;
  if (top < list.scrollTop || top + item.offsetHeight > list.scrollTop + list.clientHeight) {
    list.scrollTop = top - (list.clientHeight - item.offsetHeight) / 2;
  }
}

// ---- 레지스터 줄 ----
// 재생 막대 바로 위. 레지스터마다 칸 하나이고 칸 위에 이름(r0, r1, …)이 있다. 넘치면 옆으로 민다.
// 올림은 생긴 때만 보인다. 오른쪽에는 보드의 고른 메모리나
// 메모리 페이지의 판정이 온다.

function drawRegisters(state) {
  const values = [state.register];
  const cells = values.map((value, index) => {
    const register = document.createElement("div");
    register.className = "reg";
    register.setAttribute("role", "listitem");
    const number = document.createElement("span");
    number.className = "idx";
    number.textContent = `r${index}`;
    const box = document.createElement("span");
    box.className = "box";
    box.textContent = value ?? "";
    register.append(number, box);
    return register;
  });
  $("registers").replaceChildren(...cells);
  $("carry").hidden = !state.carry;
  $("status").textContent = state.status ?? "";
}

// ---- 값이 옮겨 가는 모습 ----
// 한 사이클 앞으로 갔고 그 사이클이 명령의 메모리 사이클이면, 값 하나가 칸에서 레지스터로(읽기,
// 더하기) 또는 레지스터에서 칸으로(쓰기) 날아간다. 도착한 쪽의 값은 날아가는 동안 숨는다.
// 움직임을 줄이라고 한 기기에서는 하지 않는다.

const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

// 지금 사이클이 무엇을 옮기는가: "read", "write" 또는 null.
// 한 사이클 앞으로 갔거나 ▶로 다음 명령의 끝에 닿았을 때만 날아간다. 멀리 건너뛰면 날지 않는다.
function moveOf(before, state) {
  if (!before || !state.move || state.position <= before.position) return null;
  if (before.logic.length !== state.logic.length || state.step - before.step > 1) return null;
  return state.move;
}

function fly(move, state) {
  const cell = $("memory").querySelector(`g[data-address="${hex(state.aim)}"]`);
  const register = $("registers").querySelector(".box");
  if (!cell || !register) return;
  const [from, to] = move === "read" ? [cell, register] : [register, cell];
  const start = from.getBoundingClientRect();
  const end = (move === "read" ? to : to.querySelector(".box")).getBoundingClientRect();
  const chip = document.createElement("div");
  chip.className = "flying";
  // 날아가는 것은 늘 그 칸의 값이다(더하기는 그 값이 레지스터에 더해진다).
  chip.textContent = String(state.cells[state.aim]);
  chip.style.left = `${start.left}px`;
  chip.style.top = `${start.top}px`;
  chip.style.width = `${start.width}px`;
  chip.style.height = `${start.height}px`;
  document.body.append(chip);
  to.classList.add("arriving");
  const dx = end.left + end.width / 2 - (start.left + start.width / 2);
  const dy = end.top + end.height / 2 - (start.top + start.height / 2);
  const scale = end.width / start.width;
  const motion = chip.animate(
    [{ transform: "none" }, { transform: `translate(${dx}px, ${dy}px) scale(${scale})` }],
    { duration: 280 / (state.speed ?? 1), easing: "ease-in-out" },
  );
  motion.onfinish = () => {
    chip.remove();
    to.classList.remove("arriving");
  };
}

function showMove(before, state) {
  if (calm.matches) return;
  const move = moveOf(before, state);
  if (move) fly(move, state);
}

// 로직 한 줄을 적힌 그대로 돌려준다("4 쓰기" 꼴). 페이지는 줄이 무엇을
// 하는지 풀어 주지 않는다. 로직을 읽는 것은 플레이어와 AI의 몫이다.
function lineName(state, index) {
  const line = state.logic[index];
  return `${line.number ?? index + 1} ${line.text}`;
}

// 전체 화면의 세 줄 로직. 앞 줄, 지금 줄(굵게), 다음 줄이 보이고, 지금 줄이 바뀌면
// 노래 가사처럼 한 줄씩 위로 올라간다. 아직 시작 전이면 첫 줄이 맨 아래에 있다.
function drawLyrics(state) {
  const lines = state.logic.map((line, index) => {
    const row = document.createElement("p");
    row.textContent = lineName(state, index);
    if (index === state.line) row.className = "now";
    return row;
  });
  $("lyrics-lines").replaceChildren(...lines);
  $("lyrics-lines").style.setProperty("--line", state.line ?? -1);
}

// ---- 메모리 보기: 크기, 커서 따라가기, 끌기, 전체 화면 ----
// 넓은 화면에서는 메모리가 왼쪽 열의 너비에 맞는다. 휴대폰과 전체 화면에서는 상자를 채운다.
// 넓은 화면에서 메모리가 보기 영역보다 길면 휠은 위아래로 스크롤한다.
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

const MIN_ZOOM = 0.4; // 휠과 두 손가락으로 줄일 수 있는 가장 작은 배율
const MAX_ZOOM = 3; // 키울 수 있는 가장 큰 배율
const PHONE_MAX_ZOOM = 2.2; // 휴대폰의 기본 크기가 넘지 않는 배율

// 기본 크기. 칸이 크게 보이도록 보기 영역의 너비를 채운다. 전체 화면에서는 다 들어가게 한다.
function defaultZoom() {
  if (inFull()) return 0.94 * fitZoom();
  const across = $("view").clientWidth / boardSize().width;
  return phone.matches ? clamp(across, 0.7, PHONE_MAX_ZOOM) : clamp(across, 0.5, 1.6);
}

function currentZoom() {
  return userZoom === null ? defaultZoom() : clamp(userZoom, MIN_ZOOM, MAX_ZOOM);
}

const MIN_MEMORY = 90; // 휴대폰의 메모리는 이보다 작아지지 않는다
const MIN_LIST = 140; // 휴대폰에서 메모리 아래 목록(로직, 대화)에 늘 남기는 높이

// 휴대폰에서 메모리 말고 늘 보이는 것들의 높이. 아래 목록은 넣지 않는다.
function besideMemory() {
  let total = $("screen").offsetHeight - $("view").offsetHeight;
  for (const id of ["top", "tabs"]) total += $(id)?.offsetHeight ?? 0;
  return total;
}

// 휴대폰에서는 메모리가 위쪽을 차지한다. 메모리 전체가 들어갈 만큼 높되 화면의 42%를
// 넘지 않는다. 화면이 짧아지면(키보드가 열리면) MIN_MEMORY까지 작아진다.
function placeScreen() {
  if (!phone.matches || !board) return;
  const { width, height } = boardSize();
  const fill = height * Math.min($("view").clientWidth / width, PHONE_MAX_ZOOM);
  // 짧은 화면(가로로 든 휴대폰)에서는 메모리를 줄여, 목록이 들어가게 한다.
  const share = window.innerHeight < 520 ? 0.3 : 0.42;
  const wanted = screenHeight ?? Math.min(fill, window.innerHeight * share);
  const room = document.body.clientHeight - besideMemory() - MIN_LIST;
  const memory = Math.max(MIN_MEMORY, Math.min(wanted, room));
  document.documentElement.style.setProperty("--screen-height", `${Math.round(memory)}px`);
}

function sizeBoard() {
  if (!board) return;
  placeScreen();
  const { width, height } = boardSize();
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
function resetView() {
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
  userZoom = clamp(next, MIN_ZOOM, MAX_ZOOM);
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
  // 전체 화면은 재생만 보는 화면이라 칸도 빈 곳과 같다.
  press.onCell = actions.cell !== undefined && !inFull() && event.target.closest("g[data-address]") !== null;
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
// 전체 화면에서는 칸을 눌러도 아무것도 열지 않는다. 끌어서 옮기기는 그대로다.
$("view").addEventListener(
  "click",
  (event) => {
    if (inFull()) event.stopPropagation();
  },
  true,
);
$("view").addEventListener("pointermove", onPointerMove);
// 페이지 전체에 단다. 손가락이 아직 닿아 있는 동안 메모리가 다시 그려질 수 있기 때문이다.
document.addEventListener("pointerup", onPointerUp);
document.addEventListener("pointercancel", onPointerUp);
// 휠이나 트랙패드 핀치는 마우스 자리를 중심으로 크기를 바꾼다. 다만 메모리가 보기 영역보다 길면
// 휠은 메모리를 위아래로 스크롤하고, 크기는 Ctrl과 휠(트랙패드 핀치)로 바꾼다.
function scrollBoard(event) {
  const { height, viewHeight } = sizes();
  if (event.ctrlKey || height + 2 * TOP <= viewHeight) return false;
  // 줄 단위로 오는 휠(Firefox)은 픽셀로 바꾼다.
  const dy = event.deltaMode === 1 ? event.deltaY * 20 : event.deltaY;
  const now = boardPlace();
  following = false;
  pan = { x: now.x, y: clamp(now.y - dy, viewHeight - height - TOP, TOP) };
  placeBoard(false);
  return true;
}

$("view").addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    if (scrollBoard(event)) return;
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
  $("full").setAttribute("aria-label", "전체 화면 나가기");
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
  $("full").setAttribute("aria-label", "전체 화면");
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
    if (mouseInFull ? $("player").matches(":hover") : !board.playing) return;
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

$("player").addEventListener("pointerdown", () => {
  if (inFull()) hideBarSoon();
});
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

// ---- 챕터 바 ----
// 재생 막대의 윗줄. 화면 폭을 다 쓰는 얇은 바를 구간으로 나눈다. 메모리 페이지는 로직 한 줄이,
// 보드는 메모리 하나가 한 구간이다. 구간의 너비는 그 구간의 사이클 수(보드는 1)에 비례하고, 구간 사이에
// 작은 틈이 있으며, 지나간 만큼 초록으로 찬다(클리어 전 메모리 페이지는 회색). 지금 위치에 작은 점이 있다. 누르거나 끌면 그 자리로
// 가고(맨 앞은 처음, 맨 끝은 끝), 마우스를 올리거나 누르면 그 구간의 이름이 바 위에 뜬다.
// 실행되지 않은 줄(건너뛴 줄)은 구간이 없다.

const EDGE = 6; // 바 맨 앞에서 이만큼 안을 누르면 처음(0)으로 간다

// 구간 목록 [{name, from, to}]. 페이지가 주지 않으면 스텝이 있는 로직 줄로 만든다.
function chapters(state) {
  if (state.chapters) return state.chapters;
  return state.logic
    .map((line, index) => ({ name: lineName(state, index), from: line.from, to: line.to }))
    .filter((line) => line.from !== null && line.from !== undefined);
}

function drawSeek(state) {
  const seek = $("seek");
  const parts = chapters(state).map((chapter) => {
    const steps = chapter.to - chapter.from + 1;
    const part = document.createElement("span");
    part.style.flexGrow = String(steps);
    const fill = document.createElement("i");
    fill.style.width = `${clamp((state.position - chapter.from + 1) / steps, 0, 1) * 100}%`;
    part.append(fill);
    return part;
  });
  // 구간이 없으면(빈 로직) 빈 바 하나를 그린다.
  if (parts.length === 0) {
    const empty = document.createElement("span");
    empty.style.flexGrow = "1";
    parts.push(empty);
  }
  seek.querySelector(".chapters").replaceChildren(...parts);
  const at = state.total > 0 ? state.position / state.total : 0;
  seek.style.setProperty("--at", `${at * 100}%`);
  seek.setAttribute("aria-valuemax", String(state.total));
  // 클리어 전 메모리 페이지에서는 지나간 만큼이 초록이 아니라 회색으로 찬다.
  seek.classList.toggle("pending", state.cleared === false);
  seek.setAttribute("aria-valuenow", String(state.position));
  seek.setAttribute("aria-valuetext", state.count);
}

// 바 위의 x 자리가 가리키는 자리(메모리 페이지는 사이클, 보드는 메모리). 끌면 한 사이클씩 간다.
function stepAt(x) {
  const rect = $("seek").getBoundingClientRect();
  if (!board || x - rect.left <= EDGE) return 0;
  const ratio = clamp((x - rect.left) / rect.width, 0, 1);
  return Math.ceil(ratio * board.total - 1e-9);
}

// x 자리의 구간 이름을 바 위에 보인다. 구간이 없으면 숨긴다.
function showChapter(x) {
  const tip = $("seek").querySelector(".chapter-tip");
  const step = Math.max(1, stepAt(x));
  const chapter = board ? chapters(board).find((one) => one.from <= step && step <= one.to) : undefined;
  if (chapter === undefined) {
    tip.hidden = true;
    return;
  }
  tip.textContent = chapter.name;
  tip.hidden = false;
  const rect = $("seek").getBoundingClientRect();
  const half = tip.offsetWidth / 2;
  tip.style.left = `${clamp(x - rect.left, half, rect.width - half)}px`;
}

// 갈 수 있는 첫 자리와 마지막 자리. 클리어 전 메모리 페이지는 진행한 곳(limit)까지다.
const firstStep = () => board?.first ?? 0;
const lastStep = () => board?.limit ?? board?.total ?? 0;

// 명령 중간에서 멈춘 자리는 진행한 명령 밖이어도 그대로 둔다(그 자리보다 멀리는 가지 않는다).
function seekTo(step) {
  if (!board) return;
  const to = clamp(step, firstStep(), Math.max(lastStep(), board.position));
  if (to !== board.position) actions.seek(to);
}

// 명령의 경계. 메모리 페이지는 Python이 준 marks(스텝마다 끝나는 사이클)이고, 보드는 한 칸씩이다.
function marks() {
  if (board?.marks) return board.marks;
  const all = [];
  for (let at = 0; at <= (board?.total ?? 0); at++) all.push(at);
  return all;
}

// ◀, ▶가 떠나는 자리. 보낸 자리가 아직 화면에 오지 않았으면 그 자리다.
function here() {
  return sent ?? board.position;
}

// 한 명령 앞뒤의 자리. 명령 중간이면 ◀는 그 명령의 시작으로 간다. 갈 곳이 없으면 null이다.
function previousMark() {
  const before = marks().filter((mark) => mark < here() && mark >= firstStep());
  return before.length > 0 ? before[before.length - 1] : null;
}

function nextMark() {
  return marks().find((mark) => mark > here() && mark <= lastStep()) ?? null;
}

function stepBack() {
  const to = board ? previousMark() : null;
  if (to !== null) seekBy(to);
}

function stepForward() {
  const to = board ? nextMark() : null;
  if (to !== null) seekBy(to);
}

function seekBy(to) {
  sent = to;
  actions.seek(to);
}

function setupSeek() {
  const seek = $("seek");
  const tip = seek.querySelector(".chapter-tip");
  let hideTimer = null;
  seek.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    clearTimeout(hideTimer);
    seek.setPointerCapture(event.pointerId);
    seek.classList.add("held");
    showChapter(event.clientX);
    seekTo(stepAt(event.clientX));
  });
  seek.addEventListener("pointermove", (event) => {
    const held = seek.classList.contains("held");
    // 손가락은 누르고 끄는 동안만 이름이 보인다.
    if (held || event.pointerType === "mouse") showChapter(event.clientX);
    if (held) seekTo(stepAt(event.clientX));
  });
  const release = (event) => {
    seek.classList.remove("held");
    if (event.pointerType === "mouse") return;
    // 손가락을 떼면 이름이 잠깐 보이다가 사라진다.
    clearTimeout(hideTimer);
    hideTimer = setTimeout(() => (tip.hidden = true), 1500);
  };
  seek.addEventListener("pointerup", release);
  seek.addEventListener("pointercancel", release);
  seek.addEventListener("pointerleave", (event) => {
    if (event.pointerType === "mouse" && !seek.classList.contains("held")) tip.hidden = true;
  });
  // 키보드: 화살표는 한 명령씩, Home과 End는 처음과 끝으로.
  seek.addEventListener("keydown", (event) => {
    if (!board) return;
    if (event.key === "ArrowLeft" || event.key === "ArrowDown") stepBack();
    else if (event.key === "ArrowRight" || event.key === "ArrowUp") stepForward();
    else if (event.key === "Home") seekTo(0);
    else if (event.key === "End") seekTo(lastStep());
    else return;
    event.preventDefault();
  });
}

// 메모리 아래 손잡이를 위로 끌면 메모리가 작아지고 목록이 커진다.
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
// 휴대폰에서 화면 높이가 바뀌면(키보드, 탭 바꾸기) 메모리 크기를 다시 맞춘다.
new ResizeObserver(() => {
  if (phone.matches) sizeBoard();
}).observe($("app"));
// 넓은 화면에서 왼쪽 열의 크기가 바뀌면(창, 경계선) 메모리 크기를 다시 맞춘다.
new ResizeObserver(() => {
  if (!phone.matches) sizeBoard();
}).observe($("view"));
// 넓은 화면과 좁은 화면을 오가면 한 줄의 칸 수가 바뀌므로 메모리를 다시 그린다.
phone.addEventListener("change", () => {
  if (!board) return;
  pan = null;
  drawMemory(board);
  followCursor(false, true);
});

// ---- 넓은 화면의 경계선 ----
// 왼쪽과 오른쪽 열 사이 세로선을 끌면 왼쪽 열 너비가, 로직과 AI 대화 사이 가로선을 끌면
// 로직 높이가 바뀐다. 선에 초점을 두고 화살표 키로도 옮긴다.

function setLeft(x) {
  const app = $("app").getBoundingClientRect();
  const share = clamp((x - app.left) / app.width, 0.35, 0.8);
  $("app").style.setProperty("--left", `${(share * 100).toFixed(1)}%`);
}

function setUpper(_x, y) {
  const app = $("app").getBoundingClientRect();
  const upper = clamp(y - app.top, 80, app.height - 160);
  $("app").style.setProperty("--upper", `${Math.round(upper)}px`);
}

function dragSplit(split, setSize) {
  if (!split) return;
  split.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    split.setPointerCapture(event.pointerId);
    split.classList.add("held");
  });
  split.addEventListener("pointermove", (event) => {
    if (split.classList.contains("held")) setSize(event.clientX, event.clientY);
  });
  const release = () => split.classList.remove("held");
  split.addEventListener("pointerup", release);
  split.addEventListener("pointercancel", release);
  split.addEventListener("keydown", (event) => {
    const moves = { ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20] };
    if (!(event.key in moves)) return;
    event.preventDefault();
    const [dx, dy] = moves[event.key];
    const line = split.getBoundingClientRect();
    setSize(line.left + dx, line.top + dy);
  });
}

dragSplit($("split-x"), setLeft);
dragSplit($("split-y"), setUpper);

// 재생 버튼을 한 번 반짝여 다음에 누를 곳을 알린다. 재생 중에는 반짝이지 않는다.
export function blinkRun() {
  const run = $("run");
  if (board?.playing || run.disabled) return;
  run.classList.remove("blink");
  void run.offsetWidth; // 반짝임을 처음부터 다시 하게 한다
  run.classList.add("blink");
}

// 버튼이 할 일을 단다. 페이지마다 한 번 부른다.
export function setupScreen(given) {
  actions = given;
  $("run").setAttribute("aria-label", actions.runLabel);
  $("run").onclick = () => (board && board.playing ? actions.stop() : actions.run());
  $("back").onclick = stepBack;
  $("forward").onclick = stepForward;
  $("speed").onclick = () => actions.speed();
  $("full").onclick = () => (inFull() ? leaveFull() : enterFull());
  $("run").addEventListener("animationend", () => $("run").classList.remove("blink"));
  $("to-cursor").onclick = followAgain;
  setupSeek();
}

// 화면 상태 하나를 그린다. 상태에 있는 것:
//   cells, readonly, expected_addresses, cursor, register, carry, footprints, logic, line, position, total,
//   playing, verdict, notice  — 메모리와 레지스터와 목록과 재생
//   aim, move  — 지금 사이클에 명령이 건드리는 칸, 값이 옮겨 가는 쪽("read", "write")
//   marks  — 명령의 경계(스텝마다 끝나는 자리). 없으면 한 칸씩이다(보드)
//   count  — 재생 막대에 보일 진행 글("스텝 1 / 8", "1 / 8")
//   status  — 레지스터 줄 오른쪽에 보일 글(보드의 고른 메모리)
//   chapters  — 챕터 바의 구간 [{name, from, to}]. 없으면 로직 줄로 만든다
//   first, limit  — 갈 수 있는 첫 스텝과 마지막 스텝. 없으면 0과 total
//   cleared  — 클리어했는가. false면 챕터 바가 회색으로 찬다(없으면 초록)
//   speed  — 재생 속도. 없으면 속도 버튼을 숨긴다
//   canRun  — 재생(보드에서는 들어가기) 버튼을 누를 수 있는가
export function drawScreen(state) {
  const before = board;
  board = state;
  sent = null; // Python이 보낸 동작을 모두 가져가고 그린 화면이다
  drawMemory(state);
  drawRegisters(state);
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  drawSeek(state);
  $("count").textContent = state.count;
  $("speed").hidden = state.speed === undefined;
  $("speed").textContent = `${state.speed}×`;
  $("notice").textContent = state.notice;
  $("run").classList.toggle("playing", state.playing);
  if (state.playing) $("run").classList.remove("blink");
  $("run").setAttribute("aria-label", state.playing ? "일시정지" : actions.runLabel);
  $("run").disabled = !state.canRun;
  // 더 갈 수 없는 쪽의 한 명령 버튼은 꺼진다.
  $("back").disabled = previousMark() === null;
  $("forward").disabled = nextMark() === null;
  drawLyrics(state);
  followCursor(state.playing);
  showCurrentLine();
  showMove(before, state);
}
