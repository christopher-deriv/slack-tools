import time
import json
from datetime import datetime, timedelta
from slack_sdk.errors import SlackApiError
from slack_sdk.web import WebClient # Added for type hinting and direct use

# Assuming logger.py is in the same directory
from logger import get_logger # Custom logger
log = get_logger(__name__)

def scrape_channel_messages_and_threads(bot_web_client: WebClient, user_web_client: WebClient, channel_id: str, time_period_days: int) -> dict:
    """
    Scrapes messages and their threaded replies from a given channel for the last day using search.messages.

    Args:
        bot_web_client (WebClient): The Slack WebClient for bot actions (posting, user info).
        user_web_client (WebClient): The Slack WebClient for user-scoped actions (searching).
        channel_id (str): The ID of the Slack channel.
        time_period_days (int): The number of past days to fetch messages from (set to 1 for daily updates).

    Returns:
        dict: A dictionary containing channel information and a list of messages with threads.
    """
    after_date = (datetime.now() - timedelta(days=time_period_days)).strftime('%Y-%m-%d')
    log.info(f"Searching for messages in channel {channel_id} on or after {after_date}.")
    
    threads = {} # To group messages by thread_ts

    try:
        # 1. Get channel info for the name (still useful and not rate-limited like history)
        channel_info_response = bot_web_client.conversations_info(channel=channel_id)
        if not channel_info_response.get("ok"):
            log.error(f"Failed to get channel info for {channel_id}: {channel_info_response.get('error')}")
            return {"channel_id": channel_id, "channel_name": "Unknown Channel", "messages": []}
        
        channel_name = channel_info_response.get("channel", {}).get("name", "Unknown Channel")
        log.info(f"Scraping channel: #{channel_name} ({channel_id})")

        # 2. Use search.messages with the adjusted 'after' date.
        query = f"in:<#{channel_id}> after:{after_date}"
        log.info(f"Using search query: \"{query}\"")
        
        all_matches = []
        page = 1
        while True:
            result = user_web_client.search_messages(
                query=query,
                sort="timestamp",
                sort_dir="asc", # ascending to process threads correctly
                page=page,
                count=100 # Max count per page
            )
            if not result.get("ok"):
                log.error(f"Error searching messages for channel {channel_id}: {result.get('error')}")
                break

            matches = result.get("messages", {}).get("matches", [])
            all_matches.extend(matches)
            
            # Check for pagination
            current_page = result['messages']['paging']['page']
            total_pages = result['messages']['paging']['pages']
            if current_page >= total_pages:
                break
            page += 1
            time.sleep(1.1) # Respect rate limits

        log.info(f"Found {len(all_matches)} total messages in search results.")

        # 3. Process and structure the messages
        user_cache = {}

        def get_user_info(user_id):
            if user_id not in user_cache:
                try:
                    user_info_response = bot_web_client.users_info(user=user_id)
                    if user_info_response.get("ok"):
                        user_cache[user_id] = user_info_response.get("user")
                    else:
                        user_cache[user_id] = {"name": "Unknown User"}
                except SlackApiError as e:
                    log.error(f"Error fetching user info for {user_id}: {e.response['error']}")
                    user_cache[user_id] = {"name": "Unknown User"}
            return user_cache[user_id]

        for match in all_matches:
            user_id = match.get("user")
            ts = match.get("ts")
            thread_ts = match.get("thread_ts", ts)

            if thread_ts not in threads:
                threads[thread_ts] = {
                    "ts": thread_ts,
                    "user": None,
                    "text": "",
                    "thread_ts": thread_ts,
                    "replies": []
                }

            user_info = get_user_info(user_id)
            message_data = {
                "ts": ts,
                "user": {"id": user_id, "name": user_info.get("name", "Unknown")},
                "text": match.get("text", "")
            }

            if ts == thread_ts:
                threads[thread_ts].update({
                    "user": message_data["user"],
                    "text": message_data["text"]
                })
            else:
                threads[thread_ts]["replies"].append(message_data)

        # Convert the threads dictionary to the final list format
        output_messages = list(threads.values())
        
        log.info(f"Finished scraping. Total threads/messages processed: {len(output_messages)} for channel {channel_id} (#{channel_name}).")
        return {
            "channel_id": channel_id,
            "channel_name": channel_name,
            "messages": sorted(output_messages, key=lambda x: float(x.get("ts", 0)))
        }

    except SlackApiError as e:
        log.error(f"Slack API Error during channel scrape for {channel_id}: {e.response['error']}")
        return {"channel_id": channel_id, "channel_name": "API Error", "messages": []}
    except Exception as e_general:
        log.exception(f"An unexpected error occurred in scrape_channel_messages_and_threads for {channel_id}: {e_general}")
        return {"channel_id": channel_id, "channel_name": "General Error", "messages": []}

if __name__ == '__main__':
    # This is for testing purposes.
    # You'll need to set SLACK_BOT_TOKEN and SLACK_USER_TOKEN environment variables.
    # And provide a CHANNEL_ID_TO_TEST.
    import os
    SLACK_BOT_TOKEN_TEST = os.environ.get("SLACK_BOT_TOKEN")
    SLACK_USER_TOKEN_TEST = os.environ.get("SLACK_USER_TOKEN")
    CHANNEL_ID_TO_TEST = "YOUR_CHANNEL_ID_HERE" # Replace with a real channel ID for testing

    if not SLACK_BOT_TOKEN_TEST or not SLACK_USER_TOKEN_TEST:
        print("Error: SLACK_BOT_TOKEN and/or SLACK_USER_TOKEN environment variables not set.")
    elif CHANNEL_ID_TO_TEST == "YOUR_CHANNEL_ID_HERE":
        print("Error: Please replace YOUR_CHANNEL_ID_HERE with an actual channel ID.")
    else:
        print(f"Attempting to test scrape_channel_messages_and_threads for channel: {CHANNEL_ID_TO_TEST}")
        test_bot_client = WebClient(token=SLACK_BOT_TOKEN_TEST)
        test_user_client = WebClient(token=SLACK_USER_TOKEN_TEST)
        
        # Test scrape_channel_messages_and_threads
        test_days = 3
        print(f"Testing scrape for the last {test_days} days.")
        scraped_data = scrape_channel_messages_and_threads(test_bot_client, test_user_client, CHANNEL_ID_TO_TEST, time_period_days=test_days) 
        
        if scraped_data and scraped_data.get("messages"):
            print(f"\nScraped data for channel {scraped_data.get('channel_name')} ({scraped_data.get('channel_id')}) (last {test_days} days):")
            print(f"Total threads/messages fetched: {len(scraped_data['messages'])}")
            for i, msg in enumerate(scraped_data['messages'][:3]): # Print first 3 messages
                print(f"  Message {i+1}: User {msg['user']['name']}, Text: '{msg['text'][:50]}...', Replies: {len(msg['replies'])}")
        else:
            print(f"\nNo messages found or error occurred for channel {CHANNEL_ID_TO_TEST}.")
            if scraped_data:
                 print(json.dumps(scraped_data, indent=2))

        print("\nTest finished.")
