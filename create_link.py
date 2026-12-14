import json
import os
import secrets
import string
from datetime import datetime, timezone
from urllib.parse import urlparse

import boto3
from botocore.exceptions import ClientError

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])

ALPHABET = string.ascii_letters + string.digits  # a-z, A-Z, 0-9
CODE_LENGTH = 7


def response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def is_valid_url(url):
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc) and len(url) <= 2048


def lambda_handler(event, context):
    # 1. Read the request body
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return response(400, {"error": "Body must be valid JSON"})

    # 2. Check the URL is real
    url = str(body.get("url", "")).strip()
    if not is_valid_url(url):
        return response(400, {"error": "Please provide a valid http or https URL"})

    # 3. Make a random short code and save it (retry if the code already exists)
    for _ in range(5):
        code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
        try:
            table.put_item(
                Item={
                    "short_code": code,
                    "long_url": url,
                    "clicks": 0,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                ConditionExpression="attribute_not_exists(short_code)",
            )
            break
        except ClientError as err:
            if err.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
    else:
        return response(500, {"error": "Could not create a unique code, please try again"})

    # 4. Send back the short link
    domain = event.get("requestContext", {}).get("domainName", "example.com")
    return response(201, {"short_code": code, "short_url": f"https://{domain}/{code}", "long_url": url})


