// 로그인 판에서 로그인하지 않고 하는 사람의 것을 이 브라우저에만 남긴다.
//
// 남기는 것은 둘뿐이다: `로그인 없이 시작` 안내 창을 본 적이 있는가, 깬 메모리의 id 목록.
// 서버로 보내지 않고, 로그인해도 서버로 옮기지 않는다.

const NOTICE_ITEM = "guest-notice-seen";
const CLEARED_ITEM = "guest-cleared";

// localStorage를 쓸 수 없는 브라우저(꺼 둔 설정)에서도 게임은 돌아야 하므로 실패를 삼킨다.
function read(item) {
  try {
    return localStorage.getItem(item);
  } catch {
    return null;
  }
}

function write(item, value) {
  try {
    localStorage.setItem(item, value);
  } catch {
    // 남기지 못하면 다음에 안내 창이 다시 뜨거나 깬 표시가 없을 뿐이다.
  }
}

export const noticeSeen = () => read(NOTICE_ITEM) === "yes";
export const markNoticeSeen = () => write(NOTICE_ITEM, "yes");

// 깬 메모리의 id 목록. 다른 것이 들어 있으면 버린다.
export function clearedIds() {
  try {
    const ids = JSON.parse(read(CLEARED_ITEM) ?? "[]");
    return Array.isArray(ids) ? ids.filter((id) => Number.isInteger(id)) : [];
  } catch {
    return [];
  }
}

export function markCleared(id) {
  const ids = clearedIds();
  if (!ids.includes(id)) write(CLEARED_ITEM, JSON.stringify([...ids, id]));
}
