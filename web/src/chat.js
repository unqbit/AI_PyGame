// 대화창이다. 메모리 페이지만 쓴다.
//
// AI와 주고받은 말을 보이고, 플레이어의 메시지를 Python이 가져갈 때까지 쌓아 둔다.
// 휴대폰에서는 아래에 붙은 시트이고, 끌면 손가락을 따라온다. 키가 없으면 잠겨 있다.

import { MIN_MEMORY, grip, sizeBoard, underMemory } from "./screen.js";
import { $, clamp, phone } from "./util.js";

export const playerMessages = []; // Python이 아직 가져가지 않은 플레이어 메시지
let open = false; // 키를 골라 AI와 대화할 수 있는가
let stuck = false; // AI에게 닿지 못해 다시 보내기나 AI 바꾸기를 기다리는가

const SPEAKERS = { ai: "AI", player: "나", system: "알림", hint: "알림" };
let freshTimer = null;

export function show(speaker, text) {
  const line = document.createElement("div");
  line.className = `msg ${speaker}`;
  line.textContent = text;
  $("log").append(line);
  $("log").scrollTop = $("log").scrollHeight;
  // 휴대폰의 대화창은 접혀 있을 때 마지막 메시지를 한 줄로 보여 준다.
  // 새 AI 답은 플레이어가 입력하는 동안에도 입력칸 위에 잠깐 보인다.
  $("recent-who").textContent = SPEAKERS[speaker] ?? "";
  $("recent-text").textContent = text;
  if (speaker === "ai") {
    $("recent").classList.add("fresh");
    clearTimeout(freshTimer);
    freshTimer = setTimeout(() => $("recent").classList.remove("fresh"), 6000);
  }
}

export const clearLog = () => $("log").replaceChildren();

// 거절된 메시지는 입력칸으로 돌아간다.
export function giveBack(text) {
  $("message").value = text;
}

export function setBusy(busy) {
  $("chat").classList.toggle("busy", busy);
  // 키가 없으면 대화창은 잠긴 채로 둔다.
  if (!open) return;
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
  $("message").placeholder = "AI에게 어떻게 풀지 말해 주세요";
  setBusy(false);
}

// 키가 없으면 AI는 꺼진다. 대화창은 남지만 보내려면 키가 있어야 해서,
// 입력하려 하면 키 고르기 창을 다시 연다(askForKey).
export function lockChat(askForKey) {
  open = false;
  document.body.classList.add("no-key");
  $("message").disabled = false;
  $("message").readOnly = true;
  $("message").placeholder = "AI와 대화하려면 키를 골라야 해요";
  $("send").disabled = true;
  const ask = (event) => {
    if (open) return;
    event.preventDefault();
    $("message").blur();
    const last = $("log").lastElementChild;
    const notice = "AI와 대화하려면 키를 골라야 해요.";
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
  // 힌트는 플레이어가 말을 꺼내기 전까지만 필요하다.
  for (const hint of $("log").querySelectorAll(".msg.hint")) hint.remove();
  // 메시지가 제한을 통과하면 Python이 화면에 보여 준다.
  playerMessages.push(text);
}

// 대화창은 로직 아래에 있고, 접으면 머리, 마지막 줄, 입력칸만 남는다.
// 끌면 손가락을 따라오고 놓은 자리에 머문다. 접힌 높이 근처에서 놓으면 접힌다.
// 더 높이 끌면 먼저 로직을 접고 그다음 메모리를 줄여서, 서로 가리지 않는다.
let foldedHeight = 0; // 접힌 대화창의 높이. 접혀 있을 때마다 잰다

// 대화창이 가장 커질 수 있는 높이. 가장 작은 메모리만 남긴 나머지다.
function chatRoom() {
  return Math.max(foldedHeight, $("app").clientHeight - MIN_MEMORY - underMemory());
}

// 대화창에 높이를 주거나 접는다(null이거나 접힌 높이에 가까울 때).
function placeChat(height) {
  const chat = $("chat");
  if (!phone.matches || height === null || height < foldedHeight + 16) {
    chat.dataset.sheet = "line";
    chat.style.height = "";
  } else {
    chat.dataset.sheet = "open";
    chat.style.height = `${Math.round(Math.min(height, chatRoom()))}px`;
    $("log").scrollTop = $("log").scrollHeight;
  }
  sizeBoard();
}

// 메모리와 대화창은 함께 크기가 바뀐다. 접힌 높이는 접혀 있을 때 잰다.
const sizeTogether = new ResizeObserver(() => {
  const chat = $("chat");
  if (chat.dataset.sheet === "line" && !chat.style.height) foldedHeight = chat.offsetHeight;
  if (phone.matches) sizeBoard();
});
sizeTogether.observe($("chat"));
sizeTogether.observe($("app"));

let sheetDrag = null;
function startSheetDrag(event) {
  // 넓은 화면에서는 대화창 자리가 정해져 있어서 끌지 않는다.
  if (!phone.matches || event.target.closest("button")) return;
  const height = $("chat").offsetHeight;
  sheetDrag = { y: event.clientY, height, moved: false };
  // 메시지가 나타나는 동안 이 높이를 지킨다. 없으면 대화창이 한 번에 다 펼쳐진다.
  $("chat").style.height = `${height}px`;
  $("chat").classList.add("dragging");
  $("chat-handle").classList.add("held");
  grip.held = true;
  event.currentTarget.setPointerCapture(event.pointerId);
}
function moveSheet(event) {
  if (!sheetDrag) return;
  const pulled = sheetDrag.y - event.clientY;
  if (Math.abs(pulled) > 6) sheetDrag.moved = true;
  $("chat").style.height = `${clamp(sheetDrag.height + pulled, foldedHeight, chatRoom())}px`;
  sizeBoard();
}
function endSheetDrag() {
  if (!sheetDrag) return;
  const chat = $("chat");
  chat.classList.remove("dragging");
  $("chat-handle").classList.remove("held");
  const moved = sheetDrag.moved;
  sheetDrag = null;
  grip.held = false;
  if (moved) placeChat(chat.offsetHeight);
  else toggleChat();
}
// 탭하면 접힌 대화창은 반쯤 열고, 열린 대화창은 접는다.
function toggleChat() {
  if ($("chat").dataset.sheet === "line") placeChat((foldedHeight + chatRoom()) / 2);
  else placeChat(null);
}
for (const handle of [$("chat-handle"), $("chat-head")]) {
  handle.addEventListener("pointerdown", startSheetDrag);
  handle.addEventListener("pointermove", moveSheet);
  handle.addEventListener("pointerup", endSheetDrag);
  handle.addEventListener("pointercancel", endSheetDrag);
}
$("recent").onclick = toggleChat;

// 입력해도 대화창은 열리지 않는다. 메모리, 자막, 로직이 키보드 위에 남는다.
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
window.addEventListener("resize", () => {
  const chat = $("chat");
  placeChat(chat.dataset.sheet === "open" ? chat.offsetHeight : null);
});
