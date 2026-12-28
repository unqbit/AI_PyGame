// 로그인 판 시작 화면 아래의 전체 통계를 그린다. 서버의 /api/stats 하나만 읽는다.
//
// 지금 접속, 오늘 온 사람, 전체 회원, 오늘 깬 수, 메모리마다 깬 사람(차례를 바꿀 수 있다).
// 서버에 닿지 않으면 한 줄로 알리고, 시작 버튼은 그대로 쓴다.

import { publicStats } from "./account.js";
import { loadPlaces } from "./places.js";
import { $ } from "../util.js";

let memories = []; // [{number, title, clearers, ...}]
let places = new Map(); // 메모리 번호 → 화면에 보이는 번호("1-1")
let order = "most"; // most, least, number

// 막대 줄 하나: 이름, 막대, 수. 막대의 길이는 가장 큰 수에 맞춘다.
function barRow(name, value, most) {
  const item = document.createElement("li");
  const label = document.createElement("span");
  label.className = "bar-name";
  label.textContent = name;
  const bar = document.createElement("span");
  bar.className = "bar";
  bar.style.setProperty("--share", most > 0 ? String(value / most) : "0");
  const number = document.createElement("b");
  number.textContent = shown(value);
  item.append(label, bar, number);
  return item;
}

function sorted() {
  const list = [...memories];
  const byNumber = (a, b) => a.number.localeCompare(b.number);
  if (order === "number") return list.sort(byNumber);
  const sign = order === "most" ? -1 : 1;
  return list.sort((a, b) => sign * (a.clearers - b.clearers) || byNumber(a, b));
}

function drawMemories() {
  const most = Math.max(0, ...memories.map((memory) => memory.clearers));
  const rows = sorted().map((memory) => {
    const name = `${places.get(memory.number) ?? memory.number} ${memory.title}`;
    return barRow(name, memory.clearers, most);
  });
  $("memory-clearers").replaceChildren(...rows);
  for (const button of $("memory-sort").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.sort === order));
  }
}

const shown = (value) => value.toLocaleString("ko-KR");

export async function drawStats() {
  for (const button of $("memory-sort").querySelectorAll("button")) {
    button.onclick = () => {
      order = button.dataset.sort;
      drawMemories();
    };
  }
  const [{ status, data }, found] = await Promise.all([publicStats(), loadPlaces()]);
  places = found;
  if (status !== 200) {
    $("stats-error").hidden = false;
    return;
  }
  $("stat-online").textContent = shown(data.online.now);
  $("stat-visitors").textContent = shown(data.visitors.today);
  $("stat-members").textContent = shown(data.members);
  $("stat-today").textContent = shown(data.total.today);
  memories = data.memories;
  drawMemories();
}
