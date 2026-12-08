import asyncio,subprocess,sys,time,json,base64,zipfile,io,os
from playwright.async_api import async_playwright
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8775'],cwd='/tmp/omapex',stdout=open('/tmp/srvW.log','w'),stderr=subprocess.STDOUT)
    time.sleep(1)
    ok=[]
    try:
        async with async_playwright() as p:
            b=await p.firefox.launch(); pg=await b.new_page(viewport={'width':420,'height':900})
            errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)[:200]))
            pg.on('dialog',lambda d: asyncio.ensure_future(d.accept()))
            await pg.add_init_script("window.OmSave={save:(n,m,b)=>{window.__saved={name:n,mime:m,b64:b}},print:()=>{window.__printed=1}};")
            await pg.goto('http://localhost:8775/index.html',wait_until='domcontentloaded'); await pg.wait_for_timeout(3500)
            if await pg.locator('text=أنا أول مرة وهعمل حساب مدير').count():
                await pg.click('text=أنا أول مرة وهعمل حساب مدير'); await pg.wait_for_timeout(900)
            if await pg.locator('#lu').count():
                await pg.fill('#lu','tester'); await pg.fill('#lp','pass1234'); await pg.fill('#lp2','pass1234')
                await pg.click('text=إنشاء وفتح البرنامج'); await pg.wait_for_timeout(2200)
            for t in ['حفظت الكود','تمام']:
                if await pg.locator('text='+t).count(): await pg.click('text='+t); await pg.wait_for_timeout(400)
            loaded=await pg.evaluate('''async()=>{try{const t=await (await fetch('/_gate_pack.json')).text();const j=JSON.parse(t);
              await putFile('private_pack',new Blob([t],{type:'application/json'}));privApply(j);const l=document.getElementById('lock');if(l)l.remove();
              return 'loaded '+Object.keys(PRDOCS).join(',')}catch(e){return 'ERR '+e.message}}''')
            print('pack:',loaded,flush=True); await pg.wait_for_timeout(1500)
            if await pg.locator('#rgo').count(): await pg.click('#rgo'); await pg.wait_for_timeout(1200)
            print('pack loaded:', await pg.evaluate("()=>(typeof PRDOCS!=='undefined'&&PRDOCS)?Object.keys(PRDOCS):null"),flush=True)
            # make a request with two items, then issue the technical offer
            setup=await pg.evaluate("""()=>{try{
              const r={id:'gate-1',no:'GATE-1',client:'Gate Client',subject:'Gate subject',items:[
                {id:'i1',no:'1',desc:'PNEUMATIC CYLINDER 200*450 REXROTH',qty:2,pn:'R480174673'},
                {id:'i2',no:'2',desc:'PNEUMATIC CYLINDER 63*150 REXROTH',qty:3,pn:'R480604334'}],quotes:[],company:'platform',lang:'en',tech:{},meta:{}};
              S.rfqs=[r];S.cur=r.id;save();render();return 'ok'}catch(e){return 'ERR '+e.message}}""")
            print('setup:',setup,flush=True)
            res=await pg.evaluate("""async()=>{try{await issueTech();await new Promise(r=>setTimeout(r,2500));return {saved:window.__saved?{name:window.__saved.name,mime:window.__saved.mime,len:(window.__saved.b64||'').length}:null}}catch(e){return {err:String(e&&e.message||e)}}}""")
            print('issueTech:',json.dumps(res,ensure_ascii=False)[:300],flush=True)
            if res.get('saved'):
                b64=await pg.evaluate("()=>window.__saved.b64")
                raw=base64.b64decode(b64)
                open('/tmp/gate/word.docx','wb').write(raw)
                z=zipfile.ZipFile(io.BytesIO(raw))
                doc=z.read('word/document.xml').decode('utf-8','replace')
                print('docx bytes:',len(raw),'parts:',len(z.namelist()),flush=True)
                print('has document.xml:','word/document.xml' in z.namelist(),flush=True)
                print('contains client:', 'Gate Client' in doc, '| contains item text:', 'PNEUMATIC CYLINDER 200*450' in doc, '| unresolved @@tokens:', doc.count('@@'),flush=True)
            print('page errors:',errs[:2],flush=True)
            good = bool(res.get('saved')) and res['saved']['name'].endswith('.docx') \
                and 'wordprocessingml' in res['saved']['mime'] and len(raw) > 20000 \
                and ('word/document.xml' in z.namelist()) and ('Gate Client' in doc) \
                and (doc.count('@@') == 0) and not errs
            print('WORD PATH (JS side):', 'PASS' if good else 'FAIL', flush=True)
            await b.close()
            sys.exit(0 if good else 1)
    finally:
        srv.terminate()
asyncio.run(main())
