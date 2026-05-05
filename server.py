#!/usr/bin/env python3
"""
VNeGP Agent for macOS — A Python replacement for the Windows-only VNeGP Client Agent.

This server listens on localhost:1234 and handles file download requests
from the national procurement website (muasamcong.mpi.gov.vn).

Usage:
    python3 server.py [--port 1234] [--download-dir ~/Downloads]
"""

import argparse
import asyncio
import io
import json
import logging
import os
import platform
import signal
import ssl
import sys
import time
import urllib.parse
import zipfile
from datetime import datetime
from pathlib import Path

# Fix stdout encoding for Windows terminals (cp1252 doesn't support Unicode)
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import aiohttp
from aiohttp import web

# ── Logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("vnegp")

# ── Constants ────────────────────────────────────────────────────────────────

EGP_BASE = "https://muasamcong.mpi.gov.vn"
EGP_FILE_DOWNLOAD = f"{EGP_BASE}/o/egp-portal-contractor-selection-v2/services/contractor/selection/download/file"
EGP_FILE_ENTRY = f"{EGP_BASE}/documents"
DEFAULT_PORT = 1234
CHUNK_SIZE = 64 * 1024  # 64 KB


# ── SSL context for e-GP server ──────────────────────────────────────────────
# muasamcong.mpi.gov.vn uses weak DH keys that Python's default SSL rejects
# with "DH_KEY_TOO_SMALL". We create a permissive SSL context.

def create_ssl_context() -> ssl.SSLContext:
    """Create an SSL context that tolerates the e-GP server's weak DH keys."""
    ctx = ssl.create_default_context()
    ctx.set_ciphers("DEFAULT:@SECLEVEL=0")  # Allow weaker DH keys (Windows needs 0)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def create_download_session() -> aiohttp.ClientSession:
    """Create an aiohttp session pre-configured for e-GP downloads."""
    connector = aiohttp.TCPConnector(ssl=create_ssl_context())
    return aiohttp.ClientSession(connector=connector)


# ── Download history (in-memory, served to the web UI) ───────────────────────

download_history: list[dict] = []
server_start_time: float = 0.0
total_bytes_downloaded: int = 0


def add_history(filename: str, size: int, status: str, error: str = ""):
    """Record a download event."""
    global total_bytes_downloaded
    entry = {
        "id": len(download_history) + 1,
        "filename": filename,
        "size": size,
        "status": status,
        "error": error,
        "timestamp": datetime.now().isoformat(),
    }
    download_history.insert(0, entry)
    if status == "success":
        total_bytes_downloaded += size
    # Keep last 500 entries
    if len(download_history) > 500:
        download_history.pop()
    return entry


# ── File download helpers ────────────────────────────────────────────────────

async def download_single_file(
    session: aiohttp.ClientSession,
    file_id: str,
    download_dir: Path,
    filename: str | None = None,
) -> tuple[str, int]:
    """
    Download a single file from the e-GP system.
    
    The e-GP system uses Liferay's document library.  Files can be fetched via:
      GET /documents/<groupId>/<folderId>/<filename>/<uuid>
    or via the contractor-selection API which accepts a fileId parameter.
    
    We try the direct download endpoint first, and fall back to document library.
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Referer": EGP_BASE + "/",
    }

    # Strategy 1: Try the direct download API with fileId
    download_url = f"{EGP_BASE}/o/egp-portal-contractor-selection-v2/services/contractor/selection/download/file?fileId={file_id}"
    
    log.info(f"⬇  Downloading file: {file_id}")
    log.info(f"   URL: {download_url}")

    try:
        async with session.get(download_url, headers=headers, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=300)) as resp:
            if resp.status == 200:
                # Try to get filename from Content-Disposition header
                if not filename:
                    cd = resp.headers.get("Content-Disposition", "")
                    if "filename=" in cd:
                        filename = cd.split("filename=")[-1].strip('"').strip("'")
                    elif "filename*=" in cd:
                        # RFC 5987 encoding
                        parts = cd.split("filename*=")[-1]
                        if "''" in parts:
                            filename = urllib.parse.unquote(parts.split("''")[-1])
                
                if not filename:
                    filename = f"file_{file_id[:8]}"

                # Sanitize filename
                filename = sanitize_filename(filename)
                filepath = download_dir / filename

                # Handle duplicate names
                filepath = get_unique_filepath(filepath)

                total_size = 0
                with open(filepath, "wb") as f:
                    async for chunk in resp.content.iter_chunked(CHUNK_SIZE):
                        f.write(chunk)
                        total_size += len(chunk)

                log.info(f"   ✅ Saved: {filepath} ({format_size(total_size)})")
                return str(filepath), total_size
            else:
                log.warning(f"   ⚠  Status {resp.status} from download API, trying fallback...")
    except Exception as e:
        log.warning(f"   ⚠  Download API failed: {e}, trying fallback...")

    # Strategy 2: Try Liferay document library URL patterns
    fallback_urls = [
        f"{EGP_BASE}/documents/portlet_file_entry/{file_id}",
        f"{EGP_BASE}/documents/{file_id}",
        f"{EGP_BASE}/c/portal/document_library/get_file?uuid={file_id}",
    ]

    for url in fallback_urls:
        try:
            async with session.get(url, headers=headers, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=300)) as resp:
                if resp.status == 200:
                    content_type = resp.headers.get("Content-Type", "")
                    # Skip HTML error pages
                    if "text/html" in content_type and not filename:
                        continue

                    if not filename:
                        cd = resp.headers.get("Content-Disposition", "")
                        if "filename=" in cd:
                            filename = cd.split("filename=")[-1].strip('"').strip("'")
                    
                    if not filename:
                        filename = f"file_{file_id[:8]}"

                    filename = sanitize_filename(filename)
                    filepath = download_dir / filename
                    filepath = get_unique_filepath(filepath)

                    total_size = 0
                    with open(filepath, "wb") as f:
                        async for chunk in resp.content.iter_chunked(CHUNK_SIZE):
                            f.write(chunk)
                            total_size += len(chunk)

                    log.info(f"   ✅ Saved (fallback): {filepath} ({format_size(total_size)})")
                    return str(filepath), total_size
        except Exception:
            continue

    raise RuntimeError(f"All download strategies failed for file: {file_id}")


# ── Utility functions ────────────────────────────────────────────────────────

def sanitize_filename(name: str) -> str:
    """Remove or replace invalid filename characters."""
    invalid_chars = '<>:"/\\|?*'
    for c in invalid_chars:
        name = name.replace(c, "_")
    # Remove leading/trailing whitespace and dots
    name = name.strip().strip(".")
    return name or "downloaded_file"


def get_unique_filepath(filepath: Path) -> Path:
    """If file already exists, append a number."""
    if not filepath.exists():
        return filepath
    stem = filepath.stem
    suffix = filepath.suffix
    parent = filepath.parent
    counter = 1
    while True:
        new_path = parent / f"{stem} ({counter}){suffix}"
        if not new_path.exists():
            return new_path
        counter += 1


def format_size(size_bytes: int) -> str:
    """Human-readable file size."""
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


# ── HTTP Request Handlers ────────────────────────────────────────────────────

async def handle_single_download(request: web.Request) -> web.Response:
    """
    Handle single file download.
    GET /api/download/file/browser/public?fileId=<uuid>
    """
    file_id = request.query.get("fileId", "")
    if not file_id:
        return web.json_response({"error": "Missing fileId parameter"}, status=400)

    download_dir = request.app["download_dir"]

    try:
        async with create_download_session() as session:
            filepath, size = await download_single_file(session, file_id, download_dir)
        
        entry = add_history(os.path.basename(filepath), size, "success")
        
        # Return success - the browser just needs to know the download started
        return web.json_response({
            "status": "success",
            "message": f"File saved to {filepath}",
            "filename": os.path.basename(filepath),
            "size": size,
        })
    except Exception as e:
        log.error(f"   ❌ Download failed: {e}")
        add_history(f"file_{file_id[:8]}", 0, "error", str(e))
        return web.json_response({"error": str(e)}, status=500)


async def handle_multi_download(request: web.Request) -> web.Response:
    """
    Handle multiple file download (zip).
    GET /api/download/files/browser/public?mapFiles=<json>&fileName=<zipname>
    """
    map_files_raw = request.query.get("mapFiles", "")
    zip_filename = request.query.get("fileName", "download.zip")

    if not map_files_raw:
        return web.json_response({"error": "Missing mapFiles parameter"}, status=400)

    try:
        map_files: dict = json.loads(map_files_raw)
    except json.JSONDecodeError:
        return web.json_response({"error": "Invalid mapFiles JSON"}, status=400)

    download_dir = request.app["download_dir"]
    zip_filename = sanitize_filename(zip_filename)

    log.info(f"📦 Downloading {len(map_files)} files as {zip_filename}")

    downloaded_files: list[tuple[str, bytes]] = []
    errors: list[str] = []

    async with create_download_session() as session:
        for file_id, original_name in map_files.items():
            try:
                # Download to a temp location first
                temp_path = download_dir / f".tmp_{file_id[:8]}"
                filepath, size = await download_single_file(
                    session, file_id, download_dir, filename=f".tmp_{file_id[:8]}"
                )
                with open(filepath, "rb") as f:
                    content = f.read()
                downloaded_files.append((original_name, content))
                os.remove(filepath)
            except Exception as e:
                log.error(f"   ❌ Failed to download {original_name}: {e}")
                errors.append(f"{original_name}: {e}")

    if not downloaded_files:
        add_history(zip_filename, 0, "error", "All files failed to download")
        return web.json_response({"error": "All files failed to download", "details": errors}, status=500)

    # Create ZIP file
    zip_path = download_dir / zip_filename
    zip_path = get_unique_filepath(zip_path)

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in downloaded_files:
            zf.writestr(sanitize_filename(name), content)

    zip_data = zip_buffer.getvalue()
    with open(zip_path, "wb") as f:
        f.write(zip_data)

    total_size = len(zip_data)
    log.info(f"   ✅ ZIP saved: {zip_path} ({format_size(total_size)}, {len(downloaded_files)} files)")
    
    entry = add_history(zip_filename, total_size, "success")
    if errors:
        entry["partial_errors"] = errors

    return web.json_response({
        "status": "success",
        "message": f"ZIP saved to {zip_path}",
        "filename": zip_filename,
        "size": total_size,
        "filesCount": len(downloaded_files),
        "errors": errors,
    })


async def handle_health(request: web.Request) -> web.Response:
    """Health check endpoint for the web UI."""
    uptime = time.time() - server_start_time
    return web.json_response({
        "status": "running",
        "version": "1.0.0",
        "uptime": int(uptime),
        "port": request.app["port"],
        "downloadDir": str(request.app["download_dir"]),
        "platform": platform.system(),
        "totalDownloads": len(download_history),
        "totalBytes": total_bytes_downloaded,
        "successCount": sum(1 for h in download_history if h["status"] == "success"),
        "errorCount": sum(1 for h in download_history if h["status"] == "error"),
    })


async def handle_history(request: web.Request) -> web.Response:
    """Return download history for the web UI."""
    limit = int(request.query.get("limit", "50"))
    return web.json_response(download_history[:limit])


async def handle_clear_history(request: web.Request) -> web.Response:
    """Clear download history."""
    global download_history, total_bytes_downloaded
    download_history = []
    total_bytes_downloaded = 0
    return web.json_response({"status": "cleared"})


async def handle_settings(request: web.Request) -> web.Response:
    """Get/update settings."""
    if request.method == "GET":
        return web.json_response({
            "downloadDir": str(request.app["download_dir"]),
            "port": request.app["port"],
        })
    elif request.method == "POST":
        data = await request.json()
        if "downloadDir" in data:
            new_dir = Path(data["downloadDir"]).expanduser()
            if new_dir.exists() and new_dir.is_dir():
                request.app["download_dir"] = new_dir
                log.info(f"📁 Download directory changed to: {new_dir}")
                return web.json_response({"status": "updated", "downloadDir": str(new_dir)})
            else:
                return web.json_response({"error": "Directory does not exist"}, status=400)
        return web.json_response({"error": "No valid settings provided"}, status=400)


async def handle_open_folder(request: web.Request) -> web.Response:
    """Open the download folder in Finder/Explorer."""
    download_dir = request.app["download_dir"]
    system = platform.system()
    try:
        if system == "Darwin":
            os.system(f'open "{download_dir}"')
        elif system == "Windows":
            os.system(f'explorer "{download_dir}"')
        elif system == "Linux":
            os.system(f'xdg-open "{download_dir}"')
        return web.json_response({"status": "opened"})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


# ── CORS middleware ──────────────────────────────────────────────────────────

@web.middleware
async def cors_middleware(request: web.Request, handler):
    """Allow cross-origin requests from muasamcong.mpi.gov.vn."""
    if request.method == "OPTIONS":
        response = web.Response(status=200)
    else:
        try:
            response = await handler(request)
        except web.HTTPException as e:
            response = e

    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Max-Age"] = "86400"
    return response


# ── App factory ──────────────────────────────────────────────────────────────

def create_app(port: int, download_dir: Path) -> web.Application:
    """Create and configure the aiohttp application."""
    app = web.Application(middlewares=[cors_middleware])
    app["port"] = port
    app["download_dir"] = download_dir

    # Static web UI
    web_dir = Path(__file__).parent / "web"
    
    # e-GP Agent API endpoints (mimicking VNeGP Client Agent)
    app.router.add_get("/api/download/file/browser/public", handle_single_download)
    app.router.add_get("/api/download/files/browser/public", handle_multi_download)

    # Management API endpoints
    app.router.add_get("/api/health", handle_health)
    app.router.add_get("/api/history", handle_history)
    app.router.add_post("/api/history/clear", handle_clear_history)
    app.router.add_get("/api/settings", handle_settings)
    app.router.add_post("/api/settings", handle_settings)
    app.router.add_post("/api/open-folder", handle_open_folder)

    # Serve static web UI
    if web_dir.exists():
        app.router.add_static("/", web_dir, show_index=True)

    return app


# ── Entry point ──────────────────────────────────────────────────────────────

def main():
    global server_start_time

    parser = argparse.ArgumentParser(
        description="VNeGP Agent for macOS — Download files from muasamcong.mpi.gov.vn"
    )
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT,
        help=f"Port to listen on (default: {DEFAULT_PORT})"
    )
    parser.add_argument(
        "--download-dir", type=str, default="~/Downloads/VNeGP",
        help="Directory to save downloaded files (default: ~/Downloads/VNeGP)"
    )
    args = parser.parse_args()

    download_dir = Path(args.download_dir).expanduser()
    download_dir.mkdir(parents=True, exist_ok=True)

    server_start_time = time.time()

    app = create_app(args.port, download_dir)

    print()
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║                                                            ║")
    print("║   🇻🇳  VNeGP Agent for macOS                               ║")
    print("║                                                            ║")
    print("║   Replacement for Windows-only VNeGP Client Agent          ║")
    print("║   Compatible with muasamcong.mpi.gov.vn                    ║")
    print("║                                                            ║")
    print(f"║   🌐 Agent:  http://localhost:{args.port:<25}       ║")
    print(f"║   📁 Files:  {str(download_dir):<44}  ║" if len(str(download_dir)) <= 44 else f"║   📁 Files:  {str(download_dir)[:44]}  ║")
    print(f"║   🖥  Web UI: http://localhost:{args.port:<25}       ║")
    print("║                                                            ║")
    print("║   Press Ctrl+C to stop                                     ║")
    print("║                                                            ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print()

    web.run_app(app, host="127.0.0.1", port=args.port, print=None)


if __name__ == "__main__":
    main()
