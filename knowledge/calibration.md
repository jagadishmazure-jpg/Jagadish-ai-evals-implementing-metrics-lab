# Calibrating a judge

By Aventure Cloud

An uncalibrated judge adds problems and bias instead of measuring quality. Calibration loop:

```mermaid
flowchart LR
    A[Humans label with rubric] --> B[Run judge]
    B --> C[Compare agreement]
    C --> D[Iterate judge prompt and rubric]
    D --> B
```

Treat the judge as a mini AI product: it needs its own evaluation. Watch false positives most closely — cases the judge accepts that humans reject.
