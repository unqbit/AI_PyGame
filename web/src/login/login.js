// 로그인 페이지의 시작점이다. 회사를 고르면 서버가 그 회사의 로그인 화면으로 보낸다.
//
// 회사에서 돌아오면 서버가 이 페이지나 시작 화면으로 보낸다. 이 페이지는 내 정보를 보고
// 탈퇴를 기다리는 사람에게는 탈퇴 취소를, 약관이 바뀐 사람에게는 새 약관 동의를 먼저 묻는다.
// 운영자가 닉네임을 바꾸라고 했으면 새 닉네임을 정해야 시작 화면으로 간다. 정지 중에는 바꿀 수
// 없으니 묻지 않고 시작 화면으로 보낸다. 보드가 정지의 까닭을 보인다.
// 서버에 닿지 않으면 로그인 버튼을 끄고 게스트로 시작만 남긴다. 게스트로 시작은 서버에
// 묻지 않고 그 표시를 이 브라우저에 두고 시작 화면으로 간다. 로그인하면 그 표시를 지운다.
// 영구 정지로 다시 가입을 막은 계정이면 서버가 막은 번호를 붙여 이 페이지로 보낸다.

import { agree, cancelLeave, errorText, goodNickname, logout, me, rename, startLogin, termsList } from "./account.js";
import { fillContact } from "../contact.js";
import { forgetGuest, markGuest } from "./guest.js";
import { forgetMember } from "./owner.js";
import * as lang from "../lang.js";
import { $, longDay } from "../util.js";

// 종류마다 전문을 보이는 페이지.
const PAGES = { terms: "terms.html", privacy: "privacy.html" };

// 뒤로 가기로 로그인 페이지에 다시 오지 않게 지금 페이지를 바꿔 넣는다.
const goToStart = () => location.replace("./");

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
  row.append(lang.text("page.login.term_row", { name: item.name, day: longDay(item.effective) }));
  const link = document.createElement("a");
  link.href = PAGES[item.kind] ?? `terms.html?kind=${item.kind}`;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = lang.text("page.login.full_text");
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
    $("leaving-note").textContent = lang.text("page.login.leaving_note", { day: longDay(member.leaving) });
    $("leaving").showModal();
  } else if (!member.terms_ok) {
    askToAgree(member);
  } else if (member.rename && !member.stopped) {
    $("must-rename-why").textContent = lang.text("page.login.rename_why", { reason: member.rename.reason });
    $("must-rename").showModal();
  } else {
    goToStart();
  }
}

async function start() {
  const query = new URLSearchParams(location.search);
  if (query.get("error") === "login") {
    showError("login-error", lang.text("page.login.failed"));
  }
  if (query.get("error") === "both") {
    showError("login-error", lang.text("page.login.already"));
  }
  const blocked = query.get("blocked") ?? "";
  if (/^[0-9]{1,18}$/.test(blocked)) {
    $("blocked-number").textContent = blocked;
    fillContact($("blocked-contact"));
    $("blocked").hidden = false;
  }
  setProviders(false);
  const { status, data } = await me();
  if (status === 200) {
    forgetGuest();
    next(data);
    return;
  }
  if (status === 401) {
    setProviders(true);
    return;
  }
  showError("login-error", lang.text("page.login.offline"));
}

for (const button of document.querySelectorAll("#providers button")) {
  button.onclick = () => startLogin(button.id);
}

// 탈퇴 대기, 바뀐 약관, 닉네임 바꾸기 요구는 고르기 전에는 닫히지 않는다.
$("leaving").oncancel = (event) => event.preventDefault();
$("changed").oncancel = (event) => event.preventDefault();
$("must-rename").oncancel = (event) => event.preventDefault();

async function logOutHere(dialog) {
  await logout();
  forgetMember();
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
$("must-rename-out").onclick = () => logOutHere("must-rename");
$("must-rename-name").oninput = () => {
  $("must-rename-yes").disabled = !goodNickname($("must-rename-name").value);
};
$("must-rename-form").onsubmit = async (event) => {
  event.preventDefault();
  $("must-rename-yes").disabled = true;
  const { status, data } = await rename(goodNickname($("must-rename-name").value));
  if (status === 200) {
    $("must-rename").close();
    next(data);
    return;
  }
  $("must-rename-note").textContent = errorText(data);
};
$("agreed-close").onclick = () => $("agreed").close();
$("agreed").onclose = goToStart;

// 링크가 시작 화면으로 가기 전에 표시를 남긴다. 그래야 시작 화면이 바로 그 모습이다.
// 회원이었던 번호를 지워, 그 뒤의 기록은 게스트의 것이 된다.
$("as-guest").onclick = () => {
  markGuest();
  forgetMember();
};

start();
