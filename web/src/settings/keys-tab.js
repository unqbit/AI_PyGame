// 설정 창의 AI 키 탭. 두 판이 같다.
//
// 이 기기에 기억한 AI마다 같은 카드를 등록한 순서대로 보인다(aicard.js). 첫 줄은 이름, 제공사,
// `기본` 표시나 `기본으로` 버튼이고, 둘째 줄은 모델과 `지우기`다. 지우기는 먼저 묻는다.
// 모델은 AI 바꾸기 창처럼 그 키로 불러온 목록의 드롭다운이다(modellist.js). 목록을 못 불러온 키만
// 모델 이름을 넣는 칸이고, 카드 아래에 까닭이 보인다.
// 기본은 키 id와 모델 이름만 저장한다(keys.js). 처음 등록한 키는 저절로 기본이 된다.
// `+ AI 등록하기`로 제공사, 키(내 컴퓨터는 포트와, 있으면 키), 이름을 넣고 등록하기를 누르면 먼저 그 키로 모델
// 목록을 불러 키를 확인한다. 거절되거나 닿지 못하면 까닭을 보이고 저장하지 않는다. 확인되면 잠가
// 저장하고 칸을 비운다. 이름이 키처럼 보이면 저장하지 않는다. 키 값은 화면에 다시 보이지 않는다.
// AI에 연결할 수 없는 페이지(메모리 페이지가 아닌 곳)에서는 목록을 부르지 않는다. 키는 확인 없이
// 저장하고, 모델은 이름을 넣는 칸이며, 메모리 페이지에서 목록을 불러온다는 글이 보인다.
// 마지막 키를 지우면 키를 잠그던 암호화 키도 함께 지운다.
// 키가 바뀌면(저장, 지우기, 기본, 모델) 페이지에 "keys-changed"를 알린다. 메모리 페이지는 그것을
// 듣고 키가 없던 대화를 연다. 지금 쓰는 키는 메모리 페이지가 이미 풀어 두었으므로 지워도 대화는 그대로다.

import { aiCard, cardButton, cardMark, cardModel } from "../aicard.js";
import { PROVIDER_NAMES, defaultChoice, deleteKey, saveKey, saveLocal, savedKeys, setDefault } from "../keys.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

let provider = Object.keys(PROVIDER_NAMES)[0]; // 등록 칸에서 고른 제공사
// 모델 목록을 다루는 것(modellist.js). AI에 연결할 수 있는 메모리 페이지만 넘겨주고, 다른 페이지는 null이다.
let modelList = null;

function tellChanged() {
  window.dispatchEvent(new Event("keys-changed"));
}

// 카드의 모델 목록. 이 페이지에서 부르지 않으면 null(이름을 넣는 칸)이다.
function modelsFor(saved) {
  return modelList ? modelList.modelsOf(saved.id) : null;
}

// 카드 아래에 보일 글: 목록을 못 불러온 까닭이나, 이 페이지에서는 부르지 않는다는 안내.
function problemFor(saved) {
  return modelList ? modelList.problemOf(saved.id) : lang.text("page.settings.models_elsewhere");
}

// 카드 하나: 기본이면 `기본` 표시, 아니면 `기본으로` 버튼. 둘째 줄 끝에 `지우기`.
function savedCard(saved, choice) {
  let top;
  if (saved.id === choice?.id) {
    top = cardMark(lang.text("page.settings.default"));
  } else {
    const label = lang.text("page.settings.make_default", { name: saved.name });
    top = cardButton(lang.text("page.settings.to_default"), label, async () => {
      setDefault(saved.id, cardModel(saved));
      tellChanged();
      await drawKeys();
    });
  }
  const label = lang.text("page.settings.delete_one", { name: saved.name });
  const remove = cardButton(lang.text("page.common.delete"), label, () => {
    askToForget(lang.text("page.settings.forget_one", { name: saved.name }), () => deleteKey(saved.id));
  });
  const card = aiCard(saved, top, remove, tellChanged, modelsFor(saved));
  if (saved.id === choice?.id) card.classList.add("chosen");
  const problem = problemFor(saved);
  if (problem) {
    const note = document.createElement("p");
    note.className = "card-problem";
    note.textContent = problem;
    card.append(note);
  }
  return card;
}

// 탭을 다시 그린다. 창을 열 때와 키가 바뀔 때 부른다.
export async function drawKeys() {
  let list = [];
  let choice = null;
  try {
    list = await savedKeys();
    choice = await defaultChoice();
  } catch (err) {
    console.warn("reading saved keys failed:", err?.name ?? "");
  }
  $("saved-list").replaceChildren(...list.map((saved) => savedCard(saved, choice)));
  $("saved-list").hidden = list.length === 0;
  if (!modelList) return;
  for (const saved of list) {
    modelList.loadModels(saved, () => {
      if ($("settings").open) drawKeys();
    });
  }
}

// ---- 지우기 ----
// 지우기 전에 묻는다. 지우기를 눌러야만 지우고, 취소하면 아무것도 바뀌지 않는다.
// 키 이름은 플레이어가 적은 글이라 글자로만 넣는다.

let forget = null; // 지우기를 누르면 할 일

function askToForget(question, then) {
  $("forget-question").textContent = question;
  forget = then;
  $("forget-ask").showModal();
}

// ---- 등록 ----

// 제공사 버튼을 고른 제공사에 맞춘다. 내 컴퓨터는 포트를 받고, 그 아래의 키 칸은 비워도 된다.
function showProvider() {
  for (const button of $("provider").children) {
    button.setAttribute("aria-checked", String(button.dataset.provider === provider));
  }
  const local = provider === "local";
  $("port-part").hidden = !local;
  $("key").placeholder = local ? lang.text("page.keydialog.local_key_hint") : "";
  $("key-name").placeholder = local
    ? lang.text("page.keydialog.name_hint_local")
    : lang.text("page.keydialog.name_hint_key");
}

// 제공사 버튼 셋을 만든다.
function drawProviders() {
  const buttons = Object.entries(PROVIDER_NAMES).map(([one, name]) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "radio");
    button.dataset.provider = one;
    button.textContent = name;
    button.onclick = () => {
      provider = one;
      $("add-problem").textContent = "";
      showProvider();
    };
    return button;
  });
  $("provider").replaceChildren(...buttons);
}

// 등록 칸을 열고 닫는다. 열고 닫을 때마다 넣던 글은 지운다.
export function showNewKey(open) {
  $("new-key").hidden = !open;
  $("add-key").hidden = open;
  $("key").value = "";
  $("port").value = "";
  $("key-name").value = "";
  $("add-problem").textContent = "";
  if (open) {
    showProvider();
    (provider === "local" ? $("port") : $("key")).focus();
  }
}

// 넣은 포트. 1~65535의 수가 아니면 null이다.
function portGiven() {
  const text = $("port").value.trim();
  const port = Number(text);
  return /^[0-9]{1,5}$/.test(text) && port >= 1 && port <= 65535 ? port : null;
}

// 이름이 키처럼 보이는가. 넣은 키가 들어 있거나, "sk-"로 시작하는 말이 있거나, 띄어쓰기 없는
// 영문과 숫자가 20자 넘게 이어지면 그렇다. 이름은 잠그지 않으므로 키가 들어가면 안 된다.
function looksLikeKey(name, key) {
  if (key.length >= 8 && name.includes(key)) return true;
  return /sk-[A-Za-z0-9_-]{4,}/.test(name) || /[A-Za-z0-9_-]{20,}/.test(name);
}

// 등록하기 전에 키로 모델 목록을 불러 확인한다. 확인되면 받은 목록을, 아니면 null을 돌려주고
// 까닭을 보인다. 이 페이지에서 확인하지 않으면 빈 목록이다. 확인하는 동안 등록하기는 꺼 둔다.
async function checked(local, key, port) {
  if (!modelList) return [];
  const button = $("save-key");
  button.disabled = true;
  button.textContent = local ? lang.text("page.keydialog.checking_local") : lang.text("page.keydialog.checking");
  const answer = await modelList.checkKey({ provider, key, port });
  button.disabled = false;
  button.textContent = lang.text("page.keydialog.save");
  if (answer.problem) {
    $("add-problem").textContent = answer.problem;
    return null;
  }
  return answer.models;
}

// 새 키(또는 내 컴퓨터의 AI)를 확인하고 저장한다. 기본 키가 없었으면 이 키가 기본이 된다.
async function saveNewKey(event) {
  event.preventDefault();
  const local = provider === "local";
  const key = $("key").value.trim();
  const port = portGiven();
  const name = $("key-name").value;
  if (local && port === null) {
    $("add-problem").textContent = lang.text("page.keydialog.bad_port");
    return;
  }
  if (!local && !key) {
    $("add-problem").textContent = lang.text("page.keydialog.no_key");
    return;
  }
  if (looksLikeKey(name, key)) {
    $("add-problem").textContent = lang.text("page.keydialog.name_like_key");
    $("key-name").focus();
    return;
  }
  $("add-problem").textContent = "";
  const models = await checked(local, key, port);
  if (models === null) return;
  try {
    const id = local ? await saveLocal(name, port, key) : await saveKey(name, provider, key);
    if (modelList) modelList.keepModels(id, models);
    if ((await defaultChoice()) === null) setDefault(id, cardModel({ id, provider }));
  } catch (err) {
    console.warn("saving the key failed:", err?.name ?? "");
    $("add-problem").textContent = lang.text("page.keydialog.cannot_save");
    return;
  }
  showNewKey(false);
  await drawKeys();
  tellChanged();
}

// 이 버튼은 칸을 채우기만 한다. 저장은 플레이어가 직접 누른다.
async function pasteKey() {
  $("add-problem").textContent = "";
  try {
    $("key").value = (await navigator.clipboard.readText()).trim();
  } catch {
    $("add-problem").textContent = lang.text("page.keydialog.paste_blocked");
    $("key").focus();
  }
}

// 탭의 버튼을 단다. 한 번만 부른다. models는 모델 목록을 다루는 것(modellist.js)이고,
// AI에 연결할 수 없는 페이지는 넘기지 않는다.
export function setupKeys(models = null) {
  modelList = models;
  drawProviders();
  for (const place of document.querySelectorAll(".site-origin")) place.textContent = location.origin;
  $("add-key").onclick = () => showNewKey(true);
  $("cancel-key").onclick = () => showNewKey(false);
  $("new-key").addEventListener("submit", saveNewKey);
  $("paste-key").onclick = pasteKey;
  $("forget-no").onclick = () => $("forget-ask").close();
  $("forget-ask").onclose = () => {
    forget = null;
  };
  $("forget-yes").onclick = async () => {
    const then = forget;
    $("forget-ask").close();
    if (then) await then();
    await drawKeys();
    tellChanged();
  };
}
