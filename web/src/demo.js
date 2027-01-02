// 명령 하나의 작은 움직임(데모)을 그리고, 보이는 동안 잠깐 쉬었다 되풀이한다.
// 명령 페이지의 카드와 메모리 페이지의 설명서 창이 쓴다.
//
// 데모는 Python(python/aipygame/demos.py)이 게임과 같은 엔진으로 만든 것이다:
//   lines   화면에 보일 로직 줄("이동 00")
//   frames  사이클마다의 모습 {cells, cursor, register, line, aim, move}
//   title   얻는 명령이면 그 한 줄("복사 00 01"). 줄은 기본 명령으로 펼친 것이다
// 여기서는 모습을 차례로 그리기만 한다. 움직임은 메모리 화면과 같은 motion.js의 함수를 쓴다.
// 기기가 움직임을 줄이라고 하면 마지막 모습을 멈춘 그림으로 보인다.

import { calm, carryValue, glide, moveMs, slideCursor } from "./motion.js";
import { hex } from "./util.js";

const SVG = "http://www.w3.org/2000/svg";
const CELL = 44; // 칸 한 변
const HEAD = 18; // 칸 위의 주소 글 자리
const PAD = 4; // 가장자리 여백. 없으면 커서의 굵은 선이 잘린다
const GAP = 24; // 마지막 칸과 r0 사이
const ARM = 11; // 커서 모서리 꺾쇠의 팔 길이
const REST = 1400; // 한 번 다 보인 뒤 처음으로 돌아가기 전에 쉬는 시간(ms)

function svg(name, attributes, text) {
  const made = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) made.setAttribute(key, value);
  if (text !== undefined) made.textContent = text;
  return made;
}

function element(tag, className, text) {
  const made = document.createElement(tag);
  if (className) made.className = className;
  if (text !== undefined) made.textContent = text;
  return made;
}

const corner = (address) => ({ x: PAD + address * CELL, y: PAD + HEAD });

function cursorPath(address) {
  const { x, y } = corner(address);
  const right = x + CELL;
  const bottom = y + CELL;
  const d = [
    `M${x} ${y + ARM}V${y}H${x + ARM}`,
    `M${right - ARM} ${y}H${right}V${y + ARM}`,
    `M${right} ${bottom - ARM}V${bottom}H${right - ARM}`,
    `M${x + ARM} ${bottom}H${x}V${bottom - ARM}`,
  ];
  return svg("path", { class: "cursor", d: d.join("") });
}

// 칸 넷, 커서, r0을 한 SVG에 그린다. 칸의 갈래는 메모리 화면과 같다(pointed, aimed).
function drawBoard(board, state) {
  const count = state.cells.length;
  const parts = [];
  state.cells.forEach((value, address) => {
    const { x, y } = corner(address);
    parts.push(svg("text", { class: "head", x: x + CELL / 2, y: PAD + HEAD / 2 }, hex(address)));
    const kinds = ["cell"];
    if (address === state.cursor) kinds.push("pointed");
    if (address === state.aim && !state.move) kinds.push("aimed");
    const group = svg("g", { class: kinds.join(" ") });
    group.dataset.address = hex(address);
    group.append(svg("rect", { class: "box", x, y, width: CELL, height: CELL }));
    group.append(svg("text", { class: "value", x: x + CELL / 2, y: y + CELL / 2 }, String(value)));
    parts.push(group);
  });
  const x = PAD + count * CELL + GAP;
  const y = PAD + HEAD;
  parts.push(svg("text", { class: "head", x: x + CELL / 2, y: PAD + HEAD / 2 }, "r0"));
  const register = svg("g", { class: "register" });
  register.append(svg("rect", { class: "box", x, y, width: CELL, height: CELL }));
  register.append(svg("text", { class: "value", x: x + CELL / 2, y: y + CELL / 2 }, String(state.register ?? "")));
  parts.push(register);
  if (state.cursor !== null) parts.push(cursorPath(state.cursor));
  board.setAttribute("viewBox", `0 0 ${x + CELL + PAD} ${y + CELL + PAD}`);
  board.replaceChildren(...parts);
}

// 지금 줄 표시(초록 네모)를 그 줄 가운데 높이로 옮긴다. moving이면 곧게 미끄러진다.
function placeMark(mark, list, line, ms, moving) {
  const item = line === null ? null : list.children[line];
  mark.hidden = !item;
  if (!item) return;
  const to = `translateY(${item.offsetTop + (item.offsetHeight - 10) / 2}px)`;
  const from = mark.style.transform;
  mark.style.transform = to;
  if (moving && from && from !== to) glide(mark, from, to, ms);
}

// 데모 하나를 만든다. cycleMs는 한 사이클의 길이(ms)다. { element, start, stop }을 돌려준다.
// start는 보이기 시작할 때, stop은 가려질 때 부른다.
export function makeDemo(demo, cycleMs) {
  const root = element("div", "demo");
  root.setAttribute("aria-hidden", "true");
  if (demo.title) root.append(element("p", "demo-title", demo.title));
  const board = svg("svg", { class: "demo-board" });
  const logic = element("div", "demo-logic");
  const mark = element("span", "demo-mark");
  const list = element("ol", "demo-lines");
  list.append(...demo.lines.map((line) => element("li", "", line)));
  logic.append(mark, list);
  root.append(board, logic);

  const frames = demo.frames;
  const ms = moveMs(cycleMs);
  let index = 0;
  let timer = null;

  // 모습 하나를 그린다. moving이면 앞 모습에서 움직여 온다.
  function show(at, moving) {
    const before = frames[index];
    const state = frames[at];
    index = at;
    drawBoard(board, state);
    [...list.children].forEach((item, line) => item.classList.toggle("current", line === state.line));
    placeMark(mark, list, state.line, ms, moving);
    if (!moving || calm.matches) return;
    const spots = {
      cursor: board.querySelector(".cursor"),
      corner,
      cell: (address) => board.querySelector(`g.cell[data-address="${hex(address)}"]`),
      register: board.querySelector(".register"),
    };
    slideCursor(before, state, spots, ms);
    carryValue(state, spots, ms);
  }

  function next() {
    if (index === frames.length - 1) {
      show(0, false);
      timer = setTimeout(next, cycleMs);
      return;
    }
    show(index + 1, true);
    timer = setTimeout(next, index === frames.length - 1 ? REST : cycleMs);
  }

  function start() {
    stop();
    if (calm.matches) {
      index = frames.length - 1;
      show(index, false);
      return;
    }
    index = 0;
    show(0, false);
    timer = setTimeout(next, cycleMs);
  }

  function stop() {
    clearTimeout(timer);
    timer = null;
  }

  show(0, false);
  return { element: root, start, stop };
}
