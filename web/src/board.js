// 보드 페이지의 시작점이다. 엔진은 없다. 메모리를 고르기만 한다.
//
// 빌드가 만든 보드 목록(board.json: 판 한 장의 자리 수, 보드, 메모리)만 읽는다. 메모리 내용은
// 받지 않는다. 보드 하나는 주제 하나이고, 판 한 장에 자리가 16개(가로 4, 세로 4) 있다. 메모리가
// 더 많은 보드는 같은 이름의 판이 더 붙고 번호가 이어진다("1-17"). 메모리가 있는 자리에는 칩이,
// 없는 자리에는 글 없는 점선 네모만 있다. 칩에는 화면에 보이는 번호("1-1")와 이름이
// 있고, 누르면 그 메모리 페이지로 간다. 메모리는 차례대로 열린다(progress.js). 아직 열리지
// 않은 메모리의 칩은 흐리고 누를 수 없다. 메모리 페이지에서 돌아오면(?memory=00) 그 칩이 있는
// 판을, 처음 들어오면 다음에 풀 메모리가 있는 판을 보인다.
// 판이 다 들어가지 않으면 옆으로 밀기, 휠, 아래 숫자 버튼 누르기로 넘긴다.
// 윗줄 왼쪽의 화살표는 시작 화면으로 가고, 오른쪽의 `설정`은 설정 창을 연다(settings/dialog.js).
// 로그인 판은 보드 위에 서버의 공지를 글로만 띄운다. 서버에 닿지 않으면 공지 없이 돈다.
// 깬 메모리의 칩 표시를 초록으로 채운다. 깬 것은 이 브라우저에 사람마다 남긴 기록이다(records.js).
// 로그인 판은 기록의 주인을 서버에 묻고(login/owner.js), 로그인했으면 서버의 내 기록을 그 기록에
// 합친 뒤 다시 단다. 서버에 닿지 않아도 이 브라우저의 기록으로 그대로 돈다.
// 공개 판은 얻은 명령이 있으면 보드 아래에 플래시 메모리로 가는 한 줄을 보인다.
// 로그인했으면 공지 아래에 내 알림을 띄운다: 영구 정지, 숨긴 기록.
// 운영자가 닉네임을 바꾸라고 했으면 로그인 페이지로 보내 새 닉네임을 정하게 한다.
// 로그인 판은 로그인했으면 열린 동안 접속 신호를 보낸다(login/ping.js).

import { notices } from "./login/account.js";
import { findOwner, lastOwner } from "./login/owner.js";
import { fillContact } from "./contact.js";
import { drawFlashLink } from "./flash-link.js";
import { nextMemory, openNumbers } from "./progress.js";
import { clearedIds, readRecords } from "./records.js";
import { startPing } from "./login/ping.js";
import { setupSettings } from "./settings/dialog.js";
import { $, longDay } from "./util.js";
import * as lang from "./lang.js";

let places = 16; // 판 한 장의 자리 수. board.json의 값을 쓴다
let boards = []; // [{title, memories: ["00", ...]}]
let plates = []; // 화면에 놓는 판: [{board: 보드 번호, title, start: 첫 자리 번호, memories}]
let list = null; // 받아 온 board.json
let memories = []; // [{number, id, title, open, place}]
// 깬 메모리의 id. 로그인 판은 서버에 묻기 전에 적어 둔 주인의 기록으로 먼저 그린다.
let cleared = clearedIds(LOGIN_EDITION ? lastOwner() : "guest");
// 메모리 페이지에서 돌아왔으면 그 메모리 번호("03"), 아니면 null
const back = new URLSearchParams(location.search).get("memory");
let firstShown = 0; // 처음 보인 판의 순번
let serverNotices = []; // 서버의 공지
let myNotices = []; // 내 알림

// 화면 읽기만 듣는 글. kind는 다시 달 때 찾을 이름이다.
function readerText(text, kind = "") {
  const span = document.createElement("span");
  span.className = kind ? `reader ${kind}` : "reader";
  span.textContent = text;
  return span;
}

// 칩 하나. 열렸는지는 markChips가 단다.
function drawChip(memory) {
  const chip = document.createElement("a");
  chip.className = "chip";
  chip.dataset.memory = memory.number;
  const art = document.createElement("span");
  art.className = "art";
  const mark = document.createElement("span");
  mark.className = "mark";
  art.append(mark, memory.place);
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = memory.title;
  chip.append(art, name);
  return chip;
}

// 자리 하나. 메모리가 없으면 글 없는 점선 네모만 있고 화면 읽기는 건너뛴다.
function drawPlace(memory) {
  const place = document.createElement("li");
  place.className = "place";
  if (memory) {
    place.append(drawChip(memory));
  } else {
    place.setAttribute("aria-hidden", "true");
    const empty = document.createElement("span");
    empty.className = "empty";
    place.append(empty);
  }
  return place;
}

// 판의 모서리 동그라미 하나.
function cornerDot() {
  const dot = document.createElement("span");
  dot.className = "corner";
  dot.setAttribute("aria-hidden", "true");
  return dot;
}

// 보드마다 메모리를 places개씩 잘라 판을 만든다. 둘째 판의 첫 자리는 places + 1이다.
function cutPlates() {
  const found = [];
  boards.forEach((board, index) => {
    for (let start = 0; start < board.memories.length; start += places) {
      const memories = board.memories.slice(start, start + places);
      found.push({ board: index + 1, title: board.title, start: start + 1, memories });
    }
  });
  return found;
}

// 판 한 장: 보드 이름과 판. 판의 네 모서리에 작은 동그라미가 있다.
function drawPlate(one, index) {
  const card = document.createElement("section");
  card.className = "board-card";
  const title = document.createElement("h2");
  title.id = `board-title-${index + 1}`;
  title.textContent = lang.text("page.board.title", { number: one.board, name: one.title });
  card.setAttribute("aria-labelledby", title.id);
  const plate = document.createElement("ol");
  plate.className = "plate";
  plate.append(cornerDot(), cornerDot(), cornerDot(), cornerDot());
  for (let place = 0; place < places; place++) {
    const number = one.memories[place];
    const memory = memories.find((item) => item.number === number);
    plate.append(drawPlace(memory));
  }
  card.append(title, plate);
  return card;
}

// ---- 넘기기 ----
// 보드가 다 들어가면 숫자 버튼이 없고 휠도 그대로 둔다.

const cards = () => [...$("boards").querySelectorAll(".board-card")];
const overflowing = () => $("boards").scrollWidth > $("boards").clientWidth + 1;

// 가운데에 가장 가까운 보드의 순번.
function shownBoard() {
  const box = $("boards").getBoundingClientRect();
  const middle = box.left + box.width / 2;
  const gaps = cards().map((card) => {
    const one = card.getBoundingClientRect();
    return Math.abs(one.left + one.width / 2 - middle);
  });
  return gaps.indexOf(Math.min(...gaps));
}

// 보드 하나를 가운데로 넘긴다.
function showBoard(index, smooth = true) {
  const card = cards()[index];
  if (!card) return;
  const box = $("boards");
  const left = card.offsetLeft - (box.clientWidth - card.offsetWidth) / 2;
  box.scrollTo({ left, behavior: smooth ? "smooth" : "instant" });
}

// 아래의 숫자 버튼. 보고 있는 판의 버튼에 테두리가 있고, 밀어서 넘기면 테두리도 따라 옮겨 간다.
function markDots() {
  $("dots").hidden = !overflowing();
  const now = shownBoard();
  $("dots").querySelectorAll("button").forEach((button, index) => {
    button.setAttribute("aria-current", String(index === now));
  });
}

// 판마다 숫자 버튼 하나. 화면 읽기에는 보드 이름("보드 2. 계산")으로 들린다.
function drawDots() {
  const buttons = plates.map((plate, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = String(index + 1);
    button.setAttribute("aria-label", lang.text("page.board.title", { number: plate.board, name: plate.title }));
    button.onclick = () => showBoard(index);
    return button;
  });
  $("dots").replaceChildren(...buttons);
  markDots();
}

// 처음 보일 판. 메모리 페이지에서 돌아오면 그 메모리의 판, 아니면 다음에 풀 메모리의 판이다.
// 모두 깼으면 마지막 판이다.
function firstPlate(back) {
  const backIndex = plates.findIndex((plate) => plate.memories.includes(back));
  if (backIndex >= 0) return backIndex;
  const next = nextMemory(list, cleared);
  if (!next) return plates.length - 1;
  return Math.max(0, plates.findIndex((plate) => plate.memories.includes(next.number)));
}

// 위아래 휠은 옆 보드로 넘긴다. 한 번 넘기는 동안 이어 오는 휠은 그 넘기기에 묶는다.
let wheelUntil = 0;
function onWheel(event) {
  if (!overflowing() || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return;
  event.preventDefault();
  if (event.timeStamp < wheelUntil) return;
  wheelUntil = event.timeStamp + 400;
  const next = shownBoard() + Math.sign(event.deltaY);
  showBoard(Math.min(plates.length - 1, Math.max(0, next)));
}

async function load() {
  try {
    list = await (await fetch("board.json")).json();
    places = list.places;
    boards = list.boards;
    memories = list.memories;
  } catch (err) {
    console.warn("loading the board list failed:", err?.message ?? "");
    $("notice").textContent = lang.text("page.board.list_error");
    return;
  }
  plates = cutPlates();
  $("boards").replaceChildren(...plates.map(drawPlate));
  markChips();
  if (!LOGIN_EDITION) drawFlashLink(list, readRecords("guest"));
  // 메모리 페이지에서 돌아오면 그 칩이 있는 판을 보이고 칩에 초점을 둔다.
  firstShown = firstPlate(back);
  showBoard(firstShown, false);
  $("boards").querySelector(`[data-memory="${back}"]`)?.focus({ preventScroll: true });
  drawDots();
}

// ---- 알림 ----

// 알림 하나. 제목과 본문을 글로만 넣는다. inquiry가 있으면 문의 번호와 문의할 곳을 붙인다.
function noticeItem(kind, title, body, inquiry = null) {
  const item = document.createElement("section");
  item.className = `notice ${kind}`;
  const head = document.createElement("b");
  head.textContent = title;
  const text = document.createElement("p");
  text.textContent = body;
  item.append(head, text);
  if (inquiry !== null) {
    const number = document.createElement("p");
    number.textContent = lang.text("page.board.inquiry", { inquiry });
    const link = document.createElement("a");
    fillContact(link);
    number.append(link);
    item.append(number);
  }
  return item;
}

function drawNotices() {
  const items = [...serverNotices, ...myNotices];
  $("notices").replaceChildren(...items);
  $("notices").hidden = items.length === 0;
}

// 공지와 점검 안내.
async function showNotices() {
  const found = await notices();
  serverNotices = found.map((notice) => noticeItem(notice.kind, notice.title, notice.body));
  drawNotices();
}

// 영구 정지의 알림.
function banNotice(ban) {
  const body = lang.text("page.board.ban_body", { reason: ban.reason });
  return noticeItem("stop", lang.text("page.board.ban_title"), body, ban.inquiry);
}

// 메모리 하나를 알림에 적는 이름("메모리 1-1").
const memoryName = (memory) => lang.text("page.common.memory_number", { place: memory.place });

// 숨긴 기록 하나의 알림.
function hiddenNotice(record) {
  const memory = memories.find((item) => item.id === record.memory);
  const name = memory ? memoryName(memory) : lang.text("page.board.gone_memory");
  const { reason, appeal, appeal_by: by, inquiry } = record.hidden;
  const after =
    appeal === "pending"
      ? lang.text("page.board.objection")
      : lang.text("page.board.delete_by", { day: longDay(by) });
  const title = lang.text("page.board.hidden_title", { name });
  return noticeItem("warning", title, lang.text("page.board.hidden_body", { reason, after }), inquiry);
}

// 칩의 깬 표시와 열림만 다시 단다. 다시 그리지 않아야 고른 칩의 초점과 넘긴 자리가 남는다.
// 열리지 않은 칩은 주소(href)가 없어 누를 수도, Tab으로 갈 수도 없고, 화면 읽기에 잠겼다고 들린다.
function markChips() {
  const open = openNumbers(list, cleared);
  for (const chip of $("boards").querySelectorAll(".chip")) {
    const memory = memories.find((item) => item.number === chip.dataset.memory);
    const done = cleared.has(memory.id);
    chip.classList.toggle("cleared", done);
    chip.querySelector(".reader.done")?.remove();
    if (done) chip.append(readerText(lang.text("page.board.cleared"), "done"));
    const locked = !open.has(memory.number);
    chip.classList.toggle("locked", locked);
    chip.querySelector(".reader.lock")?.remove();
    if (locked) {
      chip.removeAttribute("href");
      chip.append(readerText(lang.text("page.board.locked"), "lock"));
    } else {
      chip.href = `memory.html?memory=${memory.number}`;
    }
  }
}

// 기록의 주인과 내 알림을 받아 다시 단다. 게스트의 기록은 로그인해도 서버로 옮기지 않는다.
async function loadCleared() {
  const { owner, server, status, data } = await findOwner();
  myNotices = [];
  if (status === 200 && data.rename && !data.stopped) {
    location.replace("login.html");
    return;
  }
  cleared = clearedIds(owner);
  // 숨긴 기록의 알림은 메모리 이름을 보드 목록에서 찾으므로 목록이 온 뒤에 만든다.
  await listed;
  for (const record of server?.rows ?? []) if (record.hidden) myNotices.push(hiddenNotice(record));
  if (status === 200 && data.ban) myNotices.unshift(banNotice(data.ban));
  if (list) {
    markChips();
    // 서버의 기록을 더해 다음에 풀 메모리가 바뀌었으면, 아직 넘기지 않은 판을 그쪽으로 옮긴다.
    if (shownBoard() === firstShown) {
      firstShown = firstPlate(back);
      showBoard(firstShown, false);
    }
  }
  drawNotices();
}

// 메모리 페이지에서 돌아올 때는 돌아오는 쪽으로 밀린다(css/slide.css의 back).
// 페이지 사이의 움직임을 모르는 브라우저에는 viewTransition이 없다.
window.addEventListener("pagereveal", (event) => {
  const from = window.navigation?.activation?.from?.url ?? "";
  if (event.viewTransition && from.includes("/memory.html")) event.viewTransition.types.add("back");
});

$("boards").addEventListener("wheel", onWheel, { passive: false });
$("boards").addEventListener("scroll", markDots, { passive: true });
window.addEventListener("resize", markDots);
setupSettings();
const listed = load();
if (LOGIN_EDITION) showNotices();
if (LOGIN_EDITION) loadCleared();
if (LOGIN_EDITION) startPing();
