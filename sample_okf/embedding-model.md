---
type: Concept
title: Embedding Model
description: A learned vector representation of users and items used for semantic similarity retrieval.
resource: https://drive.google.com/file/d/3c4d5e-embedding-model/view
tags: [ml, embeddings, retrieval]
created: 2026-01-14
updated: 2026-07-02
---

# Embedding Model

The embedding model maps users and items into a shared vector space, so that
similarity between vectors approximates similarity in preference or content.

## Usage

The [Recommendation Engine](recommendation-engine.md) uses these embeddings
as a fallback retrieval signal, particularly for the
[Cold Start Problem](cold-start-problem.md) where collaborative signals
(see [Collaborative Filtering](collaborative-filtering.md)) are unavailable.

## Training

The model is retrained weekly on the last 90 days of interaction logs, using
a two-tower architecture with separate user and item encoders.
