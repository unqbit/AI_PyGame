// 로그인 화면이 쓰는 계정이다. 서버가 아직 없어서 진짜 계정이 아니다.
//
// 어느 회사에도 묻지 않고, 흐름을 볼 수 있게 이 탭의 sessionStorage에만 적는다. 탭을 닫으면 사라진다.
// 서버가 생기면 이 파일의 함수 안만 서버에 묻는 코드로 바꾼다. 화면은 이 함수들만 부른다.

const ITEM = "aipygame-pretend-account";

// 지금 아는 것: joining(가입하는 중), nickname, agreedOn(동의한 때), loggedIn. 없으면 빈 객체다.
export function account() {
  return JSON.parse(sessionStorage.getItem(ITEM) ?? "{}");
}

function change(changes) {
  sessionStorage.setItem(ITEM, JSON.stringify({ ...account(), ...changes }));
}

// 로그인한다. 다음에 할 일을 돌려준다.
// "first": 처음 온 사람, "changed": 바뀐 약관에 동의해야 하는 사람, "in": 로그인됨.
export function login(termsChanged) {
  if (termsChanged && !account().nickname) change({ nickname: "연습생" });
  if (!account().nickname) {
    change({ joining: true });
    return "first";
  }
  if (termsChanged) return "changed";
  change({ loggedIn: true });
  return "in";
}

export function signUp(nickname) {
  change({ joining: false, nickname, agreedOn: Date.now(), loggedIn: true });
}

// 바뀐 약관에 동의하고 로그인을 마친다.
export function agree() {
  change({ agreedOn: Date.now(), loggedIn: true });
}

export function rename(nickname) {
  change({ nickname });
}

export function logout() {
  change({ loggedIn: false });
}

export function leave() {
  sessionStorage.removeItem(ITEM);
}

// 쓸 수 있는 닉네임이면 앞뒤 빈칸을 뺀 이름을, 아니면 빈 글을 돌려준다.
export function goodNickname(text) {
  const name = text.trim();
  const length = [...name].length;
  return length >= 2 && length <= 12 ? name : "";
}
