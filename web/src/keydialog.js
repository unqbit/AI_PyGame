// 메모리 페이지의 AI 바꾸기 창이다.
//
// 설정 창의 AI 키 탭과 같은 카드를 등록한 순서대로 보인다(aicard.js). 지금 쓰는 AI의 카드에는
// `선택됨`이, 나머지에는 `선택` 버튼이 있다. 지우기와 등록은 없고, 오른쪽 위의 X로 닫는다.
// 닫으면 아무것도 바뀌지 않는다. 고른 키는 그때 저장소에서 풀어서 메모리 페이지의 메모리에만 둔다.
// 모델은 Anthropic이면 목록에서 고르고, OpenAI 호환 방식이면 이름을 넣는다. 그 방식은 창을 열 때
// 그 AI의 모델 목록(/models)을 한 번 불러와 후보로 둔다.

import { describeError, listModels, apiFormatOf } from "./ai.js";
import { aiCard, cardButton, cardMark, cardModel } from "./aicard.js";
import { PROVIDER_NAMES, defaultChoice, openKey, savedKeys, setModel } from "./keys.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

// Anthropic에서 고를 수 있는 모델. 빌드가 Python의 모델 목록(aipygame/ai_formats.py)으로 채운다.
const MODELS = AI_MODELS;

let now = null; // 지금 쓰는 키와 모델: {id, model}. 없으면 null
let onPick = null; // 선택할 때 부른다: {id, key, provider, port, model, name}
const found = {}; // 불러온 모델 목록: {키 id: [모델]}

// 카드를 다시 그린다. 창을 열 때와 모델을 바꿀 때 부른다.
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
    const label = lang.text("page.keydialog.pick_one", { name: saved.name });
    const top = chosen
      ? cardMark(lang.text("page.keydialog.picked"))
      : cardButton(lang.text("page.keydialog.pick"), label, () => pick(saved));
    const card = aiCard(saved, "pick", top, null, drawCards);
    if (chosen) card.classList.add("chosen");
    return card;
  });
  $("pick-list").replaceChildren(...cards);
  for (const saved of list) if (!(saved.provider in MODELS)) fillModels(saved);
}

// 모델 목록이 없는 제공사의 카드에 그 AI의 모델 목록을 후보로 채운다. 한 번만 불러온다.
async function fillModels(saved) {
  if (!found[saved.id]) {
    try {
      const opened = await openKey(saved.id);
      found[saved.id] = await listModels({ ...opened, provider: saved.provider });
    } catch (err) {
      console.warn("loading the model list failed:", err?.status ?? "", err?.name ?? "");
      const error = describeError(err, saved);
      $("key-problem").textContent = lang.text("page.keydialog.models_failed", { error });
      found[saved.id] = [];
      return;
    }
  }
  const models = found[saved.id];
  const list = document.getElementById(`models-pick-${saved.id}`);
  if (!list) return;
  list.replaceChildren(...models.map((model) => new Option(model, model)));
  // 이름을 넣은 적이 없으면 첫 모델을 넣어 둔다.
  const field = list.closest(".ai-card").querySelector(".card-model");
  if (!field.value && models.length > 0) {
    field.value = models[0];
    setModel(saved.id, models[0]);
  }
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
  $("login").close();
  onPick({ id: saved.id, key: opened.key, provider: saved.provider, port: opened.port, model, name: saved.name });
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
