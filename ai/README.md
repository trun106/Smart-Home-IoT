# Local sensor AI

## Gateway environmental anomaly detector (T09)

Record representative normal conditions in hardware mode. The gateway saves sensor packets to `gateway/data/events.sqlite3` by default. Note the UTC interval during observation and use it as the training label. Include normal occupied and unoccupied periods, and leave separate sessions for testing changes in the environment.

```sh
python ai/training/fit_environment.py gateway/data/events.sqlite3 gateway/data/anomaly_model.json --normal-start 2026-12-14T08:00:00+00:00 --normal-end 2026-12-14T09:00:00+00:00
```

Use your observed interval in that command. The fit uses a per-room diagonal Gaussian distance over temperature and humidity. The first 80% of normal readings fit the model and cutoff. The trailing 20% estimates normal false positives. Add independently labeled abnormal recordings before reporting recall or F1. A 35 °C thermal threshold and an 80% RH threshold are independent from the model. Anomaly scores and alert transitions go to SQLite, the dashboard and, when configured, CoreIOT. Restart the gateway after fitting.

## Embedded thermal experiment (T04/T05)

Capture trials with controlled, low-voltage sensor tests. Annotate normal conditions as 0 and a documented warm-air stimulus as 1. Record independent trial sessions in every split. Keep the stimulus away from the electronics and follow the sensor's rating. Start from `datasets/windows.example.csv`, replace the sample dates and label each observation window.

```sh
python ai/training/tinyml.py gateway/data/events.sqlite3 ai/datasets/windows.local.csv firmware/common/tiny_model.local.h
pio run -d firmware
```

The training script accepts only hardware telemetry. It fits a binary nearest-centroid classifier using train-only scaling, uses validation to compare aggregate behavior, and evaluates the locked model on independent test sessions. It emits the test confusion matrix, accuracy, F1, a majority baseline and the generated header size. The header contains a linear decision function with three coefficients. ESP32-S3 inference uses the same two features and publishes class and microsecond runtime. Record PlatformIO flash/RAM and live serial inference after flashing. The model artifact and experimental windows are local inputs, and physical results are pending.
