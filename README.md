# Arabic Hotel Review Sentiment

## Problem Definition

### Objective

Classify Arabic hotel reviews as **Positive** or **Negative** using only the review text. Numeric ratings are not used.

### Input

A single Arabic hotel review as a plain text string.

### Output

- **Predicted sentiment:** `Negative` (`0`) or `Positive` (`1`)
- **Confidence score:** a value from `0%` to `100%`

### Intended Use

This educational Arabic sentiment analysis system aims to help hotels quickly identify unhappy guests and monitor review trends. The planned deployment will expose the model through a REST API using FastAPI, Docker, and AWS EKS.
