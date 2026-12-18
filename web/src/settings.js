// 설정 페이지의 시작점이다. 엔진은 없다.
//
// 이 기기에 기억한 키의 이름표와 제공사를 보이고, 키마다 또는 전부 지운다.
// 키는 풀지 않는다. 마지막 키를 지우면 키를 잠그던 열쇠도 함께 지운다(keys.js).

import { PROVIDER_NAMES, deleteAllKeys, deleteKey, savedKeys } from "./keys.js";
import { $ } from "./util.js";

async function drawSavedKeys() {
  let list = [];
  try {
    list = await savedKeys();
  } catch (err) {
    console.warn("reading saved keys failed:", err?.name ?? "");
  }
  const rows = list.map((saved) => {
    const row = document.createElement("li");
    const name = document.createElement("span");
    name.className = "saved-name";
    name.textContent = saved.name;
    const provider = document.createElement("span");
    provider.className = "saved-provider";
    provider.textContent = PROVIDER_NAMES[saved.provider] ?? saved.provider;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "plain";
    remove.textContent = "지우기";
    remove.setAttribute("aria-label", `${saved.name} 지우기`);
    remove.onclick = async () => {
      await deleteKey(saved.id);
      await drawSavedKeys();
    };
    row.append(name, provider, remove);
    return row;
  });
  $("saved-list").replaceChildren(...rows);
  $("no-saved").hidden = rows.length > 0;
  $("forget-all").hidden = rows.length === 0;
}

$("forget-all").onclick = async () => {
  await deleteAllKeys();
  await drawSavedKeys();
};
drawSavedKeys();
