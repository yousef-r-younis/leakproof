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
    p.goto(URL)
    def step(name): p.click(f'#tabs button[data-step={name}]'); time.sleep(0.3)
    def text(sel='#app'): return p.inner_text(sel).upper()
    def crypto(name, expected):   # every demo step can show its cryptography and its real code
        p.click('[data-flow=explain]'); p.wait_for_selector('#panel .st-title')
        p.click('[data-flow=code]'); p.wait_for_selector('#panel pre')
        check(f'{name}: code shown', expected in p.inner_text('#panel'), p.inner_text('#panel')[:200]); p.click('[data-flow=code]')
    # light mode is remembered after a reload
    p.click('#themeBtn'); p.reload(); p.wait_for_selector('.story')
    check('light mode is remembered', p.get_attribute('html', 'data-theme') == 'light' and p.inner_text('#themeBtn').upper() == 'DARK MODE')
    p.click('#themeBtn'); check('back to dark mode', p.get_attribute('html', 'data-theme') == 'dark')
    # Before
    p.wait_for_selector('.story')
    for _ in range(5): p.click('[data-story=next]')
    check('before story ends with no proof', 'NO PROOF EITHER WAY' in text())
    p.click('[data-story=package]'); p.click('[data-act=setup]'); p.wait_for_selector('.spotmap', timeout=120000)
    crypto('package', 'def gcm_encrypt'); p.screenshot(path=f'{SHOTS}/1-studio.png', full_page=True)
    step('open'); check('a step says what is missing', 'FIRST FINISH' in text('#guide'))
    # one receipt by hand, the rest with the button
    step('receipts'); p.click('[data-act=request]'); p.wait_for_selector('text=Receipt sent', timeout=30000)
    p.click('[data-flow=all]'); p.wait_for_selector('[data-step=receipts].done', timeout=60000)
    crypto('receipts', 'def receiver_choose'); p.screenshot(path=f'{SHOTS}/2-tester-receipt.png', full_page=True)
    p.click('[data-flow=next]'); p.click('[data-flow=all]'); p.wait_for_selector('[data-step=deliver].done', timeout=60000); crypto('deliver', 'oaep_encrypt')
    p.click('[data-flow=next]'); p.click('[data-flow=all]'); p.wait_for_selector('[data-step=open].done', timeout=60000); crypto('open', 'oaep_decrypt')
    p.wait_for_selector('#copy svg', timeout=20000); check('bilal copy opened', p.input_value('#testerSel') == 'bilal')
    p.screenshot(path=f'{SHOTS}/3-tester-copy.png', full_page=True)
    p.select_option('#testerSel', 'dani'); time.sleep(0.5); dani_txt = text()
    check('sabotaged delivery shows failure (or dani picked A there)', 'DELIVERY INVALID' in dani_txt or 'MY COPY' in dani_txt, dani_txt[:200])
    sabotage_failed = 'DELIVERY INVALID' in dani_txt
    p.click('[data-flow=next]'); p.click('[data-act=leak]'); p.wait_for_selector('#leakView svg', timeout=20000)
    check('leak continues to the next step', p.get_attribute('#tabs .active', 'data-step') == 'match')
    p.click('[data-act=autoread]'); p.wait_for_selector('[data-act=tojudge]', timeout=20000)
    check('investigation points to bilal', 'TAKE BILAL' in text(), text()[:300]); crypto('match', 'mismatches')
    p.screenshot(path=f'{SHOTS}/4-investigate.png', full_page=True)
    p.click('[data-act=tojudge]'); p.click('[data-act=judge]:not([data-refuse])'); p.wait_for_selector('.verdict', timeout=30000)
    check('judge confirms honest leak', 'CONFIRMED' in text('.verdict'), text()[:400]); crypto('confirm', 'def check_opening')
    p.screenshot(path=f'{SHOTS}/5-judge-confirmed.png', full_page=True)
    p.click('[data-flow=next]'); check('carla is preselected', p.input_value('#frameSel') == 'carla'); crypto('frame', 'secrets.randbelow(2)')
    p.click('[data-act=frame]'); p.wait_for_selector('#leakView svg', timeout=20000)
    p.click('[data-act=autoread]'); p.wait_for_selector('[data-act=tojudge]', timeout=20000)
    check('fake leak points at carla', 'TAKE CARLA' in text())
    p.click('[data-act=tojudge]'); p.click('[data-act=judge]:not([data-refuse])'); p.wait_for_selector('.verdict', timeout=30000)
    check('judge rejects framing', 'REJECTED' in text('.verdict'), text()[:400])
    p.screenshot(path=f'{SHOTS}/6-judge-rejected.png', full_page=True)
    step('confirm'); check('going back shows the first leak again', p.input_value('#leakSel') == p.evaluate('S.leaks[0].id'))
    step('cheat'); crypto('cheat', 'receiver_open'); check('dani is preselected', p.input_value('#evTester') == 'dani')
    p.click('[data-act=evidence]'); p.wait_for_selector('#evOut .steps')
    if sabotage_failed: check('evidence proves studio cheated', 'STUDIO CHEATED' in text('#evOut'), text('#evOut'))
    check('all demo steps are ticked', p.locator('#tabs button.done').count() == 10, str(p.locator('#tabs button.done').count()))
    # After
    p.click('[data-flow=next]'); p.wait_for_selector('.story')
    for _ in range(2): p.click('[data-story=next]')
    check('fake cannot be sent before guessing', p.is_disabled('[data-story=next]'))
    p.click('[data-story=random]'); p.click('[data-story=next]')
    check('after story gives a verdict on the fake', any(x in text('.verdict') for x in ('REJECTED', 'GUESSED ALL 8')))
    for _ in range(2): p.click('[data-story=next]')
    # The cryptography
    p.click('[data-story=crypto-0]'); pages = int(p.inner_text('.story h2').split()[-1])
    for _ in range(pages - 1): p.keyboard.press('ArrowRight')
    check('crypto pages reach the end', 'QUESTIONS?' in text() and not p.query_selector('[data-story=next]') and 'active' in p.get_attribute(f'[data-step=crypto-{pages - 1}]', 'class'))
    step('crypto-3'); p.keyboard.press('c'); p.wait_for_selector('.code pre')
    check('crypto page shows the real code', 'def receiver_choose' in p.inner_text('.code'))
    p.screenshot(path=f'{SHOTS}/7-crypto.png', full_page=True)
    p.on('dialog', lambda d: d.accept()); p.click('[data-flow=reset]'); p.wait_for_selector('text=New demo ready', timeout=120000)
    check('start over clears the demo', p.evaluate('S.leaks.length') == 0 and p.locator('#tabs button.done').count() == 1)
    b.close()
finally:
    srv.terminate()
if results and sabotage_failed:  # the app answers 400 when it refuses the sabotaged delivery
    errors = [e for e in errors if 'status of 400' not in e]
print('JS errors:', errors or 'none')
print(f'{sum(results)}/{len(results)} checks passed')
sys.exit(0 if all(results) and not errors else 1)
