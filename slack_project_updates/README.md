# Slack Project Updates

This tool generates daily or monthly updates from Slack channel discussions. It uses a language model to analyze the messages and create a concise summary.

## Features

-   **Daily Updates:** Creates a concise daily update, summarizing the main accomplishment for each project.
-   **Monthly Updates:** Generates a summary of project progress over the last month.

## Files

-   `prompt.py`: Contains the system prompts used to instruct the language model for generating the summaries. It includes prompts for daily and monthly updates.
-   `slack_service.py`: A service to interact with the Slack API, responsible for fetching channel history and posting messages.
-   `slack_bot.py`: The main application logic for the Slack bot. It listens for commands, fetches messages, invokes the language model with the appropriate prompt, and posts the summary back to Slack.

## How it Works

1.  The `slack_bot.py` script is run, typically via a cron job or scheduler.
2.  It initializes two Slack clients: one with a **Bot Token** (for posting messages) and one with a **User Token** (for searching messages).
3.  It reads the list of channels to process from the `PROJECT_CATCHUP_CHANNELS` environment variable.
4.  For each channel, it calls the `scrape_channel_messages_and_threads` function in `slack_service.py`.
5.  This function uses the **User Token** to call Slack's `search.messages` API, fetching all messages from the last day.
6.  The script processes the search results, reconstructs conversation threads, and fetches user details using the **Bot Token**.
7.  The structured message data is sent to a large language model (LLM) along with a prompt from `prompt.py`.
8.  The LLM generates a formatted summary.
9.  The `slack_bot.py` script posts the summary to a target channel or sends it as a DM, using the **Bot Token**.

## Configuration

You must set the following environment variables:

-   `SLACK_BOT_TOKEN`: A Slack bot token (starts with `xoxb-`) with the following scopes:
    -   `chat:write` (to post messages)
    -   `conversations:open` (to open DMs)
    -   `users:read` (to get user details)
    -   `channels:read` (to get channel info)
-   `SLACK_USER_TOKEN`: A Slack user token (starts with `xoxp-`) with the following scope:
    -   `search:read` (to search messages)
-   `PROJECT_CATCHUP_CHANNELS`: A comma-separated list of channel IDs to process (e.g., `C12345,C67890`).
-   `REPORT_MODE`: Controls the output format.
    -   `monthly`: Generates a summary for the last 30 days.
    -   `daily`: Generates a concise, high-level summary for the last 24 hours.
-   `TARGET_SLACK_USER_IDS` (Optional): A comma-separated list of user IDs to send the summary to via DM.

### Weekend Lookback

For the `daily` mode, if the script is run on a Monday, it will automatically look back over the last 3 days to include updates from Friday. On all other days, it looks back 24 hours.
