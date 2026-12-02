# Investigation workflow guide

For analysts using the UI. Everything shown is a prompt for review, not a finding of wrongdoing.

1. **Load data.** Data page: upload `accounts.csv` and `transactions.csv` (synthetic or authorized, anonymized only), read the quality report, then activate the dataset. Rejected rows are listed with reasons.
2. **See where to look.** Dashboard shows risk levels, rule counts and activity over time. Accounts page ranks accounts by rule score; filter by level or rule, and sort by model score to compare the two views.
3. **Open an account.** The account page lists the rules that fired, the points each added, the transactions behind them, the largest counterparties and the model's rank with its most unusual features. A score of 0 does not mean the account is safe.
4. **Explore connections.** The network explorer shows the account's neighbours. Edge thickness is value. Without direction in the dataset there are no arrowheads.
5. **Check candidate paths.** A path is a time-ordered chain of real transactions. It does not show that the same funds moved. Treat it as a lead.
6. **Open a case.** Select accounts, create a case, add notes, and attach transactions or paths as evidence. Evidence stays tied to transaction ids and is resolved from the dataset each time.
7. **Generate a report.** On the account page choose Generate report. The report has 13 sections, cites evidence ids for every fact, lists limitations, and leaves the decision to you. Export as HTML (prints to PDF) or JSON.
8. **Decide as a human.** The analyst section of the report is empty on purpose. Record your decision and reasoning in your own system; nothing here blocks accounts or freezes funds.
