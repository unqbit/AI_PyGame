// 로그인 판 설정 창의 계정 탭.
//
// 로그인한 사람: 닉네임(누르면 바꾸기), 로그아웃, 맨 아래 탈퇴하기. 이용이 정지되어도 탈퇴할 수 있다.
// 로그인하지 않은 사람: `Guest`와 `로그인하기`. 서버에 닿지 않을 때도 이 모습이고, 그 까닭을
//   한 줄로 알린다.
// 창을 열 때마다 loadAccount가 서버에 묻고, 로그인했는지에 따라 보일 탭을 돌려준다.

import { errorText, goodNickname, leave, logout, me, rename } from "./account.js";
import { forgetMember } from "./owner.js";
import { GUEST_NAME } from "./guest.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

let member = null; // 내 정보. 로그인하지 않았으면 null

// 로그인하지 않은 사람의 모습. 서버에 닿지 않았으면 그 까닭도 보인다.
function showGuest(status, data) {
  member = null;
  $("guest-name").textContent = GUEST_NAME;
  $("guest-error").hidden = status !== 0;
  if (status === 0) $("guest-error").textContent = errorText(data);
  $("member").hidden = true;
  $("guest").hidden = false;
}

// 계정 탭을 그리고 보일 탭의 이름들을 돌려준다.
export async function loadAccount() {
  const { status, data } = await me();
  if (status === 200 && (data.leaving || !data.terms_ok || (data.rename && !data.stopped))) {
    // 탈퇴 대기, 바뀐 약관, 닉네임 바꾸기 요구는 로그인 페이지가 먼저 묻는다.
    location.replace("login.html");
    return ["account"];
  }
  if (status !== 200) {
    showGuest(status, data);
    return ["account", "keys"];
  }
  member = data;
  $("nickname").textContent = member.nickname;
  $("guest").hidden = true;
  $("member").hidden = false;
  return ["account", "records", "keys", "terms"];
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

async function sendRename(event) {
  event.preventDefault();
  $("rename-yes").disabled = true;
  const { status, data } = await rename(goodNickname($("new-nickname").value));
  if (status === 200) {
    member = data;
    $("nickname").textContent = member.nickname;
    $("rename").close();
    window.dispatchEvent(new Event("nickname-changed"));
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
}

async function quit() {
  $("quit-yes").disabled = true;
  const { status, data } = await leave();
  if (status === 200) {
    forgetMember();
    location.replace("index.html");
    return;
  }
  $("quit-error").textContent = errorText(data);
  $("quit-error").hidden = false;
  $("quit-yes").disabled = false;
}

// 탭의 버튼을 단다. 한 번만 부른다.
export function setupAccount() {
  $("change-nickname").onclick = () => {
    $("new-nickname").value = member.nickname;
    drawRename();
    $("rename").showModal();
  };
  $("new-nickname").oninput = drawRename;
  $("rename-form").onsubmit = sendRename;
  $("rename-no").onclick = () => $("rename").close();
  $("logout").onclick = async () => {
    await logout();
    forgetMember();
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
  $("quit-yes").onclick = quit;
}
