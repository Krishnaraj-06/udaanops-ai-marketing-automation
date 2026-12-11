"""Google Sheets API integration with formula-preserving upload and local-first fallback."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass
class SheetsSyncResult:
    """Outcome of attempting to sync the report to Google Sheets."""

    synced: bool
    spreadsheet_url: str | None
    message: str
    method: str = "none"


def _load_service_account_credentials(
    credentials_path: str | None,
    credentials_json: str | None,
    scopes: list[str],
) -> tuple[Any | None, str | None]:
    """Load Google Service Account credentials from file path or JSON string."""
    try:
        from google.oauth2.service_account import Credentials  # type: ignore
    except ImportError as exc:
        return None, f"google-auth library is not installed ({exc})."

    if credentials_json:
        try:
            info = json.loads(credentials_json)
            return Credentials.from_service_account_info(info, scopes=scopes), None
        except Exception as exc:
            return None, f"Invalid GOOGLE_SERVICE_ACCOUNT_JSON payload: {exc}"

    if credentials_path:
        creds_file = Path(credentials_path)
        if not creds_file.exists():
            return None, f"Configured credentials file does not exist: {creds_file}."
        return Credentials.from_service_account_file(str(creds_file), scopes=scopes), None

    return (
        None,
        "Google Sheets credentials not configured "
        "(GOOGLE_SHEETS_CREDENTIALS_PATH / GOOGLE_SERVICE_ACCOUNT_JSON unset).",
    )


def _upload_excel_via_drive(
    creds: Any,
    excel_path: Path,
    target_sheet_id: str,
    recipient_email: str,
) -> SheetsSyncResult | None:
    """Upload or update the .xlsx workbook as a native Google Sheet (preserves formulas & chart)."""
    try:
        from googleapiclient.discovery import build  # type: ignore
        from googleapiclient.http import MediaFileUpload  # type: ignore
    except ImportError:
        return None

    drive_service = build("drive", "v3", credentials=creds)
    media = MediaFileUpload(
        str(excel_path),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        resumable=False,
    )

    if target_sheet_id:
        updated = (
            drive_service.files()
            .update(
                fileId=target_sheet_id,
                media_body=media,
                fields="id, webViewLink",
            )
            .execute()
        )
        file_id = updated["id"]
        url = updated.get("webViewLink") or f"https://docs.google.com/spreadsheets/d/{file_id}"
        return SheetsSyncResult(
            synced=True,
            spreadsheet_url=url,
            method="drive_xlsx_update",
            message=(
                f"Updated Google Sheet from formula-driven Excel workbook "
                f"(formulas, formatting & chart preserved): {url}"
            ),
        )

    metadata = {
        "name": "Nova Institute Performance Report (UdaanOps)",
        "mimeType": "application/vnd.google-apps.spreadsheet",
    }
    created = (
        drive_service.files()
        .create(body=metadata, media_body=media, fields="id, webViewLink")
        .execute()
    )
    file_id = created["id"]
    if recipient_email:
        drive_service.permissions().create(
            fileId=file_id,
            body={"type": "user", "role": "writer", "emailAddress": recipient_email},
            sendNotificationEmail=False,
        ).execute()

    url = created.get("webViewLink") or f"https://docs.google.com/spreadsheets/d/{file_id}"
    return SheetsSyncResult(
        synced=True,
        spreadsheet_url=url,
        method="drive_xlsx_create",
        message=(
            f"Created Google Sheet from formula-driven Excel workbook "
            f"(formulas, formatting & chart preserved): {url}"
        ),
    )


def _sync_tabs_via_gspread(
    creds: Any,
    tabs: dict[str, pd.DataFrame],
    target_sheet_id: str,
    recipient_email: str,
) -> SheetsSyncResult:
    """Fallback idempotent tab-by-tab sync via gspread with header formatting."""
    import gspread  # type: ignore

    client = gspread.authorize(creds)
    if target_sheet_id:
        spreadsheet = client.open_by_key(target_sheet_id)
    else:
        spreadsheet = client.create("Nova Institute Performance Report (UdaanOps)")
        if recipient_email:
            spreadsheet.share(recipient_email, perm_type="user", role="writer")

    existing = {ws.title: ws for ws in spreadsheet.worksheets()}
    for tab_name, df in tabs.items():
        export_df = df.copy()
        for col in export_df.columns:
            if pd.api.types.is_datetime64_any_dtype(export_df[col]):
                export_df[col] = export_df[col].dt.strftime("%Y-%m-%d")
        export_df = export_df.fillna("")

        rows = [export_df.columns.tolist()] + export_df.astype(str).values.tolist()
        if tab_name in existing:
            ws = existing[tab_name]
            try:
                ws.freeze(rows=0, cols=0)
            except Exception:
                pass
            ws.clear()
            ws.resize(rows=max(len(rows), 1), cols=max(len(export_df.columns), 1))
        else:
            ws = spreadsheet.add_worksheet(
                title=tab_name,
                rows=max(len(rows), 1),
                cols=max(len(export_df.columns), 1),
            )
        ws.update(rows, value_input_option="USER_ENTERED")
        try:
            ws.format(
                "1:1",
                {
                    "backgroundColor": {"red": 0.17, "green": 0.32, "blue": 0.51},
                    "textFormat": {
                        "bold": True,
                        "foregroundColor": {"red": 1.0, "green": 1.0, "blue": 1.0},
                    },
                },
            )
            ws.freeze(rows=1)
        except Exception:
            pass

    return SheetsSyncResult(
        synced=True,
        spreadsheet_url=spreadsheet.url,
        method="gspread_tab_sync",
        message=f"Successfully synced {len(tabs)} tabs to Google Sheets: {spreadsheet.url}",
    )


def sync_to_google_sheets(
    summary_df: pd.DataFrame,
    campaign_df: pd.DataFrame,
    classified_crm_df: pd.DataFrame,
    daily_df: pd.DataFrame,
    credentials_path: str | None = None,
    spreadsheet_id: str | None = None,
    share_email: str | None = None,
    extra_tabs: dict[str, pd.DataFrame] | None = None,
    excel_path: str | Path | None = None,
    credentials_json: str | None = None,
) -> SheetsSyncResult:
    """Sync report tabs to Google Sheets if Service Account credentials are available.

    Prefers uploading/updating the formula-driven `.xlsx` workbook via Google Drive
    API so all Excel formulas, conditional formatting, and charts carry over natively.
    Falls back to idempotent `gspread` tab sync when Drive API client isn't installed.
    Never claims synchronization succeeded if credentials or client libraries are missing.
    """
    creds_path = (
        credentials_path
        if credentials_path is not None
        else os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "").strip()
    )
    creds_json = (
        credentials_json
        if credentials_json is not None
        else os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    )
    target_sheet_id = (
        spreadsheet_id
        if spreadsheet_id is not None
        else os.getenv("GOOGLE_SHEET_ID", "").strip()
    )
    recipient_email = (
        share_email
        if share_email is not None
        else os.getenv("GOOGLE_SHARE_EMAIL", "").strip()
    )

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds, err = _load_service_account_credentials(creds_path, creds_json, scopes)
    if creds is None:
        return SheetsSyncResult(
            synced=False,
            spreadsheet_url=None,
            method="local_excel_fallback",
            message=f"{err} Local Google Sheets-compatible Excel report generated instead.",
        )

    if excel_path is not None and Path(excel_path).exists():
        try:
            drive_result = _upload_excel_via_drive(
                creds=creds,
                excel_path=Path(excel_path),
                target_sheet_id=target_sheet_id,
                recipient_email=recipient_email,
            )
            if drive_result is not None:
                return drive_result
        except Exception as exc:
            # Fall through to gspread if Drive upload failed, or report cleanly if gspread missing
            drive_error = str(exc)
        else:
            drive_error = None
    else:
        drive_error = None

    try:
        tabs: dict[str, pd.DataFrame] = {
            "Summary": summary_df,
            "Campaign Data": campaign_df,
            "CRM Leads": classified_crm_df,
            "Daily Performance": daily_df,
        }
        if extra_tabs:
            tabs.update(extra_tabs)
        return _sync_tabs_via_gspread(
            creds=creds,
            tabs=tabs,
            target_sheet_id=target_sheet_id,
            recipient_email=recipient_email,
        )
    except ImportError as exc:
        extra = f" Drive upload error: {drive_error}." if drive_error else ""
        return SheetsSyncResult(
            synced=False,
            spreadsheet_url=None,
            method="local_excel_fallback",
            message=(
                f"Required Google Sheets client library not installed ({exc}).{extra} "
                "Install gspread and google-api-python-client to enable live sync."
            ),
        )
    except Exception as exc:
        return SheetsSyncResult(
            synced=False,
            spreadsheet_url=None,
            method="local_excel_fallback",
            message=f"Google Sheets API sync failed ({exc}). Local Excel report remains available.",
        )
