# Runtime consolidation candidate II

Base main: `7a57a440f9a472ddb26ef61c4d8311609cb9803c`. Prior candidate #51: `a7e451db47453a0728cb1dbead3e585f85cebafb` (standard CI passed). This extension incorporates thirteen additional individually green PRs, retaining the prior HTTP quota handling and adding #34 strict parsing. The original CI evidence applies to original heads only; the combined commit requires fresh tests.

- #34: `2499de74b6495485f4486db2a18cd75652bf4815`
- #35: `f7afbe0795760d79f35bb5700ed4dc6e4f851338`
- #36: `88fdb346051b05d6c1350b04f8a7b6916b6c95d1`
- #37: `2aeb9acee00d5ac293d864a860a51589e36e5098`
- #38: `27dc1dd3567d2a8c9074c762e58c192e6a82cb63`
- #39: `feed384dbd6b7c51e7c85f13f7950fda2b8c3130`
- #40: `3131aeaed0f9c5c67f9065863c8252b9d938e1a5`
- #41: `be7e117083644140ef31f9dbe4600572b393667f`
- #42: `37994926fdade6d5fe7b751a29be20fc84563342`
- #46: `00d26764a865db7cc9e15fb044f000495a824979`
- #47: `ab1b6e894951c11cb611173122f85e787add4e55`
- #48: `128b43197a047086bf86797a86235d66ab2f33c4`
- #50: `a576a083bc65cdc3caed33a44d31ce06a3a07930`

Excludes #49 (failed Python 3.13 job, rerun requested) and PostgreSQL prototypes (#43–45, #52 and descendants). No live integration approval. Require standard matrix, package smoke, dependency audit, independent review and current base evidence. Do not merge constituent PRs independently without reconciling this candidate.
