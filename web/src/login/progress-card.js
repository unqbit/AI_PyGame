// 대시보드의 진행 카드. 로그인한 사람과 게스트에게만 보인다.
//
// 다음에 풀 메모리가 있는 보드 하나를 보인다: 첫 줄에 보드 이름과 그 보드에서 깬 수 / 전체,
// 둘째 줄에 메모리마다 작은 네모(깬 것은 초록, 다음 것은 초록 테두리, 나머지는 회색 테두리),
// 셋째 줄에 다음 메모리. 모두 깼으면 마지막 보드를 보이고 셋째 줄은 뺀다.

import { nextMemory } from "../progress.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

// 네모 하나. 깬 것은 done, 다음 것은 next다.
function square(kind) {
  const item = document.createElement("li");
  if (kind) item.className = kind;
  return item;
}

// list는 board.json, cleared는 깬 메모리 id의 집합이다.
export function drawProgress(list, cleared) {
  const next = nextMemory(list, cleared);
  const board = next ? list.boards.find((one) => one.memories.includes(next.number)) : list.boards.at(-1);
  const number = list.boards.indexOf(board) + 1;
  const inBoard = board.memories.map((each) => list.memories.find((memory) => memory.number === each));
  const done = inBoard.filter((memory) => cleared.has(memory.id)).length;
  $("progress-title").textContent = lang.text("page.board.title", { number, name: board.title });
  $("progress-count").textContent = lang.text("page.start.progress_count", { done, all: inBoard.length });
  const squares = inBoard.map((memory) => {
    if (cleared.has(memory.id)) return square("done");
    return square(memory === next ? "next" : "");
  });
  $("progress-squares").replaceChildren(...squares);
  $("progress-next").hidden = !next;
  if (next) {
    $("progress-next").textContent = lang.text("page.start.progress_next", {
      place: next.place,
      title: next.title,
    });
  }
  $("progress-card").hidden = false;
}
