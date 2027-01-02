// `칩에서 실행`: Python(python/aipygame/wasm.py)이 만든 웹어셈블리 모듈을 켜서 돌리고, 걸린
// 시간과 끝난 칸 값만 돌려준다. 게임 규칙은 여기에 없다. 결과가 재생과 같은지는 Python이 본다.
// 모듈은 누를 때마다 메모리에서 받고, 남기지도 어디로 보내지도 않는다.

const ENOUGH_MS = 50; // 한 번 잴 때 적어도 이만큼은 돌린다. 브라우저의 시계는 거칠다
const MOST_TIMES = 2 ** 30; // run에 넘기는 횟수의 끝. i32에 담긴다

// 모듈을 켜고 run(횟수)을 ENOUGH_MS 넘게 걸릴 때까지 횟수를 네 배씩 늘려 잰다. 모듈을
// 켜는 시간은 재지 않는다. 마지막에 잰 시간을 횟수로 나눈 것이 한 번의 시간(ns)이다.
// 칸은 run이 매번 시작값으로 되돌리므로, 다 돈 뒤의 칸은 한 번 돈 것과 같다.
export async function runChip(code, size) {
  // 받은 수의 목록을 바이트로 바꿔 브라우저에 켜 달라고 한다. 꼴이 틀리면 여기서 오류가 난다.
  const { instance } = await WebAssembly.instantiate(new Uint8Array(code));
  // 모듈이 내보낸 두 가지: 로직을 횟수만큼 하는 함수 run과 칸 값이 든 메모리
  const { run, memory } = instance.exports;
  let times = 1; // 이번에 돌릴 횟수
  let took = 0; // 이번에 걸린 시간(ms)
  for (;;) {
    const began = performance.now(); // 돌리기 직전의 시각(ms)
    run(times); // 칸을 되돌리고 로직을 하는 것을 times번
    took = performance.now() - began; // 돌리는 데 걸린 시간
    if (took >= ENOUGH_MS || times >= MOST_TIMES) break; // 충분히 길게 쟀으면 그만
    times *= 4; // 너무 짧았으면 네 배로 늘려 다시 잰다
  }
  // 메모리의 0번 바이트부터 칸 수만큼이 끝난 뒤의 칸 값이다.
  const cells = Array.from(new Uint8Array(memory.buffer, 0, size));
  // 1ms는 1,000,000ns다. 걸린 시간을 횟수로 나눠 한 번의 시간으로 돌려준다.
  return { ns: (took * 1e6) / times, cells };
}
