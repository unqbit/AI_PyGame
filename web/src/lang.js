// 페이지에 보이는 글을 언어 파일(ko.json)의 page 갈래에서 꺼낸다.
// 키는 점으로 이은 영어다: "page.common.back". 글 안의 {name} 자리는 values로 채운다.
//
//   import * as lang from "./lang.js";
//   lang.text("page.common.back")                      "뒤로"
//   lang.text("page.common.memory_number", { number }) "메모리 03"
//
// 묶을 때 page 갈래만 들어가고, 파이썬이 쓰는 갈래는 빠진다.
import { page } from "../../python/aipygame/ko.json";

export function text(key, values = {}) {
  const parts = key.split(".");
  if (parts[0] !== "page") throw new Error(`not a page text: ${key}`);
  let found = page;
  for (const part of parts.slice(1)) {
    found = found?.[part];
  }
  if (typeof found !== "string") throw new Error(`no text: ${key}`);
  return found.replace(/\{(\w+)\}/g, (_, name) => {
    if (!(name in values)) throw new Error(`no value ${name} for ${key}`);
    return String(values[name]);
  });
}
