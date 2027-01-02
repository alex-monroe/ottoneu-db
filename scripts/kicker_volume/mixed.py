"""REML for a linear mixed model with crossed random intercepts (numpy/scipy only)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.linalg import cho_solve, cholesky, solve_triangular
from scipy.optimize import brentq, minimize
from scipy.stats import chi2


@dataclass
class Fit:
    sd: dict[str, float]          # random-effect SDs, in units of y
    resid_sd: float
    beta: np.ndarray
    beta_cov: np.ndarray
    blup: dict[str, pd.Series]
    deviance: float               # -2 x restricted log-likelihood

    @property
    def beta_se(self) -> np.ndarray:
        return np.sqrt(np.diag(self.beta_cov))


class MixedModel:
    """y = X b + sum_k Z_k u_k + e, with u_k ~ N(0, sd_k^2 I)."""

    def __init__(self, x: np.ndarray, groups: dict[str, pd.Series]):
        self.names = list(groups)
        self.x = np.asarray(x, float)
        self.n, self.p = self.x.shape
        self.levels, blocks, idx = {}, [], []
        for k, name in enumerate(self.names):
            codes, levels = pd.factorize(groups[name])
            self.levels[name] = levels
            blocks.append(sparse.csr_matrix(
                (np.ones(self.n), (np.arange(self.n), codes)), (self.n, len(levels))))
            idx += [k] * len(levels)
        self.idx = np.array(idx)
        self.z = sparse.hstack(blocks).tocsr()
        self.xtx = self.x.T @ self.x
        self.ztz = (self.z.T @ self.z).toarray()
        self.ztx = self.z.T @ self.x

    def set_y(self, y) -> MixedModel:
        self.y = np.asarray(y, float)
        self.xty, self.zty, self.yty = self.x.T @ self.y, self.z.T @ self.y, self.y @ self.y
        return self

    def _solve(self, theta: np.ndarray):
        """theta_k = sd_k / resid_sd; a zero drops the term exactly."""
        lam = theta[self.idx]
        keep = lam > 0
        lam = lam[keep]
        a = self.ztz[np.ix_(keep, keep)] * lam[:, None] * lam[None, :]
        a[np.diag_indices_from(a)] += 1
        zx, zy = self.ztx[keep] * lam[:, None], self.zty[keep] * lam
        c = cholesky(a, lower=True, check_finite=False) if keep.any() else np.zeros((0, 0))
        azx = cho_solve((c, True), zx) if keep.any() else zx
        s = self.xtx - zx.T @ azx
        beta = np.linalg.solve(s, self.xty - azx.T @ zy)
        r = zy - zx @ beta
        u = cho_solve((c, True), r) if keep.any() else r
        rss = self.yty - beta @ self.xty - u @ zy
        s2 = rss / (self.n - self.p)
        dev = (2 * np.log(np.diag(c)).sum() + np.linalg.slogdet(s)[1]
               + (self.n - self.p) * (1 + np.log(2 * np.pi * s2)))
        return dev, s2, beta, s, u * lam, keep

    def _objective(self, phi: np.ndarray) -> tuple[float, np.ndarray]:
        """-2 REML and its exact gradient in phi_k = (sd_k / resid_sd)^2.

        Working in the variance keeps the gradient informative at zero, where the
        gradient in the sd vanishes and an optimiser can stall.
        """
        lam = np.sqrt(np.maximum(phi, 0))[self.idx]
        a = self.ztz * lam[:, None] * lam[None, :]
        a[np.diag_indices_from(a)] += 1
        c = cholesky(a, lower=True, check_finite=False)
        half = lambda m: solve_triangular(c, m, lower=True, check_finite=False)
        hz, hx, hy = half(self.ztz * lam[:, None]), half(self.ztx * lam[:, None]), half(self.zty * lam)
        s = self.xtx - hx.T @ hx
        s_inv = np.linalg.inv(s)
        beta = s_inv @ (self.xty - hx.T @ hy)
        zvx = self.ztx - hz.T @ hx
        zpy = self.zty - hz.T @ hy - zvx @ beta
        s2 = (self.yty - hy @ hy - beta @ (self.xty - hx.T @ hy)) / (self.n - self.p)
        zpz = np.diag(self.ztz) - (hz**2).sum(0) - ((zvx @ s_inv) * zvx).sum(1)
        dev = (2 * np.log(np.diag(c)).sum() + np.linalg.slogdet(s)[1]
               + (self.n - self.p) * (1 + np.log(2 * np.pi * s2)))
        return dev, np.bincount(self.idx, zpz - zpy**2 / s2)

    def optimise(self, fixed: dict[str, float] | None = None) -> tuple[float, np.ndarray]:
        fixed = fixed or {}
        free = [k for k, n in enumerate(self.names) if n not in fixed]
        phi = np.array([fixed.get(n, 0.0) ** 2 for n in self.names], float)
        scale = 0.01  # typical phi; puts the search on a unit scale

        def f(v):
            phi[free] = v * scale
            dev, grad = self._objective(phi)
            return dev, grad[free] * scale

        res = minimize(f, np.full(len(free), 0.5), jac=True, method="L-BFGS-B",
                       bounds=[(0, None)] * len(free), options={"ftol": 1e-10, "gtol": 1e-3})
        phi[free] = res.x * scale
        theta = np.sqrt(phi)
        return self._solve(theta)[0], theta

    def fit(self) -> Fit:
        dev, theta = self.optimise()
        _, s2, beta, s, u, keep = self._solve(theta)
        full = np.zeros(len(self.idx))
        full[keep] = u
        return Fit(
            sd={n: float(t * np.sqrt(s2)) for n, t in zip(self.names, theta)},
            resid_sd=float(np.sqrt(s2)), beta=beta,
            beta_cov=np.linalg.inv(s) * s2,
            blup={n: pd.Series(full[self.idx == k], index=self.levels[n])
                  for k, n in enumerate(self.names)},
            deviance=dev)

    def test(self, fit: Fit, name: str, ci: bool = True) -> dict[str, float]:
        """Boundary-corrected LRT that sd=0, and a 95% profile interval for the sd."""
        dev0 = self.optimise({name: 0.0})[0]
        lr = max(dev0 - fit.deviance, 0.0)
        out = {"sd": fit.sd[name], "lr": lr, "p": 0.5 * chi2.sf(lr, 1) if lr > 1e-4 else 1.0}
        if ci:
            hat = fit.sd[name] / fit.resid_sd

            def g(t):
                return self.optimise({name: t})[0] - fit.deviance - chi2.ppf(0.95, 1)

            out["lo"] = 0.0 if g(0.0) < 0 else brentq(g, 0, hat, xtol=2e-3) * fit.resid_sd
            hi = max(hat * 2, 0.1)
            while g(hi) < 0:
                hi *= 1.5
            out["hi"] = brentq(g, hat, hi, xtol=2e-3) * fit.resid_sd
        return out
