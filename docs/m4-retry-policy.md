# M4 retry reference policy

The deterministic decision helper proposes bounded delay only for explicitly classified transient P0 reads. It never dispatches calls, waits, or authorizes a write. A scheduler must supply monotonic remaining time and account for actual attempt duration, add bounded jitter, revalidate current grants, and honor provider throttling. UNKNOWN external effects require reconciliation. This policy is not wired to the current engine.
