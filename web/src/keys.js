// 기억한 키의 저장소다. 메모리 페이지(키 고르기 창)와 설정 페이지가 함께 쓴다.
//
// 브라우저가 만든 AES-GCM 암호화 키(밖으로 꺼낼 수 없다)를 IndexedDB에 두고, 그 암호화 키로
// 키를 암호화해 같은 곳에 저장한다. 키는 쓸 때만 풀어서 그 페이지의 메모리에 둔다.
// 이름표와 제공사는 잠그지 않는다. 화면에는 이름표와 제공사만 보이고, 키는 끝자리도
// 보이지 않는다.
//
// "기본"으로 고른 키는 그 키의 id와 모델 이름만 localStorage에 둔다. 키마다 고른 모델 이름도
// localStorage에 둔다. 키 값은 두지 않는다.
// 내 컴퓨터의 AI는 이름표, 제공사, 포트를 같은 목록에 두고, 키는 넣었을 때만 잠가 둔다.

import PROVIDERS from "../../python/aipygame/providers.json";
import * as lang from "./lang.js";

const KEY_DB = "aipygame-keys";
const DEFAULT_ITEM = "aipygame-default";
const MODELS_ITEM = "aipygame-models";
// 제공사의 화면 이름. 명단(providers.json)에서 가져온다.
export const PROVIDER_NAMES = Object.fromEntries(
  Object.entries(PROVIDERS).map(([provider, about]) => [provider, about.name]),
);

// IndexedDB 요청 하나가 끝나기를 기다린다.
function finished(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

// 저장소를 연다. 처음이면 "crypto_key"(암호화 키 하나)와 "keys"(잠근 키들) 두 칸을 만든다.
// 예전 판의 칸 이름은 "lock"이었다. 그 칸이 있으면 암호화 키를 새 칸으로 옮기고 지운다.
// 옮기지 않으면 예전에 저장한 키를 더는 풀지 못한다.
function openKeyStore() {
  const request = indexedDB.open(KEY_DB, 2);
  request.onupgradeneeded = () => {
    const db = request.result;
    const cryptoKeys = db.createObjectStore("crypto_key");
    if (!db.objectStoreNames.contains("keys")) {
      db.createObjectStore("keys", { keyPath: "id", autoIncrement: true });
    }
    if (db.objectStoreNames.contains("lock")) {
      const old = request.transaction.objectStore("lock").get("main");
      old.onsuccess = () => {
        if (old.result) cryptoKeys.put(old.result, "main");
        db.deleteObjectStore("lock");
      };
    }
  };
  return finished(request);
}

// 저장소의 한 칸에 요청 하나를 보내고 결과를 돌려준다.
async function inStore(name, mode, use) {
  const db = await openKeyStore();
  try {
    return await finished(use(db.transaction(name, mode).objectStore(name)));
  } finally {
    db.close();
  }
}

// 키를 잠그는 암호화 키. 없으면 새로 만든다. extractable이 false라서 스크립트도 그 값을 꺼내지 못한다.
async function cryptoKey() {
  const saved = await inStore("crypto_key", "readonly", (store) => store.get("main"));
  if (saved) return saved;
  const made = await crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, [
    "encrypt",
    "decrypt",
  ]);
  await inStore("crypto_key", "readwrite", (store) => store.put(made, "main"));
  return made;
}

// 이름표가 비었으면 "Anthropic 키 1"이나 "내 컴퓨터 1"처럼 아직 없는 이름을 붙인다.
async function nameFor(name, provider) {
  const wanted = name.trim().slice(0, 40);
  if (wanted) return wanted;
  const shown = PROVIDER_NAMES[provider];
  const stem =
    provider === "local" ? shown : lang.text("page.common.provider_key", { provider: shown });
  const names = (await savedKeys()).map((saved) => saved.name);
  let number = 1;
  while (names.includes(`${stem} ${number}`)) number += 1;
  return `${stem} ${number}`;
}

// 키를 잠근다: {iv, data}.
async function lock(key) {
  const aes = await cryptoKey();
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const data = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, aes, new TextEncoder().encode(key));
  return { iv, data };
}

// 잠근 키를 푼다.
async function unlock(record) {
  const aes = await cryptoKey();
  const plain = await crypto.subtle.decrypt({ name: "AES-GCM", iv: record.iv }, aes, record.data);
  return new TextDecoder().decode(plain);
}

// 키를 잠가 저장하고 새 키의 id를 돌려준다.
export async function saveKey(name, provider, key) {
  const record = { name: await nameFor(name, provider), provider, ...(await lock(key)) };
  return inStore("keys", "readwrite", (store) => store.add(record));
}

// 내 컴퓨터의 AI를 이름표와 포트로 기억한다. 키는 없어도 되고, 있으면 다른 키처럼 잠근다.
// 새 줄의 id를 돌려준다.
export async function saveLocal(name, port, key = "") {
  const record = { name: await nameFor(name, "local"), provider: "local", port };
  if (key) Object.assign(record, await lock(key));
  return inStore("keys", "readwrite", (store) => store.add(record));
}

// 저장한 키의 이름표, 제공사, (내 컴퓨터면) 포트만 돌려준다. 잠근 키는 꺼내지 않는다.
export async function savedKeys() {
  // 저장소가 없으면 열지 않는다. 열기만 해도 빈 저장소가 생긴다.
  const stores = await indexedDB.databases();
  if (!stores.some((store) => store.name === KEY_DB)) return [];
  const all = await inStore("keys", "readonly", (store) => store.getAll());
  return all.map(({ id, name, provider, port }) => ({ id, name, provider, port }));
}

// 저장한 키 하나를 풀어서 돌려준다. 내 컴퓨터의 AI는 포트도 돌려주고, 키를 넣지 않았으면 키가 빈 글이다.
export async function openKey(id) {
  const record = await inStore("keys", "readonly", (store) => store.get(id));
  if (record.provider === "local") {
    const key = record.data ? await unlock(record) : "";
    return { key, provider: "local", port: record.port };
  }
  return { key: await unlock(record), provider: record.provider };
}

// 기본 키: {id, model}. 없거나 그 키가 지워졌으면 null이고, 지워진 기본은 함께 푼다.
export async function defaultChoice() {
  const choice = readDefault();
  if (!choice) return null;
  const list = await savedKeys();
  const saved = list.find((one) => one.id === choice.id);
  if (!saved) {
    clearDefault();
    return null;
  }
  return { id: saved.id, name: saved.name, provider: saved.provider, model: String(choice.model) };
}

// 키 하나를 기본으로 정한다. 키 id와 모델 이름만 저장한다.
export function setDefault(id, model) {
  localStorage.setItem(DEFAULT_ITEM, JSON.stringify({ id, model }));
}

export function clearDefault() {
  localStorage.removeItem(DEFAULT_ITEM);
}

// 키마다 고른 모델 이름: {키 id: 모델}. 키 값은 두지 않는다.
function readModels() {
  try {
    return JSON.parse(localStorage.getItem(MODELS_ITEM)) ?? {};
  } catch {
    return {};
  }
}

// 저장한 기본: {id, model}. 없거나 읽지 못하면 null이다. 그 키가 아직 있는지는 보지 않는다.
function readDefault() {
  try {
    return JSON.parse(localStorage.getItem(DEFAULT_ITEM));
  } catch {
    return null;
  }
}

// 그 키에 고른 모델 이름. 따로 고른 적이 없고 기본 키면 기본의 모델이다. 없으면 null이다.
export function modelOf(id) {
  const model = readModels()[id];
  if (model !== undefined) return model;
  const choice = readDefault();
  return choice?.id === id ? String(choice.model) : null;
}

// 그 키의 모델을 정한다. 기본 키면 기본의 모델도 함께 바꾼다.
export function setModel(id, model) {
  const models = readModels();
  models[id] = model;
  localStorage.setItem(MODELS_ITEM, JSON.stringify(models));
  if (readDefault()?.id === id) setDefault(id, model);
}

// 키 하나를 지운다. 그 키가 기본이면 기본도 푼다. 남은 키가 없으면 암호화 키까지 지운다.
// 지운 키의 id를 "key-deleted"로 알린다. 새 키가 같은 id를 다시 받을 수 있어서, 그 id로
// 기억한 것(불러온 모델 목록)은 이때 잊어야 한다.
export async function deleteKey(id) {
  const choice = await defaultChoice();
  if (choice?.id === id) clearDefault();
  const models = readModels();
  delete models[id];
  localStorage.setItem(MODELS_ITEM, JSON.stringify(models));
  await inStore("keys", "readwrite", (store) => store.delete(id));
  window.dispatchEvent(new CustomEvent("key-deleted", { detail: id }));
  const left = await inStore("keys", "readonly", (store) => store.count());
  if (left === 0) await deleteAllKeys();
}

// 기본, 모델, 암호화 키까지 통째로 지운다.
export function deleteAllKeys() {
  clearDefault();
  localStorage.removeItem(MODELS_ITEM);
  return finished(indexedDB.deleteDatabase(KEY_DB));
}
