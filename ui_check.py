"""Сургалтын браузерын нэмэлт шалгалт (Playwright, Chromium шаардлагатай)."""
from tempfile import TemporaryDirectory
from pathlib import Path
import threading, shutil
from playwright.sync_api import sync_playwright, expect
from app import make_server
from library import Library

with TemporaryDirectory() as tmp:
    server=make_server(Library(Path(tmp)/'ui.db'),port=0)
    t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1200,'height':960},device_scale_factor=1)
            page.goto(f'http://127.0.0.1:{server.server_port}')
            expect(page.locator('#books tr')).to_have_count(5)
            page.locator('#book').fill('1'); page.locator('#borrow button').click()
            expect(page.locator('#message')).to_contain_text('Зээл амжилттай')
            expect(page.locator('#books tr').first).to_contain_text('Зээлэгдсэн')
            expect(page.locator('#loans button')).to_have_count(1)
            page.screenshot(path='evidence/ui_borrow.png',full_page=True)
            page.locator('#loans button').click()
            expect(page.locator('#message')).to_contain_text('Буцаалаа')
            expect(page.locator('#books tr').first).to_contain_text('Бэлэн')
            expect(page.locator('#loans tr')).to_contain_text('Буцаасан / 0')
            page.screenshot(path='evidence/ui_return.png',full_page=True)
            browser.close()
        print('UI01 PASS: 5 ном харагдсан; зээлэлт, төлөв, буцаалт, торгууль зөв.')
    finally:
        server.shutdown();server.server_close();t.join()
