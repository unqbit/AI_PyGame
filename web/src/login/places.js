// 보드 목록 파일(board.json)을 읽는다. 대시보드가 메모리를 보드별로 적고, 내 기록이 메모리를
// 보드와 같은 번호("1-1")로 적는 데 쓴다.

// 보드 목록 파일 그대로({boards, memories}). 못 읽으면 null이다.
export async function loadBoards() {
  try {
    return await (await fetch("board.json")).json();
  } catch (err) {
    console.warn("loading the board list failed:", err?.message ?? "");
    return null;
  }
}

// 메모리 번호("00") → 화면에 보이는 번호("1-1"). 파일을 못 읽으면 빈 표를 주고, 그때는 메모리
// 번호를 그대로 쓴다.
export async function loadPlaces() {
  const found = await loadBoards();
  if (!found) return new Map();
  return new Map(found.memories.map((memory) => [memory.number, memory.place]));
}
