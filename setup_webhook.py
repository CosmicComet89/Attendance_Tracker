#!/usr/bin/env python3
"""
Script to set up Telegram webhook for AWS Lambda
Run this after deploying your Lambda function
"""

import requests
import sys

def setup_webhook(bot_token, webhook_url):
    """Set up the Telegram webhook"""
    url = f"https://api.telegram.org/bot{bot_token}/setWebhook"
    
    payload = {
        'url': webhook_url
    }
    
    response = requests.post(url, json=payload)
    result = response.json()
    
    if result.get('ok'):
        print("✅ Webhook set successfully!")
        print(f"Webhook URL: {webhook_url}")
    else:
        print("❌ Error setting webhook:")
        print(result)
    
    return result

def get_webhook_info(bot_token):
    """Get current webhook information"""
    url = f"https://api.telegram.org/bot{bot_token}/getWebhookInfo"
    response = requests.get(url)
    return response.json()

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python setup_webhook.py <BOT_TOKEN> <LAMBDA_FUNCTION_URL>")
        print("\nExample:")
        print("python setup_webhook.py 123456:ABC-DEF... https://abc123.lambda-url.us-east-1.on.aws/")
        sys.exit(1)
    
    bot_token = sys.argv[1]
    webhook_url = sys.argv[2]
    
    print("Setting up webhook...")
    setup_webhook(bot_token, webhook_url)
    
    print("\nCurrent webhook info:")
    info = get_webhook_info(bot_token)
    print(info)
