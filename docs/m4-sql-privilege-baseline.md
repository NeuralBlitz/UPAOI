# M4: deny ambient public database function execution

Revokes default PUBLIC access to the existing prototype tables and functions. Does not grant an application role or solve tenant authentication; later migrations must explicitly revoke newly created functions.

Stacked on #52. Disposable prototype only. Pending CI and review.
