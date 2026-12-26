# Observability for the RAG lab (docs/rag/observability/slos.md).
#
# Where each SLI comes from:
#   - Availability and latency: API Gateway metrics (Count, 5XXError, Latency). These are the
#     user-perceived numbers the SLOs name, so no log parsing is needed for them.
#   - Outcome counts (completed, declined, skipped, truncated, error): metric filters on the TRACE line.
#   - Tokens and stage timings: Logs Insights widgets that parse the TRACE line (a metric filter cannot
#     read a number from it, because the Lambda log line has a text prefix before the JSON).
#   - Quality (groundedness, completeness): NOT here. Sal measures it offline on the evaluation set.

locals {
  trace_group = module.query.log_group_name
  metric_ns   = "RagLab"
  api_stage   = aws_api_gateway_stage.query.stage_name
  api_name    = aws_api_gateway_rest_api.query.name
  trace_outcomes = {
    TraceCompleted = "completed"
    TraceSkipped   = "skipped_empty_context"
    TraceTruncated = "truncated"
    TraceError     = "error"
  }
}

# The TRACE JSON is written with compact separators, so a term like "outcome":"error" matches exactly.
resource "aws_cloudwatch_log_metric_filter" "outcome" {
  for_each       = local.trace_outcomes
  name           = "rag-${each.key}"
  log_group_name = local.trace_group
  pattern        = "\"TRACE \" \"\\\"outcome\\\":\\\"${each.value}\\\"\""
  metric_transformation {
    name          = each.key
    namespace     = local.metric_ns
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_log_metric_filter" "declined" {
  name           = "rag-TraceModelDeclined"
  log_group_name = local.trace_group
  pattern        = "\"TRACE \" \"\\\"model_declined\\\":true\""
  metric_transformation {
    name          = "TraceModelDeclined"
    namespace     = local.metric_ns
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_dashboard" "rag" {
  dashboard_name = "rag-interview-lab"
  dashboard_body = templatefile("${path.module}/dashboard.json.tftpl", {
    api_name    = local.api_name
    api_stage   = local.api_stage
    ns          = local.metric_ns
    fn          = module.query.function_name
    trace_group = local.trace_group
    alarm_arns  = [aws_cloudwatch_metric_alarm.availability_burn.arn, aws_cloudwatch_metric_alarm.latency_p95.arn]
  })
}

# Alarms. No notification action yet (no SNS topic): the state shows on the dashboard.
# They exist only while the lab is deployed. A slow-burn alarm (6 hours) is left out on purpose:
# a lab destroyed after each session cannot show that it works.
resource "aws_cloudwatch_metric_alarm" "availability_burn" {
  alarm_name          = "rag-interview-lab-availability-fast-burn"
  alarm_description   = "5XX rate above 14.4% over one hour: the 1% error budget of the 99% availability SLO burns 14.4 times too fast. Ignored below 20 requests per hour."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  threshold           = 14.4
  treat_missing_data  = "notBreaching"

  metric_query {
    id          = "rate"
    expression  = "IF(requests >= 20, 100 * errors / requests, 0)"
    label       = "5XX rate (%)"
    return_data = true
  }
  metric_query {
    id = "errors"
    metric {
      metric_name = "5XXError"
      namespace   = "AWS/ApiGateway"
      period      = 3600
      stat        = "Sum"
      dimensions = {
        ApiName = local.api_name
        Stage   = local.api_stage
      }
    }
  }
  metric_query {
    id = "requests"
    metric {
      metric_name = "Count"
      namespace   = "AWS/ApiGateway"
      period      = 3600
      stat        = "Sum"
      dimensions = {
        ApiName = local.api_name
        Stage   = local.api_stage
      }
    }
  }
}

resource "aws_cloudwatch_metric_alarm" "latency_p95" {
  alarm_name          = "rag-interview-lab-latency-p95"
  alarm_description   = "p95 API latency above 5000 ms for 3 consecutive 5-minute periods (latency SLO)."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 3
  threshold           = 5000
  treat_missing_data  = "notBreaching"
  namespace           = "AWS/ApiGateway"
  metric_name         = "Latency"
  extended_statistic  = "p95"
  period              = 300
  dimensions = {
    ApiName = local.api_name
    Stage   = local.api_stage
  }
}

output "dashboard_name" { value = aws_cloudwatch_dashboard.rag.dashboard_name }
