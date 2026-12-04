# Hands-on 9 Evidence

This folder is reserved for authentication and secure-coding verification. The local pre-authentication database backup is present but ignored by Git; do not submit or archive it.

Expected captures:

- Login screen, with no credentials entered.
- Admin dashboard showing the Admin role and write controls.
- Viewer dashboard showing the Viewer role and no write controls.
- API `401` and `403` responses with no credentials or tokens visible.
- Test and frontend-build results; seed first/second run counts without password values.

Passwords are not stored in evidence. Live role screenshots require the learner to set `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` locally in `.env`, then run `python -m scripts.seed_users`. The actual seed command refuses to run when either variable is missing or shorter than 12 characters.

Automated verification uses isolated temporary databases and test-only credentials. It does not modify the live device/alert database or create persistent demo users.