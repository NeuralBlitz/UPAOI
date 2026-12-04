# M4 combined lease and effect lifecycle

Stacked on #52 (`e5be805ca502c841bcd099da295902f8025925d9`). Source heads verified before assembly:
- #53: `fa846609a42db318eefc26de550d4bbf57712874`
- #54: `6d5d6e89c403eee8356b6e674157208ae60eab87`
- #56: `995da5a028205b97cf6405806081ce9979e7ef09`

All fifteen constituent CI jobs were successful at those revisions. This candidate adds a combined migration and regression workflow that tests registration, renewal, retirement, stale-owner rejection, unknown-effect quarantine, reconciliation and journal consistency. A synthetic receipt digest is not independent proof of external execution. The test uses one database session and rolled-back synthetic data. No live provider calls, production migration, or permission grants. Concurrent execution, role enforcement, independent review and restore verification remain separate gates. Do not merge the constituent branches twice; reconcile after acceptance.
