// 깬 메모리를 이 브라우저에 남기고, 메모리를 여는 차례를 정한다. 두 판이 같이 쓴다.
//
// 메모리는 보드에 적힌 차례대로 1-1부터 마지막까지 한 줄이다. 깬 메모리와, 아직 깨지 않은
// 메모리 가운데 맨 앞 하나만 열린다. 이미 깬 메모리는 앞이 비어 있어도 열린 채로 둔다.
// 차례는 화면에서만 지킨다. 서버는 차례를 보지 않는다.
//
// 로그인하지 않고 하는 사람(공개 판은 모두)의 깬 메모리는 이 브라우저에만 남는다.
// 서버로 보내지 않는다.

import { readIds, write } from "./storage.js";

const BROWSER_ITEM = "guest-cleared";

// 이 브라우저에 남긴 깬 메모리의 id 목록.
export const browserCleared = () => readIds(BROWSER_ITEM) ?? [];

export function markBrowserCleared(id) {
  const ids = browserCleared();
  if (!ids.includes(id)) write(BROWSER_ITEM, JSON.stringify([...ids, id]));
}

// 보드 목록(board.json)의 메모리를 보드에 적힌 차례대로 늘어놓는다.
export function memoriesInOrder(list) {
  const numbers = list.boards.flatMap((board) => board.memories);
  return numbers.map((number) => list.memories.find((memory) => memory.number === number));
}

// 다음에 풀 메모리: 아직 깨지 않은 것 가운데 맨 앞. 모두 깼으면 null이다.
// cleared는 깬 메모리 id의 집합이다.
export function nextMemory(list, cleared) {
  return memoriesInOrder(list).find((memory) => !cleared.has(memory.id)) ?? null;
}

// 지금 들어갈 수 있는 메모리 번호의 집합. 빌드가 연 메모리(open) 가운데 깬 것과 다음 하나다.
// 보드 목록에 "in_order": false가 있으면(게임 직접 만들어보기) 차례 없이 모두 연다.
export function openNumbers(list, cleared) {
  if (list.in_order === false) {
    return new Set(list.memories.filter((memory) => memory.open).map((memory) => memory.number));
  }
  const next = nextMemory(list, cleared);
  const open = list.memories.filter((memory) => memory.open && cleared.has(memory.id));
  if (next?.open) open.push(next);
  return new Set(open.map((memory) => memory.number));
}
