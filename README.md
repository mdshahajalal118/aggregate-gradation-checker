# Aggregate Gradation Checker

A free, open-source tool for working with sieve-analysis results of concrete aggregates, including recycled concrete aggregate. It takes the masses retained on each sieve (test method ASTM C136) and does four things:

1. **Analyze** – percent retained, cumulative percent retained and percent passing for each sieve, the fineness modulus, the nominal maximum size, and a check that the masses add up to the original sample mass.
2. **Check** – compares percent passing with the lower and upper limits of a named grading (of the kind given in ASTM C33) and reports pass or fail per sieve and the amount outside.
3. **Blend** – computes the combined grading of two or more aggregates, its fineness modulus and its deviation from the 0.45-power maximum-density line, and can search for the best proportion of two aggregates.
4. **Consistency** – follows the fineness modulus of one aggregate over a series of samples and flags samples that move too far from the base value.

> **Status: prototype, version 0.1.** This is research software. It does not replace the test method, the project specification or the engineer's judgment, and it must not be used to accept or reject aggregate on a project. See [Limitations](#limitations).

It is a companion to the author's other tools: the [Sustainable Materials Selector](https://github.com/mdshahajalal118/sustainable-materials-selector), which ranks candidate mixes, and the [Concrete Acceptance Checker](https://github.com/mdshahajalal118/concrete-acceptance-checker), which checks strength test results. This tool looks at the aggregate before it goes into the mix.

## Example

The sieve results in `examples/` are made up for demonstration. They are not real test data. `FA-1` is a sand, `CA-57` a crushed stone and `RCA-57` a recycled concrete aggregate. The output below is what the commands print; all of it, with the saved tables, is in `results/`.

```
python -m gradation.cli analyze examples/sieve_results.csv --out results/example_analysis.csv
python -m gradation.cli check examples/sieve_results.csv --grading c33-fine --sample FA-1 --out results/example_check_fine.csv
python -m gradation.cli check examples/sieve_results.csv --grading c33-57 --sample CA-57 --sample RCA-57 --out results/example_check_57.csv
python -m gradation.cli blend examples/sieve_results.csv --mix FA-1=40 CA-57=60 --max-size 25 --optimise rms --out results/example_blend.csv
python -m gradation.cli consistency examples/sand_series.csv --out results/example_consistency.csv
```

**Analyze** (first of the three samples; the other two are printed in the same form, with fineness modulus 6.99 for CA-57 and 6.65 for RCA-57):

```
Sample FA-1
 sieve_mm  mass_retained_g  pct_retained  cum_pct_retained  pct_passing
     9.50              0.0          0.00              0.00       100.00
     4.75             12.0          2.40              2.40        97.60
     2.36             58.0         11.59             13.98        86.02
     1.18            102.0         20.38             34.36        65.64
     0.60            118.0         23.57             57.93        42.07
     0.30            125.0         24.97             82.90        17.10
     0.15             62.0         12.39             95.29         4.71
  Pan: 23 g
  Fineness modulus: 2.87
  Maximum size: 9.5 mm   Nominal maximum size: 4.75 mm
  Mass check: sum 500 g, original 500.6 g, difference 0.12% (tolerance 0.3%): ok
```

**Check** against the size number 57 starting values (the sand, checked with `c33-fine`, is within its limits):

```
Grading: c33-57 (Coarse aggregate, size number 57)

Sample CA-57
 sieve_mm  pct_passing  lower  upper status  outside_by
    37.50       100.00  100.0  100.0     ok         0.0
    25.00        97.00   95.0  100.0     ok         0.0
    12.50        40.07   25.0   60.0     ok         0.0
     4.75         4.12    0.0   10.0     ok         0.0
     2.36         1.62    0.0    5.0     ok         0.0
  Result: within the grading limits

Sample RCA-57
 sieve_mm  pct_passing  lower  upper status  outside_by
    37.50       100.00  100.0  100.0     ok        0.00
    25.00        96.51   95.0  100.0     ok        0.00
    12.50        49.60   25.0   60.0     ok        0.00
     4.75        12.18    0.0   10.0   HIGH        2.18
     2.36         6.69    0.0    5.0   HIGH        1.69
  Result: OUTSIDE the grading limits


Saved to results/example_check_57.csv
```

The made-up recycled aggregate has too much material passing the 4.75 mm and 2.36 mm sieves.

**Blend** of 40% sand and 60% stone, then the search for the proportion closest to the power line:

```
Blend: FA-1 40%, CA-57 60%
 sieve_mm   FA-1  CA-57  combined  power_line  deviation
    37.50 100.00 100.00    100.00           -          -
    25.00 100.00  97.00     98.20      100.00      -1.80
    19.00 100.00  73.03     83.82       88.38      -4.56
    12.50 100.00  40.07     64.04       73.20      -9.16
     9.50 100.00  19.10     51.46       64.70     -13.24
     4.75  97.60   4.12     41.51       47.36      -5.85
     2.36  86.02   1.62     35.38       34.57       0.80
     1.18  65.64   1.12     26.93       25.31       1.62
     0.60  42.07   0.82     17.32       18.67      -1.35
     0.30  17.10   0.62      7.21       13.67      -6.45
     0.15   4.71   0.42      2.14       10.00      -7.87
  Fineness modulus of the blend: 5.34
  Root-mean-square deviation from the 0.45-power line (maximum size 25 mm): 6.53 percentage points

Search in 1% steps for the smallest deviation from the power line
Best blend: FA-1 47%, CA-57 53%
 sieve_mm   FA-1  CA-57  combined  power_line  deviation
    37.50 100.00 100.00    100.00           -          -
    25.00 100.00  97.00     98.41      100.00      -1.59
    19.00 100.00  73.03     85.71       88.38      -2.68
    12.50 100.00  40.07     68.24       73.20      -4.97
     9.50 100.00  19.10     57.12       64.70      -7.58
     4.75  97.60   4.12     48.05       47.36       0.69
     2.36  86.02   1.62     41.29       34.57       6.71
     1.18  65.64   1.12     31.44       25.31       6.14
     0.60  42.07   0.82     20.21       18.67       1.54
     0.30  17.10   0.62      8.36       13.67      -5.30
     0.15   4.71   0.42      2.44       10.00      -7.57
  Fineness modulus of the blend: 5.05
  Root-mean-square deviation from the 0.45-power line (maximum size 25 mm): 5.13 percentage points


Saved to results/example_blend.csv
```

**Consistency** of six made-up sand samples:

```
Fineness modulus tolerance: 0.2   Base value: mean of up to 10 preceding samples
sample_id       date   fm  base_fm  difference flag
       S1 2026-03-02 2.78        -           -     
       S2 2026-03-09 2.83     2.78        0.05   ok
       S3 2026-03-16 2.70     2.80       -0.10   ok
       S4 2026-03-23 2.82     2.77        0.05   ok
       S5 2026-03-30 3.14     2.78        0.36 FLAG
       S6 2026-04-06 2.80     2.85       -0.05   ok

Samples flagged: 1 of 6

Saved to results/example_consistency.csv
```

## Installation

Python 3.10 or later.

```
pip install -r requirements.txt
python -m pytest -q
```

## How it works

- **Analyze.** Percent retained is the mass on a sieve divided by the original sample mass (or by the sum of the masses if no original mass is given). Percent passing is 100 minus the cumulative percent retained. The fineness modulus is the sum of the cumulative percent retained on the 150 µm, 300 µm, 600 µm, 1.18 mm, 2.36 mm, 4.75 mm, 9.5 mm, 19 mm, 37.5 mm, 75 mm and 150 mm sieves, divided by 100.
- **Nothing is interpolated.** If a sieve of that series was not used and its value is not certain, it is left out, the fineness modulus is marked PARTIAL and the missing sieves are listed. A value is certain only above a sieve that everything passed (100) or below a sieve that nothing passed (0).
- **Check.** Each sieve of the grading is compared with its limits. A value exactly on a limit passes. A sieve of the grading that was not tested counts as not passing.
- **Blend.** Combined percent passing is the mass-weighted average of the aggregates on each sieve. The power line is `100 × (d / D)^0.45` for sieve opening `d` and maximum size `D`. The search tries the first aggregate at 0 to 100 percent in steps of 1 and keeps the smallest root-mean-square deviation from the line (`--optimise rms`), or the smallest total amount outside a band from the gradings file (`--optimise band --band NAME`).
- **Consistency.** Each sample's fineness modulus is compared with a base value: the one given with `--base`, or the mean of up to 10 preceding samples. A difference of more than 0.20 is flagged.

The formulas and the choices behind them are in [docs/METHOD.md](docs/METHOD.md).

## Inputs

A CSV file with one row per sieve. List the sieves of each sample from the largest opening to the smallest. Lines starting with `#` are ignored.

With masses (the pan row is required, as `pan` or `0`; `original_mass_g` is optional and enables the mass check):

```
sample_id,sieve_mm,mass_retained_g,original_mass_g
```

Or with percent passing directly (no pan row):

```
sample_id,sieve_mm,percent_passing
```

An optional `date` column is shown by `consistency`. For `consistency`, put the samples in the order tested. For `blend`, every aggregate needs a result on every sieve used by any aggregate in the blend; several files can be given.

The tool stops with a message when sieves are out of order, a mass is negative, the pan is missing, or a grading or sample name is unknown.

## The gradings file and how to add your own

Limits are in `config/gradings.yaml`. Three gradings are shipped as **starting values**: `c33-fine`, `c33-57` and `c33-67`. They are the author's transcription of the commonly cited ASTM C33 limits. **Confirm every number against the current edition before use.**

To add an agency or project grading, add a block with a new name and use it with `--grading`:

```
my-agency-grading:
  description: free text
  limits:                       # sieve opening in mm: [lower, upper] percent passing
    25: [100, 100]
    12.5: [40, 70]
    4.75: [0, 15]
  fineness_modulus: [2.3, 3.1]  # optional
```

A band for combined aggregate can be added the same way and used with `blend --optimise band --band NAME`. Tolerances (mass check 0.3%, fineness modulus 0.20, and others) are in `config/settings.yaml`; they are the author's reading or commonly cited values and are also to be confirmed.

## Limitations

- **Limits are transcriptions to be confirmed**, not a checked copy of any edition of a standard. The same holds for the mass tolerance and the fineness modulus tolerance.
- **No washing correction.** Material finer than 75 µm found by washing is not handled, and the 75 µm limit is not checked.
- **Grading only.** Recycled concrete aggregate has other requirements, such as absorption and contaminants, that this tool does not check. The same is true of soundness, abrasion and deleterious substances for any aggregate.
- **Unrounded comparison.** Values are compared with the limits without rounding; the specification may call for rounding first.
- **Working rules for sizes.** Nominal maximum size is taken from the test data (smallest sieve with at least 90 percent passing), which is not how ASTM C125 defines it.
- **Partial fineness modulus.** A coarse aggregate not tested on the fine sieves gets a partial value that is lower than the true one.
- **The power line is a reference**, not a requirement; the blend search looks at grading only.
- **The example results are made up.** The tool has not been run on real test records.

## References

- ASTM C136/C136M, *Standard Test Method for Sieve Analysis of Fine and Coarse Aggregates*.
- ASTM C33/C33M, *Standard Specification for Concrete Aggregates*.
- ASTM C125, *Standard Terminology Relating to Concrete and Concrete Aggregates*.

Consult the current edition of each. No text from the standards is reproduced here.

## About

Written by Mohammad Shahjalal, Ph.D. student in Industrial Engineering, Lamar University. The first version was written with AI coding assistance.

## Licence

MIT Licence (see [LICENSE](LICENSE)).
