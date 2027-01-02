// 명령 페이지(flash.html)의 시작점이다. 엔진은 없다.
//
// 보드 목록(board.json)과 이 브라우저의 기록(records.js)만 읽는다. 명령마다 같은 모양의 카드 한
// 장을 두 묶음으로 그린다.
//   기본 명령: 처음부터 있는 일곱. 카드에는 설명서와 같은 꼴("이동 주소")이 있다.
//   플래시 메모리: 깨서 얻은 명령. 카드에는 이름, 그 명령을 준 메모리의 번호("1-1"), 그 메모리의
//     내 기록 스텝("5스텝")이 있다. 얻지 못한 명령은 그리지 않는다.
// 카드를 누르면 그 자리에서 펼쳐져 뜻이 나온다(<details>). 얻은 명령은 저장된 내 로직과 그
// 메모리로 가는 링크도 나오고, 저장된 로직이 없으면 뜻만 나온다. 뜻의 글은 설명서와 같다.
// 뜻 아래에는 그 명령의 작은 움직임(demo.js)이 펼쳐 있는 동안 되풀이된다. 기본 명령의 움직임은
// board.json에 있고, 얻은 명령의 움직임은 메모리 페이지가 내 로직으로 만들어 남긴 것이다
// (demo-saved.js). 남긴 것이 없으면 움직임 없이 뜻만 나온다.
// 로그인 판은 기록의 주인을 서버에 묻고(login/owner.js), 로그인했으면 열린 동안 접속 신호를 보낸다.

import { makeDemo } from "./demo.js";
import { savedDemo } from "./demo-saved.js";
import { findOwner } from "./login/owner.js";
import { startPing } from "./login/ping.js";
import { loadList } from "./progress.js";
import { earnedCards, readRecords } from "./records.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

function element(tag, className, text) {
  const made = document.createElement(tag);
  if (className) made.className = className;
  if (text !== undefined) made.textContent = text;
  return made;
}

// 카드 한 장. head는 접힌 줄에 보이는 것들, body는 펼치면 나오는 것들이다.
function drawCard(head, body) {
  const item = document.createElement("li");
  const card = element("details", "flash-card");
  const summary = document.createElement("summary");
  summary.append(...head);
  const inside = element("div", "flash-more");
  inside.append(...body);
  card.append(summary, inside);
  item.append(card);
  return item;
}

// 펼친 카드의 뜻 아래에 명령의 움직임을 둔다. 펼쳐 있는 동안만 되풀이한다.
function withDemo(item, demo, cycleMs) {
  if (!demo) return item;
  const shown = makeDemo(demo, cycleMs);
  const card = item.querySelector("details");
  card.querySelector(".meaning").after(shown.element);
  card.addEventListener("toggle", () => (card.open ? shown.start() : shown.stop()));
  return item;
}

function basicCard(command, cycleMs) {
  const item = drawCard([element("b", "", command.line)], [element("p", "meaning", command.meaning)]);
  return withDemo(item, command.demo, cycleMs);
}

// 기록의 로직 줄은 영어 id로 적혀 있다("move 00"). 로직 탭처럼 화면 이름으로 바꿔 보인다("이동 00").
// names는 {명령 id: 화면 이름}이다.
function shownLine(line, names) {
  const [id, ...rest] = line.split(" ");
  return [names[id] ?? id, ...rest].join(" ");
}

function earnedCard(card, names, cycleMs) {
  const head = [
    element("b", "", card.name),
    element("span", "place", card.memory.place),
    element("span", "steps", lang.text("page.flash.steps", { steps: card.steps })),
  ];
  const body = [element("p", "meaning", card.meaning)];
  if (card.logic.length) {
    body.push(element("p", "logic-title", lang.text("page.flash.my_logic")));
    const lines = element("ol", "logic");
    lines.append(...card.logic.map((line) => element("li", "", shownLine(line, names))));
    const link = element("a", "to-memory", lang.text("page.flash.to_memory", { place: card.memory.place }));
    link.href = `memory.html?memory=${card.memory.number}`;
    body.push(lines, link);
  }
  return withDemo(drawCard(head, body), savedDemo(card.id, card.lines), cycleMs);
}

async function draw() {
  const who = LOGIN_EDITION ? findOwner() : Promise.resolve({ owner: "guest" });
  const [list, found] = await Promise.all([loadList(), who]);
  if (!list) {
    $("notice").textContent = lang.text("page.board.list_error");
    return;
  }
  $("basic-cards").replaceChildren(...list.commands.map((command) => basicCard(command, list.cycle_ms)));
  const names = {};
  for (const command of [...list.commands, ...list.earned]) names[command.id] = command.name;
  const cards = earnedCards(list, readRecords(found.owner));
  $("flash-cards").replaceChildren(...cards.map((card) => earnedCard(card, names, list.cycle_ms)));
  $("flash-none").hidden = cards.length > 0;
}

draw();
if (LOGIN_EDITION) startPing();
