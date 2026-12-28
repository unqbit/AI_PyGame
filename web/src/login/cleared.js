// 로그인 판에서 깬 메모리의 표시를 이 브라우저에 남긴다. 로그인한 사람의 것과 로그인하지 않고
// 하는 사람의 것은 따로 둔다.
//
// 로그인하지 않은 사람: 깬 메모리의 id 목록 하나다. 서버로 보내지 않고, 로그인해도 서버로 옮기지 않는다.
//
// 로그인한 사람: 서버에 닿으면 서버의 내 기록이 정답이고, 그 목록을 그대로 베껴 둔다. 서버에 닿지
// 않으면 베껴 둔 표시를 보이고, 그동안 깬 것은 따로 적어 둔다. 그것은 서버에 올리지 않는다.
// 다시 닿으면 따로 적은 것을 버리고, 서버에 없는 것이 있었으면 다시 깨야 한다고 알린다.
// 서버가 로그인하지 않았다고 답하면(로그아웃, 탈퇴, 로그인이 끝남) 둘 다 지운다.

import { readIds, remove, write } from "../storage.js";

const GUEST_ITEM = "guest-cleared";
const SERVER_ITEM = "member-cleared";
const OFFLINE_ITEM = "member-offline-cleared";

// ---- 로그인하지 않은 사람 ----

// 깬 메모리의 id 목록.
export const guestCleared = () => readIds(GUEST_ITEM) ?? [];

export function markGuestCleared(id) {
  const ids = guestCleared();
  if (!ids.includes(id)) write(GUEST_ITEM, JSON.stringify([...ids, id]));
}

// ---- 로그인한 사람 ----

// 서버가 돌려준 깬 메모리 id를 베껴 둔다. 서버에 닿지 않을 때 깬 것 가운데 서버에 없는 것을 돌려준다.
export function keepServerMarks(ids) {
  write(SERVER_ITEM, JSON.stringify(ids));
  const lost = (readIds(OFFLINE_ITEM) ?? []).filter((id) => !ids.includes(id));
  remove(OFFLINE_ITEM);
  return lost;
}

// 기록을 낸 메모리를 베껴 둔 목록에 더한다.
export function addServerMark(id) {
  const ids = readIds(SERVER_ITEM) ?? [];
  if (!ids.includes(id)) write(SERVER_ITEM, JSON.stringify([...ids, id]));
}

// 서버에 닿지 않을 때 보일 표시. 로그인한 적이 없으면(베껴 둔 것이 없으면) null이다.
export function offlineMarks() {
  const kept = readIds(SERVER_ITEM);
  if (kept === null) return null;
  return [...new Set([...kept, ...(readIds(OFFLINE_ITEM) ?? [])])];
}

// 서버에 닿지 않을 때 깬 메모리를 적는다.
export function markOffline(id) {
  const ids = readIds(OFFLINE_ITEM) ?? [];
  if (!ids.includes(id)) write(OFFLINE_ITEM, JSON.stringify([...ids, id]));
}

export function forgetMarks() {
  remove(SERVER_ITEM);
  remove(OFFLINE_ITEM);
}
