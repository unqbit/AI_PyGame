// 메모리 페이지의 시작점이다.
//
// 주소의 memory=03에서 고른 메모리를 읽고, 그 메모리 파일 하나만 받아 Python(브라우저 안에서
// 돈다, python.js)에 넘긴다. 설정에서 정한 기본 키가 있으면 그 키와 모델로 바로 시작한다. 없으면
// 대화 입력칸 자리에 버튼 하나가 있고, 기억한 키가 있을 때만 엔진을 싣는 동안 AI 바꾸기 창이
// 맨 앞에 뜬다. 키는 설정 창의 AI 키 탭에서 등록한다. Python이 놀이와 AI 대화를
// 모두 쥐고, 이 파일은 Python, 페이지, AI 제공사 사이에서 문자열을 옮기기만 한다.
// Python과 주고받는 값은 모두 ASCII 문자만 쓴 JSON이라서 한글이 가는 길에 깨지지 않는다.
// 고른 키는 이 페이지의 메모리에만 있다. Python에 넘기지 않고, 제공사 말고는 어디에도
// 보내지 않는다. 페이지를 떠나면 함께 사라진다.
// 키와 모델은 "AI 바꾸기"로만 바뀐다. 바꾸면 Python이 메모리를 처음부터 한다. 설정에서 기본을
// 바꾸거나 쓰던 키를 지워도 하던 대화는 그대로다.
// 윗줄에는 메모리 이름("1-1 복사하기")과 그 앞의 작은 네모가 있다. 네모는 깬 적이 있거나
// 지금 깨면 초록으로 찬다. 처음 통과하면 도장이 찍힌다(stamp.js). 그 바로 아래, 메모리 위에
// 할 일 한 줄이 늘 보인다.
// 아직 차례가 오지 않은 메모리(progress.js)의 주소로 들어오면 보드로 돌려보낸다.
// 깬 로직은 이 브라우저에 사람마다 남기고(records.js), 다시 들어오면 그 로직을 미리 넣는다.
// 앞 메모리에서 얻은 명령의 몸통도 그 기록에서 꺼내 메모리와 함께 Python에 넘긴다.
// 그래서 메모리 파일, 보드 목록, 기록의 주인(로그인 판은 login/owner.js)을 모두 받은 뒤에 넘긴다.
// 로그인 판은 클리어하면 서버에도 낸다(login/record.js). 로그인했으면 열린 동안
// 접속 신호를 보낸다(login/ping.js).

import { apiFormatOf, askAI, describeError, errorKind } from "./ai.js";
import { openGuide } from "./guide.js";
import { clearLog, giveBack, lockChat, openChat, playerMessages, setBusy, show, showTrouble } from "./chat.js";
import { saveDemos } from "./demo-saved.js";
import { setDemos } from "./demo-window.js";
import { defaultPick, haveKeys, openKeyDialog, setupKeyDialog } from "./keydialog.js";
import { startPing } from "./login/ping.js";
import { findOwner } from "./login/owner.js";
import { clearedRecord, startRecord } from "./login/record.js";
import * as modelList from "./modellist.js";
import { loadList, openNumbers } from "./progress.js";
import { clearedIds, earnedBodies, keepRecord, readRecords } from "./records.js";
import { runChip } from "./chip.js";
import { startPython } from "./python.js";
import { stamp } from "./stamp.js";
import { drawScreen, setupScreen } from "./screen/draw.js";
import { blinkRun } from "./screen/player.js";
import { leaveFull } from "./screen/full.js";
import { startFollowing } from "./screen/view.js";
import { openSettings, setupSettings } from "./settings/dialog.js";
import * as lang from "./lang.js";
import { $, phone } from "./util.js";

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

// 고른 메모리의 파일 하나만 받는다. 다른 메모리는 받지 않는다. 받은 메모리를, 받지 못했으면
// null을 돌려준다. 받지 못했을 때만 그 까닭을 바로 Python에 넘긴다.
async function fetchMemory() {
  if (memoryNumber === null) {
    memoryForPython = toPython({ ok: false, error: lang.text("page.memory.no_number") });
    return null;
  }
  try {
    const answer = await fetch(`memories/${memoryNumber}.json`);
    if (!answer.ok) throw new Error(String(answer.status));
    const memory = await answer.json();
    // 게임 직접 만들어보기의 메모리에는 번호와 이름이 없을 수 있다. 없으면 비워 둔다.
    // 할 일은 화면에 따로 두지 않고 대화의 첫 설명서에만 있다.
    $("memory-name").textContent = [memory.place, memory.title].filter(Boolean).join(" ");
    return memory;
  } catch (err) {
    console.warn("loading the memory failed:", err?.message ?? "");
    memoryForPython = toPython({ ok: false, error: lang.text("page.memory.load_error") });
    return null;
  }
}

// 보드 페이지로 간다. 고른 메모리의 칩에 초점을 둔다.
// 한 번만 간다. 두 번 가면 화면이 밀리는 움직임이 중간에 끊긴다.
let wentBack = false;
function goBack() {
  if (wentBack) return;
  wentBack = true;
  location.href = memoryNumber === null ? "board.html" : `board.html?memory=${memoryNumber}`;
}

// 아직 차례가 오지 않은 메모리면 보드로 돌려보내고 true를 돌려준다. cleared는 깬 메모리 id의 집합이다.
function wrongTurn(list, cleared) {
  if (memoryNumber === null || openNumbers(list, cleared).has(memoryNumber)) return false;
  leaving = true;
  location.replace(`board.html?memory=${memoryNumber}`);
  return true;
}

// 윗줄의 작은 네모를 초록으로 채운다. 깬 적이 있거나 지금 깼을 때 부른다. 한 번 채우면 그대로다.
function markCleared() {
  $("memory-mark").classList.add("cleared");
  $("memory-mark").setAttribute("aria-label", lang.text("page.board.cleared"));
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

// Python에 알리는 고른 AI: 제공사, API 형식, 모델, 그 모델이 받는 것(모르면 null). 키와 포트는
// 넣지 않는다.
function aiSettings() {
  return {
    provider: picked.provider,
    api_format: apiFormatOf(picked.provider),
    model: picked.model,
    facts: picked.facts ?? null,
  };
}

// 대화창 머리에 지금 쓰는 키의 이름표와 모델을 보인다.
function showAI() {
  $("ai-name").textContent = picked ? `${picked.name} · ${picked.model}` : "";
}

let keyFromButton = false; // 입력칸 자리의 `AI 등록하기`로 설정 창을 열었는가

function enter(chosen) {
  picked = chosen;
  showAI();
  openChat();
  // 키를 얻으려고 연 설정 창은 키가 생기면 닫아, 바로 이야기할 수 있게 한다.
  if (keyFromButton) $("settings").close();
  keyFromButton = false;
}

function addKey() {
  keyFromButton = true;
  openSettings("keys", true);
}

// 플레이어가 창을 닫으면 버튼으로 연 창이 아니다. 다음에 `설정`으로 연 창은 저절로 닫지 않는다.
$("settings").addEventListener("close", () => {
  keyFromButton = false;
});

// 키가 없다. 문제만 보이고 로직은 비어 있다. 입력칸 자리에 버튼 하나가 있다.
// 기억한 키가 하나도 없으면 버튼은 `AI 등록하기`이고 설정 창의 등록 칸을 연다. 있으면 `AI 고르기`이고
// AI 바꾸기 창을 연다.
async function withoutKey() {
  if (await haveKeys()) lockChat(lang.text("page.chat.pick_ai"), () => openKeyDialog(null, enter));
  else lockChat(lang.text("page.chat.add_key"), addKey);
}

// 대화를 시작했는가: 메시지를 하나라도 썼거나 보낸 메시지가 Python에 가는 중이다.
// 거절되어 입력칸으로 돌아온 메시지는 쓴 것이 아니라서 세지 않는다.
function talked() {
  if (playerMessages.length > 0) return true;
  if (!latest?.limits) return $("log").querySelector(".msg.player") !== null;
  return latest.left < latest.limits.messages;
}

let changing = null; // 바꿀지 묻는 동안 고른 AI

// AI 바꾸기 창에서 골랐다. 지금과 같은 키와 모델이면 아무것도 바꾸지 않는다. 쓰던 키가 없었으면
// 그 키로 대화를 연다. 대화를 시작한 뒤면 처음부터 다시 하는지 먼저 묻는다.
function changeTo(chosen) {
  if (leaving) return;
  if (picked && chosen.id === picked.id && chosen.model === picked.model) return;
  if (!picked) {
    enter(chosen);
    return;
  }
  if (talked()) {
    changing = chosen;
    $("change-ask").showModal();
    return;
  }
  switchTo(chosen);
}

// 다른 AI로 바꾼다. 게임이 돌고 있으면 Python에 알려 메모리를 처음부터 하게 하고, 새 키는
// 그때부터 쓴다(page.switchAI). 게임이 아직 돌지 않으면 바로 쓴다.
function switchTo(chosen) {
  if (engineReady && latest) {
    nextPicked = chosen;
    actions.push({ do: "change_ai" });
  } else {
    picked = chosen;
    showAI();
  }
  openChat();
}

// AI 바꾸기. 기억한 키가 없으면 설정 창의 등록 칸을 연다.
async function askToChange() {
  if (leaving) return;
  if (await haveKeys()) openKeyDialog(picked, changeTo);
  else addKey();
}

// 처음 시작: 기본 키가 있으면 창 없이 그 키와 모델로 시작한다. 없으면 입력칸 자리에 버튼을 두고,
// 기억한 키가 있을 때만 키 고르기 창을 연다.
async function begin() {
  const pick = await defaultPick();
  if (pick) {
    enter(pick);
    return;
  }
  await withoutKey();
  if (await haveKeys()) await openKeyDialog(null, enter);
}

// 설정 창에서 키가 바뀌었다(저장, 지우기, 기본). 키 없이 있던 중이면 기본 키로 대화를 연다.
// 지금 쓰는 키는 이미 풀어 두었으므로, 그 키를 지우거나 기본을 바꿔도 대화는 그대로다.
// 모델을 아직 고르지 않았으면 대화를 열지 않고 `AI 고르기`를 둔다. 키를 얻으려고 연 설정 창은
// 그때도 닫아, 그 버튼으로 모델을 고르게 한다.
window.addEventListener("keys-changed", async () => {
  if (picked || leaving) return;
  const pick = await defaultPick();
  if (pick) {
    enter(pick);
    return;
  }
  await withoutKey();
  if (keyFromButton && (await haveKeys())) $("settings").close();
});

// 로직 탭이나 AI 대화 탭 하나만 보인다. 대화는 지우지 않아서 언제든 오갈 수 있다.
function showTab(name) {
  const logic = name === "logic";
  $("logic-card").hidden = !logic;
  $("chat").hidden = logic;
  $("tab-logic").setAttribute("aria-selected", String(logic));
  $("tab-chat").setAttribute("aria-selected", String(!logic));
  markSeen(logic ? "tab-logic" : "tab-chat");
}

// 좁은 화면에서 안 보고 있는 탭에 새 내용이 왔다. 탭 이름 옆에 작은 초록 표시를 두고, 화면 읽기에도
// 알린다. 탭을 열면 사라진다(markSeen). 넓은 화면은 두 칸이 다 보이니 하지 않는다.
function markNew(tab) {
  const panel = tab === "tab-logic" ? $("logic-card") : $("chat");
  if (!phone.matches || !panel.hidden) return;
  for (const part of $(tab).querySelectorAll(".tab-dot, .reader")) part.hidden = false;
  $("tab-said").textContent = tab === "tab-logic" ? lang.text("page.memory.new_logic") : lang.text("page.memory.new_answer");
}

function markSeen(tab) {
  for (const part of $(tab).querySelectorAll(".tab-dot, .reader")) part.hidden = true;
}

// 판정. 재생이 끝에 닿으면 레지스터 줄 오른쪽에 생긴다. 끝까지 돌고 답이 다르면 `불일치` 한 줄뿐이고
// (화면의 값은 맞았는데 다른 시작값에서 틀렸으면 `다른 시작값에서 불일치`), 어디서 엇나갔는지는 보이지 않는다.
// 실행이 중간에 멈췄으면 작은 X와 `오류`다. 멈춘 줄과 까닭은 로직 쪽에 보인다(drawError).
// 클리어하면 작은 체크, `통과`, 쓴 스텝 수와 메시지 수다. 도장이 오는 동안 체크와 X는 비워 둔다.
// 재생이 닿기 전에는 오류가 날 로직만 미리 알린다. 불일치는 미리 알리지 않는다.
function drawVerdict(state) {
  const verdict = $("verdict");
  verdict.className = state.verdict ?? "";
  verdict.classList.toggle("stamping", stamping);
  verdict.replaceChildren();
  // 오류가 나는 로직이면 재생이 닿기 전부터 빨간 글 한 줄("13번째 줄에서 오류")을 둔다.
  // 자세한 까닭과 도장은 재생이 거기 닿은 뒤다.
  if (!state.verdict && state.warning) {
    verdict.className = "warning";
    const warning = document.createElement("span");
    warning.textContent = state.warning;
    verdict.append(warning);
    return;
  }
  if (!state.verdict) return;
  const word = document.createElement("b");
  if (state.verdict === "error") {
    word.textContent = lang.text("page.memory.error");
    verdict.append(drawMark("cross", "M8 8l8 8M16 8l-8 8"), word);
    return;
  }
  if (state.verdict === "mismatch") {
    word.textContent = state.other ? lang.text("page.memory.wrong_other") : lang.text("page.memory.wrong");
    verdict.append(word);
    return;
  }
  word.textContent = lang.text("page.memory.right");
  const counts = document.createElement("span");
  counts.className = "counts";
  counts.textContent = lang.text("page.memory.counts", { steps: state.steps, used: state.used });
  verdict.append(drawMark("check", "M6.5 12.5l3.5 3.5 7.5-8"), word, counts);
}

// 판정의 작은 표시. 동그라미 안의 흰 선이다: 클리어는 초록 체크(check), 오류는 빨간 X(cross).
function drawMark(kind, line) {
  const SVG = "http://www.w3.org/2000/svg";
  const picture = document.createElementNS(SVG, "svg");
  picture.setAttribute("class", kind);
  picture.setAttribute("viewBox", "0 0 24 24");
  picture.setAttribute("aria-hidden", "true");
  const circle = document.createElementNS(SVG, "circle");
  circle.setAttribute("cx", "12");
  circle.setAttribute("cy", "12");
  circle.setAttribute("r", "12");
  const mark = document.createElementNS(SVG, "path");
  mark.setAttribute("d", line);
  picture.append(circle, mark);
  return picture;
}

// 실행이 중간에 멈췄으면 로직 아래에 까닭과 다시 하기를 보인다. 다시 하기를 누르지 않고
// AI와 이어서 고쳐도 된다.
function drawError(state) {
  $("error-part").hidden = !state.error;
  $("error-text").textContent = state.error?.text ?? "";
}

// 입력 칸 옆에 지금 쓴 메시지의 UTF-8 바이트 수와 상한을 보인다. 넘으면 붉게 보인다.
// 보내기 전에 막는 것은 Python(check_message)이고, 이것은 보여 주기만 한다.
function drawBytes() {
  const most = latest?.message_bytes;
  $("bytes").hidden = !most;
  if (!most) return;
  const used = new TextEncoder().encode($("message").value.trim()).length;
  $("bytes").textContent = lang.text("page.memory.bytes", { used, most });
  $("bytes").classList.toggle("over", used > most);
}
$("message").addEventListener("input", drawBytes);

// 로직 줄의 글을 이어 붙인다. 로직이 바뀌었는지 알아볼 때 쓴다.
const logicText = (state) => (state?.logic ?? []).map((line) => line.text).join("\n");

// Python이 보낸 화면 상태를 그린다. 재생을 시작하면 로직 탭을 열고,
// 재생이 끝나 불일치면 AI 대화 탭으로 돌아간다. 로직이 새로 바뀌면 ▶가 한 번 반짝인다.
function drawMemory(state) {
  const before = latest;
  latest = state;
  $("limits").textContent = lang.text("page.memory.limits", {
    left: state.left,
    messages: state.limits.messages,
  });
  drawBytes();
  $("retry").disabled = false;
  const firstPass = state.verdict === "match" && before?.verdict !== "match" && !stamped;
  if (firstPass) startStamp();
  // 재생이나 ▶로 앞으로 가다 실행이 멈춘 자리에 닿으면 오류 도장이 찍힌다.
  const reachedError = state.verdict === "error" && before && before.verdict !== "error";
  if (reachedError && state.position > before.position) startErrorStamp();
  drawVerdict(state);
  drawError(state);
  // 재생 막대에는 시간 글("0:12 / 1:26")이 보인다. 게임 직접 만들어보기의 단계처럼 시간이 없으면 스텝 글이다.
  const stepText = lang.text("page.memory.step", { step: state.step, steps: state.steps });
  drawScreen({ ...state, count: state.time ?? stepText, stepText, canRun: true });
  const wasPlaying = before?.playing ?? false;
  if (state.playing && !wasPlaying) showTab("logic");
  if (wasPlaying && !state.playing && state.verdict === "mismatch") showTab("chat");
  if (state.logic.length > 0 && logicText(state) !== logicText(before)) {
    blinkRun();
    markNew("tab-logic");
  }
  drawRealRun(state);
  // 도장이 오는 동안에는 제목 앞 네모를 그대로 두고, 도장이 작은 체크가 될 때 채운다.
  if (state.cleared && !stamping) markCleared();
  if (state.record) saveRecord(state);
}

let owner = null; // 이 브라우저의 기록의 주인. "guest"이거나 회원 번호
let memoryInfo = null; // 받아 온 메모리
let lastSaved = null; // 마지막으로 남긴 펼친 로직. 같은 클리어를 다시 남기지 않는다

// 새 로직을 클리어했다. 이 브라우저에 남기고(더 나을 때만), 로그인 판은 서버에도 낸다.
function saveRecord(state) {
  if (!owner || !memoryInfo) return;
  const text = state.record.lines.join("\n");
  if (text === lastSaved) return;
  lastSaved = text;
  const record = {
    logic: state.lines,
    lines: state.record.lines,
    steps: state.record.steps,
    questions: state.used,
    version: memoryInfo.version,
  };
  keepRecord(owner, memoryInfo.id, record);
  if (LOGIN_EDITION) clearedRecord(record);
}

let stamped = false; // 이 페이지에서 도장을 찍었는가. 처음 통과할 때만 찍는다
let stamping = false; // 도장이 찍혀 작은 체크로 오는 중인가

// 처음 통과했다. 도장을 찍고, 끝나면 판정의 체크를 보이고 제목 앞 네모를 채운다.
function startStamp() {
  stamped = true;
  stamping = true;
  stamp(lang.text("page.memory.right"), () => document.querySelector("#verdict .check")).finally(() => {
    stamping = false;
    $("verdict").classList.remove("stamping");
    if (latest?.cleared) markCleared();
  });
}

// 실행이 중간에 멈췄다. 빨간 X 도장을 찍고, 끝나면 판정의 작은 X를 보인다.
function startErrorStamp() {
  stamping = true;
  stamp(lang.text("page.memory.error"), () => document.querySelector("#verdict .cross"), "error").finally(() => {
    stamping = false;
    $("verdict").classList.remove("stamping");
  });
}

// 수 하나를 10 미만이면 소수 한 자리로, 그 위면 쉼표를 찍은 정수로 적는다.
function amount(value) {
  if (Math.round(value * 10) < 100) return value.toFixed(1);
  return Math.round(value).toLocaleString("en-US");
}

// 칩에서 한 번 돌린 시간. 5.5ns, 1,234ns 꼴이고 1,000,000ns부터는 ms다(1.2ms, 35ms).
function realTime(ns) {
  if (Math.round(ns) < 1e6) return `${amount(ns)}ns`;
  return `${amount(ns / 1e6)}ms`;
}

// 클리어하면 `칩에서 실행`을 보인다. 누르면 그 아래에 한 번 돌린 시간만 보인다.
function drawRealRun(state) {
  $("real-run-part").hidden = !state.cleared;
  const time = state.real_ns === null ? "" : realTime(state.real_ns);
  const shownNow = time !== "" && $("real-time").hidden;
  $("real-time").hidden = time === "";
  $("real-time").querySelector("b").textContent = time;
  // 시간이 로직 아래에 새로 나오면 보이는 자리로 내린다. 없으면 로직이 길 때 시간이 가려진다.
  if (shownNow) $("real-time").scrollIntoView({ block: "nearest" });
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
  newValues: () => actions.push({ do: "new_values" }),
  speed: () => {
    const next = latest.speeds[(latest.speeds.indexOf(latest.speed) + 1) % latest.speeds.length];
    actions.push({ do: "speed", value: next });
  },
});
$("tab-logic").onclick = () => showTab("logic");
$("tab-chat").onclick = () => showTab("chat");
$("retry").onclick = () => actions.push({ do: "retry" });
$("error-retry").onclick = () => actions.push({ do: "retry" });
$("real-run").onclick = () => actions.push({ do: "real_run" });
$("resend").onclick = () => {
  showTrouble([]);
  actions.push({ do: "resend" });
};
// AI 바꾸기. 키 고르기 창에서 다른 AI를 고르면 메모리를 처음부터 다시 한다.
$("change-ai").onclick = askToChange;
$("trouble-change").onclick = askToChange;
// 대화를 시작한 뒤에 AI를 바꾸면 먼저 묻는다. 바꾸기를 눌러야만 바꾼다.
$("change-no").onclick = () => $("change-ask").close();
$("change-ask").onclose = () => {
  changing = null;
};
$("change-yes").onclick = () => {
  const chosen = changing;
  $("change-ask").close();
  if (chosen && !leaving) switchTo(chosen);
};
// 윗줄의 화살표(보드로)는 먼저 묻는다. 예라고 해야만 메모리를 그만두고 나간다.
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
    if (speaker === "ai" || speaker === "system" || speaker === "warning") markNew("tab-chat");
  },
  // 설명서의 명령 이름을 누르면 뜰 움직임. 얻은 명령의 것은 명령 페이지가 보이도록 남긴다.
  demos(json) {
    const given = JSON.parse(json);
    setDemos(given);
    saveDemos(memoryInfo?.earned ?? {}, given.commands);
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
  // 칩에서 실행: 받은 모듈을 돌려 시간과 끝난 칸을 동작으로 돌려준다. 켜지 못하면 시간을
  // 0으로 보내 Python이 거절하게 한다.
  runChip(json) {
    const { number, code, size } = JSON.parse(json);
    runChip(code, size)
      .then(({ ns, cells }) => actions.push({ do: "chip_done", number, ns, cells }))
      .catch(() => actions.push({ do: "chip_done", number, ns: 0, cells: [] }));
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

// 메모리 파일, 보드 목록, 기록의 주인을 받고 메모리를 Python에 넘긴다. 차례가 아니면 보드로 간다.
// 이 메모리에 남긴 로직이 있으면 미리 넣는다. 보드 목록을 받지 못하면 얻은 명령 없이 연다.
async function prepare() {
  const who = LOGIN_EDITION ? findOwner() : Promise.resolve({ owner: "guest" });
  const [memory, list, found] = await Promise.all([fetchMemory(), loadList(), who]);
  if (!memory) return;
  owner = found.owner;
  const records = readRecords(owner);
  const cleared = clearedIds(owner);
  if (list && wrongTurn(list, cleared)) return;
  memory.earned = list ? earnedBodies(list, records, memoryNumber) : {};
  memoryInfo = memory;
  memoryForPython = toPython({ ok: true, memory });
  if (cleared.has(memory.id)) markCleared();
  const mine = records[memory.id];
  // 로직에 쓸 수 없게 된 얻은 명령이 있으면 Python이 기본 명령으로 펼친 줄(expanded)을 넣는다
  if (mine?.version === memory.version) actions.push({ do: "record", lines: mine.logic, expanded: mine.lines });
  if (LOGIN_EDITION && list) startRecord(memory, memoryNumber, list, found);
}

prepare();
if (LOGIN_EDITION) startPing();
setupKeyDialog();
setupSettings(modelList);
// 키 고르기 창을 띄우거나 기본 키로 들어간 뒤에 Python을 켠다. Python을 켜는 동안은 페이지가 바빠서,
// 함께 시작하면 창이 Python보다 늦게 뜨고 그동안 화면이 비어 있을 수 있다.
// 처음 안내가 뜨면 안내를 보는 동안 Python을 켜고, 안내가 닫힌 뒤에 키를 고른다. 두 창이 겹치지 않는다.
if (openGuide(begin)) startPython(page, tellPython);
else begin().finally(() => startPython(page, tellPython));
