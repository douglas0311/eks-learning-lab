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
  trace_group    = module.query.log_group_name
  metric_ns      = "RagLab"
  api_stage      = aws_api_gateway_stage.query.stage_name
  api_name       = aws_api_gateway_rest_api.query.name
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
  })
}

output "dashboard_name" { value = aws_cloudwatch_dashboard.rag.dashboard_name }
