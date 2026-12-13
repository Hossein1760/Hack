"use strict";

const $ = (id) => document.getElementById(id);
const state = { page: "dashboard", refreshTimer: null, postTimer: null, topicTimer: null, toastTimer: null };

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[ch]);
}
function toast(message, kind = "info") {
  const box = $("toast"); if (!box) return;
  box.textContent = message; box.dataset.kind = kind; box.style.display = "block";
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => { box.style.display = "none"; }, 4200);
}
async function api(url, options = {}) {
  const response = await fetch(url, {
    cache: "no-store", ...options,
    headers: { ...(options.headers || {}), "Content-Type": "application/json" }
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || payload.message || ("خطای سرور (" + response.status + ")"));
  return payload;
}
function faDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString("fa-IR");
}
function setPage(page) {
  const titles = {
    dashboard:"نمای کلی رصد", topics:"سوژه‌های پرتکرار", posts:"آرشیو مطالب",
    sources:"مدیریت منابع", telegram:"اتصال تلگرام", about:"درباره و امنیت"
  };
  if (!titles[page]) return;
  state.page = page;
  document.querySelectorAll(".page").forEach(s => s.classList.toggle("active", s.id === page));
  document.querySelectorAll(".nav [data-page]").forEach(b => b.classList.toggle("active", b.dataset.page === page));
  if ($("pageTitle")) $("pageTitle").textContent = titles[page];
  if (page === "sources") loadSources();
  if (page === "topics") loadTopics();
  if (page === "posts") loadPosts();
  if (page === "dashboard") refreshDashboard();
}
function mediaMarkup(post) {
  if (!post.media_url) return "";
  const url = esc(post.media_url);
  if (post.media_type === "video") return '<video class="video" controls preload="metadata" src="' + url + '"></video>';
  return '<a href="' + url + '" target="_blank" rel="noopener"><img class="media" loading="lazy" src="' + url + '" alt="تصویر مطلب"></a>';
}
function postCard(post) {
  const title = post.channel_title || post.channel_username || "کانال";
  return '<article class="row post-card">' + mediaMarkup(post) +
    '<div class="grow"><b>' + esc(title) + '</b><p class="post-text">' +
    esc(post.text || "پست رسانه‌ای بدون کپشن") + '</p><div class="meta"><span>' +
    esc(faDate(post.published_at)) + '</span><span>' + esc(post.media_type || "متن") +
    '</span><a target="_blank" rel="noopener noreferrer" href="' + esc(post.link || "#") +
    '">منبع اصلی ↗</a></div></div></article>';
}
function topicCard(topic) {
  const media = (topic.media || []).map(item => item.type === "video"
    ? '<video class="video" controls preload="metadata" src="' + esc(item.url) + '"></video>'
    : '<img class="media" loading="lazy" src="' + esc(item.url) + '" alt="رسانه سوژه">').join("");
  const channels = (topic.channels || []).map(name => "<span>" + esc(name) + "</span>").join("");
  return '<article class="row topic-card"><div class="topic-num">' +
    Number(topic.channel_count || 0).toLocaleString("fa-IR") + '</div><div class="grow"><b>' +
    esc(topic.title || "سوژه بدون عنوان") + '</b><p class="muted">' + esc(topic.sample || "") +
    '</p><div class="chips">' + channels + '<span>' +
    Number(topic.post_count || 0).toLocaleString("fa-IR") + ' مطلب</span></div>' +
    (media ? '<div class="toolbar topic-media">' + media + '</div>' : "") +
    '</div></article>';
}
async function loadStatus() {
  const data = await api("/api/status");
  $("dot")?.classList.toggle("on", Boolean(data.connected));
  if ($("status")) $("status").textContent = data.connected ? "حساب تلگرام متصل است" : "تلگرام متصل نیست";
  if ($("monitor")) $("monitor").textContent = data.monitoring ? "در حال پایش" : "متوقف";
  if ($("channels")) $("channels").textContent = Number(data.channel_count || 0).toLocaleString("fa-IR");
  if ($("posts")) $("posts").textContent = Number(data.post_count || 0).toLocaleString("fa-IR");
  if ($("topics")) $("topics").textContent = Number(data.topic_count || 0).toLocaleString("fa-IR");
  if ($("last")) $("last").textContent = faDate(data.last_poll);
  return data;
}
async function loadSources() {
  const target = $("sourceList"); if (!target) return;
  try {
    const data = await api("/api/channels");
    target.innerHTML = data.items.length ? data.items.map(c =>
      '<div class="row"><div class="grow"><b>' + esc(c.title || c.username) +
      '</b><small>' + esc(c.username) + ' · ' + esc(c.status) + '</small></div><span class="pill ' +
      (c.accessible ? "ok" : "warn") + '">' + (c.accessible ? "قابل مشاهده" : "خطا / بررسی لازم") +
      '</span><button type="button" class="danger" data-delete-channel="' + Number(c.id) +
      '">حذف</button></div>').join("") : '<div class="empty">هنوز کانالی ثبت نشده است.</div>';
  } catch (e) { target.innerHTML = '<div class="empty">' + esc(e.message) + '</div>'; }
}
async function loadPosts() {
  const target = $("postList"); if (!target) return;
  try {
    const q = new URLSearchParams({days:$("pd")?.value || "7", q:$("pq")?.value || ""});
    const data = await api("/api/posts?" + q);
    target.innerHTML = data.items.length ? data.items.map(postCard).join("") :
      '<div class="empty">مطلبی در این بازه ثبت نشده است.</div>';
  } catch (e) { target.innerHTML = '<div class="empty">' + esc(e.message) + '</div>'; }
}
async function loadTopics() {
  const target = $("topicList"); if (!target) return;
  try {
    const q = new URLSearchParams({days:$("td")?.value || "7", q:$("tq")?.value || ""});
    const data = await api("/api/topics?" + q);
    target.innerHTML = data.items.length ? data.items.map(topicCard).join("") :
      '<div class="empty">سوژه‌ای در این بازه پیدا نشد.</div>';
  } catch (e) { target.innerHTML = '<div class="empty">' + esc(e.message) + '</div>'; }
}
async function refreshDashboard() {
  try {
    await loadStatus();
    const results = await Promise.all([api("/api/posts?days=1&limit=6"), api("/api/topics?days=1&limit=5")]);
    if ($("latestPosts")) $("latestPosts").innerHTML = results[0].items.length ?
      results[0].items.map(postCard).join("") : '<div class="empty">هنوز مطلبی دریافت نشده است.</div>';
    if ($("latestTopics")) $("latestTopics").innerHTML = results[1].items.length ?
      results[1].items.map(topicCard).join("") : '<div class="empty">پس از دریافت مطالب، سوژه‌ها نمایش داده می‌شوند.</div>';
  } catch (e) {
    if ($("status")) $("status").textContent = "ارتباط با سرور برقرار نیست";
    toast(e.message, "error");
  }
}
async function sendLoginCode() {
  try {
    const result = await api("/api/tg/send-code", {method:"POST", body:JSON.stringify({
      api_id:Number($("apiId").value), api_hash:$("apiHash").value.trim(), phone:$("phone").value.trim()
    })});
    $("codeArea").style.display = "block"; $("tgmsg").textContent = result.message; toast(result.message,"success");
  } catch (e) { $("tgmsg").textContent = e.message; toast(e.message,"error"); }
}
async function verifyLoginCode() {
  try {
    const result = await api("/api/tg/verify-code", {method:"POST", body:JSON.stringify({
      code:$("code").value.trim(), password:$("password").value
    })});
    $("tgmsg").textContent = result.message; toast(result.message,"success"); await refreshDashboard();
  } catch (e) { $("tgmsg").textContent = e.message; toast(e.message,"error"); }
}
async function checkTelegram() {
  try { const result = await api("/api/tg/check"); $("tgmsg").textContent = result.message; await refreshDashboard(); }
  catch (e) { $("tgmsg").textContent = e.message; }
}
async function logoutTelegram() {
  if (!window.confirm("نشست محلی تلگرام حذف شود؟")) return;
  try { const result = await api("/api/tg/logout",{method:"POST"}); $("tgmsg").textContent=result.message; toast(result.message,"success"); await refreshDashboard(); }
  catch (e) { toast(e.message,"error"); }
}
async function addChannel() {
  try {
    const result = await api("/api/channels",{method:"POST",body:JSON.stringify({
      input:$("channel").value.trim(), name:$("channelName").value.trim()
    })});
    $("sourceMsg").textContent=result.message; $("modal").style.display="none";
    $("channel").value=""; $("channelName").value="";
    toast(result.message,"success"); await loadSources(); await refreshDashboard();
  } catch (e) { $("sourceMsg").textContent=e.message; toast(e.message,"error"); }
}
async function deleteChannel(id) {
  if (!window.confirm("این کانال و مطالب آرشیوشده آن حذف شوند؟")) return;
  try { await api("/api/channels/"+Number(id),{method:"DELETE"}); toast("کانال حذف شد.","success"); await loadSources(); await refreshDashboard(); }
  catch (e) { toast(e.message,"error"); }
}
async function monitorAction(action) {
  try {
    const result = await api("/api/monitor/"+action,{method:"POST"});
    toast(result.message,"success"); await refreshDashboard();
    if (action==="poll") { await loadPosts(); await loadTopics(); }
  } catch (e) { toast(e.message,"error"); }
}
function bindEvents() {
  document.querySelectorAll(".nav [data-page]").forEach(b=>b.addEventListener("click",()=>setPage(b.dataset.page)));
  document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>setPage(b.dataset.go)));
  $("add")?.addEventListener("click",()=>$("modal").style.display="flex");
  $("cancel")?.addEventListener("click",()=>$("modal").style.display="none");
  $("saveChannel")?.addEventListener("click",addChannel);
  $("sourceList")?.addEventListener("click",e=>{const b=e.target.closest("[data-delete-channel]");if(b)deleteChannel(b.dataset.deleteChannel);});
  $("sendCode")?.addEventListener("click",sendLoginCode);
  $("verify")?.addEventListener("click",verifyLoginCode);
  $("check")?.addEventListener("click",checkTelegram);
  $("logout")?.addEventListener("click",logoutTelegram);
  $("start")?.addEventListener("click",()=>monitorAction("start"));
  $("stop")?.addEventListener("click",()=>monitorAction("stop"));
  $("poll")?.addEventListener("click",()=>monitorAction("poll"));
  $("export")?.addEventListener("click",()=>{window.location.href="/api/export.csv";});
  $("pd")?.addEventListener("change",loadPosts);
  $("td")?.addEventListener("change",loadTopics);
  $("pq")?.addEventListener("input",()=>{clearTimeout(state.postTimer);state.postTimer=setTimeout(loadPosts,300);});
  $("tq")?.addEventListener("input",()=>{clearTimeout(state.topicTimer);state.topicTimer=setTimeout(loadTopics,300);});
}
async function initialize() {
  bindEvents(); await refreshDashboard();
  state.refreshTimer=setInterval(refreshDashboard,15000);
}
document.addEventListener("DOMContentLoaded",initialize);
