// 로직 목록을 그린다: 줄(번호와 명령), 지금 줄 왼쪽의 작은 초록 네모, 새 로직이 한 줄씩 나타나는
// 모습, 고친 줄의 잠깐 옅은 초록, 보고 있는 자리 따라가기(follow.js).
//
// 목록은 로직이 바뀔 때만 새로 만들고, 그 밖에는 지금 줄과 멈춘 줄의 표시만 바꾼다. 그릴 때마다 새로
// 만들면 나타나는 모습과 옅은 초록이 그릴 때마다 처음부터 다시 돈다.
// 네모는 재생할 때와 ◀, ▶로 한 스텝 갈 때 실행 중인 줄로 곧게 미끄러진다(건너뛰기, 돌아가기도 같다).
// 시간은 커서와 같게 한 사이클의 80%다(motion.js). 재생 막대를 끌거나 줄을 누르면 움직임 없이 바로
// 그 줄로 간다. 움직임을 줄이라고 한 기기에서는 나타나기, 옮겨 가기 없이 바로 바뀌고, 고친 줄은
// 옅은 초록이 잠깐 머물다 사라진다(CSS).

import { follower } from "../follow.js";
import { calm, glide, moveMs } from "../motion.js";
import { $ } from "../util.js";
import { now } from "./state.js";

const STEP_MS = 170; // 새 로직의 줄이 하나씩 나타나는 사이
const ALL_MS = 2000; // 줄이 많아도 모두 이 안에 나타난다
const APPEAR_MS = 200; // 줄 하나가 나타나는 시간. screen.css의 line-appear와 같다
const MARK = 10; // 지금 줄 네모의 한 변. screen.css의 #line-mark와 같다

let shownLogic = null; // 지금 목록에 그린 로직
let latest = null; // 방금 바뀐 줄 가운데 마지막 줄(li)
let markedLine = null; // 네모가 있는 줄 번호. 없으면 null
let follow = null;

// 목록 한 줄. 번호와 글을 보여 준다. 누르면 그 줄 바로 앞으로 간다.
function drawLine(line, index) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "line";
  const number = document.createElement("span");
  number.className = "num";
  number.textContent = line.number ?? index + 1;
  button.append(number, line.text);
  button.onclick = () => {
    now.byHand = true;
    now.actions.line(index);
  };
  item.append(button);
  return item;
}

// 줄이 로직 칸의 내용 맨 위에서 얼마나 아래에 있는가(px). 스크롤한 만큼도 더한다.
function topOf(item) {
  const card = $("logic-card");
  return item.getBoundingClientRect().top - card.getBoundingClientRect().top + card.scrollTop - card.clientTop;
}

// 줄 하나가 보이게 스크롤한다. 이미 보이면 그대로 두고, 아니면 가운데로 온다.
// 플레이어가 위로 올려 보고 있으면 옮기지 않고 `↓ 최신 줄`을 보인다.
function keepInView(item) {
  const card = $("logic-card");
  if (!item || !item.isConnected || card.clientHeight === 0) return;
  const top = topOf(item);
  if (top >= card.scrollTop && top + item.offsetHeight <= card.scrollTop + card.clientHeight) return;
  if (follow.held()) {
    follow.tell();
    return;
  }
  follow.move(top - (card.clientHeight - item.offsetHeight) / 2);
}

// `↓ 최신 줄`을 눌렀다. 재생 중이면 지금 줄로, 아니면 방금 바뀐 줄로, 없으면 맨 아래로 간다.
function toLatest() {
  const card = $("logic-card");
  const current = $("logic").querySelector("li.current");
  const item = (now.board?.playing && current) || latest;
  if (item?.isConnected) follow.move(topOf(item) - (card.clientHeight - item.offsetHeight) / 2);
  else follow.move(card.scrollHeight);
}

// 로직이 바뀌었다. 목록을 새로 만든다. 빈 목록에 온 로직은 한 줄씩 나타나고, 고친 로직은 바뀌거나
// 더해진 줄만 잠깐 옅은 초록이 된다.
function rebuild(logic) {
  const old = shownLogic ?? [];
  shownLogic = logic;
  markedLine = null;
  latest = null;
  const items = logic.map(drawLine);
  $("logic").replaceChildren(...items);
  if (items.length === 0) return;
  if (old.length === 0) {
    const gap = Math.min(STEP_MS, (ALL_MS - APPEAR_MS) / items.length);
    items.forEach((item, index) => {
      item.classList.add("appear");
      item.style.animationDelay = `${Math.round(index * gap)}ms`;
      item.addEventListener("animationstart", () => keepInView(item), { once: true });
    });
    latest = items.at(-1);
  } else {
    const changed = items.filter((item, index) => index >= old.length || old[index].text !== logic[index].text);
    for (const item of changed) item.classList.add("changed");
    latest = changed.at(-1) ?? null;
  }
  // 움직임이 없으면 나타나기를 기다리지 않고 바로 방금 바뀐 줄로 간다.
  if (calm.matches || old.length > 0) keepInView(latest);
}

// 나타나는 중인 줄을 바로 다 보인다. ▶를 누르거나 재생이 시작되면 부른다.
export function showAllLines() {
  for (const item of $("logic").querySelectorAll("li.appear")) item.classList.remove("appear");
}

// 지금 줄 왼쪽에 네모를 둔다. moving이면 앞의 줄에서 옮겨 가는 모습을 보인다.
function placeMark(state, moving) {
  const mark = $("line-mark");
  const item = state.line === null || state.line === undefined ? null : $("logic").children[state.line];
  // 로직 칸이 숨어 있으면(좁은 화면의 대화 탭) 자리를 잴 수 없다. 칸이 다시 보일 때 둔다.
  if (!item || $("logic-card").clientHeight === 0) {
    mark.hidden = true;
    markedLine = null;
    return;
  }
  const y = topOf(item) + (item.offsetHeight - MARK) / 2;
  const from = Number(mark.dataset.y);
  const moved = markedLine !== null && markedLine !== state.line;
  mark.hidden = false;
  mark.dataset.y = String(y);
  mark.style.transform = `translateY(${y}px)`;
  markedLine = state.line;
  if (moved && moving && !calm.matches) {
    glide(mark, `translateY(${from}px)`, `translateY(${y}px)`, moveMs(state.cycle_ms));
  }
}

// 화면 상태의 로직 목록을 그린다. drawScreen이 그릴 때마다 부른다. moving이면 네모가 움직여 간다.
export function drawLines(state, moving) {
  if (JSON.stringify(state.logic) !== JSON.stringify(shownLogic)) rebuild(state.logic);
  if (state.playing) showAllLines();
  const items = $("logic").children;
  for (let index = 0; index < items.length; index++) {
    items[index].classList.toggle("current", index === state.line);
    // 실행이 중간에 멈췄으면 멈춘 줄이 빨갛다.
    items[index].classList.toggle("broken", Boolean(state.error) && index === state.error.line);
  }
  placeMark(state, moving);
  // 지금 줄이 보이게 한다. 지나간 줄과 남은 줄은 따로 표시하지 않는다.
  keepInView($("logic").querySelector("li.current"));
}

// 한 번만 부른다. 로직 칸의 크기가 바뀌면(탭을 열었을 때, 화면 폭) 네모를 다시 둔다.
export function setupLines() {
  follow = follower($("logic-card"), $("to-latest"), toLatest);
  new ResizeObserver(() => {
    if (now.board) placeMark(now.board, false);
  }).observe($("logic-card"));
}
