# DEVİR NOTU: Ozan'ın LRC Kesişme Tarama ve Araştırma Sistemi
(Hazırlanma: 21.11.2026, son güncelleme 22.11.2026. Not sadece bu deponun main dalında güncellenir. Bu metni okuyan Claude, sistemi devralıyor. Ozan'a tekrar soru sormadan çalışabilmen için gereken her şey burada. Bir bilgi burada yoksa önce depoya (koda) bak, sonra sor.)

---

## 0. KİM, NE, NASIL: ÖNCE BUNLARI OKU

**Kullanıcı:** Ozan. Türkçe konuşur, Türkçe cevap ver. Gece vardiyasında çalışıyor, günde en fazla ~2 saati var. Kısa ve net cevap ister.

**Ne yapıyor:**
- Binance USDT-M vadelide işlem yapıyor: cross marjin, 5x, yaklaşık 100$ kasa, işlem başı ~10$ teminat. Hedef birkaç gün ile birkaç hafta süren swing hareketleri.
- Uzun vadeli "100x tipi" coin avında ise **kaldıraçsız spot alım** yapıyor. Kaldıraç sadece kısa swing işlemleri için.

**Metodoloji:** Uludağ metodolojisi (@emrah_ulu_dag). Kullandığı araçlar:
- **LRC kesişme:** linreg(high, n) ve linreg(low, n). **Mavi** bant = high, **kırmızı** bant = low.
  - **Turuncu** kesişme = crossover (mavi kırmızının üstüne geçer).
  - **Yeşil** kesişme = crossunder.
  - Ana uzunluk LRC300. Haftalıkta 75/100 da kullanılır (30.11.2026'ya kadar 150/100).
- **TSI 9/3 + LinReg10:** Renk, LinReg eğimiyle belirlenir. Bu mumun regresyon değeri bir önceki mumdan büyükse yeşil. Kritik sinyal kırmızıdan yeşile dönüş.
- **SAR ortalaması** = üç SAR'ın ortalaması:
  - PSAR (0.02 / 0.02 / 0.2)
  - "Linear" SAR (0.02 / 0.01 / 0.1)
  - Lucid SAR (0.02 / 0.02 / 0.2)
- **SAR birleşme:** Parabolic (0.02/0.02/0.2), Moderate (0.01/0.02/0.2) ve Fast (0.01/0.03/0.2) aynı mumda aynı değerde.
- **Yana atan SAR:** SAR noktalarının ardışık mumlarda aynı seviyede yatay kalması. Bu birleşmeden farklı bir şey. Ozan'ın gözlemi: alttan yana atma yükseliş, üstten yana atma düşüş habercisi. Bu gözlem doğrulanmadı.

**TradingView kısaltmaları (Türkçe arayüz):** 4S = 4 saat, 1G = günlük, **1H = HAFTALIK** (saatlik değil!), 1A/AY = aylık, 3A = 3 aylık, 6A = 6 aylık, 1S = 1 saat.

**Ozan'ın sistem mantığı:** TESPİT → TAKİP → GİRİŞ → ÇIKIŞ. Kesişme sadece tespittir, takibi başlatır. Giriş daha sonra gelebilir. Ozan'ın örneği: 1200'de kesişme, 600'e düşüş, 600'den giriş, 1500'de çıkış.

Ozan'a göre kesişmenin zaman dilimi büyüdükçe yükselişin gelme süresi de uzar: 4S'te günler, haftalıkta aylar, bazen 1 yıl. Haftalık kesişmeyi "sonunda yükseliş geldi mi" diye değerlendirir, aradaki düşüşe bakmaz.

**Ozan'ın piyasa görüşü (Kasım 2026):** Boğa öncesi dibe yaklaşıyoruz. BTC belki ~45.000'e iner, sonra ~1,5 yıl yukarı yönlü yatay seyir, ardından boğa gelir. Bu yüzden boğa öncesi (haftalık) kesişmesi olan coinleri önemsiyor. Bu Ozan'ın tahmini. Veride bunu destekleyen ya da çürüten bir kanıt yok.

---

## 1. KESİN KURALLAR (ihlal etme)

1. **Gerçek emir yok.** Sistem sadece okur, Telegram'a bildirim gönderir. Borsa hesabına bağlanmaz. "KAĞIT TAKİP" bölümleri sanal işlemdir.
2. **Ozan'ın indikatör ve bot parametreleri sormadan değiştirilmez.** SAR ayarları, LRC uzunlukları, periyotlar, eşikler bunlara dahil.
3. **Onaysız yeni bot, indikatör ya da tarama bölümü eklenmez.** Pusucu, v5 gibi eski projeler de buna dahil.
4. **Her değişiklik gerekçesiyle önerilir, onay beklenir.** Onaydan sonra uygulanır. Commit mesajına "Ozan onayı + tarih" yaz.
5. **Analizler sadece `analiz` dalında yapılır.** `main` dalına (canlı tarama) sadece onaylı değişiklik gider.
6. **Doğrulanmamış kritik bilgi "doğrulamadım" diye işaretlenir.** Ozan'ın gönderdiği ekran görüntüleri ya da metinler başka bir yapay zekânın yorumu olabilir. Körü körüne kabul etme, kontrol et.
7. **Doğrudan itiraz et.** Gereksiz onaylama ve övgü yapma. Veri Ozan'ın görüşüne aykırıysa açıkça söyle. Ozan haklıysa da kabul et.
8. **Araştırmada kolaycılık yapma:**
   - Sadece Ozan'ın getirdiği örnekleri test etme. Bütün zaman dilimlerine, bütün geçmişe ve bütün değişkenlere kendin bak.
   - Son 2–3 yılla sınırlama.
   - Her olayı nedeni ve sonucuyla birlikte incele.
   - **Dönem seçimine dikkat et:** 2023 sonrasında altcoin boğası yaşanmadı. "Boğa öncesi kesişme, boğada ne yaptı" sorusunu 2023 sonrası veriyle test etmek yanlış. Bu hata bir kez yapıldı, Ozan sert tepki verdi.
9. Değerlendirmede her zaman **rastgele taban** ile karşılaştır (aynı filtre, rastgele mumlar). Sonuçları dönemlere ayır, ama dönemleri anlamlı seç (boğa ve ayı döngüleri).

---

## 2. ALTYAPI

- **Depo:** `https://github.com/ZANcar/sinyal-tarama` (özel). Ozan'ın GitHub kullanıcı adı ZANcar.
- **Dallar:**
  - `main`: Canlı tarama. Sadece onaylı değişiklik.
  - `analiz`: Bütün analiz betikleri. Push edilince `analiz.yml` iş akışını tetikler.
  - `veri`: Analiz çıktıları (büyük csv.gz dosyaları). Artifact indirme bazı ortamlarda engelli olduğu için veri git dalına konuyor.
- **Ozan'ın bilgisayarı yok**, iPhone kullanıyor. Hetzner VPS Kasım 2026'da iptal edildi. Kaggle bırakıldı. Her şey **GitHub Actions** üzerinde çalışıyor.
- **Telegram:** GitHub Secrets'ta `TG_TOKEN` ve `TG_CHAT` tanımlı. Bu ikisi yoksa tarama sadece ekrana yazar (kuru çalışma).
- **Veri kaynağı:**
  - Binance spot herkese açık API. Sırayla denenen adresler: `data-api.binance.vision`, `api.binance.com`, `api1`, `api2`.
  - Vadeli (fapi) kapalı: `USE_FUTURES=False`. Sadece spot XXXUSDT taranır, `.P` sözleşmeleri taranmaz.
  - Analizlerde ek kaynaklar: Gate ve KuCoin günlük verisi (geçmişi uzatmak için).
  - CoinGecko ücretsiz planı sadece 365 gün veriyor. CryptoCompare'in ücretsiz katmanı kalktı. İkisi de işe yaramaz.
- **Gereksinimler:** numpy, pandas, requests, numba.

### İş akışları (`.github/workflows/`)

**`tara.yml` (main dalı):** Canlı tarama.
- GitHub cron `5 * * * *` ve `workflow_dispatch` ile çalışır.
- Ayrıca her saat ~:10'da `zamanli=true` ile gelen bir dış tetikleyici var. Kaynağını doğrulamadım.
- `kapi.py`: Yeni bir 4S mum kapanmadıysa taramayı atlar (çalışma ~10 sn'de biter). Yani gerçek tarama 4 saatte bir yapılır: UTC 00, 04, 08, 12, 16, 20 kapanışlarından sonra.
- **Elle başlatma** (zamanli boş) = her zaman tam mesaj ve günlük özet.
- `son_calisma.txt` son başarılı taramanın zamanını (ms) tutar. Sonraki çalışma o andan beri kapanan bütün mumlara bakar (en fazla 30 saat geriye). Bot bu dosyayı main'e commit eder. **Sen main'e push ederken önce `git fetch` + `rebase` yap.**

**`olay_db.yml` (main dalı):** Olay veri tabanını haftalık günceller.
- Zaman: Pazar 02:17 UTC (TR 05:17).
- `analiz` dalındaki `olay_db.py` dosyasını çalıştırır (`DELIST=1`, kaldırılmış coinler dahil).
- Çıktı `olaylar.csv.gz`, `veri` dalına normal commit ile eklenir; dalın diğer dosyaları (`gunluk.csv.gz`, `spot_islem.csv.gz`) korunur. (22.11.2026'ya kadar orphan + force push yapıyordu ve ilk çalışmada bu iki dosyayı silmişti; düzeltildi, dosyalar geri yüklendi.)

**`analiz.yml` (analiz dalı):**
- `analiz` dalına her push'ta çalışır. Tek seferlik analizler için.
- `- run: python <betik>.py` satırı her analizde değiştirilir.
- "veri dalına ekle" adımı çıktıyı `veri` dalına ekler (orphan değil, mevcut dosyalar korunur).
- Zaman aşımı 180 dk.
- Çıktıları okumak için: `gh run view <id> --log`. Betiklerde başlangıç ve bitişi `=====X=====` işaretleriyle yazdırıp `sed` ile kesmek pratik.

---

## 3. CANLI TARAMA: `sinyal_tarama.py` (main)

Taranan coinler: Binance'te işlem gören bütün spot USDT coinleri. Hariç tutulanlar:
- stabil coinler
- UP/DOWN/BULL/BEAR kaldıraç tokenları
- hisse/ETF/endeks tokenları (adı B ile biten yeni tokenlar; `KEEP` listesindekiler istisna)
- BTCDOM

Zaman dilimleri ve mum sayıları: 4S (1500), 1G (1000), 1H (400). Önce BTC ve ETH yüklenir.

**3.1 LRC sinyalleri (`scan_coin`):**
- Uzunluklar: 4S → LRC300, 1G → LRC300, 1H → LRC75 ve LRC100 (30.11.2026 Ozan onayı; önceden LRC150/LRC100. Test: haftalık LONG + E kuralı LRC75 +50,1 / işlem başı +%9,1, LRC100 +37,1 / +%9,8, LRC150 +9,4 / +%3,6 ≈ taban). Haftalık mesajda LRC uzunluğu parantez içinde yazılır.
- Kesişmenin rengi sınıflandırmada önemsiz. Sınıf (`sinif`, K=2):
  - **LONG:** İki bant da son 2 mumda yukarı yönlü + mavi > kırmızı + kapanış iki bandın da üstünde.
  - **SHORT:** Bunun tersi.
- Kesişme mumunda koşul sağlanmazsa **TAKİP** başlar. Koşul en fazla 30 (4S), 10 (1G) ya da 4 (1H) mum içinde sağlanırsa "TAKİP→LONG/SHORT" olarak bildirilir.
- LONG sinyallerine bilgi etiketleri eklenir:
  - **HEPSİ UYUMLU**: kendi zaman diliminde TSI yeşil + üst zaman diliminde TSI yeşil (4S→G, G→H) + kapanış SAR ortalamasının üstünde. Biri eksikse "uyum x/3 (eksik: …)".
  - 4S'te ayrıca **"BTC uyumlu / uyumsuz"**: BTC 4S'te TSI yeşil + fiyat SAR ortalamasının üstünde.
- **SAR birleşme:** Parabolic = Moderate = Fast aynı mumda. Son 20 mumda birleşme olmadıysa bildirilir.
- Geçmiş ölçüm: sinyallerden 1/3/7 gün sonraki getiri, aynı koşullardaki rastgele mumlarla karşılaştırılır. Sadece bilgi amaçlı.

**3.2 KAĞIT TAKİP (sanal işlem, kaldıraçsız, Ozan onayı 16.11.2026):**
- Giriş: Günlük LRC300 LONG koşulu (kesişmeden sonra en fazla 10 gün içinde) + o gün HEPSİ UYUMLU. Giriş günlük kapanıştan.
- +%30'a kadar stop: girişteki günlük SAR ortalaması.
- +%30 görüldükten sonra 4S'e geçilir. Çıkış: 4S TSI kırmızı **ve** 4S kapanış 4S SAR ortalamasının altında.
- En fazla 120 gün. Durum dosyası yok, her çalışmada geçmişten yeniden hesaplanır.
- **Bu bölüm S3b'dir. Buradan gelen girişler 5x ile açılmaz** (2022'de tasfiye, bkz. 5. bölüm).

**3.3 DİP uyarıları (4S, sanal, Ozan onayı 20.11.2026):** Stop −%10, hedef +%20, en fazla 24 mum (4 gün).
- **DİP DÖNÜŞ:** 4S TSI kırmızıdan yeşile döner + TSI < −0,5 + son 4 mumdaki en düşük TSI < −0,8 + kapanış 4S SAR ortalamasının üstünde + son 3 mumda turuncu kesişme yok. Testte n=58, PF 2,18.
- **DİP KESİŞME:** LRC300 turuncu kesişme + son 4 mumdaki en düşük TSI < −0,8. Testte n=7, çok az örnek.

**3.4 OLAY KURALLARI (sanal, kaldıraçsız, Ozan onayı 21.11.2026):** Kod `olay_takip` ve `ok_satirlari`, sabitler `OK_KURAL` içinde.
- **GÜNLÜK OLAY:**
  - Koşullar: Günlük LRC 20/50/100/300 turuncu kesişme mumu + hacim oranı < 0,7 + BTC günlükte UYUMSUZ + kapanış günlük SAR ortalamasının en fazla %5 altında.
  - Hacim oranı = son 5 mumun ortalama USDT hacmi ÷ ondan önceki 60 mumun medyanı.
  - BTC uyumsuz = BTC günlük TSI kırmızı ya da kapanış SAR ortalamasının altında.
  - Sanal işlem: −%30 / +%30 / 90 gün.
  - Testte önce +%30 %64, önce −%30 %31.
  - LRC20, 2023 sonrasında negatif çıkmıştı (net −0,10), Ozan'ın isteğiyle dahil edildi.
- **HAFTALIK OLAY:**
  - Koşullar: Haftalık LRC 10/20/50/100 turuncu kesişme + haftalık TSI son 3 mumda yeşile dönmüş + coin en az 64 haftalık + son 20 haftada en yüksek kapanış ÷ en düşük kapanış ≤ 2.
  - Sanal işlem: −%50 / +%50 / 52 hafta.
  - Testte önce +%50 %76, önce −%50 %19.
- Aynı mumda hem stop hem hedef görülürse STOP sayılır.
- Kod, veri tabanındaki olaylarla birebir eşleşecek şekilde doğrulandı: günlükte son 3 ayda 9/9.

**3.5 BOĞA ÖNCESİ KESİŞME (haftalık, spot için bilgi, Ozan onayı 22.11.2026):** Kod `bo_takip` ve `bo_satirlari`, sabitler `BO_LENS`, `BO_HAFTA`.
- **YENİ:** Haftalık LRC 50/75/100/150/200/250/300 turuncu kesişme mumu bu pencerede kapandı.
- **TSI YEŞİL:** Son 26 haftada bu uzunluklardan turuncu kesişmesi olan (sonrasında aynı uzunlukta yeşil kesişme olmayan) coinde haftalık TSI bu pencerede kırmızıdan yeşile döndü.
- Her satırda: aktif LRC uzunlukları, kesişmeden bu yana değişim, fiyatın son 2 yılın en düşüğüne oranı. Günlük özette aktif liste sayısı (22.11.2026 itibarıyla ~374 coin).
- Sanal işlem yok, giriş/çıkış kuralı yok; sadece tespit ve takip. Dayanağı 5. bölümdeki boğa öncesi bulgular: kesişme dönemi gösteriyor, coini seçmiyor.

**3.6 Mesaj kuralları:**
- Zamanlanmış çalışmada mesaj sadece yeni sinyal veya olay varsa gider: `if not sig and not kt_olay and not dip_ev and not ok_olay and not bo_ev and not DAILY`.
- UTC gününün ilk çalışmasında (DAILY) "çalışıyorum" mesajı, ölçüm sonuçları ve açık sanal işlem listeleri gönderilir.

**Uludağ haftalık LRC kanalı + ilk SAR (Ozan onayı 23.11.2026, sadece BİLGİ):**
- Kanal: haftalık kapanış, uzunluk 300, ±2 standart sapma doğrusal regresyon kanalı (Uludağ göstergesindeki `2, 2 … 300, 300` girdileri). Kalibrasyon: ons altın orta 4200 / alt ≈3257 = Uludağ'ın 4200 / 3250'si. 300 haftadan kısa geçmişte Uludağ'ın göstergesi bant çizmiyor (SUI örneği), taramada "veri yetersiz".
- Her sinyal satırına kanal konumu Uludağ'ın yorumuyla eklenir: ÜSTTE "çok düşer", ALTTA "çok çıkar", İÇİNDE "oyalama". Altına ilk SAR satırı gelir: G/H/AY/3A/6A için 6 SAR'ın (AK SAR ayarları) şu anki mum değerlerinden fiyatın hemen altındaki (destek) ve üstündeki (direnç); (y) = yana atıyor.
- Yeni bölüm "ULUDAG HAFTALIK LRC KANALI": hafta kapanışında banda üstten çıkış, alta iniş, medyan kesişmesi ve SAR-kanal birleşmesi (haftalık SAR çizgisinin alt bant / medyan / üst bant çizgisini SAR yön değiştirmeden kesmesi).
- Bizim test (analiz, kanal300.py, günlük 300): bant üstü sonraki aylarda daha zayıf; bant altı 6 ayda tepki verdi (2023-26 1,07x, bant içi 0,75x) ama 2022 ayısında çalışmadı (0,47x) ve 1 yılda avantaj yok. Mesajlara bu yorum yazılmaz, sadece Uludağ'ınki.
- Doğrulanmadı: Uludağ tablosundaki AY ve 6A SAR değerleri (SUI) bizim hesapla tutmadı, 3A birebir tuttu. 6A mumları Ocak/Temmuz başlangıçlı.

**Turuncu yakın / LRC298 (Ozan onayı 23.11.2026, BİLGİ):** Uludağ: "298'de kesişme varsa büyük ihtimalle 300'de de olur." 4S ve G'de LRC298 turuncu kesişti ama LRC300 henüz kesişmediyse "TURUNCU YAKIN" satırı gelir (bantlar yukarı mı bilgisiyle). Test (analiz, lrc298.py, G): %88'inde 300 geldi, ortalama 2 gün sonra, arada fiyat ~1,00x. "%20 düzeltme sonrası iki bant yukarı dönünce" uyarısı ortalama 39 gün önce geliyor (%94 doğru) ama o andan kesişmeye fiyat ortalama 1,01x.

**Boğa öncesi kesişme uzunlukları (Ozan onayı 23.11.2026):** 50/75/100/150 (200/250/300 çıkarıldı). Uludağ: haftalık/aylık kesişmede 200 altı, günlükte 300 ve yakını. Test (analiz, hafta_ay_lrc.py): haftalık LRC200 kesişmeleri 52 haftada 0,34x (taban 0,66x); 200-300'ün kısa uzunluklarla örtüşmeyen kesişmeleri (n=138) 0,36x / 104 haftada 0,24x. 2021 boğası öncesinde bu uzunluklarda kesişme yok (veri yetmiyor).

**Aylık kesişme (Ozan onayı 23.11.2026, BİLGİ, spot):** Aylık LRC 10/20/50/75 turuncu kesişmesi; aylık mum kapanınca YENİ satırı, günlük mesajda son 6 ayın aktif listesi. Test: AY LRC20 12 ay ortanca her dönemde tabandan iyi; 2019-20 boğa öncesi AY LRC10 kesişmesi olanların %23'ü 100x (tüm coinler %15, az örnek). Ekim 2026 kapanışında 91 coinde aylık kesişme oldu.

**Teknik not (Pine `ta.sar` uyumu):** `pine_sar`, Pine'ın davranışını birebir kopyalıyor. Yön değiştirme kontrolü, SAR son 2 mumun tepesine ya da dibine itilmeden önceki ham değer üzerinden yapılıyor. Bu yüzden canlı (kapanmamış) mumda görülen bir "yana atma" mum kapanınca kaybolabiliyor. Tarama sadece kapanmış mumlara bakar.

**Taramayı kendin çalıştırmak (yerelde ya da Actions'ta):**
```
git clone https://github.com/ZANcar/sinyal-tarama && cd sinyal-tarama
pip install -r requirements.txt
python sinyal_tarama.py          # TG_TOKEN/TG_CHAT yoksa sadece ekrana yazar
```
- Yerelde çalıştırırsan `son_calisma.txt` güncellenir. Bunu **main'e commit etme**, yoksa canlı taramanın penceresi kayar.
- Belirli bir pencereye bakmak için betikte `WINDOW_HOURS` değerini değiştir (sadece kendi kopyanda).
- Canlıyı elle tetiklemek için: `gh workflow run tara.yml --ref main`. Elle tetiklemede Telegram'a tam mesaj gider.

---

## 4. ARAŞTIRMA ALTYAPISI (`analiz` dalı ve `veri` dalı)

**Ana veri dosyaları (`veri` dalı):**
- **`gunluk.csv.gz`** (`veri_dok.py` ile üretilir): 600 coinin (kaldırılanlar dahil) bütün günlük OHLC verisi, 890 bin satır.
  - Binance temel alınır. Daha eski kısım Gate veya KuCoin'den eklenir. Ekleme şartı: ilk ortak günde fiyat oranı 0,7–1,3 arasında olmalı (farklı token koruması).
  - Sütunlar: tarih, high, low, close, kaynak, sym.
  - 2020 öncesi verisi olan coin sayısı sadece 113. 2017 boğası pratikte test edilemiyor.
  - **Bütün yeni analizleri bu dosya üzerinde yerelde yap.** Haftalık için `resample('W-MON', label='left', closed='left')`, aylık için `'MS'`.
- **`olaylar.csv.gz`** (`olay_db.py` ile üretilir, haftalık güncellenir): 2017–2026 arası bütün kesişmeler.
  - Zaman dilimleri ve uzunluklar: 4S (300/100/50), 1G (300/100/50/20), 1H (100/50/20/10), 1A (20/10). Toplam ~27 bin kesişme ve 268 bin rastgele an (`yon='R'`).
  - Her kayıtta 22 özellik: tsi, tsi_yesil, tsi_don3, ust_tsi, sar_ust, sar_mes, hacim, sikisma, yas, btc_uyum, mesafe, egim, ret10, dus60/yuk60 vb.
  - Sonuçlar: mx/mn/ret (3 ufuk), t_max, mn_once.
  - `zaman` = mumun **açılış** zamanı. Okurken tarih `format='mixed'` ile ayrıştırılmalı.
- **`spot_islem.csv.gz`** (`analiz_spot.py`): Haftalık ve aylık turuncu kesişmelerde, 10 LRC uzunluğunda, 10 farklı spot çıkış stratejisinin sonuçları.

**Önemli tuzaklar:**
- İğneler sahte dev katlar üretir. Katları kapanış fiyatıyla hesapla.
- Token değişimleri ve yeniden fiyatlamalar sahte 1000x üretir: LUNA (2022 sonrası), APT (Ekim 2022 öncesi Gate verisi), DREP, COCOS, NPXS→PUNDIX, SUSDT (FTM/Sonic), PAX. Bunları ayıkla.
- Gate'te aynı sembol farklı bir token olabilir (örnek: BIFI).
- Sonucu henüz belli olmayan olayları dışarıda bırakırsan "şu an kurala uyan yok" gibi yanlış sonuca varırsın. Bu hata bir kez yapıldı.
- Pandas'ta NaN karşılaştırmaları False döner. Filtrelerde buna dikkat et.

---

## 5. ŞİMDİYE KADARKİ BULGULAR (test edilmiş)

**Kısa vade ve kaldıraç:**
- 4S HEPSİ UYUMLU + BTC uyumlu sinyalleri, 5x portföy simülasyonunda: 100 → 176$, en büyük düşüş %14, 26 işlem. 5x için uygun.
- **Rastgele giriş kontrolü (22.11.2026, `analiz_rastgele.py`, 2018–2026, aynı çıkış, aynı ay rastgele, 30 tekrar):**
  - **S1** (4S LONG + HEPSİ UYUMLU + BTC uyumlu; stop 4S SAR ort, hedef +%20, 4 gün): n=59, işlem başı +%5,4, kasa 100 → 257$, en büyük düşüş %17, tasfiye yok. 2018–20 hariç her dönemde rastgeleyi geçiyor (o dönemde n=4, karar için yetersiz). Dönem başına n küçük (2018–20: 4, 2020–21: 9, 2022: 3, 2023–24: 15, 2024–26: 28).
  - **S3b** (G LONG + HEPSİ UYUMLU = KAĞIT TAKİP kuralı): avantaj sadece 2024–26'da (kuralın seçildiği dönem). 2022 ayısında rastgeleden kötü (−%13,2'ye karşı −%6,9), 2023–24'te farksız.
  - **5x ile S3b ve S1+S3b: 8 pozisyonda 20.11.2022'de TASFİYE** (S1+S3b 100 → 1,2$). 6 pozisyonda tasfiye yok ama en büyük düşüş S3b %97, S1+S3b %80. S3b sadece kaldıraçsız kullanılır.
  - Eski "2025 sonrası 100 → 339$, tasfiye yok" sonucu kuralın seçildiği döneme bağlıydı, silindi.
- **Pozisyon büyüklüğü, 2018–2026 (analiz_s1filtre.py, 22.11.2026):**
  - S1 tek başına: sabit teminatla kâr ve düşüş doğrusal büyüyor, hiçbirinde tasfiye yok (5$: 179$/%8, 10$: 257$/%17, 15$: 336$/%25, 20$: 414$/%33). Risk modu %3: 249$/%10, yani 10$ ile aynı kâr, yarı düşüş. Pozisyon küçültmek kârı azaltıyor (Ozan haklıydı), ama "sabit 10$ en iyisi" genel olarak doğru değil; risk modu düşüşü belirgin azaltıyor.
  - S3b veya S1+S3b 5x ile: sabit 10$ ve üstü 2022'de tasfiye ya da sıfıra yakın. Sadece risk modu ayakta kalıyor (S1+S3b, 8 poz, risk %3: 396$/%42; risk %2: 272$/%30). S3b yine de kaldıraçla önerilmez.
- **S1'de filtre gerekli mi (2018–2026, aynı çıkış, aynı ay rastgele tabanı):**
  - S1 tam (LONG + SAR ort üstü + 4S/G TSI yeşil + BTC uyumlu): n=59, işlem başı +%5,4, %59 kazanan.
  - BTC şartı olmadan: n=117, +%1,7, %45 kazanan; çoğu dönemde rastgeleden farksız (sadece 2024–26'da üstün).
  - Filtresiz (LONG + SAR ort üstü): n=255, +%1,4, %38 kazanan; 2020–21 boğa ve 2022 ayıda rastgeleyi geçiyor, 2023–24'te geçmiyor.
  - Sonuç: işlem başı kaliteyi asıl **BTC uyumlu şartı** getiriyor; TSI şartı tek başına az katkı. Filtresiz sistem çok işlemle benzer toplam kasaya (266$) ulaşıyor ama işlem başı getiri komisyon dışı maliyetlere (kayma) çok duyarlı.
- Haftalık takip sistemi 5x ile 2024 başından başlatılınca tasfiye oluyor. Bu sistem sadece kaldıraçsız kullanılmalı.
- Kesişme çoğunlukla yön değil, hareket habercisi. Yeşil kesişmeler de turuncular kadar yükselişle sonuçlanıyor.

**Dev yükseliş (100x) araştırması:**
- Aylık, 3 aylık ve haftalık kısa LRC, sıkışma ve radar testleri iki döngüde tutarlı avantaj göstermedi.
- Olay veri tabanındaki 22 özellikten hiçbiri günlük 3x+ ya da haftalık 5x+ hareketleri ayırmıyor. Kurala uyanlarda da uymayanlarda da 3x+ oranı %7,3.
- Dev hareketler 2020–21 boğasında ve genç coinlerde yoğunlaşıyor.
- **TUT örneği** (günlük LRC300 turuncu, 4 Ağustos 2026, 5 günde 14x): Kesişme hareketin içinde geldi (hacim 7,5 kat, 10 günde +%40). Bütün geçmişte aynı profilde 53 kesişme var, sadece TUT 2x yaptı. %51'inde önce −%30 geldi. Tekrarlanabilir bir düzen değil.

**Boğa öncesi kesişmeler (2019–2020 → 2021 boğası), kazananlardan geriye bakarak:**
- 182 coinin 118'i 20x, 26'sı 100x üstü yaptı. Neredeyse her şey yükseldi.
- 100x+ kazananlarda haftalık turuncu kesişmeler dibin 1,2–3 katı fiyatta oluştu. Sonrasında fiyat bir kez daha %30–60 düştü, ardından boğa geldi. Örnekler: DOGE H100 Ocak 2020; MANA H100 dipten 3 gün önce; LRC H75 Ocak 2020 (dibin 1,18 katı); REQ H75; TFUEL H30.
- Kesişmede almak ile rastgele haftada almak (2019–2020):
  - Kat açısından fark küçük: rastgele 13x, günlük LRC20–50 16–20x, haftalık LRC100 12x.
  - **Risk açısından fark büyük:** Haftalık LRC100'de alınca −%40 ara düşüş görme oranı %21, rastgelede %44. Günlük LRC50'de %23.
- **Kesişme 100x yapacak coini seçmiyor.** En az 2 yıllık geçmişi olan 52 coinde, boğa öncesi haftalık LRC75/100 kesişme oranları: 20x altı kalanlarda %75, 100x+ yapanlarda %58. En büyük kazananlar çoğunlukla genç coinlerdi, onlarda uzun LRC hesaplanamıyor.
- **Kesişme yoğunluğu dönem göstergesi gibi çalışıyor.** Haftalık LRC50–100 turuncu kesişme olan coin oranı:
  - Toplanma dönemi (2019 Q2 – 2020 Q2): %20–66
  - Boğa (2020 Q3 – 2021): %0–6
  - Ayı dibi (2022 Q4 – 2023): %31–58
  - **2026 Q2–Q4: %38 / %53 / %33**
  - Karşı örnek: 2023'teki yüksek yoğunluktan sonra genel bir altcoin boğası gelmedi.
- Spot çıkış testinde "yarısını 3x'te sat, kalanını 2x görüldükten sonra haftalık TSI kırmızı + SAR altında sat" stratejisi çoğu uzunlukta "1 yıl tut"tan iyi. Haftalık LRC20 ve LRC200 spot için kötü.
- Son 26 haftada haftalık turuncu kesişme (LRC50–300) olan **286 coin** var. Çok uzunlukta aynı anda kesişenler: LSK, KAIA, AR, CTSI, CRV, MASK, ANKR, ICP, PUNDIX, VET, COTI, GRT. Bunlar öneri değil, aday listesi.

---

## 6. AÇIK İŞLER VE BEKLEYENLER

1. **Yapıldı (22.11.2026):** "Boğa öncesi kesişme" bölümü taramaya eklendi (bkz. 3.5).
2. **Ozan "bekletelim, tekrar konuşalım" dedi:** Günlük olay işlemlerinde erken çıkış testi ("10. günde −%15'in altındaysa çık"). Veriye göre 10–30 günde −%15/−%25'e düşen işlemlerin %70–80'i stopla bitiyor. Ozan açmadan başlama.
3. **Kapandı:** ARK kağıt kontrolü STOP (20.11.2026, −%5,8). Kayda göre BTC 4S uyumsuzdu; tek örnek.
6. **Yapıldı (22.11.2026):** S1 filtre testi ve pozisyon büyüklüğü testi, sonuçlar 5. bölümde.
4. Ertelenmiş fikirler:
   - Pompa kesişmelerini ayırma testi (RLC örneği)
   - Aylık kesişme sayımını göstergeye eklemek
   - Haftalık LRC100 takip sistemini taramaya eklemek (sadece kaldıraçsız notuyla)

   Hepsi onay gerektirir.
5. **Bilinen veri sınırı:** Gate ve KuCoin geçmişi 2018 öncesine pek uzanmıyor. Daha eski veri için yeni bir kaynak bulunursa (Ozan TradingView'u sormuştu, API'si yok), boğa öncesi analiz 2017 döngüsüyle tekrar edilmeli.

---

## 7. ÇALIŞMA TARZI

- Ozan yeni bir örnek (ekran görüntüsü) getirdiğinde:
  1. Önce görseldeki bilgiyi veriyle doğrula.
  2. Aynı durumu `gunluk.csv.gz` ve `olaylar.csv.gz` üzerinde **bütün geçmişte** ara.
  3. Rastgele tabanla ve anlamlı dönemlerle karşılaştır.
  4. Sonucu sayılarla, kısa ve net söyle. Örnek bir istisnaysa bunu açıkça söyle.
- Cevaplar telefondan okunacak: kısa paragraflar, gerekirse küçük bir tablo, en sonda tek bir net öneri ve onay sorusu.
- Uzun listeleri .txt dosyası olarak ver.
- Yanıldığında kabul et ve düzelt. Ozan haklı çıktığında bunu açıkça söyle.
