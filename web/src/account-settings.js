// 설정 페이지의 계정, 약관, 탈퇴하기 부분이다. 키 부분은 settings.js가 맡는다.

import { account, goodNickname, leave, logout, rename } from "./account.js";
import { $ } from "./util.js";

function draw() {
  const { loggedIn, nickname } = account();
  $("nickname").textContent = nickname ?? "";
  for (const row of document.querySelectorAll(".member")) row.hidden = !loggedIn;
  for (const row of document.querySelectorAll(".guest")) row.hidden = loggedIn;
  // 로그인한 사람에게는 자기가 동의한 내용을 보여 준다.
  $("to-terms").href = loggedIn ? "terms.html?mine" : "terms.html";
  $("to-privacy").href = loggedIn ? "privacy.html?mine" : "privacy.html";
}

$("change-nickname").onclick = () => {
  $("new-nickname").value = account().nickname;
  $("rename-yes").disabled = false;
  $("rename").showModal();
};
$("new-nickname").oninput = () => {
  $("rename-yes").disabled = !goodNickname($("new-nickname").value);
};
$("rename-form").onsubmit = (event) => {
  event.preventDefault();
  rename(goodNickname($("new-nickname").value));
  $("rename").close();
  draw();
};
$("rename-no").onclick = () => $("rename").close();

$("logout").onclick = () => {
  logout();
  draw();
};

// 탈퇴하기는 안내를 확인했다고 체크해야 켜진다.
$("quit").onclick = () => {
  $("quit-sure").checked = false;
  $("quit-yes").disabled = true;
  $("quit-ask").showModal();
};
$("quit-sure").onchange = () => {
  $("quit-yes").disabled = !$("quit-sure").checked;
};
$("quit-no").onclick = () => $("quit-ask").close();
$("quit-yes").onclick = () => {
  leave();
  location.replace("index.html");
};

draw();
