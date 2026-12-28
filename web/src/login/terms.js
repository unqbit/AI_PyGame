// 이용약관과 개인정보 처리방침 페이지의 시작점이다. 본문을 서버에서 받아 글로만 넣는다.
//
// 설정에서 오면 주소에 ?mine이 붙고, 내가 언제 동의했는지 한 줄로 알린다.

import { me, termsList, termsText } from "./account.js";
import * as lang from "../lang.js";
import { $, longDay } from "../util.js";

const query = new URLSearchParams(location.search);
// 종류 이름은 영어 소문자와 밑줄뿐이다. 다른 글이면 이 페이지의 종류를 보인다.
const asked = query.get("kind") ?? "";
const kind = /^[a-z_]+$/.test(asked) ? asked : document.body.dataset.kind;

// 문단 하나. https 주소는 누를 수 있는 링크로, 나머지는 글로만 넣는다.
function paragraph(text) {
  const p = document.createElement("p");
  for (const piece of text.split(/(https:\/\/[^\s()]+)/)) {
    if (piece.startsWith("https://")) {
      const link = document.createElement("a");
      link.href = piece;
      link.rel = "noreferrer";
      link.textContent = piece;
      p.append(link);
    } else {
      p.append(piece);
    }
  }
  return p;
}

function drawClauses(content) {
  const items = content.map((clause) => {
    const item = document.createElement("li");
    const title = document.createElement("h2");
    title.textContent = clause.title;
    item.append(title, ...clause.paragraphs.map(paragraph));
    return item;
  });
  $("clauses").replaceChildren(...items);
}

// 바뀐 약관에 동의해야 설정에 올 수 있어, 내가 동의한 판은 늘 지금 판이다.
async function showMine() {
  const { status, data } = await me();
  const agreed = status === 200 ? data.agreed[kind] : null;
  if (!agreed) return;
  $("mine").textContent = lang.text("page.terms.agreed_on", { day: longDay(agreed.at) });
  $("mine").hidden = false;
}

async function load() {
  const [{ status, data }, list] = await Promise.all([termsText(kind), termsList()]);
  if (status !== 200) {
    $("paper-error").textContent =
      status === 0 ? lang.text("page.terms.offline") : lang.text("page.terms.missing");
    $("paper-error").hidden = false;
    return;
  }
  const name = list.find((item) => item.kind === kind)?.name;
  if (name) {
    $("paper-title").textContent = name;
    document.title = `${name} · Explain It to Me`;
  }
  $("effective").textContent = lang.text("page.terms.effective", { day: longDay(data.effective) });
  drawClauses(data.content);
  if (query.has("mine")) showMine();
}

// 새 탭으로 열렸으면 돌아갈 곳이 없으므로 탭을 닫는다.
$("back").onclick = () => {
  if (history.length > 1) history.back();
  else window.close();
};

load();
