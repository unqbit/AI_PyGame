// 로그인 판 시작 화면의 시작점이다. 공개 판의 시작 화면에는 스크립트가 없다.
//
// 로그인했는지 서버에 묻는다. 로그인했으면 오른쪽 위가 `마이페이지`가 되고, `시작`은 바로 보드로
// 간다. 로그인하지 않았거나 서버에 닿지 않으면 `시작`을 누를 때마다 안내 창을 띄워 로그인하기와
// 그냥 시작 가운데 고르게 한다. 시작 버튼 아래의 전체 통계는 stats.js가 그린다.

import { me } from "./account.js";
import { startPing } from "./ping.js";
import { drawStats } from "./stats.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

const goToBoard = () => {
  location.href = "board.html";
};

const loggedIn = me().then(({ status, data }) => status === 200 && !data.leaving);

loggedIn.then((yes) => {
  if (!yes) return;
  $("top-account").textContent = lang.text("page.common.mypage");
  $("top-account").href = "mypage.html";
});

$("start-game").onclick = async (event) => {
  event.preventDefault();
  if (await loggedIn) goToBoard();
  else $("guest-ask").showModal();
};
$("guest-login").onclick = () => {
  location.href = "login.html";
};
$("guest-go").onclick = goToBoard;

drawStats();
startPing();
