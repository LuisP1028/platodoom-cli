# GitHub Profile Achievements — Primary-Source Research & Legitimate Unlock Guide for `@LuisP1028`

> **Verification Date:** December 26, 2026  
> **Account Audited Live:** `https://github.com/LuisP1028` (created `2024-10-18`, 22 public repositories, 0 stars max/total, Discussions disabled on all 22 public repos, 1 Achievement unlocked: **Quickdraw** on `2026-12-13 23:26:18 UTC`)  
> **Epistemic Standard:** Every claim below explicitly separates **First-Party Official GitHub Documentation / Live GitHub Server Modal Text** from **Empirically Verified Community Behavior** (`Schweinepriester/github-profile-achievements`, `nmloc/gh-achievements`, and direct inspection of GitHub's live `/users/<login>/achievements/<slug>/detail` endpoints).

---

## 1. Key Platform Rules & Official GitHub Position (Read First)

1. **GitHub intentionally does NOT publish official thresholds or trigger predicates.**  
   Per GitHub's official [Profile reference (`Earning Achievements`)](https://docs.github.com/en/account-and-profile/reference/profile-reference) and the [June 9, 2022 launch post](https://github.blog/2022-06-09-introducing-achievements-recognizing-the-many-stages-of-a-developers-coding-journey/):
   - *"Achievements are awarded automatically, and GitHub intentionally does not publish specific eligibility criteria. If an achievement or tier appears to be missing or incorrect, GitHub Support cannot manually grant or adjust it."*
   - *"This feature is currently in public preview and subject to change."*
   - All exact numeric tier thresholds and edge-case rules below are established either from **verbatim live GitHub modal history strings** (`/users/<login>/achievements/<slug>/detail`, which outputs exact milestone labels like `2nd pull request merged`, `16th pull request merged`, `128th pull request merged`, `1024th pull request merged`) or **reproducible community testing**.
2. **Tier Labels, Colors, & September 2026 Display Update:**  
   - Multi-tier badges have 4 levels: **Default (Base, no label)** → **Bronze (`x2`, `#F9BFA7`)** → **Silver (`x3`, `#E1E4E4`)** → **Gold (`x4`, `#FAE57E`)**.
   - **[September 11, 2026 GitHub Changelog](https://github.blog/changelog/2026-09-11-profiles-now-show-your-highest-achievement-badge-tier/):** Profiles now automatically display the **highest tier** earned on the sidebar (previously profiles could stay stuck displaying the base tier even after unlocking higher tiers).
   - **Skin-tone variants:** Badges depicting Octocat hands (`Starstruck`, `Quickdraw`) dynamically follow your emoji skin-tone preference at `https://github.com/settings/appearance#emoji-heading`.
3. **Profile Visibility & Private Contributions Settings:**  
   - **Global Achievements toggle** ([official docs](https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/managing-contribution-settings-on-your-profile/showing-your-private-contributions-and-achievements-on-your-profile)): `Settings → Public profile → Profile settings → Show Achievements on my profile` (`https://github.com/settings/profile#profile-settings-heading`). Enabled by default unless opted out.
   - **Per-badge visibility** ([Oct 7, 2022 Changelog](https://github.blog/changelog/2022-10-07-visibility-settings-for-individual-achievements/)): Click any badge on your profile sidebar → click the **eye icon** in the detail dialog to hide/show that individual badge (when hidden, only you can see it).
   - **Private profile override** ([About your profile](https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/customizing-your-profile/about-your-profile)): Enabling *Make profile private* hides the entire Achievements and Highlights sections from everyone else.
   - **Private contributions setting** (`Your profile → Contribution settings → Private contributions` / *"Include private contributions on my profile"*):
     - **Official statement** ([June 9, 2022 Changelog](https://github.blog/changelog/2022-06-09-achievements-public-beta/) & [Profile reference](https://docs.github.com/en/account-and-profile/reference/profile-reference)): *"To stop private contributions from counting toward your Achievements, or to turn off Achievements entirely, see Manage visibility settings for private contributions and achievements."* Event links from private repos appear redacted as **`inaccessible`** to visitors without repo access.
     - **Live verification on `@LuisP1028`:** `@LuisP1028`'s live Quickdraw modal reads `Unlocked 2026-12-13 23:26:18 UTC · inaccessible · Closed within 5 minutes of opening`, confirming private-repo achievements are currently active and visible on `@LuisP1028`'s profile.
4. **Sync Latency (Empirical):**  
   - Most event-driven badges (`Pull Shark`, `Quickdraw`, `Public Sponsor`, `Galaxy Brain`) typically appear within **seconds to a few minutes**, though asynchronous indexing queues and background job lags regularly cause delays of **several hours up to 24–72 hours** (per GitHub Community troubleshooting threads `#179153`, `#190842`, and [contribution rebuild guidance](https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/managing-contribution-settings-on-your-profile/why-are-my-contributions-not-showing-up-on-my-profile)).
   - Wait at least **24–48 hours** before assuming a trigger failed.

---

## 2. Exhaustive Classification of All 15 Known GitHub Profile Achievements (as of Dec 2026)

### Summary Matrix

| # | Achievement | Status (Dec 2026) | Tier Thresholds (Base / `x2` Bronze / `x3` Silver / `x4` Gold) | Official Modal Tagline (Verbatim from GitHub) | `@LuisP1028` Status |
|---|---|---|---|---|---|
| 1 | **Pull Shark** | **Obtainable** | `2` / `16` / `128` / `1,024` merged PRs | `@<user> opened pull requests that have been merged.` | Not yet unlocked |
| 2 | **Starstruck** | **Obtainable** | `16` / `128` / `512` / `4,096` stars on **one** created repo | `@<user> created a repository that has many stars.` | Not yet unlocked (max stars = `0`) |
| 3 | **Pair Extraordinaire** | **Obtainable** | `1` / `10` / `24` / `48` co-authored merged PRs | `@<user> coauthored commits on merged pull requests.` | Not yet unlocked |
| 4 | **YOLO** | **Obtainable** | Single-tier (`1`) | `You want it? You merge it.` (`Merged without a review`) | Not yet unlocked |
| 5 | **Quickdraw** | **Obtainable** | Single-tier (`1`) | `Gitty up!` (`Closed within 5 minutes of opening`) | **UNLOCKED** (`2026-12-13`) |
| 6 | **Galaxy Brain** | **Obtainable** | `2` / `8` / `16` / `32` accepted Discussion answers | `@<user> answered discussions.` | Not yet unlocked |
| 7 | **Public Sponsor** | **Obtainable** | Single-tier (`1`) | `@<user> is/has sponsored <N> organization(s) or user(s).` | Not yet unlocked |
| 8 | **Finishing Touch** *(aka "Kintsugi")* | **Live, Likely GitHub-Internal** | `1` / `4` / `16` / `32` UI quality PRs merged | `@<user> authored merged pull requests that improved GitHub's UI quality.` | Effectively unobtainable (non-staff) |
| 9 | **Proxima Pioneer** | **Internal (GitHub Staff Only)** | Single-tier (`1`) | `M0 Participant` (`contributed to Proxima POC`) | Unobtainable |
| 10 | **Proxima Staffshipper** | **Internal (GitHub Staff Only)** | Single-tier (`1`) | `M8 Participant` (`shipped Proxima Staffship instance`) | Unobtainable |
| 11 | **Proxima Staffuser** | **Internal (GitHub Staff Only)** | Single-tier (`1`) | `When your team is on Proxima` (`onboarded to Proxima`) | Unobtainable |
| 12 | **Heart On Your Sleeve** | **Disabled / Unreleased** | Unreleased (briefly observed `x2=16`, `x3=128` on 2026-03-27) | React with ❤️ emoji *(disabled)* | Unobtainable |
| 13 | **Open Sourcerer** | **Disabled / Unreleased** | Unreleased (briefly observed `x2=8`, `x3=16`, `x4=64` on 2026-03-27) | PRs merged across public repos *(disabled)* | Unobtainable |
| 14 | **Arctic Code Vault Contributor** | **Retired (Historical)** | Single-tier (`1`) | Contributed code to repos in the `2020 GitHub Archive Program` | Unobtainable |
| 15 | **Mars 2020 Contributor** | **Retired (Historical)** | Single-tier (`1`) | Contributed code to repo(s) used in `Mars 2020 Helicopter Mission` | Unobtainable |

> **Important Distinction — Profile "Highlights" vs. "Achievements":**  
> Below the Achievements section, GitHub displays a separate **Highlights** section documented in [Profile reference → Displaying badges on your profile](https://docs.github.com/en/account-and-profile/reference/profile-reference). Highlights are program/status badges, **not** Achievements:
> - **Pro** (active GitHub Pro subscription)
> - **Developer Program Member** (free registration at GitHub Developer Program for apps using the GitHub API)
> - **Security Bug Bounty Hunter** (valid vulnerability report via GitHub Security Bug Bounty)
> - **GitHub Campus Expert** (student leadership program)
> - **Security advisory credit** (accepted submission in the GitHub Advisory Database)
> - **GitHub Star** (selected for GitHub Stars program)

---

## 3. Deep-Dive Technical Mechanics & Edge Cases per Achievement

### A. The 5 Achievements from the Reference Screenshot

#### 1. Pull Shark (Target in Screenshot: Gold `x4`)
- **Status:** Currently Obtainable.
- **Official Verbatim Text:** `@<user> opened pull requests that have been merged.`
- **Verified Tiers** (confirmed verbatim on `@ljharb`'s live `/detail` modal):
  - **Base (Default):** `2` merged PRs (`2nd pull request merged`)
  - **Bronze (`x2`):** `16` merged PRs (`16th pull request merged`)
  - **Silver (`x3`):** `128` merged PRs (`128th pull request merged`)
  - **Gold (`x4`):** `1,024` merged PRs (`1024th pull request merged`)
- **Technical Trigger Conditions & Edge Cases:**
  - **Counts PRs *authored/opened by you* that reach `Merged` state.** Closed-without-merge and draft PRs do not count.
  - **Merging your own PRs on your own repos:** **YES (empirically verified).** Opening a branch PR on your own personal repository and merging it yourself counts identically to external PRs. Calibration in `nmloc/gh-achievements` confirmed GitHub's milestone numbering matches GraphQL `author:<user> is:pr is:merged` ordered by `mergedAt`.
  - **Public vs. Private repos:** **Both count** (when private contributions are enabled). Private-repo milestone rows appear as `inaccessible` to outside visitors on the `/detail` modal.
  - **Merge methods:** Standard merge commit, squash-and-merge, and rebase-and-merge all mark the PR `merged` and count.
  - **Deleting repos after earning:** Once a milestone is processed and recorded, deleting a repo does not normally revoke already-awarded tiers, though deleting *before* background indexing runs prevents counting.
- **Reality Check for Gold `x4` (`1,024` PRs):** Base (`2`) and Bronze (`16`) are trivial via normal branch-based dev workflow; Silver (`128`) takes months of disciplined PR-per-feature work; Gold (`1,024`) requires ~3 PRs/day for a year (or sustained multi-year workflow). **Do NOT script empty/automated PR loops** — automated bulk activity violates GitHub AUP Section 4 (see Section 4 below).

---

#### 2. Starstruck (Target in Screenshot: Base Tier)
- **Status:** Currently Obtainable.
- **Official Verbatim Text:** `@<user> created a repository that has many stars.`
- **Verified Tiers** (confirmed verbatim on `@torvalds`'s live `/detail` modal):
  - **Base (Default):** `16` stars on one repo (`⭐️ 16 stars`)
  - **Bronze (`x2`):** `128` stars (`⭐️ 128 stars`)
  - **Silver (`x3`):** `512` stars (`⭐️ 512 stars`)
  - **Gold (`x4`):** `4,096` stars (`⭐️ 4096 stars`)
- **Technical Trigger Conditions & Edge Cases:**
  - **Single repo vs. cumulative:** **SINGLE REPOSITORY ONLY (verified).** Stars across multiple repos do **not** sum together; GitHub's `/detail` modal explicitly attributes each tier to one named repository (e.g., `torvalds/linux · ⭐️ 16 stars`).
  - **Original repository created by you:** Must be a non-fork repository created under your personal account. Forks do not count; org-owned repos and transferred repos have inconsistent creator-attribution edge cases, so build star growth on a personal non-fork repo (e.g., `LuisP1028/platodoom-cli`).
  - **Public vs. Private:** Effectively **public** (private repos cannot be starred by outside users unless 16+ invited collaborators star it).
  - **Self-starring:** Empirically reported as **filtered/not counted** by GitHub's achievement check (plan for **16 distinct other GitHub users**, not 15 + yourself).
  - **Un-starring / dropping below 16:** Once the badge tier is unlocked and indexed, dropping below 16 later does **not** normally revoke the already-earned badge (though temporary cache/404 hiccups have been observed, and reaching the next tier requires actually hitting 128 on one repo).
  - **ToS Warning:** Never use "star-for-star" exchange threads, bot stars, alt accounts, or paid star services. GitHub AUP Section 4 explicitly bans **"rank abuse, such as automated starring or following"** and **"inauthentic interactions"** and actively suspends accounts caught star-farming.

---

#### 3. Pair Extraordinaire (Target in Screenshot: Gold `x4`)
- **Status:** Currently Obtainable.
- **Official Verbatim Text:** `@<user> coauthored commits on merged pull requests.`
- **Verified Tiers** (community-verified against live `/detail` modals on `@Rongronggg9`, `@TonyRL`, `@hacklu`, `@LyleLee`):
  - **Base (Default):** `1` co-authored merged PR
  - **Bronze (`x2`):** `10` co-authored merged PRs
  - **Silver (`x3`):** `24` co-authored merged PRs
  - **Gold (`x4`):** `48` co-authored merged PRs
- **Technical Trigger Conditions & Edge Cases (Crucial Details + Live Disproof of Common Myths):**
  - **Exact `Co-authored-by:` Trailer Syntax** ([official GitHub Docs](https://docs.github.com/en/pull-requests/committing-changes-to-your-project/creating-and-editing-commits/creating-a-commit-with-multiple-authors)):
    - Must sit at the **end of the commit message**, separated from the commit subject/body by **at least one blank line**:
      ```text
      Fix CLI flags for batch runner

      Co-authored-by: Partner Name <12345678+partnerhandle@users.noreply.github.com>
      ```
    - **Email match is mandatory:** The email inside `<...>` MUST be a verified email linked to the co-author's GitHub account, or their GitHub noreply email (`<id>+<username>@users.noreply.github.com`).
    - **Visual sanity check:** Open the commit on `github.com` — **both authors' avatars** must appear side-by-side on the commit. If only one avatar renders, GitHub failed to resolve the co-author and it will NOT count.
  - **Must be a DIFFERENT GitHub account:** Listing yourself as co-author on your own commit does not qualify.
  - **Who gets credit — Commit Author, Co-Author, or BOTH?**
    - **BOTH (empirically proven live on GitHub's own `/detail` endpoint).** Many forum posts mistakenly claim only the person in `Co-authored-by:` gets credit. Direct live inspection of `jimmy-walker/RSSHub#315` (commit `08602c7`: primary commit author `@hacklu`, co-authors `@TonyRL` and `@Rongronggg9`) and `DIYgod/RSSHub#9761` (PR/commit author `@LyleLee`, co-authors `@TonyRL` and `@Rongronggg9`) confirms that **all participating accounts — both primary commit author AND trailer co-authors — received that PR in their live `Pair Extraordinaire` milestone history**.
  - **Must be a MERGED Pull Request:** Pushing a co-authored commit directly to `main` (without going through a merged PR) does **NOT** trigger `Pair Extraordinaire`. The badge explicitly tracks *coauthored commits on merged pull requests* (counted per merged PR, not per commit within one PR).
  - **Squash-and-Merge Trap:**
    - **Standard Merge (`Create a merge commit`)** and **Rebase and merge** reliably preserve commit-level `Co-authored-by:` trailers.
    - **Squash and merge** *can* preserve `Co-authored-by:` (GitHub auto-populates trailers in the squash commit message box when multiple commit authors or existing trailers exist), **HOWEVER** if the merger edits/overwrites the squash commit message body and deletes the `Co-authored-by:` line, attribution is lost. Always inspect the final commit message box before clicking *Confirm squash and merge*, or prefer a standard merge commit.
  - **Public vs. Private repos:** **Both count** when private contributions are enabled (live verified: `@Rongronggg9`, `@hacklu`, and `@TonyRL` all have `inaccessible · Coauthored with an unknown user` as their very first milestone row).
  - **Important Undocumented Counting Caveat (Flagged Honestly):** Per `nmloc/gh-achievements` empirical testing (`Schweinepriester/github-profile-achievements#1014`, Oct 2026), GitHub's exact internal deduplication/filtering formula for Pair Extraordinaire is not 100% identical to a naive count of all merged PRs containing a `Co-authored-by:` string. Always verify actual progress visually via your live profile badge tier and modal history.

---

#### 4. YOLO (Target in Screenshot: Single-Tier)
- **Status:** Currently Obtainable.
- **Official Verbatim Text:** `You want it? You merge it.` — History row: `Merged without a review`.
- **Verified Tiers:** Single-tier (`1` qualifying merge).
- **Technical Trigger Conditions & Edge Cases (Honest Resolution of Conflicting Community Reports):**
  - **Public vs. Private repos:** **Both work (empirically proven).** Despite numerous blog posts claiming YOLO requires a public repo, live inspection of `/users/dylanatsmith/achievements/yolo/detail` and `/users/nmloc/achievements/yolo/detail` shows both unlocked YOLO on `inaccessible` (private) repos. Testing on a **personal public repo** avoids any private-contribution setting friction.
  - **Solo merge vs. Collaborator Review-Request (Why reports conflict):**
    - Historically (June 12, 2022, verified via `Schweinepriester/achievement-testarea#4`), YOLO required requesting a reviewer and merging before any review was submitted.
    - On June 23, 2022 (`Schweinepriester#6`), GitHub loosened this so solo PR merges without a reviewer started unlocking it.
    - **2025–2026 reality** (`orgs/community/discussions/39281` & `#179153`, Nov 2025 – Jun 2026): Evidence is **split**:
      - Some users (e.g., `@cirqueira-labs`, Jun 2026; `@siriru08`, Mar 2026) unlocked YOLO **solo** on a **personal repository they own** (not an org repo) with **zero reviewers assigned**, appearing after ~24–48 hours.
      - Other users (e.g., `@huseyinaydin99`, Nov 2025) merged multiple solo PRs without a reviewer and got nothing until they **added a collaborator, explicitly requested them as a Reviewer in the PR sidebar, and merged before any review was submitted** (unlocked the next day, `2025-11-09`).
  - **Deterministic 2-Step Unlock Strategy:**
    1. **Try Solo First (Zero Extra Accounts):** Open a legitimate feature/fix PR on one of your **personal** repos (e.g., `LuisP1028/platodoom-cli`) and merge it yourself with zero reviews. Wait **48 hours** (this also counts toward `Pull Shark`).
    2. **Guaranteed Fallback if Not Awarded After 48h:** Invite a real human collaborator (friend/peer developer — never a fake alt account) to a personal repo, open a real PR, select them in the top-right **Reviewers** panel, and merge it before they submit a review.

---

#### 5. Quickdraw (Already Unlocked by `@LuisP1028`)
- **Status:** Currently Obtainable — **ALREADY UNLOCKED by `@LuisP1028`!**
- **Official Verbatim Text:** `Gitty up!` — History row: `Closed within 5 minutes of opening`.
- **Verified Tiers:** Single-tier (`1`).
- **Live Verification for `@LuisP1028`:**  
  `https://github.com/users/LuisP1028/achievements/quickdraw/detail` confirms:
  - **Unlocked:** `2026-12-13 23:26:18 UTC`
  - **Event:** `inaccessible · Closed within 5 minutes of opening` (proving private-repo triggers work and are active on `@LuisP1028`).
- **Action Needed:** None — already complete.

---

### B. Other Currently Obtainable GitHub Profile Achievements

#### 6. Galaxy Brain
- **Status:** Currently Obtainable.
- **Official Verbatim Text:** `@<user> answered discussions.`
- **Verified Tiers** (confirmed verbatim on `@ljharb`'s live `/detail` modal):
  - **Base (Default):** `2` accepted answers (`2nd accepted answer`)
  - **Bronze (`x2`):** `8` accepted answers (`8th accepted answer`)
  - **Silver (`x3`):** `16` accepted answers (`16th accepted answer`)
  - **Gold (`x4`):** `32` accepted answers (`32nd accepted answer`)
- **Technical Trigger Conditions & Edge Cases:**
  - **Discussions Q&A category required:** Only Discussions categories configured with the **"Question / Answer"** format (which displays a *Mark as answer* button) qualify; general announcements/ideas categories without answer-marking do not count.
  - **Self-answering does NOT count:** Per GitHub's official [June 9, 2022 blog post](https://github.blog/2022-06-09-introducing-achievements-recognizing-the-many-stages-of-a-developers-coding-journey/) (*"once another user has deemed your answer helpful"*) and empirical testing (`Schweinepriester#9`), opening a discussion yourself and marking your own comment as the answer does **not** count. Another user (discussion author or repo maintainer) must accept your answer.
  - **CRITICAL 2024 RESTRICTION — GitHub Community Discussions Excluded:** On **February 6, 2024** ([official announcement `#106536`](https://github.com/orgs/community/discussions/106536)), GitHub **permanently disabled earning Achievements inside `github.com/orgs/community/discussions`** due to a 134% surge in spam posts. Answers in **any other repository's Discussions** (e.g., Next.js, Vite, Tailwind, FastAPI, LangChain, Three.js, PyTorch, etc.) still count normally.
  - **Public vs. Private:** Both can count when private contributions are enabled, though naturally earned most easily in active public open-source repos with Q&A Discussions enabled.

#### 7. Public Sponsor
- **Status:** Currently Obtainable.
- **Official Verbatim Text:**  
  - While active: `@<user> is sponsoring <N> organizations or users.`  
  - After sponsorship ends: `@<user> has sponsored <N> organization or user.` (`1st sponsorship`)
- **Verified Tiers:** Single-tier (`1` public sponsorship).
- **Technical Trigger Conditions & Edge Cases (Live Disproof of Cancellation Myth):**
  - **Minimum amount:** As low as **$1 USD** (provided the recipient allows custom amounts or has a $1 tier; per [official GitHub Sponsors docs](https://docs.github.com/en/sponsors/sponsoring-open-source-contributors/sponsoring-an-open-source-contributor) & [tier docs](https://docs.github.com/en/sponsors/receiving-sponsorships-through-github-sponsors/managing-your-sponsorship-tiers)).
  - **One-time vs. Monthly:** **Both one-time and monthly sponsorships qualify.**
  - **Visibility MUST be Public:** During checkout ([Managing your sponsorship](https://docs.github.com/en/sponsors/sponsoring-open-source-contributors/managing-your-sponsorship)), under *"Who can see your sponsorship?"*, you MUST select **Everyone (public)**. Private sponsorships do **NOT** unlock `Public Sponsor`.
  - **Individual vs. Organization recipient:** Both qualify.
  - **Does canceling / one-time expiration revoke the badge? NO (empirically proven live).**  
    Direct live verification on `@Schweinepriester` (sponsored `@babel` in `2022-09-11`, no longer actively sponsoring) and `@nmloc` (unlocked `2026-10-13`, `0` active sponsorships) confirms the badge **remains permanently on the profile** with modal wording updated to *"has sponsored"*.

---

### C. New / Internal / Disabled / Retired Achievements (Complete 2026 Audit)

- **Finishing Touch** *(aka "Kintsugi", discovered Sep–Oct 2026)* — Live (`1 / 4 / 16 / 32` PRs improving GitHub's UI quality), but every verified holder observed (`@dylanatsmith`, GitHub Staff Design Engineer) holds `inaccessible` internal PRs; **effectively GitHub-staff-only / unobtainable for external users**.
- **Proxima Pioneer / Proxima Staffshipper / Proxima Staffuser** *(discovered Apr–May 2026)* — **GitHub staff only** (internal Enterprise Cloud Data Residency / Proxima rollout).
- **Heart On Your Sleeve & Open Sourcerer** — **Disabled / Unreleased.** Briefly appeared during a March 27, 2026 backend incident (`orgs/community/discussions/190842`) and were intentionally disabled the same day.
- **Arctic Code Vault Contributor** (`2020-02-02` snapshot) & **Mars 2020 Contributor** (`2021-04-19` manifest) — **Retired historical awards**, permanently closed.

---

## 4. Terms of Service & Anti-Spam Guardrails (What NOT To Do)

Per **[GitHub Acceptable Use Policies — Section 4: Spam and Inauthentic Activity](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies)** and **[GitHub Community Announcement `#106536`](https://github.com/orgs/community/discussions/106536)**, GitHub explicitly prohibits and enforces (up to account suspension/termination):
- **Automated bulk activity:** Never script empty/junk PR loops to grind `Pull Shark`.
- **Fake/sockpuppet accounts & inauthentic interactions:** Never create secondary alt accounts to star your repos, bypass reviews, self-coauthor, or mark your answers.
- **Rank abuse / star-for-star exchanges:** Explicitly prohibited.
- **Spamming Discussions or external repos:** Opening low-effort typo PRs or spam answers triggers blocks and account flags.

---

## 5. Practical, 100% Legitimate Unlock Roadmap for `@LuisP1028`

### Phase 1 — Immediate Wins (Days 1–3)
1. **Verify Settings:** Confirm `Show Achievements on my profile` is enabled at `https://github.com/settings/profile#profile-settings-heading` and `Private contributions` is enabled on your profile (already verified active via Quickdraw).
2. **Pull Shark (Base = 2 PRs → Bronze `x2` = 16 PRs) + Solo YOLO Attempt:**
   - Switch your everyday workflow on `platodoom-cli`, `SkateAlley`, and `LuisP1028` from pushing directly to `main` to opening quick feature branches → PR → Merge.
   - First **2 merged PRs** unlock **Pull Shark (Base)**; **16 merged PRs** unlock **Bronze (`x2`)**.
   - Wait **48 hours** after your first self-merged PR on a personal repo to see if **YOLO** unlocks solo.
3. **Public Sponsor (Bonus Badge, 2 minutes, $1+):**
   - Make a **$1+ one-time** sponsorship of an open-source maintainer or library you genuinely rely on via GitHub Sponsors, ensuring visibility is set to **Everyone (public)**. Badge stays permanently.

### Phase 2 — Real Collaboration Unlocks (Weeks 1–4)
4. **Pair Extraordinaire (Base = 1 PR → Bronze `x2` = 10 PRs) + YOLO Fallback:**
   - **Organic shortcut:** Submit a real PR to an open-source repo where a maintainer posts a GitHub **Suggested Change** — clicking **Commit suggestion** in GitHub's UI automatically creates a valid `Co-authored-by:` commit! Or pair on a real feature PR with a peer developer using a properly formatted `Co-authored-by: Name <id+handle@users.noreply.github.com>` trailer (confirm both avatars appear on the commit, and preserve the trailer if squashing).
   - If **YOLO** didn't unlock solo in Phase 1, invite a real human collaborator to a personal repo, request their review in the PR sidebar on a real PR, and merge before they submit a review.
5. **Galaxy Brain (Bonus Badge — Base = 2 accepted answers → Bronze `x2` = 8):**
   - Answer real technical Q&A questions in active open-source repositories' **Discussions → Q&A** tabs (e.g., Three.js, PyTorch, vLLM, AWS/ML tooling — **never** `github.com/orgs/community/discussions`, where achievements are disabled).
   - Enable **Discussions** on `platodoom-cli` so users can ask questions there as adoption grows.

### Phase 3 — Organic Audience & Long-Term Tiers
6. **Starstruck (Base = 16 organic stars on ONE repo):**
   - Focus promotion on **one flagship non-fork public repo** (stars do not sum across repos) — **`platodoom-cli`** (`npm i -g platodoom` giving solo devs free Colab GPUs!) or a standout Study Guide (e.g., `AWS-GenAI-Developer-Pro-Study-Guide`) — via Show HN, `r/LocalLLaMA`, `r/commandline`, `r/opensource`, Dev.to, or X/LinkedIn. Target **16+ distinct organic stargazers**.

---

## 6. Primary-Source Citations

### Official GitHub Documentation (`docs.github.com`)
- Profile Reference (`Earning Achievements`, `Displaying badges`, Mars 2020 manifest): `https://docs.github.com/en/account-and-profile/reference/profile-reference`
- Showing private contributions and achievements: `https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/managing-contribution-settings-on-your-profile/showing-your-private-contributions-and-achievements-on-your-profile`
- Profile contributions reference: `https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference`
- About your profile (private profiles): `https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/customizing-your-profile/about-your-profile`
- Missing contributions troubleshooting: `https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/managing-contribution-settings-on-your-profile/why-are-my-contributions-not-showing-up-on-my-profile`
- Creating a commit with multiple authors (`Co-authored-by:`): `https://docs.github.com/en/pull-requests/committing-changes-to-your-project/creating-and-editing-commits/creating-a-commit-with-multiple-authors`
- About merge methods on GitHub: `https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/about-merge-methods-on-github`
- Sponsoring an open source contributor / Managing your sponsorship / Tiers: `https://docs.github.com/en/sponsors/sponsoring-open-source-contributors/sponsoring-an-open-source-contributor`, `https://docs.github.com/en/sponsors/sponsoring-open-source-contributors/managing-your-sponsorship`, `https://docs.github.com/en/sponsors/receiving-sponsorships-through-github-sponsors/managing-your-sponsorship-tiers`
- GitHub Acceptable Use Policies (Section 4 — Spam & Inauthentic Activity): `https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies`

### Official GitHub Blog, Changelog & Community Discussions
- Open source goes to Mars (Apr 19, 2021): `https://github.blog/2021-04-19-open-source-goes-to-mars/`
- Introducing Achievements (Jun 9, 2022): `https://github.blog/2022-06-09-introducing-achievements-recognizing-the-many-stages-of-a-developers-coding-journey/`
- Achievements public beta changelog (Jun 9, 2022): `https://github.blog/changelog/2022-06-09-achievements-public-beta/`
- Per-badge visibility changelog (Oct 7, 2022): `https://github.blog/changelog/2022-10-07-visibility-settings-for-individual-achievements/`
- Highest achievement badge tier displayed (Sep 11, 2026): `https://github.blog/changelog/2026-09-11-profiles-now-show-your-highest-achievement-badge-tier/`
- Achievements disabled in GitHub Community Discussions (Feb 6, 2024, `#106536`): `https://github.com/orgs/community/discussions/106536`
- March 27, 2026 incident (*Heart On Your Sleeve* & *Open Sourcerer*, `#190842`): `https://github.com/orgs/community/discussions/190842`
- *Finishing Touch* ("Kintsugi") sighting (`#208142`): `https://github.com/orgs/community/discussions/208142`
- YOLO mechanics threads (`#39281`, `#179153`): `https://github.com/orgs/community/discussions/39281`, `https://github.com/orgs/community/discussions/179153`

### Empirical Trackers & Live Endpoints Audited (Dec 26, 2026)
- `https://github.com/Schweinepriester/github-profile-achievements` (`#6`, `#9`, `#996`, `#1002`, `#1010`, `#1012`, `#1014`)
- `https://github.com/nmloc/gh-achievements`
- Live `/users/<login>/achievements/<slug>/detail` verification on `@LuisP1028`, `@ljharb`, `@torvalds`, `@Rongronggg9`, `@hacklu`, `@LyleLee`, `@TonyRL`, `@Schweinepriester`, `@dylanatsmith`, `@brannon`, `@timrogers`, `@nmloc`, `@huseyinaydin99`.
