// 설정 창을 열고 닫고, 탭을 바꾼다. 탭마다 그리는 일은 그 탭의 파일이 한다.
//   AI 키: settings/keys-tab.js (두 판)
//   계정: login/settings-account.js, 내 기록: login/settings-records.js (로그인 판)
//   약관: 링크 둘뿐이라 파일이 없다 (로그인 판)
// 창은 보던 화면 위에 뜨고, X나 Esc로 닫으면 보던 화면이 그대로 있다. 탭은 좌우 화살표로도 바꾼다.
// 공개 판은 AI 키 탭뿐이라 탭 줄이 없다.

import { loadAccount, setupAccount } from "../login/settings-account.js";
import { drawRecords } from "../login/settings-records.js";
import { drawKeys, setupKeys, showNewKey } from "./keys-tab.js";
import { $ } from "../util.js";

let shown = ["keys"]; // 지금 보이는 탭의 이름들
let tab = null; // 고른 탭. 처음 열면 맨 앞 탭(로그인 판은 계정)이다

function panels() {
  return [...document.querySelectorAll("#settings [role=tabpanel]")];
}

// 탭 하나를 보인다. 그 탭의 내용은 열 때마다 새로 그린다.
async function showTab(name) {
  tab = name;
  for (const panel of panels()) panel.hidden = panel.id !== `panel-${name}`;
  if (LOGIN_EDITION) {
    for (const button of $("settings-tabs").querySelectorAll("[role=tab]")) {
      const picked = button.dataset.tab === name;
      button.setAttribute("aria-selected", String(picked));
      button.tabIndex = picked ? 0 : -1;
    }
  }
  if (name === "keys") await drawKeys();
  if (LOGIN_EDITION && name === "records") await drawRecords();
}

// 좌우 화살표로 옆 탭으로 간다.
function moveTab(event) {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
  if (!step) return;
  event.preventDefault();
  const next = shown[(shown.indexOf(tab) + step + shown.length) % shown.length];
  showTab(next);
  $(`tab-${next}`).focus();
}

// 설정 창을 연다. want는 먼저 보일 탭이고, addKey면 AI 키 탭의 새 키 칸을 열어 둔다.
export async function openSettings(want = null, addKey = false) {
  if (LOGIN_EDITION) {
    shown = await loadAccount();
    for (const button of $("settings-tabs").querySelectorAll("[role=tab]")) {
      button.hidden = !shown.includes(button.dataset.tab);
    }
  }
  if (!$("settings").open) $("settings").showModal();
  const first = shown.includes(want) ? want : shown.includes(tab) ? tab : shown[0];
  await showTab(first);
  showNewKey(addKey);
  if (!addKey) $(LOGIN_EDITION ? `tab-${first}` : "settings-close").focus();
}

// 창의 버튼을 단다. 페이지마다 한 번 부른다. 윗줄의 `설정`(#to-settings)이 창을 연다.
// models는 AI 키 탭이 모델 목록을 부를 때 쓴다(modellist.js). AI에 연결할 수 있는 메모리 페이지만
// 넘긴다. 다른 페이지가 넘기면 연결이 막혀 늘 닿지 못한 것으로 보인다.
export function setupSettings(models = null) {
  setupKeys(models);
  if (LOGIN_EDITION) {
    setupAccount();
    for (const button of $("settings-tabs").querySelectorAll("[role=tab]")) {
      button.onclick = () => showTab(button.dataset.tab);
    }
    $("settings-tabs").addEventListener("keydown", moveTab);
  }
  $("settings-close").onclick = () => $("settings").close();
  // 창 바깥(흐린 바탕)을 누르면 닫는다.
  $("settings").addEventListener("click", (event) => {
    if (event.target === $("settings")) $("settings").close();
  });
  $("to-settings").onclick = (event) => {
    event.preventDefault();
    openSettings();
  };
}
