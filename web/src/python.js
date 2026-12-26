// 메모리 페이지와 Python(python/aipygame)을 잇는 하나뿐인 파일이다. 브라우저에서 Python을
// 돌리는 Pyodide는 이 파일에서만 쓴다.
//
// 우리 서버의 cdn/에서 Pyodide를 켜고, 게임의 Python 코드 묶음(python.tar.gz)을 풀고, 아주 작은
// 로직 하나를 돌려 결과가 맞는지 본 뒤 게임(aipygame.game.Game)을 만든다. 그다음 1초에
// aipygame.game.UPDATES_PER_SECOND번 Game.update를 부른다. 게임은 page 객체의 함수로만
// 페이지와 이야기한다.
//
// 켜는 동안 탭이 죽을 수 있으므로, 켜기 전에 이 브라우저에 표시를 남기고 켜지면 지운다.
// 다음에 들어왔을 때 표시가 남아 있으면 알리고, 그래도 다시 켜 본다.

const RUNTIME = new URL(`cdn/pyodide-${PYODIDE_VERSION}/`, location.href).href;
const CODE_DIR = "/home/pyodide/game"; // Python 코드 묶음을 푸는 곳
const STARTING = "python-starting"; // 켜는 중이라는 표시의 localStorage 이름
const SLOW_MS = 20000; // 이만큼 지나도 켜지지 않으면 오래 걸린다고 알린다

// localStorage를 쓸 수 없는 브라우저도 있다. 그때는 표시 없이 켠다.
function mark(on) {
  try {
    if (on) localStorage.setItem(STARTING, "1");
    else localStorage.removeItem(STARTING);
  } catch {
    // 표시를 남기지 못해도 게임은 켤 수 있다.
  }
}

function marked() {
  try {
    return localStorage.getItem(STARTING) !== null;
  } catch {
    return false;
  }
}

// 우리 서버에 닿는가. 켜지 못했을 때 네트워크 문제인지 가른다.
async function reachable() {
  try {
    return (await fetch(`${RUNTIME}pyodide-lock.json`, { method: "HEAD", cache: "no-store" })).ok;
  } catch {
    return false;
  }
}

// 스크립트 파일 하나를 페이지에 싣는다. Pyodide의 .mjs 대신 .js를 쓰는 것은, .mjs에
// JavaScript 형식을 붙여 주지 않는 웹 서버에서는 브라우저가 그 파일을 실행하지 않기 때문이다.
function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.onload = resolve;
    script.onerror = () => reject(new Error(`could not load ${src}`));
    document.head.append(script);
  });
}

// Pyodide를 켜고 게임의 Python 코드를 싣는다. 작은 로직의 결과가 틀리면 거절한다.
async function loadGame(page) {
  if (typeof WebAssembly !== "object") throw new Error("no WebAssembly");
  // 빈 WebAssembly 모듈(8바이트)을 실제로 만들어 본다. 막힌 브라우저에서는 Pyodide가
  // 오류 없이 멈추므로 먼저 본다.
  await WebAssembly.instantiate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0]));
  await loadScript(`${RUNTIME}pyodide.js`);
  const pyodide = await globalThis.loadPyodide({ indexURL: RUNTIME });
  const code = await fetch("python.tar.gz");
  if (!code.ok) throw new Error(`python.tar.gz ${code.status}`);
  pyodide.unpackArchive(await code.arrayBuffer(), "gztar", { extractDir: CODE_DIR });
  pyodide.pyimport("sys").path.insert(0, CODE_DIR);
  const python = pyodide.pyimport("aipygame.game");
  if (!python.self_check()) throw new Error("the small logic gave a wrong result");
  // 재생 속도가 부르는 횟수로 세므로, 횟수는 Python에 적힌 것을 쓴다.
  return { game: python.Game(page), perSecond: python.UPDATES_PER_SECOND };
}

// Python을 켜서 게임을 돌린다. tell(kind)로 페이지에 알린다:
//   "stopped-before"  지난번에 켜다가 끝나지 않았다(탭이 죽었거나 그냥 닫았다). 그래도 켠다
//   "slow"            오래 걸린다. 계속 켠다
//   "ready"           켜졌다
//   "network"         우리 서버에 닿지 않아 켜지 못했다
//   "unsupported"     이 브라우저에서 Python을 켜지 못했다
export async function startPython(page, tell) {
  if (marked()) tell("stopped-before");
  mark(true);
  const slow = setTimeout(() => tell("slow"), SLOW_MS);
  let loaded;
  try {
    loaded = await loadGame(page);
  } catch (err) {
    console.warn("starting Python failed:", err?.message ?? "");
    clearTimeout(slow);
    mark(false);
    tell((await reachable()) ? "unsupported" : "network");
    return;
  }
  clearTimeout(slow);
  mark(false);
  tell("ready");
  const timer = setInterval(() => {
    try {
      loaded.game.update();
    } catch (err) {
      // 게임 코드의 잘못이다. 같은 잘못을 1초에 30번 되풀이하지 않게 멈춘다.
      clearInterval(timer);
      console.error("the game stopped:", err?.message ?? "");
    }
  }, 1000 / loaded.perSecond);
}
