# Arabic Hotel Review Sentiment

Fine-tuning **AraBERT** with PyTorch to classify Arabic hotel reviews as positive or negative.
Final project for *Applied Intelligent Systems using PyTorch*.

**Result:** 95.43% accuracy and 0.9543 macro F1 on 10,297 held-out test reviews.

## Table of Contents

1. [Problem Definition](#problem-definition)
2. [Dataset](#dataset)
3. [Preprocessing and Splits](#preprocessing-and-splits)
4. [PyTorch Data Pipeline](#pytorch-data-pipeline)
5. [Model](#model)
6. [Training](#training)
7. [Evaluation and Comparison](#evaluation-and-comparison)
8. [Test Results](#test-results)
9. [Error Analysis and Limitations](#error-analysis-and-limitations)
10. [Saving and Inference](#saving-and-inference)
11. [How to Run](#how-to-run)
12. [Deliverables](#deliverables)
13. [Team](#team)
14. [Planned Deployment](#planned-deployment)

---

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

---

## Dataset

| Item | Details |
|---|---|
| **Name** | AraReview (derived from HARD, the Hotel Arabic-Reviews Dataset) |
| **Source** | https://huggingface.co/datasets/dralsarrani/AraReview |
| **License** | Listed as MIT in the project sheet (verify on the dataset card) |
| **Columns** | `text` (the review), `label` (`positive` / `negative`), `rating` (star rating) |
| **Original splits** | Train 84,372, validation 10,547, test 10,547 |

**How to get it:** no manual download is needed. `load_dataset("dralsarrani/AraReview")` downloads it automatically. The data is public, so it is not attached to this repository.

**Labels.** The label comes directly from the star rating: ratings 1 and 2 are `negative`, ratings 4 and 5 are `positive`. There are no rating 3 reviews. The classes are balanced (50.1% positive, 49.9% negative in train).

**Important:** the `rating` column is used only for analysis. It is dropped before training, so the model never sees it (otherwise it would copy the answer instead of reading the text).

**Review length.** Reviews are short: the median is 16 words, and 75% have 29 words or fewer.

---

## Preprocessing and Splits

### Data quality checks

| Check | Finding |
|---|---|
| Missing values | None |
| Duplicate rows | 1,355 |
| Texts that appear more than once in train | 1,895 |
| Texts with conflicting labels | 10 |
| Validation reviews also found in train | 243 |
| Test reviews also found in train | 240 |

### Cleaning (to avoid data leakage)

1. **Train:** removed texts with conflicting labels, then removed duplicate texts.
2. **Validation:** removed duplicates, then removed any review that also appears in the original train set.
3. **Test:** removed duplicates, then removed any review that appears in train or validation.

| Split | Before | After cleaning |
|---|---|---|
| Train | 84,372 | 82,952 |
| Validation | 10,547 | 10,300 |
| Test | 10,547 | 10,297 |

### Sampling

Training on all 82,952 reviews would make experiments slow on the available GPU (about 3.7 GB of memory), so the sample is:

| Split | Rows used | Positive / negative balance |
|---|---|---|
| Train | 8,000 (stratified sample) | 49.9% / 50.1% |
| Validation | 2,000 (stratified sample) | 49.2% / 50.8% |
| Test | 10,297 (full cleaned test set) | 49.4% / 50.6% |

The random seed is **42** for reproducibility. Labels are mapped as `negative = 0` and `positive = 1`.

---

## PyTorch Data Pipeline

```
Arabic review -> AraBERT cleaning -> tokens -> token IDs -> tensors -> model
```

1. **Cleaning:** `arabert.preprocess.ArabertPreprocessor` (for `aubmindlab/bert-base-arabertv02`) normalizes the text and spaces out punctuation, the format AraBERT expects.
2. **Tokenizing:** the AraBERT tokenizer converts text into token IDs and adds the special `[CLS]` and `[SEP]` tokens.
3. **Maximum length:** `MAX_LEN = 128`. Token lengths in the training sample were: median 27, 90% at most 72, 95% at most 96, 99% at most 169, and a maximum of 532. So 128 tokens covers almost every review fully.
4. **Padding and truncation:** shorter reviews are padded to 128 tokens, and longer ones are cut. An attention mask marks which tokens are real (1) and which are padding (0).
5. **Dataset and DataLoader:** a custom `ReviewDataset` (PyTorch `Dataset`) returns `input_ids`, `attention_mask`, and `labels`. A `DataLoader` serves batches, and only the training loader is shuffled.

**Tensor shapes for one batch** (with batch size `B`):

| Tensor | Shape | Type |
|---|---|---|
| `input_ids` | `[B, 128]` | int64 |
| `attention_mask` | `[B, 128]` | int64 |
| `labels` | `[B]` | int64 |

Training uses `B = 16` (limited by GPU memory); validation uses larger batches since no gradients are stored.

---

## Model

| Item | Details |
|---|---|
| **Pretrained model** | `aubmindlab/bert-base-arabertv02` (BERT pretrained on large Arabic text) |
| **Head** | A new 2-output classification layer on top of the encoder's summary vector |
| **Parameters** | 135,194,882 |
| **Input** | `input_ids` and `attention_mask`, each `[batch, 128]` |
| **Output** | 2 logits per review (negative, positive), turned into probabilities with softmax |

**Why AraBERT:** it already understands Arabic vocabulary and context, so we adapt it instead of training from scratch, which would need far more data and compute.

**Sanity check before training:** the loss of the untrained head was 0.6876, close to ln(2) = 0.693, which is the loss of random guessing between two classes. This confirms the new head starts with no knowledge of the task.

---

## Training

The model is fine-tuned, not trained from scratch.

| Setting | Value |
|---|---|
| Loss function | `CrossEntropyLoss` |
| Optimizer | `AdamW` (weight decay 0.01) |
| Learning-rate schedule | Linear decay with 10% warmup |
| Epochs | 3 |
| Batch size | 16 |
| Gradient clipping | 1.0 |
| Precision | fp16 mixed precision (`torch.autocast` and `GradScaler`) |
| Frozen layers | Embedding layer (about 49M of the 135M parameters) |
| Seed | 42 |
| Model selection | The epoch with the best validation F1 is kept |

**One training step:**
1. **Forward pass:** the batch flows through the model and produces logits.
2. **Loss:** `CrossEntropyLoss` measures how wrong the logits are.
3. **Backpropagation:** `loss.backward()` computes the gradient of the loss for every trainable weight.
4. **Update:** the optimizer adjusts the weights using those gradients, and the scheduler updates the learning rate.

**Memory note:** the GPU has about 3.7 GB, and the first attempt ran out of memory. The fix was fp16 mixed precision, a frozen embedding layer, and a batch size of 16.

---

## Evaluation and Comparison

Two configurations were compared, changing **only the learning rate**:

| | Config A | Config B |
|---|---|---|
| Learning rate | 2e-5 | 5e-5 |
| Everything else | identical | identical |

### Validation results per epoch

| Config | Epoch | Train loss | Val loss | Val accuracy | Val F1 |
|---|---|---|---|---|---|
| A (lr 2e-5) | 1 | 0.2606 | 0.1756 | 0.9590 | 0.9590 |
| A (lr 2e-5) | 2 | 0.1348 | 0.1687 | 0.9620 | 0.9620 |
| A (lr 2e-5) | 3 | 0.0962 | 0.1688 | 0.9620 | 0.9620 |
| B (lr 5e-5) | 1 | 0.2412 | 0.1579 | 0.9540 | 0.9540 |
| B (lr 5e-5) | 2 | 0.1415 | 0.1558 | 0.9565 | 0.9565 |
| B (lr 5e-5) | 3 | 0.0963 | 0.1668 | 0.9620 | 0.9620 |

### Interpretation

- Both configurations reach the **same best validation F1 (0.962)**, which is about 76 errors on 2,000 reviews. Accuracy cannot separate them, and a difference of a few reviews is within noise.
- **Config B** learns faster and reaches a lower validation loss in epoch 2, but its validation loss rises in epoch 3 while training loss keeps falling, an early sign of mild overfitting.
- **Config A** is slower but steadier, and its validation loss stays flat.
- **Tie-break (decided before looking at the test set):** choose the configuration whose saved model has the lower validation loss. Config B's kept model (epoch 3) has 0.1668 versus 0.1687 for Config A's (epoch 2), so **Config B was selected**. The difference is small.

Loss curves and validation metric plots for both configurations are in the notebook.

---

## Test Results

The selected model was evaluated **once** on the held-out test set (10,297 reviews, never used for training or for choosing between configurations).

| Metric | Value |
|---|---|
| Accuracy | **0.9543** |
| Macro F1 | **0.9543** |
| Mistakes | 471 of 10,297 |

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| negative | 0.9678 | 0.9409 | 0.9541 | 5,208 |
| positive | 0.9412 | 0.9680 | 0.9544 | 5,089 |

**Confusion matrix:**

| | Predicted negative | Predicted positive |
|---|---|---|
| **True negative** | 4,900 | 308 |
| **True positive** | 163 | 4,926 |

The test score is about 0.8 points below validation, which is expected because the configuration was chosen on validation. The model leans slightly toward predicting positive (308 false positives versus 163 false negatives).

---

## Error Analysis and Limitations

### Error rate by original star rating

| Rating | Errors | Reviews | Error rate |
|---|---|---|---|
| 1 (very negative) | 70 | 1,448 | 4.8% |
| 2 (negative) | 238 | 3,760 | 6.3% |
| 4 (positive) | 137 | 2,606 | 5.3% |
| 5 (very positive) | 26 | 2,483 | 1.0% |

The model is very reliable on strongly positive reviews and weaker on the other ratings, especially negative-labeled ones.

### Label noise

Labels come from star ratings, not from human judgement of the text. In a manual reading of the 10 most confident false-positive errors (labeled negative, predicted positive), 7 were clearly positive texts (praise, with "nothing" to complain about) and 3 were mixed reviews. Many of the most confident errors in the other direction also look consistent with the model's prediction rather than the label. So part of the measured error is likely **label noise**, and the true accuracy on the text is probably higher than 95.4%. This is a small manual sample and not a precise estimate.

### Other limitations

1. **No neutral class.** Rating 3 is absent, so every neutral review is forced into positive or negative.
2. **Mixed reviews are ambiguous.** For example, "excellent location but small room and annoying noise" was predicted positive with 95.2% confidence.
3. **Overconfidence.** Wrong predictions often have a probability above 0.99, so probabilities should not be read as calibrated certainty.
4. **Implicit complaints are harder.** A complaint with no strong sentiment word got a confidence of only 0.66.
5. **Truncation.** Reviews are cut at 128 tokens, losing the ending of the longest 1 to 5% of reviews.
6. **Domain and dialect.** The model was trained on hotel reviews only, so other topics or dialects may do worse.
7. **Small experiment.** Only 8,000 training reviews and a single random seed were used, so differences of a few reviews between configurations are not meaningful.

---

## Saving and Inference

The final model is saved with `save_pretrained` in a folder (about 518 MB) containing:

- the model weights (`model.safetensors`) and configuration, which includes the label mapping (`0 = negative`, `1 = positive`)
- the tokenizer files
- `inference_config.json`: base model name, max length (128), label mapping, and a note that input text must be cleaned with `ArabertPreprocessor` before tokenizing

**Verification:** the model was reloaded from disk with no training code. It scored **0.9543** on the test set again, and its predictions were **identical (1.0)** to the original model's.

### Example predictions on new reviews

| Review (English meaning) | Prediction | Confidence |
|---|---|---|
| Very clean hotel, respectful and helpful staff, highly recommended | positive | 0.994 |
| Terrible experience, dirty room, slow service, will not return | negative | 0.999 |
| Excellent location but small room and annoying noise (mixed) | positive | 0.952 |
| Nice place, polite staff, great breakfast (Gulf dialect) | positive | 0.990 |
| Booking was two hours late and nobody apologized | negative | 0.660 |

### Using the saved model

```python
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from arabert.preprocess import ArabertPreprocessor
import torch, json

SAVE_DIR = "saved_models/arabic_sentiment_final"
cfg = json.load(open(f"{SAVE_DIR}/inference_config.json", encoding="utf-8"))

tokenizer = AutoTokenizer.from_pretrained(SAVE_DIR)
model = AutoModelForSequenceClassification.from_pretrained(SAVE_DIR).eval()
prep = ArabertPreprocessor(model_name=cfg["base_model"])

def predict(review):
    text = prep.preprocess(review)
    enc = tokenizer(text, truncation=True, max_length=cfg["max_len"], return_tensors="pt")
    with torch.no_grad():
        probs = torch.softmax(model(**enc).logits, dim=1)[0]
    idx = int(probs.argmax())
    return model.config.id2label[idx], float(probs[idx])

print(predict("الفندق نظيف جدا والموظفين محترمين ومتعاونين، انصح به بشدة"))
```

---

## How to Run

1. **Install PyTorch** from https://pytorch.org/get-started/locally/ (choose the CUDA version for your GPU). Kaggle and Colab already include it.
2. **Install the other libraries:**
   ```bash
   pip install transformers datasets accelerate scikit-learn matplotlib seaborn pandas arabert jupyter
   ```
3. **Open the notebook** and use **Kernel -> Restart & Run All**. The dataset downloads automatically, and the two training runs take about 5 to 6 minutes each on the GPU used for this project (about 105 seconds per epoch).
4. **Skip training:** download the saved model (link below), unzip it so the folder is `saved_models/arabic_sentiment_final`, and run only the inference cell.

A GPU with at least about 4 GB of memory is needed for the settings used here. Kaggle and Colab GPUs (about 15 GB) also work.

---

## Run with Docker

1. Download the model folder from the Drive link above and unzip it so you have `arabic_sentiment_final/` (containing `model.safetensors`, `config.json`, and the tokenizer files).
2. Run (replace the path with where you put the folder):

```bash
docker run --rm -p 8000:8000 \
  -v "/path/to/arabic_sentiment_final:/models/arabic_sentiment_final:ro" \
  YOUR_DOCKERHUB_USERNAME/arabic-sentiment:latest
```

3. Open http://127.0.0.1:8000/ for the web page, or http://127.0.0.1:8000/docs for the API.

---

## Deliverables

| Deliverable | Location |
|---|---|
| Project notebook (`.ipynb`) | `notebooks/arabic_sentiment.ipynb` |
| Saved model (zip, about 518 MB) | `https://drive.google.com/drive/folders/1zYkgDSnfqkF6V5xMNxUHJKXm41kfGUSo?usp=drive_link` |
| Dataset | https://huggingface.co/datasets/dralsarrani/AraReview |
| Presentation | `Arabic_Hotel_Review_Sentiment.pptx` |


---

## Planned Deployment

Future work: expose the model through a REST API using **FastAPI**, package it with **Docker**, and deploy it on **AWS EKS**. This is not part of the current submission.