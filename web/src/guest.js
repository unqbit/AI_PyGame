// 로그인 판에서 로그인하지 않고 하는 사람의 것을 이 브라우저에만 남긴다.
//
// 남기는 것은 깬 메모리의 id 목록 하나다. 서버로 보내지 않고, 로그인해도 서버로 옮기지 않는다.

import { readIds, write } from "./storage.js";

const CLEARED_ITEM = "guest-cleared";

// 깬 메모리의 id 목록.
export const clearedIds = () => readIds(CLEARED_ITEM) ?? [];

export function markCleared(id) {
  const ids = clearedIds();
  if (!ids.includes(id)) write(CLEARED_ITEM, JSON.stringify([...ids, id]));
}
