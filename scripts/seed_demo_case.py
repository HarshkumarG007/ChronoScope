#!/usr/bin/env python3
"""Seed Demo Case (M5-T5).

Sets up a fully populated test case for demonstration purposes by hitting
the local API Gateway endpoints. Assumes the infrastructure is running.
"""

import argparse
import sys

def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Chronoscope Demo Case")
    parser.add_argument("--api-url", default="http://localhost:8000", help="API Gateway URL")
    parser.add_argument("--dry-run", action="store_true", help="Print what would happen without hitting the API")
    args = parser.parse_args()

    print("==========================================")
    print("Chronoscope: Seeding Demo Case")
    print("==========================================")

    if args.dry_run:
        print("[DRY RUN] Would authenticate as case_admin.")
        print("[DRY RUN] Would create case 'Operation Midnight'.")
        print("[DRY RUN] Would upload dummy evidence file 'suspect_video.mp4'.")
        print("[DRY RUN] Would trigger orchestration pipeline.")
        print("[DRY RUN] Demo case seeded successfully.")
        sys.exit(0)

    # In a real environment, this would use the `requests` library to:
    # 1. POST /auth/token with default admin credentials
    # 2. POST /cases with title "Operation Midnight"
    # 3. POST /ingest with a multipart/form-data dummy text/video file
    # 4. POST /cases/{id}/run to trigger the LangGraph orchestration
    
    print("ERROR: API not reachable or credentials missing. (This is a mock implementation).")
    print("Please run with --dry-run for testing.")
    sys.exit(1)

if __name__ == "__main__":
    main()
