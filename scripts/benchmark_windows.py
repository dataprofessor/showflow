"""Measure a real Linux dashboard capture, draft, final and warm re-export."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from dashboard_windows import capture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New private directory for clips and editable captures")
    parser.add_argument("--env", type=Path, default=Path(".lesson-env"))
    parser.add_argument("--workers", type=int, default=2, choices=[1, 2])
    args = parser.parse_args()
    if not os.getenv("NOTEBOOK_URL"):
        parser.error("Set NOTEBOOK_URL to the accessible, executed JupyterLab visits notebook")
    output = args.output
    output.mkdir(mode=0o700, parents=True)
    start = perf_counter()
    rec = capture(output / "dashboard", os.environ["NOTEBOOK_URL"], args.env)
    results = {"capture_s": round(perf_counter()-start, 3), "workers": args.workers, "exports": {}}
    for name, quality in [("draft", "draft"), ("final", "fast"), ("warm", "fast")]:
        start = perf_counter()
        stats = rec.export(output / f"{name}.mp4", quality=quality, workers=args.workers,
                           sync="scene", word_captions=True, qa="privacy" if name=="final" else True)
        row = {key: stats[key] for key in ("frames", "fps", "cache_hits", "transition_cache_hits", "qa_flags")}
        row.update(wall_s=round(perf_counter()-start, 3), switches=len(stats["switches"]),
                   process_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   largest_child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        results["exports"][name] = row
        (output / "benchmark.json").write_text(json.dumps(results, indent=2))
        print(name, row)


if __name__ == "__main__":
    main()
