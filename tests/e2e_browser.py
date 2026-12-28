# Optional browser test: pip install playwright && playwright install chromium; python tests/e2e_browser.py
import os, shutil, subprocess, sys, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shutil.rmtree(os.path.join(ROOT, 'data'), ignore_errors=True)
srv = subprocess.Popen([sys.executable, 'app.py', '8097'], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
time.sleep(1.5)
URL = 'http://localhost:8097/'
SHOTS = os.environ.get('SHOTS', '/tmp/lp_shots'); os.makedirs(SHOTS, exist_ok=True)
errors, results = [], []
def check(name, ok, detail=''):
    results.append(ok); print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' :: ' + detail[:300]))

try:
  with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--no-sandbox'])
    p = b.new_page(viewport={'width': 1280, 'height': 900})
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    p.goto(URL); p.click('[data-act=setup]'); p.wait_for_selector('.spotmap', timeout=120000)
    p.screenshot(path=f'{SHOTS}/1-studio.png', full_page=True)
    def tab(name): p.click(f'#tabs button[data-tab={name}]'); time.sleep(0.3)
    for t in ['alice', 'bilal', 'carla', 'dani']:
        tab('tester'); p.select_option('#testerSel', t); p.click('[data-act=request]'); p.wait_for_selector('text=Receipt sent', timeout=30000)
    tab('tester'); p.select_option('#testerSel', 'alice'); p.screenshot(path=f'{SHOTS}/2-tester-receipt.png', full_page=True)
    tab('studio')
    for t in ['alice', 'bilal', 'carla']:
        p.click(f'[data-act=deliver][data-t={t}]:not([data-sabotage])'); time.sleep(1.2)
    p.click('[data-act=deliver][data-t=dani][data-sabotage]'); time.sleep(1.2)
    for t in ['alice', 'bilal', 'carla', 'dani']:
        tab('tester'); p.select_option('#testerSel', t); p.click('[data-act=open]'); time.sleep(2)
    tab('tester'); p.select_option('#testerSel', 'bilal'); p.wait_for_selector('#copy svg', timeout=20000)
    check('bilal copy opened', p.query_selector('#copy svg') is not None)
    p.screenshot(path=f'{SHOTS}/3-tester-copy.png', full_page=True)
    p.select_option('#testerSel', 'dani'); time.sleep(0.5)
    dani_txt = p.inner_text('#app')
    check('sabotaged delivery shows failure (or dani picked A there)', 'Delivery invalid' in dani_txt or 'My copy' in dani_txt, dani_txt[:200])
    sabotage_failed = 'Delivery invalid' in dani_txt
    p.select_option('#testerSel', 'bilal'); p.click('[data-act=leak]'); p.wait_for_selector('#leakView svg', timeout=20000)
    p.click('[data-act=autoread]'); p.wait_for_selector('[data-act=tojudge]', timeout=20000)
    check('investigation points to bilal', 'Take bilal' in p.inner_text('#app'), p.inner_text('#app')[:300])
    p.screenshot(path=f'{SHOTS}/4-investigate.png', full_page=True)
    p.click('[data-act=tojudge]'); p.click('[data-act=judge]:not([data-refuse])'); p.wait_for_selector('.verdict', timeout=30000)
    check('judge confirms honest leak', 'CONFIRMED' in p.inner_text('.verdict'), p.inner_text('#app')[:400])
    p.screenshot(path=f'{SHOTS}/5-judge-confirmed.png', full_page=True)
    tab('investigate'); p.select_option('#frameSel', 'carla'); p.click('[data-act=frame]'); p.wait_for_selector('#leakView svg', timeout=20000)
    p.click('[data-act=autoread]'); p.wait_for_selector('[data-act=tojudge]', timeout=20000)
    check('fake leak points at carla', 'Take carla' in p.inner_text('#app'))
    p.click('[data-act=tojudge]'); p.click('[data-act=judge]:not([data-refuse])'); p.wait_for_selector('.verdict', timeout=30000)
    check('judge rejects framing', 'REJECTED' in p.inner_text('.verdict'), p.inner_text('#app')[:400])
    p.screenshot(path=f'{SHOTS}/6-judge-rejected.png', full_page=True)
    if sabotage_failed:
        p.select_option('#evTester', 'dani'); p.click('[data-act=evidence]'); p.wait_for_selector('#evOut .steps')
        check('evidence proves studio cheated', 'STUDIO CHEATED' in p.inner_text('#evOut'), p.inner_text('#evOut'))
    tab('how'); p.screenshot(path=f'{SHOTS}/7-how.png', full_page=True)
    b.close()
finally:
    srv.terminate()
print('JS errors:', errors or 'none')
print(f'{sum(results)}/{len(results)} checks passed')
sys.exit(0 if all(results) and not errors else 1)
