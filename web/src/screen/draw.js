// 메모리 페이지의 화면을 그린다.
//
// 그리는 것: SVG 메모리, 커서, 목적지 칸의 색, 발자국, 레지스터 줄(판정), 목록(줄 번호와
// 명령), 전체 화면 아래의 세 줄 로직. 읽기, 쓰기, 더하기 때는 건드릴 칸이 잠깐 드러나고,
// 값이 칸과 레지스터 사이를 옮겨 가는 모습을 보인다.
//
// 페이지는 setupScreen으로 버튼이 할 일을 한 번 주고, 그릴 것이 바뀔 때마다
// drawScreen에 화면 상태를 넘긴다. 메모리 화면의 코드는 여섯 파일이다:
//   draw.js    그리기
//   state.js   화면 상태(now)와 칸의 자리. 다른 파일이 모두 읽는다
//   view.js    보기 조절: 크기, 끌기, 커서 따라가기
//   full.js    전체 화면
//   player.js  재생 막대: 챕터 바, ◀ ▶, 재생 버튼
//   split.js   화면 나누기: 넓은 화면의 경계선, 휴대폰 화면 맞추기
// import는 한 방향으로만 간다: draw.js가 나머지를 쓰고, 나머지는 draw.js를 쓰지 않는다.

import * as lang from "../lang.js";
import { $, hex } from "../util.js";
import { lineName, setupSeek, drawSeek, previousMark, nextMark, stepBack, stepForward } from "./player.js";
import { CELL, HEAD, LABEL, PER_ROW, corner, now } from "./state.js";
import { followAgain, followCursor, inFull, sizeBoard } from "./view.js";
import { enterFull, leaveFull } from "./full.js";
import "./split.js";

const SVG = "http://www.w3.org/2000/svg";
const CORNER = 14; // 커서 모서리 꺾쇠의 팔 길이
const GAP = 5; // 메모리 오른쪽과 아래의 여백. 없으면 그쪽에서 커서가 잘린다

function svg(name, attributes, text) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

// 배율 1에서 메모리의 열 수, 줄 수, 너비, 높이를 정한다.
function layout(state) {
  const columns = Math.min(state.cells.length, PER_ROW);
  const rows = Math.ceil(state.cells.length / PER_ROW);
  return { columns, rows, width: LABEL + columns * CELL + GAP, height: HEAD + rows * CELL + GAP };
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

// 빗금 무늬. 잠긴 칸의 덩어리를 채운다.
function hatchPattern() {
  const pattern = svg("pattern", { id: "hatch", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
  pattern.append(svg("rect", { class: "hatch-ground", width: 8, height: 8 }));
  pattern.append(svg("line", { class: "hatch-line", x1: 0, y1: 0, x2: 0, y2: 8 }));
  const defs = svg("defs", {});
  defs.append(pattern);
  return defs;
}

// 잠긴 칸을 줄마다 한 덩어리로 그린다. 칸 사이 선, 값, 아이콘은 없다.
// 값이 날아가는 모습이 칸 자리를 찾도록, 칸마다 보이지 않는 자리 표시를 둔다.
function drawLocked(state) {
  const parts = [];
  let first = null;
  for (let address = 0; address <= state.cells.length; address++) {
    const locked = state.readonly.includes(address);
    const rowStart = address % PER_ROW === 0;
    if (first !== null && (!locked || rowStart)) {
      const { x, y } = corner(first);
      const width = (address - first) * CELL;
      parts.push(svg("rect", { class: "locked", x, y, width, height: CELL, fill: "url(#hatch)" }));
      first = null;
    }
    if (locked && first === null) first = address;
  }
  for (const address of state.readonly) {
    const { x, y } = corner(address);
    const spot = svg("g", { class: "spot" });
    spot.append(svg("rect", { class: "box", x, y, width: CELL, height: CELL }));
    spot.dataset.address = hex(address);
    parts.push(spot);
  }
  return parts;
}

// 커서를 그린다. 칸의 네 모서리에 꺾쇠만 그려서, 목적지 칸의 테두리와
// 헷갈리지 않게 한다. 실행이 중간에 멈췄으면(broken) 빨갛다.
function drawCursor(x, y, broken) {
  const right = x + CELL;
  const bottom = y + CELL;
  const corners = [
    `M${x} ${y + CORNER}V${y}H${x + CORNER}`,
    `M${right - CORNER} ${y}H${right}V${y + CORNER}`,
    `M${right} ${bottom - CORNER}V${bottom}H${right - CORNER}`,
    `M${x + CORNER} ${bottom}H${x}V${bottom - CORNER}`,
  ];
  const cursor = svg("path", { id: "cursor", d: corners.join("") });
  if (broken) cursor.classList.add("broken");
  return cursor;
}

// 메모리를 그린다. 그린 뒤에는 view.js의 sizeBoard로 크기와 자리를 맞춰야 한다.
function drawMemory(state) {
  const place = layout(state);
  const parts = [hatchPattern()];
  for (let column = 0; column < place.columns; column++) {
    const x = LABEL + column * CELL + CELL / 2;
    parts.push(svg("text", { class: "head", x, y: HEAD / 2 - 2, "text-anchor": "middle", "dominant-baseline": "central" }, column.toString(16).toUpperCase()));
  }
  // 줄 앞에는 그 줄 첫 칸의 주소를 적는다(00, 10, 20).
  for (let row = 0; row < place.rows; row++) {
    parts.push(label(LABEL - 10, HEAD + row * CELL + CELL / 2, hex(row * PER_ROW), "head"));
  }
  // 목적지 칸은 늘 색으로 칠하고, 클리어하면 초록 바탕에 굵은 숫자가 된다. 틀린 칸은 보이지 않는다.
  // 정답 보기를 켠 동안만 목적지 칸에 기대값을 다른 글자색으로 적는다.
  // 클리어 전 목적지 칸의 테두리는 이웃 칸이 덮지 않게 모든 칸 뒤에 따로 그린다.
  const footprints = state.footprints ?? [];
  const outlines = [];
  for (let address = 0; address < state.cells.length; address++) {
    if (state.readonly.includes(address)) continue;
    const kinds = [];
    if (address === state.cursor) kinds.push("pointed");
    // 명령의 주소 사이클: 그 명령이 건드릴 칸이 잠깐 드러난다.
    if (address === state.aim && !state.move) kinds.push("aimed");
    const { x, y } = corner(address);
    let value = state.cells[address];
    const goal = state.expected_addresses.indexOf(address);
    if (goal >= 0) {
      const kind = state.verdict === "match" ? "won" : "goal";
      kinds.push(kind);
      if (kind === "goal") outlines.push(svg("rect", { class: "outline", x, y, width: CELL, height: CELL }));
      if (now.answer) {
        value = state.expected_values[goal];
        kinds.push("answer");
      }
    }
    const step = footprints.indexOf(address);
    const cell = drawBox(x, y, value, kinds, step >= 0 ? step + 1 : undefined);
    cell.dataset.address = hex(address);
    parts.push(cell);
  }
  parts.push(...drawLocked(state));
  parts.push(...outlines);
  if (state.cursor !== null) {
    const { x, y } = corner(state.cursor);
    parts.push(drawCursor(x, y, state.verdict === "error"));
  }
  $("memory").setAttribute("viewBox", `0 0 ${place.width} ${place.height}`);
  $("memory").replaceChildren(...parts);
}

// 목록 한 줄. 번호와 글을 보여 준다.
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
  button.onclick = () => now.actions.line(index);
  // 지금 줄만 굵게 보인다. 지나간 줄과 남은 줄, 실행되지 않은 줄은 따로 표시하지 않는다.
  // 실행이 중간에 멈췄으면 멈춘 줄이 빨갛다.
  if (index === state.line) item.classList.add("current");
  if (state.error && index === state.error.line) item.classList.add("broken");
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
// 올림은 생긴 때만 보인다. 오른쪽에는 판정이 온다.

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
}

// 레지스터 줄이 화면 폭을 넘으면 덜 중요한 것부터 접는다. 판정의 스텝·메시지 글을 숨기고,
// 그래도 넘치면 판정 글을 두 줄로 접는다. 이것이 없으면 좁은 폰에서 판정이 화면 밖으로 밀린다.
const FOLDS = ["fold-counts", "fold-word"];
// 재생 막대 아랫줄도 같게 접는다. 스텝 글을 숨기고, 그래도 넘치면 아이콘 버튼을 조금 좁힌다.
// 이것이 없으면 좁은 폰에서 [따라가기]가 나올 때 아이콘이 찌그러지거나 줄이 넘친다.
const BAR_FOLDS = ["fold-count", "fold-small"];

function fit(line, folds) {
  line.classList.remove(...folds);
  for (const fold of folds) {
    if (line.scrollWidth <= line.clientWidth) return;
    line.classList.add(fold);
  }
}

const fitRegline = () => fit($("regline"), FOLDS);
const fitBar = () => fit($("player").querySelector(".row"), BAR_FOLDS);

// ---- 정답 ----
// 눈 버튼(이름 `정답`)을 누르면 목적지 칸만 화면의 시작값의 기대값으로 바뀐다. 실행 기록, 로직,
// 판정은 그대로다. 켜진 동안 버튼은 빗금 친 눈이고 이름이 `문제`라, 다시 누르면 원래 값으로 돌아온다.
// 재생하거나 스텝을 옮겨도 돌아온다. 화면 읽기에는 칸과 값을 글로 알린다.

function markAnswer() {
  const state = now.board;
  const name = now.answer ? lang.text("page.screen.problem") : lang.text("page.screen.answer");
  $("answer").classList.toggle("on", now.answer);
  $("answer").setAttribute("aria-label", name);
  $("answer").title = name;
  const cells = state.expected_addresses.map((address, index) =>
    lang.text("page.screen.answer_cell", { address: hex(address), value: state.expected_values[index] }),
  );
  $("answer-said").textContent = now.answer ? lang.text("page.screen.answer_said", { cells: cells.join(", ") }) : "";
}

function toggleAnswer() {
  if (!now.board) return;
  now.answer = !now.answer;
  drawMemory(now.board);
  markAnswer();
}

// 재생하거나 스텝을 옮겼거나, 시작값이 바뀌었으면 정답 보기를 끝낸다.
function answerStillShown(before, state) {
  if (!now.answer || !before) return false;
  const moved = state.position !== before.position || state.playing;
  const changed = String(state.expected_values) !== String(before.expected_values);
  return !moved && !changed;
}

// ---- 값이 옮겨 가는 모습 ----
// 한 사이클 앞으로 갔고 그 사이클이 명령의 메모리 사이클이면, 값 하나가 칸에서 레지스터로(읽기,
// 더하기) 또는 레지스터에서 칸으로(쓰기) 곧게 날아간다. 도착하면 같은 시간 안에서 한 번 살짝
// 부풀었다 돌아와 "톡" 하고 닿는다. 도착한 쪽의 값은 날아가는 동안 숨는다.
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
  const there = `translate(${dx}px, ${dy}px)`;
  // 시간의 앞 78%에 곧게 날아가 닿고, 남은 시간에 조금 부풀었다 돌아온다.
  const motion = chip.animate(
    [
      { transform: "none", easing: "ease-in-out" },
      { transform: `${there} scale(${scale})`, offset: 0.78, easing: "ease-out" },
      { transform: `${there} scale(${scale * 1.18})`, offset: 0.89, easing: "ease-in" },
      { transform: `${there} scale(${scale})` },
    ],
    { duration: 280 / (state.speed ?? 1) },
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
  $("answer").onclick = toggleAnswer;
  $("new-values").onclick = () => given.newValues();
  // 화면 폭이 바뀌거나 전체 화면에 드나들면 레지스터 줄을 다시 맞춘다. 접어서 높이만 바뀐
  // 것은 넘긴다. 그러지 않으면 접기와 다시 맞추기가 끝없이 돈다.
  let width = 0;
  new ResizeObserver(() => {
    if ($("regline").clientWidth === width) return;
    width = $("regline").clientWidth;
    fitRegline();
  }).observe($("regline"));
  // 재생 막대는 폭이 바뀌거나 [따라가기]가 나오고 숨을 때 다시 맞춘다.
  const bar = new ResizeObserver(fitBar);
  bar.observe($("player").querySelector(".row"));
  bar.observe($("to-cursor"));
  setupSeek();
}

// 화면 상태 하나를 그린다. 상태에 있는 것:
//   new_values  — 새 값 버튼을 보일까
//   cells, readonly, expected_addresses, expected_values(정답 보기), cursor, register, carry, footprints, logic, line, position, total,
//   playing, verdict, notice  — 메모리와 레지스터와 목록과 재생
//   error  — 실행이 중간에 멈췄으면 {line, text}: 멈춘 줄(빨갛다)과 까닭. 없거나 null이면 멈추지 않았다
//   aim, move  — 지금 사이클에 명령이 건드리는 칸, 값이 옮겨 가는 쪽("read", "write")
//   marks  — 명령의 경계(스텝마다 끝나는 자리). 없으면 한 칸씩이다
//   count  — 재생 막대에 보일 진행 글("스텝 1 / 8")
//   chapters  — 챕터 바의 구간 [{name, from, to}]. 없으면 로직 줄로 만든다
//   first, limit  — 갈 수 있는 첫 스텝과 마지막 스텝. 없으면 0과 total
//   cleared  — 클리어했는가. false면 챕터 바가 회색으로 찬다(없으면 초록)
//   speed  — 재생 속도. 없으면 속도 버튼을 숨긴다
//   canRun  — 재생 버튼을 누를 수 있는가
export function drawScreen(state) {
  const before = now.board;
  now.board = state;
  now.sent = null; // Python이 보낸 동작을 모두 가져가고 그린 화면이다
  now.answer = answerStillShown(before, state);
  drawMemory(state);
  sizeBoard();
  drawRegisters(state);
  const hide = [!state.expected_values?.length, !state.new_values];
  if ($("answer").hidden !== hide[0] || $("new-values").hidden !== hide[1]) {
    [$("answer").hidden, $("new-values").hidden] = hide;
    fitBar();
  }
  markAnswer();
  fitRegline();
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  drawSeek(state);
  if ($("count").textContent !== state.count) {
    $("count").textContent = state.count;
    fitBar();
  }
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
