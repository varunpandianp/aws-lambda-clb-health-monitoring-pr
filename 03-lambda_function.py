
import boto3

# --------------------------------------------------
# AWS CONFIGURATION
# --------------------------------------------------

REGION = "us-west-2"

# Replace with your actual Classic Load Balancer name
LOAD_BALANCER_NAME = "YOUR-ACTUAL-CLB-NAME"

SNS_TOPIC_ARN = (
    "arn:aws:sns:us-west-2:609103576794:"
    "skoda-autoscalaing-practicals-01"
)

DYNAMODB_TABLE = "CLB-Monitor-State"

# --------------------------------------------------
# INITIALIZE AWS CLIENTS
# --------------------------------------------------

elb = boto3.client("elb", region_name=REGION)

sns = boto3.client("sns", region_name=REGION)

dynamodb = boto3.resource(
    "dynamodb",
    region_name=REGION
)

table = dynamodb.Table(DYNAMODB_TABLE)


# --------------------------------------------------
# LAMBDA HANDLER
# --------------------------------------------------

def lambda_handler(event, context):

    # STEP 1: GET CLASSIC LOAD BALANCER HEALTH

    response = elb.describe_instance_health(
        LoadBalancerName=LOAD_BALANCER_NAME
    )

    instances = response["InstanceStates"]

    # STEP 2: COUNT HEALTHY INSTANCES

    total_instances = len(instances)

    healthy_count = sum(
        1
        for instance in instances
        if instance["State"] == "InService"
    )

    # STEP 3: DETERMINE CURRENT STATUS

    if total_instances > 0 and healthy_count > 0:
        current_status = "UP"
    else:
        current_status = "DOWN"

    print(f"Total instances: {total_instances}")
    print(f"Healthy instances: {healthy_count}")
    print(f"Current status: {current_status}")

    # STEP 4: GET PREVIOUS STATUS FROM DYNAMODB

    result = table.get_item(
        Key={
            "MonitorName": "CLB"
        }
    )

    previous_status = result.get(
        "Item", {}
    ).get("Status")

    print(f"Previous status: {previous_status}")

    # STEP 5: CHECK WHETHER STATUS HAS CHANGED

    if current_status != previous_status:

        # STEP 6: PREPARE NOTIFICATION

        if current_status == "DOWN":

            subject = "ALERT: CLB DOWN"

            message = f"""
Classic Load Balancer: {LOAD_BALANCER_NAME}

ALERT: Load Balancer is DOWN.

No healthy registered instances available.

Total instances: {total_instances}
Healthy instances: {healthy_count}

Please investigate immediately.
"""

        else:

            subject = "RECOVERY: CLB UP"

            message = f"""
Classic Load Balancer: {LOAD_BALANCER_NAME}

RECOVERY: Load Balancer is UP.

Load Balancer has recovered successfully.

Total instances: {total_instances}
Healthy instances: {healthy_count}

Application is healthy again.
"""

        # STEP 7: SEND SNS EMAIL NOTIFICATION

        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=subject,
            Message=message
        )

        print(f"SNS notification sent: {current_status}")

        # STEP 8: UPDATE DYNAMODB STATUS

        table.put_item(
            Item={
                "MonitorName": "CLB",
                "Status": current_status
            }
        )

        print(f"DynamoDB updated: {current_status}")

    else:

        print("No status change. No email required.")

    # STEP 9: RETURN EXECUTION RESULT

    return {
        "statusCode": 200,
        "status": current_status,
        "total_instances": total_instances,
        "healthy_instances": healthy_count
    }
