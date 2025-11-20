"""
Lambda #1: CRM Webhook Handler

Purpose:
- Receive Close CRM webhook via API Gateway
- Validate & parse payload
- Store canonical JSON in S3 as: source/crm_event_{lead_id}.json
- Return appropriate HTTP status to Close
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Tuple

import boto3
from botocore.exceptions import ClientError

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# Environment variables
# ---------------------------------------------------------------------------

RAW_BUCKET = os.getenv("CRM_LEADS_RAW_BUCKET")          # e.g. crm-leads-raw
SOURCE_PREFIX = os.getenv("CRM_LEADS_SOURCE_PREFIX", "source/")

# Optional: secret for validating Close webhook signatures
CLOSE_WEBHOOK_SECRET = os.getenv("CLOSE_WEBHOOK_SECRET")

s3_client = boto3.client("s3")

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _parse_body(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract and parse JSON body from API Gateway event.
    Raises ValueError if body is missing or invalid JSON.
    """
    body = event.get("body")
    if body is None:
        raise ValueError("Missing request body")

    # If using Lambda proxy integration, body may be a JSON string.
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON body: {exc}") from exc

    return payload


def _extract_lead_fields(payload: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Extract key lead fields from Close webhook payload.

    Returns:
        lead_id (str), lead_record (dict) -- canonical record to store in S3
    """
    event_data = payload.get("event") or {}
    data = event_data.get("data") or {}

    lead_id = event_data.get("lead_id") or data.get("id")
    if not lead_id:
        raise ValueError("lead_id not found in payload")

    # Fields we care about for quick reference
    display_name = data.get("display_name")
    status_label = data.get("status_label")
    date_created = data.get("date_created")

    received_ts = datetime.now(timezone.utc).isoformat()

    lead_record = {
        "subscription_id": payload.get("subscription_id"),
        "event_id": event_data.get("id"),
        "lead_id": lead_id,
        "display_name": display_name,
        "status_label": status_label,
        "date_created": date_created,
        "received_timestamp": received_ts,
        "raw_event": payload,  # full original webhook event for traceability
    }

    return lead_id, lead_record


def _build_s3_key(lead_id: str) -> str:
    """
    Build S3 key for raw CRM event.
    Example: source/crm_event_lead_xxx.json
    """
    # Ensure prefix ends with /
    prefix = SOURCE_PREFIX if SOURCE_PREFIX.endswith("/") else SOURCE_PREFIX + "/"
    filename = f"crm_event_{lead_id}.json"
    return prefix + filename


def _store_in_s3(bucket: str, key: str, record: Dict[str, Any]) -> None:
    """
    Write the record to S3 as JSON.
    Raises ClientError on failure.
    """
    body = json.dumps(record).encode("utf-8")
    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=body,
        ContentType="application/json",
    )


def _respond(status_code: int, message: str) -> Dict[str, Any]:
    """
    Helper to build API Gateway-compatible HTTP response.
    """
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"message": message}),
    }


def _validate_close_signature(headers: Dict[str, Any], body: str) -> bool:
    """
    Placeholder for Close signature validation.

    For MVP we can simply return True, but this is where you would:
    - Read Close-Sig-Hash and Close-Sig-Timestamp
    - Compute HMAC using CLOSE_WEBHOOK_SECRET
    - Compare hashes

    Returns True if valid, False otherwise.
    """
    if not CLOSE_WEBHOOK_SECRET:
        # No secret configured; skip validation for now.
        return True

    # TODO: implement real validation if required.
    # Leaving this as always True for MVP implementation.
    return True


# ---------------------------------------------------------------------------
# Lambda handler
# ---------------------------------------------------------------------------

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Entry point for the Lambda function.

    This expects an API Gateway proxy event from Close CRM webhook.
    """
    request_id = getattr(context, "aws_request_id", "unknown")

    logger.info("Received webhook event", extra={"request_id": request_id})

    if not RAW_BUCKET:
        logger.error("Environment variable CRM_LEADS_RAW_BUCKET is not set")
        return _respond(500, "Server configuration error")

    # 1. Validate signature (optional / placeholder)
    headers = event.get("headers") or {}
    raw_body = event.get("body") or ""

    if not _validate_close_signature(headers, raw_body):
        logger.warning(
            "Invalid Close signature",
            extra={"request_id": request_id},
        )
        return _respond(401, "Invalid signature")

    try:
        # 2. Parse JSON body
        payload = _parse_body(event)

        # 3. Extract lead fields & canonical record
        lead_id, lead_record = _extract_lead_fields(payload)

        # 4. Build S3 key
        s3_key = _build_s3_key(lead_id)

        # 5. Store record in S3
        _store_in_s3(RAW_BUCKET, s3_key, lead_record)

        logger.info(
            "Successfully stored CRM event",
            extra={
                "request_id": request_id,
                "lead_id": lead_id,
                "s3_bucket": RAW_BUCKET,
                "s3_key": s3_key,
            },
        )

        # 6. Return 200 OK to Close
        return _respond(200, "Lead event received")

    except ValueError as ve:
        logger.error(
            "Validation/parsing error processing webhook",
            extra={"request_id": request_id, "error": str(ve)},
        )
        return _respond(400, f"Bad request: {ve}")

    except ClientError as ce:
        logger.error(
            "Error writing CRM event to S3",
            extra={"request_id": request_id, "error": str(ce)},
        )
        return _respond(500, "Failed to persist event")

    except Exception as exc:
        logger.exception(
            "Unexpected error in webhook handler",
            extra={"request_id": request_id},
        )
        return _respond(500, "Internal server error")

