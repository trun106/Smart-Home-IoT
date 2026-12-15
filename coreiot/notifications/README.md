# Threshold notification

1. Open **Notification center > Recipients > +** and create a Platform users group for an approved demo recipient.
2. In **Templates > +**, create **Smart Home Threshold**. Enable **Web** and use email if SMTP and an approved recipient are available. Select alarm type, device name and timestamp from the template variable picker.
3. In **Rules > +**, choose **Alarm** and limit the trigger to **Created**, alarm types **High temperature** and **High humidity**, and the two room devices or their profile as provided by the tenant. Assign the template and recipient group. Leave repeat and escalation disabled.
4. Cross a threshold once. Verify the notification under **Sent** and in the recipient's **Inbox** or email. Repeat above the threshold and verify one active alarm and one notification. Recover below the clear threshold, then cross again and verify a new alarm and a new notification. Save alarm and delivery timestamps with recipient fields redacted under RULE03.

Record the channel exercised. [ThingsBoard Notification Center](https://thingsboard.io/docs/user-guide/notifications/)
