"""Tool-choice accuracy: how often the helper picks the step a person would pick. Run: python mvp/eval/run_eval.py"""
import csv, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import brain
rows = list(csv.DictReader(open(os.path.join(os.path.dirname(__file__), "cases.csv"), encoding="utf-8")))
ok = 0
for r in rows:
    p = brain.pick_step(r["text"], r["chosen"], r["urgency"], "Home cleaning")
    hit = p.tool == r["expected_tool"]; ok += hit
    if not hit: print(f"MISS  want {r['expected_tool']:12} got {p.tool:12} ({p.picked_by})  {r['text']}")
print(f"\nTool-choice accuracy: {ok}/{len(rows)} = {ok/len(rows):.0%}  (picker: {'AI' if brain.ai_available() else 'rules'})")
