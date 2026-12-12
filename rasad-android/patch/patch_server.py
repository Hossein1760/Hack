# Apply translation, image-download and report routes to the Android Python server.
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text(encoding='utf-8')
if "u.path=='/api/rasadname.html'" not in s:
    marker_report = "        if u.path=='/api/export.csv':"
    report = r'''        if u.path=='/api/rasadname.html':
            cat=(q.get('category') or [''])[0];hrs=int((q.get('hours') or ['24'])[0]);ids=[x for x in (q.get('sources') or [''])[0].split(',') if x.strip()]
            rows=article_rows(cat,hrs,(q.get('q') or [''])[0],sort='importance',region=(q.get('region') or [''])[0],source_ids=ids,limit=1000)[:15]
            cmap={x['id']:x['name'] for x in CATEGORIES};title='رصدنامه رسانه‌ای'
            if cat:title+=' | '+cmap.get(cat,cat)
            cards=''.join('<article><div class="num">'+str(i+1)+'</div>'+(('<img src="'+html.escape(r.get('image_url') or '',quote=True)+'" alt="تصویر خبر">') if r.get('image_url') else '')+'<h2>'+html.escape(r['title'])+'</h2><p class="meta">'+html.escape(r['source_names'] or '')+' · '+html.escape(r['published_at'] or r['first_seen'])+'</p><p>'+html.escape((r.get('summary') or 'خلاصه‌ای در خوراک خبرگزاری موجود نبود.')[:360])+'</p><a href="'+html.escape(r['link'],quote=True)+'">لینک خبر اصلی</a></article>' for i,r in enumerate(rows))
            period=('تمام خبرهای ذخیره‌شده' if hrs==0 else ('۷ روز اخیر' if hrs==168 else str(hrs)+' ساعت اخیر'))
            doc='<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+html.escape(title)+'</title><style>body{font-family:Tahoma,Arial;max-width:1000px;margin:25px auto;padding:0 18px;line-height:2;background:#f3f6fb;color:#172033}.report h1{text-align:center}.range{text-align:center;color:#526078}article{background:white;border:1px solid #dfe5ef;border-radius:15px;padding:18px;margin:16px 0;overflow:auto;break-inside:avoid}.num{float:right;background:#e8f1ff;border-radius:8px;padding:2px 10px;margin-left:10px}article img{width:210px;max-height:140px;object-fit:cover;float:left;margin:0 0 12px 14px;border-radius:12px}article h2{font-size:18px;line-height:1.9}.meta{color:#65738a;font-size:12px}a{color:#1456a0;text-decoration:none}.foot{text-align:center;color:#65738a;margin:25px}@media print{body{background:white}article{break-inside:avoid}}</style><main class="report"><h1>'+html.escape(title)+'</h1><p class="range">بازه زمانی: '+period+' | تاریخ تهیه: '+datetime.now().astimezone().strftime('%Y-%m-%d %H:%M')+' | تعداد خبرهای مهم: '+str(len(rows))+'</p>'+cards+'<p class="foot">#اتاق_رصد_تبیین</p></main></html>'
            return self.send_data(200,doc,'text/html; charset=utf-8',{'Content-Disposition':'attachment; filename="rasadname.html"'})
'''
    if marker_report not in s: raise SystemExit('Could not locate Rasadname route insertion point')
    s=s.replace(marker_report, report+marker_report, 1)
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
