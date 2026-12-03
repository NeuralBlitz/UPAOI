# M4: prohibit update and delete of journal event rows

Defense in depth against accidental or authorized DML mutations; table owners/superusers can disable triggers. This is not cryptographic immutability.

Stacked on #52. Disposable prototype only. Pending CI and review.
