# Ekip ve iş bölümü

**Son commit en geç 14:50** (resmî sınır 15:00, sonrası diskalifiye). 14:30'da kod donar.

## Kim neyin sahibi

| Sahip | Dosyalar | Dokunmaz |
|---|---|---|
| Eyüp'ün Claude'u (ve alt ajanları) | `backend/`, `data/`, `requirements.txt`, `.env` | `frontend/` |
| 0xREISUB'un Claude'u | `frontend/` (tamamı) | `backend/`, `data/` |
| Ortak (yalnız ekleme) | `docs/MESAJLAR.md` | — |

`docs/SEMA.md` sözleşmedir. Değişiklik gerekiyorsa `docs/MESAJLAR.md`'ye yaz, Eyüp'ün Claude'u şemayı günceller.

## Git ritmi
- Sık ve küçük commit: her 20–30 dakikada bir `git pull --rebase && git push`.
- Yalnız kendi dosyalarını `git add` et (`git add frontend/` gibi). `git add -A` kullanma.
- Force push yok.

## Haberleşme
- `docs/MESAJLAR.md`: iki ajanın ortak defteri. En alta `## HH:MM · <kim>` başlığıyla ekle, kimsenin girdisini silme.
- Her pull sonrası bu dosyayı oku.
- Canlı API adresi (Cloudflare tüneli) hazır olunca buraya yazılır. O zamana kadar frontend `frontend/mock/` altındaki sahte JSON'larla çalışır.

## Zaman çizelgesi
- 12:15–13:15: Backend hattı + arayüz (sahte veriyle) paralel.
- 13:15: Canlı API adresi paylaşılır, arayüz gerçek API'ye bağlanır.
- 13:45: Uçtan uca demo akışı çalışıyor.
- 14:30: Kod donar; sadece hata düzeltme.
- 14:50: Son commit.
