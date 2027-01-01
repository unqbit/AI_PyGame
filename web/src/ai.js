// AI 제공사에 요청을 보낸다. 메모리 페이지만 쓴다.
//
// Python이 요청 본문을 모두 만들고 응답을 모두 읽는다. 이 파일은 보내기만 한다.
// 보내는 방식은 둘이다. Anthropic은 공식 SDK로, OpenAI 호환 방식(Chat Completions)은
// fetch로 보낸다. OpenAI 호환 방식은 OpenAI와 내 컴퓨터의 AI가 같이 쓴다.
// 키는 명단(providers.json)의 그 제공사 주소 말고는 어디에도 보내지 않는다.

import Anthropic from "@anthropic-ai/sdk";
// 제공사마다의 이름, 방식, 주소다. 빌드는 메모리 페이지가 이 주소에만 연결하게 한다.
import PROVIDERS from "../../python/aipygame/providers.json";
import * as lang from "./lang.js";

// OpenAI 호환 방식의 응답이 실패했다. status가 0이면 닿지 못했다(연결, CORS).
class RequestError extends Error {
  constructor(status, code) {
    super(`request failed: ${status}`);
    this.status = status;
    this.code = code;
  }
}

// 고른 것(picked: {key, provider, port})이 보낼 주소. 내 컴퓨터는 고른 포트를 넣는다.
function baseURL(picked) {
  return PROVIDERS[picked.provider].url.replace("{port}", String(picked.port));
}

// 키가 있으면 Authorization 헤더에 넣는다. 내 컴퓨터의 AI는 키가 없다.
function headers(picked) {
  const sent = { "content-type": "application/json" };
  if (picked.key) sent.authorization = `Bearer ${picked.key}`;
  return sent;
}

// OpenAI 호환 주소로 보내고 JSON을 받는다. 실패는 RequestError다.
async function fetchJSON(url, options) {
  let answer;
  try {
    answer = await fetch(url, options);
  } catch {
    throw new RequestError(0, "network");
  }
  const body = await answer.json().catch(() => null);
  if (!answer.ok) throw new RequestError(answer.status, body?.error?.code ?? null);
  return body;
}

// 거절당했을 때 다른 모델이 대신 답하는 기능의 베타 이름. 빌드가 Python(aipygame/ai_formats.py)에서
// 가져온다. 모델 목록도 이 이름을 보내야 대신 답할 모델(allowed_fallback_models)을 알려 준다.
const FALLBACK_BETA = AI_FALLBACK_BETA;

// 고른 키로 Anthropic의 공식 SDK 클라이언트를 만든다. 주소는 명단의 Anthropic 주소다.
function anthropicClient(picked) {
  return new Anthropic({
    apiKey: picked.key,
    baseURL: baseURL(picked),
    dangerouslyAllowBrowser: true,
  });
}

// 방식마다 보내는 함수가 하나씩 있다. 요청 본문을 받아 응답 객체를 돌려준다.
const senders = {
  anthropic: (body, picked) => anthropicClient(picked).beta.messages.create(body),
  openai: (body, picked) =>
    fetchJSON(`${baseURL(picked)}/chat/completions`, {
      method: "POST",
      headers: headers(picked),
      body: JSON.stringify(body),
    }),
};

// 고른 키(picked: {key, provider, port})로 요청 하나를 보낸다.
export function askAI(body, picked) {
  return senders[PROVIDERS[picked.provider].api_format](body, picked);
}

// 고른 제공사가 말하는 방식: "anthropic" 또는 "openai".
export function apiFormatOf(provider) {
  return PROVIDERS[provider].api_format;
}

// 그 키로 쓸 수 있는 모델 이름을 모두 받는다. 거르지 않는다. Anthropic은 GET /v1/models를 여러
// 쪽이면 끝까지 받고(받은 차례 그대로), OpenAI 호환 방식은 {주소}/models를 이름순으로 받는다.
export async function listModels(picked) {
  if (apiFormatOf(picked.provider) === "anthropic") {
    const names = [];
    const pages = anthropicClient(picked).beta.models.list({ betas: [FALLBACK_BETA] });
    for await (const model of pages) names.push(String(model.id));
    return names;
  }
  const body = await fetchJSON(`${baseURL(picked)}/models`, { headers: headers(picked) });
  return (body?.data ?? []).map((model) => String(model.id)).sort();
}

// 그 Anthropic 모델이 받는 것: {effort, fallback_models}. 모델 정보(GET /v1/models/{id})의
// capabilities.effort와 allowed_fallback_models를 그대로 옮긴다. 요청에 무엇을 넣을지는 Python이
// 정한다. OpenAI 호환 방식이거나 정보를 받지 못하면 null이다.
export async function modelFacts(picked, model) {
  if (apiFormatOf(picked.provider) !== "anthropic") return null;
  try {
    const info = await anthropicClient(picked).beta.models.retrieve(model, { betas: [FALLBACK_BETA] });
    return { effort: info.capabilities?.effort ?? null, fallback_models: info.allowed_fallback_models ?? null };
  } catch (err) {
    console.warn("loading the model facts failed:", err?.status ?? "", err?.name ?? "");
    return null;
  }
}

// 기다려도 풀리지 않는 429: Anthropic의 월 사용 한도, OpenAI의 크레딧 부족.
function spendLimit(err) {
  if (err instanceof Anthropic.RateLimitError) return err.errorCode === "enforced_spend_limit_reached";
  return err instanceof RequestError && err.status === 429 && err.code === "insufficient_quota";
}

// 상태 번호. 닿지 못했으면 0, 상태가 없는 다른 오류면 null이다.
export function statusOf(err) {
  if (err instanceof Anthropic.APIConnectionError) return 0;
  if (err instanceof Anthropic.APIError || err instanceof RequestError) return err.status ?? 0;
  return null;
}

// 실패를 어떻게 고칠 수 있나.
// "retry": 잠깐의 문제(연결, 요청 제한, 과부하, 서버 오류). 같은 요청을 다시 보내면 된다.
// "change": 키나 요청의 문제(잘못된 키, 권한, 결제와 한도 등). 다른 AI를 골라야 한다.
export function errorKind(err) {
  if (spendLimit(err)) return "change";
  const status = statusOf(err);
  if (status === 0 || status === 429 || status >= 500) return "retry";
  return "change";
}

export function describeError(err, picked) {
  const status = statusOf(err);
  if (spendLimit(err) || status === 402) return lang.text("page.ai.spend");
  if (status === 0 && picked?.provider === "local") return lang.text("page.ai.local");
  if (status === 0) return lang.text("page.ai.unreachable");
  if (status === 401) return lang.text("page.ai.key_refused");
  if (status === 403) return lang.text("page.ai.no_access");
  if (status === 404) return lang.text("page.ai.no_model");
  if (status === 429) return lang.text("page.ai.too_often");
  if (status === 529 || status === 503) return lang.text("page.ai.busy");
  if (status !== null) return lang.text("page.ai.status", { status });
  return lang.text("page.ai.trouble");
}
