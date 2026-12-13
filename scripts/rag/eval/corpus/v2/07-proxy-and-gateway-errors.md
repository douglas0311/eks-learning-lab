# Ledgerly Behind a Proxy or API Gateway

If your company sends Ledgerly API traffic through its own reverse proxy, API gateway or firewall, a 502 or 504 error can come from your own proxy and not from Ledgerly. End users should not change proxy or firewall settings. The team that manages the proxy investigates and decides on any change.

## How to tell where a 502 or 504 comes from

Every response produced by Ledgerly includes the header `X-Ledgerly-Request-Id`. If a 502 or 504 response does not include that header, the error was probably produced by your own proxy and not by Ledgerly. Collect the date and time of the error and the request ID if the response has one, and send them to the team that manages the proxy. The team correlates them with the proxy logs.

## 502 Bad Gateway from your own proxy

**Symptom:** The request fails with "Bad gateway" and the response has no `X-Ledgerly-Request-Id` header.
**Cause:** Your own proxy could not get a valid response from api.ledgerly.example. The proxy logs for that timestamp show the reason.
**Action:** Send the timestamp to the team that manages the proxy and ask them to check the proxy logs. Example: if the logs show that outbound HTTPS (port 443) to api.ledgerly.example is blocked, that team decides whether to allow it.

## 504 Gateway Timeout from your own proxy

**Symptom:** The request fails with "Gateway timeout" and the response has no `X-Ledgerly-Request-Id` header.
**Cause:** The request lasted longer than the timeout configured in your own proxy.
**Action:** Send the timestamp to the team that manages the proxy and ask them to check the proxy logs. Example: if the logs show the request exceeded the configured timeout, that team decides whether to increase it.
