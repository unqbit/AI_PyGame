// AI 카드 하나다. 설정 창의 AI 키 탭과 메모리 페이지의 AI 바꾸기 창이 같은 카드를 쓴다.
//
// 첫 줄은 이름, 제공사, 오른쪽 끝의 표시나 버튼이고, 둘째 줄은 모델과 (있으면) 버튼이다.
// 모델 목록을 받은 카드(AI 바꾸기 창)는 그 목록의 드롭다운이고, 첫 줄은 `모델 고르기`다.
// 목록이 없는 카드(설정 창, 목록을 못 불러온 AI 바꾸기 창)는 모델 이름을 넣는 칸이다.
// 고른 모델은 키마다 기억한다(keys.js). 고른 적이 없으면 비어 있고, 저절로 고르지 않는다.
// 키 값은 다루지 않는다. 이름은 플레이어가 적은 글이라 글자로만 넣는다.

import { PROVIDER_NAMES, modelOf, setModel } from "./keys.js";
import * as lang from "./lang.js";

// 그 키에 지금 고른 모델. 고른 적이 없으면 빈 이름이다.
export function cardModel(saved) {
  return modelOf(saved.id) ?? "";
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

// 모델 이름을 넣는 칸.
function modelBox(saved) {
  const box = document.createElement("input");
  box.type = "text";
  box.maxLength = 200;
  box.autocomplete = "off";
  box.autocapitalize = "off";
  box.spellcheck = false;
  box.placeholder = lang.text("page.keydialog.model_name");
  box.value = cardModel(saved);
  return box;
}

// 불러온 모델 목록의 드롭다운. 첫 줄은 `모델 고르기`(빈 값)다. 예전에 골라 기억한 모델이
// 목록에 없으면 맨 위에 더해, 고른 것이 그대로 보이게 한다.
function modelMenu(saved, models) {
  const menu = document.createElement("select");
  const chosen = cardModel(saved);
  const names = chosen && !models.includes(chosen) ? [chosen, ...models] : models;
  menu.append(new Option(lang.text("page.keydialog.choose_model"), ""));
  menu.append(...names.map((name) => new Option(name, name)));
  menu.value = chosen;
  return menu;
}

// 모델 칸. models가 목록이면 드롭다운, null이면 이름을 넣는 칸이다.
// 바꾸면 그 키의 모델로 기억하고 changed를 부른다.
function modelField(saved, models, changed) {
  const field = models ? modelMenu(saved, models) : modelBox(saved);
  field.className = "card-model";
  field.setAttribute("aria-label", lang.text("page.keydialog.model_of", { name: saved.name }));
  field.onchange = () => {
    setModel(saved.id, field.value.trim());
    if (changed) changed();
  };
  return field;
}

// 카드 하나. saved는 {id, name, provider}다. top은 첫 줄 오른쪽에, bottom은 둘째 줄 오른쪽에
// 놓는다(없으면 null). models는 그 AI의 모델 목록이고, 없으면(null) 모델 이름을 넣는 칸이 된다.
export function aiCard(saved, top, bottom, changed, models = null) {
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
  second.append(modelField(saved, models, changed));
  if (bottom) second.append(bottom);
  card.append(first, second);
  return card;
}
