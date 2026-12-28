// 전체 화면: 메모리와 그 아래 두 줄이 화면을 채운다. 화면 방향은 기기가 정한다.
//
// 재생 막대는 마우스가 멈추면 비켜 주고, 손가락이면 로직이 재생되는 동안만 비켜 준다.
// 손가락으로 탭하면 막대를 보이거나 숨긴다. Esc, 브라우저의 전체 화면 끝내기, 아래로 빠르게
// 쓸기로 나간다. 들어가고 나갈 때마다 메모리를 원래 크기와 자리로 되돌린다(view.js).

import * as lang from "../lang.js";
import { $ } from "../util.js";
import { now } from "./state.js";
import { followCursor, inFull, onFullTap, resetView, zoomed } from "./view.js";

let barTimer = null;
let swipe = null;
let mouseInFull = false;

export function enterFull() {
  $("screen").classList.add("full", "show-bar");
  $("full").setAttribute("aria-label", lang.text("page.screen.full_exit"));
  document.body.classList.add("in-full");
  const screen = $("screen");
  if (document.fullscreenEnabled && screen.requestFullscreen) screen.requestFullscreen().catch(() => {});
  resetView();
  followCursor(false);
  hideBarSoon();
}

export function leaveFull() {
  if (!inFull()) return;
  $("screen").classList.remove("full", "show-bar", "hide-pointer");
  $("full").setAttribute("aria-label", lang.text("page.screen.full"));
  document.body.classList.remove("in-full");
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  resetView();
  followCursor(false);
}

function showBar() {
  $("screen").classList.add("show-bar");
  $("screen").classList.remove("hide-pointer");
  hideBarSoon();
}

function toggleBar() {
  if ($("screen").classList.contains("show-bar")) $("screen").classList.remove("show-bar");
  else showBar();
}

// 마우스가 멈추면 막대가 비켜 준다. 손가락일 때는 로직이 재생되는 동안만 그렇고,
// 그 밖에는 탭으로만 바뀐다.
function hideBarSoon() {
  clearTimeout(barTimer);
  barTimer = setTimeout(() => {
    if (!inFull()) return;
    // 탭한 버튼은 손가락을 뗀 뒤에도 :hover가 남아서, 마우스일 때만 :hover를 본다.
    if (mouseInFull ? $("player").matches(":hover") : !now.board.playing) return;
    $("screen").classList.remove("show-bar");
    $("screen").classList.toggle("hide-pointer", mouseInFull);
  }, 2500);
}

onFullTap(toggleBar);

$("screen").addEventListener("pointerdown", (event) => {
  mouseInFull = event.pointerType === "mouse";
});
$("screen").addEventListener("pointermove", (event) => {
  if (!inFull() || event.pointerType !== "mouse") return;
  mouseInFull = true;
  showBar();
});

$("player").addEventListener("pointerdown", () => {
  if (inFull()) hideBarSoon();
});
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement) leaveFull();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") leaveFull();
});
// 전체 화면에서 아래로 빠르게 쓸면 나간다. 메모리를 키웠을 때는 예외로,
// 손가락은 메모리만 옮긴다.
$("screen").addEventListener("touchstart", (event) => {
  const one = event.touches.length === 1 && !zoomed();
  swipe = one ? { x: event.touches[0].clientX, y: event.touches[0].clientY, time: event.timeStamp } : null;
});
$("screen").addEventListener("touchend", (event) => {
  if (!swipe || !inFull()) return;
  const end = event.changedTouches[0];
  const quick = event.timeStamp - swipe.time < 300;
  if (quick && end.clientY - swipe.y > 90 && Math.abs(end.clientX - swipe.x) < 60) leaveFull();
  swipe = null;
});
