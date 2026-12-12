# Ledgerly API and Integrations - FAQ

## Does Ledgerly support API integration with other tools?

Yes. Ledgerly provides a REST API that returns JSON. You can use it to create invoices, read customers and update payment status from your own tools.

## How do I authenticate API requests?

Use an API key. Generate one in **Settings > API Keys** and send it in the `Authorization: Bearer <key>` header. API keys are available on the Pro and Business plans. The Free plan has no API access.

## Does Ledgerly support OAuth 2.0?

No. Ledgerly only supports API key authentication.

## Does Ledgerly provide a GraphQL API?

No. Only the REST API is available.

## Does Ledgerly support webhooks?

Yes. You can register a webhook URL in **Settings > Webhooks**. Ledgerly sends a POST request when an invoice is created, paid or overdue.

## Which ready-made integrations are available?

Ledgerly has native integrations with Zapier and Slack. The Slack integration posts a message to a channel when an invoice is paid. The Zapier integration connects Ledgerly to other tools without code.

## What is the API rate limit?

The limit depends on the plan. See the Plan Limits document. When the limit is exceeded the API returns error 429.
