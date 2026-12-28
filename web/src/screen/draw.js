// 메모리 화면을 그린다. 보드 페이지와 메모리 페이지가 같은 코드로 그린다.
//
// 그리는 것: SVG 메모리, 커서, 목적지 칸의 색, 발자국, 레지스터 줄(판정), 목록(줄 번호와
// 명령), 전체 화면 아래의 세 줄 로직. 읽기, 쓰기, 더하기 때는 건드릴 칸이 잠깐 드러나고,
// 값이 칸과 레지스터 사이를 옮겨 가는 모습을 보인다.
//
// 페이지는 setupScreen으로 버튼이 할 일을 한 번 주고, 그릴 것이 바뀔 때마다
// drawScreen에 화면 상태를 넘긴다. 메모리 화면의 코드는 네 파일이다:
//   draw.js    그리기와 화면 상태(now)
//   view.js    보기 조절: 크기, 끌기, 커서 따라가기, 전체 화면
//   player.js  재생 막대: 챕터 바, ◀ ▶, 재생 버튼
//   split.js   화면 나누기: 넓은 화면의 경계선, 휴대폰 화면 맞추기
// 나머지 셋은 화면 상태를 이 파일의 now에서 읽는다.

import * as lang from "../lang.js";
import { $, hex, phone } from "../util.js";
import { setupSeek, drawSeek, previousMark, nextMark, stepBack, stepForward } from "./player.js";
import { enterFull, followAgain, followCursor, inFull, leaveFull, sizeBoard } from "./view.js";
import "./split.js";

// 화면 상태. 세 파일이 함께 쓴다.
export const now = {
  board: null, // 지금 그린 화면 상태
  // ◀, ▶로 보냈지만 아직 화면에 오지 않은 자리. 없으면 여러 번 빨리 누를 때 같은 자리를 또 보낸다.
  sent: null,
  // 페이지가 준 버튼의 할 일: run, stop, seek(to), line(index), speed(), cell(index), runLabel
  actions: null,
  screenHeight: null, // 플레이어가 손잡이를 끈 뒤의 휴대폰 메모리 높이
};

const SVG = "http://www.w3.org/2000/svg";
export const CELL = 52; // 배율 1에서 칸 하나의 너비와 높이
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
export function corner(address) {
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

// 메모리를 그린다. 그린 뒤에는 view.js의 sizeBoard로 크기와 자리를 맞춰야 한다.
export function drawMemory(state) {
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
  if (line.note === lang.text("page.board.locked")) {
    const range = document.createElement("span");
    range.className = "range";
    range.append(drawLock(), line.note);
    button.append(range);
    button.classList.add("locked");
  } else if (line.note === lang.text("page.board.cleared")) {
    const range = document.createElement("span");
    range.className = "range cleared";
    range.textContent = line.note;
    button.append(range);
  }
  button.onclick = () => now.actions.line(index);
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
export function lineName(state, index) {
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

// 버튼이 할 일을 단다. 페이지마다 한 번 부른다.
export function setupScreen(given) {
  now.actions = given;
  $("run").setAttribute("aria-label", given.runLabel);
  $("run").onclick = () => (now.board && now.board.playing ? given.stop() : given.run());
  $("back").onclick = stepBack;
  $("forward").onclick = stepForward;
  $("speed").onclick = () => given.speed();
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
  const before = now.board;
  now.board = state;
  now.sent = null; // Python이 보낸 동작을 모두 가져가고 그린 화면이다
  drawMemory(state);
  sizeBoard();
  drawRegisters(state);
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  drawSeek(state);
  $("count").textContent = state.count;
  $("speed").hidden = state.speed === undefined;
  $("speed").textContent = `${state.speed}×`;
  $("notice").textContent = state.notice;
  $("run").classList.toggle("playing", state.playing);
  if (state.playing) $("run").classList.remove("blink");
  $("run").setAttribute("aria-label", state.playing ? lang.text("page.screen.pause") : now.actions.runLabel);
  $("run").disabled = !state.canRun;
  // 더 갈 수 없는 쪽의 한 명령 버튼은 꺼진다.
  $("back").disabled = previousMark() === null;
  $("forward").disabled = nextMark() === null;
  drawLyrics(state);
  followCursor(state.playing);
  showCurrentLine();
  showMove(before, state);
}
