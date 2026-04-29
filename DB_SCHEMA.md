# Supabase Database Schema

This document outlines the database structure for the Auto Outreach Tool.

## Overview
The database is hosted on Supabase and follows a relational structure. All tables use UUIDs for primary keys (except for the `users` table which uses the LinkedIn profile slug) and include timestamps for audit trails.

---

## Tables

### 1. `users`
Stores unique LinkedIn accounts using the extension.
| Column | Type | Description |
| :--- | :--- | :--- |
| `user_linkedin_profile_id` | `TEXT` (PK) | The unique LinkedIn slug from the profile URL. |
| `display_name` | `TEXT` | User's full name as detected from LinkedIn. |
| `profile_url` | `TEXT` | Full URL to the user's LinkedIn profile. |
| `created_at` | `TIMESTAMPTZ` | Account creation timestamp. |

### 2. `settings`
Global configuration for a user's outreach behavior.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier. |
| `user_linkedin_profile_id` | `TEXT` (FK) | Reference to the `users` table. |
| `batch_size` | `INT` | Number of leads to process per campaign run. |
| `follow_up_hours` | `INT` | Wait time (in hours) before sending a follow-up. |
| `max_connections_per_day` | `INT` | Daily limit for connection requests. |
| `max_messages_per_day` | `INT` | Daily limit for outgoing messages. |
| `delay_min_seconds` | `INT` | Minimum random delay between actions. |
| `delay_max_seconds` | `INT` | Maximum random delay between actions. |
| `connection_note_template` | `TEXT` | Default template for connection request notes. |
| `first_message_template` | `TEXT` | Default template for the first message. |
| `follow_up_template` | `TEXT` | Default template for follow-up messages. |
| `conversation_follow_up_template` | `TEXT` | Template for follow-ups within active conversations. |
| `message_provider` | `TEXT` | Method for generating messages (`static`, `ai`, `csv`). |
| `ai_provider` | `TEXT` | AI engine used (e.g., `openai`). |
| `ai_model` | `TEXT` | Specific LLM model version. |
| `ai_instructions` | `TEXT` | System prompt or persona for the AI. |
| `updated_at` | `TIMESTAMPTZ` | Last update timestamp. |

### 3. `campaigns`
Containers for groups of leads and specific outreach goals.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier. |
| `user_linkedin_profile_id` | `TEXT` (FK) | Reference to the `users` table. |
| `name` | `TEXT` | Name of the campaign. |
| `description` | `TEXT` | Optional context for the campaign. |
| `status` | `TEXT` | current state (`draft`, `active`, `paused`, `completed`). |
| `scheduled_at` | `TIMESTAMPTZ` | Future timestamp for automatic campaign start. |
| `created_at` | `TIMESTAMPTZ` | Campaign creation timestamp. |
| `updated_at` | `TIMESTAMPTZ` | Last update timestamp. |

### 4. `leads`
The core table containing every individual targeted for outreach.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier. |
| `user_linkedin_profile_id` | `TEXT` (FK) | Reference to the `users` table. ('user_linkedin_profile_id' column in users table) |
| `campaign_id` | `UUID` (FK) | Reference to the `campaigns` table. |
| `lead_linkedin_url` | `TEXT` | Full LinkedIn URL. |
| `lead_linkedin_slug` | `TEXT` | LinkedIn username/slug. |
| `full_name` | `TEXT` | Lead's name. |
| `headline` | `TEXT` | LinkedIn headline/title. |
| `company` | `TEXT` | Lead's current organization. |
| `location` | `TEXT` | Lead's geographical location. |
| `status` | `TEXT` | current automation status (`lead`, `connection_sent`, etc.). |
| `custom_note` | `TEXT` | Personalized note provided via CSV import. |
| `custom_message` | `TEXT` | Personalized message provided via CSV import. |
| `next_action_at` | `TIMESTAMPTZ` | When the tool is allowed to contact the lead again. |
| `follow_up_count` | `INT` | Number of follow-ups already sent. |
| `created_at` | `TIMESTAMPTZ` | Timestamp when the lead was added. |
| `updated_at` | `TIMESTAMPTZ` | Last update timestamp. |

### 5. `campaign_runs`
Tracks metrics for each individual execution of a campaign.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier for the run. |
| `campaign_id` | `UUID` (FK) | Reference to the `campaigns` table. |
| `user_linkedin_profile_id` | `TEXT` (FK) | Reference to the `users` table. |
| `status` | `TEXT` | `running`, `completed`, `stopped`, or `failed`. |
| `leads_processed` | `INT` | Total leads visited in this run. |
| `connections_sent` | `INT` | Number of connection requests sent. |
| `messages_sent` | `INT` | Number of first messages sent. |
| `follow_ups_sent` | `INT` | Number of follow-up messages sent. |
| `errors` | `INT` | Count of failed actions during this run. |
| `started_at` | `TIMESTAMPTZ` | Execution start time. |
| `completed_at` | `TIMESTAMPTZ` | Execution end time. |

### 6. `conversations`
Summary level tracking for messaging threads.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier. |
| `lead_id` | `UUID` (FK) | Reference to the `leads` table. |
| `last_message_at` | `TIMESTAMPTZ` | Timestamp of the most recent message. |
| `last_message_by` | `TEXT` | `user` or `lead`. |
| `last_message_preview`| `TEXT` | Snippet of the last message text. |
| `unread_count` | `INT` | Count of messages the user hasn't seen yet. |

### 7. `messages`
Immutable record of every sent and received message.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier. |
| `conversation_id` | `UUID` (FK) | Reference to the `conversations` table. |
| `direction` | `TEXT` | `outbound` (sent) or `inbound` (received). |
| `content` | `TEXT` | The message body. |
| `message_type` | `TEXT` | `connection_note`, `first_message`, `follow_up`, etc. |
| `generated_by` | `TEXT` | `static`, `ai`, or `manual`. |
| `sent_at` | `TIMESTAMPTZ` | Timestamp when message was delivered. |

### 8. `activity_log`
Audit trail of all actions performed by the extension.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier. |
| `action_type` | `TEXT` | Type of action (e.g., `status_changed`, `error`). |
| `result` | `TEXT` | `success`, `failure`, or `skipped`. |
| `old_status` | `TEXT` | Lead status before the action. |
| `new_status` | `TEXT` | Lead status after the action. |
| `metadata` | `JSONB` | Additional debug or context data. |
| `error_message` | `TEXT` | Details if the action failed. |
| `created_at` | `TIMESTAMPTZ` | Entry creation timestamp. |
