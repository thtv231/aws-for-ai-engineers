"""Writes the Brief v1 templates of chapters 3-5 from one set of pieces, so the app code inside them is always labs/v1.

    python labs/make_templates.py        # rewrites the .yaml files below; commit them

Each chapter's template is the previous one plus what that chapter adds:
    ch03-template/brief-v1.yaml          instance + role + no-inbound security group
    ch04-observe/brief-v1-observe.yaml   + CloudWatch agent ships app.log, 5xx metric filter, alarm -> SNS
    ch05-private/brief-v1-private.yaml   ch03 moved into a private subnet: no internet route, S3 gateway endpoint,
                                         Systems Manager interface endpoints, data in S3, API key from Parameter Store
tests/test_v1.py checks that the embedded code matches labs/v1.
"""
from pathlib import Path

LABS = Path(__file__).resolve().parent


def code(name, indent=10):
    pad = " " * indent
    return "\n".join(pad + line if line else "" for line in (LABS / "v1" / name).read_text(encoding="utf-8").splitlines())


HEADER = {
    "ch03": """Description: >-
  Brief v1 (lesson 3.5): one EC2 instance running the whole app, written as a template.
  Same pieces as labs/ch02-ec2, but CloudFormation creates, changes and deletes them together.
  No SSH key, no inbound port: reach it with labs/ch02-ec2/run.ps1 (Systems Manager).
""",
    "ch04": """Description: >-
  Brief v1 + observability (lesson 4.2): the chapter 3 template, plus the CloudWatch agent shipping
  /var/log/brief/app.log to a log group, a metric filter counting 5xx answers, and an alarm that
  notifies an SNS topic (and your email, if you pass one and confirm the subscription).
""",
    "ch05": """Description: >-
  Brief v1, locked down (lesson 5.7): the chapter 3 instance in a private subnet with no route to the internet.
  It reaches S3 through a free gateway endpoint and Systems Manager through interface endpoints, keeps documents
  in S3, and reads its API key from Parameter Store through its role. No access keys anywhere.
""",
}

PARAMS_EXTRA = {
    "ch03": "",
    "ch04": """  AlarmEmail:
    Type: String
    Default: ""
    Description: Optional. AWS emails a confirmation link; alarms reach you only after you click it.
""",
    "ch05": """  ApiKeyParam:
    Type: String
    Default: /brief/api-key
    Description: A SecureString you create first (CloudFormation cannot create SecureStrings); see setup.ps1.
""",
}

CONDITIONS = {"ch03": "", "ch05": "", "ch04": """
Conditions:
  HasEmail: !Not [!Equals [!Ref AlarmEmail, ""]]
"""}

POLICIES = {
    "ch05": "        - arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore\n"
            "      Policies:\n"
            "        - PolicyName: brief-data\n"
            "          PolicyDocument:\n"
            "            Version: \"2012-10-17\"\n"
            "            Statement:\n"
            "              - Effect: Allow\n"
            "                Action: [s3:GetObject, s3:PutObject]\n"
            "                Resource: !Sub \"${Docs.Arn}/*\"\n"
            "              - Effect: Allow\n"
            "                Action: ssm:GetParameter\n"
            "                Resource: !Sub \"arn:aws:ssm:${AWS::Region}:${AWS::AccountId}:parameter${ApiKeyParam}\"\n",
    "ch03": "        - arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore\n",
    "ch04": "        - arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore\n"
            "        - arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy\n",
}

AGENT = {"ch03": "", "ch05": "", "ch04": """          dnf install -y amazon-cloudwatch-agent >/dev/null
          cat > /opt/aws/amazon-cloudwatch-agent/etc/brief.json <<'CW'
          {"logs": {"logs_collected": {"files": {"collect_list": [
            {"file_path": "/var/log/brief/app.log", "log_group_name": "${AppLogs}", "log_stream_name": "{instance_id}"}
          ]}}}}
          CW
          /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a fetch-config -m ec2 -s \\
            -c file:/opt/aws/amazon-cloudwatch-agent/etc/brief.json
"""}

RESOURCES_EXTRA = {"ch03": "", "ch05": """
  Vpc:
    Type: AWS::EC2::VPC
    Properties:
      CidrBlock: 10.0.0.0/16
      EnableDnsSupport: true
      EnableDnsHostnames: true
      Tags: [{Key: Name, Value: !Sub "${AWS::StackName}-vpc"}]

  PrivateSubnet:
    Type: AWS::EC2::Subnet
    Properties:
      VpcId: !Ref Vpc
      CidrBlock: 10.0.1.0/24
      AvailabilityZone: !Select [0, !GetAZs ""]
      Tags: [{Key: Name, Value: !Sub "${AWS::StackName}-private"}]

  PrivateRoutes:
    Type: AWS::EC2::RouteTable
    Properties:
      VpcId: !Ref Vpc

  PrivateRoutesLink:
    Type: AWS::EC2::SubnetRouteTableAssociation
    Properties:
      SubnetId: !Ref PrivateSubnet
      RouteTableId: !Ref PrivateRoutes

  S3Endpoint:
    Type: AWS::EC2::VPCEndpoint
    Properties:
      VpcId: !Ref Vpc
      ServiceName: !Sub "com.amazonaws.${AWS::Region}.s3"
      VpcEndpointType: Gateway
      RouteTableIds: [!Ref PrivateRoutes]

  EndpointSg:
    Type: AWS::EC2::SecurityGroup
    Properties:
      GroupDescription: HTTPS from inside the VPC to the interface endpoints
      VpcId: !Ref Vpc
      SecurityGroupIngress:
        - {IpProtocol: tcp, FromPort: 443, ToPort: 443, CidrIp: 10.0.0.0/16}

  SsmEndpoint:
    Type: AWS::EC2::VPCEndpoint
    Properties:
      VpcId: !Ref Vpc
      ServiceName: !Sub "com.amazonaws.${AWS::Region}.ssm"
      VpcEndpointType: Interface
      PrivateDnsEnabled: true
      SubnetIds: [!Ref PrivateSubnet]
      SecurityGroupIds: [!Ref EndpointSg]

  SsmMessagesEndpoint:
    Type: AWS::EC2::VPCEndpoint
    Properties:
      VpcId: !Ref Vpc
      ServiceName: !Sub "com.amazonaws.${AWS::Region}.ssmmessages"
      VpcEndpointType: Interface
      PrivateDnsEnabled: true
      SubnetIds: [!Ref PrivateSubnet]
      SecurityGroupIds: [!Ref EndpointSg]

  Ec2MessagesEndpoint:
    Type: AWS::EC2::VPCEndpoint
    Properties:
      VpcId: !Ref Vpc
      ServiceName: !Sub "com.amazonaws.${AWS::Region}.ec2messages"
      VpcEndpointType: Interface
      PrivateDnsEnabled: true
      SubnetIds: [!Ref PrivateSubnet]
      SecurityGroupIds: [!Ref EndpointSg]

  Docs:
    Type: AWS::S3::Bucket
    Properties:
      PublicAccessBlockConfiguration:
        BlockPublicAcls: true
        BlockPublicPolicy: true
        IgnorePublicAcls: true
        RestrictPublicBuckets: true
""", "ch04": """
  AppLogs:
    Type: AWS::Logs::LogGroup
    Properties:
      LogGroupName: !Sub "/brief/${AWS::StackName}/app"
      RetentionInDays: 7

  Errors5xx:
    Type: AWS::Logs::MetricFilter
    Properties:
      LogGroupName: !Ref AppLogs
      FilterPattern: "{ $.status >= 500 }"
      MetricTransformations:
        - MetricNamespace: Brief
          MetricName: !Sub "${AWS::StackName}-5xx"
          MetricValue: "1"
          DefaultValue: 0

  Alerts:
    Type: AWS::SNS::Topic

  AlertEmail:
    Type: AWS::SNS::Subscription
    Condition: HasEmail
    Properties:
      TopicArn: !Ref Alerts
      Protocol: email
      Endpoint: !Ref AlarmEmail

  Errors5xxAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      AlarmName: !Sub "${AWS::StackName}-5xx"
      AlarmDescription: Brief answered 5xx at least once in a minute
      Namespace: Brief
      MetricName: !Sub "${AWS::StackName}-5xx"
      Statistic: Sum
      Period: 60
      EvaluationPeriods: 1
      Threshold: 1
      ComparisonOperator: GreaterThanOrEqualToThreshold
      TreatMissingData: notBreaching
      AlarmActions: [!Ref Alerts]
      OKActions: [!Ref Alerts]
"""}

OUTPUTS_EXTRA = {"ch05": """  Bucket:
    Value: !Ref Docs
  RouteTable:
    Value: !Ref PrivateRoutes
""", "ch04": """  LogGroup:
    Value: !Ref AppLogs
  AlarmName:
    Value: !Ref Errors5xxAlarm
""", "ch03": ""}

SG_VPC = {"ch05": "      VpcId: !Ref Vpc\n"}
SERVER_DEPENDS = {"ch05": "    DependsOn: [S3Endpoint, SsmEndpoint, SsmMessagesEndpoint, Ec2MessagesEndpoint, PrivateRoutesLink]\n"}
SERVER_NET = {"ch05": "      SubnetId: !Ref PrivateSubnet\n"}
ENV_EXTRA = {"ch05": "          Environment=BUCKET=${Docs}\n          Environment=API_KEY_PARAM=${ApiKeyParam}\n"}


def template(ch):
    return f"""AWSTemplateFormatVersion: "2010-09-09"
{HEADER[ch]}
Parameters:
  InstanceType:
    Type: String
    Default: t3.micro
    AllowedValues: [t3.micro, t3.small]
  Summarizer:
    Type: String
    Default: extractive
    AllowedValues: [extractive, bedrock]
  ImageId:
    Type: AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>
    Default: /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64
{PARAMS_EXTRA[ch]}{CONDITIONS[ch]}
Resources:
  Role:
    Type: AWS::IAM::Role
    Properties:
      AssumeRolePolicyDocument:
        Version: "2012-10-17"
        Statement:
          - Effect: Allow
            Principal: {{Service: ec2.amazonaws.com}}
            Action: sts:AssumeRole
      ManagedPolicyArns:
{POLICIES[ch]}
  Profile:
    Type: AWS::IAM::InstanceProfile
    Properties:
      Roles: [!Ref Role]

  NoInbound:
    Type: AWS::EC2::SecurityGroup
    Properties:
      GroupDescription: "Brief v1: no inbound rules"
{SG_VPC.get(ch, "")}{RESOURCES_EXTRA[ch]}
  Server:
    Type: AWS::EC2::Instance
{SERVER_DEPENDS.get(ch, "")}    Properties:
      ImageId: !Ref ImageId
      InstanceType: !Ref InstanceType
      IamInstanceProfile: !Ref Profile
      SecurityGroupIds: [!GetAtt NoInbound.GroupId]
{SERVER_NET.get(ch, "")}      MetadataOptions: {{HttpTokens: required}}
      Tags:
        - {{Key: Name, Value: !Sub "${{AWS::StackName}}-v1"}}
        - {{Key: project, Value: brief}}
      UserData:
        Fn::Base64: !Sub |
          #!/bin/bash
          set -e
          mkdir -p /opt/brief /var/log/brief
          cat > /opt/brief/brief_v1.py <<'PY'
{code("brief_v1.py")}
          PY
          cat > /opt/brief/summarize.py <<'PY'
{code("summarize.py")}
          PY
          dnf install -y python3-boto3 >/dev/null 2>&1 || true
          cat > /etc/systemd/system/brief.service <<'UNIT'
          [Unit]
          Description=Brief v1
          After=network-online.target
          [Service]
          Environment=SUMMARIZER=${{Summarizer}}
          Environment=AWS_DEFAULT_REGION=${{AWS::Region}}
{ENV_EXTRA.get(ch, "")}          ExecStart=/usr/bin/python3 /opt/brief/brief_v1.py
          Restart=always
          [Install]
          WantedBy=multi-user.target
          UNIT
          systemctl daemon-reload
          systemctl enable --now brief
{AGENT[ch]}
Outputs:
  InstanceId:
    Value: !Ref Server
  InstanceType:
    Value: !Ref InstanceType
{OUTPUTS_EXTRA[ch]}"""


OUT = {"ch03": "ch03-template/brief-v1.yaml", "ch04": "ch04-observe/brief-v1-observe.yaml",
       "ch05": "ch05-private/brief-v1-private.yaml"}

if __name__ == "__main__":
    for ch, rel in OUT.items():
        path = LABS / rel
        path.parent.mkdir(exist_ok=True)
        path.write_text(template(ch), encoding="utf-8", newline="\n")
        print("wrote", rel)
