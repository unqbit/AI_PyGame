// 칸 이름(라벨)을 그린다: 얇은 검정 테두리, 첫 칸 안 왼쪽 위의 검정 이름표, 문자 라벨의 글자.
//
// 라벨은 Python이 검사해 보낸 {name, start, count, kind}이다. 겹치지 않고 메모리 안에 있다.
// 여기서는 그리기만 한다. 이름표의 글은 글자로만 넣고 HTML로 읽지 않는다.

import { svg } from "../util.js";
import { CELL, PER_ROW, corner } from "./state.js";

const TAG_HEIGHT = 14; // 이름표 높이. 칸 가운데의 값 글자에 닿지 않는다
const TAG_INSET = 2; // 이름표와 칸 테두리 사이. 목적지 칸의 파란 테두리가 보이게 띄운다
const TAG_PAD = 4; // 이름표 안쪽의 왼쪽과 오른쪽 여백
const TAG_FONT = 10; // 이름표 글자 크기
// 문자로 보이는 값: 눈에 보이는 아스키 글자(!부터 ~까지). 빈칸(32)과 0 같은 값은 숫자로 보인다.
const FIRST_LETTER = 33;
const LAST_LETTER = 126;

// 그 칸이 든 라벨. 없으면 null이다.
export function nameOf(names, address) {
  return names.find((label) => address >= label.start && address < label.start + label.count) ?? null;
}

// 칸에 적을 글. 문자 라벨의 칸은 보이는 아스키 글자면 그 문자이고, 나머지는 숫자다.
export function shownValue(names, address, value) {
  const label = nameOf(names, address);
  if (label?.kind === "text" && value >= FIRST_LETTER && value <= LAST_LETTER) {
    return String.fromCharCode(value);
  }
  return String(value);
}

// 라벨이 걸친 줄마다의 조각. 열여섯 칸을 넘는 배열은 줄마다 한 조각이다.
function rowPieces(label) {
  const pieces = [];
  const end = label.start + label.count; // 라벨 바로 뒤의 주소
  let first = label.start;
  while (first < end) {
    const rowEnd = (Math.floor(first / PER_ROW) + 1) * PER_ROW;
    const last = Math.min(end, rowEnd) - 1;
    pieces.push({ first, last, opensLeft: first !== label.start, opensRight: last !== end - 1 });
    first = last + 1;
  }
  return pieces;
}

// 라벨의 테두리. 줄이 바뀌는 쪽(앞 줄의 끝과 다음 줄의 처음)은 열어 두어, 한 배열이
// 두 줄에 걸친 것이 보인다. 붙은 두 라벨은 같은 자리에 선을 그어 선 하나로 보인다.
export function drawNameLines(names) {
  return names.flatMap((label) =>
    rowPieces(label).map((piece) => {
      const { x, y } = corner(piece.first);
      const right = x + (piece.last - piece.first + 1) * CELL;
      const bottom = y + CELL;
      let d = `M${x} ${y}H${right}M${x} ${bottom}H${right}`;
      if (!piece.opensLeft) d += `M${x} ${y}V${bottom}`;
      if (!piece.opensRight) d += `M${right} ${y}V${bottom}`;
      return svg("path", { class: "name-line", d });
    }),
  );
}

// 이름표의 너비를 어림한다. 한글처럼 넓은 글자는 글자 크기만큼, 영문과 숫자는 그 0.6배다.
function tagWidth(name) {
  let width = 0;
  for (const letter of name) width += letter.codePointAt(0) > 0x2e80 ? TAG_FONT : TAG_FONT * 0.6;
  return Math.ceil(width) + TAG_PAD * 2;
}

// 첫 칸 안 왼쪽 위의 이름표. 라벨의 첫 줄 조각보다 길면 그 안에서 잘라, 옆 라벨을 덮지 않는다.
export function drawNameTags(names) {
  return names.map((label, index) => {
    const piece = rowPieces(label)[0];
    const { x, y } = corner(label.start);
    const room = (piece.last - piece.first + 1) * CELL - TAG_INSET * 2;
    const clip = `name-clip-${index}`;
    const group = svg("g", { class: "name-tag", "clip-path": `url(#${clip})` });
    const area = svg("clipPath", { id: clip });
    area.append(svg("rect", { x: x + TAG_INSET, y: y + TAG_INSET, width: room, height: TAG_HEIGHT }));
    group.append(area);
    const width = Math.min(tagWidth(label.name), room);
    group.append(svg("rect", { class: "tag-ground", x: x + TAG_INSET, y: y + TAG_INSET, width, height: TAG_HEIGHT }));
    const textAt = { x: x + TAG_INSET + TAG_PAD, y: y + TAG_INSET + TAG_HEIGHT / 2, "dominant-baseline": "central" };
    group.append(svg("text", { class: "tag-text", ...textAt }, label.name));
    group.dataset.name = label.name;
    return group;
  });
}
