// 명령 페이지로 가는 한 줄. 공개 판은 보드에, 로그인 판은 대시보드의 진행 카드 아래에 있다.
// 기본 명령은 처음부터 있으므로 얻은 명령이 없어도 늘 보인다. 글에는 얻은 명령의 수가 있다.

import { earnedCards } from "./records.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

// list는 board.json, records는 이 브라우저의 기록이다.
export function drawFlashLink(list, records) {
  const count = earnedCards(list, records).length;
  $("flash-link").textContent = lang.text("page.board.flash", { count });
  $("flash-link").hidden = false;
}
