// 로그인 판의 메모리 페이지에서 서버 기록과 그 안내를 다룬다. 공개 판에는 들어가지 않는다.
//
// 깬 로직은 누구나 이 브라우저에 먼저 남긴다(records.js, memory.js가 한다). 이 파일은 그다음이다.
//   회원: 새 로직을 클리어하면 바로 서버에 낸다. 서버는 보드의 차례로 1-1부터 빈칸 없이 받으므로,
//     앞이 비어 있으면 내지 않고 `2-3부터 서버에 기록할 수 있어요`처럼 비어 있는 첫 메모리를 알린다.
//     서버에 닿지 않으면 `이 브라우저에 기록했어요`와 [서버에 기록하기]를 보인다.
//   게스트: `이 브라우저에 기록했어요`. 다음 차례가 늘 맨 앞 메모리이므로 거기서만 버튼이 있다.
//     누르면 로그인하고 이 메모리로 돌아와 방금 깬 것 하나를 낸다. 다른 게스트 기록은 옮기지 않는다.
// 서버에 없는 기록은 메모리에 다시 들어와도 같은 안내가 보인다. 버튼은 이 메모리 하나만 낸다.
// 모아 두었다가 저절로 보내지는 않는다. 키와 AI 대화는 보내지 않는다.

import { errorText, submitRecord } from "./account.js";
import { findOwner, forgetPending, markPending, pending } from "./owner.js";
import { memoriesInOrder } from "../progress.js";
import { keepRecord, readRecords } from "../records.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

let info = null; // 이 메모리: { id, version, hash, number }
let list = null; // board.json
let who = null; // findOwner가 돌려준 것
let lastSent = null; // 마지막으로 서버에 낸 펼친 로직. 같은 로직은 다시 내지 않는다

function note(text, button = false) {
  $("record-note").textContent = text;
  $("record-note").hidden = !text;
  $("record-send").hidden = !button;
}

// 서버가 이 메모리를 받지 않을 때, 보드에서 비어 있는 첫 메모리. 받으면 null이다.
// 이미 서버에 있는 메모리는 언제든 받는다.
function firstGap() {
  if (who.server.recorded.has(info.id)) return null;
  for (const memory of memoriesInOrder(list)) {
    if (memory.id === info.id) return null;
    if (!who.server.recorded.has(memory.id)) return memory;
  }
  return null;
}

function gapNote(gap) {
  note(lang.text("page.memory.record_gap", { place: gap.place }));
}

// 서버에 없는 기록의 안내. 회원이었던 사람(로그인이 풀렸거나 서버에 닿지 않음)과, 맨 앞 메모리의
// 게스트에게만 버튼이 있다.
function browserNote() {
  const first = memoriesInOrder(list)[0];
  note(lang.text("page.memory.record_browser"), who.owner !== "guest" || first?.id === info.id);
}

// 이 메모리의 기록 하나를 서버에 낸다. 서버가 다른 시작값으로 다시 돌려 보고 스텝을 센다.
async function send(record) {
  if (!record) return;
  lastSent = record.lines.join("\n");
  note(lang.text("page.memory.record_sending"));
  const { status, data } = await submitRecord({
    memory: info.id,
    memory_version: info.version,
    memory_hash: info.hash,
    game_version: GAME_VERSION,
    logic: record.lines,
    questions: record.questions,
  });
  if (status === 0) {
    browserNote();
  } else if (status === 409 && data.error === "not_next" && firstGap()) {
    gapNote(firstGap());
  } else if (status !== 200) {
    note(lang.text("page.memory.record_failed", { error: errorText(data) }));
  } else if (!data.cleared) {
    note(lang.text("page.memory.record_recheck"));
  } else {
    who.server.recorded.add(info.id);
    who.server.best[info.id] = data.best;
    const text = data.new_best
      ? lang.text("page.memory.record_new", { steps: data.steps })
      : lang.text("page.memory.record_sent", { best: data.best });
    note(text);
  }
}

// 회원이 이 브라우저의 기록을 내려 한다. 앞이 비어 있으면 알리기만 한다.
function sendIfNext(record) {
  const gap = firstGap();
  if (gap) gapNote(gap);
  else send(record);
}

// [서버에 기록하기]. 로그인하지 않았으면 로그인하러 가고, 돌아오면 이 메모리를 낸다.
async function pressSend() {
  $("record-send").disabled = true;
  who = await findOwner();
  $("record-send").disabled = false;
  if (who.member) {
    sendIfNext(readRecords(who.owner)[info.id]);
  } else if (who.status === 401) {
    markPending(info.number);
    location.href = "login.html";
  } else {
    note(lang.text("page.memory.record_failed", { error: errorText(who.data) }), true);
  }
}

// 게스트로 1-1을 깨고 로그인해 돌아왔다. 방금 깬 게스트의 기록 하나를 낸다. 내 기록보다 나으면
// 내 기록으로도 남긴다.
function sendPending() {
  forgetPending();
  const record = readRecords("guest")[info.id] ?? readRecords(who.owner)[info.id];
  if (!record) return;
  keepRecord(who.owner, info.id, record);
  sendIfNext(record);
}

// 메모리 페이지가 메모리, 그 번호("00"), 보드 목록, 기록의 주인을 받은 뒤 한 번 부른다. 이 메모리에
// 남긴 기록이 있으면 그 안내를 보인다.
export function startRecord(memory, number, boardList, owner) {
  info = { id: memory.id, version: memory.version, hash: memory.hash, number };
  list = boardList;
  who = owner;
  $("record-send").onclick = pressSend;
  if (who.member && pending() === info.number) {
    sendPending();
    return;
  }
  const mine = readRecords(who.owner)[info.id];
  if (!mine) return;
  if (!who.member) {
    browserNote();
    return;
  }
  const best = who.server.best[info.id];
  if (best !== undefined && best <= mine.steps) {
    lastSent = mine.lines.join("\n");
    note(lang.text("page.memory.record_best", { steps: best }));
  } else {
    const gap = firstGap();
    if (gap) gapNote(gap);
    else note(lang.text("page.memory.record_browser"), true);
  }
}

// 새 로직을 클리어하고 이 브라우저에 남긴 뒤 부른다. record는 이 메모리의 기록이다.
export function clearedRecord(record) {
  if (!info) return;
  if (!who.member) {
    browserNote();
    return;
  }
  if (record.lines.join("\n") === lastSent) return;
  sendIfNext(record);
}
