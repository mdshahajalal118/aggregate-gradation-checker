"""Command-line interface.

    python -m gradation.cli analyze examples/sieve_results.csv
    python -m gradation.cli check examples/sieve_results.csv --grading c33-57 --sample CA-57 --sample RCA-57
    python -m gradation.cli blend examples/sieve_results.csv --mix FA-1=40 CA-57=60 --max-size 25 --optimise rms
    python -m gradation.cli consistency examples/sand_series.csv
"""
import argparse

import pandas as pd

from . import __version__
from .blend import best_two, combine, common_table, deviation
from .consistency import consistency
from .limits import check_grading, get_grading, load_gradings, passes
from .sieve import GradationError, analyze, fineness_modulus, load_samples, load_settings


def show(df):
    print(df.round(2).to_string(index=False, na_rep="-"))


def save(df, path):
    if path:
        df.round(4).to_csv(path, index=False)
        print(f"\nSaved to {path}")


def fm_text(r):
    if not r["fm_missing"]:
        return f"{r['fm']:.2f}"
    gaps = ", ".join(f"{s:g}" for s in r["fm_missing"])
    return f"{r['fm']:.2f} PARTIAL - standard sieves not tested and left out of the sum: {gaps} mm"


def analyzed(args, wanted=None):
    """Read the file(s) and analyze the samples asked for (all by default), in order."""
    settings = load_settings(args.settings)
    samples = {}
    for path in ([args.file] if isinstance(args.file, str) else args.file):
        samples.update(load_samples(path))
    for sid in wanted or []:
        if sid not in samples:
            raise GradationError(f"Unknown sample '{sid}'. Samples in the file: {', '.join(samples)}.")
    return {sid: analyze(samples[sid], settings) for sid in (wanted or samples)}, settings


def cmd_analyze(args):
    results, _ = analyzed(args, args.sample)
    out = []
    for sid, r in results.items():
        print(f"Sample {sid}")
        show(r["table"])
        if r["pan_g"] is not None:
            print(f"  Pan: {r['pan_g']:g} g")
        print(f"  Fineness modulus: {fm_text(r)}")
        size = lambda v: "-" if v is None else f"{v:g} mm"
        print(f"  Maximum size: {size(r['max_size'])}   Nominal maximum size: {size(r['nominal_max_size'])}")
        m = r["mass_check"]
        if m:
            print(f"  Mass check: sum {m['sum_g']:g} g, original {m['original_g']:g} g, difference {m['difference_pct']:.2f}% "
                  f"(tolerance {m['tolerance_pct']}%): {'ok' if m['ok'] else 'NOT MET - repeat the test'}")
        else:
            print("  Mass check: not done (no original_mass_g given)")
        print()
        out.append(r["table"].assign(sample_id=sid, fineness_modulus=r["fm"]))
    save(pd.concat(out)[["sample_id"] + [c for c in out[0].columns if c != "sample_id"]], args.out)


def cmd_check(args):
    grading = get_grading(load_gradings(args.gradings), args.grading)
    results, _ = analyzed(args, args.sample)
    print(f"Grading: {grading['name']} ({grading['description']})\n")
    out = []
    for sid, r in results.items():
        table, fm = check_grading(r["passing"], grading, None if r["fm_missing"] else r["fm"])
        print(f"Sample {sid}")
        show(table)
        if fm:
            print(f"  Fineness modulus {fm['fm']:.2f}, limits {fm['lower']} to {fm['upper']}: {fm['status']}"
                  + (f" by {fm['outside_by']:.2f}" if fm["outside_by"] else ""))
        elif grading["fineness_modulus"]:
            print("  Fineness modulus: NOT CHECKED (standard sieves missing)")
        ok = passes(table, fm) and not (grading["fineness_modulus"] and not fm)
        print(f"  Result: {'within the grading limits' if ok else 'OUTSIDE the grading limits'}\n")
        out.append(table.assign(sample_id=sid))
    save(pd.concat(out)[["sample_id"] + list(out[0].columns[:-1])], args.out)


def cmd_blend(args):
    mix = {}
    for item in args.mix:
        name, _, pct = item.partition("=")
        try:
            mix[name] = float(pct)
        except ValueError:
            raise GradationError(f"Write each --mix item as SAMPLE=PERCENT, for example FA-1=40 (got '{item}').")
    if len(mix) < 2:
        raise GradationError("A blend needs two or more aggregates.")
    results, settings = analyzed(args, list(mix))
    exponent = settings["power_exponent"]
    table = common_table({sid: r["passing"] for sid, r in results.items()})

    def report(proportions, title):
        combined = combine(table, proportions)
        dev, rms = deviation(combined, args.max_size, exponent)
        full = table.assign(combined=combined).rename_axis("sieve_mm").reset_index().merge(dev[["sieve_mm", "power_line", "deviation"]], how="left")
        print(f"{title}: " + ", ".join(f"{k} {v:g}%" for k, v in proportions.items()))
        show(full)
        fm, missing = fineness_modulus(combined)
        print(f"  Fineness modulus of the blend: {fm_text({'fm': fm, 'fm_missing': missing})}")
        print(f"  Root-mean-square deviation from the {exponent}-power line (maximum size {args.max_size:g} mm): {rms:.2f} percentage points\n")
        return full

    full = report(mix, "Blend")
    if args.optimise:
        if args.optimise == "band" and not args.band:
            raise GradationError("--optimise band needs --band NAME (a grading in the gradings file).")
        band = get_grading(load_gradings(args.gradings), args.band) if args.optimise == "band" else None
        best = best_two(table, args.max_size, exponent, band)
        if band:
            print(f"Search in 1% steps for the best fit inside the band '{band['name']}': total amount outside {best['outside_band']:.2f}")
        else:
            print("Search in 1% steps for the smallest deviation from the power line")
        full = report({k: float(v) for k, v in best["proportions"].items()}, "Best blend")
    save(full, args.out)


def cmd_consistency(args):
    results, settings = analyzed(args)
    tol = settings["fm_tolerance"] if args.tolerance is None else args.tolerance
    table = consistency(list(results), [r["fm"] for r in results.values()], tol, args.base, settings["fm_base_window"])
    if any(r["date"] for r in results.values()):
        table.insert(1, "date", [r["date"] or "-" for r in results.values()])
    partial = [sid for sid, r in results.items() if r["fm_missing"]]
    base = f"{args.base}" if args.base is not None else f"mean of up to {settings['fm_base_window']} preceding samples"
    print(f"Fineness modulus tolerance: {tol}   Base value: {base}")
    show(table)
    print(f"\nSamples flagged: {int((table['flag'] == 'FLAG').sum())} of {len(table)}")
    if partial:
        print(f"WARNING: fineness modulus is partial (standard sieves missing) for: {', '.join(partial)}")
    save(table, args.out)


def main(argv=None):
    p = argparse.ArgumentParser(prog="gradation", description="Process aggregate sieve analyses and check them against grading limits.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    def common(s, many=False):
        s.add_argument("file", nargs="+" if many else None, help="sieve CSV: sample_id, sieve_mm, and mass_retained_g or percent_passing")
        s.add_argument("--settings", help="settings file (default config/settings.yaml)")
        s.add_argument("--out", help="save the table to this CSV file")

    a = sub.add_parser("analyze", help="percent retained and passing, fineness modulus, sizes, mass check")
    common(a)
    a.add_argument("--sample", action="append", help="sample id to report (repeatable; default all)")
    a.set_defaults(func=cmd_analyze)

    c = sub.add_parser("check", help="compare percent passing with a named grading")
    common(c)
    c.add_argument("--grading", required=True, help="name of a grading in the gradings file")
    c.add_argument("--sample", action="append", help="sample id to check (repeatable; default all)")
    c.add_argument("--gradings", help="gradings file (default config/gradings.yaml)")
    c.set_defaults(func=cmd_check)

    b = sub.add_parser("blend", help="combined grading of two or more aggregates and its deviation from the power line")
    common(b, many=True)
    b.add_argument("--mix", nargs="+", required=True, metavar="SAMPLE=PERCENT", help="proportions by mass, adding up to 100")
    b.add_argument("--max-size", type=float, required=True, help="maximum size D for the power line, mm")
    b.add_argument("--optimise", choices=["rms", "band"], help="search the two-aggregate proportion in 1 percent steps")
    b.add_argument("--band", help="grading name used as the target band with --optimise band")
    b.add_argument("--gradings", help="gradings file (default config/gradings.yaml)")
    b.set_defaults(func=cmd_blend)

    k = sub.add_parser("consistency", help="fineness modulus of a series of samples, in the order tested")
    common(k)
    k.add_argument("--tolerance", type=float, help="allowed difference from the base value (default from settings)")
    k.add_argument("--base", type=float, help="base fineness modulus; default is the running mean of preceding samples")
    k.set_defaults(func=cmd_consistency)

    args = p.parse_args(argv)
    pd.set_option("display.width", 200)
    try:
        args.func(args)
    except (GradationError, FileNotFoundError) as e:
        raise SystemExit(f"Error: {e}")


if __name__ == "__main__":
    main()
