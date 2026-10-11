#!/usr/bin/env python3
"""
邮件发送脚本 - 支持 163 邮箱
使用方法:
    python send_email.py --to recipient@example.com --subject "主题" --body "内容"
    python send_email.py --to user@qq.com --subject "测试" --body "内容" --attachment file.pdf
"""

import smtplib
import argparse
import os
import time
import fcntl
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path

# 日志文件
LOG_FILE = "/tmp/send_email.log"

def log(message):
    """记录日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {message}\n")


# ========== 配置区域 ==========
# 发件人配置（163 邮箱）
SENDER_EMAIL = os.getenv("SENDER_EMAIL", "you@example.com")
SENDER_PASSWORD = os.getenv("EMAIL_PASSWORD", "")  # 163 邮箱授权码，不是登录密码
SMTP_SERVER = "smtp.163.com"
SMTP_PORT = 465  # SSL 端口，也可用 25/587 (STARTTLS)
# =============================


def send_email(
    to_email: str,
    subject: str,
    body: str,
    attachments: list = None,
    body_type: str = "plain"
):
    """
    发送邮件
    
    Args:
        to_email: 收件人邮箱
        subject: 邮件主题
        body: 邮件正文
        attachments: 附件路径列表
        body_type: 'plain'(纯文本) 或 'html'
    """
    log(f"开始发送邮件到: {to_email}, 主题: {subject}")
    
    # 锁文件防止重复发送
    lock_file = "/tmp/send_email.lock"
    lock_fd = None
    
    try:
        # 尝试获取锁
        lock_fd = open(lock_file, 'w')
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            log("成功获取邮件发送锁")
        except IOError:
            log("ERROR: 邮件发送锁已被占用，跳过本次发送")
            print("邮件发送已在进行中，跳过本次发送")
            return False
        
        # 创建邮件
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['To'] = to_email
        msg['Subject'] = subject
    
        # 添加正文
        msg.attach(MIMEText(body, body_type, 'utf-8'))
    
        # 添加附件
        if attachments:
            for filepath in attachments:
                if not os.path.exists(filepath):
                    print(f"⚠️ 附件不存在: {filepath}")
                    continue
                    
                filename = os.path.basename(filepath)
                with open(filepath, 'rb') as f:
                    attachment = MIMEBase('application', 'octet-stream')
                    attachment.set_payload(f.read())
                
                encoders.encode_base64(attachment)
                attachment.add_header(
                    'Content-Disposition',
                    f'attachment; filename="{filename}"'
                )
                msg.attach(attachment)
    
        # 连接 SMTP 服务器并发送
        log("正在连接 SMTP 服务器...")
        with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            log("SMTP 登录成功")
            server.send_message(msg)
        
        log(f"✅ 邮件发送成功 -> {to_email}")
        print(f"✅ 邮件发送成功 -> {to_email}")
        return True
        
    except smtplib.SMTPAuthenticationError:
        log("❌ 认证失败：请检查邮箱授权码是否正确")
        print("❌ 认证失败：请检查邮箱授权码是否正确")
        return False
    except smtplib.SMTPRecipientsRefused:
        log(f"❌ 收件人地址被拒绝: {to_email}")
        print(f"❌ 收件人地址被拒绝: {to_email}")
        return False
    except Exception as e:
        log(f"❌ 发送失败: {e}")
        print(f"❌ 发送失败: {e}")
        return False
    finally:
        # 释放锁
        if lock_fd:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                lock_fd.close()
                os.unlink(lock_file)
                log("邮件发送锁已释放")
            except:
                pass


def main():
    parser = argparse.ArgumentParser(description='发送邮件脚本')
    parser.add_argument('--to', required=True, help='收件人邮箱')
    parser.add_argument('--subject', required=True, help='邮件主题')
    parser.add_argument('--body', required=True, help='邮件内容')
    parser.add_argument('--html', action='store_true', help='内容是否为 HTML 格式')
    parser.add_argument('--attachment', nargs='+', help='附件路径（可多个）')
    
    args = parser.parse_args()
    
    body_type = "html" if args.html else "plain"
    send_email(
        to_email=args.to,
        subject=args.subject,
        body=args.body,
        attachments=args.attachment,
        body_type=body_type
    )


if __name__ == "__main__":
    main()
