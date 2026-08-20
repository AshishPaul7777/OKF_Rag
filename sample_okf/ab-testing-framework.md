---
type: Concept
title: A/B Testing Framework
description: The internal experimentation platform used to validate changes before full rollout.
resource: https://drive.google.com/file/d/5e6f7g-ab-testing-framework/view
tags: [experimentation, evaluation]
created: 2026-01-18
updated: 2026-04-11
---

# A/B Testing Framework

The A/B Testing Framework randomly assigns users to control and treatment
cohorts, collects engagement and conversion metrics, and computes statistical
significance before a change is approved for full rollout.

## Usage in Recommendations

Every material change to the [Recommendation Engine](recommendation-engine.md) —
including new ranking signals from [Collaborative Filtering](collaborative-filtering.md)
or the [Embedding Model](embedding-model.md) — must pass through an A/B test
with a minimum two-week observation window.

See [log.md](log.md) for a history of experiments run against this framework.
