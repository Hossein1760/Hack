"use strict";

const $ = (id) => document.getElementById(id);
const state = {
  page: "dashboard",
  currentMeta: {},
  topicTimer: null,
  postTimer: null,
  toastTimer: null,
  busy: false,
  searchController: null,
  stopRequested: false,
  topicsById: Object.create(null),
  manualSources: [],
  manualQueryText: "",
  channels: [],
  selectedChannelIds: new Set(),
  channelFilter: ""
};

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  })[ch]);
}
function toast(message, kind = "info") {
  const box = $("toast");
  if (!box) return;
  box.textContent = message;
  box.dataset.kind = kind;
  box.style.display = "block";
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => { box.style.display = "none"; }, 4500);
}
async function api(url, options = {}) {
  const response = await fetch(url, {
    cache: "no-store",
    ...options,
    headers: { ...(options.headers || {}), "Content-Type": "application/json" }
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.detail || result.message || ("خطای سرور " + response.status));
  return result;
}
function faDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString("fa-IR");
}
function localDateValue(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return y + "-" + m + "-" + d;
}
function initDateRange() {
  const now = new Date();
  const week = new Date(now);
  week.setDate(now.getDate() - 6);
  $("endDate").value = localDateValue(now);
  $("startDate").value = localDateValue(week);
}
function setPage(page) {
  const titles = {
    dashboard:"میز رصد و جست‌وجو",
    topics:"سوژه‌های مشترک",
    posts:"جست‌وجوی دستی",
    sources:"مدیریت کانال‌ها",
    settings:"تنظیمات برنامه",
    banks:"یافته‌های قبلی",
    about:"راهنما و محدودیت‌ها"
  };
  if (!titles[page]) return;
  state.page = page;
  document.querySelectorAll(".page").forEach(section => section.classList.toggle("active", section.id === page));
  document.querySelectorAll(".nav [data-page]").forEach(button => button.classList.toggle("active", button.dataset.page === page));
  if ($("pageTitle")) $("pageTitle").textContent = titles[page];
  if (page === "sources") loadSources();
  if (page === "posts") loadCurrentSearchOutput();
  if (page === "topics") loadTopics();
  if (page === "dashboard") refreshStatus();
}
function postMedia(post) {
  if (!post.media_url) return "";
  const type = post.media_type || "image";
  const label = type === "video" ? "ویدئو" : "تصویر";
  const preview = type === "video"
    ? '<div class="video-cover">▶</div>'
    : '<img src="' + esc(post.media_url) + '" alt="رسانه پیام" loading="lazy">';
  const viewLabel = Number(post.views || 0) > 0 ? ' · ' + Number(post.views).toLocaleString("fa-IR") + ' بازدید' : "";
  return '<div class="media-unit"><button type="button" class="media-open" data-media-url="' + esc(post.media_url) +
    '" data-media-type="' + esc(type) + '" data-media-title="' + esc(post.channel_title || post.channel_username || "رسانه") +
    '" data-source-url="' + esc(post.link || "") + '">' + preview + '<span class="media-label">' + label + ' · بازکردن</span></button>' +
    '<div class="media-caption">' + esc(post.channel_title || post.channel_username || "") + esc(viewLabel) + '</div>' +
    '<a class="media-download" href="' + esc(post.media_url) + '" download>↓ دانلود فایل</a></div>';
}
function topicMedia(media) {
  if (!media || !media.length) return '<div class="muted">برای این سوژه رسانه قابل دریافت پیدا نشد.</div>';
  return '<div class="gallery">' + media.map(item => postMedia({
    media_url:item.url, media_type:item.type, channel_title:item.channel,
    views:item.views, link:item.link
  })).join("") + '</div>';
}
function renderSource(source) {
  const items = source.items || [];
  return '<details class="source"><summary>' + esc(source.title || source.username || "کانال") +
    ' · ' + Number(source.post_count || items.length).toLocaleString("fa-IR") + ' پیام' +
    ' <span class="pill">' + faDate(source.newest) + '</span></summary>' +
    items.map(item => '<div class="source-item">' +
      '<p>' + esc(item.text || "پیام بدون متن") + '</p>' +
      '<div class="meta"><span class="pill">' + esc(item.relation_label || "گزارش مستقیم") + '</span><span>' + esc(faDate(item.published_at)) + '</span>' +
      (item.media_url ? '<button type="button" class="ghost" style="padding:3px 7px" data-media-url="' + esc(item.media_url) +
        '" data-media-type="' + esc(item.media_type || "image") + '" data-media-title="' + esc(source.title || "") +
        '" data-source-url="' + esc(item.link || "") + '">مشاهده رسانه</button>' : '') +
      (item.link ? '<a href="' + esc(item.link) + '" target="_blank" rel="noopener">پیام اصلی ↗</a>' : '') +
      '</div></div>').join("") + '</details>';
}
function sourceInitial(value) {
  const clean = String(value || "").replace(/[@#]/g, "").trim();
  const parts = clean.split(/\s+/).filter(Boolean);
  return (parts.length > 1 ? parts.slice(0, 2).map(x => Array.from(x)[0]).join("") : Array.from(clean).slice(0, 2).join("")) || "ر";
}
function renderTopic(topic) {
  const sources = topic.sources || [];
  const media = topic.media || [];
  const hero = topic.representative_media || media[0] || null;
  let coverContent = "";
  if (hero) {
    const url = esc(hero.url || "");
    coverContent = hero.type === "video"
      ? '<video src="' + url + '" muted autoplay loop playsinline preload="metadata"></video>'
      : '<img src="' + url + '" alt="تصویر اصلی سوژه" loading="lazy">';
  } else {
    coverContent = '<div class="ig-cover-empty"><span class="cover-symbol">◉</span><b>رسانه‌ای برای این رویداد دریافت نشده</b><small>متن خبرها و منابع در دسترس است</small></div>';
  }
  const coverAction = hero
    ? ' data-media-url="' + esc(hero.url) + '" data-media-type="' + esc(hero.type || "image") + '" data-media-title="' + esc(topic.title || "رسانه سوژه") + '" data-source-url="' + esc(hero.link || "") + '"'
    : "";
  const sourcesHtml = sources.map((source, index) =>
    '<button type="button" class="ig-source-button" data-source-topic="' + esc(topic.id) +
      '" data-source-index="' + index + '" title="مشاهده متن خام خبرهای ' + esc(source.title || source.username || "این منبع") + '">' +
      '<span class="ig-source-avatar">' + esc(sourceInitial(source.title || source.username)) + '</span>' +
      '<span class="ig-source-name">' + esc(source.title || source.username || "کانال") + '</span>' +
      '<span class="ig-source-count">' + Number(source.post_count || 0).toLocaleString("fa-IR") + ' پیام</span>' +
    '</button>'
  ).join("");
  return '<article class="ig-topic-card">' +
    '<div class="ig-cover-wrap">' +
      '<button type="button" class="ig-cover"' + coverAction + ' aria-label="بازکردن رسانه اصلی سوژه">' +
        coverContent + '<span class="ig-cover-shade"></span>' +
        '<span class="ig-cover-top"><span class="ig-cover-badge">سوژه مشترک</span><span class="ig-cover-badge">' +
          Number(topic.channel_count || 0).toLocaleString("fa-IR") + ' منبع</span></span>' +
        '<span class="ig-cover-bottom"><strong>' + esc(hero ? ((hero.type === "video" ? "ویدئوی منتخب از " : "تصویر منتخب از ") + (hero.channel || "منابع")) : "رسانه این سوژه در پیام‌ها موجود نیست") + '</strong>' +
          (hero ? '<span class="ig-cover-play">' + (hero.type === "video" ? "▶" : "⌕") + '</span>' : '') +
        '</span>' +
      '</button>' +
      '<button type="button" class="raw-corner-btn" data-topic-raw="' + esc(topic.id) + '">متن خام</button>' +
    '</div>' +
    '<div class="ig-card-body">' +
      '<h3 class="ig-topic-title">' + esc(topic.title || "") + '</h3>' +
      '<div class="editorial-summary"><span class="editorial-label">خلاصه تحریری بر پایه پیام‌های این پرونده</span>' +
        '<p class="ig-topic-summary editorial-text">' + esc(topic.summary || "خلاصه تحریری برای این سوژه آماده نشد.") + '</p></div>' +
      '<div class="ig-topic-meta">' +
        '<span class="pill ok">' + Number(topic.channel_count || 0).toLocaleString("fa-IR") + ' خبرگزاری / کانال</span>' +
        '<span class="pill">' + Number(topic.post_count || 0).toLocaleString("fa-IR") + ' پیام</span>' +
        '<span class="pill">آخرین انتشار: ' + esc(faDate(topic.newest)) + '</span>' +
      '</div>' +
      '<div class="ig-source-label">منابع پرونده؛ برای مشاهده متن خام هر منبع، نام آن را انتخاب کن</div>' +
      '<div class="ig-source-strip">' + (sourcesHtml || '<span class="muted">منبعی ثبت نشده است.</span>') + '</div>' +
      (topic.relation_summary ? '<p class="muted">' + esc(topic.relation_summary) + '</p>' : '') +
      '<div class="ig-card-footer"><p class="muted">شناسه پرونده: ' + esc(String(topic.id || "").slice(0, 8)) + '</p>' +
        '<div class="ig-card-actions">' +
          '<button class="primary" data-report-id="' + esc(topic.id) +
            '" data-report-min="' + Number($("topicThreshold")?.value || $("minChannels")?.value || 2) +
            '">رصدنامه Word</button>' +
          '<button class="ghost" data-copy-topic="' + esc(topic.id) + '">کپی عنوان</button>' +
        '</div>' +
      '</div>' +
    '</div>' +
  '</article>';
}

function renderCoverageItem(item, sourceTitle) {
  const mediaHtml = item.media_url
    ? (item.media_type === "video"
        ? '<button type="button" class="ghost" data-media-url="' + esc(item.media_url) +
          '" data-media-type="video" data-media-title="' + esc(sourceTitle || "") +
          '" data-source-url="' + esc(item.link || "") + '">▶ مشاهده ویدئو</button>'
        : '<button type="button" class="coverage-media-button" data-media-url="' + esc(item.media_url) +
          '" data-media-type="image" data-media-title="' + esc(sourceTitle || "") +
          '" data-source-url="' + esc(item.link || "") + '"><img class="coverage-media" src="' +
          esc(item.media_url) + '" alt="تصویر خبر" loading="lazy"></button>')
    : "";
  return '<article class="coverage-item">' +
    '<div class="coverage-item-head"><span class="pill">' + esc(item.relation_label || "گزارش مستقیم") +
    '</span><span class="muted">' + esc(faDate(item.published_at)) + '</span></div>' +
    '<p>' + esc(item.text || "پیام بدون متن") + '</p>' + mediaHtml +
    '<div class="meta">' + (item.link ? '<a href="' + esc(item.link) +
    '" target="_blank" rel="noopener">مشاهده پیام اصلی ↗</a>' : "") +
    '</div></article>';
}
function renderCoverageMessages(source, dossierTitle) {
  $("coverageTitle").textContent = "متن خام · " + (source.title || source.username || "خبرگزاری");
  const items = source.items || [];
  $("coverageSubtitle").textContent =
    dossierTitle + " · نمایش " + Number(items.length).toLocaleString("fa-IR") +
    " پیام از " + Number(source.post_count || items.length).toLocaleString("fa-IR") + " پیام این منبع";
  $("coverageContent").innerHTML = items.length
    ? items.map(item => renderCoverageItem(item, source.title || source.username)).join("")
    : '<div class="empty">از این منبع پیامی در پرونده موجود نیست.</div>';
  $("coverageModal").classList.add("show");
}
async function openTopicRaw(topicId) {
  const topic = state.topicsById[String(topicId)];
  if (!topic) {
    toast("پرونده این سوژه در دسترس نیست؛ سوژه‌ها را دوباره بارگذاری کن.", "error");
    return;
  }
  const button = document.querySelector('[data-topic-raw="' + String(topicId).replace(/"/g, '\\"') + '"]');
  if (button) button.disabled = true;
  try {
    const params = new URLSearchParams({
      min_channels:String($("topicThreshold")?.value || $("minChannels")?.value || 2)
    });
    const data = await api("/api/topics/" + encodeURIComponent(topicId) + "/messages?" + params.toString());
    const sources = data.sources || [];
    const total = Number(data.post_count || 0);
    $("coverageTitle").textContent = "متن خام · " + (data.title || topic.title);
    $("coverageSubtitle").textContent =
      Number(sources.length).toLocaleString("fa-IR") + " منبع · " +
      total.toLocaleString("fa-IR") + " پیام گردآوری‌شده در این پرونده";
    $("coverageContent").innerHTML = sources.length ? sources.map(source => {
      const items = source.items || [];
      return '<section class="coverage-source-group">' +
        '<div class="coverage-source-heading"><strong>' + esc(source.title || source.username || "منبع") + '</strong>' +
        '<span class="pill">' + Number(source.post_count || items.length).toLocaleString("fa-IR") + ' پیام</span></div>' +
        items.map(item => renderCoverageItem(item, source.title || source.username)).join("") +
        '</section>';
    }).join("") : '<div class="empty">پیامی برای نمایش در این پرونده وجود ندارد.</div>';
    $("coverageModal").classList.add("show");
  } catch (error) {
    toast(error.message || "دریافت متن خام سوژه ناموفق بود.", "error");
  } finally {
    if (button) button.disabled = false;
  }
}
function openCoverage(topicId, sourceIndex) {
  const topic = state.topicsById[String(topicId)];
  const source = topic?.sources?.[Number(sourceIndex)];
  if (!topic || !source) {
    toast("خبرهای این منبع در دسترس نیستند؛ سوژه‌ها را دوباره بارگذاری کن.", "error");
    return;
  }
  renderCoverageMessages(source, topic.title || "سوژه مشترک");
}
function openManualCoverage(sourceIndex) {
  const source = state.manualSources[Number(sourceIndex)];
  if (!source) {
    toast("مطالب این خبرگزاری در دسترس نیست؛ نتایج جست‌وجوی دستی را دوباره بارگذاری کن.", "error");
    return;
  }
  renderCoverageMessages(source, state.manualQueryText || "جست‌وجوی دستی");
}
function closeCoverage() {
  $("coverageModal").classList.remove("show");
  $("coverageContent").innerHTML = "";
}

async function refreshStatus() {
  try {
    const data = await api("/api/status");
    $("dot")?.classList.toggle("on", Boolean(data.connected));
    if ($("status")) $("status").textContent = data.connected ? "حساب تلگرام متصل است" : "تلگرام متصل نیست";
    if ($("channels")) $("channels").textContent = Number(data.channel_count || 0).toLocaleString("fa-IR");
    if ($("posts")) $("posts").textContent = Number(data.post_count || 0).toLocaleString("fa-IR");
    if ($("topics")) $("topics").textContent = Number(data.topic_count || 0).toLocaleString("fa-IR");
    if ($("last")) $("last").textContent = faDate(data.last_poll);
    if (data.search_meta) state.currentMeta = data.search_meta;
    const canSave = Number(data.post_count || 0) > 0;
    ["saveBankBtn","saveBankPageBtn"].forEach(id => { if ($(id)) $(id).disabled = !canSave; });
    return data;
  } catch (error) {
    if ($("status")) $("status").textContent = "سرور در دسترس نیست";
    return null;
  }
}
function searchSummary(result) {
  const meta = result.search_meta || {};
  const errors = result.errors || [];
  let html = '<b>' + esc(result.message || "جست‌وجو انجام شد.") + '</b><br>' +
    'بازه: ' + esc(meta.start_date || "") + ' تا ' + esc(meta.end_date || "") +
    ' · کانال‌های موفق: ' + Number(meta.successful_channels || 0).toLocaleString("fa-IR") +
    ' از ' + Number(meta.scanned_channels || 0).toLocaleString("fa-IR");
  if (errors.length) html += '<br><span style="color:#e5c16e">منابع دارای خطا: ' + errors.map(x => esc(x.channel) + " (" + esc(x.error) + ")").join("، ") + '</span>';
  $("searchInfo").innerHTML = html;
}
async function runSearch() {
  if (state.busy) return;
  const start = $("startDate").value, end = $("endDate").value;
  const mode = $("searchMode").value;
  const maxMessages = Number($("maxPerChannel").value);
  const keywords = $("searchKeywords")?.value || "";
  const selectedChannelIds = Array.from(state.selectedChannelIds).map(Number).filter(Number.isInteger);
  if (!selectedChannelIds.length) return toast("حداقل یک کانال را برای جست‌وجو انتخاب کن.", "error");
  if (!start || !end) return toast("تاریخ شروع و پایان را تعیین کن.", "error");
  if (end < start) return toast("تاریخ پایان نمی‌تواند قبل از شروع باشد.", "error");
  if (!Number.isInteger(maxMessages) || maxMessages < 1 || maxMessages > 50000) {
    return toast("حداکثر پیام باید عددی بین ۱ تا ۵۰٬۰۰۰ باشد.", "error");
  }
  if (mode === "keywords" && !keywords.trim()) {
    return toast("شرح رویداد موردنظر را وارد کن.", "error");
  }

  state.busy = true;
  state.currentMeta = {...state.currentMeta, mode, query_text:keywords};
  state.stopRequested = false;
  state.searchController = new AbortController();
  $("searchActivity").style.display = "block";
  $("searchBtn").disabled = true;
  $("stopSearch").hidden = false;
  $("stopSearch").disabled = false;
  $("searchProgress").style.display = "block";
  $("topicThreshold").value = String($("minChannels").value || 2);
  setPage(mode === "keywords" ? "posts" : "topics");
  $("searchInfo").textContent = mode === "keywords"
    ? "جست‌وجوی دستی کلیدواژه‌ها در کانال‌ها آغاز می‌شود…"
    : "در حال بررسی متن کانال‌ها و کشف سوژه‌های مشترک…";
  if (mode === "keywords") {
    $("postList").innerHTML = '<div class="empty">به‌محض یافتن پیام‌های دارای کلیدواژه، اینجا نمایش داده می‌شوند.</div>';
  } else {
    $("topicList").innerHTML = '<div class="empty">در حال دریافت پیام‌ها؛ سوژه‌های مشترک به‌محض شناسایی نمایش داده می‌شوند.</div>';
  }

  try {
    const response = await fetch("/api/search", {
      method:"POST", cache:"no-store",
      signal:state.searchController.signal,
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({
        start_date:start, end_date:end,
        min_channels:Number($("minChannels").value || 2),
        max_per_channel:maxMessages,
        mode,
        keywords:"",
        query_text:keywords,
        keyword_match:"any",
        channel_ids:selectedChannelIds,
        tz_offset_minutes:new Date(start + "T00:00:00").getTimezoneOffset()
      })
    });
    if (!response.ok) {
      const problem = await response.json().catch(() => ({}));
      throw new Error(problem.detail || problem.message || ("خطای سرور " + response.status));
    }
    if (!response.body) throw new Error("مرورگر امکان دریافت زنده نتایج را فراهم نکرد.");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "", finalResult = null;
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, {stream:true});
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.type === "started") {
          state.currentMeta = event.search_meta || {};
          $("searchInfo").textContent = mode === "keywords"
            ? "جست‌وجوی دستی آغاز شد؛ پیام‌های منطبق تدریجی نمایش داده می‌شوند."
            : "جست‌وجو آغاز شد؛ سوژه‌های مشترک به‌تدریج نمایش داده می‌شوند.";
        } else if (event.type === "progress") {
          state.currentMeta = event.search_meta || {};
          const progressText = "بررسی " + Number(event.completed_channels).toLocaleString("fa-IR") +
            " از " + Number(event.channel_count).toLocaleString("fa-IR") + " کانال · " +
            Number(event.post_count).toLocaleString("fa-IR") +
            (mode === "keywords" ? " پیام منطبق" : " پیام دریافت‌شده") +
            (mode === "topics" ? " · " + Number(event.topic_count).toLocaleString("fa-IR") + " سوژه مشترک" : "");
          $("searchInfo").textContent = progressText +
            (event.last_channel ? " · منبع در حال بررسی: " + event.last_channel : "") +
            (event.wait_seconds ? " · محدودیت موقت تلگرام؛ ادامه پس از " +
              Number(event.wait_seconds).toLocaleString("fa-IR") + " ثانیه مکث" : "");
          if (mode === "keywords") {
            await loadManualResults();
          } else {
            await Promise.all([loadTopics(), loadPosts()]);
          }
        } else if (event.type === "complete") {
          finalResult = event;
        }
      }
    }
    if (buffer.trim()) {
      const event = JSON.parse(buffer);
      if (event.type === "complete") finalResult = event;
    }
    if (!finalResult) throw new Error("ارتباط جست‌وجوی زنده پیش از دریافت نتیجه نهایی قطع شد.");
    state.currentMeta = finalResult.search_meta || {};
    searchSummary(finalResult);
    await refreshStatus();
    if (mode === "topics") {
      await Promise.all([loadTopics(), loadPosts()]);
    } else {
      await loadManualResults();
      setPage("posts");
    }
    toast("جست‌وجو کامل شد.", "success");
  } catch (error) {
    if (error.name === "AbortError" || state.stopRequested) {
      $("searchInfo").textContent = "جست‌وجو متوقف شد. یافته‌هایی که تا این لحظه دریافت شده‌اند حفظ شده‌اند.";
      toast("جست‌وجو متوقف شد؛ نتایج دریافت‌شده باقی ماندند.", "info");
      await refreshStatus();
      if (mode === "keywords") await loadManualResults();
      else await Promise.all([loadTopics(), loadPosts()]);
    } else {
      $("searchInfo").textContent = error.message;
      toast(error.message, "error");
    }
  } finally {
    state.busy = false;
    state.searchController = null;
    $("searchBtn").disabled = false;
    $("stopSearch").hidden = true;
    $("stopSearch").disabled = false;
    $("searchProgress").style.display = "none";
    if (mode === "keywords") {
      const canExport = Number(state.currentMeta.post_count || 0) > 0;
      if ($("manualReportBtn")) $("manualReportBtn").disabled = !canExport;
      if ($("manualSaveBtn")) $("manualSaveBtn").disabled = !canExport;
    }
  }
}
function stopSearch() {
  if (!state.busy || !state.searchController) return;
  state.stopRequested = true;
  $("stopSearch").disabled = true;
  $("searchInfo").textContent = "درخواست توقف ارسال شد؛ دریافت پیام‌ها متوقف می‌شود…";
  state.searchController.abort();
}
async function loadTopics() {
  const targets = ["topicList","featuredTopics"].map($).filter(Boolean);
  if (!targets.length) return;
  const q = new URLSearchParams({
    min_channels:String($("topicThreshold")?.value || $("minChannels")?.value || 2),
    q:$("topicQuery")?.value || ""
  });
  try {
    const result = await api("/api/topics?" + q.toString());
    state.topicsById = Object.create(null);
    result.items.forEach(topic => { state.topicsById[String(topic.id)] = topic; });
    const html = result.items.length
      ? '<div class="topic-feed">' + result.items.map(renderTopic).join("") + '</div>'
      : '<div class="empty">در این بازه، سوژه‌ای که در تعداد کانال مستقل انتخاب‌شده تکرار شده باشد پیدا نشد.</div>';
    targets.forEach(target => { target.innerHTML = html; });
    if ($("topics")) $("topics").textContent = Number(result.items.length).toLocaleString("fa-IR");
  } catch (error) {
    targets.forEach(target => { target.innerHTML = '<div class="empty">' + esc(error.message) + '</div>'; });
  }
}
function renderPost(post) {
  return '<div class="row">' + (post.media_url ? '<div style="width:118px;flex-shrink:0">' + postMedia(post) + '</div>' : '') +
    '<div class="grow"><b>' + esc(post.channel_title || post.channel_username) + '</b>' +
    '<p class="post-text">' + esc(post.text || "پیام رسانه‌ای بدون کپشن") + '</p>' +
    '<div class="meta"><span class="pill">' + esc(post.relation_label || "گزارش مستقیم") + '</span><span>' + esc(faDate(post.published_at)) + '</span>' +
    (post.link ? '<a href="' + esc(post.link) + '" target="_blank" rel="noopener">منبع اصلی ↗</a>' : '') + '</div></div></div>';
}
function renderManualSource(source, index) {
  const cover = source.cover || null;
  let coverContent = "";
  if (cover) {
    coverContent = cover.type === "video"
      ? '<video src="' + esc(cover.url) + '" muted autoplay loop playsinline preload="metadata"></video>'
      : '<img src="' + esc(cover.url) + '" alt="تصویر منتخب ' + esc(source.title || "خبرگزاری") + '" loading="lazy">';
  } else {
    coverContent = '<div class="ig-cover-empty"><span class="cover-symbol">▧</span><b>تصویری از این منبع دریافت نشده</b><small>خلاصه و متن پیام‌ها در دسترس است</small></div>';
  }
  const coverAction = cover
    ? ' data-media-url="' + esc(cover.url) + '" data-media-type="' + esc(cover.type || "image") +
      '" data-media-title="' + esc(source.title || "خبرگزاری") + '" data-source-url="' + esc(cover.link || "") + '"'
    : "";
  const coverButton = '<button type="button" class="ig-cover manual-source-cover"' + coverAction +
    ' aria-label="بازکردن تصویر منتخب ' + esc(source.title || source.username || "این منبع") + '">' +
      coverContent + '<span class="ig-cover-shade"></span>' +
      '<span class="ig-cover-top"><span class="ig-cover-badge">خبرگزاری / منبع</span><span class="ig-cover-badge">' +
        Number(source.post_count || 0).toLocaleString("fa-IR") + ' خبر</span></span>' +
      '<span class="ig-cover-bottom"><strong>' + esc(source.title || source.username || "خبرگزاری") +
        '</strong><span class="ig-cover-play">⌕</span></span>' +
    '</button>';
  return '<article class="ig-topic-card manual-source-card">' + coverButton +
    '<div class="ig-card-body">' +
      '<h3 class="ig-topic-title manual-source-title">' + esc(source.title || source.username || "خبرگزاری") + '</h3>' +
      '<div class="manual-topic-heading"><span>موضوع جست‌وجو</span><strong>' +
        esc(source.topic_title || state.manualQueryText || "جست‌وجوی دستی") + '</strong></div>' +
      '<div class="editorial-summary"><span class="editorial-label">خلاصه تحریری مطالب این منبع</span>' +
        '<p class="ig-topic-summary editorial-text">' + esc(source.summary || "خلاصه تحریری برای مطالب این منبع آماده نشد.") + '</p></div>' +
      '<div class="ig-topic-meta">' +
        '<span class="pill ok">' + Number(source.post_count || 0).toLocaleString("fa-IR") + ' پیام مرتبط</span>' +
        '<span class="pill">آخرین انتشار: ' + esc(faDate(source.newest)) + '</span>' +
      '</div>' +
      '<button type="button" class="primary manual-open-source" data-manual-raw-index="' + index +
        '">متن خام</button>' +
    '</div></article>';
}
async function loadManualResults() {
  if (!$("postList")) return;
  const query = $("postQuery")?.value || "";
  try {
    const params = new URLSearchParams({q:query});
    const data = await api("/api/manual-results?" + params.toString());
    state.manualSources = data.sources || [];
    state.manualQueryText = data.query_text || state.currentMeta.query_text || "";
    const isManual = state.currentMeta.mode === "keywords" || Boolean(data.query_text);
    if ($("manualSearchActions")) $("manualSearchActions").style.display = isManual && data.post_count ? "" : "none";
    if ($("manualSearchMeta")) {
      $("manualSearchMeta").innerHTML = isManual
        ? '<b>موضوع جست‌وجو:</b> ' + esc(state.manualQueryText || "جست‌وجوی دستی") +
          ' · <b>خبرگزاری‌ها:</b> ' + Number(data.source_count || 0).toLocaleString("fa-IR") +
          ' · <b>پیام‌های مرتبط:</b> ' + Number(data.post_count || 0).toLocaleString("fa-IR")
        : "برای نمایش این بخش، نوع جست‌وجو را روی «جست‌وجوی رویداد و خبرهای تکمیلی» بگذار و جست‌وجو را اجرا کن.";
    }
    $("postList").innerHTML = state.manualSources.length
      ? '<div class="manual-source-feed">' + state.manualSources.map(renderManualSource).join("") + '</div>'
      : '<div class="empty">' + (isManual
          ? "برای این جست‌وجوی دستی پیامی پیدا نشده است."
          : "نتایج جست‌وجوی دستی پس از اجرای جست‌وجو در اینجا به‌صورت کارت خبرگزاری‌ها نمایش داده می‌شود.") + '</div>';
    if ($("manualReportBtn")) $("manualReportBtn").disabled = !data.post_count || state.busy;
    if ($("manualSaveBtn")) $("manualSaveBtn").disabled = !data.post_count || state.busy;
  } catch (error) {
    $("postList").innerHTML = '<div class="empty">' + esc(error.message) + '</div>';
  }
}
async function loadCurrentSearchOutput() {
  if (state.currentMeta.mode === "keywords") return loadManualResults();
  return loadPosts();
}

async function loadPosts() {
  if (!$("postList")) return;
  try {
    const q = new URLSearchParams({ q:$("postQuery")?.value || "", limit:"12000" });
    const data = await api("/api/posts?" + q.toString());
    $("postList").innerHTML = data.items.length
      ? data.items.map(renderPost).join("")
      : '<div class="empty">در جست‌وجوی جاری پیامی ثبت نشده است.</div>';
  } catch (error) {
    $("postList").innerHTML = '<div class="empty">' + esc(error.message) + '</div>';
  }
}
function persistChannelSelection() {
  try {
    localStorage.setItem("otagh-rasad-selected-channels", JSON.stringify(Array.from(state.selectedChannelIds)));
    localStorage.setItem("otagh-rasad-known-channels", JSON.stringify(state.channels.map(channel => Number(channel.id))));
  } catch {}
}
function syncChannelSelection() {
  const validIds = state.channels.map(channel => Number(channel.id));
  let saved = null, known = null;
  try {
    saved = JSON.parse(localStorage.getItem("otagh-rasad-selected-channels") || "null");
    known = JSON.parse(localStorage.getItem("otagh-rasad-known-channels") || "null");
  } catch {}
  if (!Array.isArray(saved)) {
    state.selectedChannelIds = new Set(validIds);
  } else {
    const selected = new Set(saved.map(Number).filter(id => validIds.includes(id)));
    const knownIds = new Set(Array.isArray(known) ? known.map(Number) : []);
    validIds.forEach(id => { if (!knownIds.has(id)) selected.add(id); });
    state.selectedChannelIds = selected;
  }
  persistChannelSelection();
}
function renderSearchChannelPicker() {
  const target = $("searchChannelPicker");
  if (!target) return;
  const needle = String(state.channelFilter || "").trim().toLocaleLowerCase();
  const filtered = state.channels.filter(channel => {
    const haystack = [channel.title, channel.username, channel.category].join(" ").toLocaleLowerCase();
    return !needle || haystack.includes(needle);
  });
  const grouped = new Map();
  filtered.forEach(channel => {
    const category = channel.category || "سایر منابع";
    if (!grouped.has(category)) grouped.set(category, []);
    grouped.get(category).push(channel);
  });
  const selectedCount = state.selectedChannelIds.size;
  if ($("selectedChannelCount")) {
    $("selectedChannelCount").textContent =
      selectedCount.toLocaleString("fa-IR") + " از " + state.channels.length.toLocaleString("fa-IR") + " کانال انتخاب شده";
  }
  target.innerHTML = grouped.size ? Array.from(grouped.entries()).map(([category, channels], index) =>
    '<details class="channel-picker-group"' + (index === 0 ? " open" : "") + '>' +
      '<summary><span>' + esc(category) + '</span><small>' +
        channels.filter(channel => state.selectedChannelIds.has(Number(channel.id))).length.toLocaleString("fa-IR") +
        ' از ' + channels.length.toLocaleString("fa-IR") + '</small></summary>' +
      '<div class="channel-picker-grid">' + channels.map(channel =>
        '<label class="channel-choice-row"><input type="checkbox" data-search-channel="' + Number(channel.id) + '"' +
          (state.selectedChannelIds.has(Number(channel.id)) ? " checked" : "") + '>' +
          '<span class="channel-choice-name">' + esc(channel.title || channel.username) + '</span>' +
          '<small dir="ltr">' + esc(channel.username || "") + '</small></label>'
      ).join("") + '</div></details>'
  ).join("") : '<div class="empty">کانالی با این مشخصات پیدا نشد.</div>';
}
function setAllSearchChannels(checked) {
  state.selectedChannelIds = checked
    ? new Set(state.channels.map(channel => Number(channel.id)))
    : new Set();
  persistChannelSelection();
  renderSearchChannelPicker();
}
function renderChannelManager() {
  const target = $("sourceList");
  if (!target) return;
  const grouped = new Map();
  state.channels.forEach(channel => {
    const category = channel.category || "سایر منابع";
    if (!grouped.has(category)) grouped.set(category, []);
    grouped.get(category).push(channel);
  });
  target.innerHTML = grouped.size ? Array.from(grouped.entries()).map(([category, channels]) =>
    '<section class="channel-manager-group"><h3>' + esc(category) + ' <span>' +
      channels.length.toLocaleString("fa-IR") + '</span></h3>' +
      channels.map(channel =>
        '<div class="channel-manager-row"><div class="grow"><b>' + esc(channel.title || channel.username) +
        '</b><a href="' + esc(channel.full_link || "#") + '" target="_blank" rel="noopener" dir="ltr">' +
        esc(channel.full_link || channel.username) + '</a><small>' + esc(channel.status) + '</small></div>' +
        '<span class="pill ' + (channel.accessible ? "ok" : "warn") + '">' +
        (channel.accessible ? "دسترسی تأییدشده" : "نیازمند بررسی") + '</span>' +
        '<button class="danger" data-delete-channel="' + Number(channel.id) + '">حذف</button></div>'
      ).join("") +
    '</section>'
  ).join("") : '<div class="empty">هنوز کانالی ثبت نشده است.</div>';
}
async function loadSources() {
  try {
    const data = await api("/api/channels");
    state.channels = data.items || [];
    const cap = Number(data.max_channels || 150);
    const count = Number(data.count ?? state.channels.length);
    if ($("channelCapacity")) $("channelCapacity").textContent = count.toLocaleString("fa-IR") + " / " + cap.toLocaleString("fa-IR") + " کانال";
    if ($("add")) $("add").disabled = count >= cap;
    syncChannelSelection();
    renderChannelManager();
    renderSearchChannelPicker();
  } catch (error) {
    $("sourceList").innerHTML = '<div class="empty">' + esc(error.message) + '</div>';
    if ($("searchChannelPicker")) $("searchChannelPicker").innerHTML = '<div class="empty">' + esc(error.message) + '</div>';
  }
}
async function addChannel() {
  const body = { input:$("channel").value.trim(), name:$("channelName").value.trim() };
  if (!body.input) {
    $("sourceMsg").textContent = "لینک یا شناسه کانال را وارد کن.";
    $("channel").focus();
    return;
  }
  $("saveChannel").disabled = true;
  $("sourceMsg").textContent = "در حال بررسی دسترسی تلگرام و ثبت کانال…";
  try {
    const result = await api("/api/channels", { method:"POST", body:JSON.stringify(body) });
    $("sourceMsg").textContent = result.message;
    $("sourceModal").classList.remove("show");
    $("channel").value = ""; $("channelName").value = "";
    toast(result.message, "success");
    await loadSources(); await refreshStatus();
  } catch (error) {
    $("sourceMsg").textContent = error.message;
    toast(error.message, "error");
  } finally {
    $("saveChannel").disabled = false;
  }
}
async function deleteChannel(id) {
  if (!window.confirm("این کانال از فهرست منابع حذف شود؟")) return;
  try {
    await api("/api/channels/" + Number(id), { method:"DELETE" });
    await loadSources(); await refreshStatus();
    toast("کانال حذف شد.", "success");
  } catch (error) { toast(error.message, "error"); }
}
async function telegramSendCode() {
  try {
    const data = await api("/api/tg/send-code", { method:"POST", body:JSON.stringify({
      api_id:Number($("apiId").value), api_hash:$("apiHash").value.trim(), phone:$("phone").value.trim()
    })});
    $("codeArea").style.display = "block";
    $("tgmsg").textContent = data.message;
    toast(data.message, "success");
  } catch (error) { $("tgmsg").textContent = error.message; toast(error.message, "error"); }
}
async function telegramVerify() {
  try {
    const data = await api("/api/tg/verify-code", { method:"POST", body:JSON.stringify({
      code:$("code").value.trim(), password:$("password").value
    })});
    $("tgmsg").textContent = data.message;
    toast(data.message, "success");
    await refreshStatus();
  } catch (error) { $("tgmsg").textContent = error.message; toast(error.message, "error"); }
}
async function telegramCheck() {
  try {
    const data = await api("/api/tg/check");
    $("tgmsg").textContent = data.message;
    await refreshStatus();
  } catch (error) { $("tgmsg").textContent = error.message; }
}
async function telegramLogout() {
  if (!window.confirm("نشست محلی تلگرام حذف شود؟")) return;
  try {
    const data = await api("/api/tg/logout", { method:"POST" });
    $("tgmsg").textContent = data.message;
    await refreshStatus();
  } catch (error) { toast(error.message, "error"); }
}
function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename || "download";
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
function filenameFromHeader(header, fallback) {
  if (!header) return fallback;
  const match = header.match(/filename\*=UTF-8''([^;]+)/i) || header.match(/filename="?([^";]+)"?/i);
  if (!match) return fallback;
  try { return decodeURIComponent(match[1]); } catch { return match[1]; }
}
function saveBank() {
  try {
    toast("در حال آماده‌سازی بانک و بسته‌بندی رسانه‌ها…");
    const form = document.createElement("form");
    form.method = "POST";
    form.action = "/api/bank/export";
    form.style.display = "none";
    document.body.appendChild(form);
    form.submit();
    setTimeout(() => form.remove(), 1500);
    toast("درخواست دانلود بانک ارسال شد؛ فایل ZIP در پوشه دانلودها ذخیره می‌شود.", "success");
  } catch (error) { toast(error.message, "error"); }
}
async function loadBankFile(file) {
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  $("bankInfo").textContent = "در حال بارگذاری و بررسی فایل بانک…";
  $("loadBankBtn").disabled = true;
  try {
    const response = await fetch("/api/bank/import", { method:"POST", body:form });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || "بارگذاری بانک ناموفق بود.");
    $("bankInfo").innerHTML = '<b>' + esc(data.message) + '</b><br>تعداد پیام: ' +
      Number(data.post_count || 0).toLocaleString("fa-IR") + ' · سوژه‌های مشترک: ' +
      Number(data.topic_count || 0).toLocaleString("fa-IR");
    state.currentMeta = data.search_meta || {};
    if (state.currentMeta.start_date) $("startDate").value = state.currentMeta.start_date;
    if (state.currentMeta.end_date) $("endDate").value = state.currentMeta.end_date;
    if (state.currentMeta.min_channels) {
      $("minChannels").value = String(state.currentMeta.min_channels);
      $("topicThreshold").value = String(state.currentMeta.min_channels);
    }
    await refreshStatus();
    await loadTopics();
    if (state.currentMeta.mode === "keywords") await loadManualResults();
    else await loadPosts();
    setPage(state.currentMeta.mode === "keywords" ? "posts" : "topics");
    toast("بانک قبلی بارگذاری شد.", "success");
  } catch (error) {
    $("bankInfo").textContent = error.message;
    toast(error.message, "error");
  } finally {
    $("loadBankBtn").disabled = false;
    $("bankFile").value = "";
  }
}
async function reportManualSearch() {
  const button = $("manualReportBtn");
  if (button) button.disabled = true;
  try {
    const response = await fetch("/api/manual/report", {method:"POST"});
    if (!response.ok) {
      const problem = await response.json().catch(() => ({}));
      throw new Error(problem.detail || "ساخت رصدنامه جست‌وجوی دستی ناموفق بود.");
    }
    const blob = await response.blob();
    const filename = filenameFromHeader(response.headers.get("Content-Disposition"), "rasadnameh-manual-search.docx");
    downloadBlob(blob, filename);
    toast("رصدنامه Word شامل نتایج تمام خبرگزاری‌ها آماده شد.", "success");
  } catch (error) {
    toast(error.message, "error");
  } finally {
    if (button) button.disabled = false;
  }
}

async function reportTopic(topicId, minChannels) {
  const button = document.querySelector('[data-report-id="' + topicId + '"]');
  if (button) button.disabled = true;
  try {
    const response = await fetch("/api/report", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({ topic_id:String(topicId), min_channels:Number(minChannels || 2) })
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || "ساخت رصدنامه ناموفق بود.");
    }
    const blob = await response.blob();
    downloadBlob(blob, "rasadnameh-topic-" + String(topicId).slice(0, 8) + ".docx");
    toast("فایل Word سازگار با سامانه رصدنامه آماده شد.", "success");
  } catch (error) { toast(error.message, "error"); }
  finally { if (button) button.disabled = false; }
}
function openLightbox(url, type, title, sourceUrl) {
  const box = $("lightboxContent");
  $("lightboxTitle").textContent = title || "رسانه سوژه";
  box.innerHTML = type === "video"
    ? '<video class="lightbox-media" src="' + esc(url) + '" controls autoplay playsinline></video>'
    : '<img class="lightbox-media" src="' + esc(url) + '" alt="رسانه سوژه">';
  $("downloadMedia").href = url;
  $("downloadMedia").download = url.split("/").pop() || "rasad-media";
  $("openSourceMedia").href = sourceUrl || url;
  $("lightbox").classList.add("show");
}
function closeLightbox() {
  const video = $("lightboxContent").querySelector("video");
  if (video) video.pause();
  $("lightbox").classList.remove("show");
  $("lightboxContent").innerHTML = "";
}
async function copyTopic(index) {
  try {
    const data = await api("/api/topics?min_channels=" + encodeURIComponent($("topicThreshold")?.value || $("minChannels").value));
    const topic = data.items.find(x => String(x.id) === String(index));
    if (!topic) throw new Error("سوژه پیدا نشد.");
    await navigator.clipboard.writeText(topic.title);
    toast("عنوان سوژه کپی شد.", "success");
  } catch (error) { toast(error.message, "error"); }
}
async function clearSearch() {
  if (!window.confirm("نتایج جست‌وجوی جاری و رسانه‌های ذخیره‌نشده پاک شوند؟")) return;
  try {
    await api("/api/search/clear", { method:"POST" });
    $("searchInfo").textContent = "نتایج جاری پاک شد. بانک‌های ذخیره‌شده قبلی باقی می‌مانند.";
    $("featuredTopics").innerHTML = '<div class="empty">نتیجه جاری پاک شده است.</div>';
    $("topicList").innerHTML = '<div class="empty">نتیجه جاری پاک شده است.</div>';
    $("postList").innerHTML = '<div class="empty">نتیجه جاری پاک شده است.</div>';
    await refreshStatus();
    toast("نتایج جاری پاک شد.", "success");
  } catch (error) { toast(error.message, "error"); }
}
const APP_THEMES = ["ocean","midnight","warm","sky","sage"];
const APP_FONTS = {
  "Doran":"'Doran',Tahoma,sans-serif",
  "Tahoma":"Tahoma,'Doran',sans-serif",
  "Arial":"Arial,'Doran',sans-serif",
  "Segoe UI":"'Segoe UI','Doran',sans-serif"
};
function applyAppearance() {
  let theme="ocean", font="Doran";
  try {
    theme=localStorage.getItem("otagh-rasad-theme") || "ocean";
    font=localStorage.getItem("otagh-rasad-font") || "Doran";
  } catch {}
  if (!APP_THEMES.includes(theme)) theme="ocean";
  if (!APP_FONTS[font]) font="Doran";
  document.body.dataset.theme=theme;
  document.documentElement.style.setProperty("--app-font",APP_FONTS[font]);
  if ($("fontSelect")) $("fontSelect").value=font;
  document.querySelectorAll(".theme-option").forEach(button =>
    button.classList.toggle("selected",button.dataset.theme===theme));
}
function saveTheme(theme) {
  if (!APP_THEMES.includes(theme)) return;
  try { localStorage.setItem("otagh-rasad-theme",theme); } catch {}
  applyAppearance();
  toast("رنگ‌بندی برنامه تغییر کرد.", "success");
}
function saveFont(font) {
  if (!APP_FONTS[font]) return;
  try { localStorage.setItem("otagh-rasad-font",font); } catch {}
  applyAppearance();
  toast("فونت برنامه تغییر کرد.", "success");
}

function bindEvents() {
  const enterButton = $("enterApplication");
  if (enterButton) {
    const enter = () => {
      $("welcomeScreen").style.display = "none";
      $("appShell").style.visibility = "visible";
      $("appShell").setAttribute("aria-hidden", "false");
      setPage("dashboard");
    };
    enterButton.addEventListener("click", enter);
    enterButton.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); enter(); }
    });
  }
  document.querySelectorAll(".nav [data-page]").forEach(button => button.addEventListener("click", () => setPage(button.dataset.page)));
  document.querySelectorAll("[data-go]").forEach(button => button.addEventListener("click", () => setPage(button.dataset.go)));
  $("themeOptions").addEventListener("click", event => {
    const option=event.target.closest("[data-theme]");
    if (option) saveTheme(option.dataset.theme);
  });
  $("fontSelect").addEventListener("change", event => saveFont(event.target.value));
  $("resetAppearance").addEventListener("click", () => {
    try { localStorage.removeItem("otagh-rasad-theme"); localStorage.removeItem("otagh-rasad-font"); } catch {}
    applyAppearance();
    toast("تنظیمات ظاهری به حالت اولیه برگشت.", "success");
  });
  $("searchMode").addEventListener("change", () => {
    const manual = $("searchMode").value === "keywords";
    $("keywordSearchFields").style.display = manual ? "grid" : "none";
    $("minChannels").closest("label").style.display = manual ? "none" : "grid";
    $("searchBtn").textContent = manual ? "⌕ جست‌وجوی رویداد و خبرهای تکمیلی" : "⌕ جست‌وجو و کشف سوژه‌ها";
    $("searchModeHelp").textContent = manual
      ? "شرح رویداد را به زبان طبیعی وارد کن؛ برنامه علاوه بر گزارش مستقیم، واکنش‌ها، تحلیل‌ها، تکذیب‌ها و پیامدهای مرتبط را در همان پرونده پیدا می‌کند."
      : "در حالت خودکار، هر پیام جداگانه و بر اساس تیتر، کنش، بازیگر، مقصد، مکان و نشانه‌های مشخص رویداد بررسی می‌شود. واژه‌های عمومی مشترک کافی نیستند و هسته هر پرونده ثابت می‌ماند تا رویدادهای متفاوت ادغام نشوند.";
  });
  $("searchBtn").addEventListener("click", runSearch);
  $("selectAllChannels").addEventListener("click", () => setAllSearchChannels(true));
  $("clearAllChannels").addEventListener("click", () => setAllSearchChannels(false));
  $("searchChannelFilter").addEventListener("input", event => {
    state.channelFilter = event.target.value || "";
    renderSearchChannelPicker();
  });
  $("searchChannelPicker").addEventListener("change", event => {
    const checkbox = event.target.closest("[data-search-channel]");
    if (!checkbox) return;
    const channelId = Number(checkbox.dataset.searchChannel);
    if (checkbox.checked) state.selectedChannelIds.add(channelId);
    else state.selectedChannelIds.delete(channelId);
    persistChannelSelection();
    renderSearchChannelPicker();
  });
  $("stopSearch").addEventListener("click", stopSearch);
  $("saveBankBtn").addEventListener("click", saveBank);
  $("saveBankPageBtn").addEventListener("click", saveBank);
  $("manualReportBtn").addEventListener("click", reportManualSearch);
  $("manualSaveBtn").addEventListener("click", saveBank);
  $("clearBtn").addEventListener("click", clearSearch);
  $("topicThreshold").addEventListener("change", loadTopics);
  $("topicQuery").addEventListener("input", () => {
    clearTimeout(state.topicTimer);
    state.topicTimer = setTimeout(loadTopics, 350);
  });
  $("postQuery").addEventListener("input", () => {
    clearTimeout(state.postTimer);
    state.postTimer = setTimeout(loadCurrentSearchOutput, 350);
  });
  $("exportCsv").addEventListener("click", () => { window.location.href = "/api/export.csv"; });

  $("add").addEventListener("click", () => $("sourceModal").classList.add("show"));
  $("cancel").addEventListener("click", () => $("sourceModal").classList.remove("show"));
  $("cancel2").addEventListener("click", () => $("sourceModal").classList.remove("show"));
  $("saveChannel").addEventListener("click", addChannel);
  $("sourceList").addEventListener("click", event => {
    const button = event.target.closest("[data-delete-channel]");
    if (button) deleteChannel(button.dataset.deleteChannel);
  });

  $("sendCode").addEventListener("click", telegramSendCode);
  $("verify").addEventListener("click", telegramVerify);
  $("check").addEventListener("click", telegramCheck);
  $("logout").addEventListener("click", telegramLogout);

  $("loadBankBtn").addEventListener("click", () => $("bankFile").click());
  $("bankFile").addEventListener("change", event => loadBankFile(event.target.files[0]));

  document.body.addEventListener("click", event => {
    const topicRawButton = event.target.closest("[data-topic-raw]");
    if (topicRawButton) {
      openTopicRaw(topicRawButton.dataset.topicRaw);
      return;
    }
    const manualRawButton = event.target.closest("[data-manual-raw-index]");
    if (manualRawButton) {
      openManualCoverage(manualRawButton.dataset.manualRawIndex);
      return;
    }
    const mediaButton = event.target.closest("[data-media-url]");
    if (mediaButton) {
      openLightbox(mediaButton.dataset.mediaUrl, mediaButton.dataset.mediaType,
        mediaButton.dataset.mediaTitle, mediaButton.dataset.sourceUrl);
      return;
    }
    const reportButton = event.target.closest("[data-report-id]");
    if (reportButton) {
      reportTopic(reportButton.dataset.reportId, reportButton.dataset.reportMin);
      return;
    }
    const copyButton = event.target.closest("[data-copy-topic]");
    if (copyButton) {
      copyTopic(copyButton.dataset.copyTopic);
      return;
    }
    const sourceButton = event.target.closest("[data-source-topic]");
    if (sourceButton) {
      openCoverage(sourceButton.dataset.sourceTopic, sourceButton.dataset.sourceIndex);
    }
  });

  $("closeCoverage").addEventListener("click", closeCoverage);
  $("coverageModal").addEventListener("click", event => { if (event.target === $("coverageModal")) closeCoverage(); });
  $("closeLightbox").addEventListener("click", closeLightbox);
  $("lightbox").addEventListener("click", event => { if (event.target === $("lightbox")) closeLightbox(); });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") { closeLightbox(); closeCoverage(); }
  });
}
async function initialize() {
  applyAppearance();
  initDateRange();
  bindEvents();
  await refreshStatus();
  await Promise.all([loadSources(), loadTopics(), loadPosts()]);
  setInterval(refreshStatus, 15000);
}
document.addEventListener("DOMContentLoaded", initialize);
