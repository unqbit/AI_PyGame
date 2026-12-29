// 플래시 메모리 페이지의 시작점이다. 엔진은 없다.
//
// 보드 목록(board.json)과 이 브라우저의 기록(records.js)만 읽는다. 얻은 명령마다 카드 한 장을
// 그린다: 명령의 이름, 그 명령을 준 메모리의 번호("1-1"), 그 메모리의 내 기록 스텝("5스텝").
// 얻지 못한 명령은 그리지 않는다. 카드를 누르면 그 메모리로 간다.
// 로그인 판은 기록의 주인을 서버에 묻고(login/owner.js), 로그인했으면 열린 동안 접속 신호를 보낸다.

import { findOwner } from "./login/owner.js";
import { startPing } from "./login/ping.js";
import { loadList } from "./progress.js";
import { earnedCards, readRecords } from "./records.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

function drawCard(card) {
  const item = document.createElement("li");
  const link = document.createElement("a");
  link.className = "flash-card";
  link.href = `memory.html?memory=${card.memory.number}`;
  const name = document.createElement("b");
  name.textContent = card.name;
  const place = document.createElement("span");
  place.className = "place";
  place.textContent = card.memory.place;
  const steps = document.createElement("span");
  steps.className = "steps";
  steps.textContent = lang.text("page.flash.steps", { steps: card.steps });
  link.append(name, place, steps);
  item.append(link);
  return item;
}

async function draw() {
  const who = LOGIN_EDITION ? findOwner() : Promise.resolve({ owner: "guest" });
  const [list, found] = await Promise.all([loadList(), who]);
  if (!list) {
    $("notice").textContent = lang.text("page.board.list_error");
    return;
  }
  const cards = earnedCards(list, readRecords(found.owner));
  $("flash-cards").replaceChildren(...cards.map(drawCard));
}

draw();
if (LOGIN_EDITION) startPing();
