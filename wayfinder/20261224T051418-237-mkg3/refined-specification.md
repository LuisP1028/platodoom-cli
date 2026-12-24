# Refined Specification (Auto-Bridged Stage 1 for Run `20261224T051418-237-mkg3`)

## Active FS-031 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261224T051418-237-mkg3/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified plan (`wayfinder/20261224T051418-237-mkg3/architecture-and-dag.md`) across all sections of `functional_specification_031.md` and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped Playwright MCP x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all FS-031 backend/UI/validation/compiler/manifest edits, live browser verification of `platodoom films`, and isolated unit/integration tests).
- **Stage 4 & 5 Disabled:** Finished work stays cleanly on `agent/plan-20261224T051418-237-mkg3` for human review before merging.

## FS-031 Governance, Official MiniMax-H3 Dialogue Contract & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain vocabulary (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-031 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (`platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`, `platodoom/visual_styles.py`, `platodoom/batch_queue.py` / `platodoom/films_colab.py` if needed, manifest sync across `platodoom/bundle.py` & `bin/platodoom.mjs` if any new module is introduced, and comprehensive tests).
- **Mandatory FS-031 Functional & Operational Contracts (§2–§6):**
  1. **Per-Clip Dialogue Precedence & Channel Default Isolation (§3.1–§3.2):** Resolve every clip's effective `dialogue_mode` deterministically: (1) `>= 1` attached `<Audio 1..3>` voice ref -> unconditionally `dialogue_allowed` (`Auto via Voice`); (2) explicit per-clip override (`dialogue_allowed` or `non_verbal_only`); (3) fallback to episode / channel default (`non_verbal_only` on `knightcore`). Expose a per-clip Dialogue toggle inside `{Custom Clip Builder}` initialized to the active channel's saved default, auto-locked ON when voice refs are attached (restoring prior toggle state if detached), preserved across uploads/tab switches before compile, reset cleanly to the channel default after adding a clip (zero cross-clip carry-over), and producing `0` mutations to `~/.platodoom/config.json` or GCS `channels/<cid>/channel.json`.
  2. **Mixed-Clip Episode Validation, Persistence, Draft Cards & Re-Roll (§3.3):** Persist `dialogue_mode` on every clip in `episode.json` while staying `100%` backward-compatible with legacy pre-FS-031 manifests lacking per-clip `dialogue_mode`. Validate every clip in `validate_episode_manifest` strictly against that clip's own effective `dialogue_mode` so mixed silent + talking episodes (with `0` voice refs or `<Audio 1..3>`) publish cleanly while still rejecting stray `<d>` tags on any `non_verbal_only` sibling clip (`HTTP 400 SPOKEN_WORDS_EXCEEDED`). Display per-clip dialogue state (`Dialogue ON`, `Dialogue ON (Voice)`, `Dialogue OFF`) and an optional per-clip toggle prior to Re-Roll on every draft clip card, evaluate live client guard chips strictly per clip, preserve/honor per-clip `dialogue_mode` on Single-Clip Re-Roll, and display truthful `Mixed (M/N clips ON)` status on the Approve / Publish bar.
  3. **Verbatim Official MiniMax-H3 Dialogue Prompt Conditioning & Channel Guide Override (§2 & §3.4):** Condition the single-call LLM (`1` call only across Episode Compile, Custom Clip Builder, and Single-Clip Re-Roll, across all 3 backends `agy-local`, warm `qwen3.8-27b`, and `gemini`) directly on MiniMax-H3's verbatim official rules from FS-031 §2: sequential speaker IDs `(S1)`, `(S2)` only on speaking characters (`<Subject N> (Sx)`, compound `(S1,S2)` for simultaneous speech, `off-screen` when off-screen, zero `(Sx)` in `retention_analysis:`); first-appearance voice description right outside `<d>` (age/gender, pitch/timbre, tone, pace, accent) whenever a speaker has no `<Audio N>` clip; `<d>[Language] ...</d>` wrapping only language tag + spoken words ending in `.`, `?`, or `!` before `</d>` (keeping delivery/action outside `<d>`); post-speech lip-closure cue and official `says in an off-screen voiceover:` + closed-lips cue for voiceovers; `<scenetrans>` / `<cutoff>` continuity markers; clip-duration pacing; and zero `<d>` duplication in `overall_soundscape:` / `non_diegetic_music:`. When a clip has `dialogue_allowed`, condition out contradictory non-verbal channel guide clauses (such as `knightcore`'s `'zero spoken dialogue required'`) at the LLM input boundary without mutating saved `aesthetics.md` / GCS.
  4. **Deterministic Post-Assembly Normalization, Fail-Fast Validation & Verbatim Parity (§3.4 & §5):** Deterministically normalize `<d>...</d>` terminal punctuation, strip stray `(Sx)` from `retention_analysis:`, strip accidental `<d>` from `overall_soundscape:`, and accurately populate `spoken_dialogue` and `spoken_word_count`. Fail fast with actionable HTTP `400` errors on invalid `dialogue_mode` (`INVALID_DIALOGUE_MODE`), malformed/unclosed `<d>` or missing `[Language]` bracket (`INVALID_DIALOGUE_SYNTAX`), out-of-range `<Audio N>` (`0` voice refs MUST use `[reference generation]` without `+ audio reference`), and `<d>` on `non_verbal_only` clips (`SPOKEN_WORDS_EXCEEDED`) — including Verbatim silent clips containing `<d>` (never silently deleting user-typed Verbatim dialogue). Preserve `<= 10 ms/clip` Verbatim latency and zero brittle prose/word-count blacklists.
  5. **FS-028 + FS-030 Composition:** Ensure stylized visual style (e.g., `Low-Poly PS2 3D CG` Base Zero-LoRA) + FS-030 manual per-image visual retention modes + FS-031 per-clip `Dialogue ON` compose cleanly together on the same clip with zero conflicts.
- **Runtime Verification Hygiene:** Verify cold import/boot (`<= 500 ms`), `<= 10 ms` Verbatim latency, comprehensive unit/HTTP tests across all 3 compiler entrypoints + all 3 backends + Verbatim + mixed silent/talking episodes + legacy compatibility + HTTP 400 fail-fast cases + FS-028/FS-030 non-regression + `node --check` JS syntax, AND boot a real isolated local `FilmsLocalServer` to verify the full mixed-episode + per-clip Dialogue toggle + voice auto-lock + Re-Roll + PS2 stylization flow via scoped `playwright` MCP (`0` JS console errors). Close the browser and stop any temp server cleanly before exiting, and NEVER leave `.playwright-mcp/` artifacts committed.
- **Strict Out-of-Scope Protection:** Zero edits to `notebooks/*.ipynb`, `platodoom/person_ortho.py`, `platodoom/character_swap.py`, `platodoom/web_api.py`, `web/`, `server/`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..030*.mts`, or stock `.sandcastle/*.md` files.

## Seed Specification (`functional_specification_031.md`)
# Functional Specification 031: Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract in `platodoom films`

**Document ID:** `functional_specification_031`  
**Status:** Pure Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio UI, `{Custom Clip Builder}`, Draft Clip Cards, Single-Clip Re-Roll, Ref2VA Prompt-Drafting LLM Node, Thin 6-Section Structural Assembly Wrapper, and Episode Manifest Validation / Publishing)  
**Builds On:** [functional_specification_028.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_028.md) (Official MiniMax-H3 6-Section Ref2VA Prompt Architecture & Input Conditioning) and FS-030 Manual Per-Image-Chip Visual Retention Controls  
**Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`  
**Authoritative Primary-Source References (Quoted Verbatim in §2):**
- `MiniMaxAI/MiniMax-H3` — `docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` (Full-Reference Mode Rewrite Output Format Guide: §2.4 `<Audio N>`, §5.1, §5.4 `Speakers, Audio Sources, and Dialogue`, §6 `overall_soundscape` / `non_diegetic_music`, §7 Complete Multi-Speaker Example)
- `MiniMaxAI/MiniMax-H3` — `docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md` (§4.4 `Speakers, Dialogue, and Singing`, §4.6 `overall_soundscape`)

---

## 1. Executive Summary, Domain Terminology & Scope Boundaries

### 1.1 Business & Operator Objective
Channels such as `knightcore` are intentionally configured with a **channel-wide default** of **Dialogue OFF (`non_verbal_only`)** so default episodes remain non-verbal physical comedy. However, operators frequently need **specific individual clips** inside a silent-by-default channel to contain real spoken dialogue—**without** changing the channel's saved default to Dialogue ON and **without** being forced to upload an `<Audio>` voice sample file.

When an operator enables dialogue for a specific clip (whether rendering a 1-clip episode or stitching together a multi-clip episode that mixes silent clips and talking clips):
1. The operator MUST be able to toggle **Dialogue ON / OFF per clip** directly inside `{Custom Clip Builder}` (and inspect/override per-clip dialogue on draft clip cards and during Single-Clip Re-Roll) while leaving the channel's saved `dialogue_mode` untouched.
2. Mixed episodes (e.g., Clip #1 silent `non_verbal_only` + Clip #2 talking `dialogue_allowed` with `0` voice references + Clip #3 talking `dialogue_allowed` with `<Audio 1>` voice reference) MUST compile, validate, publish to `{GCS Single Source of Truth}`, queue to `{FIFO Batch Notebook}`, and launch on `{Direct Studio Notebook}` cleanly—strictly enforcing zero dialogue on silent clips while permitting valid MiniMax-H3 dialogue on talking clips.
3. The Ref2VA prompt-drafting LLM node and thin 6-section structural wrapper MUST deterministically enforce **MiniMax-H3's exact official dialogue syntax** (verbatim contract in §2), eliminating silent-mime fallbacks caused by non-verbal channel guide text (such as `knightcore`'s *"with zero spoken dialogue required"*) when a clip explicitly enables dialogue.

### 1.2 Explicit Domain Vocabulary (Eliminating Ambiguity)
- **Channel Default (`dialogue_mode` on channel settings):** The saved default for a channel (`"non_verbal_only"` or `"dialogue_allowed"`, stored in `channel.json` and local channel preferences). `knightcore` remains `"non_verbal_only"` by default.
- **Clip (`clip_index: 1..24`):** One single ~2.3s–5.0s (`56`/`73`/`90`/`107`/`124` frames @ 24 fps) MiniMax-H3 video generation unit with its own prompt, visual references, optional voice references, and effective clip-level `dialogue_mode`.
- **Episode (`episode.json`):** The ordered collection of `1..24` clips stitched sequentially into one final video (which may consist of `1` clip by itself or multiple clips stitched back-to-back, including mixed silent and talking clips).

### 1.3 Empirical Root Causes Resolved by This Specification
Direct audit of the live `platodoom films` pipeline against the official MiniMax-H3 guides confirmed four root gaps:
1. **No Per-Clip Dialogue Control:** `{Custom Clip Builder}` currently derives `dialogue_mode` solely from whether a `<Voice>` audio reference is attached or from the channel-wide default; there is no per-clip Dialogue ON/OFF control for text-only spoken dialogue (zero `<Audio>` files).
2. **Episode-Level All-or-Nothing Validation Conflict:** Episode manifest validation currently checks a single episode-level `dialogue_mode` against every clip. When a channel defaults to `"non_verbal_only"`, any clip containing `<d>...</d>` dialogue without an attached `<Audio>` voice file is rejected with `SPOKEN_WORDS_EXCEEDED` (HTTP 400)—and conversely, flipping the whole episode to `"dialogue_allowed"` drops the silent-clip enforcement guard on sibling silent clips.
3. **Incomplete Official MiniMax-H3 Dialogue Rules in the Prompt Writer:** When Dialogue is enabled *without* an attached `<Audio>` voice file, the LLM receives only a single generic sentence (`Use <d>[Language] ...</d> tags cleanly when characters speak`). It omits MiniMax-H3's required official syntax for voice-reference-free speech: sequential speaker IDs `(S1)`, `(S2)` attached to `<Subject N> (Sx)`, compound IDs `(S1,S2)` for simultaneous speech, first-appearance voice descriptions (age, gender, pitch, timbre, speaking rate, accent) placed outside `<d>`, explicit off-screen voiceover phrasing (`says in an off-screen voiceover`) paired with closed-lips rules, post-speech mouth-closure cues, `<scenetrans>` / `<cutoff>` continuity markers, and clip-duration pacing.
4. **Contradictory Non-Verbal Channel Guide Conditioning:** Channels configured for silent comedy—specifically `knightcore` (`"Jump straight into active physical motion and visual comedy with zero spoken dialogue required"`)—feed that non-verbal directive straight into the LLM even when dialogue is enabled for a clip, nudging the LLM to convert spoken situations (`"discussing..."`) into silent lip-mouthing and mime.

### 1.4 Strict Scope Boundaries & Prohibitions (`DO NOT CODE YET`)
- **Zero Implementation Instructions:** This specification strictly defines desired `{functionality}`, exact verbatim external model syntax contracts, state transitions, operational budgets, edge cases, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal function/class designs, regex recipes, and step-by-step coding diffs.
- **Single-Stage LLM Compilation Preserved:** Strictly `1` LLM call per single-clip compile, episode compile, or single-clip re-roll. Zero added writer/critic hops.
- **Zero Colab Notebook Changes Required (Empirically Verified):** Audit of `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, and `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` confirms zero `dialogue_mode` branching in notebook code—all three notebooks forward each clip's compiled 6-section `prompt` directly into MiniMax-H3. Preserve all notebooks untouched unless an empirical regression proves otherwise.
- **Preserved Subsystems (Zero Regression):** Channel-default `"non_verbal_only"` behavior on `knightcore`, attached `<Audio 1..3>` voice-cloning rules (`<= 15.0s` total duration cap), FS-028 visual style presets / Base Zero-LoRA routing / `Styles` references, FS-030 manual per-image retention mode controls, Verbatim mode (`<= 10 ms/clip`), Character Swap, `{Public TikTok-Style Website}`, `{GCS Single Source of Truth}`, and all 3 compiler backends (`agy-local`, warm `qwen3.8-27b`, `gemini`).

---

## 2. Authoritative Verbatim MiniMax-H3 Official Dialogue Specification

> **IMPORTANT:** The excerpts below are copied **VERBATIM** from `MiniMaxAI/MiniMax-H3`'s official primary-source documentation (`docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` and `docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md`). The prompt-drafting LLM system/user instructions, structural wrapper normalization, and technical validators MUST conform strictly to these verbatim specifications.

### 2.1 Verbatim Excerpt — `MiniMaxAI/MiniMax-H3/docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`

#### Top-Level Language Rule
> Write all six rewrite sections in English. Preserve the original language only for dialogue and lyrics inside `<d>` and for text visibly present in the scene.

#### Section 2.4 — `<Audio N>` Speaker-ID Correspondence
> When an `<Audio N>` explicitly corresponds to a target speaker, reuse that speaker's global ID in the definition: write `<Subject N> (Sx)` when the speaker maps to a defined subject, or use a stable voice description followed by `(Sx)` otherwise. The ID comes from the target video's global speaker order and is not independently assigned or renumbered in the audio definition. See Section 5.4 for the speaker-numbering rules:
>
> ```text
> <Audio 1> is the voice-timbre reference for <Subject 1> (S1).
> ```

#### Section 5.1 — Core Shot & Dialogue Markers
> - Give vocal sources stable `(S1)`, `(S2)`, and subsequent IDs. Write dialogue and lyrics as `<d>[Language] ...</d>`.
> - Use `<scenetrans>`, `<cutoff>`, and the corresponding continuity descriptions for dialogue crossing a cut, speech truncated by the video ending, and continuous audio across shots.

#### Section 5.4 — `Speakers, Audio Sources, and Dialogue` (Complete Verbatim)
> The basic speaker-ID and `<d>` formats follow T2VA. When a referenced subject physically speaks, retain both the visual reference label and the speaker ID:
>
> ```text
> <Subject 2> (S1) turns toward the woman and says, <d>[English] Last summer, I went to my grandfather's house. He talked about you.</d>
> ```
>
> `<Subject N>` identifies the referenced subject, while `(Sx)` identifies the actual speaker. When the subject speaks, write `<Subject N> (Sx)`. If the same subject speaks off-screen, keep the same form and mark it as `off-screen`. When the speaker does not correspond to a defined subject, use a stable voice description followed by `(Sx)`.
>
> When verbal content is only a cue within a directly reused BGM or complete soundtrack, and no person, character, narrator, or other independent vocal source physically produces it, use `<Audio N>` as the audible source and do not invent an additional `(Sx)`. If a concrete person, character, narrator, or other independent vocal source produces the voice, assign and reuse `(Sx)` for that source:
>
> ```text
> When <Audio 1> reaches the phrase <d>[English] I'm lonely lonely lonely lonely lonely I'm lonely</d>, <Subject 1> performs the corresponding hand gesture without becoming a separate speaker source.
> ```
>
> When dialogue, narration, or lyrics from reference audio are directly reused, or when the input prompt explicitly requests their reperformance, preserve the exact source words and original language inside `<d>`. Write `[unclear]` for unintelligible spans instead of guessing or paraphrasing them. Standardize punctuation to the basic written marks needed to express the sentence, such as `,`, `.`, `?`, and `!`; remove repeated tildes, emoji, bullets, and repeated or decorative punctuation. End complete statements, questions, and exclamations with `.`, `?`, or `!` respectively before `</d>`.
>
> When only timbre, rhythm, emotion, or delivery is referenced, do not carry the original dialogue from the reference audio into the target video.
>
> Assign `(Sx)` once according to the order of actual vocal events in the target video. Reuse the corresponding ID at every actual vocal event in `detailed_description`; an `<Audio N>` definition bound to a target speaker in `subject_definitions` also reuses the same `(Sx)` but never assigns a new one independently. Do not write `(Sx)` in `retention_analysis`. Verbal cues that exist only within a directly reused BGM or complete soundtrack use `<Audio N>`; voices physically produced by a concrete person, character, narrator, or other independent vocal source use `(Sx)`.

#### Section 6 — `overall_soundscape` Dialogue Separation Rule (Verbatim)
> `overall_soundscape` summarizes ambience and physical sounds across the full video. Dialogue, singing, and sound events synchronized to a particular shot remain in `detailed_description`:
> ...
> Write complete dialogue and lyrics only inside `<d>` in `detailed_description`; do not repeat them in these two sections.

#### Section 7 — Official Complete Ref2VA Example (Showing Both `<Audio 1>` Speaker `S1` AND Voice-Reference-Free Speaker `S2` Verbatim)
> ```text
> subject_definitions:
> <Subject 1> is the coffee-shop environment in <Picture 1>, featuring an exposed brick wall, an orange tufted sofa with patterned pillows, a neon sign, and a wooden coffee table.
> <Subject 2> is the fluffy white Samoyed in <Picture 2>, <Picture 3>, and <Picture 4>, with thick white fur, pointed ears, a dark nose, and a curved tail.
> <Subject 3> is the young blonde woman in <Video 1>, with long blonde hair and a light-pink button-down shirt with rolled-up sleeves.
> <Subject 4> is the young man in <Video 2>, with short wavy brown hair and a dark-grey hoodie with drawstrings.
> <Audio 1> is the voice-timbre reference for <Subject 3> (S1), containing a spoken English vocal layer.
>
> summary:
> [reference generation + audio reference] The target video shows <Subject 3> eating a cookie in <Subject 1>. <Subject 4> enters with <Subject 2>, which lunges toward the cookie. The three-shot exchange uses <Audio 1> as the voice-timbre reference for <Subject 3> and ends with a canned audience laugh.
>
> retention_analysis:
> <Subject 1> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the exposed brick wall, orange tufted sofa, patterned pillows, neon sign, and wooden coffee table are retained.
> <Subject 2> (appears in [Shot 1], [Shot 2]): fully_preserved - the Samoyed's thick white fur, pointed ears, dark nose, and curved tail are retained.
> <Subject 3> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the blonde woman's identity, long hair, and light-pink shirt are retained.
> <Subject 4> (appears in [Shot 1], [Shot 2]): fully_preserved - the young man's short wavy brown hair and dark-grey hoodie are retained.
> <Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 3> without copying the original signal.
>
> detailed_description:
> The target video uses a realistic multi-camera sitcom style with warm indoor lighting.
> [Shot 1] A medium shot establishes <Subject 1>, the coffee shop with its exposed brick wall, orange tufted sofa, patterned pillows, neon sign, and wooden coffee table. <Subject 3> (S1), the young woman with long blonde hair and a light-pink button-down shirt with rolled-up sleeves, sits on the sofa holding a chocolate-chip cookie. From the left, <Subject 4>, the young man with short wavy brown hair and a dark-grey hoodie with drawstrings, enters holding the leash of <Subject 2>, the thick-furred white Samoyed with pointed ears, a dark nose, and a curved tail. The dog lunges toward the cookie and pulls the leash taut. <Subject 3> (S1) jerks her hand back and, using the clear youthful voice timbre referenced from <Audio 1>, exclaims with light annoyance, <d>[English] Hey! Watch your dog!</d> She closes her lips and guards the cookie while <Subject 4> pulls the dog back.
> [Shot 2] At 00:03.000, the shot cuts to a close-up of <Subject 4> (S2), the young man in the dark-grey hoodie from Shot 1, sitting beside <Subject 3> on the sofa and holding <Subject 2> securely in his arms. <Subject 4> (S2) says in a casual young male voice with a playful tone and an easy conversational pace, <d>[English] He just likes cookies more than me.</d> He closes his mouth into an apologetic smile and strokes the dog's thick white fur.
> [Shot 3] At 00:05.000, the shot cuts to a close-up of <Subject 3> (S1), the blonde woman in the light-pink shirt from Shot 1. Her annoyance softens as she looks toward the Samoyed. <Subject 3> (S1) replies in the same clear youthful voice referenced from <Audio 1> with an amused cadence, <d>[English] Well, he has good taste at least.</d> She smiles and raises the cookie in a small toast-like gesture. A classic canned audience laugh begins immediately after the line and continues through the final frame.
>
> overall_soundscape:
> Soft indoor coffee-shop room tone continues throughout the scene.
>
> non_diegetic_music:
> N/A
> ```

### 2.2 Verbatim Excerpt — `MiniMaxAI/MiniMax-H3/docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md`

#### Section 4.4 — `Speakers, Dialogue, and Singing` (Complete Verbatim)
> Subjects who speak, sing, or produce an off-screen human voice use stable IDs such as `(S1)` and `(S2)`. When multiple already-numbered speakers speak or sing together, use a compound ID such as `(S1,S2)`. A speaker keeps the same ID across shots; characters who never vocalize receive no speaker ID.
>
> When a speaker first appears, provide enough information from the visual and audio context to establish a stable identity, such as character type, age, gender, whether the person is on-screen, pitch, timbre, speaking rate, or accent. Place the speaker's identifying phrase, ID, action, and delivery outside `<d>`. Inside `<d>`, include only the language tag and the actual user-provided spoken content. Preserve every original word and punctuation mark verbatim; do not translate or rewrite them.
>
> ```text
> The young woman with a quiet, breathy voice (S1) says: <d>[English] I get off at the next station.</d>
> The two children (S1,S2) shout together, <d>[English] Wait for us!</d>
> ```
>
> For voiceover, use the exact phrase `says in an off-screen voiceover`. Immediately after every voiceover `<d>` block, state that the corresponding on-screen character's lips remain closed:
>
> ```text
> The man (S1) says in an off-screen voiceover: <d>[English] I still remember that road.</d> while his lips remain completely closed.
> ```
>
> When the same line of dialogue or lyrics crosses a cut, use `<scenetrans>` at the connecting points in both parts and explicitly state that the audio continues across the cut. Use `<cutoff>` when speech is truncated by the end of the video. Continuity may be expressed with `continues seamlessly across the cut`, `continues uninterrupted into the next shot`, `carries over from the previous shot`, or `remains audible across the transition`.

#### Section 4.6 — `overall_soundscape` (Complete Verbatim)
> Use 1–4 English sentences in one continuous paragraph to summarize the ambient sound, physical action sounds, and non-verbal human sounds across the full video, such as wind, rain, traffic, footsteps, fabric movement, impacts, breathing, laughter, or panting. Dialogue, singing, and diegetic music already belong in the multimodal description and should not be repeated here. Use `N/A` only when the user explicitly requests complete silence throughout the video.

---

## 3. Desired Functional Behavior (`{functionality}` & State Transitions)

### 3.1 Per-Clip Dialogue Mode Precedence & State Model
Every Ref2VA clip resolves a single deterministic effective `dialogue_mode` (`"non_verbal_only"` or `"dialogue_allowed"`) according to the following strict precedence:
1. **Attached `<Audio 1..3>` Voice References (Highest Precedence — Automatic ON):** If a clip has `>= 1` attached voice reference, its effective `dialogue_mode` is unconditionally `"dialogue_allowed"` (auto-enabled without overwriting the channel's saved default).
2. **Explicit Per-Clip Override:** If the operator explicitly enabled or disabled dialogue for that individual clip (`clip.dialogue_mode` set to `"dialogue_allowed"` or `"non_verbal_only"`), honor that clip's explicit choice regardless of the channel's saved default.
3. **Episode / Channel Default Inheritance (Fallback):** When neither voice references nor a per-clip override is specified, inherit the episode's `dialogue_mode` (or the active channel's saved `dialogue_mode` default—`"non_verbal_only"` on `knightcore`).

### 3.2 `{Custom Clip Builder}` Per-Clip Dialogue UX
1. **Per-Clip Dialogue Control:**
   - Inside `{Custom Clip Builder}` (alongside Frames, Camera, and Verbatim controls), expose a clear, compact **Dialogue** toggle (e.g., `Dialogue ON` checkbox/switch) governing **only the clip currently being authored**.
   - **Default State:** Initializes cleanly to the active channel's saved `dialogue_mode` (OFF on `knightcore`; ON on channels whose saved default is `dialogue_allowed`).
   - **Auto-Enable on Voice Attachment:** Attaching `>= 1` `<Voice>` reference to the pending clip visually indicates Dialogue is automatically ON (`Auto via Voice`) and prevents disabling dialogue while a voice clip remains attached; removing all `<Voice>` references restores the operator's toggle state cleanly.
   - **Zero Cross-Clip Carry-Over:** After **Compile & Add Clip** succeeds and resets the composer for the next independent clip, the per-clip Dialogue toggle resets cleanly back to the active channel's saved default (so enabling Dialogue on Clip #2 does NOT silently force Clip #3 to be a talking clip unless the operator checks it again).
   - **Channel Default Preserved:** Toggling per-clip Dialogue MUST NEVER mutate the channel's saved `dialogue_mode` in `~/.platodoom/config.json` or GCS `channels/<cid>/channel.json`.
   - **Zero Reset on Channel Refreshes:** Uploading a Set/Asset/Voice or switching tabs before compiling Clip #1 MUST NOT wipe an operator-toggled per-clip Dialogue setting.

### 3.3 Draft Clip Cards, Technical Guards & Single-Clip Re-Roll Parity
1. **Per-Clip Persistence in `episode.json`:**
   - Every compiled clip object persists its resolved `dialogue_mode` (`"non_verbal_only"` or `"dialogue_allowed"`), alongside `spoken_dialogue`, `spoken_word_count`, and `voice_references`.
   - Legacy pre-FS-031 clips lacking a `dialogue_mode` field remain 100% valid and inherit `dialogue_allowed` if they have `voice_references`, otherwise the parent episode's `dialogue_mode`.
2. **Draft Clip Card Visibility & Re-Roll Override:**
   - Each compiled clip card in the episode draft visibly displays its clip-level dialogue state (e.g., `Dialogue ON`, `Dialogue ON (Voice)`, or `Dialogue OFF`) and lets the operator toggle that clip's `dialogue_mode` prior to clicking **Re-Roll Clip** (locked ON while the clip has attached `<Audio>` voice references).
   - **Re-Roll Continuity:** Re-rolling a single clip transmits and honors that clip's own `dialogue_mode` (defaulting to the clip's persisted `dialogue_mode`, or the operator's updated toggle on that clip card), while preserving every sibling clip byte-for-byte untouched.
   - **Per-Clip Technical Guard Evaluation:** Each clip card's guard chips evaluate dialogue compliance strictly against **that clip's** effective `dialogue_mode` (so a talking Clip #2 on `knightcore` shows green/healthy when its clip `dialogue_mode` is `"dialogue_allowed"`, while a silent Clip #1 still flags red if `<d>` tags are manually typed into it while its clip `dialogue_mode` is `"non_verbal_only"`).
3. **Mixed-Clip Episode Validation & Publishing:**
   - Episode manifest validation (`validate_episode_manifest`) MUST validate each clip against **that clip's own effective `dialogue_mode`** (`"dialogue_allowed"` if clip has voice refs or `clip.dialogue_mode == "dialogue_allowed"`, else `"non_verbal_only"` if `clip.dialogue_mode == "non_verbal_only"`, else episode `dialogue_mode`).
   - An episode containing Clip #1 (`non_verbal_only`, `0` spoken words) and Clip #2 (`dialogue_allowed`, valid `<d>[English] ...</d>` lines, `0` voice refs) MUST pass validation, publish to GCS, enqueue to the FIFO Batch Queue, and launch on `{Direct Studio Notebook}` with zero `SPOKEN_WORDS_EXCEEDED` errors.
   - Episode-level `dialogue_mode` in `episode.json` MUST accurately summarize whether the episode contains any dialogue-enabled clips (`"dialogue_allowed"` if any clip has `dialogue_allowed` or voice refs, else `"non_verbal_only"`), while each individual clip retains its own `dialogue_mode` so silent clips remain strictly protected against stray `<d>` tags.
   - The Approve / Publish summary bar MUST reflect mixed episodes truthfully (e.g., `Dialogue: Mixed (1/2 clips ON)` when some clips talk and others are silent, rather than misleadingly claiming `Dialogue OFF`).

### 3.4 Deterministic Prompt-Writer Conditioning & Official MiniMax-H3 Dialogue Authoring
Across **all 3 compiler entrypoints** (`{Custom Clip Builder}` single-clip compile, Episode/Montage compile, and Single-Clip Re-Roll) and **all 3 LLM backends** (`agy-local`, warm `qwen3.8-27b`, `gemini`):

1. **Contradiction-Free Channel Aesthetics Conditioning (Source-Level Fix):**
   - When a clip's effective `dialogue_mode` is `"dialogue_allowed"` (whether via per-clip toggle, channel default, or attached voice references), the input conditioning layer MUST neutralize or supersede non-verbal / zero-dialogue clauses inside channel `aesthetics.md` / `aesthetic_vibe` (such as `knightcore`'s *"with zero spoken dialogue required"*) with an explicit active dialogue directive—without altering non-dialogue motion, vibe, or sound DNA and without mutating the channel's saved `aesthetics.md` on disk/GCS.
   - When a clip's effective `dialogue_mode` is `"non_verbal_only"`, `aesthetics.md` dialogue guidance passes through untouched.
2. **Complete Official MiniMax-H3 Dialogue Instructions for the LLM Prompt Writer:**
   - Whenever a clip has `dialogue_mode == "dialogue_allowed"` (with **or** without attached `<Audio 1..M>` voice references), the prompt-drafting LLM MUST be instructed with MiniMax-H3's exact official dialogue contract from §2:
     - **Speaker IDs:** Assign sequential global speaker IDs `(S1)`, `(S2)`, `(S3)` strictly in order of actual vocal events, only to characters/voices that actually speak (never assign `(Sx)` to non-speaking characters; never write `(Sx)` inside `retention_analysis:`). Use compound `(S1,S2)` when numbered speakers speak simultaneously.
     - **Referenced Subject Format:** When a referenced visual subject speaks, always keep both labels: `<Subject N> (Sx)` (and mark `off-screen` if that subject speaks off-screen).
     - **Voice-Reference-Free Speech (`0` `<Audio>` clips, OR a secondary speaking character without an `<Audio>` clip in a voice-attached scene):** On that speaker's first vocal appearance, describe their vocal identity right outside `<d>` (character type/age/gender, pitch/timbre, tone, speaking rate, or accent—matching Official Section 7 `[Shot 2]` and Base Section 4.4).
     - **Voice-Reference-Bound Speech (`>= 1` `<Audio j>` clip):** Bind `<Audio j>` to `<Subject N> (Sx)` (or narrator `(Sx)`) in `subject_definitions:` using the target video's global speaker order; include `+ audio reference` in `summary:`; mark `<Audio j>: reference - ...` in `retention_analysis:`; cite `<Audio j>` in `detailed_description:` when that bound speaker talks.
     - **`<d>[Language] ...</d>` Content Hygiene:** Inside `<d>...</d>`, place **only** the language bracket (e.g., `[English]`) and the exact spoken words ending in `.`, `?`, or `!` before `</d>` (preserve explicit user-supplied lines verbatim; standardize decorative punctuation/emoji/repeated tildes; place speaker ID, delivery, and physical actions strictly outside `<d>`).
     - **Lip-Sync & Voiceover Hygiene:** After on-screen speech finishes, include a brief natural closure cue (e.g., closing lips/mouth before silent beats) where helpful; for off-screen voiceovers, use the exact official phrase `says in an off-screen voiceover:` followed immediately after `</d>` by stating that the on-screen character's lips remain closed.
     - **Shot-Cut & Duration Pacing:** Use `<scenetrans>` + continuity phrasing only if a line crosses a cut, `<cutoff>` if speech is cut off by the clip ending, and pace total spoken words realistically for the clip's frame duration (roughly `<= 12–18` words / 1–2 crisp lines for `124f` `5.0s`, proportionally tighter for `56f`–`90f`, while never rejecting valid creative length via brittle word-count blacklists).
     - **Section Isolation:** Write spoken dialogue exclusively inside `<d>...</d>` in `detailed_description:`; NEVER duplicate spoken lines or `<d>` tags inside `overall_soundscape:` or `non_diegetic_music:`.
3. **Deterministic Thin Structural Assembly & Technical Validation:**
   - **For `dialogue_allowed` clips:**
     - Deterministically ensure every `<d>...</d>` block has clean terminal punctuation (`.`, `?`, `!`, or `…`) immediately before `</d>` and strips stray decorative whitespace.
     - Deterministically strip any stray `(Sx)` tokens from `retention_analysis:` and strip any accidental `<d>...</d>` tags leaked into `overall_soundscape:`.
     - Deterministically populate `spoken_dialogue` (extracted verbatim from `<d>...</d>` blocks) and accurate `spoken_word_count`.
     - Validate strict technical invariants (fail fast with actionable `{errors}` — never silent corruption):
       - Zero unclosed/mismatched `<d>` or `</d>` tags,
       - Every `<d>...</d>` block begins with a valid bracketed language tag (`[English]`, `[Spanish]`, etc.),
       - Zero `<d>` tags in `overall_soundscape:` or `non_diegetic_music:`,
       - Zero `(Sx)` speaker IDs in `retention_analysis:`,
       - Zero out-of-range `<Audio N>` references (when `0` voice references are attached, `<Audio N>` tokens MUST be absent and `summary:` MUST use `[reference generation]`, NOT `[reference generation + audio reference]`).
     - **Zero Creative-Prose Rejection Hacks:** Do NOT reject valid dialogue clips with arbitrary word-count limits or content blacklists; technical checks cover syntax/tag integrity only.
   - **For `non_verbal_only` clips (`0` voice refs):**
     - Deterministically reject or strip forbidden `<d>...</d>` tags and enforce `spoken_word_count == 0`, preserving 100% parity with existing silent-clip guards.
   - **Verbatim Mode (`verbatim=True`, `0` LLM calls):**
     - When Verbatim mode is combined with per-clip `dialogue_mode == "dialogue_allowed"`, preserve the operator's literal `<Subject N> (S1) ... <d>[English] ...</d>` text cleanly inside `[Shot 1]`, normalize terminal punctuation inside `<d>...</d>`, extract `spoken_dialogue` / `spoken_word_count`, and pass validation cleanly in `<= 10 ms`.
     - When Verbatim mode is combined with `dialogue_mode == "non_verbal_only"` and `0` voice refs, if the operator's verbatim text contains `<d>...</d>`, fail fast clearly (HTTP 400 `SPOKEN_WORDS_EXCEEDED` instructing the operator to check Dialogue ON for the clip) rather than silently deleting the user's handwritten dialogue!

---

## 4. Operational & Performance Budgets

| Budget Dimension | Mandatory Operational Constraint |
|---|---|
| **Cold Boot & Hot Startup Overhead** | `<= 500 ms` CLI/server cold boot; zero added heavy dependencies or eager imports. |
| **LLM Compilation Call Count** | Strictly **`1`** LLM call per single-clip compile, episode compile, or single-clip re-roll (zero extra dialogue-rewrite or critic LLM hops). |
| **Verbatim Assembly Latency** | **`<= 10 ms/clip`** (`0` LLM calls, `0` network calls) for both `dialogue_allowed` and `non_verbal_only` clips. |
| **GCS Network Overhead** | **`0`** additional GCS RPCs on channel load, clip compile, or episode publish (`dialogue_mode` persists inline inside existing clip entries of `episode.json`). |
| **Channel Default Isolation** | **`0`** mutations to `~/.platodoom/config.json` or GCS `channels/<cid>/channel.json` when toggling per-clip dialogue. |
| **Legacy Manifest Compatibility** | **`100%`** backward compatibility with all existing pre-FS-031 `episode.json` files lacking per-clip `dialogue_mode`. |
| **Colab Rendering Compatibility** | **`0`** regressions across `{Direct Studio Notebook}` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`) and `{FIFO Batch Notebook}` (`MiniMax_H3_Episode_Batch.ipynb`). |
| **Studio Frontend JS Integrity** | **`0`** JavaScript syntax errors (`node --check`) and **`0`** uncaught browser page errors during full E2E flows. |

---

## 5. Edge Cases & Failure Modes

1. **Silent Channel + Single Talking Clip (Primary Operator Case — `knightcore`, 0 Voice Refs):**
   - Channel default stays `non_verbal_only`. Operator checks per-clip `Dialogue ON`, compiles Clip #1 (`"discussing how to up their protein intake..."`), and publishes the 1-clip episode.
   - Outcome: LLM outputs `<Subject 1> (S1)` and `<Subject 2> (S2)` with voice descriptions outside `<d>` and `<d>[English] ...</d>` lines inside `detailed_description:`, zero `<Audio N>` tokens, `[reference generation]` (no `+ audio reference`) on `summary:`, zero `<d>` in `overall_soundscape:`, zero `(Sx)` in `retention_analysis:`, and episode publishes cleanly (HTTP 200).
2. **Mixed Multi-Clip Episode (Clip #1 Silent + Clip #2 Talking Without Voice File + Clip #3 Talking With `<Audio 1>`):**
   - Clip #1 (`non_verbal_only`) enforces `0` `<d>` tags; Clip #2 (`dialogue_allowed`, `0` voices) validates valid text-only `<d>` dialogue with zero `<Audio N>`; Clip #3 (`dialogue_allowed`, `<Audio 1>`) validates `<Audio 1>` bijection + `[reference generation + audio reference]` + `<Audio 1>: reference - ...`.
   - Publishing, batch queueing, and Colab launch succeed cleanly; reordering or deleting clips preserves each clip's `dialogue_mode` intact.
3. **Mixed Dialogue Speakers Inside One Clip (1 Speaker With `<Audio 1>` + 1 Speaker Without Voice File):**
   - Matches Official Section 7 (`[Shot 1]`–`[Shot 3]`): `<Subject 1> (S1)` cites `<Audio 1>`, while `<Subject 2> (S2)` speaks using a text voice description without inventing `<Audio 2>`. Validator accepts both speakers cleanly.
4. **Silent Clip Accidentally Containing `<d>` Tags Inside a Mixed Episode:**
   - Even though Clip #2 in the same episode has `dialogue_allowed`, if Clip #1 has `clip.dialogue_mode == "non_verbal_only"` and `0` voice refs and someone manually edits `<d>[English] Hi.</d>` into Clip #1's prompt, validation MUST reject Clip #1 specifically (`HTTP 400 SPOKEN_WORDS_EXCEEDED`, identifying Clip #1) rather than silently allowing it.
5. **Malformed `<d>` Syntax Returned by LLM or Typed in Verbatim / Draft Textarea:**
   - Unclosed `<d>` tag, empty `<d></d>`, or missing `[Language]` bracket (e.g., `<d>Hello world.</d>` instead of `<d>[English] Hello world.</d>`): MUST fail fast with a concrete, actionable validation `{errors}` code/message (`INVALID_DIALOGUE_SYNTAX`) naming the offending clip and required `<d>[Language] ...</d>` format.
6. **Per-Clip Dialogue Toggle Reset After Adding Clip:**
   - On `knightcore` (`non_verbal_only` default), operator checks `Dialogue ON` for Clip #1 and clicks **Compile & Add Clip #1**. Composer resets for Clip #2 with `Dialogue` back to OFF (matching `knightcore`'s default).
7. **Voice Reference Attached Then Detached Before Compile:**
   - Attaching a `<Voice>` chip locks Dialogue ON (`Auto via Voice`). Detaching all `<Voice>` chips unlocks the toggle and restores the operator's prior checkbox state cleanly.
8. **Combining Stylized Visual Style (FS-028, e.g., `Low-Poly PS2 3D CG`) + Per-Clip Dialogue ON + Manual Retention Controls (FS-030):**
   - All three features compose cleanly on the same clip: Base Zero-LoRA (`r34l1sm` OFF), PS2 low-poly `style_opening` above `[Shot 1]`, locked per-image visual retention markers (zero `(Sx)` in `retention_analysis:`), AND official MiniMax-H3 `<Subject N> (Sx) ... <d>[English] ...</d>` dialogue inside `detailed_description:`.
9. **Invalid `dialogue_mode` Input via API:**
   - Any unrecognized per-clip or request `dialogue_mode` string (e.g., `"talk"`, `true`, `123`) MUST fail fast with HTTP 400 (`INVALID_DIALOGUE_MODE`) listing valid values (`non_verbal_only`, `dialogue_allowed`)—never silently coerced.
10. **Non-English Dialogue Language Inside `<d>`:**
    - Preserves original spoken language verbatim inside `<d>[Spanish] ... </d>`, `<d>[Japanese] ... </d>`, etc., while keeping all six section headers, descriptions, and framing in English per Official §1.

---

## 6. Measurable `{correct required outputs}` (Verification Contract)

Implementation is `{sufficient}` ONLY when all of the following are objectively verified against live runtime behavior (unit + live HTTP `FilmsLocalServer` + real headless browser E2E + JS V8 syntax):

1. **Per-Clip UI & Isolation:**
   - `{Custom Clip Builder}` displays a per-clip Dialogue control initialized to the active channel's default (`OFF` on `knightcore`, `ON` on `dialogue_allowed` channels), auto-locked `ON` when voice refs are attached, preserved across asset uploads/tab switches before compile, reset to channel default after adding a clip, and producing `0` mutations to saved channel settings.
2. **Verbatim Official MiniMax-H3 Compliance in Compiled Prompts:**
   - Compiling a `knightcore` clip with per-clip `Dialogue ON` and `0` voice refs across `agy-local`, warm `qwen3.8-27b`, and `gemini`:
     - LLM input omits/overrides `knightcore`'s silent-only nudge and includes the complete official speaker-ID, voice-description, `<d>[Language] ...</d>`, lip-closure, voiceover, and soundscape-separation rules from §2.
     - Compiled output contains `[reference generation]` (without `+ audio reference`), valid `<Subject N> (Sx)` speaker tags with voice description outside `<d>`, properly punctuated `<d>[Language] ...</d>` blocks in `detailed_description:`, `0` `<d>` tags in `overall_soundscape:` / `non_diegetic_music:`, `0` `(Sx)` tags in `retention_analysis:`, `0` invented `<Audio N>` tokens, and accurate non-zero `spoken_dialogue` / `spoken_word_count`.
3. **Mixed-Clip Episode Lifecycle:**
   - A 2- or 3-clip `knightcore` episode mixing silent (`non_verbal_only`) and talking (`dialogue_allowed`, `0` voices and/or `<Audio 1>`) clips compiles, passes `validate_episode_manifest`, displays accurate per-clip guard chips and `Mixed` Approve-bar status, supports Re-Roll with per-clip dialogue toggle preservation/override, and publishes to GCS (HTTP 200) cleanly—while still rejecting `<d>` tags injected into a `non_verbal_only` sibling clip with HTTP 400 `SPOKEN_WORDS_EXCEEDED`.
4. **Fail-Fast Validation & Verbatim Parity:**
   - Invalid `dialogue_mode` returns HTTP 400 (`INVALID_DIALOGUE_MODE`); malformed/unclosed `<d>` or missing `[Language]` returns HTTP 400 (`INVALID_DIALOGUE_SYNTAX`); Verbatim talking clip compiles in `<= 10 ms` preserving `<d>[Language] ...</d>` verbatim; Verbatim silent clip containing `<d>` fails fast with HTTP 400 `SPOKEN_WORDS_EXCEEDED`.
5. **Zero Regression & Real-Browser Verification:**
   - All existing `FS-028`, `FS-030`, and Batch UI suites pass `100%`, `node --check` passes on rendered Studio JS, and real headless browser E2E confirms creating a mixed silent + talking `knightcore` episode (combined with `Low-Poly PS2 3D CG` stylization) completes with `0` uncaught page errors.


## Discovery Artifact: `codebase-map.md`
# FS-031 Codebase & Runtime Dataflow Map

**Target Specification:** `functional_specification_031.md` — Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract in `platodoom films` (building directly on FS-028 & FS-030)  
**Domain Vocabulary Anchor:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Run ID:** `20261224T051418-237-mkg3`  
**Branch:** `agent/codebase-mapper-20261224T051418-237-mkg3`

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Repository Layout (FS-031 Scope)
```text
platodoom-cli/
├── LANGUAGE.md                          # Authoritative domain & evaluation glossary
├── functional_specification_031.md      # Pure requirements specification + verbatim MiniMax-H3 dialogue rules
├── bin/platodoom.mjs                    # Node CLI launcher & RUNTIME_BUNDLE_MANIFEST (177 files)
├── channels/
│   └── knightcore/aesthetics.md         # Repo-local default knightcore aesthetics markdown
├── platodoom/
│   ├── channels.py                      # Domain constants, channel prefs, 6-section Ref2VA formatter/validator,
│   │                                    # episode manifest validator, ChannelGCSStore & ChannelDriveStore (9127 lines)
│   ├── visual_styles.py                 # Pure-stdlib visual styles, aesthetics conditioning, retention resolver (1007 lines)
│   ├── episode_compiler.py              # MINIMAX_H3_REF2VA_SYSTEM_PROMPT, LLM prompt builders, clip hydration,
│   │                                    # compile_single_custom_clip, compile_episode_prompts, compile_verbatim_episode,
│   │                                    # reroll_single_clip (3957 lines)
│   ├── films.py                         # Local Studio HTTP server (FilmsLocalServer) + embedded SPA HTML/CSS/JS (20500 lines)
│   ├── gemini_compiler.py               # Direct Gemini structured JSON runner + website Custom Scene compiler (1252 lines)
│   ├── batch_queue.py                   # GCS FIFO queue (`queue/episodes/`) + enqueue_episode_job (2200 lines)
│   ├── films_colab.py                   # Direct Colab notebook staging & profile alignment (4115 lines)
│   ├── bundle.py                        # Python RUNTIME_BUNDLE_MANIFEST (177 files; 100% parity with bin/platodoom.mjs)
│   └── config.py                        # ~/.platodoom/config.json loader/saver (default dialogue_mode="non_verbal_only")
├── notebooks/                           # 6 Colab notebooks (0 occurrences of dialogue_mode / spoken_dialogue)
└── tests/
    ├── test_fs028_visual_styles_and_zero_lora.py
    ├── test_fs030_visual_retention_controls.py
    ├── test_batch_architecture_and_ui.py
    └── test_batch_storage_and_compiler.py
```

### 1.2 Active Entry Points & Runtime Configuration
- **Studio Server & UI:** `platodoom films` launches `FilmsLocalServer` in `platodoom/films.py`, serving the embedded single-page Ref2VA Episode Studio UI and JSON HTTP APIs:
  - `GET /api/channels/<cid>` — loads channel manifest, local preferences, GCS assets, compiler capabilities.
  - `POST /api/channels/<cid>/settings` (`platodoom/films.py:18559–18634`) — updates channel-wide default settings (`~/.platodoom/config.json` + GCS `channels/<cid>/channel.json`).
  - `POST /api/channels/<cid>/clips/compile` (`platodoom/films.py:18636–18683`) — `{Custom Clip Builder}` single-clip compilation (`compile_single_custom_clip`).
  - `POST /api/channels/<cid>/compile` (`platodoom/films.py:18928–19019`) — multi-clip montage / continuous narrative compilation (`compile_episode_prompts`).
  - `POST /api/channels/<cid>/reroll-clip` (`platodoom/films.py:19021–19085`) — single-clip re-roll (`reroll_single_clip`).
  - `POST /api/channels/<cid>/episodes/publish` (`platodoom/films.py:19087–19097`) — validates and persists `channels/<cid>/episodes/<episode_id>/episode.json` in GCS.
  - `POST /api/channels/<cid>/batch/enqueue` — publishes `episode.json` and enqueues FIFO job to `queue/episodes/<job_id>.json`.
  - `POST /api/channels/<cid>/colab/launch` — publishes/verifies `episode.json` and stages `{Direct Studio Notebook}`.
- **Persistence & Storage:**
  - Local user channel defaults: `~/.platodoom/config.json` under `films.channels.<cid>.dialogue_mode` (defaults to `"non_verbal_only"` in `platodoom/config.py:85` and `platodoom/channels.py:407,3656`).
  - Channel pack in `{GCS Single Source of Truth}`: `gs://<bucket>/channels/<cid>/channel.json` (`dialogue_mode`, `aesthetic_vibe`, `aesthetics_markdown`, `style_bible.dialogue_mode`).
  - Episode manifest in `{GCS Single Source of Truth}`: `gs://<bucket>/channels/<cid>/episodes/<episode_id>/episode.json` (`schema_version: 2`, top-level `dialogue_mode`, `clips[]` array).
- **Bundle Manifest Parity (Verified):** `platodoom/bundle.py` and `bin/platodoom.mjs` both declare exactly **177** tracked paths with **0** drift. Keeping FS-031 edits inside existing bundled modules (`platodoom/channels.py`, `platodoom/visual_styles.py`, `platodoom/episode_compiler.py`, `platodoom/films.py`) requires zero bundle manifest edits; adding any new Python module would require symmetric entries in both files.

---

## 2. End-to-End Dataflow, Storage & Root-Cause Analysis

### 2.1 Current Runtime Dataflow (`dialogue_mode`, `<d>`, `(Sx)`, `<Audio N>`, `aesthetics.md`)

```text
[1. Channel Defaults & Aesthetics Load]
  ~/.platodoom/config.json (get_channel_preferences) + GCS channel.json + channels/<cid>/aesthetics.md
      │
      ▼
[2. Studio UI State (platodoom/films.py JS)]
  kcState.dialogueMode (channel default ONLY; no kcState.customClip.dialogueMode)
  effectiveKcDialogueMode(clip):
    - Checks clip.voice_references.length > 0 -> "dialogue_allowed"
    - BUG: Checks hasAnyBoundVoice() across ENTIRE episode -> upgrades silent sibling clips!
    - Ignores clip.dialogue_mode completely -> falls back to kcState.dialogueMode
      │
      ▼
[3. Compilation Entrypoints]
  A) {Custom Clip Builder}: POST /api/channels/<cid>/clips/compile (films.py:18636)
     -> sends dialogue_mode = cc.voiceRefs.length > 0 ? "dialogue_allowed" : kcState.dialogueMode
     -> server reads str(body.get("dialogue_mode") or prefs_curr.get("dialogue_mode") or "non_verbal_only")
     -> compile_single_custom_clip (episode_compiler.py:3564)
  B) Episode Montage/Narrative: POST /api/channels/<cid>/compile (films.py:18928)
     -> compile_episode_prompts / compile_verbatim_episode (episode_compiler.py:2575, 2872)
  C) Single-Clip Re-Roll: POST /api/channels/<cid>/reroll-clip (films.py:19021)
     -> rerollKcClip (films.py:13575) does NOT pass clip.dialogue_mode
     -> reroll_single_clip (episode_compiler.py:3120) reads ONLY episode-level draft.dialogue_mode
  D) Website Custom Scene: compile_website_custom_scene_submission (gemini_compiler.py:557)
     -> delegates to compile_single_custom_clip(..., compiler_backend="gemini")
      │
      ▼
[4. LLM Prompt Conditioning & Single-Stage Call]
  condition_aesthetics_markdown_for_style(raw_aesthetics, eff_visual_style)  [visual_styles.py:494]
    - Strips live-action visual phrases ONLY when stylized; NEVER strips/overrides non-verbal clauses!
  Dialogue prompt instructions:
    - With voice refs: _build_voice_reference_instructions (episode_compiler.py:1244)
    - Without voice refs + dialogue_allowed: 1-line stub ONLY (lines 1416, 1600, 3824)
    - MINIMAX_H3_REF2VA_SYSTEM_PROMPT (lines 107-140): lacks full official MiniMax-H3 dialogue contract
  Backends: agy-local | warm qwen3.8-27b | gemini (strictly 1 LLM call)
      │
      ▼
[5. Thin 6-Section Structural Wrapper & Technical Validation]
  _build_clip_ref2va_prompt (episode_compiler.py:2076)
    -> BUG (Verbatim): silently strips `<d>...</d>` via _strip_dialogue_tags() when non_verbal_only!
    -> format_ref2va_prompt (channels.py:2017):
         * Normalizes `<d>...</d>` terminal punctuation in detailed_description
         * Strips single `(S1)` in retention_analysis (misses compound `(S1,S2)`)
         * Does NOT strip leaked `<d>...</d>` from overall_soundscape
    -> validate_ref2va_prompt (channels.py:2546):
         * Rejects `<d>` when non_verbal_only & voice_count == 0 -> SPOKEN_WORDS_EXCEEDED
         * Checks `(S1)` in retention_analysis (misses compound `(S1,S2)`)
         * Missing checks for dialogue_allowed: unclosed/mismatched `<d>`, empty `<d></d>`,
           missing `[Language]` bracket, `<d>` in overall_soundscape / non_diegetic_music,
           stray `[audio reference]` in summary when voice_count == 0
  Clip dict output:
    -> persists `spoken_dialogue`, `spoken_word_count`, `voice_references`
    -> MISSING: `clip["dialogue_mode"]` is NEVER written!
      │
      ▼
[6. Episode Manifest Validation, Publishing, Batch Queue & Colab]
  validate_episode_manifest (channels.py:4743)
    -> Reads ONLY episode-level `manifest["dialogue_mode"]` (line 4769; raises INVALID_CHANNEL_SETTINGS)
    -> Prematurely upgrades episode `dialogue_mode = "dialogue_allowed"` if ANY clip has voice refs (line 4903)
    -> Validates EVERY clip against that single episode `dialogue_mode` (lines 5138, 5159, 5173)
    -> Does NOT persist per-clip `dialogue_mode` on `clip_out` (lines 5187-5209)
  ChannelGCSStore.publish_episode_manifest (channels.py:8636) -> writes `episode.json` to GCS
  batch_queue.py:enqueue_episode_job (line 850) -> publishes `episode.json`, writes `queue/episodes/<id>.json`
  films_colab.py:stage_episode_colab_notebook (line 1254) -> deep-copies manifest, aligns `r34l1sm` only, publishes
  notebooks/*.ipynb -> reads `clip["prompt"]` verbatim into MiniMax-H3 (0 `dialogue_mode` references)
```

### 2.2 Detailed Root-Cause Breakdown (Verified in Source)
1. **Why Mixed Silent + Talking Episodes Fail (`SPOKEN_WORDS_EXCEEDED`) or Drop Silent Guards:**
   - In `platodoom/channels.py:4769–5180`, `validate_episode_manifest` resolves only one episode-level `dialogue_mode`.
   - On a `knightcore` (`non_verbal_only`) episode with Clip #1 silent (`0` voices) and Clip #2 talking (`dialogue_allowed`, `0` voices), line `5138` evaluates `if dialogue_mode == "non_verbal_only" and not norm_voice_refs:` against Clip #2 and raises `FilmsValidationError("SPOKEN_WORDS_EXCEEDED", status_code=400)`.
   - Conversely, if Clip #2 has a voice ref (line `4903`) or the episode sets `dialogue_mode = "dialogue_allowed"`, line `5138` stops checking Clip #1, silently allowing stray `<d>` tags on silent Clip #1.
   - Legacy manifests lacking per-clip `dialogue_mode` currently load because `validate_episode_manifest` never required `raw_clip["dialogue_mode"]`; preserving backward compatibility requires resolving omitted `raw_clip["dialogue_mode"]` as `"dialogue_allowed"` if `norm_voice_refs` else the parent episode's raw (pre-summary) `dialogue_mode`.
2. **Contradictory Non-Verbal Channel Guide Conditioning:**
   - `platodoom/films.py:18672` passes `ch_manifest.get("aesthetics_markdown") or ch_manifest.get("aesthetic_vibe")` into `compile_single_custom_clip`; `_build_episode_compiler_prompt` (`episode_compiler.py:1381`) and `_build_reroll_compiler_prompt` (`episode_compiler.py:1533`) load aesthetics via `load_channel_aesthetics_markdown` (`channels.py:362`).
   - Persisted channel guides in GCS `channel.json` or `~/.platodoom/config.json` (e.g., legacy/custom `knightcore` guides containing *"Jump straight into active physical motion and visual comedy with zero spoken dialogue required"*, *"non-verbal only"*, *"no spoken dialogue"*, etc.) pass straight into the LLM prompt untouched because `condition_aesthetics_markdown_for_style` (`visual_styles.py:494`) only handles visual stylization, never dialogue mode.
3. **Incomplete Official MiniMax-H3 Dialogue Syntax Contract:**
   - `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`episode_compiler.py:107–140`) and the 3 user-prompt builders (`episode_compiler.py:1416`, `1600`, `3824`) omit MiniMax-H3's official voice-ref-free and multi-speaker syntax: sequential `(S1)`/`(S2)` order only for actual vocalizers, compound `(S1,S2)` simultaneous speech, `<Subject N> (Sx)` + `off-screen` notation, first-appearance vocal identity descriptors outside `<d>`, exact off-screen voiceover phrasing (`says in an off-screen voiceover: <d>[Language] ...</d> while ... lips remain closed`), post-speech lip-closure cues, `<scenetrans>` / `<cutoff>` continuity markers, clip-duration pacing, and combined voice-ref + voice-ref-free multi-speaker scenes (Official §7 `[Shot 1]`–`[Shot 3]`).
4. **Silent Fallback & Missing Technical Validation Edge Cases Discovered:**
   - **Silent coercion of invalid `dialogue_mode`:** `_extract_channel_toggles` (`episode_compiler.py:1024–1026`), `compile_single_custom_clip` (`episode_compiler.py:3669–3671`), and `films.py:18670` (`str(body.get("dialogue_mode") or ...)`) silently coerce invalid types/strings (e.g., `"talk"`, `True`, `False`, `123`) instead of raising HTTP 400 `INVALID_DIALOGUE_MODE`. Also `validate_episode_manifest` (`channels.py:4771`) raises `INVALID_CHANNEL_SETTINGS` rather than `INVALID_DIALOGUE_MODE`.
   - **Verbatim silent-clip `<d>` silent deletion:** `_build_clip_ref2va_prompt` (`episode_compiler.py:2133–2137, 2247–2252`) unconditionally strips `<d>...</d>` when `eff_dialogue_mode == "non_verbal_only"`. In Verbatim mode (`verbatim=True`), this silently deletes handwritten dialogue instead of failing fast with HTTP 400 `SPOKEN_WORDS_EXCEEDED`.
   - **Compound speaker IDs missed in `retention_analysis:`:** `_SPEAKER_ID_RE` (`channels.py:1584`) is `r"\(\s*S(\d+)\s*\)"` and JS `checkRef2vaTechnicalGuards` (`films.py:12035`) uses `/\(S[1-9]\d*\)/i` — neither catches compound `(S1,S2)` / `(S1, S2)`.
   - **Missing `<d>` syntax & section-isolation guards:** `validate_ref2va_prompt` (`channels.py:2854–2861`) and JS `checkRef2vaTechnicalGuards` (`films.py:12072`) do not validate unclosed/mismatched `<d>`/`</d>`, empty `<d></d>`, missing `[Language]` bracket inside `<d>...</d>`, `<d>` leaked into `overall_soundscape:` / `non_diegetic_music:`, or spurious `[...audio reference...]` in `summary:` when `voice_count == 0`.
   - **ASCII-only `count_spoken_words`:** `channels.py:4716` uses `_SPOKEN_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")`, which splits accented words (e.g., Spanish) and counts `0` words for non-Latin scripts (e.g., Japanese/Chinese/Arabic inside `<d>[Japanese] ...</d>`).
   - **UI per-clip state & refresh bugs:** `kcState.customClip` lacks per-clip dialogue state; `loadKnightcoreChannel` (`films.py:12997`) has no `dialogueTouched` guard for `{Custom Clip Builder}`; `effectiveKcDialogueMode(clip)` (`films.py:9231`) lets episode-wide `hasAnyBoundVoice()` override silent sibling clips; `updateKcApproveBar` (`films.py:10226`) cannot display `Mixed (X/N clips ON)`; Draft Clip Cards have no per-clip dialogue toggle; `rerollKcClip` (`films.py:13575`) omits `dialogue_mode`.

---

## 3. Existing Modules & Functions to Reuse

### 3.1 `platodoom/channels.py`
| Symbol & Location | Exact Signature | Current Behavior / Reuse Role |
|---|---|---|
| `VALID_DIALOGUE_MODES` (`L125`) | `Tuple[str, ...] = ("non_verbal_only", "dialogue_allowed")` | Single source of truth for allowed dialogue mode strings. Reuse directly for strict validation. |
| `SUPPORTED_VOICE_LANGUAGES` (`L103–118`) | `Tuple[str, ...]` | Reference list of supported spoken languages (note: validator must accept any valid bracketed `[Language]` tag per Official §1, not only hardcoded English). |
| `load_channel_aesthetics_markdown` (`L362–398`) | `(channel_id="knightcore", *, channel_manifest=None, repo_dir=None) -> str` | Resolves `aesthetics_markdown` -> repo `channels/<cid>/aesthetics.md` -> `aesthetic_vibe` -> default. Reuse as input to dialogue conditioning. |
| `_SPEAKER_ID_RE`, `_DIALOGUE_TAG_RE` (`L1584–1585`) | Compiled `re.Pattern` | Extend `_SPEAKER_ID_RE` to cover compound `(S1,S2)` and pair with strict `<d>` block/tag validators. |
| `normalize_voice_references` (`L1630–1785`) | `(raw_voices, *, visual_references=()) -> List[Dict[str, Any]]` | Validates `0..3` voices, `<= 15.0s` cap, assigns `audio_slot` & `speaker_id`. Reuse untouched. |
| `parse_ref2va_sections` (`L1826–1896`) | `(prompt: str) -> Dict[str, str]` | Parses exact 6 lowercase headers in order. Reuse for section-scoped `<d>` and `(Sx)` checks. |
| `format_ref2va_prompt` (`L2017–2544`) | `(*, detailed_description, overall_soundscape, references, voice_references=(), summary="", render_profile=None, music_mode="external_bed_only", non_diegetic_music="N/A", subject_definitions=None, retention_analysis=None, style_opening="", visual_style=None) -> str` | Thin 6-section assembler; already normalizes `<d>...</d>` terminal punctuation (`L2107–2120`) and strips `(Sx)` in `retention_analysis`. Extend to normalize stray decorative whitespace inside `<d>`, strip compound `(S1,S2)` in `retention_analysis`, and strip accidental `<d>...</d>` leaked into `overall_soundscape`. |
| `validate_ref2va_prompt` (`L2546–2864`) | `(prompt, references, *, voice_references=(), render_profile=None, dialogue_mode="non_verbal_only", visual_style=None, strict_style_sections=False) -> Dict[str, str]` | Technical-only Ref2VA validator. Extend with strict `dialogue_mode` validation, `<d>` syntax integrity (`INVALID_DIALOGUE_SYNTAX`), section isolation (`overall_soundscape`, `non_diegetic_music`), compound `(S1,S2)` ban in `retention_analysis`, and zero-voice `[audio reference]` ban in `summary`. |
| `count_spoken_words` (`L4719–4725`) | `(text: Optional[str]) -> int` | Strips `[...]` / `(...)` cues and counts words. Extend regex to Unicode word characters / CJK tokens so non-English `<d>` dialogue counts accurately. |
| `validate_episode_manifest` (`L4743–5355`) | `(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]` | Canonical episode schema validator used by compiler, reroll, publish, batch queue, Colab, and website compiler. Extend to resolve & persist per-clip `dialogue_mode`, validate each clip against its own effective `dialogue_mode`, and compute episode-level summary `dialogue_mode`. |
| `ChannelGCSStore.publish_episode_manifest` (`L8636–8672`) | `(self, channel_id: str, manifest: Mapping[str, Any]) -> Dict[str, Any]` | Calls `validate_episode_manifest(..., strict_profile=True)` and writes `episode.json` to GCS. Reuse untouched once `validate_episode_manifest` supports per-clip `dialogue_mode`. |

### 3.2 `platodoom/visual_styles.py`
| Symbol & Location | Exact Signature | Current Behavior / Reuse Role |
|---|---|---|
| `condition_aesthetics_markdown_for_style` (`L494–547`) | `(aesthetics_md: str, visual_style: Optional[Mapping[str, Any]]) -> str` | Pure-stdlib source-level input conditioner (zero startup overhead). Follow this exact architectural pattern to add dialogue conditioning (`condition_aesthetics_markdown_for_dialogue` or combined helper) that neutralizes/replaces non-verbal/zero-dialogue clauses when `dialogue_mode == "dialogue_allowed"`, while returning `aesthetics_md` byte-for-byte unchanged when `dialogue_mode == "non_verbal_only"`. |
| `resolve_effective_visual_retention` (`L683–737`) | `(ref, visual_style=None) -> Dict[str, Any]` | FS-030 single-source-of-truth retention resolver. Reuse untouched (composes cleanly with FS-031 per Edge Case #8). |

### 3.3 `platodoom/episode_compiler.py`
| Symbol & Location | Exact Signature | Current Behavior / Reuse Role |
|---|---|---|
| `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L107–140`) | `str` | Shared across all 3 LLM backends (`agy-local`, `qwen3.8-27b`, `gemini`) and all 3 entrypoints. Extend with concise, authoritative MiniMax-H3 dialogue contract from FS-031 §2. |
| `_extract_channel_toggles` (`L1017–1044`) | `(channel_manifest, request=None) -> Tuple[str, str, str]` | Extracts `(dialogue_mode, music_mode, episode_mode)`. Reuse, updating to call strict `validate_dialogue_mode` on explicit caller input instead of silently coercing invalid strings. |
| `_build_voice_reference_instructions` (`L1244–1261`) | `(voice_items: Sequence[Mapping[str, Any]]) -> str` | Builds `<Audio j>` prompt instructions. Extend or pair with a unified dialogue-instruction builder covering voice-ref-bound, voice-ref-free, mixed-speaker, off-screen voiceover, lip-closure, `<scenetrans>`/`<cutoff>`, and frame-duration pacing rules. |
| `_build_episode_compiler_prompt` (`L1358–1512`) | `(*, channel_manifest, clip_count, ..., clip_voices_plan=None, clip_frame_targets=None, ...)` | Episode LLM prompt builder. Reuse and wire dialogue aesthetics conditioning + official MiniMax-H3 dialogue instructions (including per-clip dialogue mode when clips specify one). |
| `_build_reroll_compiler_prompt` (`L1515–1647`) | `(*, channel_manifest, draft, target_clip_index, ..., include_system_prompt=True)` | Single-clip re-roll LLM prompt builder. Reuse and pass resolved per-clip `dialogue_mode` (rather than episode-wide `draft["dialogue_mode"]`) + conditioned aesthetics + official MiniMax-H3 dialogue instructions. |
| `_build_clip_ref2va_prompt` (`L2076–2285`) | `(rc, *, refs, voice_refs=(), ..., dialogue_mode, music_mode, visual_style=None, prune_unused_voices=True) -> Tuple[str, str, str, int, List[Dict]]` | Shared thin wrapper for all 3 entrypoints + Verbatim mode. Extend with `verbatim: bool = False` (or `strip_forbidden_dialogue: bool = True`) so Verbatim `non_verbal_only` fails fast with `SPOKEN_WORDS_EXCEEDED` instead of silently deleting `<d>`, and extract `spoken_dialogue`/`spoken_word_count` deterministically from the validated `detailed_description`. |
| `_validate_and_hydrate_compiled_clips` (`L2288–2551`) | `(raw_payload, *, ..., dialogue_mode="non_verbal_only", ...) -> Dict[str, Any]` | Hydrates compiled episode clips and runs `validate_episode_manifest`. Extend to resolve & persist per-clip `dialogue_mode` and summarize episode `dialogue_mode`. |
| `compile_verbatim_episode` (`L2575–2774`) | `(request, *, channel_manifest=None, env=None) -> Dict[str, Any]` | Verbatim multi-clip path. Reuse and honor per-clip `dialogue_mode` + fail-fast `<d>` guard. |
| `compile_episode_prompts` (`L2872–3117`) | `(request, *, channel_manifest=None, env=None, ...) -> Dict[str, Any]` | Main episode compiler across `agy-local`, `gemini`, `qwen3.8-27b`. Reuse and keep strictly 1 LLM call. |
| `reroll_single_clip` (`L3120–3434`) | `(request, *, channel_manifest=None, env=None, ...) -> Dict[str, Any]` | Re-rolls ONLY `clips[target_idx - 1]`. Extend to resolve target clip `dialogue_mode` (`voice_refs` > `request["dialogue_mode"]` > `existing_clip["dialogue_mode"]` > `draft["dialogue_mode"]`), persist it on `new_clip`, and recompute `updated_draft["dialogue_mode"]` without touching sibling clips. |
| `compile_single_custom_clip` (`L3564–3956`) | `(*, channel_id, visual_references, voice_references=(), ..., dialogue_mode="non_verbal_only", ...) -> Dict[str, Any]` | `{Custom Clip Builder}` single-clip compiler (Verbatim + 3 LLM backends). Extend with strict `dialogue_mode` validation, aesthetics dialogue conditioning, official MiniMax-H3 dialogue prompt block, Verbatim `<d>` fail-fast, and persisting `"dialogue_mode": eff_dialogue` on returned `clip_dict`. |

### 3.4 `platodoom/films.py`
| Symbol & Location | Role & Reuse Plan |
|---|---|
| `#kcCustomClipComposer > .cc-controls-row` (`L6415–6436`) | Reuse `.ctrl-group` & `.toggle-pill` styling to add compact per-clip Dialogue toggle right next to `ccVerbatimCheck`. |
| `kcState.customClip` (`L9120–9128`) | Add `dialogueMode`, `dialogueTouched`, and `dialogueUserBeforeVoice` fields (mirroring `visualStyleTouched` at `L9157`). |
| `effectiveKcDialogueMode(clip = null)` (`L9231–9237`) | Refactor as canonical per-clip & episode-summary dialogue resolver (`clip.voice_references` > `clip.dialogue_mode` > channel/draft default; never leak sibling voice refs onto a silent clip!). |
| `renderCustomClipComposer()` (`L9510–9712`) | Sync per-clip Dialogue toggle & `Auto via Voice` lock state; preserve toggle across ref additions/removals and restore prior state when last voice is removed. |
| `compileAndAddCustomClip()` (`L9872–10025`) | Send effective per-clip `dialogue_mode`, recompute episode-level `kcState.draft.dialogue_mode`, and reset `cc.dialogueMode` to `kcState.dialogueMode` (`cc.dialogueTouched = false`) after clip add. |
| `updateKcApproveBar()` (`L10200–10255`) | Compute `Mixed (X/N clips ON)` vs `Dialogue ON` vs `Dialogue ON (Auto via Voice)` vs `Dialogue OFF` across `kcState.draft.clips`. |
| `checkRef2vaTechnicalGuards(clip)` (`L11983–12098`) & `updateClipGuardChips(guardsEl, clip)` (`L12100–12170`) | Extend with per-clip dialogue evaluation, `<d>` syntax integrity (`unclosed/mismatched`, empty `<d></d>`, missing `[Language]`), `<d>` leak checks in `overall_soundscape`/`non_diegetic_music`, compound `(S1,S2)` check in `retention_analysis`, and `0`-voice `[audio reference]` check in `summary`. |
| `renderKcDraft()` (`L12362–12865`) | Render visible per-clip Dialogue toggle/badge on every Draft Clip Card (locked ON when clip has `voice_references`), mutating `clip.dialogue_mode`, re-syncing `kcState.draft.dialogue_mode`, and refreshing guard chips + Approve bar without touching sibling clips or channel defaults. |
| `loadKnightcoreChannel()` (`L12879–13085`) | Sync `kcState.customClip.dialogueMode` on channel switch (`isChannelChange`) or when `!kcState.customClip.dialogueTouched` so asset/set/voice uploads & tab switches never wipe an operator-toggled pre-compile setting. |
| `rerollKcClip(clipIndex, btnEl)` (`L13575–13602`) | Transmit `dialogue_mode: effectiveKcDialogueMode(targetClip)` in `POST /reroll-clip` payload. |
| `POST /api/channels/<cid>/clips/compile` (`L18636–18683`) | Pass raw `body["dialogue_mode"]` (when key present and not `None`) through strict validation without `str(... or ...)` coercion. |

### 3.5 Verified Reuse-Untouched Downstream Subsystems
- **`platodoom/gemini_compiler.py` (`L640–705`, `compile_website_custom_scene_submission`):** Calls `compile_single_custom_clip(..., dialogue_mode=dialogue_mode)` and `validate_episode_manifest`. Automatically inherits per-clip `dialogue_mode` persistence and strict validation.
- **`platodoom/batch_queue.py` (`L850–930`, `enqueue_episode_job`):** Calls `store.publish_episode_manifest(channel_id, manifest)` and stores only `manifest_object_path` (`channels/<cid>/episodes/<ep_id>/episode.json`) in `queue/episodes/<job_id>.json`. Preserves per-clip `dialogue_mode` with zero changes.
- **`platodoom/films_colab.py` (`L1210–1370`, `_align_manifest_for_target_profile` & `stage_episode_colab_notebook`):** Deep-copies manifest, modifies only `r34l1sm` trigger tokens for `render_profile`, and calls `store.publish_episode_manifest`. Preserves per-clip `dialogue_mode` with zero changes.
- **`notebooks/*.ipynb` (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, etc.):** Grep confirmed **0** occurrences of `dialogue_mode`, `spoken_dialogue`, `spoken_word_count`, `non_verbal_only`, or `dialogue_allowed`. Zero notebook edits needed.

---

## 4. Required Code Edits, Additions & Callers

### 4.1 `platodoom/channels.py`
- **Add canonical helpers (reused by `channels.py`, `episode_compiler.py`, `films.py`):**
  - `validate_dialogue_mode(raw: Any, *, field_label: str = "dialogue_mode", allow_none: bool = False, default: str = "non_verbal_only") -> str`: strictly rejects booleans, ints, non-strings, and unrecognized strings with `FilmsValidationError("INVALID_DIALOGUE_MODE", ..., status_code=400)` listing `VALID_DIALOGUE_MODES`.
  - `resolve_effective_clip_dialogue_mode(clip: Mapping[str, Any], *, episode_dialogue_mode: str = "non_verbal_only") -> str`: deterministic 3-tier precedence (`voice_references` -> `"dialogue_allowed"` > explicit `clip["dialogue_mode"]` > `episode_dialogue_mode`).
  - `extract_dialogue_blocks(text: str) -> List[str]` and `validate_dialogue_tags_syntax(prompt_or_sections, *, clip_index: Optional[int] = None)`: enforces balanced `<d>`/`</d>` tags (zero unclosed, mismatched, or nested tags), non-empty content, required leading `[Language]` bracket (e.g. `[English]`, `[Spanish]`, `[Japanese]`) plus non-empty spoken text after the bracket, failing fast with `FilmsValidationError("INVALID_DIALOGUE_SYNTAX", ..., status_code=400)`.
- **Update `_SPEAKER_ID_RE` (`L1584`):** match both single `(S1)` and compound `(S1,S2)` / `(S1, S2)` speaker IDs.
- **Update `count_spoken_words` (`L4719`):** support Unicode Latin accented words and CJK/non-Latin scripts cleanly after stripping `[Language]` brackets and stage cues.
- **Update `format_ref2va_prompt` (`L2017–2544`):**
  - Strip stray decorative whitespace inside `<d>...</d>` alongside terminal punctuation normalization (preserving exact words & language).
  - Strip compound `(S1,S2)` as well as `(S1)` from `retention_analysis:`.
  - Strip accidental `<d>...</d>` tags leaked into `overall_soundscape:`.
- **Update `validate_ref2va_prompt` (`L2546–2864`):**
  - Validate `dialogue_mode` strictly via `validate_dialogue_mode`.
  - Enforce zero `[...audio reference...]` in `summary:` when `voice_count == 0`.
  - Enforce zero `(Sx)` / `(S1,S2)` in `retention_analysis:`.
  - When effective mode is `"non_verbal_only"` (`voice_count == 0`): reject any `<d>` / `</d>` tag with `SPOKEN_WORDS_EXCEEDED`.
  - When effective mode is `"dialogue_allowed"` (or `voice_count > 0`): run `validate_dialogue_tags_syntax` on `detailed_description:`, reject `<d>` / `</d>` in `overall_soundscape:` or `non_diegetic_music:` with `INVALID_DIALOGUE_SYNTAX` (and reject any stray `<d>` in `subject_definitions:` / `retention_analysis:`).
- **Update `validate_episode_manifest` (`L4743–5355`):**
  - Validate top-level `manifest.get("dialogue_mode")` via `validate_dialogue_mode` (`INVALID_DIALOGUE_MODE`).
  - Remove the premature episode-wide `has_any_voice_refs` override at `L4903` BEFORE the per-clip loop!
  - Inside the per-clip loop (`L4920–5210`): validate optional `raw_clip.get("dialogue_mode")` via `validate_dialogue_mode(allow_none=True)`; compute `clip_dialogue_mode = resolve_effective_clip_dialogue_mode(raw_clip_with_norm_voices, episode_dialogue_mode=raw_episode_dialogue_mode)`.
  - Enforce `SPOKEN_WORDS_EXCEEDED` strictly per clip (`clip_dialogue_mode == "non_verbal_only" and not norm_voice_refs`) and pass `dialogue_mode=clip_dialogue_mode` into `validate_ref2va_prompt` (and validate `<d>` syntax on flat prompts too).
  - Persist `"dialogue_mode": clip_dialogue_mode` on `clip_out`.
  - Compute final `out_ep["dialogue_mode"] = "dialogue_allowed" if any(c["dialogue_mode"] == "dialogue_allowed" for c in normalized_clips) else "non_verbal_only"`.
- **Upstream Callers / Downstream Consumers of `channels.py`:** `episode_compiler.py` (`_build_clip_ref2va_prompt`, `_validate_and_hydrate_compiled_clips`, `reroll_single_clip`, `compile_single_custom_clip`), `gemini_compiler.py` (`compile_website_custom_scene_submission`), `channels.py` (`ChannelGCSStore.publish_episode_manifest`, `ChannelDriveStore.publish_episode_manifest`, `save_channel_preferences`, `build_default_channel_manifest`), `batch_queue.py` (`enqueue_episode_job`), `films_colab.py` (`stage_episode_colab_notebook`), `films.py` (`POST /clips/compile`, `/compile`, `/reroll-clip`, `/episodes/publish`, `/settings`).

### 4.2 `platodoom/visual_styles.py` (or `platodoom/channels.py`)
- **Add `condition_aesthetics_markdown_for_dialogue(aesthetics_md: str, dialogue_mode: str) -> str`:**
  - When `dialogue_mode == "non_verbal_only"`: return `aesthetics_md` byte-for-byte unchanged.
  - When `dialogue_mode == "dialogue_allowed"`: neutralize/strip contradictory non-verbal / zero-dialogue clauses (e.g., *"with zero spoken dialogue required"*, *"zero spoken dialogue"*, *"no spoken dialogue"*, *"non-verbal only"*, *"no dialogue"*) while preserving look, motion/physics, and ambient/foley sound DNA intact, and append an explicit active dialogue override line so the LLM never falls back to silent mime.
- **Callers:** `episode_compiler.py` (`_build_episode_compiler_prompt`, `_build_reroll_compiler_prompt`, `compile_single_custom_clip`).

### 4.3 `platodoom/episode_compiler.py`
- **Update `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` (`L107–140`):** embed concise verbatim-aligned MiniMax-H3 dialogue rules from FS-031 §2 (all 6 headers English, original language only inside `<d>`, `<Subject N> (Sx)` + compound `(S1,S2)`, sequential `(S1)`/`(S2)` order only for actual speakers, first-appearance voice description outside `<d>`, `<Audio j>` binding when attached, `says in an off-screen voiceover:` + closed-lips clause, post-speech mouth closure, `<scenetrans>`/`<cutoff>`, `<d>[Language] ...</d>` clean terminal punctuation, zero `(Sx)` in `retention_analysis`, zero `<d>` in `overall_soundscape` / `non_diegetic_music`).
- **Add unified `_build_dialogue_instructions(dialogue_mode, voice_items, *, num_frames=124)` helper:** replaces the 1-line stubs at `L1416`, `L1600`, and `L3824`, giving full official instructions for voice-ref-free dialogue, voice-ref-bound dialogue, and mixed-speaker scenes (1 speaker with `<Audio 1>` + 1 speaker without voice ref), plus clip-duration pacing guidance (`56f`–`124f`).
- **Update `_extract_channel_toggles` (`L1017`):** call `validate_dialogue_mode` on explicit `request["dialogue_mode"]` (fail fast `INVALID_DIALOGUE_MODE`).
- **Update `_build_clip_ref2va_prompt` (`L2076–2285`):**
  - Accept `verbatim: bool = False`. When `verbatim=True` and `eff_dialogue_mode == "non_verbal_only"` and not `active_voices`, if `<d>` / `</d>` is present in the user's verbatim text, raise `FilmsValidationError("SPOKEN_WORDS_EXCEEDED", ...)` instructing the operator to enable per-clip Dialogue ON (never silently delete user-authored `<d>`).
  - Extract `spoken_dialogue` and `spoken_word_count` deterministically from the assembled/validated `detailed_description` `<d>...</d>` blocks (after punctuation normalization).
- **Update `compile_single_custom_clip` (`L3564–3956`):**
  - Strictly validate `dialogue_mode` via `validate_dialogue_mode` (`INVALID_DIALOGUE_MODE`).
  - Resolve `eff_dialogue = "dialogue_allowed" if bound_voices else validated_dialogue_mode`.
  - Pass `verbatim=True` to `_build_clip_ref2va_prompt` on Verbatim path; persist `"dialogue_mode": eff_dialogue` on returned `clip_dict` in BOTH Verbatim and LLM paths.
  - Condition `eff_aesthetics` via `condition_aesthetics_markdown_for_dialogue(eff_aesthetics, eff_dialogue)` and inject `_build_dialogue_instructions(eff_dialogue, bound_voices, num_frames=c_frames)` across all 3 backends (`agy-local`, `gemini`, `qwen3.8-27b`).
- **Update `_build_episode_compiler_prompt`, `_validate_and_hydrate_compiled_clips`, `compile_verbatim_episode`, `compile_episode_prompts`:**
  - Condition aesthetics per `dialogue_mode`, inject `_build_dialogue_instructions`, persist `"dialogue_mode"` on every hydrated clip, and summarize episode-level `dialogue_mode` across all clips.
- **Update `_build_reroll_compiler_prompt` & `reroll_single_clip` (`L1515, L3120`):**
  - Strictly validate optional `request["dialogue_mode"]` (`INVALID_DIALOGUE_MODE`).
  - Resolve target clip `eff_clip_dialogue_mode`: `"dialogue_allowed"` if `existing_clip_voices` else (`request["dialogue_mode"]` if explicitly provided else `existing_clip.get("dialogue_mode")` else `validated_draft["dialogue_mode"]`).
  - Pass `eff_clip_dialogue_mode` into `_build_reroll_compiler_prompt` (which conditions aesthetics + injects `_build_dialogue_instructions`) and `_build_clip_ref2va_prompt` (passing `verbatim=not level2_enabled`).
  - Persist `"dialogue_mode": eff_clip_dialogue_mode` on `new_clip`, preserve all sibling clips byte-for-byte, and re-summarize `updated_draft["dialogue_mode"]` across all clips before `validate_episode_manifest`.

### 4.4 `platodoom/films.py`
- **Python HTTP Route (`L18636–18683`, `POST /api/channels/<cid>/clips/compile`):**
  - Replace `dialogue_mode=str(body.get("dialogue_mode") or prefs_curr.get("dialogue_mode") or "non_verbal_only")` with raw key-presence pass-through: `body["dialogue_mode"] if ("dialogue_mode" in body and body["dialogue_mode"] is not None) else prefs_curr.get("dialogue_mode", "non_verbal_only")` so invalid types (`True`, `False`, `123`, `""`, `"talk"`) trigger HTTP 400 `INVALID_DIALOGUE_MODE`.
  - Also verify `POST /api/channels/<cid>/settings` (`save_channel_preferences` in `channels.py:3877`) validates `dialogue_mode` cleanly (consider keeping `INVALID_DIALOGUE_MODE` consistent across all API endpoints).
- **Studio UI HTML (`L6415–6436`):**
  - Add per-clip Dialogue toggle inside `#kcCustomClipComposer > .cc-controls-row > .ctrl-group` (e.g., `#ccDialogueLabel` + `<input id="ccDialogueCheck" type="checkbox">` + `<span id="ccDialogueLabelText">Dialogue OFF</span>`).
- **Studio UI JS (`L9120–14420`):**
  - Extend `kcState.customClip` (`L9120`) with `dialogueMode: "non_verbal_only"`, `dialogueTouched: false`.
  - Refactor `effectiveKcDialogueMode(clip = null)` (`L9231`) and add `getCustomClipEffectiveDialogueMode()` + `syncKcDraftDialogueMode()`:
    - For a clip: `clip.voice_references?.length > 0` -> `"dialogue_allowed"`, else `clip.dialogue_mode` if valid, else `kcState.draft?.dialogue_mode || kcState.dialogueMode || "non_verbal_only"` (NEVER let another clip's voice force a silent clip ON).
    - For episode summary (`clip == null`): summarize `kcState.draft.clips` counts (`onCount`, `totalCount`, `mixed`, `allOn`, `allOff`).
  - Update `renderCustomClipComposer()` (`L9510`): disable/lock `#ccDialogueCheck` checked with `"Dialogue ON (Auto via Voice)"` when `cc.voiceRefs.length > 0`; unlock and restore `cc.dialogueMode === "dialogue_allowed"` when `cc.voiceRefs.length === 0`.
  - Wire `#ccDialogueCheck` change listener (`L13765`): sets `kcState.customClip.dialogueMode` and `kcState.customClip.dialogueTouched = true` — NEVER mutates `kcState.dialogueMode` or calls `/settings`.
  - Update `compileAndAddCustomClip()` (`L9915, L9940, L9990, L9996`): send `getCustomClipEffectiveDialogueMode()`, sync `kcState.draft.dialogue_mode` via `syncKcDraftDialogueMode()`, and reset `cc.dialogueMode = kcState.dialogueMode; cc.dialogueTouched = false;` cleanly after adding the clip.
  - Update `loadKnightcoreChannel()` (`L12997–13085`): initialize `cc.dialogueMode = kcState.dialogueMode` on channel switch (`isChannelChange`) or if `!cc.dialogueTouched`, preserving an operator-toggled pre-compile checkbox across asset/set/voice uploads and tab switches.
  - Update `renderKcDraft()` (`L12490–12680`): add visible per-clip Dialogue toggle/badge on each Draft Clip Card (locked ON if `clip.voice_references.length > 0`, otherwise toggleable between `"dialogue_allowed"` and `"non_verbal_only"`), updating `clip.dialogue_mode`, calling `syncKcDraftDialogueMode()`, `updateClipGuardChips(guards, clip)`, and `updateKcApproveBar()`.
  - Update `checkRef2vaTechnicalGuards(clip)` (`L11983`) & `updateClipGuardChips(guardsEl, clip)` (`L12100`): enforce `<d>` balance/non-empty/`[Language]` syntax, zero `<d>` in `overall_soundscape:`/`non_diegetic_music:`, compound `(S1,S2)` ban in `retention_analysis:`, zero `[audio reference]` in `summary:` when `M === 0`, and per-clip `Dialogue ON (Voice)` / `Dialogue ON` / `Dialogue OFF` badges.
  - Update `updateKcApproveBar()` (`L10226`): display `Dialogue: Mixed (X/N clips ON)` when mixed, `Dialogue ON (Auto via Voice)` / `Dialogue ON` when all ON, `Dialogue OFF` when all OFF.
  - Update `rerollKcClip(clipIndex, btnEl)` (`L13575`): pass `dialogue_mode: effectiveKcDialogueMode(targetClip)` in the JSON payload.
  - Update `removeKcDraftClip`, voice detach (`L12664`), and voice attach (`L12839`) to call `syncKcDraftDialogueMode()`.

### 4.5 Verification & Test Suite Targets
- Existing suites to preserve 100% passing:
  - `tests/test_fs028_visual_styles_and_zero_lora.py`
  - `tests/test_fs030_visual_retention_controls.py`
  - `tests/test_batch_architecture_and_ui.py` (includes rendered Studio JS `node --check` V8 syntax verification & bundle parity)
  - `tests/test_batch_storage_and_compiler.py`
- New FS-031 verification test suite (e.g., `tests/test_fs031_per_clip_dialogue_controls.py`) should follow the live `FilmsLocalServer` + `_FakeGCSClient` + `node --check` + headless browser E2E patterns already established in `tests/test_fs028_visual_styles_and_zero_lora.py` and `tests/test_fs030_visual_retention_controls.py`.

