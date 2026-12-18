// 게임 페이지의 키 고르기 창이다. 엔진을 싣는 동안 맨 앞에 뜬다.
//
// 기억한 키 하나와 모델을 고르고 들어간다. 키가 없으면 "새 키 추가"로 넣는데, 넣은 키는
// 늘 잠가 저장한다(기억하지 않는 키는 없다). 고른 키는 그때 저장소에서 풀어서 게임 페이지의
// 메모리에만 둔다. 주소 직접 입력 페이지에서는 AI 주소도 받고, 들어가기 전에 한 번 더 묻는다.
// 설정에서 정한 기본 키가 있으면 창을 열 때 그 키와 모델을 미리 골라 둔다.

import { PROVIDER_NAMES, defaultChoice, openKey, saveKey, savedKeys } from "./keys.js";
import { $ } from "./util.js";

// 제공사마다 고를 수 있는 모델. 빌드가 Python의 모델 목록(aipygame/ai_chat.py)으로 채운다.
const MODELS = AI_MODELS;

let chosenId = null; // 목록에서 고른 기억한 키
let chosenName = ""; // 고른 키의 이름표
let onEnter = null; // 들어갈 때 부른다: {key, provider, model, address, name}
let onSkip = null; // 아래 버튼(키 없이 보기, 취소)을 누르면 부른다
let custom = false; // 주소 직접 입력 페이지인가

// 기억한 키 목록을 그린다. 한 줄을 누르면 그 키를 고른다.
async function drawSavedKeys() {
  let list = [];
  try {
    list = await savedKeys();
  } catch (err) {
    console.warn("reading saved keys failed:", err?.name ?? "");
  }
  if (!list.some((saved) => saved.id === chosenId)) chosenId = list.length === 1 ? list[0].id : null;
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
  const chosen = list.find((saved) => saved.id === chosenId);
  if (chosen) fillModels(chosen.provider);
  chosenName = chosen?.name ?? "";
  $("start").disabled = chosenId === null;
}

// 고른 키의 제공사 모델로 목록을 채운다. 고른 모델이 그 목록에 있으면 그대로 둔다.
function fillModels(provider) {
  const before = $("model").value;
  $("model").replaceChildren(...MODELS[provider].map((model) => new Option(model, model)));
  if (MODELS[provider].includes(before)) $("model").value = before;
}

function choose(saved) {
  chosenId = saved.id;
  chosenName = saved.name;
  fillModels(saved.provider);
  $("start").disabled = false;
  $("key-problem").textContent = "";
}

// 새 키 칸을 열고 닫는다. 닫으면 넣던 글은 지운다.
function showNewKey(open) {
  $("new-key").hidden = !open;
  $("add-key").hidden = open;
  $("key").value = "";
  $("key-name").value = "";
  $("key-problem").textContent = "";
  if (open) $("key").focus();
}

// 새 키를 잠가 저장하고, 그 키를 고른다.
async function saveNewKey() {
  const key = $("key").value.trim();
  if (!key) {
    $("key-problem").textContent = "API 키를 넣어 주세요.";
    return;
  }
  try {
    chosenId = await saveKey($("key-name").value, $("provider").value, key);
  } catch (err) {
    console.warn("saving the key failed:", err?.name ?? "");
    $("key-problem").textContent = "이 브라우저에서는 키를 저장하지 못했어요. 시크릿 창이 아닌지 봐 주세요.";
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
    $("key-problem").textContent = "브라우저가 붙여 넣기를 막았어요. 키 칸에 직접 붙여 넣어 주세요.";
    $("key").focus();
  }
}

// 주소 직접 입력 페이지의 AI 주소. https만 받고, 내 컴퓨터만 http도 받는다. 틀리면 null이다.
function addressGiven() {
  let url;
  try {
    url = new URL($("ai-address").value.trim());
  } catch {
    return null;
  }
  const mine = ["localhost", "127.0.0.1"].includes(url.hostname);
  if (url.protocol !== "https:" && !(url.protocol === "http:" && mine)) return null;
  return url.href.replace(/\/$/, "");
}

// 들어가기: 고른 키를 풀어서 게임에 넘긴다. 이 뒤로는 AI 바꾸기로만 바꾼다.
async function start(event) {
  event.preventDefault();
  // 새 키 칸에서 Enter를 누르면 들어가지 않고 그 키를 저장한다.
  if (!$("new-key").hidden) {
    await saveNewKey();
    return;
  }
  if (chosenId === null) return;
  let address;
  if (custom) {
    address = addressGiven();
    if (address === null) {
      $("key-problem").textContent = "https 주소를 넣어 주세요. 내 컴퓨터(localhost)만 http도 돼요.";
      return;
    }
    if (!window.confirm(`이 주소로 키가 갑니다.\n${address}\n보낼까요?`)) return;
  }
  let opened;
  try {
    opened = await openKey(chosenId);
  } catch (err) {
    console.warn("opening a saved key failed:", err?.name ?? "");
    $("key-problem").textContent = "저장한 키를 풀지 못했어요. 설정에서 지우고 다시 넣어 주세요.";
    return;
  }
  $("login").close();
  onEnter({ key: opened.key, provider: opened.provider, model: $("model").value, address, name: chosenName });
}

// 기본 키를 미리 고른다. 기본이 없거나 읽지 못하면 그대로 둔다.
async function chooseDefault() {
  let choice = null;
  try {
    choice = await defaultChoice();
  } catch (err) {
    console.warn("reading the default key failed:", err?.name ?? "");
  }
  if (!choice || !MODELS[choice.provider]?.includes(choice.model)) return;
  chosenId = choice.id;
  fillModels(choice.provider);
  $("model").value = choice.model;
}

// 기본 키를 풀어서 돌려준다. 기본이 없거나, 그 모델을 고를 수 없거나, 풀지 못하면 null이다.
export async function defaultPick() {
  try {
    const choice = await defaultChoice();
    if (!choice || !MODELS[choice.provider]?.includes(choice.model)) return null;
    const opened = await openKey(choice.id);
    return { key: opened.key, provider: opened.provider, model: choice.model, name: choice.name };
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
export function setupKeyDialog(isCustom) {
  custom = isCustom;
  $("provider").replaceChildren(
    ...Object.keys(MODELS).map((provider) => new Option(PROVIDER_NAMES[provider] ?? provider, provider)),
  );
  fillModels($("provider").value);
  $("address-part").hidden = !custom;
  if (custom) $("key-goes").textContent = "키는 넣은 AI 주소로만 보내요. 우리 서버로는 가지 않아요.";
  $("add-key").onclick = () => showNewKey(true);
  $("cancel-key").onclick = () => showNewKey(false);
  $("save-key").onclick = saveNewKey;
  $("paste-key").onclick = pasteKey;
  $("no-key").onclick = () => {
    showNewKey(false);
    $("login").close();
    onSkip();
  };
  $("setup").addEventListener("submit", start);
  // 키 고르기 창은 플레이어가 고를 때까지 남는다. Escape로 닫히면 안 된다.
  $("login").addEventListener("cancel", (event) => event.preventDefault());
}
