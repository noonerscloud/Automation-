# Redtail CRM to Excel Automation

Automatically pull open workflow tasks from Redtail CRM and generate organized Excel spreadsheets with weekly email summaries to contacts.

## Features

- **Fetch Open Tasks**: Pulls all open workflow tasks from Redtail CRM via API
- **Category-Based Tabs**: Excel spreadsheet with separate tabs for each task category
- **Contact Summary**: Dedicated sheet showing tasks grouped by contact
- **Weekly Email Summaries**: Automated emails to contacts with their open tasks
- **Scheduling**: Built-in scheduler for weekly automated runs
- **Priority Highlighting**: Color-coded priority levels and overdue task indicators

## Project Structure

```
Automation-/
├── main.py                 # CLI entry point
├── requirements.txt        # Python dependencies
├── .env.example           # Environment variable template
├── .gitignore
├── README.md
└── src/
    ├── __init__.py
    ├── config.py          # Configuration management
    ├── redtail_client.py  # Redtail CRM API client
    ├── excel_generator.py # Excel spreadsheet generation
    ├── email_sender.py    # Email functionality
    └── automation.py      # Main orchestrator
```

## Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd Automation-
   ```

2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

## Configuration

Edit the `.env` file with your credentials:

```env
# Redtail CRM API Credentials
REDTAIL_API_KEY=your_api_key_here
REDTAIL_USER_KEY=your_user_key_here

# Email Configuration (for weekly summaries)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password_here
EMAIL_FROM=your_email@gmail.com

# Output Configuration
OUTPUT_DIRECTORY=./output
EXCEL_FILENAME=redtail_open_tasks.xlsx

# Schedule Configuration
WEEKLY_REPORT_DAY=monday
WEEKLY_REPORT_TIME=08:00
```

### Getting Redtail API Credentials

1. Log into your Redtail CRM account
2. Go to **Settings** > **API Access**
3. Generate or copy your API Key and User Key

### Email Configuration (Gmail)

For Gmail, you need to use an App Password:

1. Enable 2-Factor Authentication on your Google account
2. Go to [Google App Passwords](https://myaccount.google.com/apppasswords)
3. Generate a new app password for "Mail"
4. Use this password in `SMTP_PASSWORD`

## Usage

### Run Once (Generate Spreadsheet Only)

```bash
python main.py run
```

### Run with Email Summaries

```bash
python main.py run --send-emails
```

### Run with Emails and Attach Spreadsheet

```bash
python main.py run --send-emails --attach-spreadsheet
```

### Start Weekly Scheduler

```bash
python main.py schedule --send-emails
```

### Start Scheduler and Run Immediately

```bash
python main.py schedule --send-emails --run-now
```

### Test API Connection

```bash
python main.py test-connection
```

### Test Email Configuration

```bash
python main.py test-email --email your@email.com
```

### View Configuration

```bash
python main.py config
```

## Excel Output

The generated Excel spreadsheet includes:

1. **Summary Tab**: Overview with total tasks, categories, and statistics
2. **Category Tabs**: One tab per task category with detailed task information
3. **By Contact Tab**: Tasks grouped by contact for quick reference

### Task Information Included

- Task ID
- Subject
- Contact Name
- Due Date (with overdue highlighting)
- Priority (color-coded)
- Assigned To
- Workflow Name
- Description
- Created Date

## Email Summaries

Weekly email summaries include:

- Total task count
- Overdue task count
- High priority task count
- Tasks organized by category
- Due dates and priorities
- Professional HTML formatting

## Running as a Service

### Using systemd (Linux)

Create `/etc/systemd/system/redtail-automation.service`:

```ini
[Unit]
Description=Redtail CRM to Excel Automation
After=network.target

[Service]
Type=simple
User=your_user
WorkingDirectory=/path/to/Automation-
ExecStart=/path/to/venv/bin/python main.py schedule --send-emails
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Then:
```bash
sudo systemctl enable redtail-automation
sudo systemctl start redtail-automation
```

### Using cron (Alternative)

Add to crontab for weekly runs:
```bash
# Run every Monday at 8:00 AM
0 8 * * 1 cd /path/to/Automation- && /path/to/venv/bin/python main.py run --send-emails
```

## Troubleshooting

### API Connection Issues

- Verify API Key and User Key are correct
- Check if your Redtail account has API access enabled
- Run `python main.py test-connection` to diagnose

### Email Not Sending

- Verify SMTP credentials
- For Gmail, ensure you're using an App Password
- Run `python main.py test-email --email your@email.com`

### No Tasks Found

- Verify there are open tasks in your Redtail CRM
- Check task status filters in the Redtail dashboard

## License

MIT License
