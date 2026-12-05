# AWS Hands-On Practical: Classic Load Balancer Health Monitoring with Lambda, SNS, EventBridge Scheduler and DynamoDB

## 1. Practical Overview

### Objective

Build an automated AWS monitoring solution that checks the health of instances registered with an AWS Classic Load Balancer (CLB).

The solution should:

- Check registered EC2 instance health every minute.
- Detect when all registered instances become unhealthy.
- Send an email notification when the load balancer goes DOWN.
- Detect when the load balancer recovers.
- Send a recovery email when the load balancer comes UP.
- Avoid sending repeated emails when the status has not changed.

### AWS Services Used

| AWS Service | Purpose |
|---|---|
| Classic Load Balancer | Distributes application traffic across EC2 instances |
| AWS Lambda | Executes the health-check Python code |
| Amazon EventBridge Scheduler | Triggers Lambda every minute |
| Amazon SNS | Sends email notifications |
| Amazon DynamoDB | Stores the previous health status |
| AWS IAM | Controls permissions between services |
| Amazon CloudWatch | Stores Lambda execution logs and metrics |

## 2. Architecture

```text
              EventBridge Scheduler
                   Every 1 Minute
                         |
                         v
                  AWS Lambda
                  lb-sns-trigger
                         |
                         v
              Classic Load Balancer
                describe_instance_health
                         |
                         v
                Check EC2 Instances
                         |
              +----------+----------+
              |                     |
          Healthy                 Unhealthy
              |                     |
              +----------+----------+
                         |
                         v
                 Determine Status
                    UP / DOWN
                         |
                         v
                  DynamoDB Table
                 CLB-Monitor-State
                         |
                  Compare Previous
                       Status
                         |
                Is Status Changed?
                   /         \
                 Yes          No
                  |            |
                  v            v
              Publish SNS    No Email
                  |
                  v
             Email Notification
              DOWN / RECOVERY
```

## 3. Practical Configuration

### AWS Environment

| Configuration | Value |
|---|---|
| Region | `us-west-2` |
| AWS Account ID | `609103576794` |
| Lambda function | `lb-sns-trigger` |
| Lambda execution role | `lb-sns-trigger` |
| EventBridge schedule | `lb-sns-lambda` |
| DynamoDB table | `CLB-Monitor-State` |
| DynamoDB partition key | `MonitorName` |
| SNS topic | `skoda-autoscalaing-practicals-01` |
| Schedule frequency | Every 1 minute |
| Schedule timezone | `Asia/Calcutta` |

SNS topic ARN:

```text
arn:aws:sns:us-west-2:609103576794:skoda-autoscalaing-practicals-01
```

**Important:** Replace `YOUR-ACTUAL-CLB-NAME` in the Lambda code with the real Classic Load Balancer name from your AWS account. Do not use the Lambda function name as the load balancer name.

## 4. Step 1 — Create an SNS Topic

1. Open the AWS Management Console.
2. Search for **Amazon SNS**.
3. Select Topics.
4. Click Create topic.
5. Choose Standard.
6. Enter the topic name:

```text
skoda-autoscalaing-practicals-01
```

7. Create the topic.
8. Open the topic and copy its ARN.

### Create an email subscription

1. Open the topic.
2. Click Create subscription.
3. Protocol: Email.
4. Endpoint: Your email address.
5. Create subscription.
6. Open your inbox.
7. Click Confirm subscription.

**Important:** SNS cannot send notifications to an email subscription until it is confirmed.

## 5. Step 2 — Create the DynamoDB Table

DynamoDB stores the previous load balancer status. Lambda uses this information to determine whether a DOWN or UP transition has occurred.

1. Open Amazon DynamoDB.
2. Select Tables.
3. Click Create table.
4. Enter:

```text
Table name: CLB-Monitor-State
Partition key: MonitorName
Partition key type: String
```

5. Choose On-demand capacity.
6. Create the table.

### Understand the DynamoDB item

Example item:

```json
{
  "MonitorName": "CLB",
  "Status": "UP"
}
```

When the load balancer becomes unhealthy, Lambda updates the status to:

```json
{
  "MonitorName": "CLB",
  "Status": "DOWN"
}
```

### Why do we need DynamoDB?

Lambda is a stateless compute service. Each invocation does not automatically remember the previous invocation's local variables.

DynamoDB provides persistent state between executions.

Example:

| Invocation | Current status | Previous status | Action |
|---|---|---|---|
| 1 | UP | UP | No email |
| 2 | DOWN | UP | Send DOWN email |
| 3 | DOWN | DOWN | No email |
| 4 | UP | DOWN | Send recovery email |
| 5 | UP | UP | No email |

For this learning practical, initialize the DynamoDB item with `Status = UP` before the first test if the load balancer is healthy. Otherwise, the first invocation may send a recovery notification because no previous status exists.

## 6. Step 3 — Configure IAM Permissions

Lambda needs permission to:

- Write execution logs to CloudWatch.
- Read Classic Load Balancer instance health.
- Publish messages to SNS.
- Read and update the DynamoDB table.

Open IAM → Roles → `lb-sns-trigger`.

Attach the following permissions.

### Policy 1 — CloudWatch Logs

Attach the AWS-managed policy:

```text
AWSLambdaBasicExecutionRole
```

Purpose: Allows Lambda to create log streams and write logs to CloudWatch.

### Policy 2 — Classic Load Balancer Health Check

Create a customer-managed policy:

Policy name:

```text
CLB-Health-Monitor-Policy
```

Policy JSON:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "elasticloadbalancing:DescribeInstanceHealth"
      ],
      "Resource": "*"
    }
  ]
}
```

Purpose: Allows Lambda to retrieve the health status of instances registered with the Classic Load Balancer.

### Policy 3 — SNS Publish Permission

Create a customer-managed policy:

Policy name:

```text
CLB-SNS-Publish-Policy
```

Policy JSON:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:us-west-2:609103576794:skoda-autoscalaing-practicals-01"
    }
  ]
}
```

Purpose: Allows Lambda to publish notifications to the selected SNS topic.

### Policy 4 — DynamoDB Permission

Create a customer-managed policy:

Policy name:

```text
CLB-Monitor-DynamoDB-Policy
```

Policy JSON:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowCLBMonitorDynamoDBAccess",
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem"
      ],
      "Resource": "arn:aws:dynamodb:us-west-2:609103576794:table/CLB-Monitor-State"
    }
  ]
}
```

Purpose:

- `dynamodb:GetItem`: Reads the previous health status.
- `dynamodb:PutItem`: Writes the new health status.

### Final Lambda execution role

The role `lb-sns-trigger` should have:

1. `AWSLambdaBasicExecutionRole`
2. `CLB-Health-Monitor-Policy`
3. `CLB-SNS-Publish-Policy`
4. `CLB-Monitor-DynamoDB-Policy`

**Important:** EventBridge Scheduler uses a separate execution role to invoke Lambda. Do not confuse that role with the Lambda execution role.

## 7. Step 4 — Create the Lambda Function

1. Open AWS Lambda.
2. Click Create function.
3. Choose Author from scratch.
4. Function name:

```text
lb-sns-trigger
```

5. Runtime: Python 3.x.
6. Select the existing execution role:

```text
lb-sns-trigger
```

7. Create the function.

### Lambda Python Code

Replace the CLB name placeholder before deploying.

```python
import boto3

region = "us-west-2"

# Replace with your actual Classic Load Balancer name
load_balancer_name = "YOUR-ACTUAL-CLB-NAME"

sns_topic_arn = (
    "arn:aws:sns:us-west-2:609103576794:"
    "skoda-autoscalaing-practicals-01"
)

# AWS clients
elb = boto3.client("elb", region_name=region)
sns = boto3.client("sns", region_name=region)
dynamodb = boto3.resource("dynamodb", region_name=region)

table = dynamodb.Table("CLB-Monitor-State")


def lambda_handler(event, context):

    # Step 1: Get Classic Load Balancer instance health
    response = elb.describe_instance_health(
        LoadBalancerName=load_balancer_name
    )

    instances = response["InstanceStates"]

    # Step 2: Count healthy instances
    total_instances = len(instances)

    healthy_count = sum(
        1 for instance in instances
        if instance["State"] == "InService"
    )

    # Step 3: Determine current status
    current_status = (
        "UP"
        if total_instances > 0 and healthy_count > 0
        else "DOWN"
    )

    print(f"Total instances: {total_instances}")
    print(f"Healthy instances: {healthy_count}")
    print(f"Current status: {current_status}")

    # Step 4: Get previous status from DynamoDB
    result = table.get_item(
        Key={"MonitorName": "CLB"}
    )

    previous_status = result.get(
        "Item", {}
    ).get("Status")

    print(f"Previous status: {previous_status}")

    # Step 5: Send notification only when status changes
    if current_status != previous_status:

        if current_status == "DOWN":

            subject = "ALERT: CLB DOWN"

            message = f"""
Classic Load Balancer: {load_balancer_name}

No healthy registered instances available.

Total instances: {total_instances}
Healthy instances: {healthy_count}

Please investigate immediately.
"""

        else:

            subject = "RECOVERY: CLB UP"

            message = f"""
Classic Load Balancer: {load_balancer_name}

Load Balancer has recovered successfully!

Total instances: {total_instances}
Healthy instances: {healthy_count}

Application is healthy again.
"""

        # Step 6: Publish SNS notification
        sns.publish(
            TopicArn=sns_topic_arn,
            Subject=subject,
            Message=message
        )

        # Step 7: Save current status
        table.put_item(
            Item={
                "MonitorName": "CLB",
                "Status": current_status
            }
        )

        print(f"Notification sent: {current_status}")

    else:

        print("No status change. No email required.")

    return {
        "statusCode": 200,
        "status": current_status,
        "total_instances": total_instances,
        "healthy_instances": healthy_count
    }
```

### Understand the important boto3 API

This practical uses:

```python
elb = boto3.client("elb")
```

And:

```python
elb.describe_instance_health(
    LoadBalancerName=load_balancer_name
)
```

This is the Classic Load Balancer API.

Do not confuse it with the Application Load Balancer API:

```python
elbv2.describe_target_health()
```

That API is used for target groups associated with Application Load Balancers and Network Load Balancers.

## 8. Step 5 — Create EventBridge Scheduler

EventBridge Scheduler invokes the Lambda function automatically every minute.

1. Open Amazon EventBridge.
2. Select Scheduler.
3. Click Create schedule.
4. Schedule name:

```text
lb-sns-lambda
```

5. Choose recurring schedule.
6. Select rate-based schedule.
7. Enter:

```text
rate(1 minute)
```

8. Select timezone:

```text
Asia/Calcutta
```

9. Flexible time window: Off.
10. Select AWS Lambda as the target.
11. Choose:

```text
lb-sns-trigger
```

12. Configure the schedule execution role with permission to invoke this Lambda function.
13. Create the schedule.

### Important distinction

There are two different IAM roles:

| IAM role | Responsibility |
|---|---|
| Lambda execution role | Allows Lambda to access ELB, SNS, DynamoDB and CloudWatch Logs |
| EventBridge Scheduler execution role | Allows Scheduler to invoke Lambda |

Enable the schedule and verify its target is the correct Lambda function.

## 9. Step 6 — Test the Practical

### Test 1: Healthy / UP state

1. Ensure your EC2 web server is running.
2. Ensure the instance is registered with the Classic Load Balancer.
3. Wait for the CLB instance state to become `InService`.
4. Check the DynamoDB item:

```json
{
  "MonitorName": "CLB",
  "Status": "UP"
}
```

5. Invoke Lambda manually or wait for EventBridge Scheduler.

Expected Lambda log pattern:

```text
Total instances: 1
Healthy instances: 1
Current status: UP
Previous status: UP
No status change. No email required.
```

### Test 2: Stop the web server — DOWN state

Connect to the EC2 instance.

For Amazon Linux with Apache:

```bash
sudo systemctl stop httpd
```

For Nginx:

```bash
sudo systemctl stop nginx
```

Wait until the Classic Load Balancer health check identifies the instance as unhealthy.

Then wait for the next scheduled Lambda invocation.

Expected behavior:

- Lambda detects zero healthy instances.
- Current status becomes `DOWN`.
- DynamoDB is updated to `DOWN`.
- SNS publishes a DOWN notification.
- You receive an email.

Example log pattern:

```text
Total instances: 1
Healthy instances: 0
Current status: DOWN
Previous status: UP
Notification sent: DOWN
```

Example email subject:

```text
ALERT: CLB DOWN
```

### Test 3: Restart the web server — Recovery / UP state

For Apache:

```bash
sudo systemctl start httpd
```

For Nginx:

```bash
sudo systemctl start nginx
```

Wait until the CLB health status changes to `InService`.

Then wait for the next scheduled Lambda invocation.

Expected behavior:

- Lambda detects a healthy instance.
- Current status becomes `UP`.
- Previous status is `DOWN`.
- SNS publishes a recovery notification.
- DynamoDB is updated to `UP`.

Example log pattern:

```text
Total instances: 1
Healthy instances: 1
Current status: UP
Previous status: DOWN
Notification sent: UP
```

Example email subject:

```text
RECOVERY: CLB UP
```

### Test 4: Confirm duplicate notifications are suppressed

Leave the web server running and allow multiple scheduled invocations.

Expected behavior:

```text
No status change. No email required.
```

The system should not send an email every minute if the status remains unchanged.

## 10. Step 7 — Verify CloudWatch Logs and Metrics

### CloudWatch Logs

1. Open CloudWatch.
2. Select Log groups.
3. Open:

```text
/aws/lambda/lb-sns-trigger
```

4. Open the latest log stream.
5. Verify the health-check output and status transition messages.

### CloudWatch Metrics

Open:

```text
CloudWatch → Metrics → Lambda → By function name
```

Select:

```text
lb-sns-trigger
```

Check:

- Invocations
- Errors
- Duration
- Throttles

### Previously observed successful metrics

The successful Lambda metrics observed during this practical were:

| Metric | Observed result |
|---|---:|
| Invocations | 15 |
| Errors | 0 |
| Success rate | 100% |
| Duration | Approximately 57–336 ms |
| Throttles | 0 |

These are the previously observed results, not guaranteed results for future executions.

**Important:** Invocation metrics prove that Lambda executed. To confirm EventBridge Scheduler is the trigger, also verify the schedule is enabled, the target is correct, and CloudWatch log timestamps align with the schedule.

## 11. Troubleshooting

### Issue 1: DynamoDB AccessDeniedException

Example:

```text
AccessDeniedException:
not authorized to perform dynamodb:GetItem
```

Cause:

Lambda execution role does not have permission to read the DynamoDB table.

Solution:

Attach `CLB-Monitor-DynamoDB-Policy` to the Lambda execution role.

Verify:

```text
Role: lb-sns-trigger
Table: CLB-Monitor-State
Actions: dynamodb:GetItem, dynamodb:PutItem
```

### Issue 2: Lambda cannot describe CLB health

Possible error:

```text
AccessDenied
```

Cause:

Missing `elasticloadbalancing:DescribeInstanceHealth` permission.

Solution:

Attach `CLB-Health-Monitor-Policy`.

Also verify the actual CLB name and AWS region.

### Issue 3: Email not received

Check:

1. SNS email subscription is confirmed.
2. Lambda has `sns:Publish` permission.
3. SNS topic ARN is correct.
4. Lambda log shows successful notification publishing.
5. Check spam or junk folders.

### Issue 4: Recovery email not received

Possible causes:

- The original code only sent DOWN alerts.
- The web server restarted, but the CLB had not yet marked the instance `InService`.
- DynamoDB still contains the previous state.
- The recovery code is not deployed.
- Lambda lacks DynamoDB or SNS permissions.

Verify the current and previous statuses in the Lambda logs and DynamoDB table.

### Issue 5: CloudWatch log group does not exist

Check whether the Lambda execution role has:

```text
AWSLambdaBasicExecutionRole
```

Run a test invocation and check CloudWatch Logs again.

### Issue 6: Lambda does not run every minute

Verify:

- EventBridge schedule is enabled.
- Schedule expression is `rate(1 minute)`.
- Target Lambda is `lb-sns-trigger`.
- Scheduler execution role allows `lambda:InvokeFunction`.
- Schedule and Lambda are configured in the intended region.

## 12. Important Concepts Learned

### Why Lambda?

Lambda executes the health-check code without requiring a continuously running monitoring server.

### Why EventBridge Scheduler?

It triggers Lambda automatically at a fixed interval.

### Why SNS?

SNS distributes email notifications when the load balancer status changes.

### Why DynamoDB?

Lambda does not retain ordinary in-memory state between invocations. DynamoDB remembers the previous status so the code can detect transitions and suppress duplicate notifications.

### Why IAM roles?

IAM roles allow AWS services to access other AWS services securely without hardcoding access keys in the code.

### Why CloudWatch?

CloudWatch provides execution logs and Lambda metrics for troubleshooting and monitoring.

## 13. Production Considerations

This is a learning implementation. Before using it in production:

- Consider multiple healthy-instance thresholds instead of checking whether at least one instance is healthy.
- Add exception handling for AWS API failures.
- Avoid interpreting API errors as a genuine DOWN state.
- Consider DynamoDB conditional writes to prevent duplicate notifications when Lambda executions overlap.
- Configure Lambda timeout and EventBridge retry/dead-letter handling appropriately.
- Consider CloudWatch alarms for monitoring failures of the monitoring function itself.
- Use least-privilege IAM permissions.
- Consider SNS message formatting and escalation requirements.

The current code treats the CLB as UP if at least one registered instance is `InService`. A production health policy may require a different threshold.

## 14. Practical Completion Checklist

- [ ] SNS topic created.
- [ ] SNS email subscription confirmed.
- [ ] DynamoDB table created.
- [ ] DynamoDB initial status configured.
- [ ] Lambda function created.
- [ ] Lambda execution role configured.
- [ ] CLB health-check permission attached.
- [ ] SNS publish permission attached.
- [ ] DynamoDB read/write permission attached.
- [ ] Lambda code deployed with the correct CLB name.
- [ ] EventBridge Scheduler created.
- [ ] Scheduler execution role configured.
- [ ] Healthy state tested.
- [ ] DOWN email received.
- [ ] Recovery email received.
- [ ] Duplicate notifications suppressed.
- [ ] CloudWatch logs verified.
- [ ] Lambda metrics verified.

## 15. Final Result

Successfully implemented a scheduled AWS Classic Load Balancer monitoring solution using:

- AWS Lambda for health-check execution.
- EventBridge Scheduler for periodic invocation.
- SNS for DOWN and recovery email notifications.
- DynamoDB for persistent status tracking.
- IAM for secure service-to-service permissions.
- CloudWatch for logs and execution metrics.

**Practical outcome:** The monitoring system detects a CLB health-state transition and sends an email notification only when the state changes from UP to DOWN or DOWN to UP.