// 로그인 판의 메모리 페이지에서 기록을 다룬다. 공개 판에는 들어가지 않는다.
//
// 로그인했으면 이 메모리의 내 최고 기록 로직을 미리 넣고(로직이 비어 있을 때만), 새 로직을
// 클리어하면 로직과 질문 수를 우리 서버에 기록으로 한 번 낸다. 키와 AI 대화는 보내지 않는다.
// 로그인하지 않았으면 깬 메모리를 이 브라우저에만 남기고, 로그인하면 기록이 서버에 남는다고
// 알린다. 로그인한 적이 있는데 서버에 닿지 않으면 그때 깬 것은 올리지 않고 이 브라우저에 따로 적는다.

import { errorText, me, myRecords, submitRecord } from "./account.js";
import { addServerMark, forgetMarks, markOffline, offlineMarks } from "./cleared.js";
import { browserCleared, markBrowserCleared } from "../progress.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

let memoryInfo = null; // 받아 온 메모리의 번호, 버전, 해시. 기록을 낼 때 쓴다
let member = false; // 기록을 낼 수 있게 로그인했는가
let guest = false; // 로그인하지 않았다고 서버가 답했는가. 서버에 닿지 않으면 어느 쪽도 아니다
let offline = false; // 로그인한 적이 있는데 서버에 닿지 않는가. 그동안 깬 것은 올리지 않는다
let lastSent = null; // 마지막으로 기록에 낸 로직(또는 받아 온 최고 기록). 같은 로직은 다시 내지 않는다

function recordNote(text) {
  $("record-note").textContent = text;
  $("record-note").hidden = !text;
}

// 로그인했으면 이 메모리의 내 최고 기록을 받아 그 로직을 미리 넣는다(로직이 비어 있을 때만).
// memoryReady는 받아 온 메모리 파일(받지 못했으면 null)을 주는 Promise이고,
// addAction은 Python에 넘길 동작을 줄에 세운다. 이 메모리를 깬 적이 있으면 markDone을 부른다.
// 깬 적은 보드의 칩과 같게 본다: 로그인했으면 서버의 내 기록, 아니면 이 브라우저에 남긴 것이다.
// 깬 메모리의 id 목록을 돌려준다. 메모리를 여는 차례를 볼 때 쓴다.
export async function loadRecord(memoryReady, addAction, markDone) {
  memoryReady.then((memory) => {
    if (memory) memoryInfo = { id: memory.id, version: memory.version, hash: memory.hash };
  });
  const { status, data } = await me();
  guest = status === 401;
  if (guest) forgetMarks();
  offline = status === 0 && offlineMarks() !== null;
  const known = guest ? browserCleared() : (offlineMarks() ?? []);
  await memoryReady;
  if (!memoryInfo) return known;
  if ((guest || offline) && known.includes(memoryInfo.id)) markDone();
  if (status !== 200 || data.leaving || !data.terms_ok || data.stopped || data.rename) return known;
  member = true;
  const records = await myRecords();
  if (records.status !== 200) return known;
  const ids = records.data.records.map((record) => record.memory);
  if (ids.includes(memoryInfo.id)) markDone();
  const mine = records.data.records.find(
    (record) => record.memory === memoryInfo.id && record.memory_version === memoryInfo.version,
  );
  if (mine) {
    lastSent = mine.logic.join("\n");
    addAction({ do: "record", lines: mine.logic });
    recordNote(lang.text("page.memory.record_best", { steps: mine.steps }));
  }
  return ids;
}

// 클리어한 로직을 기록으로 낸다. 서버가 다른 시작값으로 다시 돌려 보고 스텝을 센다.
async function sendRecord(state) {
  recordNote(lang.text("page.memory.record_sending"));
  const { status, data } = await submitRecord({
    memory: memoryInfo.id,
    memory_version: memoryInfo.version,
    memory_hash: memoryInfo.hash,
    game_version: GAME_VERSION,
    logic: state.lines,
    questions: state.used,
  });
  if (status !== 200) {
    if (status === 0) markOffline(memoryInfo.id);
    recordNote(lang.text("page.memory.record_failed", { error: errorText(data) }));
    return;
  }
  if (!data.cleared) {
    recordNote(lang.text("page.memory.record_recheck"));
    return;
  }
  addServerMark(memoryInfo.id);
  recordNote(
    data.new_best
      ? lang.text("page.memory.record_new", { steps: data.steps })
      : lang.text("page.memory.record_sent", { best: data.best }),
  );
}

// 로그인했으면 새 로직을 클리어했을 때 한 번 기록을 낸다.
// 로그인하지 않았으면 깬 메모리를 이 브라우저에 남기고 로그인을 권하는 한 줄을 보인다.
// 서버에 닿지 않으면 깬 메모리를 따로 적고 기록되지 않는다고 알린다.
export function drawRecord(state) {
  if ((guest || offline) && !state.cleared) recordNote("");
  if (!state.cleared || !memoryInfo) return;
  if (guest) {
    markBrowserCleared(memoryInfo.id);
    recordNote(lang.text("page.memory.record_guest"));
    return;
  }
  if (offline) {
    markOffline(memoryInfo.id);
    recordNote(lang.text("page.memory.record_offline"));
    return;
  }
  if (!member) return;
  const text = state.lines.join("\n");
  if (text === lastSent) return;
  lastSent = text;
  sendRecord(state);
}
