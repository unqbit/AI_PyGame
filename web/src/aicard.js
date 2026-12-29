// AI 카드 하나다. 설정 창의 AI 키 탭과 메모리 페이지의 AI 바꾸기 창이 같은 카드를 쓴다.
//
// 첫 줄은 이름, 제공사, 오른쪽 끝의 표시나 버튼이고, 둘째 줄은 모델과 (있으면) 버튼이다.
// 모델은 목록이 있는 제공사(Anthropic)면 목록에서 고르고, 없으면 이름을 넣는다. 고른 모델은
// 키마다 기억한다(keys.js). 키 값은 다루지 않는다. 이름은 플레이어가 적은 글이라 글자로만 넣는다.

import { PROVIDER_NAMES, modelOf, setModel } from "./keys.js";
import * as lang from "./lang.js";

// 목록에서 고르는 제공사의 모델. 빌드가 Python의 모델 목록(aipygame/ai_formats.py)으로 채운다.
const MODELS = AI_MODELS;

// 그 키에 지금 고른 모델. 목록이 있으면 목록에 있는 것만 쓰고, 고른 적이 없으면 첫 모델이다.
// 목록이 없는 제공사는 넣은 이름이고, 넣은 적이 없으면 빈 이름이다.
export function cardModel(saved) {
  const listed = MODELS[saved.provider];
  const model = modelOf(saved.id);
  if (listed) return listed.includes(model) ? model : listed[0];
  return model ?? "";
}

// 첫 줄 오른쪽의 표시(`기본`, `선택됨`). 초록 테두리의 작은 글이다.
export function cardMark(text) {
  const mark = document.createElement("span");
  mark.className = "card-mark";
  mark.textContent = text;
  return mark;
}

// 카드 안의 버튼. label은 화면 읽기가 읽는 이름이다(어느 카드의 버튼인지 알게 한다).
export function cardButton(text, label, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "plain";
  button.textContent = text;
  button.setAttribute("aria-label", label);
  button.onclick = onClick;
  return button;
}

// 모델 칸. 바꾸면 그 키의 모델로 기억하고 changed를 부른다.
function modelField(saved, place, changed) {
  const label = lang.text("page.keydialog.model_of", { name: saved.name });
  const listed = MODELS[saved.provider];
  let field;
  if (listed) {
    field = document.createElement("select");
    field.append(...listed.map((model) => new Option(model, model)));
  } else {
    field = document.createElement("input");
    field.type = "text";
    field.maxLength = 200;
    field.autocomplete = "off";
    field.autocapitalize = "off";
    field.spellcheck = false;
    field.placeholder = lang.text("page.keydialog.model_name");
    // 그 AI의 모델 목록을 불러오면 이 목록이 후보가 된다.
    field.setAttribute("list", `models-${place}-${saved.id}`);
  }
  field.className = "card-model";
  field.value = cardModel(saved);
  field.setAttribute("aria-label", label);
  field.onchange = () => {
    setModel(saved.id, field.value.trim());
    if (changed) changed();
  };
  return field;
}

// 카드 하나. saved는 {id, name, provider}, place는 카드가 놓이는 곳의 이름("settings", "pick")이다.
// top은 첫 줄 오른쪽에, bottom은 둘째 줄 오른쪽에 놓는다(없으면 null).
export function aiCard(saved, place, top, bottom, changed) {
  const card = document.createElement("li");
  card.className = "ai-card";
  card.dataset.key = String(saved.id);
  const first = document.createElement("div");
  first.className = "card-top";
  const name = document.createElement("span");
  name.className = "saved-name";
  name.textContent = saved.name;
  const provider = document.createElement("span");
  provider.className = "saved-provider";
  provider.textContent = PROVIDER_NAMES[saved.provider] ?? saved.provider;
  first.append(name, provider, top);
  const second = document.createElement("div");
  second.className = "card-bottom";
  second.append(modelField(saved, place, changed));
  if (!MODELS[saved.provider]) {
    const list = document.createElement("datalist");
    list.id = `models-${place}-${saved.id}`;
    second.append(list);
  }
  if (bottom) second.append(bottom);
  card.append(first, second);
  return card;
}
