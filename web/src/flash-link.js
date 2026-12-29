// 플래시 메모리 페이지로 가는 한 줄. 공개 판은 보드에, 로그인 판은 대시보드의 진행 카드 아래에 있다.
// 얻은 명령이 없으면 숨긴다.

import { earnedCards } from "./records.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

// list는 board.json, records는 이 브라우저의 기록이다.
export function drawFlashLink(list, records) {
  const count = earnedCards(list, records).length;
  $("flash-link").textContent = lang.text("page.board.flash", { count });
  $("flash-link").hidden = count === 0;
}
