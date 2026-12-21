// 로그인 페이지의 시작점이다. 회사를 고르면 다음 화면으로 보낸다.
//
// 주소가 login.html?try=changed이면 약관이 바뀐 때의 흐름을 보여 준다.

import { account, agree, login, logout } from "./account.js";
import { $ } from "./util.js";

const termsChanged = new URLSearchParams(location.search).get("try") === "changed";

// 뒤로 가기로 로그인 페이지에 다시 오지 않게 지금 페이지를 바꿔 넣는다.
const goToBoard = () => location.replace("board.html");

if (account().loggedIn && !termsChanged) goToBoard();

for (const button of document.querySelectorAll("#providers button")) {
  button.onclick = () => {
    const next = login(termsChanged);
    if (next === "first") location.href = "welcome.html";
    else if (next === "changed") $("changed").showModal();
    else goToBoard();
  };
}

// 바뀐 약관: 동의하거나 로그아웃해야 닫힌다.
$("changed").oncancel = (event) => event.preventDefault();
$("changed-no").onclick = () => {
  logout();
  $("changed").close();
};
$("changed-yes").onclick = () => {
  agree();
  $("changed").close();
  $("agreed").showModal();
};
$("agreed-close").onclick = () => $("agreed").close();
$("agreed").onclose = goToBoard;
