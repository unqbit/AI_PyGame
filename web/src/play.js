// 게임 페이지의 시작점이다. 주소 직접 입력 페이지(body의 data-page가 "custom")도 이것을 쓴다.
//
// 주소의 stage=03에서 고른 단계를 읽고, 그 맵 파일 하나만 받아 Python(WebAssembly에서
// 돈다)에 넘긴다. 설정에서 정한 기본 키가 있으면 그 키와 모델로 바로 시작하고, 없으면
// 엔진을 싣는 동안 키 고르기 창이 맨 앞에 뜬다. Python이 놀이와 AI 대화를
// 모두 쥐고, 이 파일은 Python, 페이지, AI 제공사 사이에서 문자열을 옮기기만 한다.
// Python과 주고받는 값은 모두 ASCII 문자만 쓴 JSON이라서 한글이 가는 길에 깨지지 않는다.
// 고른 키는 이 페이지의 메모리에만 있다. Python에 넘기지 않고, 제공사 말고는 어디에도
// 보내지 않는다. 페이지를 떠나면 함께 사라진다.
// 키와 모델은 "AI 바꾸기"로만 바뀐다. 바꾸면 Python이 단계를 처음부터 한다.

import { askAI, describeError, errorKind } from "./ai.js";
import { clearLog, giveBack, lockChat, openChat, playerMessages, setBusy, show, showTrouble } from "./chat.js";
import { defaultPick, openKeyDialog, setupKeyDialog } from "./keydialog.js";
import { drawScreen, leaveFull, setupScreen, startFollowing } from "./screen.js";
import { $ } from "./util.js";

const custom = document.body.dataset.page === "custom";
const asked = new URLSearchParams(location.search).get("stage") ?? "";
const stageNumber = /^[0-9A-F]{2}$/.test(asked) ? asked : null;

let picked = null; // 고른 키, 제공사, 모델, 이름표, (주소 직접 입력이면) 주소. 고르기 전에는 null
let nextPicked = null; // AI 바꾸기로 고른 것. Python이 단계를 처음부터 할 때 picked가 된다
let generation = 0; // AI를 바꿀 때마다 늘어난다. 바꾸기 전에 보낸 요청의 답은 버린다
let mapForPython = null; // 받아 온 맵. Python이 가져가면 null로 돌아간다
let engineReady = false; // Python이 돌기 시작했는가
let leaving = false; // 맵 선택으로 가는 중인가. 그 뒤로는 AI에 아무것도 보내지 않는다
let latest = null; // Python이 마지막으로 보낸 판
let response = null; // AI의 답. Python이 가져가면 null로 돌아간다
const commands = []; // Python이 아직 가져가지 않은 판의 명령

// ASCII가 아닌 UTF-16 단위를 모두 \uXXXX로 적은 JSON을 만든다. surrogate pair는
// escape 두 개로 남고, JSON decoder가 다시 한 글자로 합친다.
function toPython(value) {
  return JSON.stringify(value).replace(
    /[\u007f-￿]/g,
    (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
  );
}

// 고른 단계의 맵 파일 하나만 받는다. 다른 맵은 받지 않는다.
async function fetchMap() {
  if (stageNumber === null) {
    mapForPython = toPython({ ok: false, error: "단계 번호가 없어요. 맵 선택에서 골라 주세요." });
    return;
  }
  try {
    const answer = await fetch(`maps/${stageNumber}.json`);
    if (!answer.ok) throw new Error(String(answer.status));
    const map = await answer.json();
    // 엔진을 싣는 동안에도 어느 단계인지 보이게 이름부터 적는다.
    if (!latest) $("stage-name").textContent = `${stageNumber} ${map.title}`;
    mapForPython = toPython({ ok: true, map });
  } catch (err) {
    console.warn("loading the map failed:", err?.message ?? "");
    mapForPython = toPython({ ok: false, error: "이 단계를 불러오지 못했어요." });
  }
}

// 맵 선택 페이지로 간다. 고른 단계에 커서를 둔다.
function goBack() {
  location.href = stageNumber === null ? "stages.html" : `stages.html?stage=${stageNumber}`;
}

// 단계를 나간다. Python이 판과 대화를 멈추고 알려 주면(aipg.leave) 간다. 게임이 아직
// 돌지 않거나 답하지 않으면 그냥 간다.
function leave() {
  leaving = true;
  leaveFull();
  if (engineReady && latest) commands.push({ do: "leave" });
  else goBack();
  setTimeout(goBack, 3000);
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

// AI 바꾸기 창에서 새 키를 골랐다. 게임이 돌고 있으면 Python에 알려 단계를 처음부터
// 하게 하고, 새 키는 그때부터 쓴다(aipg.switchAI). 게임이 아직 돌지 않으면 바로 쓴다.
function changeTo(chosen) {
  if (leaving) return;
  if (engineReady && latest) {
    nextPicked = chosen;
    commands.push({ do: "change_ai" });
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
// 주소 직접 입력 페이지는 주소를 받아야 해서 늘 창을 연다(기본 키는 미리 골라 둔다).
async function begin() {
  const pick = custom ? null : await defaultPick();
  if (pick) enter(pick);
  else openKeyDialog(enter, withoutKey, "키 없이 보기");
}

// Python이 보낸 판을 그린다.
function drawStage(state) {
  latest = state;
  $("stage-name").textContent = state.title;
  const limited = state.limits !== null;
  $("limits").textContent = limited
    ? `남은 메시지 ${state.left} / ${state.limits.messages} · 메시지당 ${state.limits.tokens}토큰`
    : "제한 없음";
  $("left").textContent = limited ? `메시지 ${state.left}/${state.limits.messages} · ${state.limits.tokens}토큰` : "제한 없음";
  $("retry").disabled = false;
  const step = `${state.position} / ${state.total}`;
  drawScreen({ ...state, step, count: `스텝 ${step}`, canRun: true });
}

setupScreen({
  runLabel: "실행",
  run: () => {
    startFollowing();
    commands.push({ do: "run" });
  },
  stop: () => commands.push({ do: "stop" }),
  seek: (to) => commands.push({ do: "seek", to }),
  line: (index) => commands.push({ do: "line", index }),
  speed: () => {
    const next = latest.speeds[(latest.speeds.indexOf(latest.speed) + 1) % latest.speeds.length];
    commands.push({ do: "speed", value: next });
  },
});
$("retry").onclick = () => commands.push({ do: "retry" });
$("resend").onclick = () => {
  showTrouble([]);
  commands.push({ do: "resend" });
};
// AI 바꾸기는 먼저 묻는다. 바꾸면 단계를 처음부터 다시 한다.
$("change-ai").onclick = askToChange;
$("trouble-change").onclick = askToChange;
$("change-no").onclick = () => $("change-ask").close();
$("change-yes").onclick = () => {
  $("change-ask").close();
  openKeyDialog(changeTo, () => {}, "취소");
};
// 포기는 먼저 묻는다. 예라고 해야만 단계를 그만두고 맵 선택으로 돌아간다.
$("back-select").onclick = () => $("give-up").showModal();
$("give-up-no").onclick = () => $("give-up").close();
$("give-up-yes").onclick = () => {
  $("give-up").close();
  leave();
};

// Python이 부르는 함수들이다. 인자와 반환값은 ASCII만 쓴 JSON 문자열(또는 null)이라서,
// 경계에서 문자열을 어떻게 바꾸는지에 기대지 않는다.
window.aipg = {
  ready() {
    engineReady = true;
  },
  takeMap() {
    const sent = mapForPython;
    mapForPython = null;
    return sent;
  },
  // 단계를 열 수 없다. 까닭을 보이고 실행을 막는다.
  problem(json) {
    const text = JSON.parse(json);
    $("stage-name").textContent = "단계를 열 수 없어요";
    $("notice").textContent = text;
    show("system", text);
  },
  leave: goBack,
  settings: () => (picked ? toPython({ provider: picked.provider, model: picked.model }) : null),
  // Python이 단계를 처음부터 하며 AI 바꾸기로 고른 키를 쓰기 시작한다. 그 전에 보낸
  // 요청의 답은 버린다.
  switchAI() {
    if (nextPicked) picked = nextPicked;
    nextPicked = null;
    generation += 1;
    response = null;
    showAI();
    return picked ? toPython({ provider: picked.provider, model: picked.model }) : null;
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
        response = toPython({ ok: false, error: describeError(err), kind: errorKind(err) });
      });
  },
  takeResponse() {
    const r = response;
    response = null;
    return r;
  },
  takeCommand() {
    const command = commands.shift();
    return command === undefined ? null : toPython(command);
  },
  // 화면에 보일 판이다. 키 목록은 Stage.show(game/stage.py)에 있다.
  show(json) {
    drawStage(JSON.parse(json));
  },
};

fetchMap();
setupKeyDialog(custom);
begin();
