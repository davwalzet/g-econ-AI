"""Parameters of the TANK-H model: defaults, metadata, and the internal calibration of chi.

model.tex, section Parameters. chi is calibrated internally so that steady-state hours
are N = 1 (chi = MC / (1 - h)), unless a value is given explicitly: pass chi to hold it
fixed (for example when switching off a modification with other parameters held fixed).
"""

from __future__ import annotations

DEFAULTS = {
    "beta": 0.99,      # discount factor (quarterly; 4% annual real rate)
    "phi": 1.0,        # inverse Frisch elasticity
    "chi": None,       # weight of hours in utility; None = calibrated so that N = 1
    "epsilon": 6.0,    # elasticity of substitution between goods (20% markup)
    "psi": 58.25,      # Rotemberg cost; (epsilon - 1)/psi = 0.0858 = Calvo slope with theta = 0.75
    "lam": 0.2,        # share of hand-to-mouth households
    "h": 0.5,          # external habit
    "phi_pi": 1.5,     # Taylor rule: response to inflation
    "phi_y": 0.125,    # Taylor rule: response to output (0.5 annualized)
    "rho_a": 0.9,      # technology persistence
    "sigma_a": 0.007,  # technology innovation std. dev.
    "rho_m": 0.5,      # policy shock persistence
    "sigma_m": 0.0025, # policy shock std. dev. (25 bp quarterly = 100 bp annualized)
}

PARAMETERS = {
    "beta": dict(description="discount factor", range=(0.0, 1.0), validated=(0.98, 0.995)),
    "phi": dict(description="inverse Frisch elasticity of labor supply", range=(0.0, None),
                validated=(0.2, 5.0)),
    "chi": dict(description="weight of hours in utility; None: calibrated so that N = 1",
                range=(0.0, None), validated=None),
    "epsilon": dict(description="elasticity of substitution between goods", range=(1.0, None),
                    validated=(3.0, 11.0)),
    "psi": dict(description="Rotemberg price adjustment cost", range=(0.0, None),
                validated=(10.0, 200.0)),
    "lam": dict(description="share of hand-to-mouth households", range=(0.0, 1.0),
                validated=(0.0, 0.3)),
    "h": dict(description="external habit in consumption", range=(0.0, 1.0),
              validated=(0.0, 0.7)),
    "phi_pi": dict(description="Taylor-rule response to inflation", range=(None, None),
                   validated=(1.1, 3.0)),
    "phi_y": dict(description="Taylor-rule response to output (quarterly)", range=(0.0, None),
                  validated=(0.0, 0.5)),
    "rho_a": dict(description="persistence of technology", range=(0.0, 1.0),
                  validated=(0.0, 0.99)),
    "sigma_a": dict(description="std. dev. of the technology innovation", range=(0.0, None),
                    validated=(0.0, 0.05)),
    "rho_m": dict(description="persistence of the policy shock", range=(0.0, 1.0),
                  validated=(0.0, 0.9)),
    "sigma_m": dict(description="std. dev. of the policy shock (quarterly rate)",
                    range=(0.0, None), validated=(0.0, 0.01)),
}


def resolve(params: dict | None = None) -> dict:
    """Defaults updated with params, chi calibrated if not given. Unknown names raise."""
    params = dict(params or {})
    bad = sorted(set(params) - set(DEFAULTS))
    if bad:
        raise ValueError(f"Unknown parameter(s) {bad}. Valid names: {sorted(DEFAULTS)}")
    p = dict(DEFAULTS)
    p.update(params)
    for name, meta in PARAMETERS.items():
        if name == "chi" and p[name] is None:
            continue
        lo, hi = meta["range"]
        v = float(p[name])
        if (lo is not None and v < lo) or (hi is not None and v >= hi):
            raise ValueError(f"{name} = {v} is outside its admissible range {meta['range']}")
        p[name] = v
    if p["chi"] is None:
        p["chi"] = steady_marginal_cost(p) / (1.0 - p["h"])
        p["chi_calibrated"] = True
    else:
        p["chi_calibrated"] = False
    return p


def steady_marginal_cost(p: dict) -> float:
    """MC = (epsilon - 1)/epsilon: the Phillips curve (7) at Pi = 1."""
    return (p["epsilon"] - 1.0) / p["epsilon"]


def metadata_parameters() -> dict:
    out = {}
    for name, meta in PARAMETERS.items():
        out[name] = {"description": meta["description"], "default": DEFAULTS[name],
                     "range": meta["range"], "validated": meta["validated"]}
    return out
