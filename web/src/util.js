// 여러 페이지가 함께 쓰는 작은 도구들이다.

export const $ = (id) => document.getElementById(id);
export const clamp = (value, low, high) => Math.min(Math.max(value, low), high);
// 0~255를 16진수 두 자리 글로 쓴다. 예: 15는 "0F".
export const hex = (number) => number.toString(16).toUpperCase().padStart(2, "0");
export const phone = window.matchMedia("(max-width: 900px)");
