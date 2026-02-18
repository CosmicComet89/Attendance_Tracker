import json
import os
from datetime import datetime
import boto3
from google.oauth2 import service_account
from googleapiclient.discovery import build
import requests
import base64
from datetime import timezone, timedelta

# Environment variables
TELEGRAM_TOKEN = os.environ['TELEGRAM_TOKEN']
SHEET_ID = os.environ['SHEET_ID']
ALLOWED_USERS = json.loads(os.environ.get('ALLOWED_USERS', '{}'))  # {"user_id": "Employee Name"}
MANAGER_ID = os.environ.get('MANAGER_ID')
sheets_service = None
# Track daily message counts
daily_message_count = {}
current_month = datetime.now().strftime("%b_%Y")  # e.g., "Sep_2024"


# Google Sheets setup
def get_sheets_service():
    global sheets_service
    if sheets_service:
        return sheets_service

    
    creds_json = base64.b64decode(os.environ['GOOGLE_CREDENTIALS']).decode('utf-8')
    creds_dict = json.loads(creds_json)

    credentials = service_account.Credentials.from_service_account_info(
        creds_dict,
        scopes=['https://www.googleapis.com/auth/spreadsheets']
    )

    sheets_service = build('sheets', 'v4', credentials=credentials)
    return sheets_service


def send_telegram_message(chat_id, text):
    """Send a message back to the user on Telegram"""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        'chat_id': chat_id,
        'text': text
    }
    requests.post(url, json=payload)

def log_attendance(user_id, username, employee_name):

    month_sheet = datetime.now().strftime("%b_%Y")

    try:
        service = get_sheets_service()
        now = datetime.now()
        ist = timezone(timedelta(hours=5, minutes=30))
        now_ist = now.astimezone(ist)
        date = now_ist.strftime("%Y-%m-%d")
        time = now_ist.strftime("%H:%M:%S")
        timestamp = now_ist.strftime("%Y-%m-%d %H:%M:%S")

        # Fetch existing records
        result = service.spreadsheets().values().get(
            spreadsheetId=SHEET_ID,
            range=f"{current_month}!A:E"
        ).execute()

        rows = result.get('values', [])

        max_employees = len(ALLOWED_USERS)
        rows = rows[-max_employees:]


        # Check duplicate
        for row in rows:
            if len(row) >= 5:
                if row[2] == str(user_id) and row[3] == date:
                    return "ALREADY_LOGGED"

        # Append new row
        values = [[
            timestamp,
            employee_name,
            str(user_id),
            date,
            time
        ]]


        body = {'values': values}

        service.spreadsheets().values().append(
            spreadsheetId=SHEET_ID,
            range=f"{current_month}!A:E",
            valueInputOption='RAW',
            insertDataOption='INSERT_ROWS',
            body=body
        ).execute()

        return "SUCCESS"

    except Exception as e:
        print(f"Error logging to sheet: {str(e)}")
        return "ERROR"

def send_daily_summary_to_manager():
    try:
        service = get_sheets_service()
        today = datetime.now().strftime("%Y-%m-%d")

        result = service.spreadsheets().values().get(
            spreadsheetId=SHEET_ID,
            range=f"{current_month}!A:E"
        ).execute()

        rows = result.get('values', [])

        max_employees = len(ALLOWED_USERS)
        rows = rows[-max_employees:]
        logged_today = []

        for row in rows:
            if len(row) >= 5 and row[3] == today:
                logged_today.append(row[1])  # Employee Name

        if not logged_today:
            message = "📊 Daily Attendance Report\n\nNo one has logged attendance today."
        else:
            names = "\n".join(logged_today)
            message = (
                f"📊 Daily Attendance Report ({today})\n\n"
                f"Total Present: {len(logged_today)}\n\n"
                f"{names}"
            )

        manager_id = os.environ['MANAGER_ID']
        send_telegram_message(manager_id, message)

    except Exception as e:
        print(f"Error sending daily summary: {str(e)}")

def notify_manager_single_login(employee_name):
    try:
        if not MANAGER_ID:
            return

        message = f"📥 Attendance Logged: {employee_name}"
        send_telegram_message(MANAGER_ID, message)

    except Exception as e:
        print(f"Error notifying manager: {str(e)}")

def is_rate_limited(user_id):
    """
    Allow only 3 messages per user per day (IST).
    Resets automatically when date changes.
    """
    ist = timezone(timedelta(hours=5, minutes=30))
    today = datetime.now(ist).strftime("%Y-%m-%d")

    user_key = str(user_id)

    if user_key not in daily_message_count:
        daily_message_count[user_key] = {
            "date": today,
            "count": 1
        }
        return False

    # Reset if date changed
    if daily_message_count[user_key]["date"] != today:
        daily_message_count[user_key] = {
            "date": today,
            "count": 1
        }
        return False

    # Increment count
    daily_message_count[user_key]["count"] += 1

    if daily_message_count[user_key]["count"] > 3:
        return True

    return False


def lambda_handler(event, context):
    """Main Lambda handler"""
    # If triggered by EventBridge (scheduled event)
    if event.get("source") == "aws.events":
        send_daily_summary_to_manager()
        return {
            'statusCode': 200,
            'body': json.dumps('Daily summary sent')
        }

    try:
        # Parse the incoming webhook from Telegram
        body = json.loads(event['body'])
        
        # Extract message details
        if 'message' not in body:
            return {
                'statusCode': 200,
                'body': json.dumps('No message found')
            }
        
        message = body['message']
        chat_id = message['chat']['id']
        user_id = message['from']['id']
        username = message['from'].get('username', '')
        first_name = message['from'].get('first_name', '')
        last_name = message['from'].get('last_name', '')
        text = message.get('text', '').strip().lower()
        
        if text == "/help":
            send_telegram_message(
                chat_id,
                "📋 Attendance Bot Help\n\n"
                "• Send 'Im connected' once after reaching office.\n"
                "• Only 1 attendance per day is allowed.\n"
                "• Maximum 3 messages per day.\n"
                "• Daily summary sent to manager at 12:30 PM IST.\n\n"
                "Contact admin for issues."
            )
            return {
                'statusCode': 200,
                'body': json.dumps('Help message sent')
            }

        # Check if user is verified
        if str(user_id) not in ALLOWED_USERS:
            send_telegram_message(
                chat_id,
                f"Sorry, you are not authorized to use this bot. Please contact your manager.\n\nYour User ID: {user_id}"
            )
            return {
                'statusCode': 200,
                'body': json.dumps('Unauthorized user')
            }
        
        # Check rate limiting
        if is_rate_limited(user_id):
            send_telegram_message(
                chat_id,
                "⚠️ You have exceeded the daily message limit (3 messages per day). Please try again tomorrow."
            )
            return {
                'statusCode': 200,
                'body': json.dumps('Rate limited')
            }

        employee_name = ALLOWED_USERS[str(user_id)]
        
        # Check for attendance message
        if text in ["im connected", "i'm connected", "i am connected"]:

            result = log_attendance(user_id, username, employee_name)

            if result == "SUCCESS":
                now = datetime.now()
                ist = timezone(timedelta(hours=5, minutes=30))
                now_ist = now.astimezone(ist)
                send_telegram_message(
                    chat_id,
                    f"✅ Attendance logged successfully!\n\n"
                    f"👤 Name: {employee_name}\n"
                    f"📅 Date: {now_ist.strftime('%Y-%m-%d')}\n"
                    f"⏰ Time: {now_ist.strftime('%H:%M:%S')}\n\n"
                    f"Have a productive day! 💼"
                )

                if MANAGER_ID:
                    notify_manager_single_login(employee_name)


            elif result == "ALREADY_LOGGED":
                send_telegram_message(
                chat_id,
                "⚠️ You have already logged attendance today."
                )

            else:
                send_telegram_message(
                chat_id,
                "❌ Allowed messages are only 'im connected', 'i'm connected', or 'i am connected'. Please try again."
                )

        
        return {
            'statusCode': 200,
            'body': json.dumps('Success')
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps(f'Error: {str(e)}')
        }
