// 로그인 판 설정 페이지의 약관 부분이다. 키 부분은 settings.js가 맡는다.
// 닉네임, 로그아웃, 탈퇴는 마이페이지(mypage.js)에 있다.
//
// 로그인했는지는 서버에 묻는다. 로그인했으면 약관 링크가 내가 언제 동의했는지 보이는 쪽으로 간다.
// 서버에 닿지 않으면 로그인하지 않은 것처럼 보인다.

import { me } from "./account.js";
import { startPing } from "./ping.js";
import { $ } from "./util.js";

async function load() {
  const { status, data } = await me();
  if (status === 200 && (data.leaving || !data.terms_ok || (data.rename && !data.stopped))) {
    // 탈퇴 대기, 바뀐 약관, 닉네임 바꾸기 요구는 로그인 페이지가 먼저 묻는다.
    location.replace("login.html");
    return;
  }
  if (status !== 200) return;
  $("to-terms").href = "terms.html?mine";
  $("to-privacy").href = "privacy.html?mine";
}

load();
startPing("settings");
