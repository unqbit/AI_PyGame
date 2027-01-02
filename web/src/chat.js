// 대화창이다. 메모리 페이지만 쓴다.
//
// AI와 주고받은 말을 보이고, 플레이어의 메시지를 Python이 가져갈 때까지 쌓아 둔다.
// 로직과 탭을 나눠 쓰고, 둘 중 하나만 보인다. 키가 없으면 입력칸 대신 AI를 등록하는 버튼이 있다.

import * as lang from "./lang.js";
import { linkCommands } from "./demo-window.js";
import { follower } from "./follow.js";
import { $, phone } from "./util.js";

export const playerMessages = []; // Python이 아직 가져가지 않은 플레이어 메시지
let open = false; // 키를 골라 AI와 대화할 수 있는가
let stuck = false; // AI에게 닿지 못해 다시 보내기나 AI 바꾸기를 기다리는가
const READY = lang.text("page.chat.ready"); // 입력칸의 평소 안내
const WAITING = lang.text("page.chat.waiting"); // AI의 답을 기다리는 동안의 안내

let answer = null; // 플레이어가 마지막으로 말한 뒤 온 AI의 첫 답

export function show(speaker, text) {
  const line = document.createElement("div");
  line.className = `msg ${speaker}`;
  line.textContent = text;
  // 설명서의 명령 이름은 누르면 그 명령의 움직임이 뜬다.
  if (speaker === "ai") linkCommands(line, text);
  // 기다림 말풍선이 있으면 늘 마지막에 있도록 그 앞에 넣는다.
  const typing = $("typing");
  if (typing) typing.before(line);
  else $("log").append(line);
  if (speaker === "player") answer = null;
  else if (speaker === "ai" && !answer) answer = line;
  // 플레이어가 보낸 말이면 늘 맨 아래로 간다. 다른 말은 플레이어가 위로 올려 보고 있으면
  // 그 자리에 두고 `↓ 새 답변`을 보인다.
  if (speaker === "player") follow.release();
  if (follow.held()) follow.tell();
  else scrollDown();
}

// 맨 아래로 내린다. 다만 AI의 답이 길면 그 첫 줄이 위로 밀려나지 않는 데서 멈춘다.
// 없으면 긴 답은 끝부분만 보여, 플레이어가 위로 올려 처음을 찾아야 한다.
function scrollDown() {
  const log = $("log");
  let top = log.scrollHeight - log.clientHeight;
  if (answer?.isConnected) {
    const start = answer.getBoundingClientRect().top - log.getBoundingClientRect().top;
    top = Math.min(top, log.scrollTop + start - 8);
  }
  follow.move(top);
}

// 대화 칸이 새 말을 따라갈지 정한다. `↓ 새 답변`을 누르면 다시 따라간다.
const follow = follower($("log"), $("to-new"), scrollDown);

export function clearLog() {
  answer = null;
  follow.release();
  $("log").replaceChildren();
}

// 거절된 메시지는 입력칸으로 돌아간다.
export function giveBack(text) {
  $("message").value = text;
  $("message").dispatchEvent(new Event("input"));
}

// AI의 답이 올 자리에 점 세 개가 움직이는 말풍선을 띄우거나 없앤다.
function showTyping(on) {
  const typing = $("typing");
  if (!on) {
    typing?.remove();
    return;
  }
  if (typing) return;
  const bubble = document.createElement("div");
  bubble.id = "typing";
  bubble.className = "msg";
  bubble.setAttribute("role", "status");
  bubble.setAttribute("aria-label", WAITING);
  for (let i = 0; i < 3; i++) bubble.append(document.createElement("span"));
  $("log").append(bubble);
  if (!follow.held()) scrollDown();
}

export function setBusy(busy) {
  $("chat").classList.toggle("busy", busy);
  // 키가 없거나 다시 보내기를 기다리면 답이 오지 않으므로 말풍선을 두지 않는다.
  const waiting = busy && open && !stuck;
  showTyping(waiting);
  // 키가 없으면 대화창은 잠긴 채로 둔다.
  if (!open) return;
  $("message").placeholder = waiting ? WAITING : READY;
  // disabled 대신 readOnly로 막는다. 그래야 AI가 답하는 동안 휴대폰 키보드가 닫히지 않는다.
  const locked = busy || stuck;
  $("message").disabled = false;
  $("message").readOnly = locked;
  $("send").disabled = locked;
  // 휴대폰에서 focus하면 키보드가 메모리를 가리므로, 플레이어가 직접 입력칸을 누르게 둔다.
  if (!locked && !phone.matches) $("message").focus();
}

// AI에게 닿지 못했을 때 고칠 길("resend", "change")을 대화창 아래에 보인다.
// 빈 목록이면 숨기고 입력칸을 다시 연다.
export function showTrouble(choices) {
  stuck = choices.length > 0;
  $("trouble").hidden = !stuck;
  $("resend").hidden = !choices.includes("resend");
  setBusy($("chat").classList.contains("busy"));
}

// 키를 골랐으니 입력칸을 보이고 대화창을 연다.
export function openChat() {
  open = true;
  $("need-key").hidden = true;
  $("message").closest(".row").hidden = false;
  setBusy(false);
}

// 키가 없으면 AI는 꺼진다. 입력칸 자리에 가로로 꽉 찬 버튼 하나만 보인다.
// label은 버튼의 글이고, 누르면 getKey를 부른다(설정 창의 등록 칸, 또는 AI 바꾸기 창).
export function lockChat(label, getKey) {
  open = false;
  showTyping(false);
  $("message").closest(".row").hidden = true;
  $("get-key").textContent = label;
  $("get-key").onclick = getKey;
  $("need-key").hidden = false;
}

function send(event) {
  event.preventDefault();
  const text = $("message").value.trim();
  if (!text || $("send").disabled) return;
  $("message").value = "";
  $("message").dispatchEvent(new Event("input"));
  // 힌트는 플레이어가 말을 꺼내기 전까지만 필요하다.
  for (const hint of $("log").querySelectorAll(".msg.hint")) hint.remove();
  // 메시지가 제한을 통과하면 Python이 화면에 보여 준다.
  playerMessages.push(text);
}

// 휴대폰에서 입력하는 동안은 키보드가 아래를 차지하므로, 재생 막대를 숨겨
// 메모리와 대화가 키보드 위에 남게 한다.
$("message").addEventListener("focus", () => {
  $("app").classList.toggle("typing", phone.matches);
});
$("message").addEventListener("blur", () => $("app").classList.remove("typing"));
// 보내기를 눌러도 입력칸 focus를 지켜서, 다음 메시지를 위해 키보드가 열린 채로 있다.
$("send").addEventListener("pointerdown", (event) => {
  if (phone.matches && document.activeElement === $("message")) event.preventDefault();
});

$("chat").addEventListener("submit", send);
