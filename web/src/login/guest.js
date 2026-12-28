// 로그인 없이 시작했다는 표시. 이 브라우저에만 두고 서버로 보내지 않는다.
// 로그인하지 않은 사람의 이름은 모두 GUEST_NAME이고, 언어마다 바꾸지 않는다.

import { read, remove, write } from "../storage.js";

export const GUEST_NAME = "Guest";

const GUEST_ITEM = "guest"; // 표시의 localStorage 이름

// 로그인 없이 시작했으면 true다.
export const isGuest = () => read(GUEST_ITEM) !== null;

export const markGuest = () => write(GUEST_ITEM, "1");

// 로그인하면 지운다. 로그아웃한 뒤에는 처음 온 사람처럼 버튼 둘이 보인다.
export const forgetGuest = () => remove(GUEST_ITEM);
