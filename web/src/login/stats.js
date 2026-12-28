// 로그인 판 대시보드의 보드별 메모리 목록을 그린다.
//
// 보드와 메모리는 보드 목록 파일(board.json)에서, 메모리마다 깬 사람 수는 서버의 /api/stats에서
// 읽는다. 줄마다 화면에 보이는 번호("1-1")와 이름이 있고, 깬 사람이 있는 줄에만 "12명"이 붙는다.
// 서버에 닿지 않으면 수 없이 목록만 그리고 한 줄로 알린다. 시작 버튼은 그대로 쓴다.

import { publicStats } from "./account.js";
import { loadBoards } from "./places.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

// 메모리 한 줄: 번호, 이름, 깬 사람 수. 수가 0이거나 모르면 수를 붙이지 않는다.
function memoryRow(memory, clearers) {
  const row = document.createElement("li");
  row.className = "item";
  const place = document.createElement("span");
  place.className = "place";
  place.textContent = memory.place;
  const title = document.createElement("span");
  title.textContent = memory.title;
  row.append(place, title);
  if (clearers > 0) {
    const count = document.createElement("span");
    count.className = "value";
    count.textContent = lang.text("page.start.clearers", { count: clearers.toLocaleString("ko-KR") });
    row.append(count);
  }
  return row;
}

// 보드 하나의 묶음: 보드 이름과 그 메모리들의 목록.
function boardList(board, index, memories, counts) {
  const part = document.createElement("section");
  part.className = "memory-list";
  const title = document.createElement("h2");
  title.textContent = lang.text("page.board.title", { number: index + 1, name: board.title });
  const list = document.createElement("ol");
  list.className = "list";
  for (const number of board.memories) {
    const memory = memories.find((item) => item.number === number);
    if (memory) list.append(memoryRow(memory, counts.get(number) ?? 0));
  }
  part.append(title, list);
  return part;
}

export async function drawStats() {
  const [{ status, data }, found] = await Promise.all([publicStats(), loadBoards()]);
  if (status !== 200 || !found) $("stats-error").hidden = false;
  if (!found) return;
  const counts = new Map();
  if (status === 200) for (const memory of data.memories) counts.set(memory.number, memory.clearers);
  const parts = found.boards.map((board, index) => boardList(board, index, found.memories, counts));
  $("memory-lists").replaceChildren(...parts);
}
