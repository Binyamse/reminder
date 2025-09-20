
import os
import smtplib
import ssl
from email.message import EmailMessage
from datetime import datetime, date, timedelta
import calendar
from zoneinfo import ZoneInfo
from apscheduler.schedulers.blocking import BlockingScheduler

# -------- Configuration from environment --------
TZ = os.getenv("TZ", "Africa/Addis_Ababa")
SCHEDULE_HOUR = int(os.getenv("SCHEDULE_HOUR", "9"))  # 24h clock
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USER or "no-reply@example.com")
SMTP_TO = [addr.strip() for addr in os.getenv("SMTP_TO", "").split(",") if addr.strip()]
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes", "y")
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() in ("1", "true", "yes", "y")

# Advanced TLS/SSL options
SMTP_TLS_INSECURE = os.getenv("SMTP_TLS_INSECURE", "false").lower() in ("1", "true", "yes", "y")
SMTP_TLS_MIN_VERSION = os.getenv("SMTP_TLS_MIN_VERSION", "").upper()  # e.g. TLSV1_2, TLSV1_3

if not SMTP_HOST or not SMTP_TO:
    print("[WARN] SMTP_HOST/SMTP_TO are not set. Emails will NOT be sent until configured.")

tz = ZoneInfo(TZ)

def is_last_day_of_month(d: date) -> bool:
    last_day = calendar.monthrange(d.year, d.month)[1]
    return d.day == last_day

def first_day_next_month(d: date) -> date:
    year = d.year + (1 if d.month == 12 else 0)
    month = 1 if d.month == 12 else d.month + 1
    return date(year, month, 1)

def due_date_for_month_end(d: date) -> date:
    """
    Due date is the 5th of the next month (inclusive).
    """
    fdnm = first_day_next_month(d)
    return fdnm + timedelta(days=4)  # 1st + 4 days = 5th

def build_tls_context():
    context = ssl.create_default_context()
    # Minimum TLS version if requested
    if SMTP_TLS_MIN_VERSION == "TLSV1_2":
        context.minimum_version = ssl.TLSVersion.TLSv1_2
    elif SMTP_TLS_MIN_VERSION == "TLSV1_3":
        context.minimum_version = ssl.TLSVersion.TLSv1_3
    # Insecure option: disable hostname verification and cert validation (NOT RECOMMENDED)
    if SMTP_TLS_INSECURE:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        print("[WARN] SMTP_TLS_INSECURE is enabled: certificate validation is disabled!")
    return context

def send_email(subject: str, body: str):
    if not SMTP_HOST or not SMTP_TO:
        print(f"[DRY-RUN] Would send email -> Subject: {subject!r}, To: {SMTP_TO}, Body: {body!r}")
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_FROM
    msg["To"] = ", ".join(SMTP_TO)
    msg.set_content(body)

    print(f"[INFO] Sending email to {SMTP_TO}: {subject}")
    if SMTP_USE_SSL:
        context = build_tls_context()
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context) as server:
            if SMTP_USER and SMTP_PASS:
                server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            if SMTP_USE_TLS:
                context = build_tls_context()
                server.starttls(context=context)
                server.ehlo()
            if SMTP_USER and SMTP_PASS:
                server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
    print("[INFO] Email sent.")

def build_messages(today: date):
    """
    Generate (subject, body) for today.
    - On the LAST day of each month: send a "Report Reminder" with 5 days remaining wording.
    - On days 1..5 of the next month: send countdown emails with the same "Report Reminder" subject.
    """
    messages = []

    # Month-end
    if is_last_day_of_month(today):
        days_left = 5
        prev_month_last_day = today
        due = due_date_for_month_end(prev_month_last_day)
        subject = "Report Reminder"
        body = f"Dear Director, {days_left} day{'s' if days_left != 1 else ''} remain before report date.\n\nDue date: {due.strftime('%A, %B %d, %Y')}\n"
        messages.append((subject, body))

    # Countdown on the first 5 days of next month
    if 1 <= today.day <= 5:
        prev_month_last_day = today.replace(day=1) - timedelta(days=1)
        days_left = 6 - today.day  # day1->5, day2->4, ..., day5->1
        due = due_date_for_month_end(prev_month_last_day)
        subject = "Report Reminder"
        body = f"Dear Director, {days_left} day{'s' if days_left != 1 else ''} remain before report date.\n\nDue date: {due.strftime('%A, %B %d, %Y')}\n"
        messages.append((subject, body))

    return messages

def daily_job():
    now = datetime.now(tz)
    today = now.date()
    print(f"[INFO] Running daily job at {now.isoformat()}")
    for subject, body in build_messages(today):
        send_email(subject, body)

if __name__ == "__main__":
    if os.getenv("TEST_SEND", "").lower() in ("1", "true", "yes", "y"):
        daily_job()
        raise SystemExit(0)

    scheduler = BlockingScheduler(timezone=tz)
    scheduler.add_job(daily_job, "cron", hour=SCHEDULE_HOUR, minute=0)
    print(f"[INFO] Scheduler started. Timezone={TZ}, Hour={SCHEDULE_HOUR:02d}:00")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("[INFO] Shutting down scheduler.")
