"""Q2: the technology shock (eps_a): transmission to output, hours, the two households
and inflation."""

from shock_analysis import analyze

OUTCOMES = ["Y", "N", "CR", "CH", "Pi"]


def main():
    out = analyze("eps_a", "Q2", OUTCOMES, "q2_technology")
    return [("Q2 technology: decompositions add up (max rel. error)", out["checks"]["max_add_up_error"])]


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value:.2e}")
