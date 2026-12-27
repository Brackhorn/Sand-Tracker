import glob
from playwright.sync_api import sync_playwright
A='''<div class=p style="font:18px 'DejaVu Sans Mono',monospace"><h2>RED MESA SAND LLC</h2><center>Permian Loadout 4 &nbsp; BILL OF LADING</center><hr><table>
<tr><td>BOL / TICKET #<td><b>00718264</b><td>DATE<td>12/26/2026 21:14</tr><tr><td>PO NUMBER<td><b>PO-44719-B</b><td>TRUCK #<td><b>T-318</b></tr><tr><td>CARRIER<td>Lone Pine Hauling<td>TRAILER<td>PN-90442</tr><tr><td>DRIVER<td><b>Miguel Ortega</b><td>PRODUCT<td><b>100 MESH</b></tr></table><hr>
<table><tr><td>GROSS<td align=right>79,860 LB</tr><tr><td>TARE<td align=right>31,420 LB</tr><tr><td><b>NET</b><td align=right><b>48,440 LB</b></tr><tr><td>NET TONS<td align=right>24.22</tr></table><hr>Customer: SAMPLE ONLY &nbsp; Dest: Test Pad<br><br>Driver signature ____________________</div>'''
B='''<div class=p style="font:19px 'DejaVu Sans',sans-serif"><h2>SCALE TICKET &nbsp; No. 55310</h2>Sample Aggregates Inc.<br><br>Truck: 7742 &nbsp;&nbsp; Purchase Order: 118823<br>Material: 40/70 Regional Sand<br>Driver: D. WHITFIELD<br><br>Gross 40.11 TN<br>Tare 15.86 TN<br>Net 24.25 TN<br><br>Weighmaster: K. Lane &nbsp; In 3:02 AM &nbsp; Out 3:19 AM</div>'''
C='''<div class=p style="font:26px 'DejaVu Sans',sans-serif"><h2>PUMP SCHEDULE</h2>This page is not a sand ticket.<br>Lunch is at noon.</div>'''
css='''<style>body{margin:0;background:#5b4a3a;height:1200px;overflow:hidden}.p{position:absolute;left:90px;top:120px;width:720px;padding:36px;background:linear-gradient(120deg,#f4efe2,#d9d2c0);color:#2b2b2b;transform:perspective(1400px) rotate(-4deg) rotateX(9deg) skewX(-1deg);filter:blur(.5px) contrast(.9);box-shadow:0 20px 50px #0008}td{padding:7px 14px 7px 0}h2{margin:0 0 10px}</style>'''
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome')[0])
    for n,h in(('a',A),('b',B),('c',C)):
        g=b.new_page(viewport={'width':920,'height':1100});g.set_content(css+h);g.screenshot(path=f'ticket-{n}.jpg',type='jpeg',quality=70)
