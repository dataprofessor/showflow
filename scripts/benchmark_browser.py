"""Compare capture clocks on live Python documentation. Use a prepared Chromium host."""
import argparse
import json
from pathlib import Path
from statistics import median
import tempfile
from time import perf_counter

from showflow import Browser, Recorder


def run(size, mode):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        with Recorder(root/'lesson', browser=Browser(name='none'), resolution=size,
                      fps=60, capture_speed=mode, humanization='instructor',
                      camera='instructor', quality_check=True) as rec:
            rec.open('https://docs.python.org/3/library/functions.html#enumerate',
                     ready_selector='#enumerate', hold=.6)
            count = len(rec.cap.frames)
            start = perf_counter()
            rec.highlight('enumerate', target='#enumerate', hold=1)
            elapsed = perf_counter()-start
            images = len(rec.cap.frames)-count
            if rec.page.evaluate('getSelection().toString()') != 'enumerate':
                raise RuntimeError('Wrong selection')
        start = perf_counter()
        stats = rec.export(root/'out.mp4', quality='fast')
        return dict(capture_s=elapsed, images=images, export_s=perf_counter()-start,
                    frames=stats['frames'], fps=stats['fps'], flags=stats['qa_flags'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--max-ratio', type=float, default=1.1)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error('Use at least one run')
    failures = []
    for size in ('1080p', '4k'):
        times = {'natural': [], 'fast': []}
        for i in range(args.runs):
            rows = {}
            for mode in list(times)[::(-1 if i%2 else 1)]:
                row = rows[mode] = run(size, mode)
                print(json.dumps(dict(size=size, mode=mode, **row)), flush=True)
                times[mode].append(row['capture_s'])
                if row['fps'] != 60 or row['flags']:
                    failures.append((size, mode, 'quality'))
            if abs(rows['fast']['frames']-rows['natural']['frames']) > 1:
                failures.append((size, 'playback drift'))
        ratio = median(times['fast'])/median(times['natural'])
        print(size, 'capture ratio', round(ratio, 3), flush=True)
        if ratio > args.max_ratio:
            failures.append((size, 'capture time'))
    if failures:
        raise SystemExit(str(failures))


if __name__ == '__main__':
    main()
