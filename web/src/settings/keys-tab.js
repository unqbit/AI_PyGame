// 설정 창의 AI 키 탭. 두 판이 같다.
//
// 이 기기에 기억한 키의 이름표와 제공사를 보이고, 묻고 나서 키마다 또는 전부 지운다. 줄을 누르면
// 그 키가 기본이 되고, 기본 키의 모델을 고른다. 기본은 키 id와 모델 이름만 저장한다(keys.js).
// `새 키 추가`로 키를 넣으면 바로 잠가 저장하고 칸을 비운다. 처음 저장한 키는 저절로 기본이 된다.
// 내 컴퓨터의 AI는 키 없이 포트를 기억한다. 키는 풀지 않고, 키 값은 화면에 다시 보이지 않는다.
// 마지막 키를 지우면 키를 잠그던 암호화 키도 함께 지운다.
// 키가 바뀌면(저장, 지우기, 기본) 페이지에 "keys-changed"를 알린다. 메모리 페이지는 그것을 듣고
// 키가 없던 대화를 연다. 지금 쓰는 키는 메모리 페이지가 이미 풀어 두었으므로 지워도 대화는 그대로다.

import {
  PROVIDER_NAMES,
  defaultChoice,
  deleteAllKeys,
  deleteKey,
  saveKey,
  saveLocal,
  savedKeys,
  setDefault,
} from "../keys.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

// 목록에서 고르는 제공사(Anthropic)의 모델. 빌드가 Python의 모델 목록(aipygame/ai_formats.py)으로
// 채운다. 여기 없는 제공사는 모델 이름을 직접 넣는다.
const MODELS = AI_MODELS;

const firstModel = (provider) => (MODELS[provider] ?? [""])[0];

function tellChanged() {
  window.dispatchEvent(new Event("keys-changed"));
}

// 기본 키의 모델 칸을 보인다. 목록이 있으면 고르고, 없으면 이름을 넣는다.
function drawDefaultModel(choice) {
  const listed = choice.provider in MODELS;
  $("default-model-row").hidden = !listed;
  $("default-name-row").hidden = listed;
  $("default-name-note").hidden = listed;
  if (!listed) {
    $("default-model-name").value = choice.model ?? "";
    $("default-model-name").onchange = () => {
      setDefault(choice.id, $("default-model-name").value.trim());
      tellChanged();
    };
    return;
  }
  const models = MODELS[choice.provider];
  $("default-model").replaceChildren(...models.map((model) => new Option(model, model)));
  if (!models.includes(choice.model)) {
    choice.model = models[0];
    setDefault(choice.id, choice.model);
  }
  $("default-model").value = choice.model;
  $("default-model").onchange = () => {
    setDefault(choice.id, $("default-model").value);
    tellChanged();
  };
}

// 기억한 키 한 줄: 기본 고르기, 이름표, 제공사, (기본이면) 기본 표시, 지우기.
function savedRow(saved, choice) {
  const row = document.createElement("li");
  const label = document.createElement("label");
  const radio = document.createElement("input");
  radio.type = "radio";
  radio.name = "default-key";
  radio.checked = saved.id === choice?.id;
  radio.setAttribute("aria-label", lang.text("page.settings.make_default", { name: saved.name }));
  radio.onchange = async () => {
    setDefault(saved.id, firstModel(saved.provider));
    tellChanged();
    await drawKeys();
  };
  const name = document.createElement("span");
  name.className = "saved-name";
  name.textContent = saved.name;
  const provider = document.createElement("span");
  provider.className = "saved-provider";
  provider.textContent = PROVIDER_NAMES[saved.provider] ?? saved.provider;
  label.append(radio, name, provider);
  if (radio.checked) {
    const mark = document.createElement("span");
    mark.className = "saved-default";
    mark.textContent = lang.text("page.settings.default");
    label.append(mark);
  }
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "plain";
  remove.textContent = lang.text("page.common.delete");
  remove.setAttribute("aria-label", lang.text("page.settings.delete_one", { name: saved.name }));
  const question = lang.text("page.settings.forget_one", { name: saved.name });
  remove.onclick = () => askToForget(question, () => deleteKey(saved.id));
  row.append(label, remove);
  return row;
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
  $("saved-list").replaceChildren(...list.map((saved) => savedRow(saved, choice)));
  $("no-saved").hidden = list.length > 0;
  $("forget-all").hidden = list.length === 0;
  $("default-part").hidden = choice === null;
  if (choice) drawDefaultModel(choice);
}

// ---- 지우기 ----
// 지우기 전에 묻는다. 지우기를 눌러야만 지우고, 취소하면 아무것도 바뀌지 않는다.
// 키 이름표는 플레이어가 적은 글이라 글자로만 넣는다.

let forget = null; // 지우기를 누르면 할 일

function askToForget(question, then) {
  $("forget-question").textContent = question;
  forget = then;
  $("forget-ask").showModal();
}

// ---- 새 키 ----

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

// 새 키 칸을 열고 닫는다. 열고 닫을 때마다 넣던 글은 지운다.
export function showNewKey(open) {
  $("new-key").hidden = !open;
  $("add-key").hidden = open;
  $("key").value = "";
  $("port").value = "";
  $("key-name").value = "";
  $("add-problem").textContent = "";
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

// 새 키(또는 내 컴퓨터의 AI)를 저장한다. 기본 키가 없었으면 이 키가 기본이 된다.
async function saveNewKey(event) {
  event.preventDefault();
  const provider = $("provider").value;
  const local = provider === "local";
  const key = $("key").value.trim();
  const port = portGiven();
  if (local && port === null) {
    $("add-problem").textContent = lang.text("page.keydialog.bad_port");
    return;
  }
  if (!local && !key) {
    $("add-problem").textContent = lang.text("page.keydialog.no_key");
    return;
  }
  let id;
  try {
    const name = $("key-name").value;
    id = local ? await saveLocal(name, port) : await saveKey(name, provider, key);
    if ((await defaultChoice()) === null) setDefault(id, firstModel(provider));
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

// 탭의 버튼을 단다. 한 번만 부른다.
export function setupKeys() {
  $("provider").replaceChildren(
    ...Object.entries(PROVIDER_NAMES).map(([provider, name]) => new Option(name, provider)),
  );
  for (const place of document.querySelectorAll(".site-origin")) place.textContent = location.origin;
  $("provider").onchange = showProvider;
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
  $("forget-all").onclick = () => askToForget(lang.text("page.settings.forget_all_ask"), deleteAllKeys);
}
