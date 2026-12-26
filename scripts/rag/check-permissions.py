"""Read-only IAM simulation. Does not install permissions or prove SCP/service availability."""
import json
import subprocess
from pathlib import Path
import tempfile

role='arn:aws:iam::490224159848:role/TerraformSRELabGitHubActionsRole'
policy=Path('iam/rag-actions-additions.json').read_text()
cases=[('s3:PutObjectTagging','arn:aws:s3:::rag-interview-lab-web-490224159848/index.html'),
 ('s3:GetObjectTagging','arn:aws:s3:::rag-interview-lab-web-490224159848/index.html'),
 ('s3:DeleteObjectTagging','arn:aws:s3:::rag-interview-lab-web-490224159848/index.html'),
 ('s3:GetReplicationConfiguration','arn:aws:s3:::rag-interview-lab-knowledge-source'),
 ('s3:ListBucketVersions','arn:aws:s3:::rag-interview-lab-knowledge-source'),
 ('s3:DeleteObjectVersion','arn:aws:s3:::rag-interview-lab-knowledge-source/labs/ledgerly/01-getting-started.md'),
 ('lambda:CreateFunction','arn:aws:lambda:us-east-1:490224159848:function:rag-interview-lab-query'),
 ('s3vectors:CreateVectorBucket','arn:aws:s3vectors:us-east-1:490224159848:bucket/rag-interview-lab-vectors'),
 ('s3:PutObject','arn:aws:s3:::douglas-sre-s3-terraform-state/rag-interview/terraform.tfstate'),
 ('s3:DeleteObject','arn:aws:s3:::douglas-sre-s3-terraform-state/rag-interview/terraform.tfstate.tflock'),
 ('cloudfront:CreateDistribution','*'),
 ('apigateway:POST','arn:aws:apigateway:us-east-1::/restapis'),
 ('iam:PassRole','arn:aws:iam::490224159848:role/rag-interview-lab-query-role'),
 ('logs:PutMetricFilter','arn:aws:logs:us-east-1:490224159848:log-group:/aws/lambda/rag-interview-lab-query'),
 ('logs:DeleteMetricFilter','arn:aws:logs:us-east-1:490224159848:log-group:/aws/lambda/rag-interview-lab-query'),
 ('logs:DescribeMetricFilters','*'),
 ('cloudwatch:PutDashboard','arn:aws:cloudwatch::490224159848:dashboard/rag-interview-lab'),
 ('cloudwatch:DeleteDashboards','arn:aws:cloudwatch::490224159848:dashboard/rag-interview-lab'),
 ('cloudwatch:PutMetricAlarm','arn:aws:cloudwatch:us-east-1:490224159848:alarm:rag-interview-lab-latency-p95'),
 ('cloudwatch:DeleteAlarms','arn:aws:cloudwatch:us-east-1:490224159848:alarm:rag-interview-lab-latency-p95'),
 ('cloudwatch:TagResource','arn:aws:cloudwatch:us-east-1:490224159848:alarm:rag-interview-lab-latency-p95'),
 ('cloudwatch:DescribeAlarms','*')]
failed=False
for action,resource in cases:
 with tempfile.NamedTemporaryFile(mode='w',suffix='.json') as f:
  json.dump(dict(PolicySourceArn=role,PolicyInputList=[policy],ActionNames=[action],ResourceArns=[resource]),f);f.flush()
  result=subprocess.run(['aws','iam','simulate-principal-policy','--cli-input-json','file://'+f.name],check=True,capture_output=True,text=True)
  for item in json.loads(result.stdout)['EvaluationResults']:
   print(action,item['EvalDecision']);failed |= item['EvalDecision']!='allowed'
raise SystemExit(1 if failed else 0)
