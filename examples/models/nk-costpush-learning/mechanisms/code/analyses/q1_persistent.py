"""Q1: why does a persistent cost-push shock move inflation and output differently
under learning than under full information? (shock_analysis.py does the work.)"""

from __future__ import annotations

from shock_analysis import main_for


def main():
    return main_for("eps_P", "Q1")


if __name__ == "__main__":
    for name, value in main():
        print(f"{name}: {value}")
