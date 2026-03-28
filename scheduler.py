import schedule
import time
from pipeline import run_pipeline
from alerts   import (send_6hr_summary, send_morning_report,
                      check_spike_alert, check_drop_alert,
                      check_volume_surge, run_all_alerts)
from config   import MORNING_REPORT_TIME

def job_full():
    """Full pipeline + all alerts — runs every 6 hours"""
    print("\n===== SCHEDULED RUN =====")
    run_pipeline()
    run_all_alerts()
    send_6hr_summary()

def job_spike_check():
    """Quick alert check — runs every 30 mins, no new API calls"""
    run_all_alerts()

# Schedule jobs
schedule.every(6).hours.do(job_full)
schedule.every(30).minutes.do(job_spike_check)
schedule.every().day.at(MORNING_REPORT_TIME).do(send_morning_report)

print("Scheduler started.")
print(f"  Full pipeline: every 6 hours")
print(f"  Spike checks:  every 30 minutes")
print(f"  Morning report: {MORNING_REPORT_TIME} daily")
print("Press Ctrl+C to stop.\n")

# Run once immediately on start
job_full()

while True:
    schedule.run_pending()
    time.sleep(60)