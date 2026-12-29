// 로그인 판 시작 화면의 시작점이다. 공개 판의 시작 화면에는 스크립트가 없다.
//
// 시작 화면이 곧 대시보드다. 윗줄의 작은 글과 그 아래 버튼 한 줄은 세 모습 가운데 하나다.
//   처음 온 사람: `메모리를 배우는 게임`, `로그인`과 `게스트로 시작`
//   로그인한 사람: `닉네임 · 이어서 풀어 봐요`, `보드로 가기`
//   게스트로 시작한 사람: `Guest · 기록이 이 브라우저에만 남아요`, `보드로 가기`
// 닉네임은 글자일 뿐이고 누를 수 없다. 로그인과 내 기록은 설정 창에만 있다.
// 로그인했는지 서버에 물은 뒤에 그린다. 서버에 닿지 않으면 로그인하지 않은 것으로 본다.
// 로그인한 사람과 게스트에게는 버튼 아래에 진행 카드(progress-card.js)와, 얻은 명령이 있으면
// 플래시 메모리로 가는 한 줄이 있다. 둘 다 이 브라우저의 기록(records.js)으로 그린다.
// 그 아래의 통계 카드 둘은 세 모습 모두 stats.js가 그린다. 통계를 못 불러와도 버튼은 그대로 쓴다.
// 게스트가 메모리에서 [서버에 기록하기]를 눌러 로그인하고 오면 그 메모리로 바로 돌려보낸다.

import { forgetGuest, GUEST_NAME, isGuest, markGuest } from "./guest.js";
import { findOwner, forgetMember, pending } from "./owner.js";
import { startPing } from "./ping.js";
import { drawProgress } from "./progress-card.js";
import { drawFlashLink } from "../flash-link.js";
import { loadList } from "../progress.js";
import { clearedIds, readRecords } from "../records.js";
import { drawStats } from "./stats.js";
import { setupSettings } from "../settings/dialog.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

const listReady = loadList();

// 진행 카드와 플래시 메모리 한 줄. 보드 목록을 못 받으면 보이지 않는다.
async function drawMine(owner) {
  const list = await listReady;
  if (!list) return;
  drawProgress(list, clearedIds(owner));
  drawFlashLink(list, readRecords(owner));
}

// 이름이 있는 모습: 윗줄의 작은 글과 `보드로 가기`.
function showPlayer(sub) {
  $("choose").hidden = true;
  $("top-sub").textContent = sub;
  $("to-board").hidden = false;
}

// 게스트 모습. 깬 메모리는 이 브라우저에 남긴 것이다.
function showGuest() {
  showPlayer(lang.text("page.start.guest_sub", { name: GUEST_NAME }));
  drawMine("guest");
}

$("start-guest").onclick = () => {
  markGuest();
  forgetMember();
  showGuest();
  $("to-board").focus();
};

async function drawWho() {
  const { owner, member, status, data } = await findOwner();
  if (status === 200) forgetGuest();
  if (member && pending()) {
    location.replace(`memory.html?memory=${pending()}`);
    return;
  }
  if (status === 200 && !data.leaving) {
    showPlayer(lang.text("page.start.member_sub", { name: data.nickname }));
    drawMine(owner);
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
