# AWS Classic Load Balancer Health Monitoring using Lambda, SNS, EventBridge and DynamoDB

## Project Overview

This hands-on AWS project implements automated health monitoring for an AWS Classic Load Balancer (CLB).

AWS EventBridge Scheduler invokes an AWS Lambda function every minute. Lambda checks the health of EC2 instances registered with the Classic Load Balancer.

When the load balancer changes its health status:

- **DOWN:** SNS sends an alert email.
- **UP:** SNS sends a recovery email.
- **No status change:** No duplicate email is sent.

DynamoDB stores the previous health status to detect state changes between Lambda executions.

## Architecture

```text
EventBridge Scheduler
    |
    | Every 1 minute
    v
AWS Lambda
    |
    v
Classic Load Balancer
    |
    v
Check EC2 Instance Health
    |
    v
Compare Current Status
with Previous DynamoDB Status
    |
    +----------------------+
    |                      |
  Changed              Unchanged
    |                      |
    v                      v
Publish SNS             No Email
    |
    v
Email Notification
(DOWN / RECOVERY)
    |
    v
Update DynamoDB
```

## AWS Services

| Service | Usage |
|---|---|
| EC2 | Application/web server |
| Classic Load Balancer | Distributes traffic and performs health checks |
| Lambda | Executes Python health-check code |
| EventBridge Scheduler | Invokes Lambda every minute |
| SNS | Sends email alerts |
| DynamoDB | Stores previous health status |
| IAM | Controls service permissions |
| CloudWatch | Logs and Lambda metrics |

## Configuration

| Resource | Name |
|---|---|
| AWS Region | `us-west-2` |
| Lambda | `lb-sns-trigger` |
| Lambda IAM Role | `lb-sns-trigger` |
| EventBridge Schedule | `lb-sns-lambda` |
| DynamoDB Table | `CLB-Monitor-State` |
| DynamoDB Partition Key | `MonitorName` |
| SNS Topic | `skoda-autoscalaing-practicals-01` |
| Schedule | `rate(1 minute)` |

SNS Topic ARN:

```text
arn:aws:sns:us-west-2:609103576794:skoda-autoscalaing-practicals-01
```

**Note:** Update the Lambda code with your actual Classic Load Balancer name.

## IAM Permissions

The Lambda execution role requires:

1. `AWSLambdaBasicExecutionRole`
2. `elasticloadbalancing:DescribeInstanceHealth`
3. `sns:Publish` on the configured SNS topic.
4. `dynamodb:GetItem` on `CLB-Monitor-State`.
5. `dynamodb:PutItem` on `CLB-Monitor-State`.

EventBridge Scheduler requires a separate execution role with permission to invoke the Lambda function.

## Hands-On Implementation

1. Create an SNS topic.
2. Subscribe and confirm an email address.
3. Create the DynamoDB table `CLB-Monitor-State`.
4. Create the required IAM policies.
5. Create the Lambda function `lb-sns-trigger`.
6. Deploy the Python code using boto3.
7. Configure the actual Classic Load Balancer name.
8. Create EventBridge Scheduler `lb-sns-lambda`.
9. Set the schedule to `rate(1 minute)`.
10. Test the DOWN and UP scenarios.
11. Verify email notifications.
12. Verify CloudWatch logs and metrics.

## Testing Scenarios

### Scenario 1: Healthy State

Expected status:

```text
UP
```

The Lambda function detects healthy instances.

### Scenario 2: Stop the Web Server

For Apache:

```bash
sudo systemctl stop httpd
```

For Nginx:

```bash
sudo systemctl stop nginx
```

Wait for the CLB health check to identify the instance as unhealthy.

Expected notification:

```text
ALERT: CLB DOWN
```

### Scenario 3: Restart the Web Server

For Apache:

```bash
sudo systemctl start httpd
```

For Nginx:

```bash
sudo systemctl start nginx
```

Wait until the CLB instance state becomes `InService`.

Expected notification:

```text
RECOVERY: CLB UP
```

### Scenario 4: No Status Change

When the health status remains the same, Lambda should not send repeated email notifications.

## Successful Execution Results

Previously observed Lambda metrics:

| Metric | Result |
|---|---:|
| Invocations | 15 |
| Errors | 0 |
| Success rate | 100% |
| Duration | Approximately 57–336 ms |
| Throttles | 0 |

The Classic Load Balancer health-check output also successfully showed:

```text
Total instances: 1
Healthy instances: 1
```

A DOWN notification was successfully received during the earlier test. The recovery-notification logic was subsequently added using DynamoDB state tracking.

## Key Learnings

- Classic Load Balancer health-check API using boto3.
- Lambda execution and Python automation.
- EventBridge Scheduler and periodic execution.
- SNS email notifications.
- DynamoDB persistent state management.
- IAM roles and least-privilege policies.
- CloudWatch logs and Lambda metrics.
- Health-state transition detection.
- Troubleshooting AWS `AccessDeniedException`.

## Repository Structure

```text
aws-clb-health-monitoring/
│
├── README.md
│
├── practical/
│   └── clb-health-monitoring-hands-on.md
│
└── lambda/
    └── lambda_function.py
```

## Important Notes

- This practical uses the Classic Load Balancer boto3 client: `boto3.client("elb")`.
- Application Load Balancer target health uses a different API: `boto3.client("elbv2")`.
- DynamoDB stores the previous status; it is not installed on the EC2 instance.
- EventBridge Scheduler and Lambda use separate IAM roles.
- The schedule runs every minute, so health detection is not instantaneous.

## Final Outcome

Successfully built an automated AWS monitoring workflow that checks Classic Load Balancer instance health, sends DOWN and recovery email notifications, and uses DynamoDB to avoid repeated notifications when the status remains unchanged.