
import boto3

# AWS Configuration
region = "us-west-2"

load_balancer_name = "YOUR-ACTUAL-CLB-NAME"

sns_topic_arn = "arn:aws:sns:us-west-2:609103576794:skoda-autoscalaing-practicals-01"

# Initialize AWS clients
elb = boto3.client("elb", region_name=region)
sns = boto3.client("sns", region_name=region)


def lambda_handler(event, context):

    # Check Classic Load Balancer instance health
    response = elb.describe_instance_health(
        LoadBalancerName=load_balancer_name
    )

    instances = response["InstanceStates"]

    total_instances = len(instances)

    healthy_count = sum(
        1 for instance in instances
        if instance["State"] == "InService"
    )

    print(f"Total instances: {total_instances}")
    print(f"Healthy instances: {healthy_count}")

    # Check whether load balancer is DOWN
    if total_instances == 0 or healthy_count == 0:

        subject = "ALERT: Load Balancer DOWN"

        message = f"""
Classic Load Balancer: {load_balancer_name}

ALERT: Load Balancer is DOWN.

No healthy registered instances available.

Total instances: {total_instances}
Healthy instances: {healthy_count}

Please investigate immediately.
"""

        # Send SNS notification
        sns.publish(
            TopicArn=sns_topic_arn,
            Subject=subject,
            Message=message
        )

        print("SNS alert notification sent!")

    else:

        print("Load Balancer is healthy.")
        print("No notification required.")

    return {
        "statusCode": 200,
        "total_instances": total_instances,
        "healthy_instances": healthy_count
    }
