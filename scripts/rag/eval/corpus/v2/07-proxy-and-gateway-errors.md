# Ledgerly Behind a Proxy or API Gateway

If your company sends Ledgerly API traffic through its own reverse proxy, API gateway or firewall, a 502 or 504 error can come from your own proxy and not from Ledgerly.

## How to tell where a 502 or 504 comes from

Every response produced by Ledgerly includes the header `X-Ledgerly-Request-Id`. If a 502 or 504 response does not include that header, the error was produced by your own proxy and not by Ledgerly. Do not contact Ledgerly Support about errors that have no `X-Ledgerly-Request-Id` header.

## 502 Bad Gateway from your own proxy

**Symptom:** The request fails with "Bad gateway" and the response has no `X-Ledgerly-Request-Id` header.
**Cause:** Your own proxy could not connect to api.ledgerly.example or received an invalid response, often because of a firewall or TLS rule.
**Solution:** Allow outbound HTTPS (port 443) to api.ledgerly.example in your proxy and firewall, then check the proxy logs.

## 504 Gateway Timeout from your own proxy

**Symptom:** The request fails with "Gateway timeout" and the response has no `X-Ledgerly-Request-Id` header.
**Cause:** The timeout of your own proxy is 30 seconds or less. Ledgerly itself can take up to 30 seconds before it returns its own 504.
**Solution:** Set the timeout of your own proxy to at least 60 seconds.
