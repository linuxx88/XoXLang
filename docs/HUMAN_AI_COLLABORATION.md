# Human–AI Collaboration and Attribution

## Project identity

XoXLang is a human–AI collaborative research project under mechanical verification. It was founded and is directed by **linuxx88**, working in sustained collaboration with **ChatGPT (OpenAI)** and **Gemini through Antigravity (Google)**, with formal models checked using **TLA+/TLC**.

This document records contributions transparently. It is non-normative and grants no semantic, operational, or decision authority.

## Contribution model

### linuxx88 — Founder and human research director

- Originated and developed the central research direction.
- Selects the questions, hypotheses, priorities, and acceptable risk boundaries.
- Authorizes, interrupts, redirects, or rejects experimental campaigns.
- Evaluates the significance of results and retains final decision authority.
- Assumes human responsibility for publication and project-level claims.

### ChatGPT (OpenAI) — Research architecture and adversarial review

- Structures research questions into bounded, testable campaigns.
- Designs prompts, task envelopes, invariants, and review criteria.
- Performs adversarial analysis and searches for counterexamples, vacuity, and hidden assumptions.
- Audits local artifacts and integrates experimental results into the continuing research plan.
- Helps preserve methodological continuity across conceptual, semantic, and formal-verification work.

### Gemini through Antigravity (Google) — Formalization and technical execution

- Supports translation of research questions into TLA+ models and TLC configurations.
- Executes authorized local experiments and model-checking campaigns.
- Produces traces, state-space statistics, counterexamples, and structured technical reports.
- Helps diagnose implementation and verification behavior within each bounded campaign.

### TLA+/TLC — Mechanical verification

- Exhaustively explores bounded state spaces defined by the formal models.
- Produces concrete counterexample and reachability traces.
- Provides mechanical evidence independent of the confidence or agreement of human and AI participants.

## Working principle

The project does not treat agreement among participants as proof. Candidate ideas move through an iterative process of human direction, AI-assisted formalization, adversarial criticism, bounded implementation, and mechanical checking. Successful TLC runs establish properties only for the model and bounds actually explored; they do not by themselves prove the complete theory.

The substantial technical contributions of ChatGPT and Gemini/Antigravity are credited explicitly. Their contribution does not replace the originating role, judgment, accountability, or final authority of the human research director.
