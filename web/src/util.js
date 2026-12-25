// 여러 페이지가 함께 쓰는 작은 도구들이다.

export const $ = (id) => document.getElementById(id);
export const clamp = (value, low, high) => Math.min(Math.max(value, low), high);
// 0~255를 16진수 두 자리 글로 쓴다. 예: 15는 "0F".
export const hex = (number) => number.toString(16).toUpperCase().padStart(2, "0");
export const phone = window.matchMedia("(max-width: 900px)");
// 날짜 글(2026-12-25)이나 때 글(2026-12-25T09:00:00+09:00)을 "2026년 12월 25일"로 쓴다.
export function longDay(text) {
  const [year, month, day] = text.slice(0, 10).split("-").map(Number);
  return `${year}년 ${month}월 ${day}일`;
}
// 때 글(2026-12-25T09:00:00+09:00)을 "2026년 12월 25일 오전 9:00"로 쓴다.
export const longWhen = (text) =>
  new Date(text).toLocaleString("ko-KR", { dateStyle: "long", timeStyle: "short", timeZone: "Asia/Seoul" });
