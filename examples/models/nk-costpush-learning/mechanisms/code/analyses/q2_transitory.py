"""Q2: why does a transitory cost-push shock move inflation and output differently
under learning than under full information? (shock_analysis.py does the work.)"""

from __future__ import annotations

from shock_analysis import main_for


def main():
    return main_for("eps_T", "Q2")


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
