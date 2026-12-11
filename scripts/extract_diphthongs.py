"""
Extract F1 and F2 at three points across every diphthong.

Diphthongs are vowels that glide from one position to another (e.g. the
vowel in "high"), so a single midpoint isn't enough. This script measures
F1 and F2 at 20%, 50% and 80% of each diphthong, capturing its onset,
midpoint and offset while avoiding the unstable edges next to consonants.

Usage:
    python extract_diphthongs.py --speaker EBVS --data-dir path/to/EBVS
"""

import argparse
import csv
import os
import re

import parselmouth
import tgt
from parselmouth.praat import call

# Target diphthongs (IPA labels used on the "native segm" tier)
TARGET_DIPHTHONGS = ['eɪ', 'aɪ', 'ɔɪ', 'aʊ', 'oʊ', 'ɪə', 'ai', 'au', 'ei']

# Formant analysis settings
MAX_FORMANT_HZ = 5500
NUM_FORMANTS = 5
WINDOW_LENGTH = 0.025   # seconds
PRE_EMPHASIS = 50.0     # Hz

MIN_DURATION = 0.01     # skip intervals shorter than this (seconds)
PAD = 0.05              # audio added either side before analysis (seconds)

# Measurement points as a proportion of the diphthong's duration
ONSET_PROP = 0.20
MID_PROP = 0.50
OFFSET_PROP = 0.80

NATIVE_TIER_NAME = "native segm"
WORDS_TIER_NAME = "words"


def find_file_pairs(folder):
    """Find every TextGrid in the folder that has a matching WAV file."""
    pairs = []
    for fname in sorted(os.listdir(folder)):
        if fname.endswith(".TextGrid"):
            base = fname[:-len(".TextGrid")]
            wav = os.path.join(folder, base + ".wav")
            if os.path.exists(wav):
                pairs.append((os.path.join(folder, fname), wav))
    return pairs


def get_tier(tg_obj, tier_name):
    """Get a tier by name (case-insensitive, partial match)."""
    for tier in tg_obj.tiers:
        if tier_name.lower() in tier.name.lower():
            return tier
    return None


def get_word_at_time(words_tier, t):
    """Return the word being spoken at time t."""
    if words_tier is None:
        return "(no words tier)"
    for interval in words_tier.intervals:
        if interval.start_time <= t <= interval.end_time:
            return interval.text.strip() or "(silence)"
    return "(unknown)"


def extract_f1_f2_at(sound, t):
    """Measure F1 and F2 at time t with Praat's Burg formant tracker."""
    formant = call(sound, "To Formant (burg)", 0, NUM_FORMANTS,
                   MAX_FORMANT_HZ, WINDOW_LENGTH, PRE_EMPHASIS)
    f1 = call(formant, "Get value at time", 1, t, "Hertz", "Linear")
    f2 = call(formant, "Get value at time", 2, t, "Hertz", "Linear")
    return f1, f2


def is_valid(val):
    """True unless the value is NaN (no formant found)."""
    return val == val


def file_id(textgrid_path):
    """Get the utterance ID (e.g. a0010) from the filename."""
    match = re.search(r'(a\d+)', os.path.basename(textgrid_path))
    return match.group(1) if match else os.path.basename(textgrid_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--speaker", required=True, help="Speaker code, e.g. EBVS or ERMS")
    parser.add_argument("--data-dir", required=True,
                        help="Folder containing the speaker's TextGrid and WAV files")
    parser.add_argument("--out-dir", default="results", help="Where to save the CSV")
    args = parser.parse_args()

    pairs = find_file_pairs(args.data_dir) if os.path.isdir(args.data_dir) else []
    if not pairs:
        print(f"No TextGrid/WAV pairs found in {args.data_dir}")
        return

    results = {d: [] for d in TARGET_DIPHTHONGS}

    for tg_path, wav_path in pairs:
        fid = file_id(tg_path)
        try:
            tg_obj = tgt.io.read_textgrid(tg_path, encoding='utf-16')
            sound = parselmouth.Sound(wav_path)
        except Exception as e:
            print(f"  ERROR loading {fid}: {e}")
            continue

        native_tier = get_tier(tg_obj, NATIVE_TIER_NAME)
        words_tier = get_tier(tg_obj, WORDS_TIER_NAME)
        if native_tier is None:
            print(f"  WARNING: No '{NATIVE_TIER_NAME}' tier in {fid}")
            continue

        for interval in native_tier.intervals:
            label = interval.text.strip()
            if label not in TARGET_DIPHTHONGS:
                continue

            duration = interval.end_time - interval.start_time
            if duration < MIN_DURATION:
                continue

            t_onset = interval.start_time + duration * ONSET_PROP
            t_mid = interval.start_time + duration * MID_PROP
            t_offset = interval.start_time + duration * OFFSET_PROP

            segment = sound.extract_part(from_time=max(0, interval.start_time - PAD),
                                         to_time=min(sound.duration, interval.end_time + PAD),
                                         preserve_times=True)
            try:
                f1_on, f2_on = extract_f1_f2_at(segment, t_onset)
                f1_mid, f2_mid = extract_f1_f2_at(segment, t_mid)
                f1_off, f2_off = extract_f1_f2_at(segment, t_offset)
            except Exception as e:
                print(f"  WARNING: Formant error on {label} in {fid}: {e}")
                continue

            values = [f1_on, f2_on, f1_mid, f2_mid, f1_off, f2_off]
            if not all(is_valid(v) for v in values):
                continue

            results[label].append((
                *[int(round(v)) for v in values],
                round(duration * 1000, 1),
                get_word_at_time(words_tier, t_mid),
                fid,
            ))

    # Print every token
    print(f"\n=== {args.speaker}: diphthong formants (F1/F2 at 20%, 50%, 80%) ===\n")
    print(f"{'Diph':<6} {'On_F1':>6} {'On_F2':>6} {'Mid_F1':>7} {'Mid_F2':>7} "
          f"{'Off_F1':>7} {'Off_F2':>7} {'Dur_ms':>7} {'Word':<20} {'File'}")
    print("-" * 95)
    for diph in TARGET_DIPHTHONGS:
        tokens = results[diph]
        if not tokens:
            print(f"{diph:<6} (no instances found)\n")
            continue
        for (f1on, f2on, f1mid, f2mid, f1off, f2off, dur, word, fid) in tokens:
            print(f"{diph:<6} {f1on:>6} {f2on:>6} {f1mid:>7} {f2mid:>7} "
                  f"{f1off:>7} {f2off:>7} {dur:>7} {word:<20} {fid}")
        print()

    # Print mean values per diphthong
    print(f"\n=== {args.speaker}: mean formants per diphthong ===\n")
    print(f"{'Diph':<6} {'N':>4} {'On_F1':>7} {'On_F2':>7} {'Mid_F1':>7} {'Mid_F2':>7} "
          f"{'Off_F1':>7} {'Off_F2':>7} {'Dur_ms':>8}")
    print("-" * 70)
    for diph in TARGET_DIPHTHONGS:
        tokens = results[diph]
        if not tokens:
            continue
        n = len(tokens)
        means = [round(sum(t[i] for t in tokens) / n) for i in range(6)]
        mean_dur = round(sum(t[6] for t in tokens) / n, 1)
        print(f"{diph:<6} {n:>4} " + " ".join(f"{m:>7}" for m in means) + f" {mean_dur:>8}")

    # Save CSV
    os.makedirs(args.out_dir, exist_ok=True)
    out_path = os.path.join(args.out_dir, f"diphthong_formants_{args.speaker}.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["diphthong", "word", "file", "onset_F1", "onset_F2",
                         "mid_F1", "mid_F2", "offset_F1", "offset_F2", "duration_ms"])
        for diph in TARGET_DIPHTHONGS:
            for (f1on, f2on, f1mid, f2mid, f1off, f2off, dur, word, fid) in results[diph]:
                writer.writerow([diph, word, fid, f1on, f2on, f1mid, f2mid, f1off, f2off, dur])
    print(f"\nCSV saved to: {out_path}")


if __name__ == "__main__":
    main()
