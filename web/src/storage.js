// 이 브라우저의 localStorage를 읽고 쓴다.
//
// localStorage를 쓸 수 없는 브라우저(꺼 둔 설정)에서도 게임은 돌아야 하므로 실패를 삼킨다.
// 남기지 못하면 안내 창이 다시 뜨거나 깬 표시가 없을 뿐이다.

export function read(item) {
  try {
    return localStorage.getItem(item);
  } catch {
    return null;
  }
}

export function write(item, value) {
  try {
    localStorage.setItem(item, value);
  } catch {
    // 위와 같다
  }
}

export function remove(item) {
  try {
    localStorage.removeItem(item);
  } catch {
    // 위와 같다
  }
}

// 메모리 id 목록을 읽는다. 없으면 null, 다른 것이 들어 있으면 빈 목록이다.
export function readIds(item) {
  const text = read(item);
  if (text === null) return null;
  try {
    const ids = JSON.parse(text);
    return Array.isArray(ids) ? ids.filter((id) => Number.isInteger(id)) : [];
  } catch {
    return [];
  }
}
