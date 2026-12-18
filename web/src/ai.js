// AI 제공사에 요청을 보낸다. 게임 페이지만 쓴다.
//
// Python이 요청 본문을 모두 만들고 응답을 모두 읽는다. 이 파일은 제공사의 공식 SDK로
// 보내기만 한다. 키는 제공사(주소 직접 입력 페이지에서는 플레이어가 넣은 주소) 말고는
// 어디에도 보내지 않는다.

import Anthropic from "@anthropic-ai/sdk";
// 제공사마다의 주소다. 빌드는 게임 페이지가 이 주소에만 연결하게 한다.
import AI_HOSTS from "../ai-hosts.json";

// 제공사마다 보내는 함수가 하나씩 있다. 요청 본문을 받아 응답 객체를 돌려준다.
const senders = {
  anthropic: async (body, key, address) => {
    const baseURL = address ?? AI_HOSTS.anthropic;
    const client = new Anthropic({ apiKey: key, baseURL, dangerouslyAllowBrowser: true });
    return client.beta.messages.create(body);
  },
};

// 고른 키(picked: {key, provider, address})로 요청 하나를 보낸다.
export function askAI(body, picked) {
  return senders[picked.provider](body, picked.key, picked.address);
}

// 월 사용 한도에 걸린 429. 기다려도 풀리지 않으니 잠깐의 문제가 아니다.
function spendLimit(err) {
  return err instanceof Anthropic.RateLimitError && err.errorCode === "enforced_spend_limit_reached";
}

// 실패를 어떻게 고칠 수 있나.
// "retry": 잠깐의 문제(연결, 요청 제한, 과부하, 서버 오류). 같은 요청을 다시 보내면 된다.
// "change": 키나 요청의 문제(잘못된 키, 권한, 결제와 한도 등). 다른 AI를 골라야 한다.
export function errorKind(err) {
  if (spendLimit(err)) return "change";
  if (err instanceof Anthropic.APIConnectionError) return "retry";
  if (err instanceof Anthropic.RateLimitError) return "retry";
  if (err instanceof Anthropic.InternalServerError) return "retry"; // 500 이상, 529 과부하도
  return "change";
}

export function describeError(err) {
  if (spendLimit(err) || err?.status === 402) return "결제나 사용 한도 문제로 AI가 요청을 받지 않았어요.";
  if (err instanceof Anthropic.AuthenticationError) return "API 키가 거절됐어요.";
  if (err instanceof Anthropic.PermissionDeniedError) return "이 API 키로는 그 모델을 쓸 수 없어요.";
  if (err instanceof Anthropic.RateLimitError) return "요청이 너무 잦아요. 잠시 뒤 다시 보내 주세요.";
  if (err instanceof Anthropic.APIConnectionError) return "AI 서비스에 닿지 못했어요.";
  if (err?.status === 529) return "AI 서비스가 바빠요. 잠시 뒤 다시 보내 주세요.";
  if (err instanceof Anthropic.APIError) return `AI 서비스가 오류를 돌려줬어요 (${err.status}).`;
  return "AI와 이야기하다 문제가 생겼어요.";
}
