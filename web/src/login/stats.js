// 로그인 판 대시보드의 통계 카드 둘을 그린다.
//
// 서버의 /api/stats 하나만 읽는다. 첫 카드는 접속 중, 오늘 방문, 회원, 오늘 통과의 수 한 줄이고,
// 둘째 카드는 최근 7일의 방문을 날마다 막대 하나로 보인다. 막대 위에 수, 아래에 요일이 있고,
// 방문이 없는 날도 자리가 있다. 막대 높이는 7일 가운데 가장 많은 날에 맞춘다.
// 서버에 닿지 않으면 카드 없이 한 줄로 알린다. 시작 버튼은 그대로 쓴다.

import { publicStats } from "./account.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

const count = (n) => Number(n).toLocaleString("ko-KR");

// 날짜("2026-12-29")의 요일 한 글자("화").
function weekday(day) {
  const index = new Date(`${day}T00:00:00`).getDay();
  return lang.text("page.start.weekdays")[index];
}

// 하루의 막대: 수, 막대, 요일. 오늘의 막대는 진하다.
function dayBar(one, most, today) {
  const item = document.createElement("li");
  if (today) item.className = "today";
  const number = document.createElement("span");
  number.className = "bar-count";
  number.textContent = count(one.count);
  const track = document.createElement("span");
  track.className = "bar-track";
  const bar = document.createElement("span");
  bar.className = "bar";
  bar.style.height = most > 0 ? `${(one.count / most) * 100}%` : "0%";
  track.append(bar);
  const name = document.createElement("span");
  name.className = "bar-day";
  name.textContent = weekday(one.day);
  item.append(number, track, name);
  return item;
}

function drawNumbers(data) {
  $("num-online").textContent = count(data.online.now);
  $("num-visitors").textContent = count(data.visitors.today);
  $("num-members").textContent = count(data.members);
  $("num-passed").textContent = count(data.total.today);
}

function drawVisits(daily) {
  const most = Math.max(0, ...daily.map((one) => one.count));
  const bars = daily.map((one, index) => dayBar(one, most, index === daily.length - 1));
  $("visit-bars").replaceChildren(...bars);
}

export async function drawStats() {
  try {
    const { status, data } = await publicStats();
    if (status !== 200) throw new Error(String(status));
    drawNumbers(data);
    drawVisits(data.visitors.daily);
    $("stat-cards").hidden = false;
  } catch (err) {
    console.warn("loading the stats failed:", err?.message ?? "");
    $("stats-error").hidden = false;
  }
}
