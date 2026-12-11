"""
Extract F1 and F2 at the midpoint of every monophthong (single vowel).

Reads each TextGrid/WAV pair in a speaker's folder, finds the target vowels
on the "native segm" tier, measures F1 and F2 at the vowel's midpoint using
Praat's Burg formant tracker (via Parselmouth), and saves one row per vowel
token to a CSV.

Usage:
    python extract_monophthongs.py --speaker EBVS --data-dir path/to/EBVS
"""

import argparse
import csv
import os
import re

import parselmouth
import tgt
from parselmouth.praat import call

# Target vowels (IPA labels used on the "native segm" tier)
TARGET_VOWELS = ['i', 'ɪ', 'e', 'ɛ', 'æ', 'a', 'ɑ', 'ɔ', 'ʌ',
                 'ə', 'ɚ', 'ɝ', 'u', 'ʊ', 'o']

# Formant analysis settings
MAX_FORMANT_HZ = 5500
NUM_FORMANTS = 5
WINDOW_LENGTH = 0.025   # seconds
PRE_EMPHASIS = 50.0     # Hz

# Audio added either side of each vowel before formant analysis (seconds)
PAD = 0.05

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


def extract_f1_f2(sound, t):
    """Measure F1 and F2 at time t with Praat's Burg formant tracker."""
    formant = call(sound, "To Formant (burg)", 0, NUM_FORMANTS,
                   MAX_FORMANT_HZ, WINDOW_LENGTH, PRE_EMPHASIS)
    f1 = call(formant, "Get value at time", 1, t, "Hertz", "Linear")
    f2 = call(formant, "Get value at time", 2, t, "Hertz", "Linear")
    return f1, f2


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

    results = {v: [] for v in TARGET_VOWELS}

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
            if label not in TARGET_VOWELS:
                continue

            midpoint = (interval.start_time + interval.end_time) / 2
            segment = sound.extract_part(from_time=max(0, interval.start_time - PAD),
                                         to_time=min(sound.duration, interval.end_time + PAD),
                                         preserve_times=True)
            try:
                f1, f2 = extract_f1_f2(segment, midpoint)
            except Exception as e:
                print(f"  WARNING: Formant error on {label} in {fid}: {e}")
                continue

            if f1 != f1 or f2 != f2:  # skip NaN (no formant found)
                continue

            word = get_word_at_time(words_tier, midpoint)
            results[label].append((int(round(f1)), int(round(f2)), word, fid))

    # Print results
    print(f"\n=== {args.speaker}: vowel formants (F1, F2 at midpoint) ===\n")
    print(f"{'Vowel':<6} {'F1':<6} {'F2':<6} {'Word':<20} {'File'}")
    print("-" * 55)
    for vowel in TARGET_VOWELS:
        tokens = results[vowel]
        if not tokens:
            print(f"{vowel:<6} (no instances found)\n")
            continue
        for f1, f2, word, fid in tokens:
            print(f"{vowel:<6} {f1:<6} {f2:<6} {word:<20} {fid}")
        print()

    # Save CSV
    os.makedirs(args.out_dir, exist_ok=True)
    out_path = os.path.join(args.out_dir, f"monophthong_formants_{args.speaker}.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["vowel", "F1", "F2", "word", "file"])
        for vowel in TARGET_VOWELS:
            for f1, f2, word, fid in results[vowel]:
                writer.writerow([vowel, f1, f2, word, fid])
    print(f"CSV saved to: {out_path}")


if __name__ == "__main__":
    main()
