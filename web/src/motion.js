// 화면의 움직임: 커서와 지금 줄 표시가 곧게 미끄러지기, 값이 칸과 레지스터 사이를 날아가기.
// 메모리 화면과 설명의 움직임이 함께 써서 둘이 같게 움직인다.
//
// 움직임의 시간은 재생의 한 사이클 길이에서 센다. 움직임은 한 사이클의 80%라서 어느 속도에서나
// 다음 사이클 전에 끝나고, 재생을 늦추지 않는다. 움직임을 줄이라고 한 기기에서는 움직이지 않는다.

export const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

const SHARE = 0.8; // 한 사이클 가운데 움직이는 몫

// 한 사이클이 cycleMs일 때 움직임 하나의 시간(ms).
export const moveMs = (cycleMs) => cycleMs * SHARE;

// element를 from 모습(transform)에서 to 모습으로 곧게 옮긴다. 다 가면 to 모습으로 남는다.
export function glide(element, from, to, ms) {
  if (calm.matches) return;
  element.animate([{ transform: from }, { transform: to }], { duration: ms, easing: "ease-in-out" });
}

// 값 하나(text)가 from 상자에서 to 상자로 곧게 날아간다. 가는 동안 크기는 from에서 to로 바뀐다.
// 도착할 쪽(arrive)의 값은 날아가는 동안 숨는다(CSS의 .arriving).
export function fly(from, to, arrive, text, ms) {
  if (calm.matches) return;
  const start = from.getBoundingClientRect();
  const end = to.getBoundingClientRect();
  const chip = document.createElement("div");
  chip.className = "flying";
  chip.textContent = text;
  chip.style.left = `${start.left}px`;
  chip.style.top = `${start.top}px`;
  chip.style.width = `${start.width}px`;
  chip.style.height = `${start.height}px`;
  document.body.append(chip);
  arrive.classList.add("arriving");
  const dx = end.left + end.width / 2 - (start.left + start.width / 2);
  const dy = end.top + end.height / 2 - (start.top + start.height / 2);
  const scale = end.width / start.width;
  const motion = chip.animate(
    [{ transform: "none" }, { transform: `translate(${dx}px, ${dy}px) scale(${scale})` }],
    { duration: ms, easing: "ease-in-out" },
  );
  motion.onfinish = () => {
    chip.remove();
    arrive.classList.remove("arriving");
  };
}
