// 얻은 명령의 데모를 이 브라우저에 남기고 꺼낸다.
//
// 얻은 명령의 데모는 플레이어가 그 명령을 얻은 로직(몸통)으로 만들어서, 엔진(Python)이 도는
// 메모리 페이지만 만들 수 있다. 메모리 페이지가 만든 데모를 남겨 두면 엔진이 없는 명령 페이지가
// 꺼내 보인다. 몸통을 함께 남겨, 기록이 바뀌면 옛 데모를 쓰지 않는다.

import { read, write } from "./storage.js";

const ITEM = "aipygame-demos";

function readAll() {
  try {
    const saved = JSON.parse(read(ITEM) ?? "{}");
    return saved && typeof saved === "object" ? saved : {};
  } catch {
    return {};
  }
}

// bodies는 {명령 id: 몸통 줄}, demos는 Python이 보낸 {명령 id: 데모}다. 얻은 명령만 남긴다.
// 남길 것이 없으면 쓰지 않는다.
export function saveDemos(bodies, demos) {
  const saved = readAll();
  let changed = false;
  for (const [id, body] of Object.entries(bodies)) {
    if (!demos[id]) continue;
    saved[id] = { body, demo: demos[id] };
    changed = true;
  }
  if (changed) write(ITEM, JSON.stringify(saved));
}

// 이 몸통으로 남긴 명령 id의 데모. 없거나 몸통이 다르면 null이다.
export function savedDemo(id, body) {
  const one = readAll()[id];
  if (!one || JSON.stringify(one.body) !== JSON.stringify(body)) return null;
  return one.demo;
}
