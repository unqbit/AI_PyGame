// 메모리 페이지의 시작점이다.
//
// 주소의 memory=03에서 고른 메모리를 읽고, 그 메모리 파일 하나만 받아 Python(브라우저 안에서
// 돈다, python.js)에 넘긴다. 설정에서 정한 기본 키가 있으면 그 키와 모델로 바로 시작하고, 없으면
// 엔진을 싣는 동안 키 고르기 창이 맨 앞에 뜬다. Python이 놀이와 AI 대화를
// 모두 쥐고, 이 파일은 Python, 페이지, AI 제공사 사이에서 문자열을 옮기기만 한다.
// Python과 주고받는 값은 모두 ASCII 문자만 쓴 JSON이라서 한글이 가는 길에 깨지지 않는다.
// 고른 키는 이 페이지의 메모리에만 있다. Python에 넘기지 않고, 제공사 말고는 어디에도
// 보내지 않는다. 페이지를 떠나면 함께 사라진다.
// 키와 모델은 "AI 바꾸기"로만 바뀐다. 바꾸면 Python이 메모리를 처음부터 한다.
// 로그인 판은 로그인한 사람의 최고 기록 로직을 미리 넣고, 클리어하면 로직과 질문 수를 우리
// 서버에 기록으로 낸다. 키와 AI 대화는 서버에 보내지 않는다. 로그인하지 않았으면 깬 메모리를
// 이 브라우저에만 남기고, 로그인하면 기록이 서버에 남는다고 알린다. 로그인한 적이 있는데 서버에
// 닿지 않으면 그대로 하게 두고, 그때 깬 것은 올리지 않고 이 브라우저에 따로 적는다.
// 로그인 판은 로그인했으면 열린 동안 접속 신호를 보낸다(login/ping.js).

import { errorText, me, myRecords, submitRecord } from "./login/account.js";
import { apiFormatOf, askAI, describeError, errorKind } from "./ai.js";
import { clearLog, giveBack, lockChat, openChat, playerMessages, setBusy, show, showTrouble } from "./chat.js";
import { addServerMark, forgetMarks, markGuestCleared, markOffline, offlineMarks } from "./login/cleared.js";
import { defaultPick, openKeyDialog, setupKeyDialog } from "./keydialog.js";
import { startPing } from "./login/ping.js";
import { startPython } from "./python.js";
import { drawScreen, setupScreen } from "./screen/draw.js";
import { blinkRun } from "./screen/player.js";
import { leaveFull, startFollowing } from "./screen/view.js";
import * as lang from "./lang.js";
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
let memoryInfo = null; // 받아 온 메모리의 번호, 버전, 해시. 기록을 낼 때 쓴다
let member = false; // 기록을 낼 수 있게 로그인했는가
let guest = false; // 로그인하지 않았다고 서버가 답했는가. 서버에 닿지 않으면 어느 쪽도 아니다
let offline = false; // 로그인한 적이 있는데 서버에 닿지 않는가. 그동안 깬 것은 올리지 않는다
let lastSent = null; // 마지막으로 기록에 낸 로직(또는 받아 온 최고 기록). 같은 로직은 다시 내지 않는다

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
    memoryForPython = toPython({ ok: false, error: lang.text("page.memory.no_number") });
    return;
  }
  try {
    const answer = await fetch(`memories/${memoryNumber}.json`);
    if (!answer.ok) throw new Error(String(answer.status));
    const memory = await answer.json();
    memoryInfo = { id: memory.id, version: memory.version, hash: memory.hash };
    memoryForPython = toPython({ ok: true, memory });
  } catch (err) {
    console.warn("loading the memory failed:", err?.message ?? "");
    memoryForPython = toPython({ ok: false, error: lang.text("page.memory.load_error") });
  }
}

// 보드 페이지로 간다. 고른 메모리에 커서를 둔다.
function goBack() {
  location.href = memoryNumber === null ? "board.html" : `board.html?memory=${memoryNumber}`;
}

// 메모리를 나간다. Python이 재생과 대화를 멈추고 알려 주면(page.leave) 간다. 게임이 아직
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
  openKeyDialog(enter, () => {}, lang.text("page.common.no_key"));
}

// 키 없이 보기. 문제만 보이고 로직은 비어 있다. 대화하려 하면 키를 다시 묻는다.
function withoutKey() {
  lockChat(askForKey);
}

// AI 바꾸기 창에서 새 키를 골랐다. 게임이 돌고 있으면 Python에 알려 메모리를 처음부터
// 하게 하고, 새 키는 그때부터 쓴다(page.switchAI). 게임이 아직 돌지 않으면 바로 쓴다.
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
  else await openKeyDialog(enter, withoutKey, lang.text("page.common.no_key"));
}

// 로직 탭이나 AI 대화 탭 하나만 보인다. 대화는 지우지 않아서 언제든 오갈 수 있다.
function showTab(name) {
  const logic = name === "logic";
  $("logic-card").hidden = !logic;
  $("chat").hidden = logic;
  $("tab-logic").setAttribute("aria-selected", String(logic));
  $("tab-chat").setAttribute("aria-selected", String(!logic));
}

// 판정. 재생이 끝에 닿으면 레지스터 줄 오른쪽에 생긴다. 불일치는 `불일치` 한 줄뿐이고(화면의 값은
// 맞았는데 다른 시작값에서 틀렸으면 `다른 시작값에서 불일치`), 어디서 엇나갔는지, 걸린 규칙은 보이지 않는다. 클리어하면 큰 체크, `일치`, 쓴 스텝 수와 메시지 수다.
function drawVerdict(state) {
  const verdict = $("verdict");
  verdict.className = state.verdict ?? "";
  verdict.replaceChildren();
  if (!state.verdict) return;
  const word = document.createElement("b");
  if (state.verdict === "mismatch") {
    word.textContent = state.other ? lang.text("page.memory.wrong_other") : lang.text("page.memory.wrong");
    verdict.append(word);
    return;
  }
  word.textContent = lang.text("page.memory.right");
  const counts = document.createElement("span");
  counts.className = "counts";
  counts.textContent = lang.text("page.memory.counts", { steps: state.steps, used: state.used });
  verdict.append(drawCheck(), word, counts);
}

// 클리어의 큰 체크. 초록 동그라미 안의 흰 체크다.
function drawCheck() {
  const SVG = "http://www.w3.org/2000/svg";
  const check = document.createElementNS(SVG, "svg");
  check.setAttribute("class", "check");
  check.setAttribute("viewBox", "0 0 24 24");
  check.setAttribute("aria-hidden", "true");
  const circle = document.createElementNS(SVG, "circle");
  circle.setAttribute("cx", "12");
  circle.setAttribute("cy", "12");
  circle.setAttribute("r", "12");
  const mark = document.createElementNS(SVG, "path");
  mark.setAttribute("d", "M6.5 12.5l3.5 3.5 7.5-8");
  check.append(circle, mark);
  return check;
}

// 입력 칸 옆에 지금 쓴 메시지의 UTF-8 바이트 수와 상한을 보인다. 넘으면 붉게 보인다.
// 보내기 전에 막는 것은 Python(check_message)이고, 이것은 보여 주기만 한다.
function drawBytes() {
  const limits = latest?.limits;
  $("bytes").hidden = !limits;
  if (!limits) return;
  const used = new TextEncoder().encode($("message").value.trim()).length;
  $("bytes").textContent = lang.text("page.memory.bytes", { used, most: limits.message_bytes });
  $("bytes").classList.toggle("over", used > limits.message_bytes);
}
$("message").addEventListener("input", drawBytes);

// 로직 줄의 글을 이어 붙인다. 로직이 바뀌었는지 알아볼 때 쓴다.
const logicText = (state) => (state?.logic ?? []).map((line) => line.text).join("\n");

// Python이 보낸 화면 상태를 그린다. 재생을 시작하면 로직 탭을 열고,
// 재생이 끝나 불일치면 AI 대화 탭으로 돌아간다. 로직이 새로 바뀌면 ▶가 한 번 반짝인다.
function drawMemory(state) {
  const before = latest;
  latest = state;
  $("limits").textContent = state.limits
    ? lang.text("page.memory.limits", {
        left: state.left,
        messages: state.limits.messages,
        bytes: state.limits.message_bytes,
      })
    : lang.text("page.memory.no_limits");
  drawBytes();
  $("retry").disabled = false;
  drawVerdict(state);
  const count = lang.text("page.memory.step", { step: state.step, steps: state.steps });
  drawScreen({ ...state, count, canRun: true });
  const wasPlaying = before?.playing ?? false;
  if (state.playing && !wasPlaying) showTab("logic");
  if (wasPlaying && !state.playing && state.verdict === "mismatch") showTab("chat");
  if (state.logic.length > 0 && logicText(state) !== logicText(before)) blinkRun();
  drawRealRun(state);
  if (LOGIN_EDITION) drawRecord(state);
}

function recordNote(text) {
  $("record-note").textContent = text;
  $("record-note").hidden = !text;
}

// 로그인했으면 이 메모리의 내 최고 기록을 받아 그 로직을 미리 넣는다(로직이 비어 있을 때만).
async function loadRecord(memoryReady) {
  const { status, data } = await me();
  guest = status === 401;
  if (guest) forgetMarks();
  offline = status === 0 && offlineMarks() !== null;
  if (status !== 200 || data.leaving || !data.terms_ok || data.stopped || data.rename) return;
  member = true;
  await memoryReady;
  const records = await myRecords();
  if (!memoryInfo || records.status !== 200) return;
  const mine = records.data.records.find(
    (record) => record.memory === memoryInfo.id && record.memory_version === memoryInfo.version,
  );
  if (!mine) return;
  lastSent = mine.logic.join("\n");
  actions.push({ do: "record", lines: mine.logic });
  recordNote(lang.text("page.memory.record_best", { steps: mine.steps }));
}

// 클리어한 로직을 기록으로 낸다. 서버가 다른 시작값으로 다시 돌려 보고 스텝을 센다.
async function sendRecord(state) {
  recordNote(lang.text("page.memory.record_sending"));
  const { status, data } = await submitRecord({
    memory: memoryInfo.id,
    memory_version: memoryInfo.version,
    memory_hash: memoryInfo.hash,
    game_version: GAME_VERSION,
    logic: state.lines,
    questions: state.used,
  });
  if (status !== 200) {
    if (status === 0) markOffline(memoryInfo.id);
    recordNote(lang.text("page.memory.record_failed", { error: errorText(data) }));
    return;
  }
  if (!data.cleared) {
    recordNote(lang.text("page.memory.record_recheck"));
    return;
  }
  addServerMark(memoryInfo.id);
  recordNote(
    data.new_best
      ? lang.text("page.memory.record_new", { steps: data.steps })
      : lang.text("page.memory.record_sent", { best: data.best }),
  );
}

// 실제 코드로 한 번 돌린 시간. 0.00005ms (50ns) 꼴이다.
function realTime(ns) {
  return `${(ns / 1e6).toFixed(5)}ms (${Math.round(ns)}ns)`;
}

// 클리어하면 실제 코드로 돌려 보기를 보인다. 누르면 Python 코드와 한 번 돌린 시간이 보인다.
function drawRealRun(state) {
  $("real-run-part").hidden = !state.cleared;
  $("real-time").textContent = state.real_ns === null ? "" : realTime(state.real_ns);
  const code = state.real_code === null ? "" : state.real_code.join("\n");
  const shownNow = code !== "" && $("real-code").textContent !== code;
  $("real-code").hidden = code === "";
  $("real-code").textContent = code;
  // 코드가 로직 아래에 새로 나오면 코드의 첫 줄까지 내려 보인다. 없으면 로직이 길 때 코드가 가려진다.
  if (shownNow) $("real-code").scrollIntoView({ block: "start" });
}

// 로그인했으면 새 로직을 클리어했을 때 한 번 기록을 낸다.
// 로그인하지 않았으면 깬 메모리를 이 브라우저에 남기고 로그인을 권하는 한 줄을 보인다.
// 서버에 닿지 않으면 깬 메모리를 따로 적고 기록되지 않는다고 알린다.
function drawRecord(state) {
  if ((guest || offline) && !state.cleared) recordNote("");
  if (!state.cleared || !memoryInfo) return;
  if (guest) {
    markGuestCleared(memoryInfo.id);
    recordNote(lang.text("page.memory.record_guest"));
    return;
  }
  if (offline) {
    markOffline(memoryInfo.id);
    recordNote(lang.text("page.memory.record_offline"));
    return;
  }
  if (!member) return;
  const text = state.lines.join("\n");
  if (text === lastSent) return;
  lastSent = text;
  sendRecord(state);
}

setupScreen({
  runLabel: lang.text("page.screen.run"),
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
$("real-run").onclick = () => actions.push({ do: "real_run" });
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
  openKeyDialog(changeTo, () => {}, lang.text("page.common.cancel"));
};
// 나가기는 먼저 묻는다. 예라고 해야만 메모리를 그만두고 보드로 돌아간다.
$("back-select").onclick = () => $("leave").showModal();
$("leave-no").onclick = () => $("leave").close();
$("leave-yes").onclick = () => {
  $("leave").close();
  leave();
};

// Python이 부르는 함수들이다(python/aipygame/web.py의 Page). 인자와 반환값은 ASCII만 쓴 JSON
// 문자열(또는 null)이라서, 경계에서 문자열을 어떻게 바꾸는지에 기대지 않는다.
const page = {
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
      response = toPython({ ok: false, error: lang.text("page.memory.no_key_sent") });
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
  // 화면에 보일 상태다. 키 목록은 Game.screen_values(python/aipygame/web.py)에 있다.
  show(json) {
    drawMemory(JSON.parse(json));
  },
};

// Python을 켜는 동안과 켜지 못했을 때의 안내. 켜지 못하면 키 고르기 창을 닫아 안내가 보이게 한다.
const PYTHON_NOTES = {
  "stopped-before": lang.text("page.memory.python_stuck"),
  slow: lang.text("page.memory.python_slow"),
  network: lang.text("page.memory.python_network"),
  unsupported: lang.text("page.memory.python_broken"),
};

function tellPython(kind) {
  if (kind === "ready") {
    $("transfer").hidden = true;
    $("python-note").hidden = true;
    return;
  }
  $("python-text").textContent = PYTHON_NOTES[kind];
  $("python-note").hidden = false;
  if (kind === "network" || kind === "unsupported") {
    $("transfer").hidden = true;
    $("login").close();
  }
}
$("python-retry").onclick = () => location.reload();

const memoryReady = fetchMemory();
if (LOGIN_EDITION) loadRecord(memoryReady);
if (LOGIN_EDITION) startPing();
setupKeyDialog();
// 키 고르기 창을 띄우거나 기본 키로 들어간 뒤에 Python을 켠다. Python을 켜는 동안은 페이지가 바빠서,
// 함께 시작하면 창이 Python보다 늦게 뜨고 그동안 화면이 비어 있을 수 있다.
begin().finally(() => startPython(page, tellPython));
