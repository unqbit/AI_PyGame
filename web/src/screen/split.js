// 화면 나누기: 넓은 화면의 경계선과 휴대폰 화면 맞추기.
//
// 넓은 화면에서는 왼쪽과 오른쪽 열 사이 세로선을 끌면 왼쪽 열 너비가, 로직과 AI 대화 사이
// 가로선을 끌면 로직 높이가 바뀐다. 선에 초점을 두고 화살표 키로도 옮긴다.
// 휴대폰에서는 메모리 아래 손잡이로 메모리 높이를 바꾸고, 페이지가 스크롤되지 않게 붙잡으며,
// 페이지를 키보드가 남긴 화면 부분에 맞춘다.

import { $, clamp, phone } from "../util.js";
import { now } from "./state.js";
import { MIN_MEMORY, followCursor, sizeBoard } from "./view.js";

// ---- 휴대폰의 메모리 높이 손잡이 ----
// 메모리 아래 손잡이를 위로 끌면 메모리가 작아지고 목록이 커진다.
// 잡고 있는 동안은 페이지가 움직이지 않는다.
let held = false;
let screenDrag = null;
$("screen-handle").addEventListener("pointerdown", (event) => {
  screenDrag = { y: event.clientY, height: $("view").clientHeight };
  held = true;
  $("screen-handle").classList.add("held");
  $("screen-handle").setPointerCapture(event.pointerId);
});
$("screen-handle").addEventListener("pointermove", (event) => {
  if (!screenDrag) return;
  now.screenHeight = clamp(screenDrag.height + event.clientY - screenDrag.y, MIN_MEMORY, window.innerHeight * 0.6);
  sizeBoard();
  followCursor(false);
});
function endScreenDrag() {
  screenDrag = null;
  held = false;
  $("screen-handle").classList.remove("held");
}
$("screen-handle").addEventListener("pointerup", endScreenDrag);
$("screen-handle").addEventListener("pointercancel", endScreenDrag);

// ---- 휴대폰의 페이지 붙잡기 ----
// 휴대폰에서는 페이지 자체가 스크롤되지 않는다. 이것이 없으면 스크롤할 것이 없는 곳에
// 손가락을 대도 페이지가 움직여, 주소창이 내려와 위쪽 막대를 가린다.
function canScroll(element) {
  for (let box = element; box; box = box.parentElement) {
    const scrolls = ["auto", "scroll"].includes(getComputedStyle(box).overflowY);
    // 1픽셀 넘는 것은 반올림일 뿐이고, 스크롤할 것이 없다.
    if (scrolls && box.scrollHeight > box.clientHeight + 1) return true;
  }
  return false;
}

function holdPage(event) {
  // 손잡이를 잡고 있는 동안은 끝을 지나갔다 돌아와도 그 동작 전체가 손잡이 몫이다.
  if (held) {
    if (event.cancelable) event.preventDefault();
    return;
  }
  // 두 손가락이나 이미 확대된 페이지는 브라우저 자체 확대에 맡긴다.
  const zooming = event.touches.length > 1 || (window.visualViewport?.scale ?? 1) > 1;
  if (!phone.matches || zooming || !event.cancelable) return;
  // 입력 요소에는 손가락이 필요하다. 진행바는 끌고, 긴 글은 옆으로 민다.
  if (event.target.closest("input") || canScroll(event.target)) return;
  event.preventDefault();
}
document.addEventListener("touchmove", holdPage, { passive: false });

// ---- 키보드가 남긴 화면 ----
// 페이지를 키보드가 남긴 화면 부분에 맞춘다.
function fitPage() {
  const seen = window.visualViewport;
  if (!seen) return;
  document.documentElement.style.setProperty("--view-height", `${seen.height}px`);
  document.documentElement.style.setProperty("--view-top", `${seen.offsetTop}px`);
}

if (window.visualViewport) {
  window.visualViewport.addEventListener("resize", fitPage);
  window.visualViewport.addEventListener("scroll", fitPage);
}
fitPage();

// ---- 넓은 화면의 경계선 ----

function setLeft(x) {
  const app = $("app").getBoundingClientRect();
  const share = clamp((x - app.left) / app.width, 0.35, 0.8);
  $("app").style.setProperty("--left", `${(share * 100).toFixed(1)}%`);
}

function setUpper(_x, y) {
  const app = $("app").getBoundingClientRect();
  const upper = clamp(y - app.top, 80, app.height - 160);
  $("app").style.setProperty("--upper", `${Math.round(upper)}px`);
}

function dragSplit(split, setSize) {
  if (!split) return;
  split.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    split.setPointerCapture(event.pointerId);
    split.classList.add("held");
  });
  split.addEventListener("pointermove", (event) => {
    if (split.classList.contains("held")) setSize(event.clientX, event.clientY);
  });
  const release = () => split.classList.remove("held");
  split.addEventListener("pointerup", release);
  split.addEventListener("pointercancel", release);
  split.addEventListener("keydown", (event) => {
    const moves = { ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20] };
    if (!(event.key in moves)) return;
    event.preventDefault();
    const [dx, dy] = moves[event.key];
    const line = split.getBoundingClientRect();
    setSize(line.left + dx, line.top + dy);
  });
}

dragSplit($("split-x"), setLeft);
dragSplit($("split-y"), setUpper);
