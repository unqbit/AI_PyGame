// 메모리 페이지의 AI 바꾸기 창이다.
//
// 설정 창의 AI 키 탭과 같은 카드를 등록한 순서대로 보인다(aicard.js). 지금 쓰는 AI의 카드에는
// `선택됨`이, 나머지에는 `선택` 버튼이 있다. 지우기와 등록은 없고, 오른쪽 위의 X로 닫는다.
// 닫으면 아무것도 바뀌지 않는다. 고른 키는 그때 저장소에서 풀어서 메모리 페이지의 메모리에만 둔다.
// 창을 열 때 키마다 그 AI의 모델 목록을 한 번 불러와 드롭다운으로 보인다. 첫 줄은 `모델 고르기`이고,
// 모델을 골라야 `선택`이 켜진다. 저절로 고르지 않는다. 목록을 못 불러온 키만 모델 이름을 넣는
// 칸이 된다. 선택할 때 Anthropic이면 그 모델이 받는 것(modelFacts)을 함께 넘긴다.

import { describeError, listModels, modelFacts } from "./ai.js";
import { aiCard, cardButton, cardMark, cardModel } from "./aicard.js";
import { PROVIDER_NAMES, defaultChoice, openKey, savedKeys } from "./keys.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

let now = null; // 지금 쓰는 키와 모델: {id, model}. 없으면 null
let onPick = null; // 선택할 때 부른다: {id, key, provider, port, model, name, facts}
// 불러온 모델 목록: {키 id: [모델]}. 못 불러온 키는 null이고, 아직 불러오는 키는 없다.
const found = {};

// 카드를 다시 그린다. 창을 열 때, 모델을 바꿀 때, 모델 목록이 왔을 때 부른다.
// 목록이 오기 전에는 드롭다운에 `모델 고르기`(와 예전에 고른 모델)만 있다.
async function drawCards() {
  let list = [];
  try {
    list = await savedKeys();
  } catch (err) {
    console.warn("reading saved keys failed:", err?.name ?? "");
  }
  const cards = list.map((saved) => {
    const model = cardModel(saved);
    const chosen = now !== null && now.id === saved.id && now.model === model;
    const models = saved.id in found ? found[saved.id] : [];
    const label = lang.text("page.keydialog.pick_one", { name: saved.name });
    let top = cardMark(lang.text("page.keydialog.picked"));
    if (!chosen) {
      top = cardButton(lang.text("page.keydialog.pick"), label, () => pick(saved));
      // 드롭다운에서 모델을 골라야 켜진다. 이름을 넣는 칸이면 늘 켜져 있고, 빈 이름은 pick이 거절한다.
      top.disabled = models !== null && !model;
    }
    const card = aiCard(saved, top, null, drawCards, models);
    if (chosen) card.classList.add("chosen");
    return card;
  });
  $("pick-list").replaceChildren(...cards);
  for (const saved of list) fillModels(saved);
}

// 그 AI의 모델 목록을 불러와 카드를 다시 그린다. 키마다 한 번만 불러온다.
// 못 불러오면 까닭을 보이고, 그 카드는 모델 이름을 넣는 칸이 된다.
async function fillModels(saved) {
  if (saved.id in found) return;
  found[saved.id] = [];
  try {
    const opened = await openKey(saved.id);
    found[saved.id] = await listModels({ ...opened, provider: saved.provider });
  } catch (err) {
    console.warn("loading the model list failed:", err?.status ?? "", err?.name ?? "");
    const error = describeError(err, saved);
    $("key-problem").textContent = lang.text("page.keydialog.models_failed", { error });
    found[saved.id] = null;
  }
  if ($("login").open) await drawCards();
}

// 푼 키와 고른 것을 메모리 페이지에 넘길 모양으로 모은다. 그 모델이 받는 것도 이때 묻는다.
async function chosenAI(choice, opened, model) {
  const facts = await modelFacts({ ...opened, provider: choice.provider }, model);
  return {
    id: choice.id,
    key: opened.key,
    provider: choice.provider,
    port: opened.port,
    model,
    name: choice.name,
    facts,
  };
}

// 선택: 고른 키를 풀어서 메모리 페이지에 넘긴다.
async function pick(saved) {
  $("key-problem").textContent = "";
  const model = cardModel(saved);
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
  const chosen = await chosenAI(saved, opened, model);
  $("login").close();
  onPick(chosen);
}

// 기본 키를 풀어서 돌려준다. 기본이 없거나, 아는 제공사가 아니거나, 모델을 고르지 않았거나,
// 풀지 못하면 null이다. 모델 이름은 무엇이든 쓴다(예전에 골라 기억한 모델도).
export async function defaultPick() {
  try {
    const choice = await defaultChoice();
    if (!choice || !(choice.provider in PROVIDER_NAMES) || !choice.model) return null;
    const opened = await openKey(choice.id);
    return await chosenAI(choice, opened, choice.model);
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

// 창을 연다. using은 지금 쓰는 키와 모델({id, model}, 없으면 null)이다. 선택하면 picked를 부른다.
export async function openKeyDialog(using, picked) {
  onPick = picked;
  now = using ? { id: using.id, model: using.model } : null;
  $("key-problem").textContent = "";
  await drawCards();
  if (!$("login").open) $("login").showModal();
}

// 창의 닫기 버튼을 단다. 창은 openKeyDialog가 연다.
export function setupKeyDialog() {
  $("close-pick").onclick = () => $("login").close();
}
