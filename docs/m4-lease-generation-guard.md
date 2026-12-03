# M4: prevent worker lease generation rollback or deletion

Protects ordinary DML against generation regression, not against privileged restore or table truncation. Clock policy and role restrictions remain separate.

Stacked on #52. Disposable prototype only. Pending CI and review.
