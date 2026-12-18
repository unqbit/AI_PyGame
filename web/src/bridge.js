// 게임의 브라우저 쪽이다. 로그인 창, 대화창, AI 제공사에 요청 보내기,
// 메모리 게임의 판과 재생 버튼을 맡는다.
//
// Python(WebAssembly에서 돈다)이 요청 본문을 모두 만들고 응답을 모두 읽는다.
// 이 파일은 Python, 페이지, 제공사의 공식 SDK 사이에서 문자열을 옮기기만 한다.
// Python과 주고받는 값은 모두 ASCII 문자만 쓴 JSON이라서 한글이 가는 길에 깨지지 않는다.
// API 키는 이 모듈의 메모리에서 쓴다. Python에 넘기지 않고, 제공사 말고는 어디에도
// 보내지 않는다. 플레이어가 "이 기기에 기억하기"를 켤 때만 암호화해서 IndexedDB에
// 저장한다. 원래 키 글자는 어디에도 저장하지 않는다.

import Anthropic from "@anthropic-ai/sdk";
// 제공사마다의 주소다. 빌드는 페이지가 이 주소에만 연결하게 한다.
import AI_HOSTS from "../ai-hosts.json";

const $ = (id) => document.getElementById(id);

let apiKey = null;
let settings = null;
const playerMessages = [];
let response = null;
const practiceCommands = [];

// 제공사마다 보내는 함수가 하나씩 있다. 요청 본문을 받아 응답 객체를 돌려준다.
const senders = {
  anthropic: async (body) => {
    const client = new Anthropic({ apiKey, baseURL: AI_HOSTS.anthropic, dangerouslyAllowBrowser: true });
    return client.beta.messages.create(body);
  },
};

function describeError(err) {
  if (err instanceof Anthropic.AuthenticationError) return "API 키가 거절됐어요.";
  if (err instanceof Anthropic.PermissionDeniedError) return "이 API 키로는 그 모델을 쓸 수 없어요.";
  if (err instanceof Anthropic.RateLimitError) return "요청이 너무 잦아요. 잠시 뒤 다시 보내 주세요.";
  if (err instanceof Anthropic.APIConnectionError) return "AI 서비스에 닿지 못했어요.";
  if (err instanceof Anthropic.APIError) return `AI 서비스가 오류를 돌려줬어요 (${err.status}).`;
  return "AI와 이야기하다 문제가 생겼어요.";
}

// ASCII가 아닌 UTF-16 단위를 모두 \uXXXX로 적은 JSON을 만든다. surrogate pair는
// escape 두 개로 남고, JSON decoder가 다시 한 글자로 합친다.
function toPython(value) {
  return JSON.stringify(value).replace(
    /[\u007f-\uffff]/g,
    (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
  );
}

const SPEAKERS = { ai: "AI", player: "나", system: "알림", hint: "알림" };
let freshTimer = null;

function show(speaker, text) {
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

function setBusy(busy) {
  $("chat").classList.toggle("busy", busy);
  // 키가 없으면 대화창은 잠긴 채로 둔다.
  if (!apiKey) return;
  // disabled 대신 readOnly로 막는다. 그래야 AI가 답하는 동안 휴대폰 키보드가 닫히지 않는다.
  $("message").disabled = false;
  $("message").readOnly = busy;
  $("send").disabled = busy;
  // 휴대폰에서 focus하면 키보드가 판을 가리므로, 플레이어가 직접 입력칸을 누르게 둔다.
  if (!busy && !phone.matches) $("message").focus();
}

// 키를 들고 게임에 들어간다. 키는 이 모듈의 변수에만 둔다.
function enterWithKey(key, provider) {
  apiKey = key;
  $("key").value = "";
  settings = { provider, model: $("model").value };
  $("login").close();
  $("key-problem").textContent = "";
  document.body.classList.remove("no-key");
  $("message").placeholder = "AI에게 어떻게 풀지 말해 주세요";
  setBusy(false);
}

// 들어가기를 누르면 부른다. 고른 기억한 키가 있으면 그 키로, 없으면 키 칸의 키로 들어간다.
async function start(event) {
  event.preventDefault();
  if (chosenId !== null) {
    await startWithSavedKey();
    return;
  }
  const key = $("key").value.trim();
  if (!key) return;
  const provider = $("provider").value;
  let saveProblem = "";
  // 기억하기를 껐으면 이미 기억한 키는 건드리지 않고, 이 키는 저장하지 않는다.
  if ($("remember").checked) {
    try {
      await saveKey($("key-name").value, provider, key);
    } catch (err) {
      console.warn("saving the key failed:", err?.name ?? "");
      saveProblem = "이 브라우저에서는 키를 기억하지 못했어요. 이번에는 이 탭에서만 써요.";
    }
  }
  $("remember").checked = false;
  $("key-name").value = "";
  showRemember();
  await drawSavedKeys();
  enterWithKey(key, provider);
  if (saveProblem) show("system", saveProblem);
}

// 이 버튼은 칸을 채우기만 한다. 들어가기는 플레이어가 직접 누른다.
async function pasteKey() {
  $("key-problem").textContent = "";
  try {
    $("key").value = (await navigator.clipboard.readText()).trim();
    if (chosenId !== null) unchooseSavedKey();
  } catch {
    $("key-problem").textContent = "브라우저가 붙여 넣기를 막았어요. 키 칸에 직접 붙여 넣어 주세요.";
    $("key").focus();
  }
}

// ---- 키 기억하기 ----
// 브라우저가 만든 AES-GCM 열쇠(밖으로 꺼낼 수 없다)를 IndexedDB에 두고, 그 열쇠로
// 키를 암호화해 같은 곳에 저장한다. 키를 쓸 때만 풀어서 이 모듈의 변수에 둔다.
// 이름표와 제공사는 잠그지 않는다. 화면에는 이름표와 제공사만 보이고, 키는 끝자리도
// 보이지 않는다.

const KEY_DB = "aipygame-keys";
let chosenId = null; // 목록에서 고른 기억한 키. 없으면 null
const PROVIDER_NAMES = { anthropic: "Anthropic" };

// IndexedDB 요청 하나가 끝나기를 기다린다.
function finished(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

// 저장소를 연다. 처음이면 "lock"(열쇠 하나)과 "keys"(잠근 키들) 두 칸을 만든다.
function openKeyStore() {
  const request = indexedDB.open(KEY_DB, 1);
  request.onupgradeneeded = () => {
    request.result.createObjectStore("lock");
    request.result.createObjectStore("keys", { keyPath: "id", autoIncrement: true });
  };
  return finished(request);
}

// 저장소의 한 칸에 요청 하나를 보내고 결과를 돌려준다.
async function inStore(name, mode, use) {
  const db = await openKeyStore();
  try {
    return await finished(use(db.transaction(name, mode).objectStore(name)));
  } finally {
    db.close();
  }
}

// 잠그는 열쇠. 없으면 새로 만든다. extractable이 false라서 스크립트도 열쇠 값을 꺼내지 못한다.
async function lockKey() {
  const saved = await inStore("lock", "readonly", (store) => store.get("main"));
  if (saved) return saved;
  const made = await crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, [
    "encrypt",
    "decrypt",
  ]);
  await inStore("lock", "readwrite", (store) => store.put(made, "main"));
  return made;
}

// 이름표가 비었으면 "Anthropic 키 1"처럼 아직 없는 이름을 붙인다.
async function nameFor(name, provider) {
  const wanted = name.trim().slice(0, 40);
  if (wanted) return wanted;
  const names = (await savedKeys()).map((saved) => saved.name);
  let number = 1;
  while (names.includes(`${PROVIDER_NAMES[provider]} 키 ${number}`)) number += 1;
  return `${PROVIDER_NAMES[provider]} 키 ${number}`;
}

async function saveKey(name, provider, key) {
  const lock = await lockKey();
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const data = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, lock, new TextEncoder().encode(key));
  const record = { name: await nameFor(name, provider), provider, iv, data };
  await inStore("keys", "readwrite", (store) => store.add(record));
}

// 저장한 키의 이름표와 제공사만 돌려준다. 잠근 키는 꺼내지 않는다.
async function savedKeys() {
  // 저장소가 없으면 열지 않는다. 열기만 해도 빈 저장소가 생긴다.
  const stores = await indexedDB.databases();
  if (!stores.some((store) => store.name === KEY_DB)) return [];
  const all = await inStore("keys", "readonly", (store) => store.getAll());
  return all.map(({ id, name, provider }) => ({ id, name, provider }));
}

// 저장한 키 하나를 풀어서 돌려준다.
async function openKey(id) {
  const record = await inStore("keys", "readonly", (store) => store.get(id));
  const lock = await lockKey();
  const plain = await crypto.subtle.decrypt({ name: "AES-GCM", iv: record.iv }, lock, record.data);
  return { key: new TextDecoder().decode(plain), provider: record.provider };
}

// 키 하나를 지운다. 남은 키가 없으면 열쇠까지 지운다.
async function deleteKey(id) {
  await inStore("keys", "readwrite", (store) => store.delete(id));
  const left = await inStore("keys", "readonly", (store) => store.count());
  if (left === 0) await deleteAllKeys();
}

// 열쇠까지 통째로 지운다.
function deleteAllKeys() {
  return finished(indexedDB.deleteDatabase(KEY_DB));
}

// 키 입력 창에 저장한 키 목록을 그린다. 없으면 목록을 숨긴다.
async function drawSavedKeys() {
  let list = [];
  try {
    list = await savedKeys();
  } catch (err) {
    console.warn("reading saved keys failed:", err?.name ?? "");
  }
  const rows = list.map((saved) => {
    const row = document.createElement("li");
    const name = document.createElement("span");
    name.className = "saved-name";
    name.textContent = saved.name;
    const provider = document.createElement("span");
    provider.className = "saved-provider";
    provider.textContent = PROVIDER_NAMES[saved.provider] ?? saved.provider;
    const use = document.createElement("button");
    use.type = "button";
    use.textContent = "고르기";
    use.setAttribute("aria-pressed", String(saved.id === chosenId));
    use.onclick = () => chooseSavedKey(saved);
    row.classList.toggle("chosen", saved.id === chosenId);
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "plain";
    remove.textContent = "지우기";
    remove.setAttribute("aria-label", `${saved.name} 지우기`);
    remove.onclick = async () => {
      await deleteKey(saved.id);
      await drawSavedKeys();
    };
    row.append(name, provider, use, remove);
    return row;
  });
  $("saved-list").replaceChildren(...rows);
  $("saved").hidden = rows.length === 0;
  // 고른 키가 지워졌으면 고르기를 푼다.
  if (chosenId !== null && !list.some((saved) => saved.id === chosenId)) unchooseSavedKey();
}

// 기억한 키를 고른다. 키 칸은 비우고, 기억하기는 켠 채로 보인다. 들어가기는 플레이어가 누른다.
function chooseSavedKey(saved) {
  chosenId = saved.id;
  $("key").value = "";
  $("key").required = false;
  $("remember").checked = true;
  $("chosen-note").textContent = `고른 키: ${saved.name}`;
  $("chosen-note").hidden = false;
  showRemember();
  drawSavedKeys();
}

function unchooseSavedKey() {
  chosenId = null;
  $("key").required = true;
  $("remember").checked = false;
  $("chosen-note").hidden = true;
  showRemember();
  for (const row of $("saved-list").children) row.classList.remove("chosen");
  for (const button of $("saved-list").querySelectorAll("[aria-pressed]")) {
    button.setAttribute("aria-pressed", "false");
  }
}

// 고른 기억한 키를 풀어서 들어간다. 기억하기를 껐으면 이 탭에서만 쓰고 저장소에서는 지운다.
async function startWithSavedKey() {
  $("key-problem").textContent = "";
  let opened;
  try {
    opened = await openKey(chosenId);
  } catch (err) {
    console.warn("opening a saved key failed:", err?.name ?? "");
    $("key-problem").textContent = "저장한 키를 풀지 못했어요. 지우고 다시 넣어 주세요.";
    return;
  }
  let forgetProblem = "";
  if (!$("remember").checked) {
    try {
      await deleteKey(chosenId);
    } catch (err) {
      console.warn("forgetting the key failed:", err?.name ?? "");
      forgetProblem = "기억한 키를 지우지 못했어요. 다음에 들어올 때 목록에서 지워 주세요.";
    }
  }
  unchooseSavedKey();
  await drawSavedKeys();
  // 그 키의 제공사 모델 목록으로 바꾼다. 고른 모델이 그 목록에 있으면 그대로 둔다.
  if ($("provider").value !== opened.provider) {
    $("provider").value = opened.provider;
    $("provider").onchange();
  }
  enterWithKey(opened.key, opened.provider);
  if (forgetProblem) show("system", forgetProblem);
}

// "이 기기에 기억하기"를 켰을 때만 이름표 칸과 안내를 보인다.
// 기억한 키를 골랐으면 이름표는 이미 있으므로 이름표 칸은 숨긴다.
function showRemember() {
  $("remember-more").hidden = !$("remember").checked;
  $("name-part").hidden = chosenId !== null;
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

// ---- 메모리 게임 ----
// 놀이는 Python이 쥐고, 로직을 실행하고 판정한다. 이 코드는 Python이 보낸 것
// (SVG 그림 하나로 된 메모리 판, 로직, 재생)을 그리고, 플레이어의 클릭을
// 명령으로 쌓아 두기만 한다.

const SVG = "http://www.w3.org/2000/svg";
const CELL = 52; // 배율 1에서 칸 하나의 너비와 높이
const HEAD = 28; // 칸 위에 열 머리글을 적을 자리
const LABEL = 44; // 칸 왼쪽에 행 이름과 결과/목표를 적을 자리
const PER_ROW = 16;
const CORNER = 14; // 커서 모서리 꺾쇠의 팔 길이
const GAP = 5; // 판 오른쪽과 아래의 여백. 없으면 그쪽에서 커서가 잘린다
const ROWS_GAP = 30; // 메모리와 결과 줄 사이 간격
const phone = window.matchMedia("(max-width: 900px)");

let latest = null; // Python이 마지막으로 보낸 상태
let board = null; // 화면이 보여 주는 것. 그 상태, 또는 그것으로 만든 고르기 화면

const hex = (number) => number.toString(16).toUpperCase().padStart(2, "0");
const command = (body) => practiceCommands.push(body);

function svg(name, attributes, text) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

// 배율 1에서 판 위 모든 것의 자리를 정한다. 결과 줄과 목표 줄은 메모리 아래에
// 있고, 목표 칸은 저마다 자기 열 아래에 놓인다.
function layout(state) {
  const columns = Math.min(state.cells.length, PER_ROW);
  const rows = Math.ceil(state.cells.length / PER_ROW);
  const resultY = HEAD + rows * CELL + ROWS_GAP;
  const answerY = resultY + CELL + 8;
  const bottom = state.answers.length > 0 ? answerY + CELL : HEAD + rows * CELL;
  const under = [];
  for (const address of state.answers) {
    let column = address % PER_ROW;
    while (under.includes(column)) column = (column + 1) % columns;
    under.push(column);
  }
  return { columns, rows, resultY, answerY, under, width: LABEL + columns * CELL + GAP, height: bottom + GAP };
}

// 메모리 칸의 왼쪽 위 모서리를 돌려준다.
function corner(address) {
  return { x: LABEL + (address % PER_ROW) * CELL, y: HEAD + Math.floor(address / PER_ROW) * CELL };
}

// 가운데에 값이 있는 상자를 그린다. 상자는 모두 이 함수로 그린다.
function drawBox(x, y, value, kinds) {
  const group = svg("g", { class: ["cell", ...kinds].join(" ") });
  if (value === 0) group.classList.add("zero");
  group.append(svg("rect", { class: "box", x, y, width: CELL, height: CELL }));
  group.append(
    svg(
      "text",
      { class: "value", x: x + CELL / 2, y: y + CELL / 2, "text-anchor": "middle", "dominant-baseline": "central" },
      String(value),
    ),
  );
  return group;
}

function label(x, y, text, kind) {
  return svg("text", { class: kind, x, y, "text-anchor": "end", "dominant-baseline": "central" }, text);
}

// 커서를 그린다. 칸의 네 모서리에 꺾쇠만 그려서, 맞은 결과 칸의 테두리와
// 헷갈리지 않게 한다.
function drawCursor(x, y) {
  const right = x + CELL;
  const bottom = y + CELL;
  const corners = [
    `M${x} ${y + CORNER}V${y}H${x + CORNER}`,
    `M${right - CORNER} ${y}H${right}V${y + CORNER}`,
    `M${right} ${bottom - CORNER}V${bottom}H${right - CORNER}`,
    `M${x + CORNER} ${bottom}H${x}V${bottom - CORNER}`,
  ];
  return svg("path", { id: "cursor", d: corners.join("") });
}

function drawMemory(state) {
  const place = layout(state);
  const parts = [];
  for (let column = 0; column < place.columns; column++) {
    const x = LABEL + column * CELL + CELL / 2;
    parts.push(svg("text", { class: "head", x, y: HEAD / 2 - 2, "text-anchor": "middle", "dominant-baseline": "central" }, column.toString(16).toUpperCase()));
  }
  for (let row = 0; row < place.rows; row++) {
    parts.push(label(LABEL - 10, HEAD + row * CELL + CELL / 2, hex(row * PER_ROW), "head"));
  }
  // 쓰기가 거절되면 그 칸에서 멈추고, 그 칸이 빨개진다.
  const stopped = state.error && state.cursor !== null ? state.cursor : null;
  for (let address = 0; address < state.cells.length; address++) {
    const kinds = [];
    if (state.readonly.includes(address)) kinds.push("readonly");
    if (address === stopped) kinds.push("stopped");
    if (address === state.cursor) kinds.push("pointed");
    const { x, y } = corner(address);
    const cell = drawBox(x, y, state.cells[address], kinds);
    cell.dataset.address = hex(address);
    parts.push(cell);
  }
  // 결과 줄은 목표 칸의 지금 값을 위에 주소를 달아 보여 주고,
  // 목표 줄은 그 칸이 되어야 할 값을 보여 준다.
  if (state.answers.length > 0) {
    parts.push(label(LABEL - 10, place.resultY + CELL / 2, "결과", "label"));
    parts.push(label(LABEL - 10, place.answerY + CELL / 2, "목표", "label"));
  }
  state.answers.forEach((address, index) => {
    const x = LABEL + place.under[index] * CELL;
    const where = { class: "head address", x: x + CELL / 2, y: place.resultY - 9, "text-anchor": "middle" };
    parts.push(svg("text", where, hex(address)));
    const value = state.cells[address];
    const kinds = ["result"];
    if (state.verdict) kinds.push(value === state.goal[index] ? "match" : "miss");
    parts.push(drawBox(x, place.resultY, value, kinds));
    parts.push(drawBox(x, place.answerY, state.goal[index], ["goal"]));
  });
  if (state.cursor !== null) {
    const { x, y } = corner(state.cursor);
    parts.push(drawCursor(x, y));
  }
  $("memory").setAttribute("viewBox", `0 0 ${place.width} ${place.height}`);
  $("memory").replaceChildren(...parts);
  sizeBoard();
}

// ---- 고르기 화면 ----
// 대화창만 뺀 게임 화면이다. 같은 판, 커서, 자막, 재생 막대, 목록을 실행 대신
// 단계 목록으로 그린다. 첫 단계는 00 칸에 있고, 칸마다 자기 번호를 보여 준다.
// 단계가 없는 번호나 시작할 수 없는 단계는 읽기 전용 칸처럼 회색이다.
// 여기서는 아무것도 바꿀 수 없다. 칸, 줄, 재생 막대는 커서만 옮기고,
// ▶는 커서 아래 단계가 열려 있으면 그 단계로 들어간다.

const STAGE_ROW = 8; // 판은 한 줄을 이만큼의 칸으로 꽉 채운다
let chosen = null; // 커서가 있는 단계. null이면 마지막으로 성공한 단계에 둔다

const selecting = () => document.body.classList.contains("selecting");

// 고르기 화면을 게임 상태 모양으로 만든다. 그래서 같은 코드가 둘 다 그린다.
function selectState(state) {
  const stages = state.stages;
  if (chosen === null) chosen = state.lastCleared ?? 0;
  const count = Math.ceil(stages.length / STAGE_ROW) * STAGE_ROW;
  const cells = [];
  const gray = [];
  for (let address = 0; address < count; address++) {
    const stage = stages[address];
    cells.push(hex(address));
    if (!stage || !stage.open) gray.push(address);
  }
  const logic = stages.map((stage) => {
    let note = "";
    if (!stage.open) note = "잠김";
    else if (stage.cleared) note = "성공";
    return { number: stage.number, text: stage.title, note };
  });
  return {
    ...state,
    cells,
    readonly: gray,
    answers: [],
    goal: [],
    cursor: chosen,
    held: null,
    logic,
    line: chosen,
    position: chosen,
    total: stages.length - 1,
    stop: "",
    error: false,
    playing: false,
    verdict: null,
    message: "",
  };
}

// 단계가 있는 칸은 누를 수 있고, 성공한 단계는 번호가 초록색이다.
function markStages(stages) {
  const cells = $("memory").querySelectorAll("g[data-address]");
  stages.forEach((stage, index) => {
    cells[index].classList.add("choosable");
    cells[index].classList.toggle("cleared", stage.cleared);
    cells[index].onclick = () => choose(index);
  });
}

// 커서를 단계로 옮긴다. 판의 끝을 넘어가지 않는다.
function choose(index) {
  chosen = clamp(index, 0, latest.stages.length - 1);
  renderPractice(latest);
}

function showSelect(on) {
  document.body.classList.toggle("selecting", on);
  if (on) chosen = null;
  // 두 화면은 판 높이가 달라서, 끌어서 바꾼 높이는 그 화면에만 둔다.
  screenHeight = null;
  leaveFull();
  resetView();
  if (latest) renderPractice(latest);
  placeChat(null);
}

// ▶는 단계를 처음부터 시작한다.
function enterStage() {
  if (!latest.stages[chosen].open) return;
  command({ do: "stage", index: chosen });
  showSelect(false);
}

// 포기는 먼저 묻는다. 예라고 해야만 단계를 포기하고 고르기 화면으로 돌아간다.
$("back-select").onclick = () => $("give-up").showModal();
$("give-up-no").onclick = () => $("give-up").close();
$("give-up-yes").onclick = () => {
  $("give-up").close();
  command({ do: "stop" });
  showSelect(true);
};

// 시작할 수 없는 단계 옆에 그리는 작은 자물쇠.
function drawLock() {
  const lock = svg("svg", { class: "lock", viewBox: "0 0 24 24", "aria-hidden": "true" });
  lock.append(svg("path", { d: "M5 10h14v11H5z" }));
  lock.append(svg("path", { class: "ring", d: "M8 10V7a4 4 0 0 1 8 0v3" }));
  return lock;
}

// 로직 한 줄. 번호, 글, 그 줄이 걸린 스텝을 보여 준다. 누르면 그 줄 바로 앞으로 간다.
function drawLine(line, index, state) {
  const item = document.createElement("li");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "line";
  const number = document.createElement("span");
  number.className = "num";
  number.textContent = line.number ?? index + 1;
  const range = document.createElement("span");
  range.className = "range";
  if (line.note !== undefined) range.textContent = line.note;
  else if (line.from === null) range.textContent = "실행 안 됨";
  else if (line.from === line.to) range.textContent = `스텝 ${line.from}`;
  else range.textContent = `스텝 ${line.from}~${line.to}`;
  button.append(number, line.text, range);
  if (line.note === "잠김") {
    button.classList.add("locked");
    range.prepend(drawLock());
  }
  button.onclick = () => (selecting() ? choose(index) : command({ do: "line", index }));
  if (index === state.line) item.classList.add(state.error ? "stopped" : "current");
  item.append(button);
  return item;
}

// 로직 목록 안에서 실행 중인 줄이 보이게 스크롤한다.
function showCurrentLine() {
  const item = $("logic").querySelector("li.current, li.stopped");
  if (!item) return;
  const list = $("logic-card");
  const top = item.offsetTop - list.offsetTop;
  if (top < list.scrollTop || top + item.offsetHeight > list.scrollTop + list.clientHeight) {
    list.scrollTop = top - (list.clientHeight - item.offsetHeight) / 2;
  }
}

function renderPractice(sent) {
  latest = sent;
  const state = selecting() ? selectState(sent) : sent;
  board = state;
  $("stage-name").textContent = state.title;
  const limited = state.limits !== null;
  $("limits").textContent = limited ? `남은 메시지 ${state.left} / ${state.limits.messages} · 메시지당 ${state.limits.tokens}토큰` : "제한 없음";
  $("left").textContent = limited ? `메시지 ${state.left}/${state.limits.messages} · ${state.limits.tokens}토큰` : "제한 없음";
  drawMemory(state);
  if (selecting()) markStages(state.stages);
  $("logic-title").textContent = selecting() ? "단계" : "로직";
  $("logic-note").textContent = selecting() ? "고르고 ▶를 누르면 시작" : "AI가 적음 · 줄을 누르면 그 줄 직전으로";
  $("run").setAttribute("aria-label", selecting() ? "들어가기" : "실행");
  $("logic").replaceChildren(...state.logic.map((line, index) => drawLine(line, index, state)));
  $("no-logic").hidden = state.logic.length > 0;
  $("seek").max = state.total;
  $("seek").value = state.position;
  $("step").textContent = progressText(state);
  $("count").textContent = countText(state);
  $("held").textContent = `읽은 값 ${state.held === null ? "없음" : state.held}`;
  $("where").textContent = lineName(state);
  $("where").classList.toggle("error", state.error);
  $("speed").textContent = `${state.speed}×`;
  $("speed").onclick = () => {
    const next = state.speeds[(state.speeds.indexOf(state.speed) + 1) % state.speeds.length];
    command({ do: "speed", value: next });
  };
  $("notice").textContent = state.message;
  $("run").hidden = state.playing;
  $("stop").hidden = !state.playing;
  const canRun = !selecting() || state.stages[chosen].open;
  $("run").disabled = !canRun;
  $("full-run").disabled = !canRun;
  $("retry").disabled = false;
  drawVerdict(state);
  $("caption-line").textContent = lineName(state); // 자막에 실행 중인 로직 줄
  drawFullBar(state);
  followCursor(state.playing);
  showCurrentLine();
}

// 지금 어디에 있는지 알려 준다. 실행의 스텝, 또는 고르기 화면의 단계.
function progressText(state) {
  if (selecting()) return `${state.position + 1} / ${state.stages.length}`;
  return `${state.position} / ${state.total}`;
}
const countText = (state) => `${selecting() ? "단계" : "스텝"} ${progressText(state)}`;

// 실행이 끝난 결과를 게임처럼 점수 없이 보여 준다. 초록이나 빨강의 한 줄이다.
function drawVerdict(state) {
  let kind = "";
  let word = "";
  let text = "";
  if (state.error) [kind, word, text] = ["failed", "멈춤", state.stop];
  else if (state.verdict === "passed") [kind, word, text] = ["passed", "성공", "결과 줄이 목표 줄과 같아요"];
  else if (state.verdict === "failed") [kind, word] = ["failed", "일치하지 않아요"];
  $("app").classList.toggle("passed", kind === "passed");
  $("app").classList.toggle("failed", kind === "failed");
  $("app").classList.toggle("stopped", state.error);
  const verdict = $("verdict");
  verdict.className = kind;
  verdict.replaceChildren();
  if (kind) {
    const strong = document.createElement("b");
    strong.textContent = word;
    verdict.append(strong, text);
  }
  $("held").hidden = kind !== "";
  $("phone-verdict").textContent = [word, text].filter(Boolean).join(" · ");
}

// 실행 중인 로직 줄을 적힌 그대로 돌려준다("4 쓰기" 꼴). 페이지는 줄이 무엇을
// 하는지 풀어 주지 않는다. 로직을 읽는 것은 플레이어와 AI의 몫이다.
function lineName(state) {
  const line = state.line === null ? null : state.logic[state.line];
  return line ? `${line.number ?? state.line + 1} ${line.text}` : "";
}

// 키가 없으면 AI는 꺼진다. 대화창은 남지만 보내려면 키가 있어야 해서,
// 입력하려 하면 로그인 창을 다시 연다.
function lockChat() {
  document.body.classList.add("no-key");
  $("message").disabled = false;
  $("message").readOnly = true;
  $("message").placeholder = "AI와 대화하려면 로그인이 필요해요";
  $("send").disabled = true;
}

function startWithoutKey() {
  // 입력만 하고 쓰지 않은 키는 칸에 남기지 않는다.
  $("key").value = "";
  $("login").close();
  lockChat();
  show("system", "키 없이 보기: AI는 꺼져 있어요. 로직은 AI만 적을 수 있어서 화면만 둘러볼 수 있어요.");
}

function askToLogIn(event) {
  if (!document.body.classList.contains("no-key")) return;
  event.preventDefault();
  $("message").blur();
  const last = $("log").lastElementChild;
  const notice = "AI와 대화하려면 로그인이 필요해요.";
  if (!last || last.textContent !== notice) show("system", notice);
  $("login").showModal();
}
$("message").addEventListener("pointerdown", askToLogIn);
$("message").addEventListener("keydown", askToLogIn);

// ---- 메모리 보기: 크기, 커서 따라가기, 끌기, 전체 화면 ----
// 넓은 화면에서는 판이 크기를 그대로 지킨다. 휴대폰과 전체 화면에서는 상자를 채운다.
// 휠(또는 트랙패드 핀치)과 두 손가락은 크기를 바꾸고, 마우스나 한 손가락은 크기와
// 상관없이 판을 어디로든 옮긴다. 커서를 따라가는 동안에는 커서 칸이 늘 보인다.
// 손으로 판을 옮기면 따라가기나 실행을 누를 때까지 따라가지 않는다.

let userZoom = null; // 휠이나 두 손가락으로 고른 크기. null이면 기본 크기를 쓴다
let pan = null; // 판의 왼쪽 위 모서리를 옮긴 자리. null이면 원래 자리다
let following = true;
let screenHeight = null; // 플레이어가 손잡이를 끈 뒤의 휴대폰 메모리 높이

const inFull = () => $("screen").classList.contains("full");
const clamp = (value, low, high) => Math.min(Math.max(value, low), high);

function boardSize() {
  const box = $("memory").viewBox.baseVal;
  return { width: box.width, height: box.height };
}

// 판 전체가 상자 안에 다 보이는 크기.
function fitZoom() {
  const { width, height } = boardSize();
  const view = $("view");
  return Math.min(view.clientWidth / width, view.clientHeight / height);
}

// 기본 크기. 넓은 화면에서는 그린 그대로, 휴대폰과 전체 화면에서는 상자를 채운다.
function defaultZoom() {
  if (inFull()) return 0.94 * fitZoom();
  if (phone.matches) return clamp($("view").clientWidth / boardSize().width, 0.7, 2.2);
  return 1;
}

function currentZoom() {
  return userZoom === null ? defaultZoom() : clamp(userZoom, 0.4, 3);
}

const MIN_MEMORY = 90; // 휴대폰의 메모리는 이보다 작아지지 않는다

// 휴대폰에서는 메모리가 위쪽을 차지한다. 판 전체가 들어갈 만큼 높되 화면의 42%를
// 넘지 않는다. 대화창이 자리를 쓰면 메모리는 MIN_MEMORY까지 작아진다.
function placeScreen() {
  if (!phone.matches || !board) return;
  const { width, height } = boardSize();
  const fill = height * Math.min($("view").clientWidth / width, 2.2);
  // 짧은 화면(가로로 든 휴대폰)에서는 메모리를 줄여, 로직과 입력칸이 들어가게 한다.
  const share = window.innerHeight < 520 ? 0.3 : 0.42;
  const wanted = screenHeight ?? Math.min(fill, window.innerHeight * share);
  const room = $("app").clientHeight - underMemory() - $("chat").offsetHeight;
  const memory = Math.max(MIN_MEMORY, Math.min(wanted, room));
  document.documentElement.style.setProperty("--screen-height", `${Math.round(memory)}px`);
}

function sizeBoard() {
  if (!board) return;
  placeScreen();
  const { width, height } = boardSize();
  // 넓은 화면에서는 보기 영역이 판의 그린 높이를 지켜서, 확대가 그 안에서 일어난다.
  $("view").style.height = inFull() || phone.matches ? "" : `${height + 2 * TOP}px`;
  const z = currentZoom();
  $("memory").setAttribute("width", width * z);
  $("memory").setAttribute("height", height * z);
  placeBoard(false);
}

const TOP = 8; // 넓은 화면에서 판 위의 여백

// 판과 보기 영역의 가로세로 크기.
function sizes() {
  const { width, height } = boardSize();
  const z = currentZoom();
  const view = $("view");
  return { width: width * z, height: height * z, viewWidth: view.clientWidth, viewHeight: view.clientHeight };
}

// 판의 원래 자리. 넓은 화면에서는 왼쪽 위, 아니면 들어갈 때 가운데다.
function home() {
  if (!phone.matches && !inFull()) return { x: 0, y: TOP };
  const { width, height, viewWidth, viewHeight } = sizes();
  return { x: Math.max(0, (viewWidth - width) / 2), y: Math.max(0, (viewHeight - height) / 2) };
}

// 판은 어디로든 갈 수 있지만, 칸 하나만큼은 보기 영역 안에 남긴다.
function keepInView({ x, y }) {
  const { width, height, viewWidth, viewHeight } = sizes();
  return { x: clamp(x, CELL - width, viewWidth - CELL), y: clamp(y, CELL - height, viewHeight - CELL) };
}

const boardPlace = () => (pan === null ? home() : keepInView(pan));

function placeBoard(smooth) {
  const { x, y } = boardPlace();
  $("memory").classList.toggle("glide", smooth);
  $("memory").style.transform = `translate(${x}px, ${y}px)`;
  showFollowButton();
}

function moveBoard(x, y) {
  pan = keepInView({ x, y });
  placeBoard(false);
}

// 원래 크기와 자리로 되돌린다.
function resetView() {
  userZoom = null;
  pan = null;
  following = true;
  sizeBoard();
}

// 플레이어가 판을 옮기거나 크기를 바꾸면 따라가기 버튼이 나온다.
function showFollowButton() {
  $("to-cursor").hidden = following && userZoom === null;
}

// 따라가기는 한 번에 다 되돌린다. 원래 크기로 돌리고 커서가 보이게 한다.
function followAgain() {
  resetView();
  followCursor(true, true);
}

// 한 방향으로, 빈 가장자리를 남기지 않고 칸을 보기 영역 가운데에 둔다.
function centered(cell, size, view, usual) {
  return size > view ? clamp(view / 2 - cell, view - size, 0) : usual;
}

// 커서 칸이 보기 영역 가운데에 보이게 판을 옮긴다. `always`면 칸이 이미 보여도
// 판 자리를 다시 맞춘다.
function followCursor(smooth, always = false) {
  if (!following || !$("cursor")) return;
  const z = currentZoom();
  const { width, height, viewWidth, viewHeight } = sizes();
  const cell = corner(board.cursor);
  const now = boardPlace();
  const left = now.x + cell.x * z;
  const top = now.y + cell.y * z;
  const seen = left >= 0 && top >= 0 && left + CELL * z <= viewWidth && top + CELL * z <= viewHeight;
  if (seen && !always) return;
  const usual = home();
  pan = {
    x: centered((cell.x + CELL / 2) * z, width, viewWidth, usual.x),
    y: centered((cell.y + CELL / 2) * z, height, viewHeight, usual.y),
  };
  placeBoard(smooth);
}

// 커서를 다시 따라간다. 실행을 누를 때 쓴다.
function startFollowing() {
  following = true;
  followCursor(true, true);
  showFollowButton();
}

// 보기 영역의 점 (x, y)를 제자리에 둔 채 크기를 바꾼다.
function setZoom(next, x, y) {
  const before = currentZoom();
  const now = boardPlace();
  userZoom = clamp(next, 0.4, 3);
  const scale = currentZoom() / before;
  pan = { x: x - (x - now.x) * scale, y: y - (y - now.y) * scale };
  sizeBoard();
  pan = boardPlace();
}

// 보기 영역 위의 손가락, 마우스 끌기, 탭을 다룬다.
const touches = new Map();
let pinch = null;
let press = null;

function viewPoint(x, y) {
  const rect = $("view").getBoundingClientRect();
  return { x: x - rect.left, y: y - rect.top };
}

// 두 손가락 사이 거리와 그 가운데 점.
function twoFingers() {
  const [a, b] = [...touches.values()];
  return { distance: Math.hypot(a.x - b.x, a.y - b.y), middle: viewPoint((a.x + b.x) / 2, (a.y + b.y) / 2) };
}

// 한 손가락이나 마우스가 판의 지금 자리에서 옮기기를 시작한다.
function startPress(x, y, dragging) {
  press = { x, y, dragging, from: boardPlace() };
}

function onPointerDown(event) {
  if (event.button !== 0) return;
  // 첫 손가락이면 새로 시작한다. 그래야 떼는 것을 놓친 손가락이 남지 않는다.
  if (event.isPrimary) touches.clear();
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  startPress(event.clientX, event.clientY, false);
  // 고르기 화면에서는 칸이 따로 버튼 노릇을 한다.
  press.onCell = selecting() && event.target.closest("g[data-address]") !== null;
  if (touches.size === 2) {
    pinch = { ...twoFingers(), zoom: currentZoom() };
    press = null;
  }
}

function onPointerMove(event) {
  if (!touches.has(event.pointerId)) return;
  touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (pinch && touches.size === 2) {
    // 두 손가락은 크기를 바꾸고 판도 함께 옮긴다.
    const { distance, middle } = twoFingers();
    setZoom((pinch.zoom * distance) / pinch.distance, pinch.middle.x, pinch.middle.y);
    const now = boardPlace();
    moveBoard(now.x + middle.x - pinch.middle.x, now.y + middle.y - pinch.middle.y);
    pinch.middle = middle;
    return;
  }
  if (!press) return;
  const dx = event.clientX - press.x;
  const dy = event.clientY - press.y;
  if (!press.dragging) {
    // 조금 흔들린 것은 아직 클릭이나 탭이다.
    if (Math.hypot(dx, dy) < 5) return;
    press.dragging = true;
    $("view").classList.add("dragging");
    $("view").setPointerCapture(event.pointerId);
  }
  following = false;
  moveBoard(press.from.x + dx, press.from.y + dy);
}

function onPointerUp(event) {
  if (!touches.delete(event.pointerId)) return;
  if (pinch && touches.size === 1) {
    // 남은 손가락이 이어서 판을 옮긴다.
    const [rest] = [...touches.values()];
    startPress(rest.x, rest.y, true);
  }
  if (touches.size < 2) pinch = null;
  if (touches.size > 0) return;
  $("view").classList.remove("dragging");
  const tapped = press && !press.dragging && !press.onCell && event.type === "pointerup";
  press = null;
  // 전체 화면에서 손가락으로 탭하면 막대를 보이거나 숨긴다. 옮기기와 크기 바꾸기는 막대를 건드리지 않는다.
  if (tapped && inFull() && event.pointerType !== "mouse") toggleBar();
}

$("view").addEventListener("pointerdown", onPointerDown);
$("view").addEventListener("pointermove", onPointerMove);
// 페이지 전체에 단다. 손가락이 아직 닿아 있는 동안 판이 다시 그려질 수 있기 때문이다.
document.addEventListener("pointerup", onPointerUp);
document.addEventListener("pointercancel", onPointerUp);
// 휠이나 트랙패드 핀치는 마우스 자리를 중심으로 크기를 바꾼다.
$("view").addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    const point = viewPoint(event.clientX, event.clientY);
    setZoom(currentZoom() * (event.deltaY < 0 ? 1.1 : 1 / 1.1), point.x, point.y);
  },
  { passive: false },
);
$("to-cursor").onclick = followAgain;

// 전체 화면. 메모리와 그 아래 두 줄이 화면을 채운다. 화면 방향은 기기가 정한다.
let barTimer = null;
let swipe = null;

function enterFull() {
  $("screen").classList.add("full", "show-bar");
  document.body.classList.add("in-full");
  const screen = $("screen");
  if (document.fullscreenEnabled && screen.requestFullscreen) screen.requestFullscreen().catch(() => {});
  resetView();
  followCursor(false);
  hideBarSoon();
}

function leaveFull() {
  if (!inFull()) return;
  $("screen").classList.remove("full", "show-bar", "hide-pointer");
  document.body.classList.remove("in-full");
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  resetView();
  followCursor(false);
}

function showBar() {
  $("screen").classList.add("show-bar");
  $("screen").classList.remove("hide-pointer");
  hideBarSoon();
}

function toggleBar() {
  if ($("screen").classList.contains("show-bar")) $("screen").classList.remove("show-bar");
  else showBar();
}

// 마우스가 멈추면 막대가 비켜 준다. 손가락일 때는 로직이 재생되는 동안만 그렇고,
// 그 밖에는 탭으로만 바뀐다.
function hideBarSoon() {
  clearTimeout(barTimer);
  barTimer = setTimeout(() => {
    if (!inFull()) return;
    // 탭한 버튼은 손가락을 뗀 뒤에도 :hover가 남아서, 마우스일 때만 :hover를 본다.
    if (mouseInFull ? $("full-bar").matches(":hover") : !board.playing) return;
    $("screen").classList.remove("show-bar");
    $("screen").classList.toggle("hide-pointer", mouseInFull);
  }, 2500);
}

let mouseInFull = false;
$("screen").addEventListener("pointerdown", (event) => {
  mouseInFull = event.pointerType === "mouse";
});
$("screen").addEventListener("pointermove", (event) => {
  if (!inFull() || event.pointerType !== "mouse") return;
  mouseInFull = true;
  showBar();
});

function drawFullBar(state) {
  $("full-seek").max = state.total;
  $("full-seek").value = state.position;
  $("full-step").textContent = countText(state);
  $("full-run").classList.toggle("playing", state.playing);
  $("full-run").setAttribute("aria-label", state.playing ? "중지" : "실행");
}

$("full").onclick = enterFull;
$("exit").onclick = leaveFull;
$("full-bar").addEventListener("pointerdown", hideBarSoon);
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement) leaveFull();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") leaveFull();
});
// 전체 화면에서 아래로 빠르게 쓸면 나간다. 판을 키웠을 때는 예외로,
// 손가락은 판만 옮긴다.
$("screen").addEventListener("touchstart", (event) => {
  const one = event.touches.length === 1 && userZoom === null;
  swipe = one ? { x: event.touches[0].clientX, y: event.touches[0].clientY, time: event.timeStamp } : null;
});
$("screen").addEventListener("touchend", (event) => {
  if (!swipe || !inFull()) return;
  const end = event.changedTouches[0];
  const quick = event.timeStamp - swipe.time < 300;
  if (quick && end.clientY - swipe.y > 90 && Math.abs(end.clientX - swipe.x) < 60) leaveFull();
  swipe = null;
});

// ---- 휴대폰: 메모리 높이, 대화창 시트, 입력 ----

// 메모리 아래 손잡이를 위로 끌면 메모리가 작아지고 로직이 커진다.
let screenDrag = null;
$("screen-handle").addEventListener("pointerdown", (event) => {
  screenDrag = { y: event.clientY, height: $("view").clientHeight };
  $("screen-handle").classList.add("held");
  $("screen-handle").setPointerCapture(event.pointerId);
});
$("screen-handle").addEventListener("pointermove", (event) => {
  if (!screenDrag) return;
  screenHeight = clamp(screenDrag.height + event.clientY - screenDrag.y, MIN_MEMORY, window.innerHeight * 0.6);
  sizeBoard();
  followCursor(false);
});
function endScreenDrag() {
  screenDrag = null;
  $("screen-handle").classList.remove("held");
}
$("screen-handle").addEventListener("pointerup", endScreenDrag);
$("screen-handle").addEventListener("pointercancel", endScreenDrag);

// 대화창은 로직 아래에 있고, 접으면 머리, 마지막 줄, 입력칸만 남는다.
// 끌면 손가락을 따라오고 놓은 자리에 머문다. 접힌 높이 근처에서 놓으면 접힌다.
// 더 높이 끌면 먼저 로직을 접고 그다음 메모리를 줄여서, 서로 가리지 않는다.
let foldedHeight = 0; // 접힌 대화창의 높이. 접혀 있을 때마다 잰다

// 메모리 말고 위쪽과 대화창 사이에 늘 남는 것들의 높이.
function underMemory() {
  return $("screen-handle").offsetHeight + $("caption").offsetHeight + $("player").offsetHeight;
}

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
  if (moved) placeChat(chat.offsetHeight);
  else toggleChat();
}
// 탭하면 접힌 대화창은 반쯤 열고, 열린 대화창은 접는다.
function toggleChat() {
  if ($("chat").dataset.sheet === "line") placeChat((foldedHeight + chatRoom()) / 2);
  else placeChat(null);
}
for (const grip of [$("chat-handle"), $("chat-head")]) {
  grip.addEventListener("pointerdown", startSheetDrag);
  grip.addEventListener("pointermove", moveSheet);
  grip.addEventListener("pointerup", endSheetDrag);
  grip.addEventListener("pointercancel", endSheetDrag);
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

// 휴대폰에서는 페이지 자체가 스크롤되지 않는다. 이것이 없으면 스크롤할 것이 없는 곳에
// 손가락을 대도 페이지가 움직여, 주소창이 내려와 위쪽 막대를 가린다.
function canScroll(element) {
  for (let box = element; box; box = box.parentElement) {
    const scrolls = ["auto", "scroll"].includes(getComputedStyle(box).overflowY);
    // 1픽셀 넘는 것은 반올림일 뿐이고, 스크롤할 것이 없다.
    if (scrolls && box.scrollHeight > box.clientHeight + 1) return true;
  }
  return false;
}

function holdPage(event) {
  // 손잡이를 잡고 있는 동안은 끝을 지나갔다 돌아와도 그 동작 전체가 손잡이 몫이다.
  if (screenDrag || sheetDrag) {
    if (event.cancelable) event.preventDefault();
    return;
  }
  // 두 손가락이나 이미 확대된 페이지는 브라우저 자체 확대에 맡긴다.
  const zooming = event.touches.length > 1 || (window.visualViewport?.scale ?? 1) > 1;
  if (!phone.matches || zooming || !event.cancelable) return;
  // 입력 요소에는 손가락이 필요하다. 진행바는 끌고, 긴 글은 옆으로 민다.
  if (event.target.closest("input") || canScroll(event.target)) return;
  event.preventDefault();
}
document.addEventListener("touchmove", holdPage, { passive: false });

// 페이지를 키보드가 남긴 화면 부분에 맞춘다.
function fitPage() {
  const seen = window.visualViewport;
  if (!seen) return;
  document.documentElement.style.setProperty("--view-height", `${seen.height}px`);
  document.documentElement.style.setProperty("--view-top", `${seen.offsetTop}px`);
}

if (window.visualViewport) {
  window.visualViewport.addEventListener("resize", fitPage);
  window.visualViewport.addEventListener("scroll", fitPage);
}
window.addEventListener("resize", () => {
  const chat = $("chat");
  placeChat(chat.dataset.sheet === "open" ? chat.offsetHeight : null);
});
fitPage();

// 고르기 화면에서는 플레이어가 단계 사이로 커서를 옮기고, ▶로 들어간다.
const seek = (to) => (selecting() ? choose(to) : command({ do: "seek", to }));
const run = () => {
  if (selecting()) {
    enterStage();
    return;
  }
  startFollowing();
  command({ do: "run" });
};
$("run").onclick = run;
$("stop").onclick = () => command({ do: "stop" });
$("retry").onclick = () => command({ do: "retry" });
$("first").onclick = () => seek(0);
$("back").onclick = () => seek(board.position - 1);
$("forward").onclick = () => seek(board.position + 1);
$("last").onclick = () => seek(board.total);
$("seek").oninput = () => seek(Number($("seek").value));
$("no-key").onclick = startWithoutKey;
$("paste-key").onclick = pasteKey;
$("remember").onchange = showRemember;
// 고른 뒤 키 칸에 글을 넣으면 고르기를 풀고 새 키로 들어간다.
$("key").oninput = () => {
  if (chosenId !== null) unchooseSavedKey();
};
$("forget-all").onclick = async () => {
  await deleteAllKeys();
  await drawSavedKeys();
};
$("full-run").onclick = () => (board && board.playing ? command({ do: "stop" }) : run());
$("full-back").onclick = () => seek(board.position - 1);
$("full-forward").onclick = () => seek(board.position + 1);
$("full-seek").oninput = () => seek(Number($("full-seek").value));

// Python이 부르는 함수들이다. 인자와 반환값은 ASCII만 쓴 JSON 문자열(또는 null)이라서,
// 경계에서 문자열을 어떻게 바꾸는지에 기대지 않는다.
window.aipg = {
  // Python이 지원하는 제공사와 모델을 JSON으로 알린다: {provider: [models]}.
  offer(json) {
    const offered = JSON.parse(json);
    const provider = $("provider");
    const model = $("model");
    provider.replaceChildren(...Object.keys(offered).map((p) => new Option(p, p)));
    const fillModels = () =>
      model.replaceChildren(...offered[provider.value].map((m) => new Option(m, m)));
    provider.onchange = fillModels;
    fillModels();
    $("start").disabled = false;
    $("start").textContent = "들어가기";
    $("no-key").disabled = false;
    drawSavedKeys();
  },
  settings: () => (settings ? toPython(settings) : null),
  takePlayerMessage() {
    const text = playerMessages.shift();
    return text === undefined ? null : toPython(text);
  },
  // {speaker, text}
  say(json) {
    const { speaker, text } = JSON.parse(json);
    show(speaker, text);
  },
  clearLog: () => $("log").replaceChildren(),
  // 거절된 메시지는 입력칸으로 돌아간다.
  giveBack(json) {
    $("message").value = JSON.parse(json);
  },
  setBusy: (json) => setBusy(JSON.parse(json)),
  request(json) {
    response = null;
    if (!apiKey) {
      response = toPython({ ok: false, error: "API 키가 없어서 AI에게 보내지 않았어요." });
      return;
    }
    senders[settings.provider](JSON.parse(json))
      .then((message) => {
        response = toPython({ ok: true, message });
      })
      .catch((err) => {
        console.warn("AI request failed:", err?.status ?? "", err?.name ?? "");
        response = toPython({ ok: false, error: describeError(err) });
      });
  },
  takeResponse() {
    const r = response;
    response = null;
    return r;
  },
  takePracticeCommand() {
    const cmd = practiceCommands.shift();
    return cmd === undefined ? null : toPython(cmd);
  },
  // 화면에 보일 놀이 상태다. 키 목록은 Practice.show(game/practice.py)에 있다.
  showPractice(json) {
    renderPractice(JSON.parse(json));
  },
};

$("setup").addEventListener("submit", start);
// 로그인 창은 플레이어가 시작할 때까지 남는다. Escape로 닫히면 안 된다.
$("login").addEventListener("cancel", (event) => event.preventDefault());
$("login").showModal();
drawSavedKeys();
$("chat").addEventListener("submit", send);
