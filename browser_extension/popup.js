let cachedProfile = null;

function setStatus(msg) {
  document.getElementById("statusMsg").textContent = msg;
}

function renderProfileBadge(profile) {
  cachedProfile = profile;
  const badge = document.getElementById("profileBadge");
  const summary = document.getElementById("profileSummary");
  const b = (profile && profile.basic) || {};
  if (b.name || b.phone) {
    badge.className = "pill ok";
    badge.textContent = "已就绪";
    const roles = ((profile.job_preferences && profile.job_preferences.target_roles) || []).join(" / ");
    summary.textContent = `${b.name || "未填姓名"} · ${b.phone || "无手机"} · ${roles || "未填意向岗位"}`;
  } else {
    badge.className = "pill warn";
    badge.textContent = "待同步";
    summary.textContent = "尚未读取到完整档案，请先同步控制台或导入 profile.json。";
  }
}

async function syncFromServer() {
  const baseUrl = document.getElementById("serverUrl").value.trim().replace(/\/+$/, "");
  await chrome.storage.local.set({ serverUrl: baseUrl });
  try {
    const resp = await fetch(`${baseUrl}/api/profile`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    await chrome.storage.local.set({ cachedProfile: data.profile });
    renderProfileBadge(data.profile);
    setStatus("已从本地控制台同步最新档案！");
  } catch (err) {
    setStatus(`未连接到本地控制台（${err.message}），可使用缓存或下方导入 profile.json。`);
  }
}

document.getElementById("syncBtn").addEventListener("click", syncFromServer);

document.getElementById("jsonFileInput").addEventListener("change", async (e) => {
  const file = e.target.files && e.target.files[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    await chrome.storage.local.set({ cachedProfile: parsed });
    renderProfileBadge(parsed);
    setStatus("已从本地 JSON 文件加载档案到扩展缓存！");
  } catch (err) {
    setStatus("JSON 解析失败：" + err.message);
  }
});

document.getElementById("fillBtn").addEventListener("click", async () => {
  if (!cachedProfile) {
    setStatus("请先同步本地控制台或导入 profile.json！");
    return;
  }
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.id) {
    setStatus("未找到当前活动标签页。");
    return;
  }
  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: (profile) => window.__fillResumeFields(profile),
      args: [cachedProfile],
    });
    const out = results && results[0] && results[0].result;
    if (out) {
      setStatus(`已完成填充：共填入 ${out.filledCount} 个字段（${out.filledLabels.slice(0, 6).join("、")}）。`);
    }
  } catch (err) {
    setStatus("填表执行失败（请确认当前不是系统受限页面）：" + err.message);
  }
});

document.getElementById("copyPdfBtn").addEventListener("click", async () => {
  const pdfPath = cachedProfile && cachedProfile.resume_pdf;
  if (!pdfPath) {
    setStatus("当前档案尚未绑定 resume_pdf 路径，可在控制台点击一键生成简历。");
    return;
  }
  await navigator.clipboard.writeText(pdfPath);
  setStatus("已复制 PDF 简历路径，在官网上传框直接 Ctrl+V 即可：\n" + pdfPath);
});

document.getElementById("logAppBtn").addEventListener("click", async () => {
  const baseUrl = document.getElementById("serverUrl").value.trim().replace(/\/+$/, "");
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const title = (tab && tab.title) || "官网投递";
  const url = (tab && tab.url) || "";
  const role = ((cachedProfile && cachedProfile.job_preferences && cachedProfile.job_preferences.target_roles) || [])[0] || "未知岗位";
  try {
    const resp = await fetch(`${baseUrl}/api/applications`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        company: title.slice(0, 40),
        role,
        portal_url: url,
        status: "submitted",
        phone_used: (cachedProfile && cachedProfile.basic && cachedProfile.basic.phone) || "",
        notes: "通过浏览器扩展辅助填表并记录",
      }),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    setStatus("已同步记录到本地投递台账！");
  } catch (err) {
    setStatus("记录失败（需先启动本地控制台）：" + err.message);
  }
});

(async function init() {
  const saved = await chrome.storage.local.get(["serverUrl", "cachedProfile"]);
  if (saved.serverUrl) document.getElementById("serverUrl").value = saved.serverUrl;
  if (saved.cachedProfile) renderProfileBadge(saved.cachedProfile);
  syncFromServer();
})();
