// 로그인 판 시작 화면의 시작점이다. 공개 판의 시작 화면에는 스크립트가 없다.
//
// 시작 화면이 곧 대시보드다. 제목 아래는 세 모습 가운데 하나다.
//   처음 온 사람: `로그인하고 시작`과 `로그인 없이 시작`
//   로그인한 사람: 내 닉네임, `보드로 가기`, `설정`
//   로그인 없이 시작한 사람: `Guest`, `보드로 가기`, `로그인하기`
// 로그인했는지 서버에 물은 뒤에 그린다. 서버에 닿지 않으면 로그인하지 않은 것으로 본다.
// 아래의 전체 통계는 세 모습 모두 stats.js가 그린다.

import { me } from "./account.js";
import { forgetGuest, GUEST_NAME, isGuest, markGuest } from "./guest.js";
import { startPing } from "./ping.js";
import { drawStats } from "./stats.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

// 닉네임과 `보드로 가기`가 있는 모습. link는 그 아래 작은 링크의 글과 주소다.
function showPlayer(name, link) {
  $("choose").hidden = true;
  $("player-name").textContent = name;
  $("side-link").textContent = link.text;
  $("side-link").href = link.href;
  $("player").hidden = false;
}

const showGuest = () => showPlayer(GUEST_NAME, { text: lang.text("page.common.log_in"), href: "login.html" });

$("start-guest").onclick = () => {
  markGuest();
  showGuest();
};

me().then(({ status, data }) => {
  if (status === 200) forgetGuest();
  if (status === 200 && !data.leaving) {
    showPlayer(data.nickname, { text: lang.text("page.common.settings"), href: "settings.html" });
  } else if (isGuest()) {
    showGuest();
  } else {
    $("choose").hidden = false;
  }
});

drawStats();
startPing();
