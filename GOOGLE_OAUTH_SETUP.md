# Google OAuth login

## Endpoint
`POST /api/v1/google-login/` (JSON, no Bearer token required)

Body:
```json
{
  "id_token": "PASTE_GOOGLE_ID_TOKEN_HERE"
}
```

The client app must obtain a Google **ID token** using Google Identity Services / the
Google Sign-In SDK. Do not send an authorization code, access token, email address,
or a token copied from an unrelated account. The backend verifies the token signature,
expiry, issuer, and audience against the configured Google client ID(s), then returns
this project's SimpleJWT `access` and `refresh` tokens.

## Configure
1. In Google Cloud Console, configure the OAuth consent screen.
2. Create an OAuth 2.0 Client ID for the client platform (for a browser app, use
   a Web application client ID and configure authorized origins).
3. Put the client ID in the project's `.env`:
   `GOOGLE_CLIENT_ID=xxxx.apps.googleusercontent.com`
   Multiple web/mobile IDs may be comma-separated in `GOOGLE_CLIENT_IDS`.
4. Install requirements and apply migrations:
   `pip install -r requirements.txt`
   `python manage.py migrate`
5. Restart Django.

## Postman
- Method: POST
- URL: `http://127.0.0.1:8000/api/v1/google-login/`
- Header: `Content-Type: application/json`
- Body -> raw -> JSON: the example above with a real ID token.

A successful response contains `access`, `refresh`, `user`, and `created`.
Use `Authorization: Bearer <access>` for protected endpoints.

Google-created accounts are verified automatically and have no local password by
default. If a matching existing account is found, the Google identity is linked;
an already-linked different Google identity is rejected. Keep the Google client ID
secret/configuration out of source control (client IDs are identifiers, not client
secrets). Never commit `.env`.
