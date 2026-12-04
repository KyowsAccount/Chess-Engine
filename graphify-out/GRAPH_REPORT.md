# Graph Report - chess-graphify-code  (2026-12-04)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 237 nodes · 487 edges · 11 communities (9 shown, 2 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 9 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9

## God Nodes (most connected - your core abstractions)
1. `fetch_pgn()` - 22 edges
2. `AnalysisTests` - 21 edges
3. `review()` - 19 edges
4. `el()` - 16 edges
5. `result()` - 15 edges
6. `draw()` - 12 edges
7. `show()` - 12 edges
8. `ImporterTests` - 11 edges
9. `analyzeTurns()` - 9 edges
10. `run()` - 9 edges

## Surprising Connections (you probably didn't know these)
- `load_game()` --calls--> `fetch_pgn()`  [EXTRACTED]
  app.py → importer.py
- `analyze()` --calls--> `review()`  [EXTRACTED]
  app.py → engine.py
- `review()` --calls--> `apply_tablebase()`  [EXTRACTED]
  engine.py → endgame_review.py
- `photo_move()` --calls--> `review()`  [EXTRACTED]
  app.py → engine.py
- `diagrams()` --calls--> `read_diagram()`  [EXTRACTED]
  app.py → vision.py

## Import Cycles
- None detected.

## Communities (11 total, 2 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.12
Nodes (44): analyzeTurns(), animateMove(), api(), barEvaluation, chart, compress(), draw(), drawArrow() (+36 more)

### Community 1 - "Community 1"
Cohesion: 0.08
Nodes (11): _AccessError, _archive_pgn(), _chess_game(), fetch_pgn(), _find_metadata(), _get(), _json(), _NoRedirect (+3 more)

### Community 2 - "Community 2"
Cohesion: 0.09
Nodes (12): photo_move(), _analyse(), classify(), components(), expectation(), king_safety(), _mate_event(), _quiet_best() (+4 more)

### Community 3 - "Community 3"
Cohesion: 0.11
Nodes (8): analyze(), diagrams(), Handler, load_game(), opening_key(), descriptor(), read_diagram(), templates()

### Community 4 - "Community 4"
Cohesion: 0.13
Nodes (22): api(), archiveHelp, checkArchiveError(), chessComArchive(), chessComGame(), chessComMetadata(), chessComSearch(), diagram() (+14 more)

### Community 5 - "Community 5"
Cohesion: 0.20
Nodes (12): applyTablebase(), central, components(), handle(), kingSafety(), label(), offsets, openingKey() (+4 more)

### Community 6 - "Community 6"
Cohesion: 0.22
Nodes (4): apply_tablebase(), _fetch(), _has_repetition_history(), probe_tablebase()

### Community 7 - "Community 7"
Cohesion: 0.39
Nodes (7): probeTablebase(), syzygyCache, syzygyCategories, syzygyFetch(), syzygyNormalize(), syzygyRemember(), syzygyResult()

### Community 8 - "Community 8"
Cohesion: 0.52
Nodes (6): advantage(), analyseUci(), command(), armTimeout(), discardEngine(), initialize()

## Knowledge Gaps
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `fetch_pgn()` connect `Community 1` to `Community 3`?**
  _High betweenness centrality (0.059) - this node is a cross-community bridge._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.1196808510638298 - nodes in this community are weakly interconnected._
- **Why does `review()` connect `Community 2` to `Community 3`, `Community 6`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.07676767676767676 - nodes in this community are weakly interconnected._
- **Why does `AnalysisTests` connect `Community 2` to `Community 3`, `Community 6`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Should `Community 2` be split into smaller, more focused modules?**
  _Cohesion score 0.09041835357624832 - nodes in this community are weakly interconnected._
- **Should `Community 3` be split into smaller, more focused modules?**
  _Cohesion score 0.1126984126984127 - nodes in this community are weakly interconnected._