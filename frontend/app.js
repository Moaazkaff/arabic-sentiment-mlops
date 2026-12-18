const form = document.getElementById("form");
const input = document.getElementById("review");
const button = document.getElementById("submit");
const counter = document.getElementById("counter");
const errorBox = document.getElementById("error");
const result = document.getElementById("result");
const label = document.getElementById("label");
const confidence = document.getElementById("confidence");
const barFill = document.getElementById("bar-fill");
const probs = document.getElementById("probs");
const hint = document.getElementById("hint");

input.addEventListener("input", () => {
  counter.textContent = `${input.value.length} / 2000`;
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    input.value = chip.dataset.text;
    input.dispatchEvent(new Event("input"));
    form.requestSubmit();
  });
});

async function predict(text) {
  const res = await fetch("/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Please enter a review between 1 and 2,000 characters."
    );
  }
  return res.json();
}

function show(data) {
  const pct = (data.confidence * 100).toFixed(1);
  label.textContent = data.label;
  label.className = `badge ${data.label}`;
  confidence.textContent = `${pct}% confident`;
  barFill.style.width = `${pct}%`;
  probs.textContent =
    `Positive: ${(data.probabilities.positive * 100).toFixed(1)}%  |  ` +
    `Negative: ${(data.probabilities.negative * 100).toFixed(1)}%`;
  hint.hidden = data.confidence >= 0.75;
  result.hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.hidden = true;
  button.disabled = true;
  button.textContent = "Analyzing...";
  try {
    show(await predict(input.value.trim()));
  } catch (err) {
    result.hidden = true;
    errorBox.textContent = err.message || "Something went wrong. Is the server running?";
    errorBox.hidden = false;
  } finally {
    button.disabled = false;
    button.textContent = "Analyze";
  }
});