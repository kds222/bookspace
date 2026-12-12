import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from celery import Celery

CELERY_BROKER_URL = os.getenv("REDIS_URL", "redis://redis_broker:6379/1")
celery_app = Celery("booking_tasks", broker=CELERY_BROKER_URL)

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USER)


def _send_email(to: str, subject: str, html: str) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = SMTP_FROM
    msg["To"] = to
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.login(SMTP_USER, SMTP_PASSWORD)
        smtp.sendmail(SMTP_FROM, to, msg.as_string())


@celery_app.task(name="send_booking_notification_task")
def send_booking_notification_task(
    recipients: list,
    creator_username: str,
    resource_name: str,
    time_slot: str,
) -> str:
    print(f"[Celery] Отправляем уведомления {len(recipients)} получателям")

    subject = f"[bookspace] Новая бронь: {resource_name}"
    html = f"""
    <div style="font-family:monospace;background:#0D1117;color:#E6EDF3;padding:24px;border-radius:8px;max-width:480px">
      <div style="border-bottom:1px solid #30363D;padding-bottom:12px;margin-bottom:16px">
        <span style="color:#00BCD4;font-size:18px;font-weight:700">bookspace</span>
        <span style="color:#8B949E;font-size:12px;margin-left:8px">уведомление о брони</span>
      </div>
      <p style="margin:0 0 8px 0">
        <span style="color:#8B949E">Пользователь </span>
        <span style="color:#00BCD4;font-weight:600">{creator_username}</span>
        <span style="color:#8B949E"> забронировал(а)</span>
      </p>
      <div style="background:#161B22;border:1px solid #30363D;border-radius:6px;padding:16px;margin:12px 0">
        <div style="margin-bottom:8px">
          <span style="color:#8B949E;font-size:11px;letter-spacing:.08em;text-transform:uppercase">Ресурс</span><br>
          <span style="font-size:15px;font-weight:600">{resource_name}</span>
        </div>
        <div>
          <span style="color:#8B949E;font-size:11px;letter-spacing:.08em;text-transform:uppercase">Время</span><br>
          <span style="color:#00BCD4">{time_slot}</span>
        </div>
      </div>
      <p style="color:#8B949E;font-size:11px;margin-top:16px">
        Это автоматическое уведомление от bookspace.
      </p>
    </div>
    """

    sent, failed = 0, 0
    for email in recipients:
        if not email or "@" not in email:
            continue
        if SMTP_USER and SMTP_PASSWORD:
            try:
                _send_email(email, subject, html)
                print(f"[EMAIL ✓] → {email}")
                sent += 1
            except (smtplib.SMTPException, OSError) as e:
                print(f"[EMAIL ✗] → {email}: {e}")
                failed += 1
        else:
            print(
                f"[EMAIL LOG] → {email}: {creator_username} забронировал {resource_name} на {time_slot}"
            )
            sent += 1

    return f"sent={sent} failed={failed}"
