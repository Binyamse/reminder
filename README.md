# Month-End Report Reminder

Behavior:
- Sends **every month-end** (last day of month) and **continues daily** from **day 1 → day 5** of the next month.
- Subject: **Report Reminder**
- Body: `Dear Director, X days remain before report date.`  (X = 5 on month-end, then 4,3,2,1 on days 1–5)
- The due date included is the **5th of the next month**.

Run:
  docker compose up -d --build
  docker logs -f email-reminder

Test one-shot immediately (to all recipients):
  docker compose run --rm -e TEST_SEND=true email-reminder
