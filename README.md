# 📘 **Real-Time CRM Lead Processing & Notification System**

### *Automated lead ingestion, owner assignment, enrichment, and Slack notifications using a fully serverless AWS architecture.*

This project captures newly created leads from the **Close CRM** in real time, waits for CRM-side enrichment (lead owner assignment), enriches the incoming data with a secondary lookup source, and sends a clean, informative notification to the sales team.

It’s fully serverless, event-driven, cost-efficient, and designed for parallel, reliable lead processing with built-in resiliency.

---

# 🏗️ **Architecture Overview**

![Architecture Diagram](./architecture/crm_architecture.png)

This pipeline runs end-to-end with no manual intervention and processes each CRM lead in three simple stages:

1. **Ingestion:** Capture real-time lead creation events from Close CRM via API Gateway → Lambda.
2. **Processing:** Store the raw data in S3 and push an event into an SQS delay queue (10 minutes).
3. **Enrichment & Notification:** After the delay, enrich the lead using public S3 lookup data and notify the team via Slack.

## Parallel Processing & Race-Condition Safety

This pipeline is naturally free of race conditions due to its event-driven, stateless AWS design. Each lead is processed independently through the system:

* Lambda #1 runs a separate execution for every incoming webhook.

* S3 stores each lead event as a unique object (crm_event_{lead_id}.json) with no shared state or overwrites.

* S3 → SQS notifications generate one independent SQS message per event.

* The SQS Delay Queue applies a 600-second timer per message, ensuring events never block or affect each other.

* Lambda #2 processes each message in isolation using automatic parallel concurrency.

* The DLQ isolates failed messages without affecting successful ones.

Because every component operates independently with no shared mutable state, the system inherently supports high-volume parallel lead processing without any race conditions.

---

# ⭐ **Key Features**

* Real-time CRM webhook ingestion
* Automatic 10-minute buffer via SQS Delay Queue
* Lead enrichment from a public S3 bucket
* Slack notifications with full lead details
* Durable raw + enriched S3 storage
* Built-in retry handling via SQS
* DLQ + CloudWatch alarm for error visibility
* Fully serverless + scalable pipeline
* No servers, no cron jobs — pure event-driven automation

---

# 🛠️ **Tech Stack**

| Layer          | Services                           |
| -------------- | ---------------------------------- |
| API & Compute  | API Gateway, AWS Lambda            |
| Storage        | S3 (raw + enriched)                |
| Orchestration  | SQS Delay Queue, SQS DLQ           |
| Monitoring     | CloudWatch Logs, CloudWatch Alarms |
| Notifications  | Slack Webhooks                     |
| Access Control | IAM roles & policies               |

---

# 📂 **S3 Folder Structure**

```
crm-leads-raw/
    source/       # Raw CRM webhook events (json)
    enriched/     # Post-enrichment lead records (json)
```

External lookup bucket (read-only):

```
dea-lead-owner/
    {lead_id}.json
```

---

# 🔄 **Processing Flow**

### 1. **Incoming Webhook (Close CRM → API Gateway → Lambda #1)**

* Close CRM POSTs the lead event
* API Gateway forwards to Lambda #1
* Lambda #1 normalizes the event and extracts key metadata
* Writes `crm_event_{lead_id}.json` into S3 (`source/`)

### 2. **S3 → SQS Delay Queue**

S3 bucket notification fires automatically when a new file is placed in `/source/`.

That event is delivered to the **SQS Delay Queue (600 sec)**, ensuring:

* CRM has time to assign the correct lead owner
* The system maintains consistent timing
* Leads process independently with no race conditions

### 3. **SQS → Lambda #2 (Enrichment & Notification)**

After the delay:

* Lambda #2 pulls the event
* Downloads the raw CRM record from S3
* Fetches the matching `{lead_id}.json` from the public bucket
* Merges CRM + lookup data
* Writes enriched data to S3 (`enriched/`)
* Sends a formatted Slack notification

---

# 💬 **Slack Notification Example**

```
New Lead Alert
Name: Faith Richardson
Lead ID: lead_qC3yI4OeXbDlZJlc62wkJHLASwldrmgNAshcqFpyB0q
Created Date: 2025-11-20T14:02:22.144000+00:00
Label: Potential
Email: faithisrealtiar@gmail.com
Lead Owner: Melissa Paz
Funnel: ulinc
```

---

# 🧩 **Lambda Functions**

## Lambda #1 — CRM Webhook Handler

**Purpose:**

* Validate & normalize incoming webhook
* Extract `lead_id`, display name, timestamp, etc.
* Write raw event JSON to S3
* (Optionally) perform signature verification

**Environment variables:**

```
RAW_BUCKET_NAME=crm-leads-raw
RAW_PREFIX=source/
DELAY_QUEUE_URL=<your-queue-url>
```

**High-Level Pseudocode:**

```python
def handler(event):
    crm_event = json.loads(event['body'])
    metadata = extract_metadata(crm_event)
    write_to_s3(metadata)
    send_to_sqs_delay_queue(metadata['lead_id'])
    return {"statusCode": 200, "body": "Lead event received"}
```

---

## Lambda #2 — Lead Enricher & Notifier

**Purpose:**

* Pull delayed SQS message
* Load raw CRM event from S3
* Fetch `{lead_id}.json` from public S3 bucket
* Merge / enrich the event
* Save enriched JSON to S3
* Send Slack notification

**Environment variables:**

```
RAW_BUCKET_NAME=crm-leads-raw
RAW_PREFIX=source/
ENRICHED_PREFIX=enriched/
PUBLIC_LOOKUP_BASE=https://dea-lead-owner.s3.us-east-1.amazonaws.com/
SLACK_WEBHOOK_URL=<your-slack-url>
```

**High-Level Pseudocode:**

```python
def handler(event):
    lead_id = parse_sqs_event(event)
    crm_data = load_raw_lead_from_s3(lead_id)
    lookup = fetch_public_lookup(lead_id)
    enriched = merge(crm_data, lookup)
    write_enriched_to_s3(enriched)
    post_to_slack(enriched)
```

---

# 🛡️ **Error Handling & Monitoring**

### SQS Built-In Retries

Messages failing Lambda #2 are retried automatically up to `maxReceiveCount`.

### Dead-Letter Queue (DLQ)

Failed messages move to a DLQ for later investigation or replay.

### CloudWatch Alarm

SNS alert triggers when DLQ message count ≥ 1.

### CloudWatch Logs

Every Lambda execution logs:

* Incoming event
* Processing steps
* Errors & exceptions

---

# 🔐 **IAM Roles & Security**

Included IAM permissions:

* Lambda read/write to the raw bucket
* Lambda write to the enriched bucket
* Lambda GET access to the public lookup bucket
* Lambda access to SQS (send, receive, delete)
* API Gateway → Lambda invoke permission

(Optional in repo: sanitized IAM JSON snippets)

---

# 🧪 **Testing & Validation**

### Postman used to simulate webhook requests

### Real CRM events processed end-to-end

### Verified:

* Raw event written to S3
* Delay queue applied 600-second delay
* Enriched file created
* Slack notification delivered
* No unexpected DLQ entries
* Lambda #2 rollback + redeploy validated

---

# 🔭 **Future Enhancements**

* Signature validation using Close’s signing key
* Idempotency tokens to prevent duplicate event processing
* Athena table over enriched data for reporting
* EventBridge Archive for replayability
* Tagging, metrics, log standardization

---