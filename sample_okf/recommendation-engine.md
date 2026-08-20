---
type: Concept
title: Recommendation Engine
description: The system that ranks and serves personalized product suggestions to users.
resource: https://drive.google.com/file/d/1a2b3c-recommendation-engine/view
tags: [recommendations, ranking, ml]
created: 2026-01-10
updated: 2026-07-15
---

# Recommendation Engine

The Recommendation Engine is the core service responsible for generating
personalized product suggestions for each user session. It combines signals
from multiple subsystems to produce a ranked list of candidate items.

## Architecture

The engine pulls candidate items from a retrieval stage, scores them using a
learned ranking model, and re-ranks the final list based on business rules
(inventory, diversity, freshness).

Two ranking strategies feed into the engine:

- [Collaborative Filtering](collaborative-filtering.md) for users with
  sufficient interaction history.
- The [Embedding Model](embedding-model.md) for semantic similarity-based
  retrieval, especially useful in the [Cold Start Problem](cold-start-problem.md).

## Evaluation

All changes to the engine are evaluated using the
[A/B Testing Framework](ab-testing-framework.md) before being rolled out to
100% of traffic.
