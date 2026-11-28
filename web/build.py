"""Generate docs/index.html. Pass the directory of the unpacked chess.js 1.4.0 npm package."""
import base64
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from vision import templates

library = Path(sys.argv[1])
assert json.loads((library / "package.json").read_text())["version"] == "1.4.0"
rules = (library / "dist/esm/chess.js").read_text().expandtabs(4).split("\nexport {")[0]
rules = "/*\n" + (library / "LICENSE").read_text() + "\n*/\n" + rules
samples = {key: base64.b64encode((arr.transpose(1, 2, 0)*255).round().astype("uint8").tobytes()).decode()
           for key, arr in templates().items()}
book = (root / "openings.json").read_text()
worker = rules + "\nconst openingBook = " + book + ";\n" + "\n" + (root / "web/analysis.js").read_text()
assets = f'<script id="analysis-code" type="text/plain">{worker}</script>\n'
assets += f'<script id="piece-samples" type="application/json">{json.dumps(samples)}</script>\n'
page = (root / "index.html").read_text().replace("<script>", assets + "<script>", 1)
start = page.index("async function api(")
page = page[:start] + (root / "web/browser.js").read_text() + page[page.index("const explanations=", start):]
page = page.replace("fen:g.start,history:g.turns.slice(0,i).map(m=>m.uci)", "fen:t.fen")
destination = root / "docs/index.html"
destination.parent.mkdir(exist_ok=True)
destination.write_text(page)
