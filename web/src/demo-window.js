// 대화 속 설명서의 명령 이름을 누르면 그 명령의 작은 움직임(demo.js)을 작은 창으로 띄운다.
// 메모리 페이지만 쓴다.
//
// 데모는 메모리를 열 때 Python이 한 번 보낸다(page.demos): 기본 명령 일곱과 이 메모리에서 쓸 수
// 있는 얻은 명령. 데모마다 설명서의 그 명령 줄(line)이 있어서, 설명서 말풍선에서 그 줄로
// 시작하는 줄의 명령 이름만 버튼으로 바꾼다. 창은 열린 동안만 움직임을 되풀이한다.

import * as lang from "./lang.js";
import { makeDemo } from "./demo.js";
import { $ } from "./util.js";

let shown = { cycle_ms: 0, commands: {} }; // Python이 보낸 데모
let playing = null; // 창에 떠 있는 데모

export function setDemos(given) {
  shown = given;
}

function openDemo(demo, form) {
  playing?.stop();
  playing = makeDemo(demo, shown.cycle_ms);
  $("demo-name").textContent = form;
  $("demo-place").replaceChildren(playing.element);
  $("demo-window").showModal();
  playing.start();
}

$("demo-close").onclick = () => $("demo-window").close();
$("demo-window").addEventListener("close", () => {
  playing?.stop();
  playing = null;
});

// 말풍선 하나(line, 글은 text)에 설명서의 명령 줄이 있으면 그 명령 이름을 버튼으로 바꾼다.
// 줄은 "- 이동 주소: 커서를 …" 꼴이고, 버튼은 "이동 주소"다. 글은 그대로다.
export function linkCommands(line, text) {
  const demos = Object.values(shown.commands);
  if (!demos.length) return;
  const parts = [];
  let linked = false;
  for (const row of text.split("\n")) {
    const demo = demos.find((one) => row.startsWith(`- ${one.line}`));
    if (parts.length) parts.push("\n");
    if (!demo) {
      parts.push(row);
      continue;
    }
    linked = true;
    const form = demo.line.slice(0, demo.line.indexOf(":"));
    const button = document.createElement("button");
    button.type = "button";
    button.className = "demo-link";
    button.textContent = form;
    button.title = lang.text("page.chat.demo_title", { command: form });
    button.onclick = () => openDemo(demo, form);
    parts.push("- ", button, row.slice(2 + form.length));
  }
  if (linked) line.replaceChildren(...parts);
}
