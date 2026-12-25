// 설정 페이지의 계정, 약관, 탈퇴하기 부분이다. 키 부분은 settings.js가 맡는다.
//
// 로그인했는지는 서버에 묻는다. 서버에 닿지 않으면 로그인하지 않은 것처럼 보인다.

import { errorText, goodNickname, leave, logout, me, rename } from "./account.js";
import { forgetMarks } from "./marks.js";
import { $ } from "./util.js";

let member = null; // 내 정보. 로그인하지 않았으면 null

function draw() {
  const loggedIn = member !== null;
  $("nickname").textContent = member?.nickname ?? "";
  for (const row of document.querySelectorAll(".member")) row.hidden = !loggedIn;
  for (const row of document.querySelectorAll(".guest")) row.hidden = loggedIn;
  // 로그인한 사람에게는 자기가 언제 동의했는지 보여 준다.
  $("to-terms").href = loggedIn ? "terms.html?mine" : "terms.html";
  $("to-privacy").href = loggedIn ? "privacy.html?mine" : "privacy.html";
}

async function load() {
  const { status, data } = await me();
  if (status === 200 && (data.leaving || !data.terms_ok || (data.rename && !data.stopped))) {
    // 탈퇴 대기, 바뀐 약관, 닉네임 바꾸기 요구는 로그인 페이지가 먼저 묻는다.
    // 정지 중에는 여기 머문다. 정지 중에도 약관 보기와 탈퇴는 된다.
    location.replace("login.html");
    return;
  }
  member = status === 200 ? data : null;
  draw();
}

// 닉네임을 다시 바꿀 수 있는 때와 남은 시도를 알린다. 바꿀 수 없는 때면 바꾸기를 끈다.
function renameNote() {
  const { after, tries_left: left } = member.nickname_change;
  const at = new Date(after);
  if (at > new Date()) {
    const when = at.toLocaleString("ko-KR", { dateStyle: "long", timeStyle: "short" });
    return { text: `${when}부터 바꿀 수 있어요.`, locked: true };
  }
  return { text: `2~12자로 적어요. 24시간에 3번까지 해 볼 수 있고, ${left}번 남았어요.`, locked: false };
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
    $("rename").close();
    draw();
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
  member = null;
  draw();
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

draw();
load();
