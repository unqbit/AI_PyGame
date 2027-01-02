// 메모리에 처음 들어온 사람에게 그림 넷으로 화면을 알려 준다.
//
// 그림(images/guide-N.svg)은 받아서 창 안에 그대로 넣는다. 그림에 data-part로 표시한 것만
// 메모리 화면과 같은 움직임(motion.js)으로 잠깐 쉬었다 되풀이한다. 커서 그림(2)은 커서가 00에서
// 01로 미끄러지고, 레지스터 그림(3)은 00의 값이 r0으로 날아간다. 움직임을 줄이라고 한 기기에서는
// 그림이 멈춰 있다.
// 본 적이 있는지는 이 브라우저에만 남긴다. 남기지 못하는 브라우저에서는 들어올 때마다 보인다.

import * as lang from "./lang.js";
import { carryValue, moveMs, slideCursor } from "./motion.js";
import { loadList } from "./progress.js";
import { read, write } from "./storage.js";
import { $ } from "./util.js";

const SEEN = "aipygame-guide";
const PAGES = ["memory", "cursor", "register", "ai"];
const REST = 1400; // 움직임 사이에 쉬는 시간(ms)
const CELL = 53; // 그림의 칸 한 변
const FIRST = { x: 34, y: 64 }; // 커서 그림의 00 칸 왼쪽 위

let now = 0;
let cycleMs = 0; // 한 사이클의 길이(board.json). 받기 전이나 받지 못하면 움직이지 않는다
let timer = null;
const pictures = {}; // 받은 그림의 글

loadList().then((list) => {
  cycleMs = list?.cycle_ms ?? 0;
});

// 그림 안의 움직임 한 번.
function moveOnce(picture) {
  if (!cycleMs || !picture.isConnected) return;
  const ms = moveMs(cycleMs);
  const part = (name) => picture.querySelector(`[data-part="${name}"]`);
  if (PAGES[now] === "cursor") {
    const spots = { cursor: part("cursor"), corner: (address) => ({ x: FIRST.x + address * CELL, y: FIRST.y }) };
    slideCursor({ cursor: 0 }, { cursor: 1 }, spots, ms);
  }
  if (PAGES[now] === "register") {
    const spots = { cell: () => part("cell"), register: part("register") };
    carryValue({ cells: [7], aim: 0, move: "read" }, spots, ms);
  }
}

async function pictureText(number) {
  if (!pictures[number]) {
    const answer = await fetch(`images/guide-${number}.svg`);
    pictures[number] = answer.ok ? await answer.text() : "";
  }
  return pictures[number];
}

// 그림을 받아 넣고 움직임을 건다. 그 사이에 쪽이 바뀌었으면 넣지 않는다.
async function showPicture(number) {
  clearInterval(timer);
  $("guide-picture").dataset.src = `images/guide-${number}.svg`;
  let text = "";
  try {
    text = await pictureText(number);
  } catch {
    text = "";
  }
  if (number !== now + 1) return;
  const made = new DOMParser().parseFromString(text, "image/svg+xml").documentElement;
  if (made.nodeName !== "svg") {
    $("guide-picture").replaceChildren();
    return;
  }
  const picture = document.importNode(made, true);
  $("guide-picture").replaceChildren(picture);
  timer = setInterval(() => moveOnce(picture), REST + cycleMs);
}

function showPage() {
  const name = PAGES[now];
  $("guide-count").textContent = lang.text("page.guide.page", { now: now + 1, all: PAGES.length });
  showPicture(now + 1);
  $("guide-title").textContent = lang.text(`page.guide.${name}.title`);
  $("guide-text").textContent = lang.text(`page.guide.${name}.text`);
  $("guide-before").disabled = now === 0;
  if (now === PAGES.length - 1) $("guide-next").textContent = lang.text("page.guide.start");
  else $("guide-next").textContent = lang.text("page.guide.next");
}

function finish() {
  write(SEEN, "1");
  $("guide").close();
}

$("guide-skip").addEventListener("click", finish);
$("guide-before").addEventListener("click", () => {
  now = Math.max(0, now - 1);
  showPage();
});
$("guide-next").addEventListener("click", () => {
  if (now === PAGES.length - 1) {
    finish();
    return;
  }
  now += 1;
  showPage();
});
// Esc로 닫아도 본 것으로 친다. 아니면 다음에 또 뜬다.
$("guide").addEventListener("close", () => {
  write(SEEN, "1");
  clearInterval(timer);
});

// 본 적이 없으면 안내를 띄우고 true를 돌려준다. 닫히면 closed를 부른다.
export function openGuide(closed) {
  if (read(SEEN) !== null) return false;
  now = 0;
  showPage();
  $("guide").addEventListener("close", closed, { once: true });
  $("guide").showModal();
  return true;
}
