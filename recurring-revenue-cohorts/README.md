# Recurring Revenue, Churn and Cohort Retention

**Data:** UCI Online Retail (541,909 transaction lines, UK B2B gift wholesaler, Dec 2010 – Dec 2011). Run `python data/download_data.py` first.

**Method**
1. Net cancellations (invoices starting with "C") and exclude lines with no customer ID.
2. Treat each customer's monthly net spend as recurring revenue. December 2011 is excluded because it is a partial month.
3. Measure logo and revenue retention by cohort, Q1→Q4 churn, net and gross revenue retention (NRR, GRR), and customer concentration.

**Key results:** 4,291 customers. 37% of Q1 customers churned by Q4, yet NRR was 129% (GRR 68%). The Dec-2010 cohort kept 50% of its customers but 89% of its revenue. The top 1% of customers drove 29% of revenue, and the top 20% drove 73%.

**Recommendation:** Report churn and NRR side by side, so that expansion revenue does not hide churn. Keep a key-account watchlist for the top 1%.

**Limitations:** Spend is transactional, not contractual MRR. Seasonality (the Q4 peak) inflates NRR.
