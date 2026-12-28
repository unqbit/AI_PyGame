// 대화창이다. 메모리 페이지만 쓴다.
//
// AI와 주고받은 말을 보이고, 플레이어의 메시지를 Python이 가져갈 때까지 쌓아 둔다.
// 로직과 탭을 나눠 쓰고, 둘 중 하나만 보인다. 키가 없으면 잠겨 있다.

import * as lang from "./lang.js";
import { $, phone } from "./util.js";

export const playerMessages = []; // Python이 아직 가져가지 않은 플레이어 메시지
let open = false; // 키를 골라 AI와 대화할 수 있는가
let stuck = false; // AI에게 닿지 못해 다시 보내기나 AI 바꾸기를 기다리는가
const READY = lang.text("page.chat.ready"); // 입력칸의 평소 안내
const WAITING = lang.text("page.chat.waiting"); // AI의 답을 기다리는 동안의 안내

export function show(speaker, text) {
  const line = document.createElement("div");
  line.className = `msg ${speaker}`;
  line.textContent = text;
  // 기다림 말풍선이 있으면 늘 마지막에 있도록 그 앞에 넣는다.
  const typing = $("typing");
  if (typing) typing.before(line);
  else $("log").append(line);
  $("log").scrollTop = $("log").scrollHeight;
}

export const clearLog = () => $("log").replaceChildren();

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
  $("log").scrollTop = $("log").scrollHeight;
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

// 키를 골랐으니 대화창을 연다.
export function openChat() {
  open = true;
  document.body.classList.remove("no-key");
  setBusy(false);
}

// 키가 없으면 AI는 꺼진다. 대화창은 남지만 보내려면 키가 있어야 해서,
// 입력하려 하면 키 고르기 창을 다시 연다(askForKey).
export function lockChat(askForKey) {
  open = false;
  showTyping(false);
  document.body.classList.add("no-key");
  $("message").disabled = false;
  $("message").readOnly = true;
  $("message").placeholder = lang.text("page.chat.need_key");
  $("send").disabled = true;
  const ask = (event) => {
    if (open) return;
    event.preventDefault();
    $("message").blur();
    const last = $("log").lastElementChild;
    const notice = lang.text("page.chat.need_key_notice");
    if (!last || last.textContent !== notice) show("system", notice);
    askForKey();
  };
  $("message").onpointerdown = ask;
  $("message").onkeydown = ask;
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
  const typing = phone.matches && !document.body.classList.contains("no-key");
  $("app").classList.toggle("typing", typing);
});
$("message").addEventListener("blur", () => $("app").classList.remove("typing"));
// 보내기를 눌러도 입력칸 focus를 지켜서, 다음 메시지를 위해 키보드가 열린 채로 있다.
$("send").addEventListener("pointerdown", (event) => {
  if (phone.matches && document.activeElement === $("message")) event.preventDefault();
});

$("chat").addEventListener("submit", send);
