# Slack Tools

This repository contains a collection of tools designed to enhance productivity and project management within Slack.

## Tools

### 1. Slack Project Updates

This tool generates daily or monthly updates from Slack channel discussions. It uses a language model to analyze the messages and create a concise summary.

**Features:**

-   **Daily Updates:** Creates a concise daily update, summarizing the main accomplishment for each project.
-   **Monthly Updates:** Generates a summary of project progress over the last month.

**How it Works:**

The tool fetches messages from specified Slack channels, uses a language model to generate a summary, and posts it back to a designated channel or as a direct message.

**Configuration:**

Refer to the `slack_project_updates/README.md` for detailed configuration instructions.

### 2. Slack Project Reminder

This tool automatically checks for stale projects in a Slack List and sends reminders to the respective project managers. A project is considered stale if it hasn't been updated recently.

**Features:**

-   **Stale Project Detection:** Identifies projects that have not been updated recently.
-   **Automated Reminders:** Sends a notification to the project manager in a public channel, with an option to send a direct message as well.
-   **Business Day Logic:** Intelligently skips weekends when calculating project staleness.

**How it Works:**

The script fetches a list of projects from a specified Slack List, checks the last update timestamp for each project and its sub-tasks, and if a project is found to be stale and "In Progress", it sends a reminder.

**Configuration:**

-   `SLACK_BOT_TOKEN`: A Slack bot token with `chat:write` and `lists:read` scopes.
-   `SLACK_LIST_ID`: The ID of the Slack List to monitor.
-   `SLACK_NOTIFICATION_CHANNEL_ID`: The ID of the channel where notifications will be sent.
-   `SEND_DM` (optional): Set to `true` to send a direct message to the project manager in addition to the channel notification. Defaults to `false`.
-   `COLUMN_ID_PM`: The column ID for the project manager.
-   `COLUMN_ID_STATUS`: The column ID for the project status.
-   `STATUS_IN_PROGRESS`: The value for the "In Progress" status.

## Dependencies

### Slack Project Updates

The dependencies for this tool are listed in `slack_project_updates/requirements.txt`.

### Slack Project Reminder

The dependencies for this tool are:

-   `slack_sdk`
-   `python-dotenv`
-   `requests`

You can install them using pip:

```bash
pip install slack_sdk python-dotenv requests
