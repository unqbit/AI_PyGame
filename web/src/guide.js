// 메모리에 처음 들어온 사람에게 그림 넷으로 화면을 알려 준다.
//
// 본 적이 있는지는 이 브라우저에만 남긴다. 남기지 못하는 브라우저에서는 들어올 때마다 보인다.

import * as lang from "./lang.js";
import { read, write } from "./storage.js";
import { $ } from "./util.js";

const SEEN = "aipygame-guide";
const PAGES = ["memory", "cursor", "register", "ai"];

let now = 0;

function showPage() {
  const name = PAGES[now];
  $("guide-count").textContent = lang.text("page.guide.page", { now: now + 1, all: PAGES.length });
  $("guide-picture").src = `images/guide-${now + 1}.svg`;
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
$("guide").addEventListener("close", () => write(SEEN, "1"));

// 본 적이 없으면 안내를 띄우고 true를 돌려준다. 닫히면 closed를 부른다.
export function openGuide(closed) {
  if (read(SEEN) !== null) return false;
  now = 0;
  showPage();
  $("guide").addEventListener("close", closed, { once: true });
  $("guide").showModal();
  return true;
}
