// 로그인 판에서 로그인한 사람의 열린 페이지가 1분마다 서버에 신호를 보낸다. 서버는 이것으로
// 지금 접속한 사람 수와 오늘 온 사람을 센다. 신호에는 아무것도 담지 않는다.
// 로그인하지 않았거나 서버에 닿지 않으면 아무것도 보내지 않는다.
// 열려 있는 동안 로그아웃되면(다른 곳에서 같은 계정으로 로그인했을 때 등) 로그인 페이지로 간다.

import { me, sendPing } from "./account.js";
import { forgetMarks } from "./cleared.js";

const EVERY = 60_000; // 신호 사이(ms)

let sending = false; // 로그인했다고 서버가 답했는가

async function send() {
  if (!sending) return;
  const { status } = await sendPing();
  if (status !== 401) return;
  sending = false;
  forgetMarks();
  location.href = "login.html";
}

export async function startPing() {
  const { status, data } = await me();
  if (status !== 200 || data.leaving) return;
  sending = true;
  send();
  setInterval(send, EVERY);
}
