// 이용약관과 개인정보 처리방침 페이지의 시작점이다.
//
// 설정에서 오면 주소에 ?mine이 붙고, 내가 언제 동의했는지 한 줄로 알린다.

import { account } from "./account.js";
import { $ } from "./util.js";

const { loggedIn, agreedOn } = account();
if (location.search === "?mine" && loggedIn && agreedOn) {
  const day = new Date(agreedOn).toLocaleDateString("ko-KR", { dateStyle: "long" });
  $("mine").textContent = `내가 동의한 내용이에요. ${day}에 동의했어요.`;
  $("mine").hidden = false;
}

// 새 탭으로 열렸으면 돌아갈 곳이 없으므로 탭을 닫는다.
$("back").onclick = () => {
  if (history.length > 1) history.back();
  else window.close();
};
