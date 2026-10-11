---
name: send-email
description: Send emails via SMTP using Python. Use when the user needs to send emails programmatically, including sending text/HTML emails, attachments, batch notifications, or automated alerts. Supports 163/QQ/Gmail/Outlook and other SMTP-enabled email providers.
---

# Send Email

Send emails programmatically using Python with support for text, HTML, attachments, and multiple recipients.

## Quick Start

### 1. Configure Credentials

Set up environment variables or edit the script:

```bash
export EMAIL_PASSWORD="your_163_auth_code"
```

For 163 mailbox users, see [email_setup_guide.md](references/email_setup_guide.md) for how to obtain the authorization code.

### 2. Send a Simple Email

```python
from scripts.send_email import send_email

send_email(
    to_email="recipient@example.com",
    subject="Hello",
    body="This is a test email."
)
```

### 3. Command Line Usage

```bash
# Send plain text email
python scripts/send_email.py --to "user@qq.com" --subject "Test" --body "Hello"

# Send with attachment
python scripts/send_email.py --to "user@qq.com" --subject "Report" --body "See attachment" --attachment report.pdf

# Send HTML email
python scripts/send_email.py --to "user@qq.com" --subject "HTML Test" --body "<h1>Title</h1>" --html
```

## Features

- ✅ Plain text and HTML email support
- ✅ Multiple attachments
- ✅ Environment variable configuration
- ✅ Command line interface
- ✅ Detailed error messages
- ✅ Works with 163, QQ, Gmail, Outlook, and other SMTP providers

## Common Configurations

### 163 Mailbox (Default)
```python
SENDER_EMAIL = os.getenv("SENDER_EMAIL", "you@example.com")
SMTP_SERVER = "smtp.163.com"
SMTP_PORT = 465  # SSL
```

### QQ Mailbox
```python
SMTP_SERVER = "smtp.qq.com"
SMTP_PORT = 465
```

### Gmail
```python
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587  # Use STARTTLS, change to smtplib.SMTP()
```

### Outlook/Office 365
```python
SMTP_SERVER = "smtp.office365.com"
SMTP_PORT = 587
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Authentication failed | Use authorization code instead of login password |
| Connection timeout | Check SMTP server and port settings |
| Attachment too large | Most providers limit attachments to 25MB |
| Daily send limit | Free mailboxes typically allow 50-100 emails/day |

## Resources

- **[send_email.py](scripts/send_email.py)** - Main email sending script
- **[email_setup_guide.md](references/email_setup_guide.md)** - Guide for obtaining authorization codes
- **[config.env.example](references/config.env.example)** - Configuration file template
