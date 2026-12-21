# Model cards (SYNTHETIC data — not real-world performance)
## Price anomaly / fair-price (ridge on log ppsf)
- Metrics: {'test_mape_synthetic': 0.0379, 'anomaly_precision_synthetic': 1.0, 'anomaly_recall_synthetic': 1.0, 'n_train': 599, 'n_test': 150, 'synthetic': True}
- Limits: synthetic Pune-like data; retrain on lawful real comparables before any user claim.
## Forecast (area CAGR scenarios)
- Backtest: {'horizon_years': 3, 'backtest_mape_synthetic': 0.0255, 'areas': 8, 'synthetic': True, 'note': 'Synthetic history; publish real backtest only on real data.'}
- Output always a range; widening spread with horizon; not investment advice.
## Lead score (logistic)
- Synthetic accuracy: 0.717
## Intent (naive Bayes)
- Labels: ['verify', 'forecast', 'visit', 'loan', 'negotiate', 'documents']; expand with real (consented) messages later.
