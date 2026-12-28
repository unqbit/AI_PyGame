// 메모리 번호("00") → 화면에 보이는 번호("1-1"). 보드 목록 파일(board.json)에서 읽는다.
// 통계와 내 기록이 메모리를 보드와 같은 번호로 적는 데 쓴다. 파일을 못 읽으면 빈 표를 주고,
// 그때는 메모리 번호를 그대로 쓴다.

export async function loadPlaces() {
  try {
    const found = await (await fetch("board.json")).json();
    return new Map(found.memories.map((memory) => [memory.number, memory.place]));
  } catch (err) {
    console.warn("loading the board list failed:", err?.message ?? "");
    return new Map();
  }
}
