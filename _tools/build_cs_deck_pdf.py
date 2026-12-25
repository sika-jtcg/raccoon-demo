"""cs-deck/index.html → cs-deck/raccoon-ai-service.pdf
簡報內容修改後要重跑一次，否則下載到的是舊版 PDF。
需要：pip install playwright pypdf && playwright install chromium
（可用環境變數 CHROME_PATH 指定既有的瀏覽器）
"""
import functools, http.server, io, os, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'cs-deck' / 'raccoon-ai-service.pdf'
CSS = '''@page{size:1600px 900px;margin:0}
#nav,#prog{display:none!important}
*{-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}
html,body{width:1600px;height:900px;background:#fff!important}
#stage{left:0!important;top:0!important;transform:none!important}
.slide:not(.active){display:none!important}'''


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{srv.server_port}/cs-deck/'
w = PdfWriter()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME_PATH'))
    pages, n, i = [], 1, 0
    while i < n:  # 每頁各開一個分頁，同時播放動畫
        pg = b.new_page(viewport={'width': 1600, 'height': 900})
        pg.emulate_media(media='screen')
        pg.goto(f'{url}#{i + 1}', wait_until='load')
        pg.add_style_tag(content=CSS)
        n = pg.evaluate('N')
        pages.append(pg)
        i += 1
    for pg in pages:  # 等對話與數字動畫全部播完
        pg.wait_for_function('''() => document.fonts.status === "loaded" &&
          [...slides[cur].querySelectorAll('.seq>*')].every(e => e.classList.contains('on'))''')
    pages[-1].wait_for_timeout(4500)
    for pg in pages:  # 字型沒載到就停止，避免產出替代字型的 PDF
        assert pg.evaluate('document.fonts.status==="loaded" && [...document.fonts].some(f => f.family.includes("Noto Sans JP") && f.status==="loaded")'), 'Noto Sans JP 未載入'
    for pg in pages:
        r = PdfReader(io.BytesIO(pg.pdf(width='1600px', height='900px', print_background=True, prefer_css_page_size=True)))
        assert len(r.pages) == 1
        w.add_page(r.pages[0])
    b.close()
w.add_metadata({'/Title': 'Raccoon AI｜AI カスタマーサポート & AI 接客のご紹介'})
w.compress_identical_objects()
w.write(str(OUT))
print(OUT, n, 'pages')
