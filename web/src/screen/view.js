// 메모리 보기를 조절한다: 크기, 커서 따라가기, 끌기, 전체 화면.
//
// 넓은 화면에서는 메모리가 왼쪽 열의 너비에 맞는다. 휴대폰과 전체 화면에서는 상자를 채운다.
// 넓은 화면에서 메모리가 보기 영역보다 길면 휠은 위아래로 스크롤한다.
// 휠(또는 트랙패드 핀치)과 두 손가락은 크기를 바꾸고, 마우스나 한 손가락은 크기와
// 상관없이 메모리를 어디로든 옮긴다. 커서를 따라가는 동안에는 커서 칸이 늘 보인다.
// 손으로 메모리를 옮기면 따라가기나 실행을 누를 때까지 따라가지 않는다.
// 전체 화면은 메모리와 그 아래 두 줄이 화면을 채운다. 화면 방향은 기기가 정한다.

import * as lang from "../lang.js";
import { $, clamp, phone } from "../util.js";
import { CELL, corner, drawMemory, now } from "./draw.js";

let userZoom = null; // 휠이나 두 손가락으로 고른 크기. null이면 기본 크기를 쓴다
let pan = null; // 메모리의 왼쪽 위 모서리를 옮긴 자리. null이면 원래 자리다
let following = true;

export const inFull = () => $("screen").classList.contains("full");

function boardSize() {
  const box = $("memory").viewBox.baseVal;
  return { width: box.width, height: box.height };
}

// 메모리 전체가 상자 안에 다 보이는 크기.
function fitZoom() {
  const { width, height } = boardSize();
  const view = $("view");
  return Math.min(view.clientWidth / width, view.clientHeight / height);
}

const MIN_ZOOM = 0.4; // 휠과 두 손가락으로 줄일 수 있는 가장 작은 배율
const MAX_ZOOM = 3; // 키울 수 있는 가장 큰 배율
const PHONE_MAX_ZOOM = 2.2; // 휴대폰의 기본 크기가 넘지 않는 배율

// 기본 크기. 칸이 크게 보이도록 보기 영역의 너비를 채운다. 전체 화면에서는 다 들어가게 한다.
function defaultZoom() {
  if (inFull()) return 0.94 * fitZoom();
  const across = $("view").clientWidth / boardSize().width;
  return phone.matches ? clamp(across, 0.7, PHONE_MAX_ZOOM) : clamp(across, 0.5, 1.6);
}

function currentZoom() {
  return userZoom === null ? defaultZoom() : clamp(userZoom, MIN_ZOOM, MAX_ZOOM);
}

export const MIN_MEMORY = 90; // 휴대폰의 메모리는 이보다 작아지지 않는다
const MIN_LIST = 140; // 휴대폰에서 메모리 아래 목록(로직, 대화)에 늘 남기는 높이

// 휴대폰에서 메모리 말고 늘 보이는 것들의 높이. 아래 목록은 넣지 않는다.
function besideMemory() {
  let total = $("screen").offsetHeight - $("view").offsetHeight;
  for (const id of ["top", "tabs"]) total += $(id)?.offsetHeight ?? 0;
  return total;
}

// 휴대폰에서는 메모리가 위쪽을 차지한다. 메모리 전체가 들어갈 만큼 높되 화면의 42%를
// 넘지 않는다. 화면이 짧아지면(키보드가 열리면) MIN_MEMORY까지 작아진다.
function placeScreen() {
  if (!phone.matches || !now.board) return;
  const { width, height } = boardSize();
  const fill = height * Math.min($("view").clientWidth / width, PHONE_MAX_ZOOM);
  // 짧은 화면(가로로 든 휴대폰)에서는 메모리를 줄여, 목록이 들어가게 한다.
  const share = window.innerHeight < 520 ? 0.3 : 0.42;
  const wanted = now.screenHeight ?? Math.min(fill, window.innerHeight * share);
  const room = document.body.clientHeight - besideMemory() - MIN_LIST;
  const memory = Math.max(MIN_MEMORY, Math.min(wanted, room));
  document.documentElement.style.setProperty("--screen-height", `${Math.round(memory)}px`);
}

// 메모리의 크기와 자리를 지금 보기 영역에 맞춘다.
export function sizeBoard() {
  if (!now.board) return;
  placeScreen();
  const { width, height } = boardSize();
  const z = currentZoom();
  $("memory").setAttribute("width", width * z);
  $("memory").setAttribute("height", height * z);
  placeBoard(false);
}

const TOP = 8; // 넓은 화면에서 메모리 위의 여백

// 메모리와 보기 영역의 가로세로 크기.
function sizes() {
  const { width, height } = boardSize();
  const z = currentZoom();
  const view = $("view");
  return { width: width * z, height: height * z, viewWidth: view.clientWidth, viewHeight: view.clientHeight };
}

// 메모리의 원래 자리. 넓은 화면에서는 왼쪽 위, 아니면 들어갈 때 가운데다.
function home() {
  if (!phone.matches && !inFull()) return { x: 0, y: TOP };
  const { width, height, viewWidth, viewHeight } = sizes();
  return { x: Math.max(0, (viewWidth - width) / 2), y: Math.max(0, (viewHeight - height) / 2) };
}

// 메모리는 어디로든 갈 수 있지만, 칸 하나만큼은 보기 영역 안에 남긴다.
function keepInView({ x, y }) {
  const { width, height, viewWidth, viewHeight } = sizes();
  return { x: clamp(x, CELL - width, viewWidth - CELL), y: clamp(y, CELL - height, viewHeight - CELL) };
}

const boardPlace = () => (pan === null ? home() : keepInView(pan));

function placeBoard(smooth) {
  const { x, y } = boardPlace();
  $("memory").classList.toggle("glide", smooth);
  $("memory").style.transform = `translate(${x}px, ${y}px)`;
  showFollowButton();
}

function moveBoard(x, y) {
  pan = keepInView({ x, y });
  placeBoard(false);
}

// 원래 크기와 자리로 되돌린다.
function resetView() {
  userZoom = null;
  pan = null;
  following = true;
  sizeBoard();
}

// 플레이어가 메모리를 옮기거나 크기를 바꾸면 따라가기 버튼이 나온다.
function showFollowButton() {
  $("to-cursor").hidden = following && userZoom === null;
}

// 따라가기는 한 번에 다 되돌린다. 원래 크기로 돌리고 커서가 보이게 한다.
export function followAgain() {
  resetView();
  followCursor(true, true);
}

// 한 방향으로, 빈 가장자리를 남기지 않고 칸을 보기 영역 가운데에 둔다.
function centered(cell, size, view, usual) {
  return size > view ? clamp(view / 2 - cell, view - size, 0) : usual;
}

// 커서 칸이 보기 영역 가운데에 보이게 메모리를 옮긴다. `always`면 칸이 이미 보여도
// 메모리 자리를 다시 맞춘다.
export function followCursor(smooth, always = false) {
  if (!following || !$("cursor")) return;
  const z = currentZoom();
  const { width, height, viewWidth, viewHeight } = sizes();
  const cell = corner(now.board.cursor);
  const place = boardPlace();
  const left = place.x + cell.x * z;
  const top = place.y + cell.y * z;
  const seen = left >= 0 && top >= 0 && left + CELL * z <= viewWidth && top + CELL * z <= viewHeight;
  if (seen && !always) return;
  const usual = home();
  pan = {
    x: centered((cell.x + CELL / 2) * z, width, viewWidth, usual.x),
    y: centered((cell.y + CELL / 2) * z, height, viewHeight, usual.y),
  };
  placeBoard(smooth);
}

// 커서를 다시 따라간다. 실행을 누를 때 쓴다.
export function startFollowing() {
  following = true;
  followCursor(true, true);
  showFollowButton();
}

// 보기 영역의 점 (x, y)를 제자리에 둔 채 크기를 바꾼다.
function setZoom(next, x, y) {
  const before = currentZoom();
  const place = boardPlace();
  userZoom = clamp(next, MIN_ZOOM, MAX_ZOOM);
  const scale = currentZoom() / before;
  pan = { x: x - (x - place.x) * scale, y: y - (y - place.y) * scale };
  sizeBoard();
  pan = boardPlace();
}

// ---- 손가락, 마우스, 휠 ----
// 보기 영역 위의 손가락, 마우스 끌기, 탭을 다룬다.
const touches = new Map();
let pinch = null;
let press = null;

function viewPoint(x, y) {
  const rect = $("view").getBoundingClientRect();
  return { x: x - rect.left, y: y - rect.top };
}

// 두 손가락 사이 거리와 그 가운데 점.
function twoFingers() {
  const [a, b] = [...touches.values()];
  return { distance: Math.hypot(a.x - b.x, a.y - b.y), middle: viewPoint((a.x + b.x) / 2, (a.y + b.y) / 2) };
}

// 한 손가락이나 마우스가 메모리의 지금 자리에서 옮기기를 시작한다.
function startPress(x, y, dragging) {
  press = { x, y, dragging, from: boardPlace() };
}

function onPointerDown(event) {
  if (event.button !== 0) return;
  // 첫 손가락이면 새로 시작한다. 그래야 떼는 것을 놓친 손가락이 남지 않는다.
  if (event.isPrimary) touches.clear();
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  startPress(event.clientX, event.clientY, false);
  // 보드 페이지에서는 칸이 따로 버튼 노릇을 한다.
  // 전체 화면은 재생만 보는 화면이라 칸도 빈 곳과 같다.
  press.onCell = now.actions.cell !== undefined && !inFull() && event.target.closest("g[data-address]") !== null;
  if (touches.size === 2) {
    pinch = { ...twoFingers(), zoom: currentZoom() };
    press = null;
  }
}

function onPointerMove(event) {
  if (!touches.has(event.pointerId)) return;
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (pinch && touches.size === 2) {
    // 두 손가락은 크기를 바꾸고 메모리도 함께 옮긴다.
    const { distance, middle } = twoFingers();
    setZoom((pinch.zoom * distance) / pinch.distance, pinch.middle.x, pinch.middle.y);
    const place = boardPlace();
    moveBoard(place.x + middle.x - pinch.middle.x, place.y + middle.y - pinch.middle.y);
    pinch.middle = middle;
    return;
  }
  if (!press) return;
  const dx = event.clientX - press.x;
  const dy = event.clientY - press.y;
  if (!press.dragging) {
    // 조금 흔들린 것은 아직 클릭이나 탭이다.
    if (Math.hypot(dx, dy) < 5) return;
    press.dragging = true;
    $("view").classList.add("dragging");
    $("view").setPointerCapture(event.pointerId);
  }
  following = false;
  moveBoard(press.from.x + dx, press.from.y + dy);
}

function onPointerUp(event) {
  if (!touches.delete(event.pointerId)) return;
  if (pinch && touches.size === 1) {
    // 남은 손가락이 이어서 메모리를 옮긴다.
    const [rest] = [...touches.values()];
    startPress(rest.x, rest.y, true);
  }
  if (touches.size < 2) pinch = null;
  if (touches.size > 0) return;
  $("view").classList.remove("dragging");
  const tapped = press && !press.dragging && !press.onCell && event.type === "pointerup";
  press = null;
  // 전체 화면에서 손가락으로 탭하면 막대를 보이거나 숨긴다. 옮기기와 크기 바꾸기는 막대를 건드리지 않는다.
  if (tapped && inFull() && event.pointerType !== "mouse") toggleBar();
}

$("view").addEventListener("pointerdown", onPointerDown);
// 전체 화면에서는 칸을 눌러도 아무것도 열지 않는다. 끌어서 옮기기는 그대로다.
$("view").addEventListener(
  "click",
  (event) => {
    if (inFull()) event.stopPropagation();
  },
  true,
);
$("view").addEventListener("pointermove", onPointerMove);
// 페이지 전체에 단다. 손가락이 아직 닿아 있는 동안 메모리가 다시 그려질 수 있기 때문이다.
document.addEventListener("pointerup", onPointerUp);
document.addEventListener("pointercancel", onPointerUp);
// 휠이나 트랙패드 핀치는 마우스 자리를 중심으로 크기를 바꾼다. 다만 메모리가 보기 영역보다 길면
// 휠은 메모리를 위아래로 스크롤하고, 크기는 Ctrl과 휠(트랙패드 핀치)로 바꾼다.
function scrollBoard(event) {
  const { height, viewHeight } = sizes();
  if (event.ctrlKey || height + 2 * TOP <= viewHeight) return false;
  // 줄 단위로 오는 휠(Firefox)은 픽셀로 바꾼다.
  const dy = event.deltaMode === 1 ? event.deltaY * 20 : event.deltaY;
  const place = boardPlace();
  following = false;
  pan = { x: place.x, y: clamp(place.y - dy, viewHeight - height - TOP, TOP) };
  placeBoard(false);
  return true;
}

$("view").addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    if (scrollBoard(event)) return;
    const point = viewPoint(event.clientX, event.clientY);
    setZoom(currentZoom() * (event.deltaY < 0 ? 1.1 : 1 / 1.1), point.x, point.y);
  },
  { passive: false },
);

// ---- 전체 화면 ----
let barTimer = null;
let swipe = null;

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

let mouseInFull = false;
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
  const one = event.touches.length === 1 && userZoom === null;
  swipe = one ? { x: event.touches[0].clientX, y: event.touches[0].clientY, time: event.timeStamp } : null;
});
$("screen").addEventListener("touchend", (event) => {
  if (!swipe || !inFull()) return;
  const end = event.changedTouches[0];
  const quick = event.timeStamp - swipe.time < 300;
  if (quick && end.clientY - swipe.y > 90 && Math.abs(end.clientX - swipe.x) < 60) leaveFull();
  swipe = null;
});

// ---- 화면 크기가 바뀔 때 ----
window.addEventListener("resize", sizeBoard);
// 휴대폰에서 화면 높이가 바뀌면(키보드, 탭 바꾸기) 메모리 크기를 다시 맞춘다.
new ResizeObserver(() => {
  if (phone.matches) sizeBoard();
}).observe($("app"));
// 넓은 화면에서 왼쪽 열의 크기가 바뀌면(창, 경계선) 메모리 크기를 다시 맞춘다.
new ResizeObserver(() => {
  if (!phone.matches) sizeBoard();
}).observe($("view"));
// 넓은 화면과 좁은 화면을 오가면 한 줄의 칸 수가 바뀌므로 메모리를 다시 그린다.
phone.addEventListener("change", () => {
  if (!now.board) return;
  pan = null;
  drawMemory(now.board);
  sizeBoard();
  followCursor(false, true);
});
