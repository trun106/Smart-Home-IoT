# Threshold notification

In the CoreIOT tenant's **Notification center**, configure an email delivery method (tenant SMTP if required), a recipient approved for the demonstration, and a template containing the alarm type, device name and timestamp. Add an **Alarm** notification rule for **Created**, filtered to **High temperature** and **High humidity** and the smart-home profile or devices. Disable escalation and repeat scheduling for the first demonstration.

Test delivery with the built-in test feature or a controlled threshold crossing. Capture the CoreIOT alarm, rule status and arrival timestamp with email addresses redacted. Repeat a reading above the threshold to verify a single active notification and clear the alarm before the next trial.
