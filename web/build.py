"""Generate docs/index.html. Pass the directory of the unpacked chess.js 1.4.0 npm package."""
import base64
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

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
worker = (root / "web/tablebase.js").read_text() + "\n" + (root / "web/stockfish-uci.js").read_text() + "\n" + rules + "\nconst openingBook = " + book + ";\n" + "\n" + (root / "web/analysis.js").read_text()
assets = f'<script id="analysis-code" type="text/plain">{worker}</script>\n'
assets += f'<script id="piece-samples" type="application/json">{json.dumps(samples)}</script>\n'
vendor = root / "vendor/stockfish"
for key, filename in (("sf-loader", "stockfish-19-lite-single.js"), ("sf-wasm", "stockfish-19-lite-single.wasm")):
    content = base64.b64encode((vendor / filename).read_bytes()).decode()
    assets += f'<script id="{key}" type="text/plain">{content}</script>\n'
assets += "<!-- Stockfish.js 19.0.1 (GPLv3). Source: https://github.com/nmrugg/stockfish.js/tree/v19.0.1\n"
assets += (vendor / "Copying.txt").read_text().replace("--", "—") + "\n-->\n"
page = (root / "index.html").read_text().replace("<script>", assets + "<script>", 1)
sprite = base64.b64encode((root / "web/pieces.svg").read_bytes()).decode()
page = page.replace("url(web/pieces.svg)", f"url(data:image/svg+xml;base64,{sprite})")
start = page.index("async function api(")
page = page[:start] + (root / "web/browser.js").read_text() + page[page.index("const explanations=", start):]

destination = root / "docs/index.html"
destination.parent.mkdir(exist_ok=True)
destination.write_text(page)

with ZipFile(destination.with_name("importar-chess.zip"), "w") as bundle:
    for source in sorted((root / "extension").glob("*")):
        bundle.writestr(ZipInfo(source.name), source.read_bytes(), compress_type=ZIP_DEFLATED)
