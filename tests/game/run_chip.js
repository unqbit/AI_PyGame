// test_wasm.py가 부르는 작은 실행기다. 파이썬이 만든 웹어셈블리 바이트를 진짜로 켜서 돌려 본다.
// 표준 입력으로 JSON 목록 [{code, size, times}]를 받고, 항목마다 모듈을 켜서 run(times)를 한 뒤
// 0번부터 size개 칸의 값을 모아 JSON 목록으로 찍는다.
const chunks = [];
process.stdin.on("data", (chunk) => chunks.push(chunk));
process.stdin.on("end", () => {
  const cases = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  const results = cases.map(({ code, size, times }) => {
    // 바이트가 웹어셈블리 꼴에 맞지 않으면 여기서 오류가 나 테스트가 실패한다.
    const module = new WebAssembly.Module(new Uint8Array(code));
    const instance = new WebAssembly.Instance(module);
    instance.exports.run(times);
    return Array.from(new Uint8Array(instance.exports.memory.buffer, 0, size));
  });
  process.stdout.write(JSON.stringify(results));
});
