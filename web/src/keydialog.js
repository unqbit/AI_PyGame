// 메모리 페이지의 키 고르기 창이다. 엔진을 싣는 동안 맨 앞에 뜬다.
//
// 기억한 키 하나와 모델을 고르고 들어간다. 키가 없으면 "새 키 추가"로 넣는데, 넣은 키는
// 늘 잠가 저장한다(기억하지 않는 키는 없다). 고른 키는 그때 저장소에서 풀어서 메모리 페이지의
// 메모리에만 둔다. 내 컴퓨터의 AI는 키 없이 포트를 이름표로 기억한다.
// 모델은 Anthropic이면 목록에서 고르고, OpenAI 호환 방식이면 이름을 넣거나 그 AI의
// 모델 목록(/models)에서 불러온다. 설정에서 정한 기본 키가 있으면 미리 골라 둔다.

import { describeError, listModels, apiFormatOf } from "./ai.js";
import { PROVIDER_NAMES, defaultChoice, openKey, saveKey, saveLocal, savedKeys } from "./keys.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

// Anthropic에서 고를 수 있는 모델. 빌드가 Python의 모델 목록(aipygame/ai_formats.py)으로 채운다.
const MODELS = AI_MODELS;

let list = []; // 기억한 키들: {id, name, provider, port}
let chosenId = null; // 목록에서 고른 기억한 키
let modelsFor = null; // 모델 칸이 지금 어느 키의 것인가
let onEnter = null; // 들어갈 때 부른다: {key, provider, port, model, name}
let onSkip = null; // 아래 버튼(키 없이 보기, 취소)을 누르면 부른다

const chosen = () => list.find((saved) => saved.id === chosenId);

// 기억한 키 목록을 그린다. 한 줄을 누르면 그 키를 고른다.
async function drawSavedKeys() {
  try {
    list = await savedKeys();
  } catch (err) {
    console.warn("reading saved keys failed:", err?.name ?? "");
    list = [];
  }
  if (!chosen()) chosenId = list.length === 1 ? list[0].id : null;
  const rows = list.map((saved) => {
    const row = document.createElement("li");
    const label = document.createElement("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "saved-key";
    radio.checked = saved.id === chosenId;
    radio.onchange = () => choose(saved);
    const name = document.createElement("span");
    name.className = "saved-name";
    name.textContent = saved.name;
    const provider = document.createElement("span");
    provider.className = "saved-provider";
    provider.textContent = PROVIDER_NAMES[saved.provider] ?? saved.provider;
    label.append(radio, name, provider);
    row.append(label);
    return row;
  });
  $("saved-list").replaceChildren(...rows);
  $("no-saved").hidden = rows.length > 0;
  if (chosen()) showModels(chosen());
  $("start").disabled = chosenId === null;
}

// 명단에 모델 목록이 있는 제공사의 모델 고르기 칸을 채운다.
function fillModels(provider) {
  $("model").replaceChildren(...MODELS[provider].map((model) => new Option(model, model)));
}

// 고른 키에 맞는 모델 칸을 보인다. 다른 키로 바뀌면 넣던 모델 이름은 비운다.
function showModels(saved) {
  const listed = apiFormatOf(saved.provider) === "anthropic";
  $("model-pick").hidden = !listed;
  $("model-type").hidden = listed;
  if (listed) {
    const before = $("model").value;
    fillModels(saved.provider);
    if (MODELS[saved.provider].includes(before)) $("model").value = before;
  } else if (modelsFor !== saved.id) {
    $("model-name").value = "";
    $("model-list").replaceChildren();
  }
  const fresh = modelsFor !== saved.id;
  modelsFor = saved.id;
  // 내 컴퓨터의 AI는 켜 둔 모델을 바로 불러온다.
  if (fresh && saved.provider === "local") loadModels();
}

function chosenModel() {
  return $("model-pick").hidden ? $("model-name").value.trim() : $("model").value;
}

function choose(saved) {
  chosenId = saved.id;
  showModels(saved);
  $("start").disabled = false;
  $("key-problem").textContent = "";
}

// 고른 키로 그 AI의 모델 목록을 불러와 모델 칸의 후보로 둔다.
async function loadModels() {
  const saved = chosen();
  if (!saved) return;
  $("key-problem").textContent = "";
  $("load-models").disabled = true;
  try {
    const opened = await openKey(saved.id);
    const models = await listModels({ ...opened, provider: saved.provider });
    if (modelsFor !== saved.id) return;
    $("model-list").replaceChildren(...models.map((model) => new Option(model, model)));
    if (!$("model-name").value && models.length > 0) $("model-name").value = models[0];
    if (models.length === 0) $("key-problem").textContent = lang.text("page.keydialog.no_models");
  } catch (err) {
    console.warn("loading the model list failed:", err?.status ?? "", err?.name ?? "");
    const error = describeError(err, saved);
    $("key-problem").textContent = lang.text("page.keydialog.models_failed", { error });
  } finally {
    $("load-models").disabled = false;
  }
}

// 새 키 칸을 고른 제공사에 맞춘다. 내 컴퓨터는 키 대신 포트를 받는다.
function showProvider() {
  const local = $("provider").value === "local";
  $("key-part").hidden = local;
  $("port-part").hidden = !local;
  $("lock-note").hidden = local;
  $("key-name").placeholder = local
    ? lang.text("page.keydialog.name_hint_local")
    : lang.text("page.keydialog.name_hint_key");
}

// 새 키 칸을 열고 닫는다. 닫으면 넣던 글은 지운다.
function showNewKey(open) {
  $("new-key").hidden = !open;
  $("add-key").hidden = open;
  $("key").value = "";
  $("port").value = "";
  $("key-name").value = "";
  $("key-problem").textContent = "";
  if (open) {
    showProvider();
    ($("provider").value === "local" ? $("port") : $("key")).focus();
  }
}

// 넣은 포트. 1~65535의 수가 아니면 null이다.
function portGiven() {
  const text = $("port").value.trim();
  const port = Number(text);
  return /^[0-9]{1,5}$/.test(text) && port >= 1 && port <= 65535 ? port : null;
}

// 새 키(또는 내 컴퓨터의 AI)를 저장하고, 그것을 고른다.
async function saveNewKey() {
  const provider = $("provider").value;
  const local = provider === "local";
  const key = $("key").value.trim();
  const port = portGiven();
  if (local && port === null) {
    $("key-problem").textContent = lang.text("page.keydialog.bad_port");
    return;
  }
  if (!local && !key) {
    $("key-problem").textContent = lang.text("page.keydialog.no_key");
    return;
  }
  try {
    const name = $("key-name").value;
    chosenId = local ? await saveLocal(name, port) : await saveKey(name, provider, key);
  } catch (err) {
    console.warn("saving the key failed:", err?.name ?? "");
    $("key-problem").textContent = lang.text("page.keydialog.cannot_save");
    return;
  }
  showNewKey(false);
  await drawSavedKeys();
}

// 이 버튼은 칸을 채우기만 한다. 저장은 플레이어가 직접 누른다.
async function pasteKey() {
  $("key-problem").textContent = "";
  try {
    $("key").value = (await navigator.clipboard.readText()).trim();
  } catch {
    $("key-problem").textContent = lang.text("page.keydialog.paste_blocked");
    $("key").focus();
  }
}

// 들어가기: 고른 키를 풀어서 게임에 넘긴다. 이 뒤로는 AI 바꾸기로만 바꾼다.
async function start(event) {
  event.preventDefault();
  // 새 키 칸에서 Enter를 누르면 들어가지 않고 그 키를 저장한다.
  if (!$("new-key").hidden) {
    await saveNewKey();
    return;
  }
  const saved = chosen();
  if (!saved) return;
  const model = chosenModel();
  if (!model) {
    $("key-problem").textContent = lang.text("page.keydialog.no_model");
    return;
  }
  let opened;
  try {
    opened = await openKey(saved.id);
  } catch (err) {
    console.warn("opening a saved key failed:", err?.name ?? "");
    $("key-problem").textContent = lang.text("page.keydialog.cannot_unlock");
    return;
  }
  $("login").close();
  onEnter({ key: opened.key, provider: saved.provider, port: opened.port, model, name: saved.name });
}

// 기본 키를 미리 고른다. 기본이 없거나 읽지 못하면 그대로 둔다.
async function chooseDefault() {
  let choice = null;
  try {
    choice = await defaultChoice();
  } catch (err) {
    console.warn("reading the default key failed:", err?.name ?? "");
  }
  if (!choice || !modelAllowed(choice)) return;
  chosenId = choice.id;
  modelsFor = choice.id;
  if (apiFormatOf(choice.provider) === "anthropic") {
    fillModels(choice.provider);
    $("model").value = choice.model;
  } else {
    $("model-name").value = choice.model;
  }
}

// 그 제공사에서 쓸 수 있는 모델 이름인가. Anthropic은 목록에 있어야 한다.
function modelAllowed(choice) {
  if (!(choice.provider in PROVIDER_NAMES) || !choice.model) return false;
  return apiFormatOf(choice.provider) !== "anthropic" || MODELS[choice.provider].includes(choice.model);
}

// 기본 키를 풀어서 돌려준다. 기본이 없거나, 그 모델을 쓸 수 없거나, 풀지 못하면 null이다.
export async function defaultPick() {
  try {
    const choice = await defaultChoice();
    if (!choice || !modelAllowed(choice)) return null;
    const opened = await openKey(choice.id);
    return { key: opened.key, provider: choice.provider, port: opened.port, model: choice.model, name: choice.name };
  } catch (err) {
    console.warn("opening the default key failed:", err?.name ?? "");
    return null;
  }
}

// 창을 연다. enter는 들어갈 때, skip은 아래 버튼(이름은 skipLabel)을 누를 때 부른다.
export async function openKeyDialog(enter, skip, skipLabel) {
  onEnter = enter;
  onSkip = skip;
  $("no-key").textContent = skipLabel;
  showNewKey(false);
  if (chosenId === null) await chooseDefault();
  await drawSavedKeys();
  if (!$("login").open) $("login").showModal();
}

// 창의 버튼을 단다. 창은 openKeyDialog가 연다.
export function setupKeyDialog() {
  $("provider").replaceChildren(
    ...Object.entries(PROVIDER_NAMES).map(([provider, name]) => new Option(name, provider)),
  );
  for (const place of document.querySelectorAll(".site-origin")) place.textContent = location.origin;
  $("provider").onchange = showProvider;
  $("add-key").onclick = () => showNewKey(true);
  $("cancel-key").onclick = () => showNewKey(false);
  $("save-key").onclick = saveNewKey;
  $("paste-key").onclick = pasteKey;
  $("load-models").onclick = loadModels;
  $("no-key").onclick = () => {
    showNewKey(false);
    $("login").close();
    onSkip();
  };
  $("setup").addEventListener("submit", start);
  // 키 고르기 창은 플레이어가 고를 때까지 남는다. Escape로 닫히면 안 된다.
  $("login").addEventListener("cancel", (event) => event.preventDefault());
}
