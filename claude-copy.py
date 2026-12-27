"""Makes the claude.ai version of the app (no web parts) from public/index.html: python3 claude-copy.py > out.html"""
import pathlib, re
s = (pathlib.Path(__file__).parent / 'public/index.html').read_text()
print(re.sub(r'<!--web-->.*?<!--/web-->\n?', '', s, flags=re.S).replace(',viewport-fit=cover', ''), end='')
