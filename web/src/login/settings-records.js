// 로그인 판 설정 창의 내 기록 탭. 로그인한 사람에게만 있다.
//
// 깬 메모리 수, 마지막으로 깬 날, 메모리마다 내 스텝과 모든 회원의 평균과 최소다.
// 아직 깨지 않은 메모리도 줄로 보인다. 탭을 열 때마다 서버에서 새로 받는다.

import { errorText, myStats } from "./account.js";
import { loadPlaces } from "./places.js";
import * as lang from "../lang.js";
import { $, longDay } from "../util.js";

function cell(text, className = "") {
  const item = document.createElement("td");
  item.textContent = text;
  if (className) item.className = className;
  return item;
}

function memoryRow(memory, places) {
  const row = document.createElement("tr");
  const name = document.createElement("th");
  name.scope = "row";
  name.textContent = `${places.get(memory.number) ?? memory.number} ${memory.title}`;
  const mine = memory.steps === null ? cell(lang.text("page.settings.not_yet"), "none") : cell(String(memory.steps));
  const average = memory.average === null ? cell("-", "none") : cell(String(memory.average));
  const fewest = memory.fewest === null ? cell("-", "none") : cell(String(memory.fewest));
  row.append(name, mine, average, fewest);
  return row;
}

export async function drawRecords() {
  const [{ status, data }, places] = await Promise.all([myStats(), loadPlaces()]);
  $("my-error").hidden = status === 200;
  if (status !== 200) {
    $("my-error").textContent = errorText(data);
    return;
  }
  $("my-cleared").textContent = `${data.cleared} / ${data.total}`;
  $("my-last").textContent = data.last_cleared ? longDay(data.last_cleared) : lang.text("page.settings.none_yet");
  $("my-memories").replaceChildren(...data.memories.map((memory) => memoryRow(memory, places)));
}
