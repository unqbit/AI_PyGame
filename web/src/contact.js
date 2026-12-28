import * as lang from "./lang.js";

// 문의할 곳. 여기만 바꾸면 보드의 알림과 로그인 페이지의 안내가 함께 바뀐다.
const CONTACT = {
  name: lang.text("page.common.contact"),
  href: "https://github.com/unqbit/AI_PyGame/issues",
};

// 문의할 곳으로 가는 링크를 a에 채운다.
export function fillContact(link) {
  link.href = CONTACT.href;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = CONTACT.name;
}
