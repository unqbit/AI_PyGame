// 판정의 도장이다. 메모리 페이지만 쓴다. 처음 통과한 순간과, 실행이 중간에 멈춘(오류) 순간에 찍힌다.
//
// 통과는 초록 동그라미, 흰 체크, `통과`이고, 오류는 빨간 동그라미, 흰 X, `오류`다. 화면 가득
// 찍힌다. 3배 크기에서 0.26초 만에 -10도 기운 채로 찍히고, 찍히는 순간 화면이 0.3초 흔들리며
// 고리 둘이 퍼진다. 1초 뒤 0.4초 동안 작아지며 레지스터 줄의 작은 체크(오류는 작은 X) 자리로 가고,
// 그동안 도장 속 글은 사라진다. 도장은 누르는 것을 막지 않는다.
// 움직임 줄이기를 켠 기기에서는 도장 없이 바로 끝난다.

import { $ } from "./util.js";

const LAND = 260; // 찍히는 시간(ms)
const SHAKE = 300; // 화면이 흔들리는 시간
const HOLD = 1000; // 찍힌 채로 있는 시간
const SHRINK = 400; // 작아지는 시간

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// 도장 속 흰 표시: 통과는 체크, 오류는 X. 동그라미는 CSS가 그린다.
const MARKS = {
  pass: { box: "4 6 16 12", path: "M6.5 12.5l3.5 3.5 7.5-8" },
  error: { box: "5 5 14 14", path: "M7 7l10 10M17 7L7 17" },
};

function stampMark(kind) {
  const SVG = "http://www.w3.org/2000/svg";
  const picture = document.createElementNS(SVG, "svg");
  picture.setAttribute("viewBox", MARKS[kind].box);
  const mark = document.createElementNS(SVG, "path");
  mark.setAttribute("d", MARKS[kind].path);
  picture.append(mark);
  return picture;
}

// 화면 가득한 도장 상자: 고리 둘과 도장. 화면 읽기는 건너뛴다(판정 글이 따로 있다).
function makeStamp(word, kind) {
  const box = document.createElement("div");
  box.id = "stamp";
  box.className = kind;
  box.setAttribute("aria-hidden", "true");
  const body = document.createElement("span");
  body.className = "stamp-body";
  const text = document.createElement("b");
  text.textContent = word;
  body.append(stampMark(kind), text);
  const rings = [0, 1].map(() => {
    const ring = document.createElement("span");
    ring.className = "ring";
    return ring;
  });
  box.append(...rings, body);
  return box;
}

// 도장을 찍고, 작아져 끝나면 돌아온다. word는 도장 속 글, findTarget은 작아져 갈 작은 표시를
// 찾는다(판정이 다시 그려지면 그 표시가 바뀌므로 그때 찾는다). kind는 "pass"나 "error"다.
export async function stamp(word, findTarget, kind = "pass") {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const box = makeStamp(word, kind);
  document.body.append(box);
  const body = box.querySelector(".stamp-body");
  const landing = [
    { transform: "scale(3) rotate(-10deg)", opacity: 0 },
    { transform: "scale(1) rotate(-10deg)", opacity: 1 },
  ];
  await body.animate(landing, { duration: LAND, easing: "ease-in", fill: "forwards" }).finished;

  const shaking = [0, -10, 8, -6, 4, -2, 0].map((x) => ({ transform: `translateX(${x}px)` }));
  $("app").animate(shaking, { duration: SHAKE, easing: "linear" });
  const spread = [
    { transform: "scale(1)", opacity: 0.6 },
    { transform: "scale(1.8)", opacity: 0 },
  ];
  box.querySelectorAll(".ring").forEach((ring, index) => {
    ring.animate(spread, { duration: 600, delay: index * 140, easing: "ease-out", fill: "backwards" });
  });
  await wait(HOLD);

  // 작은 표시의 가운데로 가며 그 크기가 된다. 표시가 화면에 없으면 그 자리에서 사라진다.
  const target = findTarget()?.getBoundingClientRect();
  let end = { transform: "scale(0.2) rotate(0deg)", opacity: 0 };
  if (target && target.width > 0) {
    const dx = target.left + target.width / 2 - window.innerWidth / 2;
    const dy = target.top + target.height / 2 - window.innerHeight / 2;
    const scale = target.width / body.offsetWidth;
    end = { transform: `translate(${dx}px, ${dy}px) scale(${scale}) rotate(0deg)`, opacity: 1 };
  }
  box.querySelector("b").animate([{ opacity: 1 }, { opacity: 0 }], { duration: SHRINK / 2, fill: "forwards" });
  const shrinking = [{ transform: "scale(1) rotate(-10deg)", opacity: 1 }, end];
  await body.animate(shrinking, { duration: SHRINK, easing: "ease-in-out", fill: "forwards" }).finished;
  box.remove();
}
