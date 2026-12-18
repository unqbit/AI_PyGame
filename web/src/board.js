// 보드 페이지의 시작점이다. 엔진은 없다.
//
// 빌드가 memories/에서 만든 메모리 목록(stages.json: 번호, 이름, 열림)만 읽는다. 메모리 내용은
// 받지 않는다. 메모리 페이지와 같은 코드(screen.js)로, 칸 하나가 메모리 하나인 판을
// 그린다. 칸은 00번부터 있고 값은 그 칸의 번호이며, 메모리가 없는 번호와 열리지 않은
// 메모리는 읽기 전용 칸처럼 회색이다. 칸, 줄, 재생 막대는 커서만 옮기고, ▶는 커서 아래
// 메모리가 열려 있으면 그 메모리 페이지로 간다. 깬 기록은 남기지 않는다.

import { drawScreen, setupScreen } from "./screen.js";
import { $, clamp, hex } from "./util.js";

const STAGE_ROW = 8; // 판은 한 줄을 이만큼의 칸으로 꽉 채운다

let stages = []; // [{number, title, open}]
let chosen = 0; // 커서가 있는 메모리

// 메모리 목록을 화면 상태 모양으로 만든다. 그래서 메모리 페이지와 같은 코드가 그린다.
function stagesState() {
  const count = Math.ceil(stages.length / STAGE_ROW) * STAGE_ROW;
  const cells = [];
  const gray = [];
  for (let address = 0; address < count; address++) {
    cells.push(hex(address));
    if (!stages[address]?.open) gray.push(address);
  }
  const logic = stages.map((stage) => ({ number: stage.number, text: stage.title, note: stage.open ? "" : "잠김" }));
  const step = `${chosen + 1} / ${stages.length}`;
  return {
    cells,
    readonly: gray,
    answers: [],
    goal: [],
    cursor: chosen,
    logic,
    line: chosen,
    position: chosen,
    total: stages.length - 1,
    stop: "",
    error: false,
    playing: false,
    verdict: null,
    notice: "",
    step,
    count: `메모리 ${step}`,
    canRun: stages[chosen].open,
  };
}

// 메모리가 있는 칸은 누를 수 있다.
function markStages() {
  const cells = $("memory").querySelectorAll("g[data-address]");
  stages.forEach((stage, index) => {
    cells[index].classList.add("choosable");
    cells[index].onclick = () => choose(index);
  });
}

function draw() {
  drawScreen(stagesState());
  markStages();
}

// 커서를 메모리로 옮긴다. 판의 끝을 넘어가지 않는다.
function choose(index) {
  chosen = clamp(index, 0, stages.length - 1);
  draw();
}

// 고른 메모리의 메모리 페이지로 간다.
function enter() {
  if (!stages[chosen].open) return;
  location.href = `memory.html?stage=${stages[chosen].number}`;
}

async function load() {
  try {
    stages = await (await fetch("stages.json")).json();
  } catch (err) {
    console.warn("loading the memory list failed:", err?.message ?? "");
    $("notice").textContent = "메모리 목록을 불러오지 못했어요. 새로 고쳐 주세요.";
    return;
  }
  // 메모리 페이지에서 돌아오면 그 메모리에 커서를 둔다.
  const back = new URLSearchParams(location.search).get("stage");
  chosen = Math.max(0, stages.findIndex((stage) => stage.number === back));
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
