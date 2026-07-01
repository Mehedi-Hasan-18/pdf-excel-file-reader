"""
RUN THIS ONCE, ON YOUR OWN COMPUTER (not on the server).

It opens a browser, asks you to log into the Google account that owns
your Drive files, and saves a `token.json` file containing a long-lived
refresh token. You upload that token.json to Streamlit Cloud as a secret
so the hosted app can read your Drive without you logging in again.

Usage:
    1. Put your downloaded `credentials.json` (OAuth client, Desktop app type)
       in this same folder.
    2. pip install google-auth-oauthlib google-api-python-client
    3. python local_login.py
    4. A browser window opens -> log in -> allow access.
    5. token.json will appear in this folder. Keep it secret, don't commit it.
"""

from google_auth_oauthlib.flow import InstalledAppFlow

# Read-only access to Drive is all we need
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

def main():
    flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
    creds = flow.run_local_server(port=0)

    with open("token.json", "w") as f:
        f.write(creds.to_json())

    print("\nDone! token.json created.")
    print("Next: open token.json, copy its full contents, and paste them")
    print("into your Streamlit Cloud app's Secrets as GOOGLE_TOKEN_JSON.")

if __name__ == "__main__":
    main()
