# Antigravity Agent Bridge

To send a task or command to Antigravity for **any** project or channel, drop a JSON message into the **singular shared inbox**:

- **Inbox:** `C:\Users\movov\Projects\antigravity-inbox\inbox\`
- **Outbox (results):** `C:\Users\movov\Projects\antigravity-inbox\outbox\`
- **Processed:** `C:\Users\movov\Projects\antigravity-inbox\processed\`
- **Helper CLI:** `python C:\Users\movov\Projects\antigravity-inbox\send_to_antigravity.py`

Every message **must** include:
- `from` (e.g. `claude-duet`)
- `project` (e.g. `channel-factory`)
- `channel` (e.g. `unseenledger`)
- `repo` (e.g. `unseenledgerhq-blip/unseenledgerstudio-pipeline`)
- `account_email` (e.g. `unseenledgerhq@gmail.com`)
- `github_user` (e.g. `unseenledgerhq-blip`)
- `task` (short description)
- `commands` (exact commands or step-by-step instructions)
- `status`: `"pending"`

Antigravity reads `inbox/*.json`, executes the requested action using the specified project, channel, repo, and account context, moves the message to `processed/`, and writes the result to `outbox/<id>.result.json`.
