# Factor Attribution and Regression Diagnostics

**Data:** Kenneth French daily data library. Fama–French 3 factors and 10 industry portfolios, Jan 2015 – Sep 2026, 2,953 days. Both files are included in `data/raw/`.

**Model:** For each industry i, regress its daily excess return on the three factors:

excess return(i) = alpha + b1·(Mkt−RF) + b2·SMB + b3·HML + error

Attribution: annualised excess return = alpha + Σ beta × average factor premium.

**Diagnostics:** OLS and Newey–West (10-lag) standard errors, Durbin–Watson, Breusch–Pagan, rolling 252-day betas, and out-of-sample R² (train 2015–2021, test 2022–2026). The model is also stress-tested on the 20 Feb – 23 Mar 2020 crash.

**Key results**
- Tech: 19.9% annual excess return, of which 14.5 pts is market beta and 4.8 pts is alpha (NW t = 2.75). R² is 0.94 in sample and 0.93 out of sample.
- Breusch–Pagan rejects homoskedasticity for 5 of 10 industries, and NW standard errors on HML are up to 1.8x OLS, so robust t-statistics are reported.
- Energy: out-of-sample R² falls to 0.27, and the rolling market beta ranges from −0.07 to 1.31.
- 2020 crash: losses are under-predicted for energy (−56% actual vs −48% fitted) and utilities (−38% vs −27%).

## Model note: assumptions, limitations, controls
- **Assumptions:** factor loadings are constant over the estimation window, and the residuals have no factor structure.
- **Limitations:** loadings are unstable for energy, utilities and telecoms, and the model under-predicts tail losses in a crisis. Three factors leave momentum and quality out.
- **Recalibration trigger:** re-estimate when the rolling beta moves more than 0.3 from the full-sample estimate, or when out-of-sample R² falls below half its in-sample value.
- **Use:** use the model for attribution and explanation, not for tail-risk limits. Pair it with stressed VaR.
