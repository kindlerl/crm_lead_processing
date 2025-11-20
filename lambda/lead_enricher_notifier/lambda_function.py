import json
import boto3
import urllib.request
import os

s3 = boto3.client('s3')

SOURCE_BUCKET = os.environ['SOURCE_BUCKET']
ENRICHED_BUCKET = os.environ['ENRICHED_BUCKET']
SLACK_WEBHOOK_URL = os.environ['SLACK_WEBHOOK_URL']
LOOKUP_PUBLIC_URL = "https://dea-lead-owner.s3.us-east-1.amazonaws.com"
# LOOKUP_PUBLIC_URL = "https://crm-leads-raw.s3.us-east-1.amazonaws.com/lookup"


def lambda_handler(event, context):
    """
    Triggered by SQS Delay Queue after 10 minutes.
    Expects S3 Put event wrapped inside SQS message body.
    """
    try:
        sqs_record = event['Records'][0]
        s3_info = _extract_s3_event(sqs_record)
        bucket = s3_info['bucket']
        key = s3_info['key']

        # 2. Load CRM event JSON from S3
        crm_event = _load_json_from_s3(bucket, key)
        lead_id = crm_event['raw_event']['event']['lead_id']

        # 3. Fetch lookup JSON from public bucket
        lookup_data = _fetch_public_lookup(lead_id)

        # 4. Enrich data
        enriched_data = _merge_lead_and_lookup(crm_event, lookup_data)

        # 5. Write enriched JSON to S3 bucket
        _write_enriched_file_to_s3(enriched_data, lead_id)

        # 6. Send Slack notification
        _send_slack_notification(enriched_data)

        return {"status": "success"}

    except Exception as e:
        print(f"ERROR in Lambda #2: {e}")
        raise  # allow automatic retry → DLQ after maxReceiveCount


def _extract_s3_event(sqs_record):
    body = json.loads(sqs_record['body'])
    s3_event = body['Records'][0]['s3']

    bucket = s3_event['bucket']['name']
    key = s3_event['object']['key']

    return {"bucket": bucket, "key": key}


def _load_json_from_s3(bucket, key):
    obj = s3.get_object(Bucket=bucket, Key=key)
    return json.loads(obj['Body'].read().decode('utf-8'))


def _fetch_public_lookup(lead_id):
    url = f"{LOOKUP_PUBLIC_URL}/{lead_id}.json"
    with urllib.request.urlopen(url) as response:
        return json.loads(response.read().decode('utf-8'))

def _fetch_public_lookup_LOCAL(lead_id):
    key = f"lookup/{lead_id}.json"
    obj = s3.get_object(Bucket=SOURCE_BUCKET, Key=key)
    return json.loads(obj["Body"].read().decode("utf-8"))

def _merge_lead_and_lookup(crm_event, lookup):
    event_data = crm_event['raw_event']['event']['data']

    return {
        "lead_id": lookup['lead_id'],
        "display_name": lookup['display_name'],
        "created_date": event_data['date_created'],
        "status_label": event_data['status_label'],
        "lead_email": lookup.get('lead_email'),
        "lead_owner": lookup.get('lead_owner'),
        "funnel": lookup.get('funnel')
    }


def _write_enriched_file_to_s3(data, lead_id):
    key = f"enriched/{lead_id}.json"
    s3.put_object(
        Bucket=ENRICHED_BUCKET,
        Key=key,
        Body=json.dumps(data),
        ContentType="application/json"
    )


def _send_slack_notification(data):
    message = {
        "text": (
            f"*New Lead Alert*\n"
            f"Name: {data['display_name']}\n"
            f"Lead ID: {data['lead_id']}\n"
            f"Created Date: {data['created_date']}\n"
            f"Label: {data['status_label']}\n"
            f"Email: {data['lead_email']}\n"
            f"Lead Owner: {data['lead_owner']}\n"
            f"Funnel: {data['funnel']}"
        )
    }

    req = urllib.request.Request(
        SLACK_WEBHOOK_URL,
        data=json.dumps(message).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    urllib.request.urlopen(req)
