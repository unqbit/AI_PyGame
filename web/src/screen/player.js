// 재생 막대: 챕터 바, ◀ ▶, 재생 버튼의 반짝임.
//
// 챕터 바는 재생 막대의 윗줄이다. 화면 폭을 다 쓰는 얇은 바를 구간으로 나눈다. 실행한 명령
// 하나가 한 구간이다(돌아가기로 다시 한 줄은 다시 한 구간). 구간의 너비는 그 구간의 사이클 수에
// 비례하고, 구간 사이에 작은 틈이 있으며, 지나간 만큼 초록으로 찬다(클리어 전에는 회색). 구간이 너무
// 촘촘하면 틈 없는 선 하나로 그린다. 지금 위치에 작은 점이 있다. 누르거나 끌면 그 자리로 가고(맨 앞은 처음, 맨 끝은 끝),
// 마우스를 올리거나 누르면 그 구간의 이름이 바 위에 뜬다. 실행되지 않은 줄(건너뛴 줄)은 구간이 없다.

import { $, clamp } from "../util.js";
import { now } from "./state.js";

const EDGE = 6; // 바 맨 앞(맨 끝)에서 이만큼 안을 누르면 처음(끝)으로 간다

// 로직 한 줄을 적힌 그대로 돌려준다("4 쓰기" 꼴). 페이지는 줄이 무엇을
// 하는지 풀어 주지 않는다. 로직을 읽는 것은 플레이어와 AI의 몫이다.
// 챕터 바의 구간 이름과 전체 화면의 세 줄 로직이 쓴다.
export function lineName(state, index) {
  const line = state.logic[index];
  return `${line.number ?? index + 1} ${line.text}`;
}

// 구간 목록 [{name, from, to}]. 페이지가 주지 않으면 스텝이 있는 로직 줄로 만든다.
function chapters(state) {
  if (state.chapters) return state.chapters;
  return state.logic
    .map((line, index) => ({ name: lineName(state, index), from: line.from, to: line.to }))
    .filter((line) => line.from !== null && line.from !== undefined);
}

// 구간 하나의 너비가 평균 이만큼(px)보다 좁으면 틈 없이 한 줄 선으로 그린다.
// 그러지 않으면 스텝이 많을 때 틈이 바를 다 차지해 선이 사라진다.
const NARROWEST = 6;

// 구간 한 조각. steps는 그 조각의 사이클 수이고, filled는 그 가운데 지나간 몫(0~1)이다.
function drawPart(steps, filled) {
  const part = document.createElement("span");
  part.style.flexGrow = String(steps);
  const fill = document.createElement("i");
  fill.style.width = `${clamp(filled, 0, 1) * 100}%`;
  part.append(fill);
  return part;
}

export function drawSeek(state) {
  const seek = $("seek");
  const all = chapters(state);
  const at = state.total > 0 ? state.position / state.total : 0;
  const dense = all.length > 1 && seek.clientWidth / all.length < NARROWEST;
  let parts = all.map((chapter) => {
    const steps = chapter.to - chapter.from + 1;
    return drawPart(steps, (state.position - chapter.from + 1) / steps);
  });
  // 구간이 없으면(빈 로직) 빈 바 하나를, 너무 촘촘하면 지나간 만큼 찬 선 하나를 그린다.
  if (parts.length === 0 || dense) parts = [drawPart(1, dense ? at : 0)];
  seek.querySelector(".chapters").replaceChildren(...parts);
  // 오류가 나는 로직이면 재생이 닿기 전부터 바 끝에 작은 빨간 X를 둔다.
  // SVG에는 hidden 속성값이 없어 속성 자체를 붙이고 뗀다.
  seek.querySelector(".end-cross").toggleAttribute("hidden", !state.warning);
  seek.style.setProperty("--at", `${at * 100}%`);
  seek.setAttribute("aria-valuemax", String(state.total));
  // 클리어 전 메모리 페이지에서는 지나간 만큼이 초록이 아니라 회색으로 찬다.
  seek.classList.toggle("pending", state.cleared === false);
  seek.setAttribute("aria-valuenow", String(state.position));
  seek.setAttribute("aria-valuetext", state.count);
}

// 바 위의 x 자리가 가리키는 사이클. 끌면 한 사이클씩 간다. 맨 끝 EDGE 안은 마지막 사이클이다.
// 그러지 않으면 스텝이 많아 1px에 여러 사이클이 들 때 끝까지 끌어도 마지막에 닿지 않는다.
function stepAt(x) {
  const rect = $("seek").getBoundingClientRect();
  if (!now.board || x - rect.left <= EDGE) return 0;
  if (rect.right - x <= EDGE) return now.board.total;
  const ratio = clamp((x - rect.left) / rect.width, 0, 1);
  return Math.ceil(ratio * now.board.total - 1e-9);
}

// x 자리의 구간 이름을 바 위에 보인다. 구간이 없으면 숨긴다.
function showChapter(x) {
  const tip = $("seek").querySelector(".chapter-tip");
  const step = Math.max(1, stepAt(x));
  const chapter = now.board ? chapters(now.board).find((one) => one.from <= step && step <= one.to) : undefined;
  if (chapter === undefined) {
    tip.hidden = true;
    return;
  }
  tip.textContent = chapter.name;
  tip.hidden = false;
  const rect = $("seek").getBoundingClientRect();
  const half = tip.offsetWidth / 2;
  tip.style.left = `${clamp(x - rect.left, half, rect.width - half)}px`;
}

// 갈 수 있는 첫 자리와 마지막 자리. 클리어 전 메모리 페이지는 진행한 곳(limit)까지다.
const firstStep = () => now.board?.first ?? 0;
const lastStep = () => now.board?.limit ?? now.board?.total ?? 0;

// 명령 중간에서 멈춘 자리는 진행한 명령 밖이어도 그대로 둔다(그 자리보다 멀리는 가지 않는다).
function seekTo(step) {
  if (!now.board) return;
  const to = clamp(step, firstStep(), Math.max(lastStep(), now.board.position));
  if (to === now.board.position) return;
  now.byHand = true; // 끌어서 간 자리는 움직임 없이 바로 바뀐다
  now.actions.seek(to);
}

// 명령의 경계. 메모리 페이지는 Python이 준 marks(스텝마다 끝나는 사이클)이고, 보드는 한 칸씩이다.
function marks() {
  if (now.board?.marks) return now.board.marks;
  const all = [];
  for (let at = 0; at <= (now.board?.total ?? 0); at++) all.push(at);
  return all;
}

// ◀, ▶가 떠나는 자리. 보낸 자리가 아직 화면에 오지 않았으면 그 자리다.
function here() {
  return now.sent ?? now.board.position;
}

// 한 명령 앞뒤의 자리. 명령 중간이면 ◀는 그 명령의 시작으로 간다. 갈 곳이 없으면 null이다.
export function previousMark() {
  const before = marks().filter((mark) => mark < here() && mark >= firstStep());
  return before.length > 0 ? before[before.length - 1] : null;
}

export function nextMark() {
  return marks().find((mark) => mark > here() && mark <= lastStep()) ?? null;
}

export function stepBack() {
  const to = now.board ? previousMark() : null;
  if (to !== null) seekBy(to);
}

export function stepForward() {
  const to = now.board ? nextMark() : null;
  if (to !== null) seekBy(to);
}

function seekBy(to) {
  now.sent = to;
  now.stepped = true; // ◀, ▶로 한 스텝 가면 커서, 값, 지금 줄 표시가 움직여 간다
  now.actions.seek(to);
}

export function setupSeek() {
  const seek = $("seek");
  const tip = seek.querySelector(".chapter-tip");
  let hideTimer = null;
  // 바의 폭이 바뀌면 틈을 둘지 다시 정한다. 폰을 돌리거나 전체 화면에 드나들 때다.
  let width = 0;
  new ResizeObserver(() => {
    if (seek.clientWidth === width) return;
    width = seek.clientWidth;
    if (now.board) drawSeek(now.board);
  }).observe(seek);
  seek.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    clearTimeout(hideTimer);
    seek.setPointerCapture(event.pointerId);
    seek.classList.add("held");
    showChapter(event.clientX);
    seekTo(stepAt(event.clientX));
  });
  seek.addEventListener("pointermove", (event) => {
    const held = seek.classList.contains("held");
    // 손가락은 누르고 끄는 동안만 이름이 보인다.
    if (held || event.pointerType === "mouse") showChapter(event.clientX);
    if (held) seekTo(stepAt(event.clientX));
  });
  const release = (event) => {
    seek.classList.remove("held");
    if (event.pointerType === "mouse") return;
    // 손가락을 떼면 이름이 잠깐 보이다가 사라진다.
    clearTimeout(hideTimer);
    hideTimer = setTimeout(() => (tip.hidden = true), 1500);
  };
  seek.addEventListener("pointerup", release);
  seek.addEventListener("pointercancel", release);
  seek.addEventListener("pointerleave", (event) => {
    if (event.pointerType === "mouse" && !seek.classList.contains("held")) tip.hidden = true;
  });
  // 키보드: 화살표는 한 명령씩, Home과 End는 처음과 끝으로.
  seek.addEventListener("keydown", (event) => {
    if (!now.board) return;
    if (event.key === "ArrowLeft" || event.key === "ArrowDown") stepBack();
    else if (event.key === "ArrowRight" || event.key === "ArrowUp") stepForward();
    else if (event.key === "Home") seekTo(0);
    else if (event.key === "End") seekTo(lastStep());
    else return;
    event.preventDefault();
  });
}

// 재생 버튼을 한 번 반짝여 다음에 누를 곳을 알린다. 재생 중에는 반짝이지 않는다.
export function blinkRun() {
  const run = $("run");
  if (now.board?.playing || run.disabled) return;
  run.classList.remove("blink");
  void run.offsetWidth; // 반짝임을 처음부터 다시 하게 한다
  run.classList.add("blink");
}
