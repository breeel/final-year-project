# Spanish-Accented English: Acoustic and Phonological Analysis

Final-year research project, BA Computer Science, Linguistics and Spanish, Trinity College Dublin (2026).

**Question:** Which recurring pronunciation patterns appear in the English speech of Spanish speakers, and how do they relate to differences between the English and Spanish sound systems?

![Diphthong formant chart for speaker EBVS](figures/diphthongs_EBVS.png)

## What I did

1. **Selected the data.** I chose 40 recorded sentences (20 per speaker) from two Spanish-speaking learners of English in the [L2-ARCTIC corpus](https://psi.engr.tamu.edu/l2-arctic-corpus/). The sentences cover a wide range of English vowels, consonant clusters and intonation patterns.
2. **Annotated every recording by hand in Praat.** I built new five-tier TextGrids marking the words, the target pronunciation, what the speaker actually said, intonation (IViE framework) and prominence/phrasing.
3. **Automated the measurements in Python.** My scripts use [Parselmouth](https://parselmouth.readthedocs.io/) to read the TextGrids and extract vowel formants (F1, F2) for **534 vowel tokens**:
   - at the midpoint for single vowels
   - at 20%, 50% and 80% of the vowel for diphthongs, to capture how the vowel moves
4. **Checked the output.** I compared the extracted values by hand against the annotations to catch measurement errors.
5. **Analysed and visualised the results.** I plotted each speaker's vowel space (every token, plus the average for each vowel category), counted consonant substitutions, and summarised the intonation measures (pitch accents, pitch range, pauses).

## Key findings

- **Vowels:** Both speakers merged English vowel pairs that don't exist in Spanish, especially /i/–/ɪ/ (*sheep* vs *ship*) and /u/–/ʊ/ (*pool* vs *pull*).
- **Consonants:** Fricatives were the least stable category. The most consistent pattern was **/z/ pronounced as [s]** (22 and 24 times for the two speakers), followed by /ð/ as [d] and /θ/ as [t].
- **Syllable structure:** Both speakers simplified English consonant clusters that Spanish doesn't allow, by dropping consonants or adding a vowel (e.g. before *st-*, *sp-*, *sk-*).
- **Intonation:** Both used a limited set of pitch accents, mostly high or falling, but one speaker had a much narrower pitch range than the other.

## Repository contents

| Folder | Contents |
| --- | --- |
| `scripts/` | Python scripts for the acoustic measurements (see below) |
| `results/` | Summary tables from the report (CSV): average formants for vowels and diphthongs, consonant substitution counts, pitch accent counts |
| `figures/` | Vowel space charts for each speaker |
| `report/` | Full project report (PDF) |

### Scripts

| Script | What it does |
| --- | --- |
| `extract_monophthongs.py` | Measures F1 and F2 at the midpoint of every single vowel |
| `extract_diphthongs.py` | Measures F1 and F2 at 20%, 50% and 80% of every diphthong, plus mean values per diphthong |
| `speech_pause_ratio.py` | Calculates speaking time, pause time and speech-to-pause ratio for each sentence |

Each script runs on one speaker at a time and saves a CSV to `results/`:

```bash
pip install -r requirements.txt
python scripts/extract_monophthongs.py --speaker EBVS --data-dir path/to/EBVS
python scripts/extract_diphthongs.py   --speaker EBVS --data-dir path/to/EBVS
python scripts/speech_pause_ratio.py   --speaker EBVS --data-dir path/to/EBVS
```

## Figures

Charts from the project report, one set per speaker:

| | EBVS | ERMS |
| --- | --- | --- |
| Every vowel token (vowel space) | [vowel_space_EBVS.png](figures/vowel_space_EBVS.png) | [vowel_space_ERMS.png](figures/vowel_space_ERMS.png) |
| Average F1/F2 per vowel | [vowel_means_EBVS.png](figures/vowel_means_EBVS.png) | [vowel_means_ERMS.png](figures/vowel_means_ERMS.png) |
| Average diphthong movement (20% → 50% → 80%) | [diphthongs_EBVS.png](figures/diphthongs_EBVS.png) | [diphthongs_ERMS.png](figures/diphthongs_ERMS.png) |

In the vowel space charts, F2 runs right to left and F1 top to bottom, the standard layout that mirrors where vowels are made in the mouth.

## Tools

Python, Parselmouth, pandas, NumPy, matplotlib, Praat

## Data

The audio comes from the L2-ARCTIC corpus (Zhao et al., 2018), which is available to researchers on request. It is **not** included here. To run the scripts, request the corpus and update the file paths in `scripts/`.

## Limitations

This is a small study of two speakers and 40 read sentences, so the patterns are tendencies for these speakers rather than general claims about all Spanish speakers. Reading aloud may also have caused some errors, for example from spelling.
