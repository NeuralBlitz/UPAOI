# M4: constrain lease acquisition to existing execution streams

Enforces referential integrity; this is a proposed incompatible migration. Existing standalone lease tests and callers that acquire before creating streams must be migrated before consolidation.

Stacked on #52. Disposable prototype only. Pending CI and independent security review; never apply to production.
