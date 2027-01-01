# Method

All percentages are by mass. Sieve openings are in millimetres. Nothing is rounded before a comparison; tables are rounded to two decimals for display only.

## 1. Sieve analysis (`analyze`)

For each sample, with `m_i` the mass retained on sieve `i` (largest sieve first) and `m_pan` the mass in the pan:

```
basis               = original dry mass, if given; otherwise sum(m_i) + m_pan
percent retained_i  = 100 × m_i / basis
cumulative retained = running sum of percent retained, from the largest sieve down
percent passing_i   = 100 − cumulative retained_i
```

When the original mass is given and differs from the sum of the fractions, the difference ends up in the percent passing the finest sieve. Using the original mass as the basis is the author's reading of ASTM C136 and should be confirmed.

**Mass check.** `100 × |sum of fractions − original mass| / original mass` must not exceed `mass_tolerance_percent` (default 0.3, the author's reading of the test method, to be confirmed). Without an original mass the check is not done.

**Values on sieves that were not used.** Nothing is interpolated. A sieve that was not used has a known percent passing in two cases only: it is larger than a sieve that everything passed (100), or it is smaller than a sieve that nothing passed (0). In every other case the value is unknown.

**Fineness modulus.** The sum of the cumulative percent retained on 0.15, 0.3, 0.6, 1.18, 2.36, 4.75, 9.5, 19, 37.5, 75 and 150 mm, divided by 100. If a sieve of this series has no known value it is left out of the sum, the result is marked PARTIAL and the missing sieves are listed. A partial value is lower than the true one. In particular, a coarse aggregate tested only down to 2.36 mm with a little material passing gets a partial value; the tool does not assume 100 percent retained on the finer sieves.

**Sizes.** Maximum size is reported as the smallest sieve used that passes 100 percent. Nominal maximum size is reported as the smallest sieve used that passes at least `nominal_max_min_passing` percent (default 90). These are working rules applied to test data. ASTM C125 defines both terms through what a specification requires or permits to pass, so the specification governs.

## 2. Limit check (`check`)

For each sieve of the named grading, percent passing `p` is compared with the lower and upper limits `L` and `U`:

```
p < L  ->  LOW,  outside by L − p
p > U  ->  HIGH, outside by p − U
otherwise ok (a value exactly on a limit is ok)
```

A sieve of the grading with no known value for the sample is NOT TESTED and the sample is reported as outside the limits. If the grading has fineness-modulus limits, the fineness modulus is checked the same way; a partial fineness modulus is not checked and the sample is not reported as within the limits. Test methods commonly report percentages to the nearest whole number; this tool compares unrounded values, so a result such as 10.4 against an upper limit of 10 is HIGH here.

## 3. Blend (`blend`)

With proportions `w_j` (percent of total aggregate mass, adding up to 100) and `p_ij` the percent passing sieve `i` for aggregate `j`:

```
combined_i   = sum over j of (w_j / 100) × p_ij
power line_i = 100 × (d_i / D) ^ 0.45          (D = stated maximum size)
deviation_i  = combined_i − power line_i
RMS          = square root of the mean of deviation_i², over the sieves with d_i ≤ D
```

The sieves are all those used by any aggregate in the blend; every aggregate needs a known value on each, otherwise the command stops and names the gap. The fineness modulus of the blend is computed from the combined grading. The RMS depends on which sieves are in the stack, so compare blends only on the same set of sieves.

**Proportion search (two aggregates).** The share of the first aggregate is stepped from 0 to 100 percent in steps of 1. With `--optimise rms` the step with the smallest RMS is reported. With `--optimise band --band NAME` the step with the smallest total amount outside the band (sum of "outside by" over the band's sieves) is reported, ties going to the smaller RMS. The power line is a reference for dense packing, not a specification, and the closest blend is not necessarily the best concrete.

## 4. Consistency (`consistency`)

Samples are taken in file order, which must be the order tested. For sample `k` with fineness modulus `FM_k`:

```
base_k = the value given with --base, or
         the mean of the fineness modulus of up to 10 preceding samples
flag   if |FM_k − base_k| > 0.20
```

The first sample has no running base and is not judged. Flagged samples stay in the running mean. The tolerance 0.20 is the commonly cited limit for fine aggregate and the window of 10 is a setting; both are in `config/settings.yaml` and should be confirmed against the specification, which may define the base value differently.
