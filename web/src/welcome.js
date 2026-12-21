// 첫 로그인 페이지의 시작점이다. 닉네임을 정하고 모두 체크해야 가입하기가 켜진다.

import { account, goodNickname, signUp } from "./account.js";
import { $ } from "./util.js";

// 로그인 페이지에서 회사를 고른 사람만 온다.
if (!account().joining) location.replace("login.html");

const required = [...document.querySelectorAll(".required")];

function draw() {
  const checked = required.filter((box) => box.checked).length;
  $("agree-all").checked = checked === required.length;
  $("agree-all").indeterminate = checked > 0 && checked < required.length;
  $("join").disabled = checked < required.length || !goodNickname($("nickname").value);
}

$("agree-all").onchange = () => {
  for (const box of required) box.checked = $("agree-all").checked;
  draw();
};
for (const box of required) box.onchange = draw;
$("nickname").oninput = draw;
$("welcome").onsubmit = (event) => {
  event.preventDefault();
  signUp(goodNickname($("nickname").value));
  location.replace("board.html");
};
// 새로 고침하면 브라우저가 체크를 되살릴 수 있어 처음에도 맞춘다.
draw();
