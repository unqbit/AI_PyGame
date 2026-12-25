// 로그인 판 시작 화면 아래의 전체 통계를 그린다. 서버의 /api/stats 하나만 읽는다.
//
// 지금 접속, 오늘 온 사람, 전체 회원, 오늘 깬 수, 메모리마다 깬 사람(차례를 바꿀 수 있다),
// 최근 30일 동안 누른 동작. 서버에 닿지 않으면 한 줄로 알리고, 시작 버튼은 그대로 쓴다.

import { publicStats } from "./account.js";
import { $ } from "./util.js";

// 동작 이름을 화면 글로. 서버가 세는 이름과 같다.
const ACTION_NAMES = {
  board_choose: "보드 · 고르기",
  board_explain: "보드 · 설명",
  board_enter: "보드 · 열기",
  play: "재생",
  stop: "멈춤",
  step_back: "한 스텝 뒤로",
  step_forward: "한 스텝 앞으로",
  speed: "속도",
  full: "전체 화면",
  to_cursor: "커서로",
  retry: "다시 하기",
  leave: "나가기",
  tab_logic: "로직 탭",
  tab_chat: "AI 대화 탭",
  change_ai: "AI 바꾸기",
  resend: "다시 보내기",
  rename: "닉네임 바꾸기",
  logout: "로그아웃",
  terms_view: "약관 보기",
};

let memories = []; // [{number, title, clearers, ...}]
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
  number.textContent = value.toLocaleString("ko-KR");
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
  const rows = sorted().map((memory) => barRow(`${memory.number} ${memory.title}`, memory.clearers, most));
  $("memory-clearers").replaceChildren(...rows);
  for (const button of $("memory-sort").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.sort === order));
  }
}

function drawActions(counts) {
  const list = Object.entries(ACTION_NAMES).map(([name, label]) => [label, counts[name] ?? 0]);
  list.sort((a, b) => b[1] - a[1]);
  const most = Math.max(0, ...list.map(([, value]) => value));
  $("action-counts").replaceChildren(...list.map(([label, value]) => barRow(label, value, most)));
}

const shown = (value) => value.toLocaleString("ko-KR");

export async function drawStats() {
  for (const button of $("memory-sort").querySelectorAll("button")) {
    button.onclick = () => {
      order = button.dataset.sort;
      drawMemories();
    };
  }
  const { status, data } = await publicStats();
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
  drawActions(data.actions.days30);
}
