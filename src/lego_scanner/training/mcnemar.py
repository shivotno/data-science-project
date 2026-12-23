"""Vergleicht zwei Modelle auf denselben Testbildern mit dem McNemar-Test.

Eingabe sind die beiden vorhersagen.csv aus evaluate_classifier.py.
Ausgewertet wird getrennt nach Kamera (senkrecht / schraeg).

b = Bilder, die nur Modell A richtig erkennt
c = Bilder, die nur Modell B richtig erkennt
Bilder, bei denen beide richtig oder beide falsch liegen, spielen keine Rolle.

Start:
    uv run python -m lego_scanner.training.mcnemar <csv_a> <csv_b>
"""

import argparse
from math import comb

import pandas as pd


def mcnemar_p(b, c):
    """Exakter McNemar-Test (zweiseitig).

    Sind beide Modelle gleich gut, ist jeder Fall, bei dem nur eins richtig
    liegt, wie ein Münzwurf. Der p-Wert ist die Wahrscheinlichkeit, bei
    b + c Würfen ein mindestens so ungleiches Ergebnis zu bekommen.
    """
    n = b + c
    if n == 0:
        return 1.0
    p = 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / 2**n
    return min(p, 1.0)


def main():
    parser = argparse.ArgumentParser(description="Zwei Modelle mit dem McNemar-Test vergleichen.")
    parser.add_argument("csv_a", help="vorhersagen.csv von Modell A")
    parser.add_argument("csv_b", help="vorhersagen.csv von Modell B")
    parser.add_argument("--name-a", default="C-senkrecht")
    parser.add_argument("--name-b", default="C-schraeg")
    args = parser.parse_args()

    df_a = pd.read_csv(args.csv_a)
    df_b = pd.read_csv(args.csv_b)

    # Beide Dateien über den Bildnamen zusammenführen
    df = df_a.merge(df_b, on=["file", "kamera"], suffixes=("_a", "_b"))
    if not len(df) == len(df_a) == len(df_b):
        raise SystemExit("Die beiden Dateien enthalten nicht dieselben Testbilder.")

    for kamera in ["senkrecht", "schraeg"]:
        teil = df[df["kamera"] == kamera]
        richtig_a = teil["top1_richtig_a"] == 1
        richtig_b = teil["top1_richtig_b"] == 1

        b = int((richtig_a & ~richtig_b).sum())  # nur A richtig
        c = int((~richtig_a & richtig_b).sum())  # nur B richtig
        p = mcnemar_p(b, c)

        print(f"\n=== {kamera} ({len(teil)} Testbilder) ===")
        print(f"Top-1 {args.name_a}: {richtig_a.mean():.1%}")
        print(f"Top-1 {args.name_b}: {richtig_b.mean():.1%}")
        print(f"b (nur {args.name_a} richtig): {b}")
        print(f"c (nur {args.name_b} richtig): {c}")
        p_text = "< 0.0001" if p < 0.0001 else f"{p:.4f}"
        print(f"p-Wert: {p_text}", "-> signifikant" if p < 0.05 else "-> nicht signifikant")


if __name__ == "__main__":
    main()
