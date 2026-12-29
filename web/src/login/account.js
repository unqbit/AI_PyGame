// 로그인 판의 페이지가 우리 서버의 /api/에 묻는 함수들이다. 화면은 이 함수들만 부른다.
//
// 서버에는 로그인, 닉네임, 약관 동의, 기록, 열린 페이지의 신호만 보낸다.
// API 키와 AI 대화, 질문은 보내지 않는다.
// 서버에 닿지 않아도 함수는 예외를 던지지 않고 { status: 0 }을 돌려준다. 그러면 화면은
// 로그인 없이 하는 것처럼 게임을 그대로 돌린다.

import * as lang from "../lang.js";

// 서버에 묻는다. 돌려주는 것: { status, data }. status는 HTTP 상태이고 닿지 않으면 0이다.
// data는 받은 JSON이고, 오류면 { error: "코드" }다.
async function call(method, path, body) {
  const options = { method, headers: {}, credentials: "same-origin", cache: "no-store" };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  try {
    const answer = await fetch(path, options);
    const text = await answer.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { error: "server" };
    }
    return { status: answer.status, data };
  } catch {
    return { status: 0, data: { error: "offline" } };
  }
}

// 내 정보. 로그인하지 않았으면 status 401, 서버에 닿지 않으면 0이다.
export const me = () => call("GET", "/api/me");

// 로그인을 시작한다. 서버가 고른 회사의 로그인 화면으로 보낸다.
export function startLogin(company) {
  location.href = `/api/auth/${company}`;
}

// 지금 약관 목록: [{ kind, name, version, effective }]. 서버에 닿지 않으면 빈 목록이다.
export async function termsList() {
  const { status, data } = await call("GET", "/api/terms");
  return status === 200 ? data.terms : [];
}

// 약관 하나의 지금 판: { kind, version, effective, content }.
export const termsText = (kind) => call("GET", `/api/terms/${kind}`);

// 약관 목록을 동의할 때 보내는 꼴({종류: 판})로 바꾼다.
function versionsOf(terms) {
  const versions = {};
  for (const item of terms) versions[item.kind] = item.version;
  return versions;
}

export const signUp = (nickname, terms) =>
  call("POST", "/api/signup", { nickname, agree: { age: true, ...versionsOf(terms) } });
export const agree = (terms) => call("POST", "/api/me/agree", versionsOf(terms));
export const rename = (nickname) => call("PATCH", "/api/me", { nickname });
export const logout = () => call("POST", "/api/logout");
export const leave = () => call("POST", "/api/me/leave");
export const cancelLeave = () => call("DELETE", "/api/me/leave");
export const submitRecord = (record) => call("POST", "/api/records", record);
export const myRecords = () => call("GET", "/api/records/me");

// 전체 통계와 내 스텝.
export const publicStats = () => call("GET", "/api/stats");
export const myStats = () => call("GET", "/api/stats/me");

// 열린 페이지의 신호. 담는 것은 없다.
export const sendPing = () => call("POST", "/api/stats/ping", {});

// 지금 보일 공지. 서버에 닿지 않으면 빈 목록이다.
export async function notices() {
  const { status, data } = await call("GET", "/api/notices");
  return status === 200 ? data.notices : [];
}

// 서버가 돌려준 오류 코드를 화면 글로 바꾼다.
const ERRORS = {
  offline: lang.text("page.account.offline"),
  login: lang.text("page.account.login"),
  signup: lang.text("page.account.signup"),
  nickname: lang.text("page.account.nickname"),
  nickname_reserved: lang.text("page.account.nickname_reserved"),
  nickname_taken: lang.text("page.account.nickname_taken"),
  nickname_locked: lang.text("page.account.nickname_locked"),
  nickname_tries: lang.text("page.account.nickname_tries"),
  already_member: lang.text("page.account.already_member"),
  terms_old: lang.text("page.account.terms_old"),
  agree: lang.text("page.account.agree"),
  slow: lang.text("page.account.slow"),
  leaving: lang.text("page.account.leaving"),
  stopped: lang.text("page.account.stopped"),
  rename: lang.text("page.account.rename"),
  blocked: lang.text("page.account.blocked"),
  not_next: lang.text("page.account.not_next"),
};

export function errorText(data) {
  return ERRORS[data?.error] ?? lang.text("page.account.other");
}

// 이름표에는 보이지만 화면에 보이지 않는 글자들. 서버도 같은 글자를 막는다.
const INVISIBLE = /[ᅟᅠㅤﾠ͏឴឵᠋-᠍᠏︀-️\u{E0100}-\u{E01EF}]/u;

// 쓸 수 있는 닉네임이면 앞뒤 빈칸을 빼고 NFC로 맞춘 이름을, 아니면 빈 글을 돌려준다.
// 문자, 결합 문자, 숫자, 밑줄만 되고, 결합 문자는 앞 글자에 붙여 센다. 겹치는지는 서버가 본다.
export function goodNickname(text) {
  const name = text.trim().normalize("NFC");
  const points = [...name];
  if (points.length === 0 || points.length > 24) return "";
  if (!/^[\p{L}\p{M}\p{N}_]+$/u.test(name) || INVISIBLE.test(name)) return "";
  if (/^\p{M}/u.test(name)) return "";
  const length = points.filter((char) => !/\p{M}/u.test(char)).length;
  return length >= 2 && length <= 12 ? name : "";
}
