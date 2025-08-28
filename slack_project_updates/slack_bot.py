import os
import logging
import json
import re
from datetime import datetime
from slack_sdk.web import WebClient
from logger import get_logger
from invoke_llm import invoke_gemini
from prompt import get_monthly_prompt, get_daily_prompt
from slack_service import scrape_channel_messages_and_threads

# Initialize logging
log = get_logger(__name__) # Correctly initialize log

# Initialize Slack Web clients
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN")
SLACK_USER_TOKEN = os.environ.get("SLACK_USER_TOKEN") # For search.messages API

if not SLACK_BOT_TOKEN:
    log.error("SLACK_BOT_TOKEN not found in environment variables.")
    exit(1)
if not SLACK_USER_TOKEN:
    log.error("SLACK_USER_TOKEN not found in environment variables. This is required for the search.messages API.")
    exit(1)

# Bot client for posting messages, etc.
bot_web_client = WebClient(token=SLACK_BOT_TOKEN)
# User client specifically for search, which requires a user token
user_web_client = WebClient(token=SLACK_USER_TOKEN)

SUMMARY_CATEGORIES = ["Category1", "Category2", "Category3", "Category4"]

def format_summary_as_blocks(llm_markdown_summary: str, channel_id_for_link: str, report_mode: str) -> tuple[list, str]:
    """
    Parses the LLM's markdown summary and formats it as Slack Block Kit blocks.
    Returns a tuple: (blocks_list, fallback_text_string).
    """
    blocks = []
    
    lines = llm_markdown_summary.strip().split('\n')
    if not lines:
        return [{"type": "section", "text": {"type": "mrkdwn", "text": "_Error: Empty summary received._"}}], "Error: Empty summary received."

    title_line = lines.pop(0) # Expected format: "## Report Title for #channel-name"

    if report_mode == "daily":
        header_block_text = f"Daily Update for Project"
        categories_to_parse = [] # Not applicable for this format
    else: # Default to monthly
        header_block_text = f"Monthly Summary for Project"
        categories_to_parse = SUMMARY_CATEGORIES

    fallback_text = header_block_text # For notifications and older clients

    blocks.append({
        "type": "header",
        "text": {"type": "plain_text", "text": header_block_text, "emoji": True}
    })

    content_lines = lines[1:]
    while content_lines and not content_lines[0].strip(): # Remove leading blank lines
        content_lines.pop(0)

    current_category_markdown_lines = []
    
    MAX_SECTION_TEXT_LENGTH = 2950 # Slack's limit is 3000, leave some buffer

    def add_category_content_blocks(content_lines: list):
        nonlocal blocks # Allow modification of the 'blocks' list from the outer scope
        if not content_lines:
            return
        
        full_content_str = "\n".join(content_lines).strip()
        if not full_content_str: # If it's just whitespace after joining
            return

        if len(full_content_str) <= MAX_SECTION_TEXT_LENGTH:
            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": full_content_str}
            })
        else:
            # Split the content into manageable chunks
            log.info(f"Content for a category is too long ({len(full_content_str)} chars), splitting into multiple blocks.")
            current_chunk_lines = []
            current_chunk_length = 0
            for line_content in content_lines: # Iterate over original lines to preserve structure
                # Estimate length added by this line (+1 for newline char)
                line_len_estimate = len(line_content) + 1 
                if current_chunk_length + line_len_estimate > MAX_SECTION_TEXT_LENGTH and current_chunk_lines:
                    # Current chunk is full, add it as a block
                    blocks.append({
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": "\n".join(current_chunk_lines).strip()}
                    })
                    current_chunk_lines = [line_content] # Start new chunk with current line
                    current_chunk_length = line_len_estimate
                else:
                    current_chunk_lines.append(line_content)
                    current_chunk_length += line_len_estimate
            
            # Add any remaining lines in the last chunk
            if current_chunk_lines:
                blocks.append({
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "\n".join(current_chunk_lines).strip()}
                })

    # The daily_summary format is simpler and doesn't use the same category structure.
    if report_mode == "daily_summary":
        # This mode has bolded project names as headers. We'll treat each as a section.
        project_content_lines = []
        for line in content_lines:
            # A new project starts with a bolded line (e.g., *Project Name*).
            # The prompt uses single asterisks now.
            if line.strip().startswith("*") and line.strip().endswith("*") and project_content_lines:
                # Add the previous project's content as a block, using the helper to handle splitting.
                add_category_content_blocks(project_content_lines)
                project_content_lines = [line] # Start new project
            else:
                project_content_lines.append(line)
        # Add the last project's content
        if project_content_lines:
            add_category_content_blocks(project_content_lines)

    else: # Handles monthly
        for line_idx, line in enumerate(content_lines):
            stripped_line = line.strip()
            is_new_category_header = False

            for cat_title in categories_to_parse:
                if stripped_line == f"**{cat_title}**":
                    # Add the content of the previous category first
                    add_category_content_blocks(current_category_markdown_lines)
                    current_category_markdown_lines = [] # Reset for new category

                    # Use a more subtle context block for the category title
                    blocks.append({"type": "divider"})
                    blocks.append({
                        "type": "context",
                        "elements": [{"type": "mrkdwn", "text": f"*{cat_title}*"}]
                    })
                    is_new_category_header = True
                    break
            
            if not is_new_category_header and stripped_line:
                if "No specific updates" in stripped_line:
                    # Make the "no updates" message italic
                    current_category_markdown_lines.append(f"_{stripped_line}_")
                else:
                    current_category_markdown_lines.append(line)

        # Add any remaining content for the last category
        add_category_content_blocks(current_category_markdown_lines)
        
    return blocks, fallback_text


def _do_project_catchup_processing(bot_web_client: WebClient, user_web_client: WebClient, channel_id: str) -> dict:
    """
    Processes a single channel for project catchup.
    Returns a dictionary with status and data.
    Example return:
    {"status": "success_dm", "message": "DM sent to U123.", "channel_id": "CXYZ"}
    {"status": "success_no_dm_configured", "data": "summary_text", "channel_id": "CXYZ"}
    {"status": "error_dm", "message": "Failed to send DM.", "channel_id": "CXYZ"}
    {"status": "error_scrape", "message": "Scraping failed.", "channel_id": "CXYZ"}
    {"status": "error_llm", "message": "LLM failed.", "channel_id": "CXYZ"}
    """
    report_mode = os.environ.get("REPORT_MODE", "monthly").lower() # Default to monthly
    log.info(f"Processing channel {channel_id} for project catchup (Mode: {report_mode})...")

    try:
        days_to_scrape = 30 # Default for monthly
        if report_mode == "daily":
            today = datetime.now().weekday() # Monday is 0, Sunday is 6
            if today == 0: # If it's Monday
                days_to_scrape = 3 # Look back 3 days to include Friday
                log.info("It's Monday, setting lookback to 3 days for daily reports.")
            else:
                days_to_scrape = 1 # Look back 1 day for other weekdays
        
        log.info(f"Scraping messages from the last {days_to_scrape} days for channel {channel_id} (Mode: {report_mode}).")
        # Pass both clients to the scraping function
        messages_data = scrape_channel_messages_and_threads(
            bot_web_client=bot_web_client, 
            user_web_client=user_web_client, 
            channel_id=channel_id, 
            time_period_days=days_to_scrape
        )
        
        if not messages_data or not messages_data.get("messages"):
            log.warning(f"No messages found or error during scraping for channel {channel_id} (Mode: {report_mode}, last {days_to_scrape} days).")
            return {"status": "error_scrape", "message": f"Could not retrieve messages for <#{channel_id}> for the last {days_to_scrape} days.", "channel_id": channel_id}

        log.info(f"Successfully scraped {len(messages_data['messages'])} messages for channel {channel_id} (Mode: {report_mode}, last {days_to_scrape} days).")
        
        user_prompt_json_str = json.dumps(messages_data, indent=2)

        if report_mode == "daily":
            prompt_function_to_use = get_daily_prompt
            log.info(f"Using 'daily' prompt for channel {channel_id}.")
        else: # Default to monthly
            prompt_function_to_use = get_monthly_prompt
            log.info(f"Using 'monthly' prompt for channel {channel_id}.")

        llm_response_text = invoke_gemini(
            model="gemini-1.5-flash",
            system_prompt=prompt_function_to_use,
            user_prompt=user_prompt_json_str
        )

        if not llm_response_text:
            log.error(f"LLM (invoke_gemini) did not return a response for channel {channel_id} (Mode: {report_mode}).")
            return {"status": "error_llm", "message": f"LLM failed to generate summary for <#{channel_id}>.", "channel_id": channel_id}

        log.info(f"Successfully generated {report_mode} markdown for channel {channel_id}.")
        
        blocks_payload, fallback_text_payload = format_summary_as_blocks(llm_response_text, channel_id, report_mode)

        target_user_ids_str = os.environ.get("TARGET_SLACK_USER_IDS")
        if target_user_ids_str:
            target_user_ids_list = [uid.strip() for uid in target_user_ids_str.split(',') if uid.strip()]
            if target_user_ids_list:
                try:
                    dm_response = bot_web_client.conversations_open(users=target_user_ids_list)
                    if dm_response.get("ok"):
                        dm_channel_id = dm_response.get("channel", {}).get("id")
                        if dm_channel_id:
                            bot_web_client.chat_postMessage(
                                channel=dm_channel_id,
                                blocks=blocks_payload,
                                text=fallback_text_payload # Fallback for notifications
                            )
                            log.info(f"Successfully sent summary to DM channel {dm_channel_id} for user(s) {', '.join(target_user_ids_list)} for channel <#{channel_id}>.")
                            return {"status": "success_dm", "message": f"Summary for <#{channel_id}> sent via DM to {', '.join(target_user_ids_list)}.", "channel_id": channel_id}
                        else:
                            log.error(f"Failed to get DM channel ID for user(s) {', '.join(target_user_ids_list)} for channel <#{channel_id}>.")
                            return {"status": "error_dm", "message": f"Failed to get DM channel ID for <#{channel_id}>.", "channel_id": channel_id}
                    else:
                        log.error(f"Failed to open DM with user(s) {', '.join(target_user_ids_list)} for channel <#{channel_id}>: {dm_response.get('error')}")
                        return {"status": "error_dm", "message": f"Failed to open DM for <#{channel_id}>: {dm_response.get('error')}", "channel_id": channel_id}
                except Exception as dm_e:
                    log.exception(f"Error sending summary via DM for channel <#{channel_id}>: {dm_e}")
                    return {"status": "error_dm", "message": f"Error sending DM for <#{channel_id}>: {str(dm_e)}", "channel_id": channel_id}
            # If target_user_ids_list is empty after parsing, treat as not configured
            # Data field now contains fallback text for logging consistency
            return {"status": "success_no_dm_configured", "data": fallback_text_payload, "channel_id": channel_id}
        else: # No TARGET_SLACK_USER_IDS configured
            # Data field now contains fallback text for logging consistency
            return {"status": "success_no_dm_configured", "data": fallback_text_payload, "channel_id": channel_id}

    except Exception as e:
        log.exception(f"Error processing project catchup for channel {channel_id}: {e}")
        return {"status": "error_unknown", "message": f"Failed to process <#{channel_id}>: {str(e)}", "channel_id": channel_id}


def process_project_catchup_for_all_channels_thread_target(bot_web_client: WebClient, user_web_client: WebClient, invoking_user_id: str | None, invoking_channel_id: str | None):
    """
    Processes project catchup for all configured channels.
    This function is intended to be run directly for cron.
    No invoking user/channel as it's script-only.
    """
    log.info("Starting batch project catchup process (script mode)...")
    project_channels_str = os.environ.get("PROJECT_CATCHUP_CHANNELS")
    if not project_channels_str:
        log.error("PROJECT_CATCHUP_CHANNELS environment variable not set. Cannot run batch process.")
        return

    channel_ids_to_process = [ch_id.strip() for ch_id in project_channels_str.split(',') if ch_id.strip()]
    if not channel_ids_to_process:
        log.error("PROJECT_CATCHUP_CHANNELS is set but contains no valid channel IDs.")
        return

    channel_results_summary = []
    total_channels = len(channel_ids_to_process)
    success_dm_count = 0
    success_no_dm_count = 0
    error_count = 0

    # No initial status update to Slack as this is script mode.

    for ch_id in channel_ids_to_process:
        result = _do_project_catchup_processing(bot_web_client, user_web_client, ch_id) # Pass both clients and ch_id
        status = result.get("status")
        message = result.get("message", result.get("data", "Unknown outcome"))
        
        channel_results_summary.append(f"<#{ch_id}>: {status} - {message if status != 'success_no_dm_configured' else 'Summary generated (no DM target)'}")

        if status == "success_dm":
            success_dm_count += 1
        elif status == "success_no_dm_configured":
            success_no_dm_count +=1
        else: # any error status
            error_count += 1
        log.info(f"Channel <#{ch_id}> processing status: {status} - {message}")

    final_log_summary = (
        f"Project catchup process finished.\n"
        f"Total Channels: {total_channels}\n"
        f"Successfully DMed: {success_dm_count}\n"
        f"Generated (No DM Target): {success_no_dm_count}\n"
        f"Errors: {error_count}\n\n"
        f"Details:\n" + "\n".join(f"- {res}" for res in channel_results_summary)
    )
    log.info(final_log_summary)
    # No final status message to Slack as this is script mode. Results are logged.


def main_script_mode():
    """Runs the project catchup for all channels and exits."""
    log.info("Running in script mode for project catchup...")
    # WebClients are already initialized globally
    process_project_catchup_for_all_channels_thread_target(bot_web_client, user_web_client, invoking_user_id=None, invoking_channel_id=None)
    log.info("Script mode project catchup finished.")


if __name__ == "__main__":
    main_script_mode()
