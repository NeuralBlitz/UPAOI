# M4 deterministic lifecycle projection

The pure projection rejects gaps, foreign streams and invalid lifecycle transitions. It models lifecycle records only, not step outputs or effect recovery. It is independent of the database prototypes and has not been wired into the engine. The FAILED-to-RUNNING transition never constitutes authorization for replaying an external effect. Extend with typed step events and compare persisted projections against replay before production adoption.
