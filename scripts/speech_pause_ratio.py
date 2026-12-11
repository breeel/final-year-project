"""
Calculate speaking time, pause time and the speech-to-pause ratio for
each utterance.

Uses the "words" tier of each TextGrid. Only pauses inside the utterance
count (silence before the first word or after the last word is ignored).
Gaps between words shorter than MIN_PAUSE_S are treated as speech rather
than pauses.

Usage:
    python speech_pause_ratio.py --speaker EBVS --data-dir path/to/EBVS
"""

import argparse
import csv
import os
import re

import tgt

WORDS_TIER = "words"
MIN_PAUSE_S = 0.05                # shortest gap that counts as a pause (seconds)
PAUSE_MARKERS = {'...', '?'}      # labels used to mark pauses on the words tier


def find_textgrids(folder):
    """List every TextGrid file in the folder."""
    return [os.path.join(folder, f) for f in sorted(os.listdir(folder))
            if f.endswith('.TextGrid')]


def file_id(path):
    """Get the utterance ID (e.g. a0010) from the filename."""
    match = re.search(r'(a\d+)', os.path.basename(path))
    return match.group(1) if match else os.path.splitext(os.path.basename(path))[0]


def read_textgrid(path):
    """Read a TextGrid saved as either UTF-16 or UTF-8."""
    for encoding in ('utf-16', 'utf-8'):
        try:
            return tgt.io.read_textgrid(path, encoding=encoding)
        except Exception:
            pass
    raise ValueError(f"Could not read: {path}")


def get_tier(tg_obj, name):
    """Get a tier by exact name, falling back to a partial match."""
    for tier in tg_obj.tiers:
        if tier.name.strip().lower() == name.lower():
            return tier
    for tier in tg_obj.tiers:
        if name.lower() in tier.name.strip().lower():
            return tier
    return None


def is_pause_interval(text):
    """True for blank intervals or explicit pause markers."""
    token = text.strip()
    return (not token) or (token in PAUSE_MARKERS)


def analyse_pauses(words_tier):
    """Return (speaking duration, pause duration, utterance duration) in seconds."""
    intervals = sorted(words_tier.intervals, key=lambda iv: (iv.start_time, iv.end_time))

    spoken = [iv for iv in intervals if not is_pause_interval(iv.text)]
    if not spoken:
        return None, None, None

    utterance_start = spoken[0].start_time
    utterance_end = spoken[-1].end_time
    utterance_dur = utterance_end - utterance_start

    speaking_dur = sum(iv.end_time - iv.start_time for iv in spoken)
    pause_dur = 0.0

    # Gaps between consecutive words: long gaps are pauses, short ones count as speech
    for prev_iv, next_iv in zip(spoken, spoken[1:]):
        gap = next_iv.start_time - prev_iv.end_time
        if gap >= MIN_PAUSE_S:
            pause_dur += gap
        else:
            speaking_dur += gap

    # Intervals explicitly labelled as pauses inside the utterance
    for iv in intervals:
        if iv.text.strip() not in PAUSE_MARKERS:
            continue
        if iv.start_time < utterance_start or iv.end_time > utterance_end:
            continue
        dur = iv.end_time - iv.start_time
        if dur >= MIN_PAUSE_S:
            pause_dur += dur

    return speaking_dur, pause_dur, utterance_dur


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--speaker", required=True, help="Speaker code, e.g. EBVS or ERMS")
    parser.add_argument("--data-dir", required=True,
                        help="Folder containing the speaker's TextGrid files")
    parser.add_argument("--out-dir", default="results", help="Where to save the CSV")
    args = parser.parse_args()

    tg_files = find_textgrids(args.data_dir) if os.path.isdir(args.data_dir) else []
    if not tg_files:
        print(f"No TextGrid files found in {args.data_dir}")
        return

    print(f"Processing {len(tg_files)} files...\n")
    rows = []

    for tg_path in tg_files:
        fid = file_id(tg_path)
        try:
            tg_obj = read_textgrid(tg_path)
        except Exception as e:
            print(f"  ERROR reading {fid}: {e}")
            continue

        words_tier = get_tier(tg_obj, WORDS_TIER)
        if words_tier is None:
            print(f"  WARNING: no words tier in {fid}")
            continue

        speaking_dur, pause_dur, utterance_dur = analyse_pauses(words_tier)
        if speaking_dur is None:
            print(f"  WARNING: no labelled words in {fid}")
            continue

        pause_pct = round(pause_dur / utterance_dur * 100, 2) if utterance_dur > 0 else 0
        speech_pct = round(speaking_dur / utterance_dur * 100, 2) if utterance_dur > 0 else 0
        ratio = round(speaking_dur / pause_dur, 2) if pause_dur > 0 else "no pauses"

        print(f"  {fid}  speech={speaking_dur:.3f}s  pauses={pause_dur:.3f}s  "
              f"utterance={utterance_dur:.3f}s  pause%={pause_pct}%")
        rows.append([fid, f"{speaking_dur:.3f}", f"{pause_dur:.3f}", f"{utterance_dur:.3f}",
                     f"{speech_pct:.2f}", f"{pause_pct:.2f}", ratio])

    # Overall summary row for the speaker
    if rows:
        n = len(rows)
        mean_speaking = round(sum(float(r[1]) for r in rows) / n, 3)
        mean_pause = round(sum(float(r[2]) for r in rows) / n, 3)
        mean_utterance = round(sum(float(r[3]) for r in rows) / n, 3)

        total_speaking = sum(float(r[1]) for r in rows)
        total_utterance = sum(float(r[3]) for r in rows)
        overall_speech_pct = round(total_speaking / total_utterance * 100, 2) if total_utterance > 0 else 0
        overall_pause_pct = round(100 - overall_speech_pct, 2)

        rows.append([])
        rows.append([f"OVERALL ({args.speaker})", f"{mean_speaking:.3f}", f"{mean_pause:.3f}",
                     f"{mean_utterance:.3f}", f"{overall_speech_pct:.2f}", f"{overall_pause_pct:.2f}",
                     f"{mean_speaking / mean_pause:.2f}" if mean_pause > 0 else "n/a"])

    os.makedirs(args.out_dir, exist_ok=True)
    out_path = os.path.join(args.out_dir, f"speech_pause_{args.speaker}.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "speaking_dur_s", "pause_dur_s", "utterance_dur_s",
                         "speech_pct", "pause_pct", "speech_to_pause_ratio"])
        writer.writerows(rows)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
