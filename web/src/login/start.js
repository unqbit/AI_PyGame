// 로그인 판 시작 화면의 시작점이다. 공개 판의 시작 화면에는 스크립트가 없다.
//
// 시작 화면이 곧 대시보드다. 윗줄의 작은 글과 그 아래 버튼 한 줄은 세 모습 가운데 하나다.
//   처음 온 사람: `메모리를 배우는 게임`, `로그인하고 시작`과 `그냥 시작`
//   로그인한 사람: `닉네임 · 이어서 풀어 봐요`, `보드로 가기`
//   로그인 없이 시작한 사람: `Guest · 기록이 이 브라우저에만 남아요`, `보드로 가기`
// 닉네임은 글자일 뿐이고 누를 수 없다. 로그인과 내 기록은 설정 창에만 있다.
// 로그인했는지 서버에 물은 뒤에 그린다. 서버에 닿지 않으면 로그인하지 않은 것으로 본다.
// 버튼 아래의 통계 카드 둘은 세 모습 모두 stats.js가 그린다. 통계를 못 불러와도 버튼은 그대로 쓴다.

import { me } from "./account.js";
import { forgetGuest, GUEST_NAME, isGuest, markGuest } from "./guest.js";
import { startPing } from "./ping.js";
import { drawStats } from "./stats.js";
import { setupSettings } from "../settings/dialog.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

// 이름이 있는 모습: 윗줄의 작은 글과 `보드로 가기`.
function showPlayer(sub) {
  $("choose").hidden = true;
  $("top-sub").textContent = sub;
  $("to-board").hidden = false;
}

const showGuest = () => showPlayer(lang.text("page.start.guest_sub", { name: GUEST_NAME }));

$("start-guest").onclick = () => {
  markGuest();
  showGuest();
  $("to-board").focus();
};

async function drawWho() {
  const { status, data } = await me();
  if (status === 200) forgetGuest();
  if (status === 200 && !data.leaving) {
    showPlayer(lang.text("page.start.member_sub", { name: data.nickname }));
  } else if (isGuest()) {
    showGuest();
  } else {
    $("choose").hidden = false;
  }
}

// 설정 창에서 닉네임을 바꾸면 윗줄의 글도 바꾼다.
window.addEventListener("nickname-changed", drawWho);
setupSettings();
drawWho();
drawStats();
startPing();
