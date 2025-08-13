# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Zoom Chat Log Analysis tool that analyzes zoom chat logs to gain insights into student behavior and participation in online classes. The tool can be run via command line, local web server, or deployed live.

## Repository Structure

The repository uses an alpha/beta/release folder structure:
- **alpha/**: Development and testing environment for any edits or updates
- **beta/**: Pre-production testing for potential live updates
- **release/**: Stable production version that should always work
- **script/**: Additional utility scripts and results

The current working directory is the `alpha` folder, which contains the active development version.

## Core Components

### Template-Based Code Generation
The codebase uses a template system to generate different versions of the analysis tool:
- `zoom_chat_analysis_template.py`: Master template containing all functionality
- Functions ending with `_web`: Included in web versions only
- Functions ending with `_cmdln`: Included in command-line version only
- Functions without suffixes: Included in all versions

### Generated Files
- `zoom_chat_analysis.py`: Command-line version
- `zoom_chat_analysis_web.py`: Live web server version
- `zoom_chat_analysis_web_local.py`: Local web server version

## Common Development Commands

### Generate Files from Template
```bash
python3 generate_files_from_template.py zoom_chat_analysis_template.py
```

### Run Command-Line Analysis
```bash
python3 zoom_chat_analysis.py chat_log_file.txt
```

### Check for DOS Line Endings (Important for Live Deployment)
```bash
cat -A filename
```

## Key Architecture Patterns

### Chat Entry Structure
The core data structure is the `ChatEntry` class which represents individual chat messages with:
- author, anon_author_id, message, timestamp, raw_chat_line

### Analysis Types
The tool provides multiple analyses:
- Number of messages per user with first/last timestamps
- Number of messages per minute of the session
- Overall metrics (unique users, total messages, active participation threshold)
- Messages grouped by user and timestamp
- Original chat log display

### File Processing
- Input: Zoom chat log files (.txt) in default format
- Output: Results stored in `/results/filename/` directory with CSV and text files
- Web versions generate HTML output directly

### Deployment Considerations
- Live deployment requires proper shebang configuration (`#!/usr/bin/env python3` for UCR servers vs local paths)
- Windows development requires checking for hidden DOS characters before live deployment
- Web versions use CGI for server interaction

## Dependencies
Uses only Python standard libraries:
- cgi, csv, datetime, html, os, pathlib, re, uuid
- argparse for command-line interface
- collections (Counter, defaultdict) for data processing

## Testing
Sample files are provided in `sample_files/` directory for testing functionality.