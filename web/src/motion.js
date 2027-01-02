// 화면의 움직임: 커서와 지금 줄 표시가 곧게 미끄러지기, 값이 칸과 레지스터 사이를 날아가기.
// 메모리 화면과 설명의 움직임이 함께 써서 둘이 같게 움직인다.
//
// 움직임의 시간은 재생의 한 사이클 길이에서 센다. 움직임은 한 사이클의 80%라서 어느 속도에서나
// 다음 사이클 전에 끝나고, 재생을 늦추지 않는다. 움직임을 줄이라고 한 기기에서는 움직이지 않는다.

export const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

const SHARE = 0.8; // 한 사이클 가운데 움직이는 몫

// 한 사이클이 cycleMs일 때 움직임 하나의 시간(ms).
export const moveMs = (cycleMs) => cycleMs * SHARE;

// element를 from 모습(transform)에서 to 모습으로 곧게 옮긴다. 다 가면 to 모습으로 남는다.
export function glide(element, from, to, ms) {
  if (calm.matches) return;
  element.animate([{ transform: from }, { transform: to }], { duration: ms, easing: "ease-in-out" });
}

// 값 하나(text)가 from 상자에서 to 상자로 곧게 날아간다. 가는 동안 크기는 from에서 to로 바뀐다.
// 도착할 쪽(arrive)의 값은 날아가는 동안 숨는다(CSS의 .arriving).
export function fly(from, to, arrive, text, ms) {
  if (calm.matches) return;
  const start = from.getBoundingClientRect();
  const end = to.getBoundingClientRect();
  const chip = document.createElement("div");
  chip.className = "flying";
  chip.textContent = text;
  chip.style.left = `${start.left}px`;
  chip.style.top = `${start.top}px`;
  chip.style.width = `${start.width}px`;
  chip.style.height = `${start.height}px`;
  // 창(dialog) 안이면 그 창에 붙인다. 열린 창은 맨 위 층에 있어 body에 붙이면 창 뒤에 가려진다.
  (arrive.closest("dialog") ?? document.body).append(chip);
  arrive.classList.add("arriving");
  const dx = end.left + end.width / 2 - (start.left + start.width / 2);
  const dy = end.top + end.height / 2 - (start.top + start.height / 2);
  const scale = end.width / start.width;
  const motion = chip.animate(
    [{ transform: "none" }, { transform: `translate(${dx}px, ${dy}px) scale(${scale})` }],
    { duration: ms, easing: "ease-in-out" },
  );
  motion.onfinish = () => {
    chip.remove();
    arrive.classList.remove("arriving");
  };
}

// ---- 한 사이클의 움직임 ----
// 메모리 화면과 설명이 앞 모습(before)에서 지금 모습(state)으로 갈 때 함께 쓴다. 모습은 Python이
// 보낸 사이클 하나다(cells, cursor, aim, move). spots는 그 화면의 자리를 찾는 것들이다.
//   cursor      커서 요소. 새 모습으로 그린 뒤의 것
//   corner(a)   칸 a의 왼쪽 위 {x, y}(SVG 좌표)
//   cell(a)     칸 a의 그룹(.box를 가진 g). 없으면 null
//   register    레지스터 상자

// 커서가 앞 칸에서 새 칸으로 곧게(대각선도 그대로) 미끄러진다.
export function slideCursor(before, state, spots, ms) {
  if (before.cursor === null || state.cursor === null || before.cursor === state.cursor) return;
  const from = spots.corner(before.cursor);
  const to = spots.corner(state.cursor);
  glide(spots.cursor, `translate(${from.x - to.x}px, ${from.y - to.y}px)`, "none", ms);
}

// 지금 사이클이 명령의 메모리 사이클이면 값 하나가 칸에서 레지스터로(읽기, 더하기) 또는
// 레지스터에서 칸으로(쓰기) 날아간다. 날아가는 것은 늘 그 칸의 값이다.
export function carryValue(state, spots, ms) {
  if (!state.move) return;
  const cell = spots.cell(state.aim);
  if (!cell || !spots.register) return;
  const text = String(state.cells[state.aim]);
  if (state.move === "read") fly(cell, spots.register, spots.register, text, ms);
  else fly(spots.register, cell.querySelector(".box"), cell, text, ms);
}
