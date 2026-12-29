# Optional AWS CloudWatch deployment

No AWS resources are created by the local lab. This optional guide creates a CloudWatch log group, custom metric filters, alarms, and a dashboard in your own AWS account. These services and EC2 can incur charges even for small experiments. Check current pricing, review budgets and permissions, and delete resources when finished. Do not use employer credentials. Do not proceed until you understand what will be billed.

## 1. Configure access and create resources

Install AWS CLI v2 and authenticate using your own account's approved method, preferably short-lived credentials. Use an identity authorized to create the CloudFormation and CloudWatch resources; avoid root credentials. Check your identity before deployment:

```sh
aws sts get-caller-identity
export AWS_REGION=us-east-1
aws cloudformation validate-template --template-body file://aws/cloudwatch.json --region "$AWS_REGION"
```

Inspect `aws/cloudwatch.json` before deploying. The template creates no compute instances, network resources, IAM roles or notifications. It retains logs for seven days. Custom metrics include Requests, Failures, LatencyMs, and DatabaseLatencyMs. Alarms evaluate a one-minute period, at least five 5xx responses or P95 latency of at least 400 ms; missing data is treated as not breaching, which does not prove availability.

```sh
aws cloudformation deploy --stack-name inventory-reliability-lab \
  --template-file aws/cloudwatch.json --region "$AWS_REGION"
```

## 2. Send fresh synthetic telemetry

The collector uses AWS CLI rather than embedding credentials. The receiving log group must exist, and your identity must be allowed to create a log stream and put events into that group. Each upload creates a new stream and uploads one run only. Do not repeat a run upload, since duplicates increase counts.

Start the local API (see README) and generate new events; archived examples are deliberately rejected by the uploader.

```sh
RUN_ID="cloud-$(date +%s)"
python3 -m scripts.run_scenarios --mode dependency --count 120 --rate 4 --run-id "$RUN_ID"
python3 -m scripts.publish_cloudwatch --run-prefix "$RUN_ID" \
  --log-group /portfolio/inventory-reliability-lab/inventory --region "$AWS_REGION"
```

The last command is dry-run only. Add `--execute` to the same command to send data. For latency, repeat with a **new** RUN_ID and `--mode latency`. For recovery, use another unique RUN_ID, `--mode normal`, and upload its logs. Wait for CloudWatch metrics to appear. Alarm state depends on aggregation windows; no alarm activation is guaranteed.

Open CloudWatch → Logs → Log groups, then the group and stream. Use Logs Insights:

```
fields @timestamp, run_id, trace_id, event, status, latency_ms, db_ms, error_type
| filter event = "request"
| stats count() as requests, pct(latency_ms, 95) as p95_ms by bin(1m), scenario
```

For failed traces:

```
fields @timestamp, run_id, trace_id, status, error_type
| filter event = "request" and status >= 500
| sort @timestamp desc
| limit 50
```

Open the dashboard named inventory-reliability-lab and the stack's two alarms; capture actual screenshots. CloudWatch may estimate percentiles differently than the nearest-rank local report.

## 3. Optional EC2 host (separate exercise)

EC2 is **not** created automatically. If you want actual cloud hosting practice, launch a small Linux instance in your own account, with a supported Docker environment and a private access method (e.g. Systems Manager Session Manager if configured). Avoid opening the API, database, or Splunk to the public internet. If you use SSH, restrict port 22 to your own IP and forward the API port over SSH; never create a blanket internet ingress rule. The Compose stack binds the API to the instance's loopback interface, leaves PostgreSQL private, and does not require any inbound API port.

Transfer this repository to the instance using your authorized access method, install Docker and Compose, and follow the same Compose commands and scenario driver on the instance. Use an appropriate EC2 instance role for CloudWatch upload instead of copying credentials to the machine. In the EC2 console, inspect CPUUtilization and status checks for the host. The lab's request surge is intentionally bounded and may not cause a measurable CPU spike. The optional EC2 exercise is not a production deployment and has not been executed here.

## 4. Cleanup

Download evidence you want to keep first. Stop the local services. Delete only the lab stack and verify deletion:

```sh
aws cloudformation delete-stack --stack-name inventory-reliability-lab --region "$AWS_REGION"
aws cloudformation wait stack-delete-complete --stack-name inventory-reliability-lab --region "$AWS_REGION"
```

Terminate any separately created EC2 instance and remove its unused volumes, IPs and other related resources as appropriate. Check billing and the CloudWatch console for leftover resources. Historical custom metric data may remain visible under CloudWatch's retention behavior.

References: [CloudWatch metric filters](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-logs-metricfilter.html), [PutLogEvents CLI](https://docs.aws.amazon.com/cli/latest/reference/logs/put-log-events.html), [CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/), [EC2 pricing](https://aws.amazon.com/ec2/pricing/).
