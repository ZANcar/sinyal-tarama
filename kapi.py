# Kapi: yeni bir 4 saatlik mum kapandi mi? Kapanmadiysa tarama yapilmaz, calisma 10-15 sn'de biter.
import os, time
H = 4 * 3600 * 1000
now = int(time.time() * 1000)
b = now // H * H                      # en son 4 saatlik mum kapanis zamani
try:
    son = int(open('son_calisma.txt').read().strip())
except Exception:
    son = None
manuel = os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch' and os.environ.get('ZAMANLI') != 'true'   # zamanli=true: dis zamanlayicidan gelen normal calisma
run = manuel or son is None or b > son
print('manuel' if manuel else f'son={son} son_mum_kapanisi={b} -> {"tara" if run else "yeni mum yok, atla"}')
with open(os.environ.get('GITHUB_OUTPUT', os.devnull), 'a') as f:
    f.write(f"run={'true' if run else 'false'}\n")
