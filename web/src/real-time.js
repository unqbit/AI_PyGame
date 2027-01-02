// 칩에서 한 번 돌린 시간을 글로 적는다. 메모리 페이지가 쓴다.
//
// 10 미만은 소수 두 자리(0.57ns, 3.72ns), 10부터는 쉼표를 찍은 정수(58ns, 1,234ns)이고,
// 1,000,000ns부터는 ms다(1.23ms, 35ms). 0.00ns로 반올림될 만큼 짧으면 tiny(`0.01ns 미만`)다.
// 없으면 짧은 로직이 걸리지 않은 것처럼 0.00ns로 보인다.

// 수 하나를 10 미만이면 소수 두 자리로, 그 위면 쉼표를 찍은 정수로 적는다.
function amount(value) {
  if (Math.round(value * 100) < 1000) return value.toFixed(2);
  return Math.round(value).toLocaleString("en-US");
}

export function realTime(ns, tiny) {
  if (Math.round(ns * 100) < 1) return tiny;
  if (Math.round(ns) < 1e6) return `${amount(ns)}ns`;
  return `${amount(ns / 1e6)}ms`;
}
