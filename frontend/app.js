// Kaçırdığım Ders — tek sayfa arayüz (framework'süz, hash yönlendirme)
"use strict";

// API: varsayılan aynı origin ("/api/..."). Yerel geliştirmede ?api=https://... ile değiştirilebilir (localStorage'da kalır).
const qsBoot = new URLSearchParams(location.search);
if (qsBoot.has("api")) localStorage.setItem("api", qsBoot.get("api"));
if (qsBoot.has("mock")) localStorage.setItem("mock", qsBoot.get("mock"));
const API = localStorage.getItem("api") || "";
// MOCK: canlı API hazır → kapalı. ?mock=1 ile açılır. Canlı API'ye ulaşılamazsa okuma uçları sahte veriye düşer.
let MOCK = localStorage.getItem("mock") === "1";

const $ = (s, el = document) => el.querySelector(s);
const app = $("#app");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const mmss = (sn) => { sn = Math.max(0, Math.floor(sn || 0)); return String(Math.floor(sn / 60)).padStart(2, "0") + ":" + String(sn % 60).padStart(2, "0"); };
const pct = (x) => Math.round((x || 0) * 100);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 3200);
}

// ---------- Veri katmanı ----------
function mockPath(path) {
  const p = path.split("?")[0];
  if (p === "/api/dersler") return "mock/dersler.json";
  let m = p.match(/^\/api\/dersler\/([^/]+)$/); if (m) return `mock/ders-${m[1]}.json`;
  if (p === "/api/dersler/isletim-sistemleri/haftalar/3") return "mock/hafta.json";
  return null;
}
async function getJSON(path) {
  if (!MOCK) {
    try {
      const r = await fetch(API + path);
      if (!r.ok) throw new Error(`${r.status} ${r.status >= 500 ? "Sunucu şu an yanıt veremedi." : (await r.text()).slice(0, 200)}`);
      try { return await r.json(); } catch { throw new Error("Sunucudan beklenmeyen yanıt geldi."); }
    } catch (e) {
      const mp = mockPath(path);
      if (!mp || r404(e)) throw e;
      console.warn("Canlı API yanıt vermedi, sahte veri kullanılıyor:", e);
      toast("⚠️ Sunucuya ulaşılamadı — örnek veri gösteriliyor");
      if (!$(".mock-badge")) document.body.insertAdjacentHTML("beforeend", `<div class="mock-badge">ÖRNEK VERİ</div>`);
    }
  }
  const mp = mockPath(path); if (!mp) throw new Error(MOCK && path.startsWith("/api/ara") ? "" : "Bu içerik şu an yüklenemedi.");
  const r = await fetch(mp); return r.json();
}
const r404 = (e) => /^404/.test(e.message);

let _dersler = null;
async function dersler(force) {
  if (!_dersler || force) _dersler = await getJSON("/api/dersler");
  return _dersler;
}
const dersAd = (id) => (_dersler || []).find((d) => d.id === id)?.ad || id;

// ---------- Yönlendirme ----------
function parseHash() {
  const h = location.hash.replace(/^#/, "") || "/";
  const [path, q] = h.split("?");
  return { parts: path.split("/").filter(Boolean).map(decodeURIComponent), q: new URLSearchParams(q || "") };
}
async function route() {
  stopRecording();
  const { parts, q } = parseHash();
  document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("active",
    (a.dataset.nav === "ana" && parts.length === 0) || (a.dataset.nav === "yukle" && parts[0] === "yukle")));
  app.innerHTML = `<div class="spinner"></div>`;
  window.scrollTo(0, 0);
  try {
    if (parts.length === 0) await viewHome();
    else if (parts[0] === "ders" && parts.length === 2) await viewDers(parts[1]);
    else if (parts[0] === "ders" && parts[2] === "hafta") await viewHafta(parts[1], +parts[3], q);
    else if (parts[0] === "yukle") await viewYukle(q);
    else if (parts[0] === "ara") await viewAra(q.get("q") || "", q.get("ders") || "");
    else app.innerHTML = `<div class="empty">Sayfa bulunamadı. <a href="#/">Ana sayfa</a></div>`;
  } catch (e) {
    console.error(e);
    app.innerHTML = `<div class="empty"><h2>😕 Bir şeyler ters gitti</h2><p>${esc(e.message)}</p><a class="btn" href="#/">Ana sayfa</a></div>`;
  }
}
window.addEventListener("hashchange", route);

function searchBox({ placeholder, dersId = "", value = "", small = false }) {
  return `<form class="search ${small ? "sm" : ""}" data-search data-ders="${esc(dersId)}">
    <input name="q" value="${esc(value)}" placeholder="${esc(placeholder)}" autocomplete="off" ${small ? "" : "autofocus"}>
    <button class="btn btn-primary ${small ? "" : "btn-lg"}" type="submit">🔎 Ara</button></form>`;
}
document.addEventListener("submit", (e) => {
  const f = e.target.closest("[data-search]"); if (!f) return;
  e.preventDefault();
  const q = f.q.value.trim(); if (!q) return;
  location.hash = `#/ara?q=${encodeURIComponent(q)}${f.dataset.ders ? "&ders=" + encodeURIComponent(f.dataset.ders) : ""}`;
});

// ---------- Ana sayfa ----------
async function viewHome() {
  const ds = await dersler(true);
  const ornek = ["kilitlenme nasıl önlenir", "Big-O tanımı nedir", "normalizasyon neden yapılır"];
  app.innerHTML = `<section class="hero fade-in">
      <h1>Derse giremedin mi?<br><em>Kaçırdığın hiçbir şey yok.</em></h1>
      <p>Arkadaşlarının ses kayıtlarından üretilmiş ders notları, sınav vurguları ve tam metin.</p>
      ${searchBox({ placeholder: "Ne kaçırdın? Örn: kilitlenme nasıl önlenir" })}
      <div class="chips">${ornek.map((o) => `<a class="chip" href="#/ara?q=${encodeURIComponent(o)}">${esc(o)}</a>`).join("")}</div>
    </section>
    <h2 class="section-title">📚 Dersler <small>${ds.length} ders</small></h2>
    <div class="grid fade-in">${ds.map((d) => `
      <a class="card ders-card" href="#/ders/${encodeURIComponent(d.id)}" style="--c:${esc(d.renk || "#f97316")}">
        <h3>${esc(d.ad)}</h3>
        <div class="muted">${esc(d.hoca || "")}</div>
        <div class="row" style="margin-top:16px"><span class="pill">${d.hafta_sayisi ?? 0} hafta notu</span></div>
      </a>`).join("")}</div>`;
}

// ---------- Ders sayfası ----------
async function viewDers(id) {
  await dersler();
  const d = await getJSON(`/api/dersler/${encodeURIComponent(id)}`);
  const hs = [...(d.haftalar || [])].sort((a, b) => a.hafta - b.hafta);
  app.innerHTML = `<div class="fade-in">
    <div class="crumb"><a href="#/">Dersler</a> / ${esc(d.ad)}</div>
    <div class="row between" style="align-items:flex-end">
      <div><h1 class="page-h">${esc(d.ad)}</h1><div class="muted">${esc(d.hoca || "")}</div></div>
      <a class="btn btn-primary" href="#/yukle?ders=${encodeURIComponent(d.id)}">🎙️ Bu derse kayıt ekle</a>
    </div>
    <div style="margin-top:24px">${searchBox({ placeholder: `Bu derste ara: ${d.ad}`, dersId: d.id, small: true })}</div>
    <h2 class="section-title">🗓️ Haftalar <small>${hs.length} hafta</small></h2>
    <div class="hafta-list">${hs.length ? hs.map((h) => `
      <a class="card hafta-item" href="#/ders/${encodeURIComponent(d.id)}/hafta/${h.hafta}">
        <div class="hafta-no"><div><b>${h.hafta}</b><span>Hafta</span></div></div>
        <div><h3>${esc(h.baslik || `${h.hafta}. hafta`)}</h3><p>${esc(h.ozet || "Analiz hazırlanıyor…")}</p></div>
        <span class="pill gray">🎧 ${h.kayit_sayisi || 0} kayıttan birleştirildi</span>
      </a>`).join("") : `<div class="card empty">Henüz kayıt yok. İlk kaydı sen ekle!</div>`}</div></div>`;
}

// ---------- Hafta sayfası ----------
async function viewHafta(dersId, no, q) {
  await dersler();
  const h = await getJSON(`/api/dersler/${encodeURIComponent(dersId)}/haftalar/${no}`);
  const metin = h.birlesik_metin || [];
  const kaynakAd = {}; (h.kayitlar || []).forEach((k, i) => (kaynakAd[k.id] = { ad: k.kaynak, sira: i + 1 }));
  const hotSet = new Set((h.vurgular || []).map((v) => v.segment_no));
  const tamAcik = {}; (h.tamamlamalar || []).forEach((t) => (tamAcik[t.segment_no] = t.aciklama));
  const segZaman = (no) => { const s = metin.find((m) => m.no === no); return s ? mmss(s.bas) : ""; };
  const vurgular = [...(h.vurgular || [])].sort((a, b) => b.skor - a.skor);
  const bolumBas = {}; (h.bolumler || []).forEach((b) => (bolumBas[b.bas_no] = b));
  const tamSayi = metin.filter((m) => m.tamamlandi).length;

  app.innerHTML = `<div class="fade-in">
    <div class="crumb"><a href="#/">Dersler</a> / <a href="#/ders/${encodeURIComponent(dersId)}">${esc(dersAd(dersId))}</a> / ${no}. hafta</div>
    <h1 class="page-h">${no}. Hafta · ${esc(h.baslik || "")}</h1>
    <div class="row" style="margin-top:8px">
      <span class="pill gray">🎧 ${(h.kayitlar || []).length} kayıttan birleştirildi: ${(h.kayitlar || []).map((k) => esc(k.kaynak)).join(", ")}</span>
      ${tamSayi ? `<span class="pill blue">🧩 ${tamSayi} parça başka kayıttan tamamlandı</span>` : ""}
      <span class="pill green">🔒 Ses saklanmadı</span>
    </div>
    <div class="tabs"><button class="tab on" data-tab="not">📝 Ders notu</button><button class="tab" data-tab="metin">📜 Tam metin</button></div>

    <div data-pane="not">
      <div class="card ozet-card" style="margin-top:14px"><div class="ai-tag">✨ Gemini özeti</div><div class="ozet">${esc(h.ozet || "")}</div></div>

      ${vurgular.length ? `<h2 class="section-title">🔥 Sınavda çıkabilir <small>tıkla → hocanın söylediği yer</small></h2>
      <div class="vurgu-grid">${vurgular.map((v) => `
        <div class="card vurgu" data-goto="${v.segment_no}">
          <div class="row between"><span class="pill">🔥 Sınav adayı</span><span class="zaman">⏱ ${esc(v.zaman || segZaman(v.segment_no))}</span></div>
          <div class="q">“${esc(v.metin)}”</div>
          <p class="neden">${esc(v.neden || "")}</p>
          <div class="row"><div class="bar"><i style="width:${pct(v.skor)}%"></i></div><span class="skor">%${pct(v.skor)}</span></div>
          <div class="sinyaller">
            <span class="sig" title="Hocanın 'sınavda çıkar', 'önemli' gibi ifadeleri">💬 ipucu <b>${pct(v.sinyaller?.ipucu)}</b></span>
            <span class="sig" title="Konunun ders boyunca tekrarlanma sıklığı (TF-IDF)">🔁 tekrar <b>${pct(v.sinyaller?.tekrar)}</b></span>
            <span class="sig" title="Gemini'nin önem değerlendirmesi">✨ YZ <b>${pct(v.sinyaller?.llm)}</b></span>
          </div>
        </div>`).join("")}</div>` : ""}

      ${(h.kavramlar || []).length ? `<h2 class="section-title">🧠 Kavramlar</h2>
      <div class="kavram-grid">${h.kavramlar.map((k) => `<div class="card kavram"><h4>${esc(k.terim)}</h4><p>${esc(k.tanim)}</p></div>`).join("")}</div>` : ""}

      ${(h.sorular || []).length ? `<h2 class="section-title">✍️ Kendini sına <small>cevabı görmek için tıkla</small></h2>
      <div style="display:grid;gap:12px">${h.sorular.map((s, i) => `
        <div class="card soru"><div class="s"><span>${i + 1}. ${esc(s.soru)}</span><span class="hint">${s.tur ? esc(s.tur) + " · " : ""}cevabı göster ▾</span></div>
        <div class="c">✓ ${esc(s.cevap)}</div></div>`).join("")}</div>` : ""}
    </div>

    <div data-pane="metin" hidden>
      <div class="card" style="margin-top:14px">
        <div class="legend"><span><i style="background:#fff;border:1px solid var(--line)"></i>Kayıt 1'den</span>
          <span><i style="background:var(--blue-soft);border:1px solid var(--blue)"></i>Başka kayıttan tamamlandı</span>
          <span>🔥 Sınav vurgusu</span></div>
        ${metin.map((m) => {
          const b = bolumBas[m.no];
          const k = kaynakAd[m.kaynak];
          return `${b ? `<div class="bolum-h">${esc(b.baslik)} <small class="faint">${esc(b.ozet || "")}</small></div>` : ""}
          <div class="seg ${m.tamamlandi ? "tam" : ""} ${hotSet.has(m.no) ? "hot" : ""}" id="seg-${m.no}">
            <span class="zaman">${mmss(m.bas)}</span>
            <div>${m.tamamlandi ? `<span class="tam-etiket" title="${esc(tamAcik[m.no] || "")}">🧩 ${k ? `Kayıt ${k.sira}'den tamamlandı · ${esc(k.ad)}` : "Başka kayıttan tamamlandı"}</span>` : ""}
            <p>${esc(m.metin)}</p></div>
          </div>`;
        }).join("") || `<div class="empty">Tam metin henüz yok.</div>`}
      </div>
    </div></div>`;

  const showTab = (t) => {
    app.querySelectorAll(".tab").forEach((b) => b.classList.toggle("on", b.dataset.tab === t));
    app.querySelectorAll("[data-pane]").forEach((p) => (p.hidden = p.dataset.pane !== t));
  };
  const gotoSeg = (n) => {
    showTab("metin");
    const el = $(`#seg-${n}`); if (!el) return;
    app.querySelectorAll(".seg.flash").forEach((x) => x.classList.remove("flash"));
    requestAnimationFrame(() => { el.scrollIntoView({ behavior: "smooth", block: "center" }); el.classList.add("flash"); });
  };
  app.querySelectorAll(".tab").forEach((b) => b.onclick = () => showTab(b.dataset.tab));
  app.querySelectorAll("[data-goto]").forEach((c) => c.onclick = () => gotoSeg(+c.dataset.goto));
  app.querySelectorAll(".soru").forEach((c) => c.onclick = () => c.classList.toggle("open"));
  if (q.get("seg")) setTimeout(() => gotoSeg(+q.get("seg")), 150);
}

// ---------- Arama ----------
async function viewAra(q, dersId) {
  await dersler();
  app.innerHTML = `<div class="fade-in">
    ${searchBox({ placeholder: "Ne kaçırdın?", value: q, dersId, small: true })}
    ${dersId ? `<div class="crumb" style="margin-top:10px">Yalnız <b>${esc(dersAd(dersId))}</b> dersinde aranıyor · <a href="#/ara?q=${encodeURIComponent(q)}" style="color:var(--acc)">tüm derslerde ara</a></div>` : ""}
    <div class="card" style="margin-top:22px;text-align:center;padding:40px"><div class="spinner" style="margin:0 auto 16px"></div>
    <b>Anlamına göre aranıyor…</b><div class="muted">Tüm derslerin notları taranıyor, Gemini konuyu özetliyor.</div></div></div>`;
  let r;
  try {
    r = MOCK ? await (await fetch("mock/ara.json")).json()
             : await getJSON(`/api/ara?q=${encodeURIComponent(q)}${dersId ? "&ders_id=" + encodeURIComponent(dersId) : ""}`);
  } catch (e) {
    app.innerHTML = `<div class="fade-in">${searchBox({ placeholder: "Ne kaçırdın?", value: q, dersId, small: true })}
      <div class="card" style="margin-top:22px;text-align:center;padding:36px"><h2 style="margin:0 0 6px">😕 Arama şu an tamamlanamadı</h2>
      <div class="muted">${esc(e.message)}</div><button class="btn btn-primary" style="margin-top:16px" onclick="route()">↻ Tekrar dene</button></div></div>`;
    return;
  }
  const ozetVar = r.ozet && !/üretilemedi/i.test(r.ozet);
  const t = r.tahmin_ders;
  const hs = r.haftalar || [];
  app.innerHTML = `<div class="fade-in">
    ${searchBox({ placeholder: "Ne kaçırdın?", value: q, dersId, small: true })}
    ${t && !dersId ? `<div class="card tahmin" style="margin-top:22px">
      <div class="gauge" style="--p:${pct(t.guven)}"><span>%${pct(t.guven)}</span></div>
      <div><div class="faint" style="font-weight:600">🎯 Ders tahmini</div>
      <h2>Bu soru büyük ihtimalle <b>${esc(t.ad)}</b> dersine ait</h2>
      <a href="#/ders/${encodeURIComponent(t.id)}" style="color:var(--acc-d);font-weight:600">Derse git →</a></div></div>` : ""}
    ${!t && !dersId && !hs.length ? `<div class="card" style="margin-top:22px;border:2px dashed var(--line)"><h2 style="margin:0 0 4px">🤷 Kayıtlı derslerde bulunamadı</h2>
      <div class="muted">Bu konu henüz hiçbir dersin notlarında geçmiyor. Derse giren bir arkadaşın kayıt eklerse burada görünür.</div>
      <a class="btn btn-primary" style="margin-top:14px" href="#/yukle">🎙️ Kayıt ekle</a></div>` : ""}
    ${ozetVar ? `<div class="card" style="margin-top:18px"><div class="ai-tag">✨ Gemini konu özeti</div><div class="ai-ozet">${esc(r.ozet)}</div></div>` : ""}
    <h2 class="section-title">📍 Konunun işlendiği haftalar <small>${hs.length} sonuç</small></h2>
    <div style="display:grid;gap:14px">${hs.map((s) => `
      <a class="card sonuc" href="#/ders/${encodeURIComponent(s.ders_id)}/hafta/${s.hafta}${s.segment_no ? "?seg=" + s.segment_no : ""}">
        <div><div class="row"><span class="pill">${esc(dersAd(s.ders_id))}</span><span class="pill gray">${s.hafta}. hafta</span></div>
        <h3 style="margin:10px 0 0">${esc(s.baslik || "")}</h3>
        <blockquote>“${esc(s.alinti)}”</blockquote></div>
        <div><div class="faint" style="font-size:.85rem;font-weight:600;text-align:right">benzerlik</div>
        <div class="row"><div class="bar"><i style="width:${pct(s.skor)}%"></i></div><span class="skor">%${pct(s.skor)}</span></div>
        <div style="text-align:right;margin-top:8px;color:var(--acc-d);font-weight:600">Metinde gör →</div></div>
      </a>`).join("") || `<div class="card empty">Sonuç bulunamadı.</div>`}</div></div>`;
}

// ---------- Kayıt yükle ----------
let rec = null; // {mr, stream, timer}
function stopRecording() {
  if (!rec) return;
  try { if (rec.mr.state !== "inactive") rec.mr.stop(); } catch {}
  rec.stream.getTracks().forEach((t) => t.stop());
  clearInterval(rec.timer); rec = null;
}

const ADIMLAR = [
  { id: "gonder", ikon: "📤", ad: "Sunucumuza gönderiliyor", alt: "Kayıt şifreli bağlantıyla kendi sunucumuza iletiliyor." },
  { id: "whisper", ikon: "🎧", ad: "Yazıya dökülüyor", alt: "Whisper, kendi sunucumuzda (Oracle). Ses üçüncü tarafa gitmez." },
  { id: "sil", ikon: "🗑️", ad: "Ses kaydı silindi", alt: "Metin çıkar çıkmaz ses dosyası kalıcı olarak silinir.", kvkk: true },
  { id: "gemini", ikon: "✨", ad: "Gemini analiz ediyor", alt: "Diğer kayıtlarla birleştiriliyor, eksikler tamamlanıyor, vurgular çıkarılıyor." },
  { id: "hazir", ikon: "✅", ad: "Hazır", alt: "Ders notu güncellendi." },
];

async function viewYukle(q) {
  const ds = await dersler();
  const secili = q.get("ders") || (ds.find((d) => d.id === "veritabani") || ds[0])?.id;
  let blob = null, dosyaAd = "", mode = "canli";

  app.innerHTML = `<div class="fade-in">
    <div class="crumb"><a href="#/">Dersler</a> / Kayıt yükle</div>
    <h1 class="page-h">🎙️ Dersi kaydet, arkadaşın kaçırmasın</h1>
    <p class="muted page-sub" style="font-size:1.1rem;margin-top:0">Aynı haftaya gelen kayıtlar birleştirilir; birinin kaçırdığını diğeri tamamlar.</p>
    <div class="upload-grid" style="margin-top:24px">
      <div class="card" id="form-card">
        <div class="two">
          <div class="field"><label>Ders</label><select id="f-ders">${ds.map((d) => `<option value="${esc(d.id)}" ${d.id === secili ? "selected" : ""}>${esc(d.ad)}</option>`).join("")}</select></div>
          <div class="field"><label>Hafta</label><select id="f-hafta">${Array.from({ length: 14 }, (_, i) => `<option value="${i + 1}">${i + 1}. hafta</option>`).join("")}</select></div>
        </div>
        <div class="field"><label>Kaynak adı</label><input id="f-kaynak" value="Öğrenci ${Math.floor(Math.random() * 3) + 1}" placeholder="Öğrenci 1"></div>
        <div class="seg-ctrl"><button class="on" data-mode="canli">🔴 Canlı kayıt</button><button data-mode="dosya">📁 Dosya seç</button></div>
        <div id="mode-canli" class="rec-box">
          <button class="rec-btn" id="rec-btn" title="Kaydı başlat/durdur">🎙️</button>
          <div class="rec-time" id="rec-time">00:00</div>
          <div class="muted" id="rec-hint">Kayda başlamak için dokun</div>
          <audio id="rec-audio" controls hidden></audio>
        </div>
        <div id="mode-dosya" hidden>
          <label class="drop" id="drop"><input type="file" id="f-dosya" accept="audio/*,video/webm,.m4a,.mp3,.wav,.ogg,.webm" hidden>
            <div style="font-size:2.2rem">📁</div><b>Ses dosyası seç ya da buraya sürükle</b><div class="faint">mp3, m4a, wav, webm, ogg</div></label>
          <div class="file-ok" id="file-ok"></div>
        </div>
        <button class="btn btn-primary btn-lg" id="gonder" style="width:100%;justify-content:center;margin-top:18px" disabled>Gönder ve analiz et →</button>
      </div>
      <div class="card">
        <div class="row between" style="margin-bottom:18px"><h3 style="margin:0">İşlem adımları</h3><span class="zaman" id="gecen"></span></div>
        <ol class="timeline" id="tl">${ADIMLAR.map((a) => `
          <li data-adim="${a.id}" class="${a.kvkk ? "kvkk" : ""}"><div class="dot">${a.ikon}</div>
          <div><h4>${a.ad}<span class="st"></span></h4><p>${a.alt}</p>
          ${a.kvkk ? `<div class="kvkk-banner">🔒 KVKK: ses kaydı sunucuda tutulmadı, yalnızca metin kaldı.</div>` : ""}</div></li>`).join("")}</ol>
        <div id="sonuc"></div>
      </div>
    </div></div>`;

  // Hafta varsayılanı: seçili dersin bir sonraki boş haftası (demo hızı için)
  const bosHafta = async () => {
    try {
      const d = await getJSON(`/api/dersler/${encodeURIComponent($("#f-ders").value)}`);
      const max = Math.max(0, ...(d.haftalar || []).map((h) => h.hafta));
      $("#f-hafta").value = String(Math.min(14, max + 1));
    } catch {}
  };
  $("#f-ders").onchange = bosHafta;
  bosHafta();
  const gonderBtn = $("#gonder");
  const setBlob = (b, ad) => { blob = b; dosyaAd = ad; gonderBtn.disabled = !b; };
  app.querySelectorAll("[data-mode]").forEach((b) => b.onclick = () => {
    mode = b.dataset.mode;
    app.querySelectorAll("[data-mode]").forEach((x) => x.classList.toggle("on", x === b));
    $("#mode-canli").hidden = mode !== "canli"; $("#mode-dosya").hidden = mode !== "dosya";
    stopRecording(); setBlob(null, "");
    $("#rec-audio").hidden = true; $("#file-ok").textContent = ""; $("#rec-time").textContent = "00:00";
    $("#rec-btn").classList.remove("on"); $("#rec-hint").textContent = "Kayda başlamak için dokun";
  });

  // Canlı kayıt
  $("#rec-btn").onclick = async () => {
    const btn = $("#rec-btn");
    if (rec) { rec.mr.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const type = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg", "audio/mp4"].find((t) => window.MediaRecorder?.isTypeSupported?.(t)) || "";
      const mr = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
      const parcalar = []; const bas = Date.now();
      mr.ondataavailable = (e) => e.data.size && parcalar.push(e.data);
      mr.onstop = () => {
        const b = new Blob(parcalar, { type: mr.mimeType || "audio/webm" });
        const ext = (mr.mimeType || "").includes("ogg") ? "ogg" : (mr.mimeType || "").includes("mp4") ? "m4a" : "webm";
        stream.getTracks().forEach((t) => t.stop()); clearInterval(rec?.timer); rec = null;
        btn.classList.remove("on"); btn.textContent = "🎙️";
        $("#rec-hint").textContent = "Kayıt hazır. Dinleyebilir ya da yeniden kaydedebilirsin.";
        const au = $("#rec-audio"); au.src = URL.createObjectURL(b); au.hidden = false;
        setBlob(b, `kayit.${ext}`);
      };
      mr.start(1000);
      rec = { mr, stream, timer: setInterval(() => ($("#rec-time").textContent = mmss((Date.now() - bas) / 1000)), 250) };
      btn.classList.add("on"); btn.textContent = "■"; $("#rec-hint").textContent = "Kaydediliyor… durdurmak için dokun";
      $("#rec-audio").hidden = true; setBlob(null, "");
    } catch (e) {
      toast("🎙️ Mikrofona erişilemedi: " + e.message);
    }
  };

  // Dosya
  const dosyaSec = (f) => { if (!f) return; setBlob(f, f.name); $("#file-ok").textContent = `✓ ${f.name} (${(f.size / 1048576).toFixed(1)} MB)`; };
  $("#f-dosya").onchange = (e) => dosyaSec(e.target.files[0]);
  const drop = $("#drop");
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); dosyaSec(e.dataTransfer.files[0]); };

  gonderBtn.onclick = () => gonder({
    dersId: $("#f-ders").value, hafta: +$("#f-hafta").value,
    kaynak: $("#f-kaynak").value.trim() || "Öğrenci", blob, dosyaAd,
  });
}

function adim(id, durum, not) {
  const li = $(`#tl [data-adim="${id}"]`); if (!li) return;
  li.className = (li.classList.contains("kvkk") ? "kvkk " : "") + durum;
  li.querySelector(".st").textContent = not ?? (durum === "done" ? "✓" : durum === "active" ? "sürüyor…" : durum === "err" ? "hata" : "");
}

function postKayit(url, fd, onUpload) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open("POST", url);
    x.upload.onprogress = (e) => e.lengthComputable && onUpload(e.loaded / e.total);
    x.upload.onload = () => onUpload(1);
    x.onload = () => {
      if (x.status >= 200 && x.status < 300) { try { resolve(JSON.parse(x.responseText)); } catch (e) { reject(e); } }
      else reject(new Error(x.status >= 500 ? `Sunucu şu an yanıt veremedi (${x.status}). Birkaç saniye sonra tekrar dene.` : `${x.status}: ${x.responseText.slice(0, 300)}`));
    };
    x.onerror = () => reject(new Error("Sunucuya ulaşılamadı"));
    x.send(fd);
  });
}

function adimMetni(a) {
  if (typeof a === "string") return esc(a);
  if (a && typeof a === "object") {
    const ad = a.ad || a.adim || a.metin || a.ad_tr || a.isim || JSON.stringify(a);
    const sure = a.sure_sn ?? a.sure ?? a.sn;
    return `${esc(ad)}${a.durum ? ` <span class="faint">· ${esc(a.durum)}</span>` : ""}${sure != null ? ` <span class="zaman">${(+sure).toFixed(1)} sn</span>` : ""}`;
  }
  return esc(a);
}

async function gonder({ dersId, hafta, kaynak, blob, dosyaAd }) {
  if (!blob) return;
  $("#gonder").disabled = true; $("#form-card").style.opacity = .6; $("#form-card").style.pointerEvents = "none";
  $("#sonuc").innerHTML = "";
  ADIMLAR.forEach((a) => adim(a.id, ""));
  if (innerWidth < 800) $("#tl").closest(".card").scrollIntoView({ behavior: "smooth", block: "start" });
  const t0 = Date.now(); let aktifBas = Date.now();
  const saat = setInterval(() => {
    $("#gecen").textContent = "⏱ " + mmss((Date.now() - t0) / 1000);
    const a = $("#tl li.active .st"); if (a) a.textContent = `sürüyor… ${Math.floor((Date.now() - aktifBas) / 1000)} sn`;
  }, 500);
  const aktif = (id) => { aktifBas = Date.now(); adim(id, "active"); };
  aktif("gonder");

  let sonuc;
  try {
    // Sunucu tek yanıt döner: beklerken tahmini sırayla ilerle. "Ses silindi" yalnız sunucu onaylayınca ✓ olur.
    let tahminTimer = null;
    const tahminiIlerle = () => {
      const plan = [[11000, () => { adim("whisper", "done"); adim("sil", "active", "doğrulanıyor…"); }],
                    [14000, () => aktif("gemini")]];
      const bas = Date.now();
      tahminTimer = setInterval(() => {
        while (plan.length && Date.now() - bas >= plan[0][0]) plan.shift()[1]();
        if (!plan.length) clearInterval(tahminTimer);
      }, 300);
    };
    if (MOCK) {
      for (let p = 0; p <= 1; p += .25) { adim("gonder", "active", `%${pct(p)}`); await sleep(300); }
      adim("gonder", "done"); aktif("whisper"); await sleep(2500);
      adim("whisper", "done"); adim("sil", "active", "doğrulanıyor…"); await sleep(800); aktif("gemini"); await sleep(2500);
      sonuc = { ses_silindi: true, adimlar: ["Ses alındı (612 KB, yalnız bellekte)", "Whisper metne çevirdi (42 segment)", "Ses silindi", "Gemini analizi tamamlandı", "Vurgu skoru hesaplandı (4 vurgu)", "Arama indeksi güncellendi", "Kaydedildi"], hafta: { ders_id: dersId, hafta } };
    } else {
      const fd = new FormData(); fd.append("ses", blob, dosyaAd || "kayit.webm"); fd.append("kaynak", kaynak);
      let yuklendi = false;
      const p = postKayit(`${API}/api/dersler/${encodeURIComponent(dersId)}/haftalar/${hafta}/kayit`, fd, (oran) => {
        if (yuklendi) return;
        if (oran >= 1) { yuklendi = true; adim("gonder", "done"); aktif("whisper"); tahminiIlerle(); }
        else adim("gonder", "active", `%${pct(oran)}`);
      });
      try { sonuc = await p; } finally { clearInterval(tahminTimer); }
      if (!yuklendi) { adim("gonder", "done"); }
    }
    adim("whisper", "done"); await sleep(300);
    if (sonuc.ses_silindi) { adim("sil", "done", "✓ sunucu onayladı"); } else { adim("sil", "err", "onay gelmedi"); }
    await sleep(500); adim("gemini", "done"); await sleep(300); adim("hazir", "done");
    clearInterval(saat);
    const h = sonuc.hafta || {};
    $("#sonuc").innerHTML = `<div class="ready fade-in">
      ${(sonuc.adimlar || []).length ? `<div class="log"><div class="faint" style="font-weight:700;font-size:.85rem;margin-bottom:6px">SUNUCUNUN BİLDİRDİĞİ ADIMLAR</div>
        ${sonuc.adimlar.map((a) => `<div class="log-row ${/sil/i.test(typeof a === "string" ? a : JSON.stringify(a)) ? "kv" : ""}"><span class="tick">${/sil/i.test(typeof a === "string" ? a : JSON.stringify(a)) ? "🗑️" : "✓"}</span>${adimMetni(a)}</div>`).join("")}</div>` : ""}
      <a class="btn btn-primary btn-lg" href="#/ders/${encodeURIComponent(h.ders_id || dersId)}/hafta/${h.hafta || hafta}">📝 Ders notunu aç →</a>
      ${h.kayitlar ? `<div class="muted" style="margin-top:10px">Bu hafta artık ${h.kayitlar.length} kayıttan birleştiriliyor.</div>` : ""}</div>`;
    _dersler = null;
    toast("✅ Ders notu hazır");
  } catch (e) {
    clearInterval(saat);
    const a = $("#tl li.active"); if (a) adim(a.dataset.adim, "err");
    $("#sonuc").innerHTML = `<div class="card" style="border-color:#fecaca;background:#fef2f2;color:#991b1b">⚠️ ${esc(e.message)}</div>`;
    $("#gonder").disabled = false; $("#form-card").style.opacity = 1; $("#form-card").style.pointerEvents = "";
  }
}

// ---------- Başlat ----------
if (MOCK) document.body.insertAdjacentHTML("beforeend", `<div class="mock-badge">ÖRNEK VERİ</div>`);
route();
