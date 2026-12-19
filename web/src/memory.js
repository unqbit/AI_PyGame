// 메모리 페이지의 시작점이다.
//
// 주소의 memory=03에서 고른 메모리를 읽고, 그 메모리 파일 하나만 받아 Python(WebAssembly에서
// 돈다)에 넘긴다. 설정에서 정한 기본 키가 있으면 그 키와 모델로 바로 시작하고, 없으면
// 엔진을 싣는 동안 키 고르기 창이 맨 앞에 뜬다. Python이 놀이와 AI 대화를
// 모두 쥐고, 이 파일은 Python, 페이지, AI 제공사 사이에서 문자열을 옮기기만 한다.
// Python과 주고받는 값은 모두 ASCII 문자만 쓴 JSON이라서 한글이 가는 길에 깨지지 않는다.
// 고른 키는 이 페이지의 메모리에만 있다. Python에 넘기지 않고, 제공사 말고는 어디에도
// 보내지 않는다. 페이지를 떠나면 함께 사라진다.
// 키와 모델은 "AI 바꾸기"로만 바뀐다. 바꾸면 Python이 메모리를 처음부터 한다.

import { apiFormatOf, askAI, describeError, errorKind } from "./ai.js";
import { clearLog, giveBack, lockChat, openChat, playerMessages, setBusy, show, showTrouble } from "./chat.js";
import { defaultPick, openKeyDialog, setupKeyDialog } from "./keydialog.js";
import { drawScreen, leaveFull, setupScreen, startFollowing } from "./screen.js";
import { $ } from "./util.js";

const asked = new URLSearchParams(location.search).get("memory") ?? "";
const memoryNumber = /^[0-9A-F]{2}$/.test(asked) ? asked : null;

let picked = null; // 고른 키, 제공사, 모델, 이름표, (내 컴퓨터면) 포트. 고르기 전에는 null
let nextPicked = null; // AI 바꾸기로 고른 것. Python이 메모리를 처음부터 할 때 picked가 된다
let generation = 0; // AI를 바꿀 때마다 늘어난다. 바꾸기 전에 보낸 요청의 답은 버린다
let memoryForPython = null; // 받아 온 메모리. Python이 가져가면 null로 돌아간다
let engineReady = false; // Python이 돌기 시작했는가
let leaving = false; // 보드로 가는 중인가. 그 뒤로는 AI에 아무것도 보내지 않는다
let latest = null; // Python이 마지막으로 보낸 화면 상태
let response = null; // AI의 답. Python이 가져가면 null로 돌아간다
const actions = []; // Python이 아직 가져가지 않은 화면의 동작

// ASCII가 아닌 UTF-16 단위를 모두 \uXXXX로 적은 JSON을 만든다. surrogate pair는
// escape 두 개로 남고, JSON decoder가 다시 한 글자로 합친다.
function toPython(value) {
  return JSON.stringify(value).replace(
    /[\u007f-￿]/g,
    (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
  );
}

// 고른 메모리의 파일 하나만 받는다. 다른 메모리는 받지 않는다.
async function fetchMemory() {
  if (memoryNumber === null) {
    memoryForPython = toPython({ ok: false, error: "메모리 번호가 없어요. 보드에서 골라 주세요." });
    return;
  }
  try {
    const answer = await fetch(`memories/${memoryNumber}.json`);
    if (!answer.ok) throw new Error(String(answer.status));
    const memory = await answer.json();
    // 엔진을 싣는 동안에도 어느 메모리인지 보이게 이름과 요구사항부터 적는다.
    if (!latest) {
      $("memory-name").textContent = `${memoryNumber} ${memory.title}`;
      $("requirement").textContent = memory.requirement;
    }
    memoryForPython = toPython({ ok: true, memory });
  } catch (err) {
    console.warn("loading the memory failed:", err?.message ?? "");
    memoryForPython = toPython({ ok: false, error: "이 메모리를 불러오지 못했어요." });
  }
}

// 보드 페이지로 간다. 고른 메모리에 커서를 둔다.
function goBack() {
  location.href = memoryNumber === null ? "board.html" : `board.html?memory=${memoryNumber}`;
}

// 메모리를 나간다. Python이 재생과 대화를 멈추고 알려 주면(aipg.leave) 간다. 게임이 아직
// 돌지 않거나 답하지 않으면 그냥 간다.
function leave() {
  leaving = true;
  leaveFull();
  if (engineReady && latest) actions.push({ do: "leave" });
  else goBack();
  setTimeout(goBack, 3000);
}

// Python에 알리는 고른 AI: 제공사, API 형식, 모델. 키와 포트는 넣지 않는다.
function aiSettings() {
  return { provider: picked.provider, api_format: apiFormatOf(picked.provider), model: picked.model };
}

// 대화창 머리에 지금 쓰는 키의 이름표와 모델을 보인다.
function showAI() {
  $("ai-name").textContent = picked ? `${picked.name} · ${picked.model}` : "";
}

function enter(chosen) {
  picked = chosen;
  showAI();
  openChat();
}

// 키 없이 보다가 대화하려 하면 키 고르기 창을 다시 연다.
function askForKey() {
  openKeyDialog(enter, () => {}, "키 없이 보기");
}

function withoutKey() {
  lockChat(askForKey);
  show("system", "키 없이 보기: AI는 꺼져 있어요. 로직은 AI만 적을 수 있어서 화면만 둘러볼 수 있어요.");
}

// AI 바꾸기 창에서 새 키를 골랐다. 게임이 돌고 있으면 Python에 알려 메모리를 처음부터
// 하게 하고, 새 키는 그때부터 쓴다(aipg.switchAI). 게임이 아직 돌지 않으면 바로 쓴다.
function changeTo(chosen) {
  if (leaving) return;
  if (engineReady && latest) {
    nextPicked = chosen;
    actions.push({ do: "change_ai" });
  } else {
    picked = chosen;
    showAI();
  }
  openChat();
}

function askToChange() {
  if (!leaving) $("change-ask").showModal();
}

// 처음 시작: 기본 키가 있으면 창 없이 그 키와 모델로, 없으면 키 고르기 창을 연다.
async function begin() {
  const pick = await defaultPick();
  if (pick) enter(pick);
  else openKeyDialog(enter, withoutKey, "키 없이 보기");
}

// 로직 탭이나 AI 대화 탭 하나만 보인다. 대화는 지우지 않아서 언제든 오갈 수 있다.
function showTab(name) {
  const logic = name === "logic";
  $("logic-card").hidden = !logic;
  $("chat").hidden = logic;
  $("tab-logic").setAttribute("aria-selected", String(logic));
  $("tab-chat").setAttribute("aria-selected", String(!logic));
}

// 판정 한 줄. 재생이 마지막 스텝에 닿으면 요구사항 아래에 생긴다.
function drawVerdict(state) {
  const verdict = $("verdict");
  verdict.className = state.verdict ?? "";
  verdict.replaceChildren();
  if (!state.verdict) return;
  const word = document.createElement("b");
  word.textContent = state.verdict === "match" ? "일치" : "불일치";
  let text = "기대값과 같아요";
  if (state.error) text = state.stop;
  else if (state.verdict === "mismatch") text = "빨간 칸에 기대값을 적었어요";
  verdict.append(word, ` · ${text}`);
}

// Python이 보낸 화면 상태를 그린다. 재생을 시작하면 로직 탭을 열고,
// 재생이 끝나 불일치면 AI 대화 탭으로 돌아간다.
function drawMemory(state) {
  const before = latest;
  latest = state;
  $("memory-name").textContent = state.title;
  $("requirement").textContent = state.requirement;
  $("limits").textContent = state.limits
    ? `남은 메시지 ${state.left} / ${state.limits.messages} · 메시지당 ${state.limits.tokens}토큰`
    : "제한 없음";
  $("retry").disabled = false;
  drawVerdict(state);
  drawScreen({ ...state, count: `스텝 ${state.position} / ${state.total}`, canRun: true });
  const wasPlaying = before?.playing ?? false;
  if (state.playing && !wasPlaying) showTab("logic");
  if (wasPlaying && !state.playing && state.verdict === "mismatch") showTab("chat");
}

setupScreen({
  runLabel: "재생",
  run: () => {
    startFollowing();
    actions.push({ do: "run" });
  },
  stop: () => actions.push({ do: "stop" }),
  seek: (to) => actions.push({ do: "seek", to }),
  line: (index) => actions.push({ do: "line", index }),
  speed: () => {
    const next = latest.speeds[(latest.speeds.indexOf(latest.speed) + 1) % latest.speeds.length];
    actions.push({ do: "speed", value: next });
  },
});
$("tab-logic").onclick = () => showTab("logic");
$("tab-chat").onclick = () => showTab("chat");
$("retry").onclick = () => actions.push({ do: "retry" });
$("resend").onclick = () => {
  showTrouble([]);
  actions.push({ do: "resend" });
};
// AI 바꾸기는 먼저 묻는다. 바꾸면 메모리를 처음부터 다시 한다.
$("change-ai").onclick = askToChange;
$("trouble-change").onclick = askToChange;
$("change-no").onclick = () => $("change-ask").close();
$("change-yes").onclick = () => {
  $("change-ask").close();
  openKeyDialog(changeTo, () => {}, "취소");
};
// 나가기는 먼저 묻는다. 예라고 해야만 메모리를 그만두고 보드로 돌아간다.
$("back-select").onclick = () => $("leave").showModal();
$("leave-no").onclick = () => $("leave").close();
$("leave-yes").onclick = () => {
  $("leave").close();
  leave();
};

// Python이 부르는 함수들이다. 인자와 반환값은 ASCII만 쓴 JSON 문자열(또는 null)이라서,
// 경계에서 문자열을 어떻게 바꾸는지에 기대지 않는다.
window.aipg = {
  ready() {
    engineReady = true;
  },
  takeMemory() {
    const sent = memoryForPython;
    memoryForPython = null;
    return sent;
  },
  // 메모리를 열 수 없다. 까닭을 보이고 실행을 막는다.
  showError(json) {
    const text = JSON.parse(json);
    $("memory-name").textContent = "메모리를 열 수 없어요";
    $("notice").textContent = text;
    show("system", text);
  },
  leave: goBack,
  settings: () => (picked ? toPython(aiSettings()) : null),
  // Python이 메모리를 처음부터 하며 AI 바꾸기로 고른 키를 쓰기 시작한다. 그 전에 보낸
  // 요청의 답은 버린다.
  switchAI() {
    if (nextPicked) picked = nextPicked;
    nextPicked = null;
    generation += 1;
    response = null;
    showAI();
    return picked ? toPython(aiSettings()) : null;
  },
  offer: (json) => showTrouble(JSON.parse(json)),
  takePlayerMessage() {
    const text = playerMessages.shift();
    return text === undefined ? null : toPython(text);
  },
  // {speaker, text}
  say(json) {
    const { speaker, text } = JSON.parse(json);
    show(speaker, text);
  },
  clearLog,
  giveBack: (json) => giveBack(JSON.parse(json)),
  setBusy: (json) => setBusy(JSON.parse(json)),
  request(json) {
    response = null;
    if (!picked || leaving) {
      response = toPython({ ok: false, error: "API 키가 없어서 AI에게 보내지 않았어요." });
      return;
    }
    const sentIn = generation;
    askAI(JSON.parse(json), picked)
      .then((message) => {
        if (sentIn === generation) response = toPython({ ok: true, message });
      })
      .catch((err) => {
        console.warn("AI request failed:", err?.status ?? "", err?.name ?? "");
        if (sentIn !== generation) return;
        response = toPython({ ok: false, error: describeError(err, picked), kind: errorKind(err) });
      });
  },
  takeResponse() {
    const r = response;
    response = null;
    return r;
  },
  takeAction() {
    const action = actions.shift();
    return action === undefined ? null : toPython(action);
  },
  // 화면에 보일 상태다. 키 목록은 Debugger.show(game/debugger.py)에 있다.
  show(json) {
    drawMemory(JSON.parse(json));
  },
};

fetchMemory();
setupKeyDialog();
begin();
