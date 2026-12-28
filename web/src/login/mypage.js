// 로그인 판 마이페이지의 시작점이다. 로그인한 사람만 본다.
//
// 내 기록: 깬 메모리 수, 마지막으로 깬 날, 메모리마다 내 스텝과 모든 회원의 평균과 최소.
// 아직 깨지 않은 메모리도 줄로 보인다.
// 계정: 닉네임 바꾸기, 로그아웃, 탈퇴하기. 이용이 정지되어도 여기 머물러 탈퇴할 수 있다.
// 로그인하지 않았으면 로그인 페이지로 보낸다. 서버에 닿지 않으면 한 줄로 알린다.

import { errorText, goodNickname, leave, logout, me, myStats, rename } from "./account.js";
import { forgetMarks } from "./cleared.js";
import { startPing } from "./ping.js";
import * as lang from "../lang.js";
import { $, longDay } from "../util.js";

let member = null; // 내 정보

function cell(text, className = "") {
  const item = document.createElement("td");
  item.textContent = text;
  if (className) item.className = className;
  return item;
}

function memoryRow(memory) {
  const row = document.createElement("tr");
  const name = document.createElement("th");
  name.scope = "row";
  name.textContent = `${memory.number} ${memory.title}`;
  const mine = memory.steps === null ? cell(lang.text("page.mypage.not_yet"), "none") : cell(String(memory.steps));
  const average = memory.average === null ? cell("-", "none") : cell(String(memory.average));
  const fewest = memory.fewest === null ? cell("-", "none") : cell(String(memory.fewest));
  row.append(name, mine, average, fewest);
  return row;
}

async function drawRecords() {
  const { status, data } = await myStats();
  if (status !== 200) {
    $("my-error").textContent = errorText(data);
    $("my-error").hidden = false;
    return;
  }
  $("my-cleared").textContent = `${data.cleared} / ${data.total}`;
  $("my-last").textContent = data.last_cleared ? longDay(data.last_cleared) : lang.text("page.mypage.none_yet");
  $("my-memories").replaceChildren(...data.memories.map(memoryRow));
}

async function load() {
  const { status, data } = await me();
  if (status === 401) {
    location.replace("login.html");
    return;
  }
  if (status === 200 && (data.leaving || !data.terms_ok || (data.rename && !data.stopped))) {
    // 탈퇴 대기, 바뀐 약관, 닉네임 바꾸기 요구는 로그인 페이지가 먼저 묻는다.
    location.replace("login.html");
    return;
  }
  if (status !== 200) {
    $("my-error").textContent = errorText(data);
    $("my-error").hidden = false;
    return;
  }
  member = data;
  $("nickname").textContent = member.nickname;
  $("account").hidden = false;
  drawRecords();
}

// 닉네임을 다시 바꿀 수 있는 때와 남은 시도를 알린다. 바꿀 수 없는 때면 바꾸기를 끈다.
function renameNote() {
  const { after, tries_left: left } = member.nickname_change;
  const at = new Date(after);
  if (at > new Date()) {
    const when = at.toLocaleString("ko-KR", { dateStyle: "long", timeStyle: "short" });
    return { text: lang.text("page.mypage.rename_after", { when }), locked: true };
  }
  return { text: lang.text("page.mypage.rename_left", { left }), locked: false };
}

function drawRename() {
  const { text, locked } = renameNote();
  $("rename-note").textContent = text;
  $("new-nickname").disabled = locked;
  $("rename-yes").disabled = locked || !goodNickname($("new-nickname").value);
}

$("change-nickname").onclick = () => {
  $("new-nickname").value = member.nickname;
  drawRename();
  $("rename").showModal();
};
$("new-nickname").oninput = drawRename;
$("rename-form").onsubmit = async (event) => {
  event.preventDefault();
  $("rename-yes").disabled = true;
  const { status, data } = await rename(goodNickname($("new-nickname").value));
  if (status === 200) {
    member = data;
    $("nickname").textContent = member.nickname;
    $("rename").close();
    return;
  }
  if (data.error === "login") {
    location.replace("login.html");
    return;
  }
  // 실패해도 시도는 하나 세므로 내 정보를 다시 받아 남은 시도를 맞춘다.
  const fresh = await me();
  if (fresh.status === 200) member = fresh.data;
  drawRename();
  $("rename-note").textContent = errorText(data);
};
$("rename-no").onclick = () => $("rename").close();

$("logout").onclick = async () => {
  await logout();
  forgetMarks();
  location.replace("index.html");
};

// 탈퇴하기는 안내를 확인했다고 체크해야 켜진다.
$("quit").onclick = () => {
  $("quit-sure").checked = false;
  $("quit-yes").disabled = true;
  $("quit-error").hidden = true;
  $("quit-ask").showModal();
};
$("quit-sure").onchange = () => {
  $("quit-yes").disabled = !$("quit-sure").checked;
};
$("quit-no").onclick = () => $("quit-ask").close();
$("quit-yes").onclick = async () => {
  $("quit-yes").disabled = true;
  const { status, data } = await leave();
  if (status === 200) {
    forgetMarks();
    location.replace("index.html");
    return;
  }
  $("quit-error").textContent = errorText(data);
  $("quit-error").hidden = false;
  $("quit-yes").disabled = false;
};

load();
startPing();
