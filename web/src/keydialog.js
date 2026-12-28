// 메모리 페이지의 키 고르기 창이다(AI 바꾸기).
//
// 기억한 키 하나와 모델을 고르기만 한다. 버튼은 `닫기`와 `선택` 둘이다. 닫으면 아무것도 바뀌지
// 않는다. 키를 넣고 지우는 곳은 설정 창의 AI 키 탭이다. 고른 키는 그때 저장소에서 풀어서 메모리
// 페이지의 메모리에만 둔다. 모델은 Anthropic이면 목록에서 고르고, OpenAI 호환 방식이면 이름을
// 넣거나 그 AI의 모델 목록(/models)에서 불러온다. 지금 쓰는 키가 없으면 기본 키를 미리 골라 둔다.

import { describeError, listModels, apiFormatOf } from "./ai.js";
import { PROVIDER_NAMES, defaultChoice, openKey, savedKeys } from "./keys.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

// Anthropic에서 고를 수 있는 모델. 빌드가 Python의 모델 목록(aipygame/ai_formats.py)으로 채운다.
const MODELS = AI_MODELS;

let list = []; // 기억한 키들: {id, name, provider, port}
let chosenId = null; // 목록에서 고른 기억한 키
let modelsFor = null; // 모델 칸이 지금 어느 키의 것인가
let onPick = null; // 선택할 때 부른다: {id, key, provider, port, model, name}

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
  $("pick-list").replaceChildren(...rows);
  if (chosen()) showModels(chosen());
  $("pick").disabled = chosenId === null;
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
  $("pick").disabled = false;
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

// 선택: 고른 키를 풀어서 메모리 페이지에 넘긴다.
async function pick(event) {
  event.preventDefault();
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
  onPick({ id: saved.id, key: opened.key, provider: saved.provider, port: opened.port, model, name: saved.name });
}

// 모델 칸에 이 키와 모델을 미리 넣는다.
function preselect(id, provider, model) {
  chosenId = id;
  modelsFor = id;
  if (apiFormatOf(provider) === "anthropic") {
    fillModels(provider);
    $("model").value = model;
  } else {
    $("model-name").value = model;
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
    return {
      id: choice.id,
      key: opened.key,
      provider: choice.provider,
      port: opened.port,
      model: choice.model,
      name: choice.name,
    };
  } catch (err) {
    console.warn("opening the default key failed:", err?.name ?? "");
    return null;
  }
}

// 기억한 키가 있는가.
export async function haveKeys() {
  try {
    return (await savedKeys()).length > 0;
  } catch (err) {
    console.warn("reading saved keys failed:", err?.name ?? "");
    return false;
  }
}

// 창을 연다. now는 지금 쓰는 키와 모델({id, provider, model}, 없으면 null)이고 미리 골라 둔다.
// 없으면 기본 키를 미리 고른다. 선택하면 picked를 부른다.
export async function openKeyDialog(now, picked) {
  onPick = picked;
  $("key-problem").textContent = "";
  if (now) {
    preselect(now.id, now.provider, now.model);
  } else {
    const choice = await defaultChoice().catch(() => null);
    if (choice && modelAllowed(choice)) preselect(choice.id, choice.provider, choice.model);
  }
  await drawSavedKeys();
  if (!$("login").open) $("login").showModal();
}

// 창의 버튼을 단다. 창은 openKeyDialog가 연다.
export function setupKeyDialog() {
  $("load-models").onclick = loadModels;
  $("close-pick").onclick = () => $("login").close();
  $("setup").addEventListener("submit", pick);
}
