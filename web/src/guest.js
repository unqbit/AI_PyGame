// 로그인 판에서 로그인하지 않고 하는 사람의 것을 이 브라우저에만 남긴다.
//
// 남기는 것은 둘뿐이다: `로그인 없이 시작` 안내 창을 본 적이 있는가, 깬 메모리의 id 목록.
// 서버로 보내지 않고, 로그인해도 서버로 옮기지 않는다.

import { read, readIds, write } from "./storage.js";

const NOTICE_ITEM = "guest-notice-seen";
const CLEARED_ITEM = "guest-cleared";

export const noticeSeen = () => read(NOTICE_ITEM) === "yes";
export const markNoticeSeen = () => write(NOTICE_ITEM, "yes");

// 깬 메모리의 id 목록.
export const clearedIds = () => readIds(CLEARED_ITEM) ?? [];

export function markCleared(id) {
  const ids = clearedIds();
  if (!ids.includes(id)) write(CLEARED_ITEM, JSON.stringify([...ids, id]));
}
