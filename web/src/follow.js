// 스크롤 칸 하나(로직 목록, 대화)가 새 내용을 따라갈지 정한다. 메모리 페이지만 쓴다.
//
// 평소에는 따라간다. 플레이어가 직접 위로 올려 보고 있으면 그 자리에 머물고(held), 그동안 새 내용이
// 오면 칸 오른쪽 아래의 버튼(`↓ 최신 줄`, `↓ 새 답변`)을 보인다. 버튼을 누르거나 직접 끝까지 내리면
// 다시 따라간다.
// 우리가 옮긴 스크롤과 플레이어가 옮긴 스크롤을 가르려고, 우리가 옮긴 자리를 기억해 두고, 플레이어의
// 손(휠, 터치, 누르기, 키)이 닿은 뒤 잠깐 동안의 스크롤만 플레이어의 것으로 본다. 그러지 않으면 내용이
// 늘거나 줄어 브라우저가 스크롤을 맞춘 것까지 플레이어가 올려 본 것으로 읽는다.

const HAND_MS = 1000; // 손이 닿은 뒤 이 안의 스크롤만 플레이어가 한 것이다

function atBottom(box) {
  return box.scrollHeight - box.clientHeight - box.scrollTop <= 4;
}

// box는 스크롤 칸, button은 따라가기로 돌아오는 버튼, toLatest는 버튼을 눌렀을 때 새 내용으로 옮기는 일이다.
export function follower(box, button, toLatest) {
  let held = false;
  let touched = -HAND_MS; // 플레이어의 손이 마지막으로 닿은 때
  let mine = null; // 우리가 마지막으로 옮긴 스크롤 자리
  const hand = () => {
    touched = performance.now();
  };
  for (const name of ["wheel", "touchstart", "touchmove", "pointerdown", "keydown"]) {
    box.addEventListener(name, hand, { passive: true });
  }
  box.addEventListener("scroll", () => {
    if (box.scrollTop === mine || performance.now() - touched > HAND_MS) return;
    // 이어서 스크롤하는 동안(스크롤 막대 끌기, 관성)은 손이 닿아 있는 것으로 본다.
    touched = performance.now();
    held = !atBottom(box);
    if (!held) button.hidden = true;
  });
  const release = () => {
    held = false;
    button.hidden = true;
  };
  button.onclick = () => {
    release();
    toLatest();
  };
  return {
    // 플레이어가 위로 올려 보고 있는가
    held: () => held,
    // 다시 따라간다(플레이어가 메시지를 보냈을 때)
    release,
    // 스크롤을 옮긴다. 우리가 옮긴 것으로 기억한다
    move(top) {
      box.scrollTop = top;
      mine = box.scrollTop;
    },
    // 새 내용이 왔다. 머무는 중이면 버튼을 보인다
    tell() {
      if (held) button.hidden = false;
    },
  };
}
