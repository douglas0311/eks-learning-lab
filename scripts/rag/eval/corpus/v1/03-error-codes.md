# Ledgerly Error Codes - Symptoms and Solutions

Errors starting with 4 (4XX) are client errors: the request was rejected because of how it was sent or who sent it. Errors starting with 5 (5XX) are server errors: the request was valid but the Ledgerly service failed to process it.

Permission problems are reported as 403, never as a 5XX error.

## 401 Unauthorized

**Symptom:** The agent or the API returns "Authentication required".
**Cause:** The access token is missing, expired or invalid.
**Solution:** Sign in again. For API calls, generate a new API key in **Settings > API Keys**.

## 403 Forbidden

**Symptom:** The user is signed in but sees "You do not have permission to perform this action".
**Cause:** The user's role does not allow the action. Viewer users cannot create or edit invoices.
**Solution:** Ask an account Admin to change the user's role in **Settings > Users**.

## 404 Not Found

**Symptom:** An invoice, customer or API endpoint cannot be found.
**Cause:** The ID or URL is wrong, or the item was deleted.
**Solution:** Check the ID or URL. Deleted invoices can be restored from **Trash** within 30 days.

## 429 Too Many Requests

**Symptom:** API calls fail with "Rate limit exceeded".
**Cause:** The account sent more requests than its plan allows per minute. See the Plan Limits document.
**Solution:** Wait 60 seconds and retry. Spread requests over time or upgrade the plan.

## 500 Internal Server Error

**Symptom:** The request fails with "Something went wrong on our side".
**Cause:** An unexpected failure inside the Ledgerly service.
**Solution:** Retry after 1 minute. If the error continues, check status.ledgerly.example and contact Support with the request ID shown in the error message.

## 502 Bad Gateway

**Symptom:** The request fails with "Bad gateway".
**Cause:** A Ledgerly gateway server received an invalid response from an internal service.
**Solution:** Retry after 1 minute. If it continues for more than 10 minutes, contact Support with the request ID.

## 503 Service Unavailable

**Symptom:** The request fails with "Service temporarily unavailable".
**Cause:** The service is overloaded or in scheduled maintenance.
**Solution:** Check status.ledgerly.example for maintenance notices and retry later.

## 504 Gateway Timeout

**Symptom:** The request fails with "Gateway timeout" after about 30 seconds.
**Cause:** An internal service took more than 30 seconds to respond.
**Solution:** Retry with a smaller request, for example fewer invoices per call. If it continues, contact Support with the request ID.

## General troubleshooting steps for any 5XX error

1. Note the request ID and the time of the error.
2. Check status.ledgerly.example.
3. Retry after 1 minute.
4. If the error continues, contact Support with the request ID and the time.
