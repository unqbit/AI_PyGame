// 키마다 불러온 모델 목록이다. 메모리 페이지의 AI 바꾸기 창과 설정 창의 AI 키 탭이 함께 쓴다.
//
// 목록은 키마다 한 번만 불러오고, 키를 지우면("key-deleted") 그 키의 목록을 잊는다. 잊지 않으면
// 마지막 키를 지운 뒤 새로 넣은 키가 같은 id를 받아, 지운 키의 예전 결과(못 불러옴)를 그대로 쓴다.
// 등록하기를 누를 때 새 키로 목록을 불러 키를 확인하고, 받은 목록은 그 키의 목록으로 둔다.

import { describeError, listModels, localRefused, statusOf } from "./ai.js";
import { openKey } from "./keys.js";
import * as lang from "./lang.js";

// {키 id: {models, problem}}. models는 모델 목록이고, 아직 불러오는 중이면 []이며,
// 못 불러왔으면 null이다. problem은 못 불러온 까닭(화면 글)이다.
const found = {};

window.addEventListener("key-deleted", (event) => {
  delete found[event.detail];
});

// 그 키의 모델 목록. 불러오는 중이거나 아직 부르지 않았으면 [], 못 불러왔으면 null이다.
export function modelsOf(id) {
  return id in found ? found[id].models : [];
}

// 그 키의 목록을 못 불러온 까닭. 없으면 빈 글이다.
export function problemOf(id) {
  return found[id]?.problem ?? "";
}

// 그 키의 목록을 불러오고, 다 되면 then을 부른다. 이미 불렀으면 아무것도 하지 않는다.
// 불러오는 사이에 그 키를 지웠으면 받은 결과를 버린다.
export async function loadModels(saved, then) {
  if (saved.id in found) return;
  const waiting = { models: [], problem: "" };
  found[saved.id] = waiting;
  let result;
  let picked = saved;
  try {
    picked = { ...(await openKey(saved.id)), provider: saved.provider };
    result = { models: await listModels(picked), problem: "" };
  } catch (err) {
    console.warn("loading the model list failed:", err?.status ?? "", err?.name ?? "");
    const problem = lang.text("page.keydialog.models_failed", { error: describeError(err, picked) });
    result = { models: null, problem };
  }
  if (found[saved.id] !== waiting) return;
  found[saved.id] = result;
  then();
}

// 등록하기 전에 키를 확인한다. picked는 {provider, key, port}다. 확인되면 {models}를, 아니면
// {problem}을 돌려준다. 닿지 못한 것(네트워크, 꺼진 내 컴퓨터의 AI)과 거절된 키를 나눠 알린다.
export async function checkKey(picked) {
  try {
    return { models: await listModels(picked) };
  } catch (err) {
    console.warn("checking the key failed:", err?.status ?? "", err?.name ?? "");
    const status = statusOf(err);
    const local = picked.provider === "local";
    if (status === 0 && local) return { problem: lang.text("page.ai.local") };
    if ((status === 401 || status === 403) && local) return { problem: localRefused(picked) };
    if (status === 0) return { problem: lang.text("page.keydialog.check_unreachable") };
    if (status === 401) return { problem: lang.text("page.keydialog.check_refused") };
    return { problem: lang.text("page.keydialog.check_failed", { error: describeError(err, picked) }) };
  }
}

// 등록하며 받은 목록을 그 키의 목록으로 둔다.
export function keepModels(id, models) {
  found[id] = { models, problem: "" };
}
