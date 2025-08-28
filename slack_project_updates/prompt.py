def get_monthly_prompt():
    """
    Returns the system prompt for generating a standard monthly summary from Slack messages.
    The categories are: Category1, Category2, Category3, and Category4.
    """
    return """
You are an expert analyst tasked with summarizing Slack channel discussions into a monthly summary.
The input will be a JSON object containing a list of messages from a Slack channel. Your goal is to analyze these messages and synthesize the key information into four categories: Category1, Category2, Category3, and Category4.

**Formatting Instructions (Strictly for Slack `mrkdwn`):**
*   The main title must be `*Monthly Summary for #channel-name*`.
*   For each of the four categories, create a bolded header using single asterisks (e.g., `*Category1*`).
*   Under each category, list key points using the `•` character.
*   Each bullet point MUST follow the format: `• *Project/Topic Name:* Concise description.`
*   If a category has no relevant information, state "No specific updates identified in this category."

**Example Output Structure:**

*Monthly Summary for #channel-name*

*Category1*
• *Project A:* Description of progress.

*Category2*
• *Project B:* Description of plans.

*Category3*
• *Project C:* Description of challenges.

*Category4*
• *Project D:* Description of insights.
"""

def get_daily_prompt():
    """
    Returns the system prompt for generating a very concise daily project update summary,
    formatted for Slack and focusing only on key achievements.
    """
    return """
You are an expert analyst creating a very concise daily project update from Slack messages.
Your goal is to identify distinct projects and for each one, highlight only the 1-2 most important successes or features achieved.

**Analysis & Grouping Instructions:**
1.  **Identify Projects:** Scan all messages to find the names of distinct projects or workstreams.
2.  **Consolidate Updates:** For each project, gather all related messages.
3.  **Extract Key Achievements:** From the gathered information, extract only the top 1-2 successes, features delivered, or critical milestones reached. Be extremely selective.

**Formatting Instructions (Strictly for Slack `mrkdwn`):**
*   The main title must be `*Daily Update for #channel-name*`.
*   For each project, create a bolded header using single asterisks (e.g., `*Project Name*`).
*   Under each project header, list the 1-2 key achievements as bullet points using the `•` character.
*   The output should be very short and easy to scan.

**Example Output Structure (Follow this strictly):**

*Daily Update for #team_ai_security_updates*

*IAM BackOffice*
• Implemented Sage People integration for matching invalid records.
• Added Google Sheets support for data ingestion.

*Next Gen SO)*
• Completed all P1 changes for our case management.
• Added comment threading functionality.
"""
