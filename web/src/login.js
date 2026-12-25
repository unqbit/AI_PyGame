// 로그인 페이지의 시작점이다. 회사를 고르면 서버가 그 회사의 로그인 화면으로 보낸다.
//
// 회사에서 돌아오면 서버가 이 페이지나 보드로 보낸다. 이 페이지는 내 정보를 보고
// 탈퇴를 기다리는 사람에게는 탈퇴 취소를, 약관이 바뀐 사람에게는 새 약관 동의를 먼저 묻는다.
// 서버에 닿지 않으면 로그인 버튼을 끄고 로그인 없이 시작만 남긴다.

import { agree, cancelLeave, errorText, logout, me, startLogin, termsList } from "./account.js";
import { $, longDay } from "./util.js";

// 종류마다 전문을 보이는 페이지.
const PAGES = { terms: "terms.html", privacy: "privacy.html" };

// 뒤로 가기로 로그인 페이지에 다시 오지 않게 지금 페이지를 바꿔 넣는다.
const goToBoard = () => location.replace("board.html");

let terms = []; // 지금 약관 목록. 바뀐 약관에 동의할 때 보낸다

function showError(id, text) {
  $(id).textContent = text;
  $(id).hidden = !text;
}

function setProviders(on) {
  for (const button of document.querySelectorAll("#providers button")) button.disabled = !on;
}

// 바뀐 약관 줄: 이름, 시행일, 전문 보기, 그 아래 바뀐 점 요약. 요약이 비어 있으면 줄만 있다.
function changedRow(item) {
  const row = document.createElement("li");
  row.append(`${item.name} · 시행일 ${longDay(item.effective)} `);
  const link = document.createElement("a");
  link.href = PAGES[item.kind] ?? `terms.html?kind=${item.kind}`;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = "전문 보기";
  row.append(link);
  if (item.changes.length > 0) {
    const changes = document.createElement("ul");
    changes.className = "changes";
    for (const text of item.changes) {
      const change = document.createElement("li");
      change.textContent = text;
      changes.append(change);
    }
    row.append(changes);
  }
  return row;
}

// 내가 동의한 판과 다른 약관만 보인다.
async function askToAgree(member) {
  terms = await termsList();
  const changed = terms.filter((item) => member.agreed[item.kind]?.version !== item.version);
  $("changed-list").replaceChildren(...changed.map(changedRow));
  showError("changed-error", terms.length === 0 ? errorText({ error: "offline" }) : "");
  $("changed").showModal();
}

// 로그인한 사람의 다음 화면을 고른다. 탈퇴 대기를 바뀐 약관보다 먼저 묻는다.
function next(member) {
  if (member.leaving) {
    $("leaving-note").textContent =
      `${longDay(member.leaving)}에 닉네임과 계정 정보가 지워져요. 탈퇴를 취소하면 그대로 이어서 할 수 있어요.`;
    $("leaving").showModal();
  } else if (!member.terms_ok) {
    askToAgree(member);
  } else {
    goToBoard();
  }
}

async function start() {
  if (new URLSearchParams(location.search).get("error") === "login") {
    showError("login-error", "로그인하지 못했어요. 다시 해 주세요.");
  }
  setProviders(false);
  const { status, data } = await me();
  if (status === 200) {
    next(data);
    return;
  }
  if (status === 401) {
    setProviders(true);
    return;
  }
  showError("login-error", "서버에 닿지 않아 지금은 로그인할 수 없어요. 로그인 없이 시작할 수 있어요.");
}

for (const button of document.querySelectorAll("#providers button")) {
  button.onclick = () => startLogin(button.id);
}

// 탈퇴 대기와 바뀐 약관은 고르기 전에는 닫히지 않는다.
$("leaving").oncancel = (event) => event.preventDefault();
$("changed").oncancel = (event) => event.preventDefault();

async function logOutHere(dialog) {
  await logout();
  $(dialog).close();
  setProviders(true);
}

$("leaving-out").onclick = () => logOutHere("leaving");
$("leaving-cancel").onclick = async () => {
  const { status, data } = await cancelLeave();
  if (status !== 200) {
    showError("leaving-error", errorText(data));
    return;
  }
  $("leaving").close();
  next(data);
};

$("changed-no").onclick = () => logOutHere("changed");
$("changed-yes").onclick = async () => {
  const { status, data } = await agree(terms);
  if (status === 200) {
    $("changed").close();
    $("agreed").showModal();
    return;
  }
  // 그사이 약관이 또 바뀌었으면 새 목록으로 다시 묻는다.
  showError("changed-error", errorText(data));
  if (data.error === "terms_old") {
    const fresh = await me();
    if (fresh.status === 200) {
      $("changed").close();
      await askToAgree(fresh.data);
      showError("changed-error", errorText(data));
    }
  }
};
$("agreed-close").onclick = () => $("agreed").close();
$("agreed").onclose = goToBoard;

start();
