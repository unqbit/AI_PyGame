// 로그인 판 설정 페이지의 계정, 내 기록, 약관, 탈퇴 부분이다. 기억한 키 부분은 settings.js가 맡는다.
//
// 로그인한 사람: 위에서부터 계정(닉네임 바꾸기, 로그아웃), 내 기록, 기억한 키, 약관, 탈퇴.
//   내 기록은 깬 메모리 수, 마지막으로 깬 날, 메모리마다 내 스텝과 모든 회원의 평균과 최소다.
//   아직 깨지 않은 메모리도 줄로 보인다. 이용이 정지되어도 여기 머물러 탈퇴할 수 있다.
// 로그인하지 않은 사람: 맨 위의 `Guest`와 `로그인하기`, 그 아래 기억한 키만 보인다.
//   서버에 닿지 않을 때도 이 모습이고, 그 까닭을 한 줄로 알린다.

import { errorText, goodNickname, leave, logout, me, myStats, rename } from "./account.js";
import { forgetMarks } from "./cleared.js";
import { GUEST_NAME } from "./guest.js";
import { startPing } from "./ping.js";
import { loadPlaces } from "./places.js";
import * as lang from "../lang.js";
import { $, longDay } from "../util.js";

let member = null; // 내 정보

function cell(text, className = "") {
  const item = document.createElement("td");
  item.textContent = text;
  if (className) item.className = className;
  return item;
}

function memoryRow(memory, places) {
  const row = document.createElement("tr");
  const name = document.createElement("th");
  name.scope = "row";
  name.textContent = `${places.get(memory.number) ?? memory.number} ${memory.title}`;
  const mine = memory.steps === null ? cell(lang.text("page.settings.not_yet"), "none") : cell(String(memory.steps));
  const average = memory.average === null ? cell("-", "none") : cell(String(memory.average));
  const fewest = memory.fewest === null ? cell("-", "none") : cell(String(memory.fewest));
  row.append(name, mine, average, fewest);
  return row;
}

async function drawRecords() {
  const [{ status, data }, places] = await Promise.all([myStats(), loadPlaces()]);
  if (status !== 200) {
    $("my-error").textContent = errorText(data);
    $("my-error").hidden = false;
    return;
  }
  $("my-cleared").textContent = `${data.cleared} / ${data.total}`;
  $("my-last").textContent = data.last_cleared ? longDay(data.last_cleared) : lang.text("page.settings.none_yet");
  $("my-memories").replaceChildren(...data.memories.map((memory) => memoryRow(memory, places)));
}

// 로그인하지 않은 사람의 모습. 서버에 닿지 않았으면 그 까닭도 보인다.
function showGuest(status, data) {
  $("guest-name").textContent = GUEST_NAME;
  if (status === 0) {
    $("guest-error").textContent = errorText(data);
    $("guest-error").hidden = false;
  }
  $("guest").hidden = false;
}

async function load() {
  const { status, data } = await me();
  if (status === 200 && (data.leaving || !data.terms_ok || (data.rename && !data.stopped))) {
    // 탈퇴 대기, 바뀐 약관, 닉네임 바꾸기 요구는 로그인 페이지가 먼저 묻는다.
    location.replace("login.html");
    return;
  }
  if (status !== 200) {
    showGuest(status, data);
    return;
  }
  member = data;
  $("nickname").textContent = member.nickname;
  $("member").hidden = false;
  $("member-end").hidden = false;
  drawRecords();
}

// 닉네임을 다시 바꿀 수 있는 때와 남은 시도를 알린다. 바꿀 수 없는 때면 바꾸기를 끈다.
function renameNote() {
  const { after, tries_left: left } = member.nickname_change;
  const at = new Date(after);
  if (at > new Date()) {
    const when = at.toLocaleString("ko-KR", { dateStyle: "long", timeStyle: "short" });
    return { text: lang.text("page.settings.rename_after", { when }), locked: true };
  }
  return { text: lang.text("page.settings.rename_left", { left }), locked: false };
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
