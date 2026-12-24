HAR RefreshToken Value keys: ['Token', 'RefreshToken', 'TokenExpiry']
Token: exp=1797937385 2026-12-22T11:03:05Z EXPIRED | payload80={"sub": "50/1920508627", "pid": "1", "jti": "0/fcaf05fe0e62ef939aa1b1a7a88e4b76a
  FULL_TOKEN=eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvZmNhZjA1ZmUwZTYyZWY5MzlhYTFiMWE3YTg4ZTRiNzZhM2FjYWQwODc0NDQ3MjZhNjQyYjA0ZjI0NjBhNzBjNCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzYxODUsImV4cCI6MTc5NzkzNzM4NSwiaWF0IjoxNzk3OTM2MTg1fQ.brOXFQryngXxfDUq0cghPtocSfQ1ly6CnWsz6mwVQKd4RGGz4YvzzKuf2jJEJjq37RKLffHwpt-8EdWlB_8fQA
RefreshToken: exp=2145906000 2037-12-31T21:00:00Z VALID | payload80={"sub": "50/1920508627", "pid": "1", "jti": "0/cdbdffb7a3754ac3de82f9f27070589ce
  FULL_REFRESHTOKEN=eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvY2RiZGZmYjdhMzc1NGFjM2RlODJmOWYyNzA3MDU4OWNlMGU3MTQ2ZDA5MzM2YTRjYjU4MGE3MTNkZWRjMjZjOCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzYxODUsImV4cCI6MjE0NTkwNjAwMCwiaWF0IjoxNzk3OTM2MTg1fQ.XMDFwx4TRJHptvvS3FUZY5hrrIBs6NH7adBwlCHgKLs9sz3cj649MMlzvnh6Y4vYWQ7otFVcmS6tVDSOJdE4xA
TokenExpiry = 1199
HAR RT request body (first 200): {"RefreshToken":"eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvMTVlMjVkNDU3NTBlZjc3N2Y4MDE1NTE1M2JmZGE0ZDU4MjUzMTc5MmM5ODEzYjA3ZWE2MTMxZDlj

Probe results:
RefreshToken {} -> {"type":"https://tools.ietf.org/html/rfc9110#section-15.5.1","title":"Bad Request","status":400,"traceId":"fbe0e42d983c529ac3abeeedf48adff8"}
RefreshToken {Language} -> {"type":"https://tools.ietf.org/html/rfc9110#section-15.5.1","title":"Bad Request","status":400,"traceId":"1a4214e321ea8eb175ad045f12fede9c"}
Registration {} -> (empty body)
Guest {} -> (empty body)

Phone JWT hunt: NO plaintext eyJ* JWT found in /data/data/org.xbet.client1 (shared_prefs, databases, files, cache, app_webview all grepped). Only hit: "eyJ" substring in appsflyer-data.xml (short base64 blob, not a JWT). SECURE_SHARED_PREFERENCES*.xml exist; tokens likely encrypted or memory-only.
HAR auth endpoints (21 hits): Account/v1/Mb/Register/GetRegistrationFields (200), UserAuth/RefreshToken (200), authenticator/api/v2/registration/partner-permission-info (200), games-frame authorization/MinMax/ByAccount (200), wss notification-service?access_token= (101), wss crash socket (101), CDN auth.popup assets.