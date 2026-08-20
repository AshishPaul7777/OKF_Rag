---
type: Concept
title: Collaborative Filtering
description: A ranking technique that uses similarities between users' historical interactions to predict preferences.
resource: https://drive.google.com/file/d/2b3c4d-collaborative-filtering/view
tags: [recommendations, ranking, ml]
created: 2026-01-12
updated: 2026-06-20
---

# Collaborative Filtering

Collaborative filtering predicts a user's preferences by finding other users
with similar historical behavior (user-based) or items that are frequently
interacted with together (item-based).

## When It Works Well

This technique performs best for users who already have a meaningful amount
of interaction history. It is one of the two primary signals consumed by the
[Recommendation Engine](recommendation-engine.md).

## Limitations

Collaborative filtering struggles for brand-new users or items with no
interaction history yet — see the [Cold Start Problem](cold-start-problem.md)
for how we mitigate this.
