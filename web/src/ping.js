// 로그인 판에서 로그인한 사람의 열린 페이지가 1분마다 서버에 신호를 보낸다. 서버는 이것으로
// 지금 접속한 사람 수와 오늘 온 날을 센다. 신호에는 그동안 누른 동작의 횟수만 담는다.
//
// 누른 동작은 이 파일이 페이지 전체의 클릭을 보고 센다. 그래서 보드와 메모리 페이지의 코드는
// startPing을 한 번 부르기만 한다. 키보드로 한 것은 세지 않는다.
// 페이지를 떠날 때 아직 보내지 않은 횟수는 이 탭의 sessionStorage에 두었다가 다음 페이지의 첫
// 신호에 담는다. 탭을 닫으면 마지막 신호 뒤의 것은 사라진다.
// 로그인하지 않았거나 서버에 닿지 않으면 아무것도 보내지 않고, 센 것은 버린다.

import { me, sendPing } from "./account.js";

const EVERY = 60_000; // 신호 사이(ms)
const LEFT_ITEM = "ping-left"; // 떠난 페이지가 보내지 못한 횟수

// 페이지마다 세는 버튼: 버튼 id → 동작 이름. 서버도 같은 이름만 받는다.
const BUTTONS = {
  board: { run: "board_enter" },
  memory: {
    back: "step_back",
    forward: "step_forward",
    speed: "speed",
    full: "full",
    "to-cursor": "to_cursor",
    retry: "retry",
    "back-select": "leave",
    "tab-logic": "tab_logic",
    "tab-chat": "tab_chat",
    "change-ai": "change_ai",
    "trouble-change": "change_ai",
    resend: "resend",
  },
};

let counted = {}; // 아직 보내지 않은 {동작: 횟수}
let sending = false; // 로그인했다고 서버가 답했는가

// 누른 것의 동작 이름. 세지 않는 것이면 undefined다.
function actionOf(page, target) {
  if (!(target instanceof Element)) return undefined;
  const run = target.closest("#run");
  // 재생 버튼은 누르기 전에 재생 중이었으면 멈춤이다.
  if (page === "memory" && run) return run.classList.contains("playing") ? "stop" : "play";
  if (page === "board" && target.closest("#memory g.choosable")) return "board_choose";
  if (page === "board" && target.closest("#logic button.line")) return "board_explain";
  const button = target.closest("button[id]");
  return button ? BUTTONS[page]?.[button.id] : undefined;
}

function count(page, event) {
  const name = actionOf(page, event.target);
  if (name) counted[name] = (counted[name] ?? 0) + 1;
}

// 떠난 페이지가 남긴 횟수를 꺼낸다. 남긴 것이 없거나 읽을 수 없으면 빈 것이다.
function takeLeft() {
  try {
    const text = sessionStorage.getItem(LEFT_ITEM);
    sessionStorage.removeItem(LEFT_ITEM);
    const left = JSON.parse(text ?? "{}");
    return left && typeof left === "object" ? left : {};
  } catch {
    return {};
  }
}

function keepLeft() {
  if (!sending || Object.keys(counted).length === 0) return;
  try {
    sessionStorage.setItem(LEFT_ITEM, JSON.stringify(counted));
  } catch {
    // 남기지 못하면 이 페이지의 마지막 횟수만 빠진다
  }
}

async function send() {
  if (!sending) return;
  const actions = counted;
  counted = {};
  const { status } = await sendPing(actions);
  if (status === 401) sending = false; // 다른 탭에서 로그아웃했다
}

// page는 "board", "memory" 또는 동작을 세지 않는 페이지의 이름이다.
export async function startPing(page) {
  const listen = (event) => count(page, event);
  // 버튼의 처리보다 먼저 봐야 재생과 멈춤을 가른다.
  if (page in BUTTONS) document.addEventListener("click", listen, true);
  const { status, data } = await me();
  const left = takeLeft();
  if (status !== 200 || data.leaving) {
    document.removeEventListener("click", listen, true);
    counted = {};
    return;
  }
  for (const [name, times] of Object.entries(left)) {
    if (Number.isInteger(times) && times > 0) counted[name] = (counted[name] ?? 0) + times;
  }
  sending = true;
  send();
  setInterval(send, EVERY);
  addEventListener("pagehide", keepLeft);
}
