// 보드 페이지의 시작점이다. 엔진은 없다.
//
// 빌드가 memories/에서 만든 메모리 목록(board.json: 번호, 이름, 열림)만 읽는다. 메모리 내용은
// 받지 않는다. 메모리 페이지와 같은 코드(screen.js)로, 칸 하나가 메모리 하나인 보드를
// 그린다. 레지스터 줄에는 레지스터 없이 고른 메모리의 이름만 보인다. 칸은 00번부터 있고 값은 그 칸의 번호이며, 메모리가 없는 번호와 열리지 않은
// 메모리는 읽기 전용 칸처럼 회색이다. 칸, 줄, 재생 막대는 커서만 옮기고, ▶는 커서 아래
// 메모리가 열려 있으면 그 메모리 페이지로 간다. 챕터 바는 메모리 하나가 한 구간이다.
// 메모리를 고르면 ▶가 한 번 반짝인다.
// 로그인 판은 서버의 공지를 목록 위에 글로만 띄운다. 서버에 닿지 않으면 공지 없이 돈다.
// 로그인 판은 깬 메모리에 `클리어`를 붙인다. 로그인했으면 서버에 있는 내 기록만, 로그인하지
// 않았으면 이 브라우저에 남긴 것만 쓴다. 서버에 닿지 않으면 로그인했을 때 베껴 둔 표시를 쓰고,
// 로그인한 적이 없어 어느 쪽인지 모르면 붙이지 않는다.
// 로그인했으면 공지 아래에 내 알림을 띄운다: 이용제한, 숨긴 기록, 서버에 닿지 않을 때 깬 것.
// 운영자가 닉네임을 바꾸라고 했으면 로그인 페이지로 보내 새 닉네임을 정하게 한다.
// 로그인 판은 누른 동작을 세어 서버에 보낸다(ping.js). 로그인하지 않았으면 세지 않는다.

import { me, myRecords, notices } from "./account.js";
import { clearedIds } from "./guest.js";
import { forgetMarks, keepServerMarks, offlineMarks } from "./marks.js";
import { startPing } from "./ping.js";
import { blinkRun, drawScreen, setupScreen } from "./screen.js";
import { $, clamp, hex, longDay, longWhen } from "./util.js";

const ASK_URL = "https://github.com/unqbit/AI_PyGame/issues";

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
  const chapters = memories.map((memory, index) => ({ name: `메모리 ${memory.number}`, from: index + 1, to: index + 1 }));
  const now = memories[chosen];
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
    error: false,
    playing: false,
    verdict: null,
    notice: "",
    count: `${chosen + 1} / ${memories.length}`,
    status: `${now.number} ${now.title}${noteOf(now) ? ` · ${noteOf(now)}` : ""}`,
    canRun: now.open,
  };
}

// 목록 줄 끝에 붙는 글. 잠긴 메모리는 `잠김`, 깬 메모리는 `클리어`다.
function noteOf(memory) {
  if (!memory.open) return "잠김";
  return cleared.has(memory.id) ? "클리어" : "";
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
    $("notice").textContent = "메모리 목록을 불러오지 못했어요. 새로 고쳐 주세요.";
    return;
  }
  // 메모리 페이지에서 돌아오면 그 메모리에 커서를 둔다.
  const back = new URLSearchParams(location.search).get("memory");
  choose(Math.max(0, memories.findIndex((memory) => memory.number === back)));
}

// 알림 하나. 제목과 본문을 글로만 넣는다. ask면 이의를 보낼 곳을 잇는다.
function noticeItem(kind, title, body, ask = false) {
  const item = document.createElement("section");
  item.className = `notice ${kind}`;
  const head = document.createElement("b");
  head.textContent = title;
  const text = document.createElement("p");
  text.textContent = body;
  item.append(head, text);
  if (ask) {
    const link = document.createElement("a");
    link.href = ASK_URL;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = "이의는 GitHub 이슈로 보내 주세요";
    item.append(link);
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

// 이의를 어떻게 다루는 중인지 한 줄.
function appealText(appeal, by) {
  if (appeal === "pending") return "이의를 살피고 있어요.";
  if (appeal === "rejected") return "이의를 받아들이지 않았어요.";
  return `이의는 ${longDay(by)}까지 받아요.`;
}

// 이용제한 하나의 알림.
function restrictionNotice(item) {
  const appeal = appealText(item.appeal, item.appeal_by);
  if (item.kind === "warning") {
    return noticeItem("warning", "경고를 받았어요", `${item.reason} · ${appeal}`, !item.appeal);
  }
  const allowed = "정지 중에도 까닭 보기, 약관 보기, 탈퇴는 할 수 있어요.";
  if (item.kind === "ban") {
    return noticeItem("stop", "이용이 영구 정지되었어요", `${item.reason} · ${appeal} ${allowed}`, !item.appeal);
  }
  if (new Date(item.until) <= new Date()) {
    return noticeItem("warning", "이용 정지가 끝났어요", `${item.reason} · ${appeal}`, !item.appeal);
  }
  const period = `${longWhen(item.until)}까지 기록을 낼 수 없어요.`;
  return noticeItem("stop", "이용이 정지되었어요", `${item.reason} · ${period} ${appeal} ${allowed}`, !item.appeal);
}

// 숨긴 기록 하나의 알림.
function hiddenNotice(record) {
  const memory = memories.find((item) => item.id === record.memory);
  const name = memory ? `메모리 ${memory.number}` : "더는 없는 메모리";
  const { reason, appeal, appeal_by: by } = record.hidden;
  const after =
    appeal === "pending"
      ? "이의를 살피고 있어요. 그동안 지우지 않아요."
      : `${longDay(by)}까지 이의가 없으면 기록과 로직이 지워져요.`;
  return noticeItem("warning", `${name}의 기록을 숨겼어요`, `${reason} · 통계에서 빠졌어요. ${after}`, !appeal);
}

// 서버에 닿지 않을 때 깬 것 가운데 서버에 없는 것.
function lostNotice(ids) {
  const names = memories.filter((memory) => ids.includes(memory.id)).map((memory) => memory.number);
  const body = `서버에 닿지 않을 때 깬 것은 기록되지 않았어요: 메모리 ${names.join(", ")}. 다시 깨야 기록에 남아요.`;
  return noticeItem("notice", "다시 깨 주세요", body);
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
    cleared = new Set(clearedIds());
  } else {
    // 서버에 닿지 않거나 정지되었으면 베껴 둔 표시를 보인다
    cleared = new Set(offlineMarks() ?? []);
  }
  if (status === 200 || status === 403) {
    const mine = await me();
    if (mine.status === 200) myNotices.unshift(...mine.data.restrictions.map(restrictionNotice));
  }
  await listed;
  if (memories.length > 0) draw();
  drawNotices();
}

setupScreen({
  runLabel: "들어가기",
  run: enter,
  stop: () => {},
  seek: (position) => choose(position - 1),
  line: choose,
  cell: choose,
});
const listed = load();
if (LOGIN_EDITION) showNotices();
if (LOGIN_EDITION) loadCleared();
if (LOGIN_EDITION) startPing("board");
