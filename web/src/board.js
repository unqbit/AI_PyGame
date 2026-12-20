// 보드 페이지의 시작점이다. 엔진은 없다.
//
// 빌드가 memories/에서 만든 메모리 목록(board.json: 번호, 이름, 메모, 열림)만 읽는다. 메모리 내용은
// 받지 않는다. 메모리 페이지와 같은 코드(screen.js)로, 칸 하나가 메모리 하나인 보드를
// 그린다. 칸은 00번부터 있고 값은 그 칸의 번호이며, 메모리가 없는 번호와 열리지 않은
// 메모리는 읽기 전용 칸처럼 회색이다. 칸, 줄, 재생 막대는 커서만 옮기고, ▶는 커서 아래
// 메모리가 열려 있으면 그 메모리 페이지로 간다. 챕터 바는 메모리 하나가 한 구간이다.
// 설명 탭은 커서 아래 메모리의 메모와 짧은 하는 법을 보인다. 메모리를 고르면 ▶가 한 번 반짝인다.
// 깬 기록은 남기지 않는다.

import { blinkRun, drawScreen, setupScreen } from "./screen.js";
import { $, clamp, hex } from "./util.js";

const BOARD_ROW = 8; // 보드는 한 줄을 이만큼의 칸으로 꽉 채운다

let memories = []; // [{number, title, memo, open}]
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
  // 챕터 바의 위치는 1부터 센다. 메모리 하나가 한 스텝짜리 구간이다.
  const chapters = memories.map((memory, index) => ({ name: `메모리 ${memory.number}`, from: index + 1, to: index + 1 }));
  const now = memories[chosen];
  return {
    cells,
    readonly: gray,
    expected_addresses: [],
    expected: [],
    cursor: chosen,
    logic,
    line: chosen,
    position: chosen + 1,
    total: memories.length,
    chapters,
    stop: "",
    error: false,
    playing: false,
    verdict: null,
    notice: "",
    count: `${chosen + 1} / ${memories.length}`,
    status: `${now.number} ${now.title}${now.open ? "" : " · 잠김"}`,
    canRun: now.open,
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
  $("memo").textContent = memories[chosen].memo ?? "";
}

// 커서를 메모리로 옮긴다. 보드의 끝을 넘어가지 않는다. 시작할 수 있는 메모리면 ▶가 반짝인다.
function choose(index) {
  chosen = clamp(index, 0, memories.length - 1);
  draw();
  if (memories[chosen].open) blinkRun();
}

// 메모리 탭이나 설명 탭 하나만 보인다(좁은 화면). 넓은 화면은 둘 다 보인다.
function showTab(name) {
  const list = name === "memories";
  $("logic-card").hidden = !list;
  $("explain").hidden = list;
  $("tab-memories").setAttribute("aria-selected", String(list));
  $("tab-explain").setAttribute("aria-selected", String(!list));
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
  choose(Math.max(0, memories.findIndex((memory) => memory.number === back)));
}

setupScreen({
  runLabel: "들어가기",
  run: enter,
  stop: () => {},
  seek: (position) => choose(position - 1),
  line: choose,
  cell: choose,
});
$("tab-memories").onclick = () => showTab("memories");
$("tab-explain").onclick = () => showTab("explain");
load();
