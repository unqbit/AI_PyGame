// Browser side of the game: the chat panel and sending requests to the AI provider.
//
// Python (running in WebAssembly) builds every request body and reads every
// response. This file only moves strings between Python, the page and the
// provider's official SDK. Every value crossing to or from Python is JSON with
// only ASCII characters, so non-ASCII text cannot be garbled on the way. The API key lives in this module's memory and is
// never handed to Python, stored in the browser, or sent anywhere but the provider.

import Anthropic from "@anthropic-ai/sdk";

const $ = (id) => document.getElementById(id);

let apiKey = null;
let settings = null;
const playerMessages = [];
let response = null;

// One sender per provider. Each takes a request body and resolves to a response object.
const senders = {
  anthropic: async (body) => {
    const client = new Anthropic({ apiKey, dangerouslyAllowBrowser: true });
    return client.beta.messages.create(body);
  },
};

function describeError(err) {
  if (err instanceof Anthropic.AuthenticationError) return "The API key was rejected.";
  if (err instanceof Anthropic.PermissionDeniedError) return "This API key is not allowed to use that model.";
  if (err instanceof Anthropic.RateLimitError) return "Too many requests. Wait a moment and try again.";
  if (err instanceof Anthropic.APIConnectionError) return "Could not reach the AI service.";
  if (err instanceof Anthropic.APIError) return `The AI service returned an error (${err.status}).`;
  return "Something went wrong while talking to the AI.";
}

// JSON with every non-ASCII UTF-16 unit written as \uXXXX. Surrogate pairs stay
// pairs of escapes, which JSON decoders join back into one character.
function toPython(value) {
  return JSON.stringify(value).replace(
    /[\u007f-\uffff]/g,
    (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
  );
}

function show(speaker, text) {
  const line = document.createElement("div");
  line.className = `msg ${speaker}`;
  line.textContent = text;
  $("log").append(line);
  $("log").scrollTop = $("log").scrollHeight;
}

function setBusy(busy) {
  $("message").disabled = busy;
  $("send").disabled = busy;
  $("chat").classList.toggle("busy", busy);
  if (!busy) $("message").focus();
}

function start(event) {
  event.preventDefault();
  const key = $("key").value.trim();
  if (!key) return;
  apiKey = key;
  $("key").value = "";
  settings = { provider: $("provider").value, model: $("model").value };
  $("setup").hidden = true;
  $("chat").hidden = false;
  setBusy(false);
}

function send(event) {
  event.preventDefault();
  const text = $("message").value.trim();
  if (!text) return;
  $("message").value = "";
  // Hints only matter until the player starts talking.
  for (const hint of $("log").querySelectorAll(".msg.hint")) hint.remove();
  show("player", text);
  playerMessages.push(text);
}

// Called from Python. Arguments and return values are ASCII-only JSON strings
// (or null), so nothing depends on how strings are converted at the boundary.
window.aipg = {
  // Python lists the providers and models it supports, as JSON: {provider: [models]}.
  offer(json) {
    const offered = JSON.parse(json);
    const provider = $("provider");
    const model = $("model");
    provider.replaceChildren(...Object.keys(offered).map((p) => new Option(p, p)));
    const fillModels = () =>
      model.replaceChildren(...offered[provider.value].map((m) => new Option(m, m)));
    provider.onchange = fillModels;
    fillModels();
    $("start").disabled = false;
    $("start").textContent = "Start";
  },
  settings: () => (settings ? toPython(settings) : null),
  takePlayerMessage() {
    const text = playerMessages.shift();
    return text === undefined ? null : toPython(text);
  },
  // {speaker, text}
  say(json) {
    const { speaker, text } = JSON.parse(json);
    show(speaker, text);
  },
  setBusy: (json) => setBusy(JSON.parse(json)),
  request(json) {
    response = null;
    senders[settings.provider](JSON.parse(json))
      .then((message) => {
        response = toPython({ ok: true, message });
      })
      .catch((err) => {
        console.warn("AI request failed:", err?.status ?? "", err?.name ?? "");
        response = toPython({ ok: false, error: describeError(err) });
      });
  },
  takeResponse() {
    const r = response;
    response = null;
    return r;
  },
};

$("setup").addEventListener("submit", start);
$("chat").addEventListener("submit", send);
