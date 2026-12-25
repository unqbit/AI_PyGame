// 로그인 판 시작 화면의 시작점이다. 공개 판의 시작 화면에는 스크립트가 없다.
//
// `로그인`은 로그인 페이지로 가는 링크다. 로그인 페이지가 이미 로그인한 사람을 보드로 보낸다.
// `로그인 없이 시작`은 이 브라우저에서 처음 누를 때만 안내 창을 띄우고, 그 뒤로는 바로 보드로 간다.

import { markNoticeSeen, noticeSeen } from "./guest.js";
import { $ } from "./util.js";

const goToBoard = () => {
  location.href = "board.html";
};

$("as-guest").onclick = () => {
  if (noticeSeen()) {
    goToBoard();
    return;
  }
  markNoticeSeen();
  $("guest-ask").showModal();
};
$("guest-login").onclick = () => {
  location.href = "login.html";
};
$("guest-go").onclick = goToBoard;
