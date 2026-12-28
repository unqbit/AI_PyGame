// 보드 페이지의 시작점이다. 엔진은 없다.
//
// 빌드가 memories/에서 만든 메모리 목록(board.json: 번호, 이름, 열림)만 읽는다. 메모리 내용은
// 받지 않는다. 메모리 페이지와 같은 코드(screen/)로, 칸 하나가 메모리 하나인 보드를
// 그린다. 레지스터 줄에는 레지스터 없이 고른 메모리의 이름만 보인다. 칸은 00번부터 있고 값은 그 칸의 번호이며, 메모리가 없는 번호와 열리지 않은
// 메모리는 읽기 전용 칸처럼 회색이다. 칸, 줄, 재생 막대는 커서만 옮기고, ▶는 커서 아래
// 메모리가 열려 있으면 그 메모리 페이지로 간다. 챕터 바는 메모리 하나가 한 구간이다.
// 메모리를 고르면 ▶가 한 번 반짝인다.
// 로그인 판은 서버의 공지를 목록 위에 글로만 띄운다. 서버에 닿지 않으면 공지 없이 돈다.
// 로그인 판은 깬 메모리에 `클리어`를 붙인다. 로그인했으면 서버에 있는 내 기록만, 로그인하지
// 않았으면 이 브라우저에 남긴 것만 쓴다. 서버에 닿지 않으면 로그인했을 때 베껴 둔 표시를 쓰고,
// 로그인한 적이 없어 어느 쪽인지 모르면 붙이지 않는다.
// 로그인했으면 공지 아래에 내 알림을 띄운다: 영구 정지, 숨긴 기록, 서버에 닿지 않을 때 깬 것.
// 운영자가 닉네임을 바꾸라고 했으면 로그인 페이지로 보내 새 닉네임을 정하게 한다.
// 로그인 판은 로그인했으면 열린 동안 접속 신호를 보낸다(login/ping.js).

import { me, myRecords, notices } from "./login/account.js";
import { forgetMarks, guestCleared, keepServerMarks, offlineMarks } from "./login/cleared.js";
import { fillContact } from "./contact.js";
import { startPing } from "./login/ping.js";
import { drawScreen, setupScreen } from "./screen/draw.js";
import { blinkRun } from "./screen/player.js";
import { $, clamp, hex, longDay } from "./util.js";
import * as lang from "./lang.js";

const BOARD_ROW = 8; // 보드는 한 줄을 이만큼의 칸으로 꽉 채운다

let memories = []; // [{number, id, title, open}]
let cleared = new Set(); // 깬 메모리의 id
let chosen = 0; // 커서가 있는 메모리
let serverNotices = []; // 서버의 공지
let myNotices = []; // 내 알림

// 메모리 목록을 화면 상태 모양으로 만든다. 그래서 메모리 페이지와 같은 코드가 그린다.
function memoriesState() {
  const count = Math.ceil(memories.length / BOARD_ROW) * BOARD_ROW;
  const cells = [];
  const gray = [];
  for (let address = 0; address < count; address++) {
    cells.push(hex(address));
    if (!memories[address]?.open) gray.push(address);
  }
  const logic = memories.map((memory) => ({ number: memory.number, text: memory.title, note: noteOf(memory) }));
  // 챕터 바의 위치는 1부터 센다. 메모리 하나가 한 스텝짜리 구간이다.
  const chapters = memories.map((memory, index) => ({ name: lang.text("page.common.memory_number", { number: memory.number }), from: index + 1, to: index + 1 }));
  const now = memories[chosen];
  const note = noteOf(now);
  return {
    cells,
    readonly: gray,
    expected_addresses: [],
    cursor: chosen,
    register: null,
    carry: false,
    logic,
    line: chosen,
    position: chosen + 1,
    total: memories.length,
    first: 1,
    chapters,
    playing: false,
    verdict: null,
    notice: "",
    count: `${chosen + 1} / ${memories.length}`,
    status: `${now.number} ${now.title}${note ? ` · ${note}` : ""}`,
    canRun: now.open,
  };
}

// 목록 줄 끝에 붙는 글. 잠긴 메모리는 `잠김`, 깬 메모리는 `클리어`다.
function noteOf(memory) {
  if (!memory.open) return lang.text("page.board.locked");
  return cleared.has(memory.id) ? lang.text("page.board.cleared") : "";
}

// 메모리가 있는 칸은 누를 수 있다.
function markMemories() {
  const cells = $("memory").querySelectorAll("g[data-address]");
  memories.forEach((memory, index) => {
    cells[index].classList.add("choosable");
    cells[index].onclick = () => choose(index);
  });
}

function draw() {
  drawScreen(memoriesState());
  markMemories();
}

// 커서를 메모리로 옮긴다. 보드의 끝을 넘어가지 않는다. 시작할 수 있는 메모리면 ▶가 반짝인다.
function choose(index) {
  chosen = clamp(index, 0, memories.length - 1);
  draw();
  if (memories[chosen].open) blinkRun();
}

// 고른 메모리의 메모리 페이지로 간다.
function enter() {
  if (!memories[chosen].open) return;
  location.href = `memory.html?memory=${memories[chosen].number}`;
}

async function load() {
  try {
    memories = await (await fetch("board.json")).json();
  } catch (err) {
    console.warn("loading the memory list failed:", err?.message ?? "");
    $("notice").textContent = lang.text("page.board.list_error");
    return;
  }
  // 메모리 페이지에서 돌아오면 그 메모리에 커서를 둔다.
  const back = new URLSearchParams(location.search).get("memory");
  choose(Math.max(0, memories.findIndex((memory) => memory.number === back)));
}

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

// 숨긴 기록 하나의 알림.
function hiddenNotice(record) {
  const memory = memories.find((item) => item.id === record.memory);
  const name = memory
    ? lang.text("page.common.memory_number", { number: memory.number })
    : lang.text("page.board.gone_memory");
  const { reason, appeal, appeal_by: by, inquiry } = record.hidden;
  const after =
    appeal === "pending"
      ? lang.text("page.board.objection")
      : lang.text("page.board.delete_by", { day: longDay(by) });
  const title = lang.text("page.board.hidden_title", { name });
  return noticeItem("warning", title, lang.text("page.board.hidden_body", { reason, after }), inquiry);
}

// 서버에 닿지 않을 때 깬 것 가운데 서버에 없는 것.
function lostNotice(ids) {
  const names = memories.filter((memory) => ids.includes(memory.id)).map((memory) => memory.number);
  const body = lang.text("page.board.offline_body", { names: names.join(", ") });
  return noticeItem("notice", lang.text("page.board.offline_title"), body);
}

// 깬 메모리와 내 알림을 받아 다시 그린다. 비로그인 기록은 로그인해도 서버로 옮기지 않는다.
async function loadCleared() {
  const { status, data } = await myRecords();
  myNotices = [];
  if (status === 409 && data.error === "rename") {
    location.replace("login.html");
    return;
  }
  if (status === 200) {
    const ids = data.records.map((record) => record.memory);
    cleared = new Set(ids);
    await listed;
    const lost = keepServerMarks(ids);
    if (lost.length > 0) myNotices.push(lostNotice(lost));
    for (const record of data.records) if (record.hidden) myNotices.push(hiddenNotice(record));
  } else if (status === 401) {
    forgetMarks();
    cleared = new Set(guestCleared());
  } else {
    // 서버에 닿지 않거나 정지되었으면 베껴 둔 표시를 보인다
    cleared = new Set(offlineMarks() ?? []);
  }
  if (status === 200 || status === 403) {
    const mine = await me();
    if (mine.status === 200 && mine.data.ban) myNotices.unshift(banNotice(mine.data.ban));
  }
  await listed;
  if (memories.length > 0) draw();
  drawNotices();
}

setupScreen({
  runLabel: lang.text("page.common.enter"),
  run: enter,
  stop: () => {},
  seek: (position) => choose(position - 1),
  line: choose,
  cell: choose,
});
const listed = load();
if (LOGIN_EDITION) showNotices();
if (LOGIN_EDITION) loadCleared();
if (LOGIN_EDITION) startPing();
