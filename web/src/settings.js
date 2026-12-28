// 설정 페이지의 시작점이다. 엔진은 없다.
//
// 이 기기에 기억한 키의 이름표와 제공사를 보이고, 묻고 나서 키마다 또는 전부 지운다. 키 하나를
// 기본으로 정하고 그 모델을 고른다. 기본은 키 id와 모델 이름만 저장한다(keys.js).
// 키는 풀지 않는다. 마지막 키를 지우면 키를 잠그던 암호화 키도 함께 지운다.

import {
  PROVIDER_NAMES,
  clearDefault,
  defaultChoice,
  deleteAllKeys,
  deleteKey,
  savedKeys,
  setDefault,
} from "./keys.js";
import * as lang from "./lang.js";
import { $ } from "./util.js";

// 목록에서 고르는 제공사(Anthropic)의 모델. 빌드가 Python의 모델 목록(aipygame/ai_formats.py)으로
// 채운다. 여기 없는 제공사는 모델 이름을 직접 넣는다.
const MODELS = AI_MODELS;

// 기본 키의 모델 칸을 보인다. 목록이 있으면 고르고, 없으면 이름을 넣는다.
function drawDefaultModel(choice) {
  const listed = choice.provider in MODELS;
  $("default-model-row").hidden = !listed;
  $("default-name-row").hidden = listed;
  $("default-name-note").hidden = listed;
  if (!listed) {
    $("default-model-name").value = choice.model ?? "";
    $("default-model-name").onchange = () => setDefault(choice.id, $("default-model-name").value.trim());
    return;
  }
  const models = MODELS[choice.provider];
  $("default-model").replaceChildren(...models.map((model) => new Option(model, model)));
  if (!models.includes(choice.model)) {
    choice.model = models[0];
    setDefault(choice.id, choice.model);
  }
  $("default-model").value = choice.model;
  $("default-model").onchange = () => setDefault(choice.id, $("default-model").value);
}

function savedRow(saved, choice) {
  const row = document.createElement("li");
  const label = document.createElement("label");
  const radio = document.createElement("input");
  radio.type = "radio";
  radio.name = "default-key";
  radio.checked = saved.id === choice?.id;
  radio.setAttribute("aria-label", lang.text("page.settings.make_default", { name: saved.name }));
  radio.onchange = async () => {
    setDefault(saved.id, (MODELS[saved.provider] ?? [""])[0]);
    await drawSavedKeys();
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

async function drawSavedKeys() {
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
  $("default-part").hidden = list.length === 0;
  $("no-default").hidden = choice === null;
  if (choice) drawDefaultModel(choice);
  else for (const row of ["default-model-row", "default-name-row", "default-name-note"]) $(row).hidden = true;
}

$("no-default").onclick = async () => {
  clearDefault();
  await drawSavedKeys();
};
// 키를 지우기 전에 묻는다. 지우기를 눌러야만 지우고, 취소하면 아무것도 바뀌지 않는다.
// 키 이름표는 플레이어가 적은 글이라 글자로만 넣는다.
let forget = null; // 지우기를 누르면 할 일
function askToForget(question, then) {
  $("forget-question").textContent = question;
  forget = then;
  $("forget-ask").showModal();
}
$("forget-no").onclick = () => $("forget-ask").close();
$("forget-ask").onclose = () => {
  forget = null;
};
$("forget-yes").onclick = async () => {
  const then = forget;
  $("forget-ask").close();
  if (then) await then();
  await drawSavedKeys();
};
$("forget-all").onclick = () => askToForget(lang.text("page.settings.forget_all_ask"), deleteAllKeys);
drawSavedKeys();
