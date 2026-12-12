# Apply translation and image-download routes to the Android Python server.
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text(encoding='utf-8')
if "u.path=='/api/image'" not in s:
    marker = "        if u.path=='/api/export.csv':"
    block = r'''        if u.path=='/api/image':
            target=(q.get('url') or [''])[0]
            if not target or not valid_public_url(target): return self.send_data(400,{'error':'نشانی تصویر معتبر نیست'})
            try:
                req=urllib.request.Request(target,headers={'User-Agent':UA,'Accept':'image/avif,image/webp,image/apng,image/*,*/*;q=0.8'})
                with urllib.request.urlopen(req,timeout=18) as resp:
                    ctype=resp.headers.get('Content-Type','image/jpeg').split(';')[0]
                    if not ctype.startswith('image/'): return self.send_data(415,{'error':'نشانی انتخاب‌شده تصویر نیست'})
                    data=resp.read(8*1024*1024+1)
                if len(data)>8*1024*1024:return self.send_data(413,{'error':'حجم تصویر بیش از حد مجاز است'})
                ext={'image/png':'png','image/webp':'webp','image/gif':'gif'}.get(ctype,'jpg')
                return self.send_data(200,data,ctype,{'Content-Disposition':f'attachment; filename="rasad-news-image.{ext}"'})
            except Exception as e:return self.send_data(502,{'error':'دریافت تصویر ناموفق بود: '+str(e)})
'''
    if marker not in s: raise SystemExit('Could not locate GET route insertion point in Android server.py')
    s=s.replace(marker, block+marker, 1)
if "u.path=='/api/translate'" not in s:
    marker = "        if u.path=='/api/sources':"
    block = r'''        if u.path=='/api/translate':
            source=clean(data.get('text') or '')
            if not source:return self.send_data(400,{'error':'متنی برای ترجمه ارسال نشده است'})
            if len(source)>6000:return self.send_data(413,{'error':'متن خبر برای ترجمه بیش از حد طولانی است'})
            try:
                params=urllib.parse.urlencode({'client':'gtx','sl':'auto','tl':'fa','dt':'t','q':source})
                req=urllib.request.Request('https://translate.googleapis.com/translate_a/single?'+params,headers={'User-Agent':'Mozilla/5.0'})
                with urllib.request.urlopen(req,timeout=20) as resp: payload=json.loads(resp.read().decode('utf-8'))
                translated=''.join(part[0] for part in payload[0] if part and part[0])
                if not translated: raise ValueError('پاسخ ترجمه خالی بود')
                return self.send_data(200,{'translation':translated,'provider':'Google Translate'})
            except Exception as e:return self.send_data(502,{'error':'سرویس ترجمه گوگل در دسترس نیست: '+str(e)})
'''
    if marker not in s: raise SystemExit('Could not locate POST route insertion point in Android server.py')
    s=s.replace(marker, block+marker, 1)
p.write_text(s, encoding='utf-8')
print('Patched', p)
