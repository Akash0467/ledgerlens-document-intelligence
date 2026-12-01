"""Optional browser smoke test and actual UI recording.
Install playwright and its Chromium/ffmpeg separately; backend tests do not need them.
"""
import os,sys,json,time,socket,tempfile,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
def main():
    shots=ROOT/'tmp/browser-screenshots';shots.mkdir(parents=True,exist_ok=True)
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix='ledgerlens-browser-') as td:
        env={**os.environ,'DATA_DIR':td,'APP_PASSWORD':'demo-change-me','START_WORKER':'1','EXTRACTION_MODE':'local'}
        log=(ROOT/'evaluation/browser-server.log').open('w')
        server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
        try:
            import httpx
            for _ in range(100):
                try:
                    if httpx.get(f'http://127.0.0.1:{port}/api/health',trust_env=False).status_code==200:break
                except httpx.TransportError:pass
                time.sleep(.2)
            with sync_playwright() as p:
                kwargs={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage','--single-process','--no-zygote','--no-proxy-server']}
                if os.getenv('BROWSER_EXECUTABLE'):kwargs['executable_path']=os.getenv('BROWSER_EXECUTABLE')
                browser=p.chromium.launch(**kwargs)
                ckwargs={'viewport':{'width':1440,'height':1040},'device_scale_factor':1}
                if os.getenv('RECORD_VIDEO')=='1':ckwargs.update(record_video_dir=str(ROOT/'docs/recording'),record_video_size={'width':1440,'height':1040})
                context=browser.new_context(**ckwargs);page=context.new_page();errors=[]
                page.on('pageerror',lambda err:errors.append(str(err)))
                page.goto(f'http://127.0.0.1:{port}/')
                expect(page.get_by_role('heading',name='Welcome back')).to_be_visible()
                page.screenshot(path=str(shots/'login.png'))
                page.wait_for_timeout(1500)
                page.get_by_label('Workspace password').fill('demo-change-me')
                page.get_by_role('button',name='Sign in to workspace').click()
                expect(page.get_by_role('heading',name='Document overview.')).to_be_visible()
                page.wait_for_timeout(1500)
                names=['01-digital-invoice.pdf','02-scanned-invoice.png','03-photo-invoice.jpg','04-multipage-invoices.tiff','07-multiple-sheets.xlsx','08-legacy-invoice.xls','09-invoice.csv','10-incorrect-total.pdf','11-missing-fields.pdf','13-corrupted.pdf','15-duplicate-original.pdf','16-duplicate-copy.xlsx']
                page.locator('input[type=file]').set_input_files([str(ROOT/'samples'/n) for n in names])
                for _ in range(100):
                    resp=page.request.get(f'http://127.0.0.1:{port}/api/stats').json()
                    if resp.get('total')==len(names) and not resp.get('queued',0) and not resp.get('processing',0):break
                    page.wait_for_timeout(400)
                else:raise AssertionError('Background processing did not finish')
                page.wait_for_timeout(3000)
                page.screenshot(path=str(shots/'dashboard.png'),full_page=True)
                # Review a deliberately inconsistent invoice; demonstrate audited correction.
                page.get_by_role('button',name='Open 10-incorrect-total.pdf',exact=True).click()
                expect(page.get_by_role('dialog',name='Document review')).to_be_visible()
                expect(page.get_by_text('Subtotal + tax does not equal total (tolerance 0.01).',exact=True)).to_be_visible()
                page.wait_for_timeout(2000)
                page.get_by_role('button',name='Source & text',exact=True).click();page.wait_for_timeout(2000)
                page.screenshot(path=str(shots/'source-review.png'),full_page=False)
                page.get_by_role('button',name='Extracted information',exact=True).click()
                page.get_by_label('Invoice 1 total',exact=True).fill('110.00')
                page.get_by_label('Correction note',exact=True).fill('Synthetic demo: reconcile deliberately inconsistent total to 100 subtotal + 10 tax. Real invoices require source confirmation.')
                page.get_by_role('button',name='Save & revalidate',exact=True).click()
                expect(page.get_by_text('Financial checks passed',exact=True)).to_be_visible()
                page.wait_for_timeout(1800)
                page.get_by_role('button',name='Processing history',exact=True).click()
                expect(page.get_by_text('manual correction',exact=True)).to_be_visible();page.wait_for_timeout(2000)
                page.get_by_role('button',name='Close document',exact=True).click()
                # Cross-verification of the same invoice in PDF and Excel.
                page.get_by_label('Select 15-duplicate-original.pdf',exact=True).check()
                page.get_by_label('Select 16-duplicate-copy.xlsx',exact=True).check()
                page.get_by_role('button',name='Compare (2)',exact=True).click()
                expect(page.get_by_role('heading',name='Compare document records')).to_be_visible()
                expect(page.get_by_text('matched',exact=True)).to_be_visible();page.wait_for_timeout(2200)
                page.screenshot(path=str(shots/'comparison.png'))
                page.get_by_role('button',name='Close comparison',exact=True).click()
                # OCR source page.
                page.get_by_role('button',name='Open 02-scanned-invoice.png',exact=True).click()
                page.get_by_role('button',name='Source & text',exact=True).click();page.wait_for_timeout(2200)
                expect(page.locator('.source-columns img')).to_be_visible()
                expect(page.locator('.source-columns pre')).to_contain_text('INV-0002')
                page.get_by_role('button',name='Close document',exact=True).click()
                # Semantic paraphrase search.
                page.get_by_label('Search method',exact=True).select_option('semantic')
                page.get_by_role('textbox',name='Search documents').fill('healthcare bills')
                page.wait_for_timeout(2500)
                expect(page.locator('tbody tr').first).to_be_visible()
                page.get_by_role('textbox',name='Search documents').fill('');page.get_by_label('Search method').select_option('keyword');page.wait_for_timeout(1000)
                # Retry a corrupt input; it should fail explicitly again.
                page.get_by_role('button',name='Open 13-corrupted.pdf',exact=True).click()
                page.get_by_role('button',name='Reprocess file',exact=True).click();page.wait_for_timeout(2000)
                expect(page.get_by_role('dialog').get_by_text('Failed',exact=True)).to_be_visible()
                page.get_by_role('button',name='Close document',exact=True).click()
                # Responsive layout must not overflow the viewport.
                page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(1500)
                overflow=page.evaluate('document.documentElement.scrollWidth > window.innerWidth')
                assert not overflow,'Mobile page has horizontal overflow'
                page.screenshot(path=str(shots/'mobile.png'),full_page=True)
                page.set_viewport_size({'width':1440,'height':1040});page.wait_for_timeout(1500)
                assert not errors,errors
                path=page.video.path() if page.video else None
                context.close();browser.close()
                (ROOT/'evaluation/browser-report.json').write_text(json.dumps({'passed':True,'page_errors':errors,'mobile_horizontal_overflow':overflow,
                  'checks':['login','batch upload','background progress','real OCR source','validation error','audited correction','cross PDF/Excel verification','semantic search','failed-job retry','mobile viewport'],
                  'video':str(path) if path else None},indent=2))
                print('Browser checks passed. Recording:',path)
        finally:
            server.terminate()
            try:server.wait(timeout=8)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            log.close()
if __name__=='__main__':main()
