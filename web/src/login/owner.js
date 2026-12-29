// 로그인 판에서 이 브라우저의 기록(records.js)이 누구의 것인지 정한다. 공개 판에는 들어가지 않는다.
//
// 로그인했으면 그 회원이다. 회원 번호를 이 브라우저에 적어 두고, 서버에 닿지 않거나 로그인이
// 풀렸을 때도 그 회원의 기록을 쓴다. 그래서 서버 없이도 게임, 차례, 플래시 메모리가 그대로 돈다.
// 로그아웃, 탈퇴, `게스트로 시작`을 누르면 적어 둔 번호를 지운다. 기록은 지우지 않는다.
// 적어 둔 번호가 없으면 게스트("guest")다.
// 회원이면 서버의 내 기록(옛 버전 것도) 가운데 이 브라우저의 것보다 나은 것을 이 브라우저에 더한다.
// 이 브라우저의 기록은 버리지 않는다.

import { me, myRecords } from "./account.js";
import { keepRecord } from "../records.js";
import { read, remove, write } from "../storage.js";

const LAST_ITEM = "last-member";

export const forgetMember = () => remove(LAST_ITEM);

function lastMember() {
  const text = read(LAST_ITEM) ?? "";
  return /^[0-9]{1,18}$/.test(text) ? text : null;
}

// 서버의 기록을 이 브라우저의 것과 합친다. 옛 버전의 기록도 합쳐야 새 브라우저에서도 깬 표시가
// 남는다. 서버에 있는 메모리 id의 집합(recorded), 지금 버전의 스텝 {메모리 id: 스텝}(best),
// 받은 기록 그대로(rows)를 돌려준다.
function mergeServer(owner, records) {
  const recorded = new Set(records.map((record) => record.memory));
  const best = {};
  for (const record of records) {
    if (record.current) best[record.memory] = record.steps;
    keepRecord(owner, record.memory, {
      logic: record.logic,
      lines: record.logic,
      steps: record.steps,
      questions: record.fewest_questions,
      version: record.memory_version,
    });
  }
  return { recorded, best, rows: records };
}

// 서버에 묻기 전에 쓸 주인: 적어 둔 회원 번호, 없으면 게스트.
export const lastOwner = () => lastMember() ?? "guest";

// { owner, member, server, status, data }.
// member는 지금 서버에 기록을 낼 수 있는가, server는 mergeServer가 돌려준 것(못 받으면 null),
// status와 data는 /api/me의 답이다.
export async function findOwner() {
  // 예전에 회원의 깬 표시를 베껴 두던 곳. 이제 쓰지 않으니 지운다.
  remove("member-cleared");
  remove("member-offline-cleared");
  const { status, data } = await me();
  if (status === 200 && Number.isInteger(data.id)) write(LAST_ITEM, String(data.id));
  const owner = lastOwner();
  let member = status === 200 && !data.leaving && data.terms_ok && !data.stopped && !data.rename;
  let server = null;
  if (member) {
    const records = await myRecords();
    if (records.status === 200) server = mergeServer(owner, records.data.records);
    else member = false;
  }
  return { owner, member, server, status, data };
}

// 게스트가 1-1에서 [서버에 기록하기]를 눌러 로그인하러 간 동안, 돌아올 메모리 번호를 둔다.
// 이 탭에만 두고, 메모리 번호 꼴("00")이 아니면 버린다.
const PENDING_ITEM = "record-after-login";

export function markPending(number) {
  try {
    sessionStorage.setItem(PENDING_ITEM, number);
  } catch {
    // 남기지 못하면 로그인한 뒤 시작 화면에 머물 뿐이다
  }
}

// 돌아올 메모리 번호. 없으면 null이다.
export function pending() {
  let text = null;
  try {
    text = sessionStorage.getItem(PENDING_ITEM);
  } catch {
    return null;
  }
  return /^[0-9A-F]{2}$/.test(text ?? "") ? text : null;
}

export function forgetPending() {
  try {
    sessionStorage.removeItem(PENDING_ITEM);
  } catch {
    // 위와 같다
  }
}
