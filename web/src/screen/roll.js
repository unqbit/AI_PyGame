// 새 값 버튼을 누른 뒤, 바뀐 시작값 칸의 숫자가 주사위처럼 짧게 굴러 새 값에 멈춘다.
// 구르는 동안에는 숫자만 바꾸고 화면 상태(now.board)는 이미 새 값이다. 그래서 ▶를 누르면
// 구르기를 멈추고 바로 새 값으로 시작한다. 움직임을 줄이라고 한 기기에서는 구르지 않는다(draw.js).

import { $ } from "../util.js";

const TURN_MS = 70; // 숫자가 한 번 바뀌는 사이
const ROLL_MS = 560; // 구르는 시간. 0.6초 안에 끝난다

let timer = null;
let done = null;
let finish = null;

// 0부터 top까지의 아무 정수.
function anyUpTo(top) {
  return Math.floor(Math.random() * (top + 1));
}

// addresses(칸 주소의 16진수 글) 칸의 숫자를 굴린다. finals는 칸마다 멈출 값이고, 다 구르면
// redraw로 화면을 다시 그려 새 값을 보인다.
export function startRoll(addresses, finals, redraw) {
  stopRoll();
  const texts = addresses
    .map(address => $("memory").querySelector(`g[data-address="${address}"] text.value`))
    .filter(Boolean);
  if (texts.length === 0) return;
  const tops = finals.map(value => (value < 100 ? 99 : 255));
  for (const text of texts) text.parentElement.classList.add("rolling");
  timer = setInterval(() => {
    texts.forEach((text, index) => {
      text.textContent = String(anyUpTo(tops[index]));
    });
  }, TURN_MS);
  finish = redraw;
  done = setTimeout(stopRoll, ROLL_MS);
}

// 구르기를 멈추고 새 값을 보인다. 구르고 있지 않으면 아무것도 하지 않는다.
export function stopRoll() {
  if (timer === null) return;
  clearInterval(timer);
  clearTimeout(done);
  timer = null;
  done = null;
  const redraw = finish;
  finish = null;
  redraw();
}

export const rolling = () => timer !== null;
