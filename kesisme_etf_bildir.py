# ANALIZ/BILGI: onceki duruma gore YENI kesisme varsa Telegram'a yazar. Durum: kesisme_etf_durum.json (veri dali)
import json, os, sys, requests
olay = json.load(open('kesisme_etf_olaylar.json'))
simdi = {(o['sinyal'], o['tf'], o['tarih'], o['tur']) for o in olay['olaylar']}
if not os.path.exists('kesisme_etf_durum.json'):
    json.dump({'gorulen': sorted(simdi)}, open('kesisme_etf_durum.json', 'w'))
    print('ilk calisma: durum yazildi, bildirim yok'); sys.exit(0)
eski = {tuple(x) for x in json.load(open('kesisme_etf_durum.json'))['gorulen']}
yeni = sorted(simdi - eski)
if yeni:
    satirlar = [f"{s} {tf} {t} {k}" for s, tf, t, k in yeni]
    msg = "UVXY/SVXY yeni kesisme (bilgi, emir yok)\nVIX son: %s %.2f\n" % tuple(olay['vix_son']) + "\n".join(satirlar)
    tok, chat = os.environ.get('TG_TOKEN'), os.environ.get('TG_CHAT')
    if tok and chat:
        r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={'chat_id': chat, 'text': msg}, timeout=30)
        print('telegram', r.status_code)
    else:
        print('TG anahtari yok, mesaj ekrana:'); print(msg)
else:
    print('yeni kesisme yok')
json.dump({'gorulen': sorted(simdi | eski)}, open('kesisme_etf_durum.json', 'w'))
