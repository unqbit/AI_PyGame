// 메모리 화면의 상태와 칸의 자리. 메모리 화면의 파일들이 모두 이것을 읽는다.
// 이 파일은 아무것도 import하지 않는다. 그래서 파일끼리 서로를 부르며 얽히지 않는다.

// 화면 상태. 그리기(draw.js)가 바꾸고, 나머지 파일은 읽는다.
export const now = {
  board: null, // 지금 그린 화면 상태
  // ◀, ▶로 보냈지만 아직 화면에 오지 않은 자리. 없으면 여러 번 빨리 누를 때 같은 자리를 또 보낸다.
  sent: null,
  // 페이지가 준 버튼의 할 일: run, stop, seek(to), line(index), speed(), cell(index), runLabel
  actions: null,
  screenHeight: null, // 플레이어가 손잡이를 끈 뒤의 휴대폰 메모리 높이
  answer: false, // [정답]을 눌러 목적지 칸에 기대값을 보이는 중인가
  // 다음 화면이 어떻게 온 것인가. 손으로 고른 자리(재생 막대, 로직 줄)는 움직임 없이 바로 바뀌고,
  // ◀, ▶로 간 한 스텝은 재생처럼 움직인다. 그린 뒤 지운다.
  byHand: false,
  stepped: false,
  rollNext: false, // [새 값]을 눌렀다. 다음 화면에서 바뀐 시작값을 굴린다
};

export const CELL = 52; // 배율 1에서 칸 하나의 너비와 높이
export const HEAD = 28; // 칸 위에 열 머리글을 적을 자리
export const LABEL = 36; // 칸 왼쪽에 행 이름을 적을 자리

// 한 줄의 칸 수. 폰도 넓은 화면처럼 0~F를 한 줄에 놓는다.
export const PER_ROW = 16;

// 메모리 칸의 왼쪽 위 모서리를 돌려준다.
export function corner(address) {
  return { x: LABEL + (address % PER_ROW) * CELL, y: HEAD + Math.floor(address / PER_ROW) * CELL };
}
