// 보드 페이지의 시작점이다. 엔진은 없다.
//
// 빌드가 memories/에서 만든 메모리 목록(board.json: 번호, 이름, 열림)만 읽는다. 메모리 내용은
// 받지 않는다. 메모리 페이지와 같은 코드(screen.js)로, 칸 하나가 메모리 하나인 보드를
// 그린다. 칸은 00번부터 있고 값은 그 칸의 번호이며, 메모리가 없는 번호와 열리지 않은
// 메모리는 읽기 전용 칸처럼 회색이다. 칸, 줄, 재생 막대는 커서만 옮기고, ▶는 커서 아래
// 메모리가 열려 있으면 그 메모리 페이지로 간다. 깬 기록은 남기지 않는다.

import { drawScreen, setupScreen } from "./screen.js";
import { $, clamp, hex } from "./util.js";

const BOARD_ROW = 8; // 보드는 한 줄을 이만큼의 칸으로 꽉 채운다

let memories = []; // [{number, title, open}]
let chosen = 0; // 커서가 있는 메모리

// 메모리 목록을 화면 상태 모양으로 만든다. 그래서 메모리 페이지와 같은 코드가 그린다.
function memoriesState() {
  const count = Math.ceil(memories.length / BOARD_ROW) * BOARD_ROW;
  const cells = [];
  const gray = [];
  for (let address = 0; address < count; address++) {
    cells.push(hex(address));
    if (!memories[address]?.open) gray.push(address);
  }
  const logic = memories.map((memory) => ({ number: memory.number, text: memory.title, note: memory.open ? "" : "잠김" }));
  const step = `${chosen + 1} / ${memories.length}`;
  return {
    cells,
    readonly: gray,
    expected_addresses: [],
    expected: [],
    cursor: chosen,
    logic,
    line: chosen,
    position: chosen,
    total: memories.length - 1,
    stop: "",
    error: false,
    playing: false,
    verdict: null,
    notice: "",
    step,
    count: `메모리 ${step}`,
    canRun: memories[chosen].open,
  };
}

// 메모리가 있는 칸은 누를 수 있다.
function markMemories() {
  const cells = $("memory").querySelectorAll("g[data-address]");
  memories.forEach((memory, index) => {
    cells[index].classList.add("choosable");
    cells[index].onclick = () => choose(index);
  });
}

function draw() {
  drawScreen(memoriesState());
  markMemories();
}

// 커서를 메모리로 옮긴다. 보드의 끝을 넘어가지 않는다.
function choose(index) {
  chosen = clamp(index, 0, memories.length - 1);
  draw();
}

// 고른 메모리의 메모리 페이지로 간다.
function enter() {
  if (!memories[chosen].open) return;
  location.href = `memory.html?memory=${memories[chosen].number}`;
}

async function load() {
  try {
    memories = await (await fetch("board.json")).json();
  } catch (err) {
    console.warn("loading the memory list failed:", err?.message ?? "");
    $("notice").textContent = "메모리 목록을 불러오지 못했어요. 새로 고쳐 주세요.";
    return;
  }
  // 메모리 페이지에서 돌아오면 그 메모리에 커서를 둔다.
  const back = new URLSearchParams(location.search).get("memory");
  chosen = Math.max(0, memories.findIndex((memory) => memory.number === back));
  draw();
}

setupScreen({
  runLabel: "들어가기",
  run: enter,
  stop: () => {},
  seek: choose,
  line: choose,
  cell: choose,
});
load();
