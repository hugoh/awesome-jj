# Sources

This repo was seeded on 2026-08-09 by merging prior "awesome jj" lists and
sweeping GitHub for active Jujutsu-related projects that neither list had
picked up. Recorded here so future maintainers know what went into the first
version and can judge what's worth re-sweeping for.

## Lists merged

- [chawyehsu/awesome-jj](https://github.com/chawyehsu/awesome-jj) — used as
  the base structure (categories, `awesome.re` badge, dated articles). At
  merge time: 8 stars, last commit 2026-07-10, 2 open issues.
- [Necior/awesome-jj](https://github.com/Necior/awesome-jj) — folded in the
  handful of entries not already covered by chawyehsu's list (the
  [jj-workshop](https://github.com/jkoppel/jj-workshop) tutorial, the
  [list of popular Jujutsu aliases](https://www.lysator.liu.se/~axl/jj-aliases/)).
  At merge time: 151 stars, last commit 2026-02-08 (~6 months stale).

## Lists considered and excluded

- [KANE-99/awesome-jj](https://github.com/KANE-99/awesome-jj) — despite the
  name, this is a personal jj workflow guide/script repo, not a curated
  awesome-list. Not a merge candidate.
- `jianzi123/awesomeJJ`, `gwongibeom/awesome-jjambbong` — unrelated to
  Jujutsu VCS (name collision only).

## Active-project sweep

Searched GitHub's `jujutsu` topic sorted by most-recently-pushed (2026-08-09)
to find projects missing from both source lists. Most of what surfaced was
already covered by chawyehsu's list; the genuinely new, substantive additions
folded into `README.md` were:

`jjq`, `jjx`, `jujutsu.nvim`, `jjwsm.nvim`, `juju` (Helix), `zsh-jj`, `jip`,
`jx`, `jj-navi`, `jif`, `blazingjj`, `jutsu`, `jujutsu-gi`, `jj-commit`,
`sesh`, `weiff`, `renri`, `vcs-toolkit-rs`, `garami`, and the maintainer's own
[`hrd`](https://github.com/hugoh/hrd) and
[`jj-trim`](https://github.com/hugoh/jj-trim).

Repos surfaced by the sweep but deliberately left out as too early-stage,
vague, or not actually jj-specific (dotfiles repos, single-purpose forks,
unrelated tools that merely mention jj in passing): `treq-dev/treq`,
`netresearch/jujutsu-workflow-skill`, `swissgrammie/jjhouse`,
`Divyxnk44x/jjtask`, `sjawhar/knives`, `MachineWisdomAI/fava-trails`, and
assorted personal dotfiles repos. Revisit these if they mature.

## Re-sweeping (automated as of 2026-08-09)

The jj ecosystem moves fast — the sweep above found ~50 pushes to jj-tagged
repos in the preceding two weeks alone. The one-time manual sweep this file
documents has been superseded by an automated one: `.github/workflows/discovery.yml`
runs `src/awesome_jj_tools/discover.py` (GitHub + GitLab + Codeberg topic
search, crates.io's `jj-lib` reverse-dependencies, plus a staleness check on
existing entries) every two weeks and files a `discovery-report` issue. See
[AGENTS.md](AGENTS.md) for how that report gets triaged into `data/entries.yaml`.

This section stays as historical record of what shipped in the first version;
new discoveries are logged below under "Re-sweeps" as they're triaged, not
folded back into the "Active-project sweep" section above.

### Re-sweeps

- **2026-08-09**: Added `0xferrous/jj-conflict.nvim`, `larpios/jj-conflict.nvim`,
  `algmyr/vcsigns.nvim` (VCS-agnostic Neovim sign gutter, borderline against
  the jj-specific bar but included), `doprz/jujutsu.nvim`,
  `krisajenkins/neojj`, and `martint/kata`, all from the "Still outstanding"
  discovery report. Two name collisions with already-listed entries
  (`jujutsu.nvim`, `jj-conflict.nvim`) — disambiguated all four affected
  entries as `<author>/<repo>`. Also created
  [`data/ignored.yaml`](data/ignored.yaml) and added the "Lists considered
  and excluded" repos from above (`chawyehsu/awesome-jj`, `KANE-99/awesome-jj`,
  `jianzi123/awesomeJJ`, `gwongibeom/awesome-jjambbong`) so they stop
  resurfacing in every discovery report — deliberately *not* added: the
  "too early-stage" repos from the Active-project sweep above, which should
  keep reappearing until revisited.
- **2026-09-22**: André Arko's ["Beyond jj: config & tools ecosystem"](https://andre.arko.net/2026/09/16/beyond-jj-config-and-tools-ecosystem/)
  (09/2026) added to Articles. Initially cross-referenced only from search
  summaries; re-checked directly against the saved page/slide deck HTML,
  which surfaced four genuinely new jj-specific tools the summaries had
  missed: [jufu](https://github.com/hkrhd/jufu) (TUI, added to TUI),
  [jj-diff](https://github.com/KyleKing/jj-diff) and
  [jj-diff.el](https://github.com/ccqpein/jj-diff.el) (added to Diff and
  Merge Drivers), and [vex.sc](https://composal.com/) (since rebranded to Composal), a fourth early-access forge
  alongside ersc.io/revset.dev/juju.bi (added to Forges). Also corrected the
  JJHub entry: the article's actual link is `jjhub.erisera.com` (from
  Erisera, "an overlay on github" with consistent change IDs and agent
  skills/MCP servers) — the `jjhub.dev` URL and description used initially
  came from an unverified web-search summary and were wrong. Checked but
  left out: `zenibako/vim-fujjitive` (repo no longer exists on GitHub —
  deleted, renamed, or made private since the talk), and the general-purpose
  (non-jj-specific) `delta`/`difftastic`/`gitk`/`gitx`/`Fork`/`Retcon` diff
  tools and GUIs the talk mentions only as comparison points. Everything
  else the talk surveys was already listed. The talk's "built-in jj
  features" (`jj run`, `jj fix`, `bisect run`, etc.) and "alias directory"
  (the same `lysator.liu.se/~axl/jj-aliases` already under Miscellaneous)
  aren't separate entries.
- **2026-10-01**: Triaged the discovery report
  ([#49](https://github.com/hugoh/awesome-jj/issues/49)). Added
  [jj-agentic-workflow](https://github.com/CodeAlive-AI/jj-agentic-workflow)
  to AI & Agent Tooling and Yuka Ooka's ["15 Years of Git, Then Jujutsu: Why
  I Can't Go Back"](https://juju-chu.com/blog/15years-git-then-jujutsu)
  (09/2026) to Articles. `mistweaverco/jujutsu.nvim` was renamed to
  `dont-be-evil-company/jujutsu.nvim` (GitHub's API 301'd it, which is what
  crashed that night's sweep); updated the entry's name and URL.
- **2026-10-15**: Triaged the discovery report
  ([#64](https://github.com/hugoh/awesome-jj/issues/64)). Added
  [vcmarkers.nvim](https://github.com/algmyr/vcmarkers.nvim) to Diff and
  Merge Drivers, [jjfx](https://github.com/Jarvvski/jjfx) to TUI,
  [jj-workfuse](https://github.com/rektide/jj-workfuse) to Misc Tools, and
  two more Yuka Ooka posts to Articles. The Juju-chu! book entry now points
  at its site, [juju-chu.com](https://juju-chu.com/). vex.sc rebranded to
  [Composal](https://composal.com/), so the Forges entry was renamed and
  repointed. This repository itself was added to `ignored.yaml`.
- **2026-11-16**: Triaged the discovery report
  ([#106](https://github.com/hugoh/awesome-jj/issues/106)). Added
  [triad-merge](https://github.com/lookbusy1344/triad-merge) to Diff and Merge
  Drivers, [shikigami](https://github.com/yukimemi/shikigami) to TUI,
  [ukemi](https://github.com/samuelba/ukemi) and
  [shikigami.nvim](https://github.com/yukimemi/shikigami.nvim) to Editor
  Integration,
  [hari](https://github.com/yukimemi/hari) to Workflows,
  [jumux](https://github.com/richardcase/jumux) to Workspace Management,
  [dsh-jujutsu](https://github.com/viztor/dsh-jujutsu) and
  [jujutsu-skill](https://github.com/danverbraganza/jujutsu-skill) to AI &
  Agent Tooling, [Slath](https://github.com/slath-org/slath) to Forges, and
  Red Blob Games' "Two Dimensional Version Control" (09/2026) to Articles.
  The `blog.chay.dev` trailing-slash redirect was recorded as an accepted
  redirect, and `jj-run` was repointed from its old `neongreen/mono` path
  (404) to its own repo, `neongreen/jj-run`. Other candidates were left
  untriaged.
- **2026-12-02**: Added, on request in
  [#119](https://github.com/hugoh/awesome-jj/issues/119),
  [bos/jj-stack](https://github.com/bos/jj-stack) and
  [jj-spice](https://github.com/alejoborbo/jj-spice) to Workflows, and
  [kennethlove/jjhub](https://github.com/kennethlove/jjhub) to Forges. Two
  names collided with existing entries, so both sides were disambiguated:
  `jj-stack` is now `keanemind/jj-stack` / `bos/jj-stack`, and `JJHub` is now
  `JJHub (Erisera)` / `JJHub (kennethlove)`.
- **2026-12-16**: Triaged the discovery report
  ([#132](https://github.com/hugoh/awesome-jj/issues/132)). Added
  [aikido](https://gitlab.com/paul/aikido) to GUI,
  [jj-plus](https://github.com/astahmer/jj-plus) to Editor Integration, and
  [jj-tools](https://gitlab.com/ds_2/jj-tools) (a PowerShell module) to Shell
  Integration. `jujutsu-workflow-skill` moved from `netresearch/` to
  `lufox-digital/`, so its existing entry was repointed rather than added
  again, which also clears the new redirect. Other candidates, media items
  and the stale flags were left untriaged.
- **2027-01-01**: Triaged the discovery report
  ([#152](https://github.com/hugoh/awesome-jj/issues/152)). Added
  [nvim-treesitter-jjconfig](https://github.com/acarapetis/nvim-treesitter-jjconfig)
  to Editor Integration;
  [jj-domino](https://github.com/zombiezen/jj-domino) and
  [LazyJJ](https://github.com/LazyJJ-dev/LazyJJ) to Workflows;
  [repo-tree](https://github.com/deltamelt/repo-tree) (reported under its old
  `Paluche/` owner),
  [herdr-plugin-jj-workspace](https://github.com/NathanFlurry/herdr-plugin-jj-workspace),
  [jjwt](https://github.com/endoze/jjwt) and
  [wgo](https://github.com/dmihalcik-virtru/wgo) to Workspace Management;
  [jj-desc](https://github.com/tumf/jj-desc),
  [jj-gpc](https://github.com/chriskrycho/jj-gpc) (no push since 2025-03, added
  at the maintainer's request) and
  [jj-axi](https://github.com/aivv73/jj-axi) to AI & Agent Tooling; and
  [jj-analyze](https://github.com/scott2000/jj-analyze),
  [lumiere](https://github.com/aduverger/lumiere),
  [Komet](https://github.com/zorgiepoo/Komet),
  [jj-cz](https://labs.phundrak.com/phundrak/jj-cz) and
  [jj-scripts](https://github.com/osteele/jj-scripts) to Misc Tools. `LazyJJ`
  collides with the existing `lazyjj`, so they are listed as
  `LazyJJ-dev/LazyJJ` and `Cretezy/lazyjj`. Added `Necior/awesome-jj`,
  `jedahan/dotfiles`, `rschenk/jj-todo` and `schpet/jjagent` to `ignored.yaml`.
  Other candidates, media items, the stale flags and the new redirect were
  left untriaged.
