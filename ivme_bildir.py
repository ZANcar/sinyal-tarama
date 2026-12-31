# BILDIRIM (emir yok): ivme_dip_tarama.txt icerigini Telegram'a gonderir. TG_TOKEN/TG_CHAT GitHub Secrets'tan gelir.
import os, sys, requests
tok, chat = os.environ.get('TG_TOKEN'), os.environ.get('TG_CHAT')
if not tok or not chat:
    print('TG anahtari yok, mesaj gonderilmedi'); sys.exit(0)
if not os.path.exists('ivme_dip_tarama.txt'):
    print('ivme_dip_tarama.txt yok'); sys.exit(0)
text = open('ivme_dip_tarama.txt', encoding='utf-8').read()
parts, chunk = [], ''
for line in text.split('\n'):
    if len(chunk) + len(line) + 1 > 3500:
        parts.append(chunk); chunk = ''
    chunk += line + '\n'
parts.append(chunk)
for p in parts:
    r = requests.post(f'https://api.telegram.org/bot{tok.strip()}/sendMessage', data={'chat_id': chat.strip(), 'text': p}, timeout=30)
    print('Telegram', r.status_code)
