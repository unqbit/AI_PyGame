// 첫 로그인 페이지의 시작점이다. 닉네임을 정하고 모두 체크해야 가입하기가 켜진다.
//
// 로그인한 회사에서 돌아온 사람만 온다. 그 사람인지는 서버가 가입 쿠키로 본다.

import { errorText, goodNickname, signUp, termsList } from "./account.js";
import * as lang from "../lang.js";
import { $ } from "../util.js";

// 약관 종류마다 동의 줄에 보일 이름. 없는 종류는 서버가 알려 준 이름을 쓴다.
const LABELS = { privacy: lang.text("page.welcome.privacy_use") };
// 종류마다 전문을 보이는 페이지.
const PAGES = { terms: "terms.html", privacy: "privacy.html" };

let terms = [];

const required = () => [...document.querySelectorAll(".required")];

function draw() {
  const boxes = required();
  const checked = boxes.filter((box) => box.checked).length;
  $("agree-all").checked = checked === boxes.length;
  $("agree-all").indeterminate = checked > 0 && checked < boxes.length;
  $("join").disabled = terms.length === 0 || checked < boxes.length || !goodNickname($("nickname").value);
}

function showError(text) {
  $("join-error").textContent = text;
  $("join-error").hidden = !text;
}

// 약관 하나의 동의 줄: 체크와 이름, 전문 보기 링크.
function termsRow(item) {
  const label = LABELS[item.kind] ?? item.name;
  const row = document.createElement("div");
  row.className = "row";
  const check = document.createElement("label");
  check.className = "check";
  const box = document.createElement("input");
  box.type = "checkbox";
  box.className = "required";
  box.onchange = draw;
  const text = document.createElement("span");
  text.textContent = lang.text("page.welcome.required", { label });
  check.append(box, text);
  const link = document.createElement("a");
  link.href = PAGES[item.kind] ?? `terms.html?kind=${item.kind}`;
  link.target = "_blank";
  link.rel = "noopener";
  link.setAttribute("aria-label", lang.text("page.welcome.view_label", { name: item.name }));
  link.textContent = lang.text("page.welcome.view");
  row.append(check, link);
  return row;
}

// 동의할 약관을 서버에서 받아 줄을 다시 만든다. 체크는 모두 풀린다.
async function loadTerms() {
  terms = await termsList();
  for (const row of document.querySelectorAll("#agree-list .terms-row")) row.remove();
  for (const item of terms) {
    const row = termsRow(item);
    row.classList.add("terms-row");
    $("agree-list").append(row);
  }
  for (const box of required()) box.checked = false;
  showError(terms.length === 0 ? errorText({ error: "offline" }) : "");
  draw();
}

$("agree-all").onchange = () => {
  for (const box of required()) box.checked = $("agree-all").checked;
  draw();
};
for (const box of required()) box.onchange = draw;
$("nickname").oninput = draw;
$("welcome").onsubmit = async (event) => {
  event.preventDefault();
  $("join").disabled = true;
  const { status, data } = await signUp(goodNickname($("nickname").value), terms);
  if (status === 201) {
    location.replace("board.html");
    return;
  }
  // 그사이 약관이 바뀌었으면 새 목록으로 다시 묻는다.
  if (data.error === "terms_old") await loadTerms();
  showError(errorText(data));
  draw();
};

loadTerms();
