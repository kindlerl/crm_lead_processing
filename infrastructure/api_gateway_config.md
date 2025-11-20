# API Gateway Config
Name: **crm-lead-webhook-api**

| Setting | Value |  
| --- | --- |
| Resource | /crm |
| Method | POST |
| Integration Type | Lambda Proxy |
| Stage | prod |
  
 
URL: https://{random_key}.execute-api.{aws_region}.amazonaws.com/prod/crm

## How to test via Postman
Change the protocol to **POST**  
Use the URL above and add the following 2 items to the standard headers
* Close-Sig-Hash: test-value
* Close-Sig-Timestamp: 1234567890

In the **Body** tab, select the **raw** radio button and paste the following JSON as the body.

```JSON
{
  "subscription_id": "bushws_1Lr0Le65QWDreQtJNiuUAr",
 
  "event": {
    "id": "ev_70750rgrOVLfmED9y7ExRy",
     "date_created": "2025-09-04T07:27:17.674000",
     "date_updated": "2025-09-04T07:27:17.674000",
     "organization_id": "orga_rq7EW7TTwnrAshSzIQ49jJUWzDxtTQUBBrA4VoRWElD",
     "user_id": "user_RoWq89U2oZOlTTfJScR9pTREnX3AAeNdKnw4YOOcYwG",
     "request_id": "req_6wqaiW5aRzHH0U8jAg8jJI",
     "api_key_id": null,
     "oauth_client_id": "oa2client_0RZ3Soibz8n7hqA2D6bmlV",
     "oauth_scope": "all.full_access offline_access",
     "object_type": "lead",
     "object_id": "lead_Q6uqUbqVS4NYyHGJnfxpfNKpZ0roxEDCdD9oIAaMJ4z",
     "lead_id": "lead_TEST123XYZ",
     "action": "created",
     "changed_fields": [],
     "meta": {"request_path": "/api/v1/lead/",
     "request_method": "POST"},
     "data": {"date_updated": "2025-09-04T07:27:17.672000+00:00",
     "addresses": [],
     "organization_id": "orga_rq7EW7TTwnrAshSzIQ49jJUWzDxtTQUBBrA4VoRWElD",
     "updated_by": "user_RoWq89U2oZOlTTfJScR9pTREnX3AAeNdKnw4YOOcYwG",
     "display_name": "Adam Capozzoli",
     "updated_by_name": "Christopher Garzon",
     "contact_ids": ["cont_VFH15IJgy9GxEvRNK3VcuZnxR24hb4PJo0COMVKdZ0Q"],
     "id": "lead_Q6uqUbqVS4NYyHGJnfxpfNKpZ0roxEDCdD9oIAaMJ4z",
     "name": "",
     "created_by_name": "Christopher Garzon",
     "created_by": "user_RoWq89U2oZOlTTfJScR9pTREnX3AAeNdKnw4YOOcYwG",
     "url": null,
     "date_created": "2025-09-04T07:27:17.642000+00:00",
     "status_label": "Potential",
     "description": "",
     "status_id": "stat_w883GIAbRCWhns1gvURwAaImLfsmA4SwN5HYLsToMOY",
     "custom.cf_am3UgCUhyM5iNDtAPL84enDjUrZx1JsyVZ9uD9TbYwG": "YT DE ACADEMY Direct VSL",
     "custom.cf_DeLLGkRULjyldwA4CA5umg5YrhOT6y0Ex44eycTadS2": "13386968",
     "custom.cf_7ZWtXzOYPfLduhXb8fCM0m6L2KawUuubVHq12dKgvI9": "_______________________",
     "custom.cf_jr2d8YqWeVF2GF8UqYTLjnOhCF9N61vUOnTTHrwPcPz": "62330063",
     "custom.cf_rCyWUZqqs1zp8gS8fk5GTPFgzLBCt6WQhmrSn9tnJMo": "Arizona"},
     "previous_data": {}
    }
}

```
Change the value of **lead_id** to whatever value you want, then click on the **Send** button to submit the POST request.  If it is successful, you should get the following response.

```JSON
{
    "message": "Lead event received"
}
```
Once the message is POSTed, check the S3 bucket (crm-leads-raw/source) to confirm the POST was received and saved in the bucket properly.  This will create an event notification to send to the SQS Delay Queue where it will wait for 10 minutes before it continues on to our second Lambda script to perform the lookup and save an enriched file with the CRM details.

