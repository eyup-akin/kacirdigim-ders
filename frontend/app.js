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
// Backend bazen başlığa "Hafta 4:" / "4. Hafta -" ekliyor; arayüz zaten hafta numarasını gösterdiği için ayıkla.
const temizBaslik = (b, no) => { const t = String(b || "").replace(/^\s*(hafta\s*\d+|\d+\.\s*hafta)\s*[:·\-–—]?\s*/i, "").trim(); return t || `${no}. hafta`; };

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
      if (!r.ok) {
        let detay = r.status >= 500 ? "Sunucu şu an yanıt veremedi." : (await r.text()).slice(0, 200);
        try { const j = JSON.parse(detay); if (j.detail) detay = String(j.detail); } catch {}
        throw new Error(`${r.status} · ${detay}`);
      }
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
        <div><h3>${esc(temizBaslik(h.baslik, h.hafta))}</h3><p>${esc(h.ozet || "Analiz hazırlanıyor…")}</p></div>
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
    <h1 class="page-h">${no}. Hafta${temizBaslik(h.baslik, no) === `${no}. hafta` ? "" : " · " + esc(temizBaslik(h.baslik, no))}</h1>
    <div class="row" style="margin-top:8px">
      <span class="pill gray">🎧 ${(h.kayitlar || []).length} kayıttan birleştirildi: ${(h.kayitlar || []).map((k) => esc(k.kaynak)).join(", ")}</span>
      ${tamSayi ? `<span class="pill blue">🧩 ${tamSayi} parça başka kayıttan tamamlandı</span>` : ""}
      <span class="pill green">🔒 Ses saklanmadı</span>
      ${h.dil === "en" ? `<span class="pill blue">🇬🇧 İngilizce dersten Türkçe not</span>` : ""}
      <button class="btn no-print" id="pdf-btn" style="margin-left:auto">📄 PDF indir</button>
    </div>
    <div class="only-print faint" style="margin-top:6px">${esc(dersAd(dersId))} · ${no}. hafta · Kaçırdığım Ders</div>
    <div class="tabs"><button class="tab on" data-tab="not">📝 Ders notu</button><button class="tab" data-tab="metin">📜 Tam metin</button></div>

    <div data-pane="not">
      <div class="card ozet-card" style="margin-top:14px"><div class="ai-tag">✨ YZ özeti</div><div class="ozet">${esc(h.ozet || "")}</div></div>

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
            <span class="sig" title="Dil modelinin önem değerlendirmesi">✨ YZ <b>${pct(v.sinyaller?.llm)}</b></span>
          </div>
        </div>`).join("")}</div>` : ""}

      ${(h.kavramlar || []).length ? `<h2 class="section-title">🧠 Kavramlar</h2>
      <div class="kavram-grid">${h.kavramlar.map((k) => `<div class="card kavram"><h4>${esc(k.terim)}</h4><p>${esc(k.tanim)}</p></div>`).join("")}</div>` : ""}

      ${(h.tahta || []).length ? `<h2 class="section-title" id="tahta-bolum">🖼️ Tahta <small>${h.tahta.length} fotoğraf · YZ okudu</small></h2>
      <div class="tahta-grid">${h.tahta.map((t) => `
        <div class="card tahta">
          ${t.dosya ? `<img src="${esc(API + t.dosya)}" alt="${esc(t.baslik || "Tahta fotoğrafı")}" loading="lazy" data-buyut onerror="this.remove()">` : ""}
          <div class="ic">
            <div class="row between"><h4>${esc(t.baslik || "Tahta")}</h4><span class="faint" style="font-size:.85rem">${esc(t.kaynak || "")}</span></div>
            ${t.metin ? `<div class="okunan">${esc(t.metin)}</div>` : ""}
            ${t.aciklama ? `<p class="muted" style="margin:0">${esc(t.aciklama)}</p>` : ""}
            ${t.ilgili_segment_no ? `<div class="git no-print" data-goto="${t.ilgili_segment_no}" style="margin-top:10px">⏱ ${segZaman(t.ilgili_segment_no)} · Hocanın anlattığı yere git →</div>` : ""}
          </div>
        </div>`).join("")}</div>` : ""}

      ${(h.sorular || []).length ? `<h2 class="section-title">✍️ Kendini sına <small>cevabı görmek için tıkla</small></h2>
      <div style="display:grid;gap:12px">${h.sorular.map((s, i) => `
        <div class="card soru"><div class="s"><span>${i + 1}. ${esc(s.soru)}</span><span class="hint">${s.tur ? esc(s.tur) + " · " : ""}cevabı göster ▾</span></div>
        <div class="c">✓ ${esc(s.cevap)}</div></div>`).join("")}</div>` : ""}
    </div>

    <div data-pane="metin" hidden>
      <h2 class="section-title only-print">📜 Tam metin</h2>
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
  app.querySelectorAll("[data-buyut]").forEach((im) => im.onclick = () => {
    const lb = document.createElement("div"); lb.className = "lightbox"; lb.innerHTML = `<img src="${im.src}" alt="">`;
    lb.onclick = () => lb.remove(); document.body.appendChild(lb);
  });
  $("#pdf-btn").onclick = () => {
    const eski = document.title;
    document.title = `${dersAd(dersId)} - ${no}. hafta - ${h.baslik || ""}`;
    window.print();
    setTimeout(() => (document.title = eski), 500);
  };
  if (q.get("seg")) setTimeout(() => gotoSeg(+q.get("seg")), 150);
  else if (q.get("bolum") === "tahta") setTimeout(() => $("#tahta-bolum")?.scrollIntoView({ behavior: "smooth" }), 150);
}

// ---------- Arama ----------
async function viewAra(q, dersId) {
  await dersler();
  app.innerHTML = `<div class="fade-in">
    ${searchBox({ placeholder: "Ne kaçırdın?", value: q, dersId, small: true })}
    ${dersId ? `<div class="crumb" style="margin-top:10px">Yalnız <b>${esc(dersAd(dersId))}</b> dersinde aranıyor · <a href="#/ara?q=${encodeURIComponent(q)}" style="color:var(--acc)">tüm derslerde ara</a></div>` : ""}
    <div class="card" style="margin-top:22px;text-align:center;padding:40px"><div class="spinner" style="margin:0 auto 16px"></div>
    <b>Anlamına göre aranıyor…</b><div class="muted">Tüm derslerin notları taranıyor, YZ konuyu özetliyor.</div></div></div>`;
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
    ${ozetVar ? `<div class="card" style="margin-top:18px"><div class="ai-tag">✨ YZ konu özeti</div><div class="ai-ozet">${esc(r.ozet)}</div></div>` : ""}
    <h2 class="section-title">📍 Konunun işlendiği haftalar <small>${hs.length} sonuç</small></h2>
    <div style="display:grid;gap:14px">${hs.map((s) => `
      <a class="card sonuc" href="#/ders/${encodeURIComponent(s.ders_id)}/hafta/${s.hafta}${s.segment_no ? "?seg=" + s.segment_no : ""}">
        <div><div class="row"><span class="pill">${esc(dersAd(s.ders_id))}</span><span class="pill gray">${s.hafta}. hafta</span></div>
        <h3 style="margin:10px 0 0">${esc(temizBaslik(s.baslik, s.hafta))}</h3>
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

const ADIMLAR = {
  ses: [
    { id: "gonder", ikon: "📤", ad: "Sunucumuza gönderiliyor", alt: "Kayıt şifreli bağlantıyla kendi sunucumuza iletiliyor." },
    { id: "whisper", ikon: "🎧", ad: "Yazıya dökülüyor", alt: "Whisper, kendi sunucumuzda (yerel GPU, yoksa Oracle). Uzun dersler ~5 dk'lık parçalara bölünür." },
    { id: "sil", ikon: "🗑️", ad: "Ses kaydı silindi", alt: "Her parça yazıya dökülünce o parçanın sesi silinir; sonunda hiç ses kalmaz.", kvkk: true },
    { id: "gemini", ikon: "✨", ad: "YZ analiz ediyor", alt: "Nemotron (yedek: Gemini) kayıtları birleştiriyor, eksikleri tamamlıyor, vurguları çıkarıyor." },
    { id: "hazir", ikon: "✅", ad: "Hazır", alt: "Ders notu güncellendi." },
  ],
  foto: [
    { id: "gonder", ikon: "📤", ad: "Fotoğraf gönderiliyor", alt: "Tahta fotoğrafı kendi sunucumuza iletiliyor." },
    { id: "gemini", ikon: "👁️", ad: "YZ tahtayı okuyor", alt: "Yazılar, formüller ve şema açıklaması çıkarılıyor; genelde ~40 sn, sırada iş varsa daha uzun." },
    { id: "hazir", ikon: "✅", ad: "Hazır", alt: "Tahta notu haftaya eklendi." },
  ],
};
const timelineHTML = (tur) => ADIMLAR[tur].map((a) => `
  <li data-adim="${a.id}" class="${a.kvkk ? "kvkk" : ""}"><div class="dot">${a.ikon}</div>
  <div><h4>${a.ad}<span class="st"></span></h4><p>${a.alt}</p>
  ${a.kvkk ? `<div class="kvkk-banner">🔒 KVKK: tüm ses parçaları silindi, sunucuda yalnızca metin kaldı.</div>` : ""}</div></li>`).join("");

async function viewYukle(q) {
  const ds = await dersler();
  const secili = q.get("ders") || (ds.find((d) => d.id === "veritabani") || ds[0])?.id;
  let blob = null, dosyaAd = "", mode = q.get("mod") === "foto" ? "foto" : "canli";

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
        <div class="seg-ctrl three"><button data-mode="canli">🔴 Canlı kayıt</button><button data-mode="dosya">📁 Ses dosyası</button><button data-mode="foto">📷 Tahta fotoğrafı</button></div>
        <div id="mode-canli" class="rec-box">
          <button class="rec-btn" id="rec-btn" title="Kaydı başlat/durdur">🎙️</button>
          <div class="rec-time" id="rec-time">00:00</div>
          <div class="muted" id="rec-hint">Kayda başlamak için dokun</div>
          <audio id="rec-audio" controls hidden></audio>
        </div>
        <div id="mode-dosya" hidden>
          <label class="drop" id="drop"><input type="file" id="f-dosya" accept="audio/*,video/mp4,video/webm,.m4a,.mp3,.wav,.ogg,.webm,.mp4,.aac,.flac" hidden>
            <div style="font-size:2.2rem">📁</div><b>Ses dosyası seç ya da buraya sürükle</b><div class="faint">mp3, m4a, wav, webm, ogg, mp4 · 80 dakikalık ders bile olur</div></label>
          <div class="file-ok" id="file-ok"></div>
        </div>
        <div id="mode-foto" hidden>
          <div class="foto-btns" id="drop-foto">
            <label class="drop"><input type="file" id="f-foto" accept="image/*" capture="environment" hidden>
              <div style="font-size:2.2rem">📷</div><b>Fotoğraf çek</b></label>
            <label class="drop"><input type="file" id="f-galeri" accept="image/*" hidden>
              <div style="font-size:2.2rem">🖼️</div><b>Galeriden seç</b></label>
          </div>
          <div class="faint" style="text-align:center;margin-top:8px;font-size:.9rem">Görsel model yazıları, formülleri ve şemayı okur · bilgisayarda sürükleyip bırakabilirsin</div>
          <img id="foto-onizle" class="foto-onizle" hidden alt="Tahta fotoğrafı önizleme">
          <div class="uyari">⚠️ Yüz içeren fotoğraf yüklemeyin; yalnızca tahtayı çekin.</div>
        </div>
        <button class="btn btn-primary btn-lg" id="gonder" style="width:100%;justify-content:center;margin-top:18px" disabled>Gönder ve analiz et →</button>
      </div>
      <div class="card">
        <div class="row between" style="margin-bottom:12px"><h3 style="margin:0">İşlem adımları</h3><span class="zaman" id="gecen"></span></div>
        <div class="progress" id="progress" hidden><i id="progress-i"></i><span id="progress-t">%0</span></div>
        <ol class="timeline" id="tl">${timelineHTML(mode === "foto" ? "foto" : "ses")}</ol>
        <div id="canli-log"></div>
        <div id="sonuc"></div>
      </div>
    </div></div>`;

  // Hafta varsayılanı: seçili dersin bir sonraki boş haftası (demo hızı için). Foto için son hafta.
  const bosHafta = async () => {
    try {
      const d = await getJSON(`/api/dersler/${encodeURIComponent($("#f-ders").value)}`);
      const max = Math.max(0, ...(d.haftalar || []).map((h) => h.hafta));
      $("#f-hafta").value = String(Math.max(1, Math.min(14, mode === "foto" ? max : max + 1)));
    } catch {}
  };
  $("#f-ders").onchange = bosHafta;
  bosHafta();
  const gonderBtn = $("#gonder");
  const setBlob = (b, ad) => { blob = b; dosyaAd = ad; gonderBtn.disabled = !b; };
  const modSec = (m) => {
    const fotoyaGecis = (m === "foto") !== (mode === "foto");
    mode = m;
    app.querySelectorAll("[data-mode]").forEach((x) => x.classList.toggle("on", x.dataset.mode === m));
    ["canli", "dosya", "foto"].forEach((k) => ($(`#mode-${k}`).hidden = k !== m));
    stopRecording(); setBlob(null, "");
    $("#rec-audio").hidden = true; $("#file-ok").textContent = ""; $("#rec-time").textContent = "00:00";
    $("#rec-btn").classList.remove("on"); $("#rec-btn").textContent = "🎙️"; $("#rec-hint").textContent = "Kayda başlamak için dokun";
    $("#foto-onizle").hidden = true;
    $("#tl").innerHTML = timelineHTML(m === "foto" ? "foto" : "ses");
    gonderBtn.textContent = m === "foto" ? "Fotoğrafı gönder →" : "Gönder ve analiz et →";
    if (fotoyaGecis) bosHafta();
  };
  app.querySelectorAll("[data-mode]").forEach((b) => b.onclick = () => modSec(b.dataset.mode));
  modSec(mode);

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

  // Ses dosyası
  const dosyaSec = (f) => { if (!f) return; setBlob(f, f.name); $("#file-ok").textContent = `✓ ${f.name} (${(f.size / 1048576).toFixed(1)} MB)`; };
  $("#f-dosya").onchange = (e) => dosyaSec(e.target.files[0]);
  const drop = $("#drop");
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); dosyaSec(e.dataTransfer.files[0]); };

  // Tahta fotoğrafı
  const fotoSec = (f) => {
    if (!f) return;
    setBlob(f, f.name || "tahta.jpg");
    const im = $("#foto-onizle"); im.src = URL.createObjectURL(f); im.hidden = false;
  };
  $("#f-foto").onchange = (e) => fotoSec(e.target.files[0]);
  $("#f-galeri").onchange = (e) => fotoSec(e.target.files[0]);
  const dropF = $("#drop-foto");
  dropF.ondragover = (e) => { e.preventDefault(); dropF.classList.add("over"); };
  dropF.ondragleave = () => dropF.classList.remove("over");
  dropF.ondrop = (e) => { e.preventDefault(); dropF.classList.remove("over"); fotoSec(e.dataTransfer.files[0]); };

  gonderBtn.onclick = () => gonder({
    tur: mode === "foto" ? "foto" : "ses",
    dersId: $("#f-ders").value, hafta: +$("#f-hafta").value,
    kaynak: $("#f-kaynak").value.trim() || "Öğrenci", blob, dosyaAd,
  });
}

function adim(id, durum, not) {
  const li = $(`#tl [data-adim="${id}"]`); if (!li) return;
  li.className = (li.classList.contains("kvkk") ? "kvkk " : "") + durum;
  li.querySelector(".st").textContent = not ?? (durum === "done" ? "✓" : durum === "active" ? "sürüyor…" : durum === "err" ? "hata" : "");
}
const adimDurum = (id) => $(`#tl [data-adim="${id}"]`)?.className || "";

function postKayit(url, fd, onUpload) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open("POST", url);
    x.upload.onprogress = (e) => e.lengthComputable && onUpload(e.loaded / e.total);
    x.upload.onload = () => onUpload(1);
    x.onload = () => {
      if (x.status >= 200 && x.status < 300) { try { resolve(JSON.parse(x.responseText)); } catch (e) { reject(new Error("Sunucudan beklenmeyen yanıt geldi.")); } }
      else {
        let detay = x.responseText.slice(0, 300);
        try { const j = JSON.parse(x.responseText); if (j.detail) detay = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch {}
        reject(new Error(x.status >= 500 ? `Sunucu şu an yanıt veremedi (${x.status}). Birkaç saniye sonra tekrar dene.` : detay));
      }
    };
    x.onerror = () => reject(new Error("Sunucuya ulaşılamadı"));
    x.send(fd);
  });
}

function adimMetni(a) {
  if (typeof a === "string") return esc(a);
  if (a && typeof a === "object") {
    const ad = a.ad || a.adim || a.metin || JSON.stringify(a);
    const sure = a.sure_sn ?? a.sure ?? a.sn;
    return `${esc(ad)}${a.durum ? ` <span class="faint">· ${esc(a.durum)}</span>` : ""}${sure != null ? ` <span class="zaman">${(+sure).toFixed(1)} sn</span>` : ""}`;
  }
  return esc(a);
}
const silSatiri = (a) => { const t = typeof a === "string" ? a : JSON.stringify(a); return !/^\s*hata\s*:/i.test(t) && /silin|silindi/i.test(t); };
function logCiz(adimlar, bitti) {
  const el = $("#canli-log"); if (!el) return;
  if (!adimlar?.length) { el.innerHTML = ""; return; }
  el.innerHTML = `<div class="log"><div class="faint" style="font-weight:700;font-size:.85rem;margin-bottom:6px">SUNUCUDAN CANLI</div>
    ${adimlar.map((a, i) => {
      const son = !bitti && i === adimlar.length - 1;
      const uygun = /uygunluk kontrolü geçti/i.test(String(a));
      return `<div class="log-row ${silSatiri(a) ? "kv" : ""} ${uygun ? "uygun" : ""} ${son ? "son" : ""}"><span class="tick">${silSatiri(a) ? "🗑️" : uygun ? "🧭" : son ? "⏳" : "✓"}</span>${adimMetni(a)}${uygun ? " ✓" : ""}</div>`;
    }).join("")}</div>`;
  const log = el.querySelector(".log"); log.scrollTop = log.scrollHeight;
}
function ilerlemeCiz(oran) {
  const p = $("#progress"); if (!p) return;
  p.hidden = false; const v = Math.max(0, Math.min(1, oran || 0));
  $("#progress-i").style.width = (v * 100).toFixed(1) + "%"; $("#progress-t").textContent = "%" + pct(v);
}

// İş durumunu zaman çizelgesine yansıt (SEMA v2: kuyrukta → yazıya_dokuluyor → analiz → tamam | hata)
function isiYansit(is, tur) {
  const d = is.durum || "";
  // ses yüklemesinde yükleme (0–5%) + sunucu ilerlemesi
  ilerlemeCiz(0.05 + 0.95 * (is.ilerleme || 0));
  const silinen = (is.adimlar || []).filter((a) => /sesi silindi/i.test(typeof a === "string" ? a : "")).length;
  const parcaM = (is.adimlar || []).map((a) => String(a).match(/(\d+)\s*parçaya/i)).find(Boolean);
  const toplamParca = parcaM ? +parcaM[1] : null;
  if (tur === "ses") {
    if (d === "kuyrukta") adim("whisper", "active", "kuyrukta…");
    else if (d === "yazıya_dokuluyor" || d === "yaziya_dokuluyor") {
      adim("whisper", "active", `%${pct(Math.min(1, (is.ilerleme || 0) / 0.7))}`);
      if (silinen && !is.ses_silindi) adim("sil", "active", `${silinen}${toplamParca ? "/" + toplamParca : ""} parçanın sesi silindi`);
    } else if (d === "analiz" || d === "tamam") {
      adim("whisper", "done");
      if (!adimDurum("gemini").includes("done")) adim("gemini", d === "tamam" ? "done" : "active");
    }
    if (is.ses_silindi) adim("sil", "done", "✓ tüm ses silindi");
  } else {
    if (d === "tamam") adim("gemini", "done"); else adim("gemini", "active", d === "kuyrukta" ? "kuyrukta…" : "okunuyor…");
  }
  logCiz(is.adimlar, d === "tamam" || d === "hata");
}

async function isTakip(isId, tur) {
  let hataSay = 0;
  while (true) {
    let is;
    try {
      is = MOCK ? mockIs(isId) : await getJSON(`/api/isler/${encodeURIComponent(isId)}`);
      hataSay = 0;
    } catch (e) {
      if (++hataSay >= 8) throw new Error("İş durumu alınamıyor: " + e.message);
      await sleep(2000); continue;
    }
    isiYansit(is, tur);
    if (is.durum === "tamam") return is;
    if (is.durum === "hata") throw new Error(is.hata || "İşlem sırasında hata oluştu.");
    await sleep(2000);
  }
}

// Sahte mod için iş simülasyonu
const _mockIsler = {};
function mockIs(id) {
  const j = _mockIsler[id]; const t = (Date.now() - j.bas) / 1000;
  if (j.tur === "foto") {
    return t < 3 ? { durum: "analiz", ilerleme: .5, adimlar: ["Fotoğraf alındı", "Görsel model tahtayı okuyor"] }
      : { durum: "tamam", ilerleme: 1, adimlar: ["Fotoğraf alındı", "Tahta okundu: 'Bankacı algoritması örneği'", "Arama indeksine eklendi", "Kaydedildi"], hafta: { ders_id: j.dersId, hafta: j.hafta } };
  }
  const P = 4, adimlar = ["Ses alındı (48 MB, geçici)", `${P} parçaya bölündü`];
  const n = Math.min(P, Math.floor(t / 1.5));
  for (let i = 1; i <= n; i++) adimlar.push(`Parça ${i}/${P} yazıya döküldü, sesi silindi`);
  if (n < P) return { durum: "yazıya_dokuluyor", ilerleme: 0.7 * n / P, adimlar, ses_silindi: false };
  adimlar.push("Tüm geçici dosyalar silindi");
  if (t < P * 1.5 + 3) return { durum: "analiz", ilerleme: .8, adimlar: [...adimlar, "Nemotron birleştiriyor ve analiz ediyor"], ses_silindi: true };
  return { durum: "tamam", ilerleme: 1, ses_silindi: true, adimlar: [...adimlar, "Analiz tamamlandı", "Vurgu skoru hesaplandı (4 vurgu)", "Arama indeksi güncellendi", "Kaydedildi"], hafta: { ders_id: j.dersId, hafta: j.hafta } };
}

async function gonder({ tur, dersId, hafta, kaynak, blob, dosyaAd }) {
  if (!blob) return;
  $("#gonder").disabled = true; $("#form-card").style.opacity = .6; $("#form-card").style.pointerEvents = "none";
  $("#sonuc").innerHTML = ""; $("#canli-log").innerHTML = "";
  $("#tl").innerHTML = timelineHTML(tur);
  ilerlemeCiz(0);
  if (innerWidth < 800) $("#tl").closest(".card").scrollIntoView({ behavior: "smooth", block: "start" });
  const t0 = Date.now();
  const saat = setInterval(() => ($("#gecen").textContent = "⏱ " + mmss((Date.now() - t0) / 1000)), 500);
  adim("gonder", "active");

  try {
    let is;
    if (MOCK) {
      for (let p = 0; p <= 1; p += .25) { adim("gonder", "active", `%${pct(p)}`); ilerlemeCiz(.05 * p); await sleep(250); }
      adim("gonder", "done");
      const id = "mock" + Date.now(); _mockIsler[id] = { bas: Date.now(), tur, dersId, hafta };
      is = await isTakip(id, tur);
    } else {
      const fd = new FormData();
      fd.append(tur === "foto" ? "foto" : "ses", blob, dosyaAd || (tur === "foto" ? "tahta.jpg" : "kayit.webm"));
      fd.append("kaynak", kaynak);
      const yol = `${API}/api/dersler/${encodeURIComponent(dersId)}/haftalar/${hafta}/${tur === "foto" ? "foto" : "kayit"}`;
      const yanit = await postKayit(yol, fd, (oran) => {
        if (oran >= 1) adim("gonder", "done"); else adim("gonder", "active", `%${pct(oran)}`);
        ilerlemeCiz(.05 * oran);
      });
      adim("gonder", "done");
      if (yanit.is_id) {
        if (tur === "ses") adim("whisper", "active", "kuyrukta…"); else adim("gemini", "active", "kuyrukta…");
        is = await isTakip(yanit.is_id, tur);
      } else {
        is = { durum: "tamam", ilerleme: 1, ...yanit }; // eski (v1) eşzamanlı yanıt
      }
    }
    // Son durum
    isiYansit({ ...is, durum: "tamam" }, tur);
    if (tur === "ses") {
      adim("whisper", "done");
      if (is.ses_silindi) adim("sil", "done", "✓ tüm ses silindi"); else adim("sil", "err", "onay gelmedi");
    }
    adim("gemini", "done"); adim("hazir", "done"); ilerlemeCiz(1);
    clearInterval(saat);
    const h = is.hafta || {};
    $("#sonuc").innerHTML = `<div class="ready fade-in">
      <a class="btn btn-primary btn-lg" href="#/ders/${encodeURIComponent(h.ders_id || dersId)}/hafta/${h.hafta || hafta}${tur === "foto" ? "?bolum=tahta" : ""}">${tur === "foto" ? "🖼️ Tahta notunu gör →" : "📝 Ders notunu aç →"}</a>
      ${h.kayitlar && tur === "ses" ? `<div class="muted" style="margin-top:10px">Bu hafta artık ${h.kayitlar.length} kayıttan birleştiriliyor.</div>` : ""}</div>`;
    _dersler = null;
    toast(tur === "foto" ? "✅ Tahta okundu" : "✅ Ders notu hazır");
  } catch (e) {
    clearInterval(saat);
    // Ders dışı kayıt: backend LLM uygunluk kontrolü reddetti → hata değil, uyarı kartı
    if (/ilgili görünmüyor/i.test(e.message)) {
      adim("whisper", "done");
      adim("gemini", "warn", "🚫 ders uygunluk kontrolü: reddedildi");
      if (/ses zaten silindi/i.test(e.message) || adimDurum("sil").includes("done")) adim("sil", "done", "✓ ses silindi");
      const gerekce = e.message.replace(/\s*Kayıt kaydedilmedi.*$/i, "").trim();
      $("#sonuc").innerHTML = `<div class="red-kart fade-in">
        <h3>🚫 Kayıt reddedildi</h3>
        <p>${esc(gerekce)}</p>
        <p style="font-weight:600">Doğru dersi seçtiğinden emin ol. Hiçbir şey kaydedilmedi.</p>
        <span class="pill green">🔒 Ses zaten silindi (KVKK)</span></div>`;
      $("#gonder").disabled = false; $("#form-card").style.opacity = 1; $("#form-card").style.pointerEvents = "";
      return;
    }
    const a = $("#tl li.active"); if (a) adim(a.dataset.adim, "err");
    $("#sonuc").innerHTML = `<div class="card" style="border-color:#fecaca;background:#fef2f2;color:#991b1b">⚠️ ${esc(e.message)}</div>`;
    $("#gonder").disabled = false; $("#form-card").style.opacity = 1; $("#form-card").style.pointerEvents = "";
  }
}

// ---------- Başlat ----------
if (MOCK) document.body.insertAdjacentHTML("beforeend", `<div class="mock-badge">ÖRNEK VERİ</div>`);
route();
