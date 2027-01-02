// 깬 메모리의 내 로직을 이 브라우저에 사람마다 남긴다. 두 판이 같이 쓴다.
//
// 사람(owner)은 "guest"(로그인하지 않은 사람. 공개 판은 모두)이거나 회원 번호다. 사람마다
// localStorage의 "records-guest", "records-12" 같은 이름에 {메모리 id: 기록}을 둔다. 그래서 한
// 브라우저를 여럿이 써도 섞이지 않는다. 기록은 이 꼴이다.
//   { logic: 로직 탭에 보인 줄, lines: 기본 명령으로 펼친 줄, steps, questions, version }
// 같은 메모리를 다시 깨면 스텝이 더 적을 때만 바꾼다. 메모리의 버전이 올라갔으면 새 것으로 바꾼다.
// 깬 메모리의 표시, 메모리를 여는 차례, 얻은 명령의 몸통이 모두 이 기록에서 나온다.

import { memoriesInOrder } from "./progress.js";
import { read, readIds, write } from "./storage.js";

const itemOf = (owner) => `records-${owner}`;

// 예전에 게스트의 깬 메모리 id만 남기던 곳. 깬 표시와 차례에만 쓰고 새로 쓰지 않는다.
const OLD_GUEST_ITEM = "guest-cleared";

const isLines = (value) => Array.isArray(value) && value.every((line) => typeof line === "string");

function goodRecord(record) {
  if (!record || typeof record !== "object") return false;
  if (!isLines(record.logic) || !isLines(record.lines)) return false;
  return Number.isInteger(record.steps) && Number.isInteger(record.version);
}

// 이 사람의 기록 {메모리 id: 기록}. 없거나 깨진 것은 뺀다.
export function readRecords(owner) {
  let found;
  try {
    found = JSON.parse(read(itemOf(owner)) ?? "{}");
  } catch {
    return {};
  }
  const records = {};
  if (!found || typeof found !== "object") return records;
  for (const [id, record] of Object.entries(found)) {
    if (/^[0-9]+$/.test(id) && goodRecord(record)) records[id] = record;
  }
  return records;
}

// 더 나은 기록이면 남기고 true를 돌려준다.
export function keepRecord(owner, id, record) {
  const records = readRecords(owner);
  const old = records[id];
  const better = !old || record.version > old.version || (record.version === old.version && record.steps < old.steps);
  if (!better) return false;
  records[id] = record;
  write(itemOf(owner), JSON.stringify(records));
  return true;
}

// 이 사람이 깬 메모리 id의 집합.
export function clearedIds(owner) {
  const ids = Object.keys(readRecords(owner)).map(Number);
  if (owner === "guest") ids.push(...(readIds(OLD_GUEST_ITEM) ?? []));
  return new Set(ids);
}

// 이 메모리(number)에서 쓸 수 있는 얻은 명령의 몸통 {명령 id: 펼친 줄}. 보드에서 이 메모리보다
// 앞에 있고 깬 기록이 있는 메모리의 명령만 준다. list는 board.json이다.
export function earnedBodies(list, records, number) {
  const order = memoriesInOrder(list);
  const here = order.findIndex((memory) => memory.number === number);
  const bodies = {};
  for (const command of list.earned ?? []) {
    const from = order.findIndex((memory) => memory.id === command.from);
    const record = records[command.from];
    if (record && from >= 0 && from < here) bodies[command.id] = record.lines;
  }
  return bodies;
}

// 얻은 명령마다 { id, name, meaning, memory(board.json의 메모리), steps, logic(로직 탭에 보인 줄),
// lines(기본 명령으로 펼친 줄) }.
// 깬 기록이 있는 것만 보드의 차례로 준다.
export function earnedCards(list, records) {
  const cards = [];
  for (const command of list.earned ?? []) {
    const memory = list.memories.find((item) => item.id === command.from);
    const record = records[command.from];
    if (memory && record) {
      cards.push({
        id: command.id,
        name: command.name,
        meaning: command.meaning,
        memory,
        steps: record.steps,
        logic: record.logic,
        lines: record.lines,
      });
    }
  }
  return cards;
}
