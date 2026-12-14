"""Q1: the monetary policy shock (eps_m): transmission to output, the two households,
inflation and the real rate."""

from shock_analysis import analyze

OUTCOMES = ["Y", "CR", "CH", "Pi", "rr"]


def main():
    out = analyze("eps_m", "Q1", OUTCOMES, "q1_monetary")
    return [("Q1 monetary: decompositions add up (max rel. error)", out["checks"]["max_add_up_error"])]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value:.2e}")
