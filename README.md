# Zhao Shen – Analytics Portfolio

Risk, credit, pricing, commercial and investment analytics projects in Python. Each project answers a business question, uses a transparent and reproducible method, and ends with a recommendation.

76 projects, grouped by area. Each folder has `analysis.py`, a `README.md` with the method, results and limitations, and `outputs/`.

### Markets, quant and model risk
| Project | Data | Key result |
|---|---|---|
| [Trading Risk Metrics Monitor](trading-risk-metrics-monitor) | FRED (real prices) | Daily VaR, SVaR, Greeks, stress and P&L explain (95% explained) for three desks; Excel VBA monitor matches Python on all 750 desk-days |
| [Clearing Margin: What-If and Change Attribution](clearing-margin-whatif) | FRED (real) | FHS margin rose 4.5x in the 2020 crash; volatility explained +$2.6m, member de-risking −$0.8m; what-if API |
| [FX ECN Liquidity and Execution Quality](fx-ecn-execution-quality) | Simulated | Tightest-quoting LP cost takers 67% more after one-sided last-look rejects; toxic-flow flag AUC 0.72 |
| [Multi-Asset Market Risk Engine](market-risk-engine) | FRED (real) | Oil was 25% of capital but ~60% of VaR; normal VaR failed its backtest |
| [VaR Model Validation](var-model-validation) | FRED (real) | Filtered HS passed Kupiec (p = 0.80); EWMA-normal rejected |
| [Trend Following Research](trend-following-research) | Currencies, Brent, US shares (real) | Best trend speed had a Sharpe ratio of 0.55 in the design period and -0.07 after; still gained in the worst quarters for shares |
| [Index Rebalance Engine](index-rebalance-engine) | 505 US shares, 619,040 prices (real) | A turnover buffer cuts trading by 44%; five corporate actions leave the index level unchanged |
| [Emerging Markets Currency Monitor](emerging-markets-currency-monitor) | The Economist, 27 countries, 2000–2026 (real) | Fast price rises warn of large currency falls, but mostly in Argentina and Turkey; valuation adds nothing |
| [Factor Attribution and Regression Diagnostics](factor-attribution-diagnostics) | Fama–French (real) | Tech alpha 4.8% a year (NW t = 2.75); energy beta unstable (−0.07 to 1.31) |
| [Factor Portfolio Construction](factor-portfolio-construction) | Fama–French (real) | Max drawdown −10.4% vs −16.5% equal weight; risk cut came from a value tilt |
| [Commodity Options Risk](commodity-options-risk) | Simulated | Delta-normal VaR understates a short-gamma book |
| [Counterparty Exposure and PFE](counterparty-exposure-pfe) | Simulated | Without netting the book breaches a £6m PFE limit; a CSA caps exposure |

### Credit, lending and banking
| Project | Data | Key result |
|---|---|---|
| [Independent Validation of a Credit PD Model](credit-model-independent-validation) | CreditScoring, 4,454 loans (real) | Submitted model rejected: part-time defaults 60% vs 36% predicted; corrected model lifts AUC from 0.78 to 0.84 |
| [Credit Portfolio Stress Test](credit-portfolio-stress-test) | UCI, 30,000 accounts (real) | AUC 0.76; expected loss +85% in a severe stress |
| [IFRS 9 Model Monitoring](ifrs9-model-monitoring) | Simulated | PD 4.6% vs 6.4% observed, traced to buy-to-let; re-performance found a £199k ECL error |
| [Global Credit Relative-Value Monitor](credit-relative-value-monitor) | Simulated | Spread model explains 89% of spreads; costs absorb about two thirds of the signal; portfolio DTS 0.90x index |
| [Credit Decisioning and IFRS 9 ECL](credit-decisioning-ifrs9) | Simulated | PD cut-off lifts NPV per applicant from £8 to £185; ECL 7.1% coverage |
| [Private Credit Underwriting and Waterfall](private-credit-underwriting) | Simulated | Downside breaches a 2.0x ICR covenant; junior IRR 13.9% → 2.4% |
| [Leveraged Credit Research: Alder Diagnostics](leveraged-credit-research) | Case study | Credit memo: downside leverage peaks at 7.2x with €195m liquidity; TLB recovers 93% vs notes 0%; TLB 21bp cheap to comparables |
| [LP Secondaries Pricing](lp-secondaries-pricing) | Case study | Bid of 86% of NAV gives 15% IRR; deferring half the price adds 4.7pts; the 2021 fund needs a 23% discount |
| [DCM Funding Comparables](dcm-funding-comparables) | Simulated | 7-year GBP issue at ~MS+140, 15bp cheaper than EUR all-in |
| [Liquidity and ALM Stress Lab](liquidity-and-alm) | Simulated | Liquidity ladder fixes WAM/WAL breaches; pension 95% rate-hedged |

### Investment, valuation and real assets
| Project | Data | Key result |
|---|---|---|
| [Software Acquisition Screening](software-acquisition-screening) | Simulated | 180 companies to a tested shortlist of 12; first choice priced at up to 3.0 times recurring revenue for a 25% return |
| [Renewables and Infrastructure Valuation](renewables-infrastructure-valuation) | Case study | £662m for three power assets, 77% contracted; a 10% equity return allows a bid of about £665m; formula-driven Excel model |
| [Mid-Market M&A Valuation: Fernhill](mid-market-ma-valuation) | Case study | QoE cuts EBITDA from £22.4m to £21.3m; DCF, comps, precedents and LBO give a £225–250m range (10.6–11.7x); formula-driven Excel model |
| [Music Publishing Catalogue Valuation](music-catalogue-valuation) | Case study | Statement checks, age-band decay curves and a work-level DCF value the catalogue at £35.7m vs a £59.1m ask (5.0% IRR); bid £32.9m plus an earn-out for a viral spike |
| [North Sea Asset DCF](north-sea-asset-dcf) | Case study | NPV10 $151m, IRR 21.2%; max bid $117m at a 12% hurdle |
| [London Office Investment Model](cre-office-investment-model) | Case study | 7.5% levered IRR; 10% needs ~50bp yield compression or a 6% lower price |
| [Portfolio and Fund Analytics](fund-analytics) | Simulated | Active fund IR only 0.08; low-vol fund captures 75% of falls |
| [GB Power Market Model](gb-power-market-model) | Simulated | +10 GW wind cuts merchant wind revenue by 23% |

### Operations, controls and compliance
| Project | Data | Key result |
|---|---|---|
| [Portfolio Transfer Operations](portfolio-transfer-operations) | Simulated | 13% of transfers have an exception but cause 81% of late ones; 60% follow a fixed rule |
| [International Tax Data Pipeline](international-tax-data-pipeline) | Simulated | Tax understated by £50k; four causes explain all 42 differences between ledger and returns |
| [Asset Due Diligence Screening](asset-due-diligence-screening) | Simulated | Finds all 26 true matches where exact-name search finds 13; 10 appear only when shares are combined |
| [Parcel Network Treasury Pack](parcel-network-treasury) | Simulated | Cash dips to £1.69m in week 8; one late customer breaks the £1.5m minimum; margin gap traced to South delivery cost and London price |
| [Fund Distribution Review](fund-distribution-review) | Simulated | Two thirds of asset growth is market, not sales; one UK product hides behind an on-target total |
| [Month-End Close Workbook](month-end-close-workbook) | Simulated | Three of 10 accounts agree; missing postings overstate profit by £18.5k; 2,126-formula Excel workbook |
| [Transformation Project Tracker](transformation-pmo-tracker) | Case study | Plan shows day 93 of 95, but only a 15% chance of finishing on time; two actions raise it to 87% |
| [Project Accounting and Margin Review](project-accounting-eac) | Simulated | Eight contracts: forecast margin 14.2% to 11.8%, one now loss-making; 30 ledger errors classified |
| [Continuing Care Performance Report](continuing-care-performance) | Simulated | One area's assessor wait explains most late cases; fixing it lifts on-time decisions from 79% to 83%; 15,505-formula Excel report |
| [Contract Register Automation](contract-register-automation) | Simulated | 99.5% of terms read from 400 contracts with none wrong; 11 sent to a person; 50 of 109 critical suppliers missing a clause |
| [Document Question Answering](document-question-answering) | Project reports | Right document in the top three for all 32 questions; sources shown; refuses when unsure; FastAPI service |
| [Operations Root Cause and Automation](operations-root-cause-automation) | Simulated | Missing intake details linked to 47% of late jobs; the 'bad' region was not the cause; daily exception tool |
| [Invoice and Expense Tracker](invoice-expense-tracker) | Simulated | 38 of 320 invoices need a query; 7 duplicates stopped before payment; formula-driven Excel tracker |
| [Freight Quoting and Invoice Audit](freight-quote-invoice-audit) | Simulated | 152 of 900 quotes below margin policy; £14.6k of overbilling held; Excel workbook and SOP |
| [Operational Resilience Tracker](operational-resilience-tracker) | Case study | No recovery gaps on paper, 4 in the exercise, three caused by identity recovery; Excel tracker |
| [Narrative Monitoring](narrative-monitoring) | Simulated | Coordinated posts flagged at 98% precision vs 64% for a simple rule; coding kappa 0.73 to 0.84 |
| [Merchandising Stock Reconciliation and Sell-Through](merch-stock-reconciliation) | Simulated | 81 of 525 SKUs disagree; 70% are timing or returns, 6 are EAN errors, 14 lines escalated; formula-driven Excel workbook and SOP |
| [Reconciliation and Control Testing](reconciliation-and-controls) | Simulated | All 198 breaks found, 99.5% classified correctly; 25/25 control test |
| [Business Energy Quote Builder and Meter Data Checks](business-energy-quote-builder) | Case study | Checks caught 100% of bad half-hours; one agent caused 54%; flat rate under-priced 19 of 40 sites |
| [Trade Data Quality Rules in SQL](trade-data-quality-sql) | Simulated | 100% recall, 85% precision; one feed caused half the issues |
| [Risk Alert Triage](risk-alert-triage) | Simulated | 1,947 reports deduplicated at 93% precision; 85% fewer alerts with every serious nearby incident still escalated |
| [Performance and Variance Analysis](insurance-performance-variance) | Simulated | Loss ratio +5.8 pts: 1.6 mix, 4.2 underlying |

### Data, commercial and FP&A
| Project | Data | Key result |
|---|---|---|
| [Health Economic Model](health-economic-model) | Illustrative inputs | £54,400 per QALY at list price; a 37% lower price meets £35,000; Python and Excel match |
| [Heat Pump Policy Costing](heat-pump-policy-costing) | Ofgem and Boiler Upgrade Scheme inputs, stated assumptions | A heat pump saves about £239 a year at January prices; a higher grant buys more installations per pound than cheaper electricity |
| [Energy Trade Outlook](energy-trade-outlook) | Our World in Data, Brent and WTI (real) | China drove 241 of 293 million tonnes of oil import growth; forecasts to 2027 with ranges from 585 back-tests |
| [Motor Insurance Pricing](motor-insurance-pricing-glm) | freMTPL2, 677,991 policies (real) | Flat-rate loss ratio runs from 30% to 177% by risk decile; a partner's 10% discount is not supported |
| [Payments Management Accounts](payments-management-accounts) | Simulated | Volume beat budget but a falling take rate cost £1.5m; driver forecast error 1.5% vs 4.7% |
| [Procurement Spend and Savings](procurement-spend-analysis) | Simulated | £7.9m savings list is £4.8m without double counting and £2.8m realistic |
| [Universal Credit Income Gap](universal-credit-income-gap) | GOV.UK rates, simulated households | £7.2m a year of missing support found and explained by cause; 198 larger families still paid under the old two-child limit |
| [Public Spending Survey](public-spending-survey) | General Social Survey, 2,348 adults (real) | Education first at 77%; 28 of 36 group differences are reliable after correction |
| [Online Store Conversion](online-store-conversion) | UCI, 12,205 visits (real) | New visitors buy more often than returning ones; a page test needs 8,809 visits a version to find a 10% gain |
| [Pupil Progress Multilevel Model](pupil-progress-multilevel) | Real pupil scores | 1,721 pupils in 60 schools: the gap for poorer schools doubles over five years; 13% of variation is between schools |
| [Regeneration Economic Impact](regeneration-economic-impact) | Case study | 2,054 gross jobs become 1,207 additional jobs (80% range 898 to 1,397) |
| [Promotion Effectiveness and Demand-Model Monitoring](promotion-effectiveness) | Simulated | Half price: 168% gross uplift, 54% net; bias alert fired one week after a competitor launch |
| [Rail Bookings Metrics Layer and GTV Dashboard](rail-bookings-metrics-layer) | Simulated | dbt-style SQL models with 16 data tests; GTV +31.4%: 71% volume, 12% fare mix, 6% FX; app-store customers retain 17.5% at month 12 vs 11.0% from paid search |
| [In-Store Retail Media Campaign Uplift](retail-media-campaign-uplift) | Simulated | Naive reads showed +22% and +108%; matched controls give +8.8% (CI 7.6–10.0%); stores with under-playing screens gained only +3.8% |
| [Department Cost Budget and Q3 Reforecast](event-cost-budget-reforecast) | Case study | Costs look on budget only because a cancelled event and deferred marketing offset £6.9m of overspend; reforecast lands £3.7m over; formula-driven Excel pack |
| [KPI and Forecasting Dashboard](kpi-and-forecasting-dashboard) | UCI Online Retail (real) | 27.5% of rows cleaned; 6 anomalies flagged; weekly WAPE 13% |
| [Recurring Revenue and Cohort Retention](recurring-revenue-cohorts) | UCI Online Retail (real) | 129% NRR hid 37% customer churn; top 1% = 29% of revenue |
| [B2B Partner Funnel and CRM Analytics](b2b-partner-funnel-analytics) | Simulated | Partners: 27% of leads, 58% of ARR; 7 dormant partners; historical conversion cuts forecast error from 96% to 29% |
| [Pricing and Discount Analysis](pricing-and-discount-analysis) | UCI Online Retail (real) | 4% of lines = 37% of revenue; naive elasticity is a tariff artefact |
| [Customer Value Prioritisation](customer-value-prioritisation) | UCI Online Retail (real) | Top 20% by value at risk hold 51% of it |
| [Commercial Performance Diagnostic](commercial-performance-diagnostic) | UCI Online Retail (real) | Order frequency explains the gap in 5 of 6 lagging markets; ~£60k upside |
| [International Market Expansion](international-market-expansion) | UCI Online Retail (real) | France, Germany, Switzerland robust top 3; NL and Ireland concentrated |
| [Workforce Capacity Plan](workforce-capacity-plan) | UCI Online Retail (real) | P80 staffing cuts understaffed days from 68% to 18% |
| [Service Performance and Partner QBR](service-performance-qbr) | Simulated | Pilot cut peak cancellations from 10.0% to 6.7% |

## Quick start
```bash
pip install -r requirements.txt
python data/download_data.py              # downloads the two UCI datasets (FRED and Fama–French data are included)
python market-risk-engine/analysis.py     # or any other project folder
# credit-decisioning-ifrs9 has its own steps: see its README
pytest -q                                 # checks key results
```

## Repository structure
```
common/              shared data loaders, statistical tests and chart helpers
data/                FRED price files and a script that downloads the UCI datasets
<project>/           analysis.py, README.md and outputs/ (summary.json, evidence.csv, charts)
tests/               checks that key results are reproduced
```

## Data sources
- FRED, Federal Reserve Bank of St. Louis: S&P 500, Nasdaq Composite, WTI crude oil, USD/GBP
- Kenneth French Data Library: Fama–French 3 factors and 10 industry portfolios (daily)
- UCI Machine Learning Repository: *Default of Credit Card Clients*; *Online Retail* (both CC BY 4.0)

Projects marked *Simulated* or *Case study* use generated data with fixed random seeds or illustrative assumptions; each README says so. The others use real public data.

## Contact
Zhao Shen · London, UK · zhaoshen0625@gmail.com
