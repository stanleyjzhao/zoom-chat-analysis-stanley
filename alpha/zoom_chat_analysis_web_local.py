#!/usr/bin/env python3
#test

import cgi
import sys
import csv
import os
import uuid
import re
import html
import datetime as dt
from datetime import date, datetime, time, timedelta
from pathlib import Path
from collections import Counter

import cgitb
cgitb.enable()

# This script generates a tiny webpage based on the CGI standard
print("Content-Type: text/html")     # HTML is following
print()                              # blank line, end of headers

##################################################
# CONSTANTS
##################################################

# Time validation constants
MIN_HOUR = 0
MAX_HOUR = 23
MIN_MINUTE = 0
MAX_MINUTE = 59
MIN_SECOND = 0
MAX_SECOND = 59

# File size limits (bytes)
MAX_FILE_SIZE = 10**6  # 1MB

# Poll detection constants
ROLLING_WINDOW_SIZE = 3
POLL_THRESHOLD_MULTIPLIER = 1.25
MIN_POLL_MESSAGES = 5
POLL_TIME_THRESHOLD_SECONDS = 15

# Hash precision
HASH_PRECISION_DIVISOR = 10**10

##################################################
# CLASS DECLARATIONS
##################################################

class ChatEntry:
    def __init__(self, author, anon_author_id, message, timestamp, raw_chat_line):
        self.author = author
        self.anon_author_id = anon_author_id
        self.message = message
        self.timestamp = timestamp
        self.raw_chat_line = raw_chat_line

##################################################
# READ/WRITE FUNCTIONS #
##################################################

def read_chat_log_file(chat_log_file):
    """ Create a list of the sample uploaded chat log from file path.
    
        Parameters
        ----------
        chat_log_file : `pathlib.Path`: 
            Path to the upload file
    
        Returns
        -------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    """
    return _read_chat_log_common(chat_log_file, is_file_path=True)

def _read_chat_log_common(chat_log_file, is_file_path=True):
    """ Common implementation for reading chat log files.
    
        Parameters
        ----------
        chat_log_file : file path or file-like object
            Source of chat log data
        is_file_path : bool
            True if chat_log_file is a file path, False if file-like object
    
        Returns
        -------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    """
    full_chat_log = []
    
    def sanitize_line(line):
        """Sanitize a text line by removing non-ASCII and escaping HTML"""
        if isinstance(line, bytes):
            line = line.decode(errors="ignore")
        line = line.strip().encode('ascii', 'ignore').decode()
        return html.escape(line)
    
    if is_file_path:
        file_handle = open(chat_log_file, encoding='utf-8', errors='ignore')
    else:
        file_handle = chat_log_file
    
    try:
        # Read first non-empty line
        if is_file_path:
            first_line = file_handle.readline().strip()
            while first_line == '':
                first_line = file_handle.readline().strip()
            curr_line = sanitize_line(first_line)
        else:
            first_line = file_handle.readline()
            curr_line = sanitize_line(first_line)
            while curr_line == '':
                first_line = file_handle.readline()
                curr_line = sanitize_line(first_line)

        # Initialize variables
        author_name = get_user_name(curr_line)
        anon_author_id = hash_user_id(author_name)
        chat_timestamp = get_timestamp(curr_line)
        chat_message = get_chat_message(curr_line, raw_text=False)
        chat_text_line_raw = get_chat_message(curr_line, raw_text=True)

        # Process remaining lines
        for text_line in file_handle:
            curr_line = sanitize_line(text_line)
            
            if curr_line == '':
                continue

            curr_chat_timestamp = get_timestamp(curr_line)

            # If valid message (new timestamp found)
            if curr_chat_timestamp is not None:
                full_chat_log.append(ChatEntry(author_name, anon_author_id, chat_message, chat_timestamp, chat_text_line_raw))
                
                # Start new message
                author_name = get_user_name(curr_line)
                anon_author_id = hash_user_id(author_name)
                chat_timestamp = curr_chat_timestamp
                chat_message = get_chat_message(curr_line, raw_text=False)
                chat_text_line_raw = get_chat_message(curr_line, raw_text=True)
            else:
                # Message continuation
                chat_message += get_chat_message(curr_line, raw_text=True)
                chat_text_line_raw = get_chat_message(curr_line, raw_text=True)

        # Append final message
        full_chat_log.append(ChatEntry(author_name, anon_author_id, chat_message, chat_timestamp, chat_text_line_raw))
        
    finally:
        if is_file_path:
            file_handle.close()
    
    return full_chat_log

def read_chat_log_file_tmp(chat_log_file):
    """ Create a list of the user uploaded chat log from file-like object.
    
        Parameters
        ----------
        chat_log_file : file-like object
            File-like object from uploaded file
    
        Returns
        -------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    """
    return _read_chat_log_common(chat_log_file, is_file_path=False)

##################################################
# OTHER FUNCTIONS #
##################################################

def hash_user_id(user_id):

    """ Convert input val (user id) into a hased value.

        Hash method: 
            1) Convert user_id int into string
            2) Hash the string
            3) Get positive value
            4) Covery value into an int
            5) Get only 10 first values
    
        Parameters
        ----------
        user_id : `str`
            User id to hash
    
        Returns
        -------
        user_id_hashed : `int`
            Hashed user id
    """

    return int(abs(hash(str(user_id))) / HASH_PRECISION_DIVISOR)

def get_timestamp(text_line):

    """ Extract timestamp from the current chat log text line.
    
        Parameters
        ----------
        text_line : `str`
            Single text line from the uploaded chat log
    
        Returns
        -------
        timestamp : `datetime.time`
            timestamp for the chat log text line.
    """

    # Expect HH:MM:SS
    chat_log_hour = text_line[0:2]
    chat_log_minute = text_line[3:5]
    chat_log_second = text_line[6:8]

    # If proper timestamp given -- 'normal' message, otherwise newline
    if chat_log_hour.isdigit() and chat_log_minute.isdigit() and chat_log_second.isdigit():
        # SANITIZE
        if (int(chat_log_hour) >= MIN_HOUR and int(chat_log_hour) <= MAX_HOUR and 
           int(chat_log_minute) >= MIN_MINUTE and int(chat_log_minute) <= MAX_MINUTE and
           int(chat_log_second) >= MIN_SECOND and int(chat_log_second) <= MAX_SECOND):
            return time(int(chat_log_hour), int(chat_log_minute), int(chat_log_second))
        else:
            print('<p>Error. timestamp incorrect format</p>')
            exit()
    else:
        return None

def get_user_name(text_line):

    """ Extract username from the current chat log text line.
    
        Parameters
        ----------
        text_line : `str`
            Single text line from the uploaded chat log
    
        Returns
        -------
        username : `str`
            username that submitted the chat log text line.
    """

    user_name = text_line[9:text_line.find(':', 9)].strip()

    # Instance where chat log includes From Author:
    if user_name.find("From") == 0:
        user_name = user_name[len("From")+1:].strip()

    # Instance where private message
    if user_name.find("(Privately)") != -1:
        to_index = user_name.find(" to ")
        user_name = user_name[:to_index-1].strip()

    return user_name

def get_chat_message(text_line, raw_text=False):

    """ Extract chat message from the current chat log text line.
    
        Parameters
        ----------
        text_line : `str`
            Single text line from the uploaded chat log
        raw_text : `bool`
            True if extract ALL text (line consists of only message text), 
            False if extract partial text (line consists of message, timestamp, and username)
    
        Returns
        -------
        chat_message : `str`
            chat message from the chat log text line.
    """

    if raw_text:
        return text_line
    return text_line[text_line.find(':', 9)+2:]

def time_to_minutes(hours, minutes):

    """ Convert time from hours/minutes to total minutes.
    
        Parameters
        ----------
        hours : `int`
            Number of hours
        minutes : `int`
            Number of minutes
    
        Returns
        -------
        total_minutes : `int`
            total number of minutes from the total time.
    """

    return hours*60 + minutes

def name_to_id(name):

    """ Convert name to an id.

        Process: convert all spaces to underlines 
    
        Parameters
        ----------
        name : `str`
            Username to convert
    
        Returns
        -------
        name_id : `str`
            name id without spaces.
    """

    return name.replace(" ", "_").lower()

def sort_dict_by_key(data_dict, dict_key):

    """ Sort dictionary by a given key.
    
        Parameters
        ----------
        data_dict : `dict` [`str`, `str`]
            Dictionary to sort
        dict_key : `str`
            Dictionary key to sort by
    
        Returns
        -------
        data_dict_sorted : `dict` [`str`, `str`]
            Sorted dictionary
    """

    if len(data_dict) == 1:
        return data_dict

    # Natural sort by key
    convert = lambda text: int(text) if text.isdigit() else text.lower() 
    alphanum_key = lambda key: [ convert(c) for c in re.split('([0-9]+)', key) ] 
    sorted_list = sorted(data_dict.items(), key=lambda my_dict: alphanum_key(str(my_dict[1][dict_key])))

    # Generate sorted dict from sorted list
    sorted_dict = {}
    for x in sorted_list:
        sorted_dict[x[0]] = x[1]

    return sorted_dict

def get_user_mapping_dict(full_chat_log):

    """ Generate map for users (id to anonymous id).
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        users_map_by_id : `dict` [`str`, `str`]
            Dictionary with mapping between user id and anonymous user id
    """

    users_map_by_id = {}
    for curr_chat_entry in full_chat_log:

        chat_author = curr_chat_entry.author
        chat_author_anon = curr_chat_entry.anon_author_id

        # Already accounted this user
        if chat_author in users_map_by_id.keys():
            continue

        users_map_by_id[chat_author] = {
            'chat_author': chat_author,
            'chat_author_anon': chat_author_anon,
        }

    return users_map_by_id

def get_timestamp_diff(datetime1, datetime2):

    """ Calculate the difference between two datetime.time stamps.
    
        Parameters
        ----------
        datetime1 : `datetime.time`
            First time stamp

        datetime2 : `datetime.time`
            Second time stamp
    
        Returns
        -------
        diff : `datetime.timedelta` 
            Difference between the two timestamps
    """

    date_base = dt.date(1, 1, 1)
    time1 = dt.datetime.combine(date_base, datetime1)
    time2 = dt.datetime.combine(date_base, datetime2)
    diff = time2 - time1
    return diff


##################################################
# CALCULATION/ANALYSIS FUNCTIONS #
##################################################

def calc_num_messages_by_user(full_chat_log):

    """ Calculate the number of messages submitted per unique user.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        messages_by_user : `dict` [`str`, `str`]
            Dictionary of analysis results
    """

    messages_by_user = {}

    # Count number of messages from the current user
    for curr_chat_entry in full_chat_log:
        chat_author = curr_chat_entry.author

        # Initialize dict key:val for key author
        if chat_author not in messages_by_user:
            messages_by_user[chat_author] = {
                'chat_author' : chat_author,
                'num_messages' : 0,
                'first_msg_timestamp' : curr_chat_entry.timestamp,
                'last_msg_timestamp' : curr_chat_entry.timestamp,
            }
        messages_by_user[chat_author]['num_messages'] += 1

        if curr_chat_entry.timestamp < messages_by_user[chat_author]['first_msg_timestamp']:
            messages_by_user[chat_author]['first_msg_timestamp'] = curr_chat_entry.timestamp
        if curr_chat_entry.timestamp > messages_by_user[chat_author]['last_msg_timestamp']: 
            messages_by_user[chat_author]['last_msg_timestamp'] = curr_chat_entry.timestamp

    return messages_by_user


def calc_num_messages_by_minute(full_chat_log):

    """ Calculate the number of messages submitted per minute.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        num_messages_by_min : `dict` [`str`, `str`]
            Dictionary of analysis results
    """

    first_timestamp = full_chat_log[0].timestamp
    last_timestamp = full_chat_log[-1].timestamp

    first_timestamp_minutes = time_to_minutes(first_timestamp.hour, first_timestamp.minute)
    last_timestamp_minutes = time_to_minutes(last_timestamp.hour, last_timestamp.minute)

    # Calculate the total duration (minutes) the chat log covers
    total_minutes = last_timestamp_minutes - first_timestamp_minutes

    num_messages_by_min = {}

    # Init dict of results
    for curr_minute in range(total_minutes+1):
        num_messages_by_min[curr_minute] = {
            'curr_minute' : curr_minute,
            'num_messages' : 0,
        }

    # Count number of messages by minute
    for curr_chat_entry in full_chat_log:
        chat_minutes = time_to_minutes(curr_chat_entry.timestamp.hour, 
                                       curr_chat_entry.timestamp.minute)
        chat_minutes_offset = chat_minutes - first_timestamp_minutes
        num_messages_by_min[chat_minutes_offset]['num_messages'] += 1

    return num_messages_by_min

def calc_num_messages_authors(full_chat_log):

    """ Calculate the number of unique messages by unique users.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        total_data : `dict` [`str`, `str`]
            Dictionary of analysis results
    """

    total_authors = 0
    total_messages = 0
    total_participation_plus_three = 0
    messages_by_user = {}

    # Count number of messages from the current user
    for curr_chat_entry in full_chat_log:
        chat_author = curr_chat_entry.author
        if chat_author not in messages_by_user:
            total_authors += 1
            messages_by_user[chat_author] = {
                'num_messages' : 0,
                'per_messages' : 0,
            }
        messages_by_user[chat_author]['num_messages'] += 1
        total_messages += 1
        if messages_by_user[chat_author]['num_messages'] == 3:
            total_participation_plus_three += 1

    total_data = {
        'total_messages' : total_messages,
        'total_authors' : len(messages_by_user.keys()),
        'total_par_plus_three' : total_participation_plus_three
    }

    return total_data

def generate_chat_entries_by_user(full_chat_log):

    """ Calculate chat log entires by user.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        chat_entries_by_user : `dict` [`str`, `str`]
            Dictionary of analysis results
    """

    chat_entries_by_user = {}

    # Count number of messages from the current user
    for curr_chat_entry in full_chat_log:
        chat_author = curr_chat_entry.author
        if chat_author not in chat_entries_by_user:
            chat_entries_by_user[chat_author] = {
                'chat_author' : chat_author,
                'chat_entries' : []
            }
        chat_entries_by_user[chat_author]['chat_entries'].append(curr_chat_entry)

    return chat_entries_by_user

def calc_polls(full_chat_log):

    """ Calculate which timestamps are poll responses.

    Parameters
    ----------
    full_chat_log : `list` [`ChatEntry`]
        List of all zoom chat log entries stored as ChatEntry objects.

    Returns
    -------
    polltimestamps : `list` [`datetime` HH:MM:SS]
        List of analysis results
    """

    polltimestamps = [] 
    rawtimestamps = []
    timestamps = []
    timecounts = []

    for chat in full_chat_log: 
        rawtimestamps.append(chat.timestamp)

    # dict of unique timestamps and frequency
    c = Counter(rawtimestamps)

    for val in c.values(): 
        timecounts.append(val)

    for time in c.keys():
        timestamps.append(time)

    # Calculate the rolling average of the frequencies
    rollingavg = []
    i = 0
    n = ROLLING_WINDOW_SIZE

    while i < len(timecounts) - (n + 1):
        this_window = timecounts[i : i + n]
        this_window_avg = sum(this_window) / n
        rollingavg.append(this_window_avg)
        i += 1

    # Calculate mean of the rolling average
    mean = 0
    for val in rollingavg:
        mean += val 
    mean = mean / len(rollingavg)

    # Select the index of poll timetamps based on the rolling averages above the mean
    pollindex = []
    for idx, v in enumerate(rollingavg):
        if(v >= POLL_THRESHOLD_MULTIPLIER * mean):
            if(idx < len(rollingavg) - 5):
                pollindex.append(idx - 1)
                pollindex.append(idx)
                pollindex.append(idx + 1)
                pollindex.append(idx + 2)
                pollindex.append(idx + 3)
                pollindex.append(idx + 4)

    polltimestamps = []
    i = 0
    for k, v in c.items():
        if(i in pollindex):
            polltimestamps.append(k)
        i += 1
    
    return polltimestamps

def calc_poll_timestamps_per_minute(full_chat_log): 

    """ Calculate number of poll and non-poll messages per minute.
    
        Parameters
        ----------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    
        Returns
        -------
        num_pollmessage_by_min : `dict` [`str`, `int`, `int`]
            Dictionary of analysis results
    """
    polltimestamps = calc_polls(full_chat_log)

    first_timestamp = full_chat_log[0].timestamp
    last_timestamp = full_chat_log[-1].timestamp

    first_timestamp_minutes = time_to_minutes(first_timestamp.hour, first_timestamp.minute)
    last_timestamp_minutes = time_to_minutes(last_timestamp.hour, last_timestamp.minute)

    # Calculate the total duration (minutes) the chat log covers
    total_minutes = last_timestamp_minutes - first_timestamp_minutes

    num_pollmessage_by_min = {}

    # Init dict of results
    for curr_minute in range(total_minutes+1):
        num_pollmessage_by_min[curr_minute] = {
            'curr_minute' : curr_minute,
            'num_poll' : 0,
            'num_non_poll' : 0,
        }

    # Count number of messages by minute
    for curr_chat_entry in full_chat_log:
        chat_second = curr_chat_entry.timestamp
        chat_minutes = time_to_minutes(curr_chat_entry.timestamp.hour, 
                                       curr_chat_entry.timestamp.minute)
        chat_minutes_offset = chat_minutes - first_timestamp_minutes
        if chat_second in polltimestamps:
            num_pollmessage_by_min[chat_minutes_offset]['num_poll'] += 1
        else:
            num_pollmessage_by_min[chat_minutes_offset]['num_non_poll'] += 1

    return num_pollmessage_by_min

def num_messages_per_timestamp(timestamp, full_chat_log):
    num_message = 0
    for curr_chat_entry in full_chat_log:
        chat_second = curr_chat_entry.timestamp
        if chat_second == timestamp:
            num_message += 1
    return num_message

def calc_num_messages_per_poll(full_chat_log):
    """ Calculate number of messages per poll.

    Parameters
    ----------
    full_chat_log : `list` [`ChatEntry`]
        List of all zoom chat log entries stored as ChatEntry objects.

    Returns
    -------
    num_messages_per_poll : `dict` [`int`, `int`, `datetime`, `datetime`]
        Dictionary of analysis results
    """
    polltimestamps = calc_polls(full_chat_log)
    num_messages_per_poll = {}

    # Declare functions for while loop
    i = 0
    pollcounter = 1
    pollmsg = num_messages_per_timestamp(polltimestamps[i], full_chat_log)
    first_timestamp = polltimestamps[0]
    last_timestamp = polltimestamps[1]

    # Calculate number of messages per poll based on distance between timestamps 
    while i < (len(polltimestamps) - 1):
        difference = get_timestamp_diff(polltimestamps[i], polltimestamps[i+1])
        if difference >= timedelta(seconds=POLL_TIME_THRESHOLD_SECONDS) and pollmsg > MIN_POLL_MESSAGES:
            num_messages_per_poll[pollcounter] = {
                'poll_num' : pollcounter,
                'num_msg' : pollmsg,
                'firsttimestamp' : first_timestamp,
                'lasttimestamp' : last_timestamp
            }
            pollmsg = 0
            pollcounter += 1
            first_timestamp = polltimestamps[i+1]
        last_timestamp = polltimestamps[i+1]
        pollmsg += num_messages_per_timestamp(polltimestamps[i], full_chat_log)
        i += 1
    
    if pollmsg > MIN_POLL_MESSAGES:
        num_messages_per_poll[pollcounter] = {
                    'poll_num' : pollcounter,
                    'num_msg' : pollmsg,
                    'firsttimestamp' : first_timestamp,
                    'lasttimestamp' : last_timestamp
                }

    return num_messages_per_poll

def calc_summary_table_num_messages_per_user(total_users, total_anon_users, are_users_anonymous):
    """Generate a summary table of unique users and number of messages across all chat logs.
    
    Parameters
    ----------
    total_users : list of dict
        List of user message data from each chat log
    total_anon_users : list of dict  
        List of anonymous user mappings from each chat log
    are_users_anonymous : bool
        Whether to use anonymous user names
        
    Returns
    -------
    tableDict : dict
        Dictionary mapping usernames to message counts across all files
    """
    if not total_users:
        return {}
    
    # Collect all unique users across all files
    all_unique_users = set()
    
    # Build user data for each file
    file_data = []
    
    for file_idx, user_dict in enumerate(total_users):
        file_users = {}
        
        for username, user_info in user_dict.items():
            if are_users_anonymous and file_idx < len(total_anon_users):
                # Get anonymous username
                anon_mapping = total_anon_users[file_idx].get(username, {})
                display_name = anon_mapping.get('chat_author_anon', username)
            else:
                display_name = username
            
            # Get message count
            message_count = user_info.get('num_messages', 0)
            file_users[display_name] = message_count
            all_unique_users.add(display_name)
        
        file_data.append(file_users)
    
    # Build final table with all users across all files
    tableDict = {}
    
    for user in sorted(all_unique_users):
        message_counts = []
        for file_users in file_data:
            # Get message count for this user in this file (0 if not present)
            count = file_users.get(user, 0)
            message_counts.append(count)
        
        tableDict[user] = message_counts
    
    return tableDict

def calculate_participation_scores(total_users, full_chat_logs, full_points_threshold, spread_penalty_threshold, drop_lowest_count):
    """Calculate participation scores for each user based on specified criteria.
    
    Parameters
    ----------
    total_users : list of dict
        List of user message data from each chat log
    full_chat_logs : list
        List of chat log data for calculating time spreads
    full_points_threshold : int
        Minimum number of messages needed for full points
    spread_penalty_threshold : float
        Minimum percentage of class time user must cover (0.0-1.0)
    drop_lowest_count : int
        Number of lowest scores to drop from calculation
        
    Returns
    -------
    participation_scores : dict
        Dictionary mapping usernames to participation scores
    """
    if not total_users or not full_chat_logs:
        return {}
    
    participation_scores = {}
    
    # Calculate class duration for each session
    session_durations = []
    for chat_log in full_chat_logs:
        if chat_log:
            first_timestamp = chat_log[0].timestamp
            last_timestamp = chat_log[-1].timestamp
            duration = get_timestamp_diff(first_timestamp, last_timestamp)
            session_durations.append(duration.total_seconds())
        else:
            session_durations.append(0)
    
    # Collect all users across all sessions
    all_users = set()
    for user_dict in total_users:
        all_users.update(user_dict.keys())
    
    # Calculate scores for each user
    for username in all_users:
        user_session_scores = []
        
        # Calculate score for each session
        for session_idx, user_dict in enumerate(total_users):
            if username in user_dict and session_idx < len(full_chat_logs):
                user_info = user_dict[username]
                message_count = user_info.get('num_messages', 0)
                first_msg_time = user_info.get('first_msg_timestamp')
                last_msg_time = user_info.get('last_msg_timestamp')
                
                # Start with base score based on message count
                if message_count >= full_points_threshold:
                    base_score = 100.0
                else:
                    base_score = (message_count / full_points_threshold) * 100.0
                
                # Apply spread penalty if applicable
                if first_msg_time and last_msg_time and session_durations[session_idx] > 0:
                    user_duration = get_timestamp_diff(first_msg_time, last_msg_time).total_seconds()
                    spread_percentage = user_duration / session_durations[session_idx]
                    
                    if spread_percentage < spread_penalty_threshold:
                        # Apply penalty - reduce score proportionally
                        penalty_factor = spread_percentage / spread_penalty_threshold
                        base_score *= penalty_factor
                
                user_session_scores.append(max(1.0, min(100.0, base_score)))
            else:
                # User didn't participate in this session
                user_session_scores.append(0.0)
        
        # Apply drop lowest logic
        if drop_lowest_count > 0 and len(user_session_scores) > drop_lowest_count:
            # Sort scores and drop the lowest ones
            sorted_scores = sorted(user_session_scores, reverse=True)
            final_scores = sorted_scores[:-drop_lowest_count] if drop_lowest_count < len(sorted_scores) else sorted_scores
            participation_score = sum(final_scores) / len(final_scores) if final_scores else 1.0
        else:
            # No dropping, use average of all scores
            participation_score = sum(user_session_scores) / len(user_session_scores) if user_session_scores else 1.0
        
        # Ensure score is on 1-100 scale
        participation_score = max(1.0, min(100.0, participation_score))
        participation_scores[username] = round(participation_score, 1)
    
    return participation_scores

##################################################
# WEBSITE FUNCTIONS #
##################################################

def print_html_introduction(unique_id):

    """ Print the HTML to display the top introduction on the page.
    
        Parameters
        ----------
        unique_id : `str`
            Unique ID to represent the current user session.
    
        Returns
        -------
        none
    """

    analysis_start_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f'<h2>UCR - Zoom Chat Log Analysis Results ({analysis_start_time})</h2>')
    print('''
    <ul>
        <li>Click on accordian sections to expand analysis results</li>
        <li>Click on table headers to sort results (<i class="fas fa-long-arrow-alt-up"></i> ascending, <i class="fas fa-long-arrow-alt-down"></i> descending)</li>
    </ul>
    ''')
    print("<p>Questions? Email: analysis-support@cs.ucr.edu</p>")
    print(f'<a class="download_link" href=javascript:download_all_tables("{unique_id}")>Download all results</a>')
    print('<hr id="seperator">')

def print_html_head():

    """ Print the HTML to display the head section of the html page.
    
        Parameters
        ----------
        unique_id : `str`
            Unique ID to represent the current user session.
    
        Returns
        -------
        none
    """

    print('<head>')
    print('''
        <title>Zoom Chat Analysis</title>
        <meta charset="utf-8">
        <script src="https://ajax.googleapis.com/ajax/libs/jquery/3.1.0/jquery.min.js"></script>
        <link rel="stylesheet" href="https://use.fontawesome.com/releases/v5.7.0/css/all.css" integrity="sha384-lZN37f5QGtY3VHgisS14W3ExzMWZxybE1SJSEsQp9S+oqd12jhcu+A56Ebc1zFSJ" crossorigin="anonymous">
    ''')
    print_html_style()
    print('</head>')

def print_html_style():

    """ Print the CSS to render on the page.
    
        Parameters
        ----------
        none
    
        Returns
        -------
        none
    """

    print('''
    <style>

    /* Set global css variables */
    :root {
        --color-ucr-blue: #003DA5;
        --color-ucr-yellow: #FFB81C;

        --switch-width: 40px;
        --switch-height: 20px;
        --switch-v-padding: 1px;
        --switch-h-padding: 1px; 

        --toggle-width: calc(var(--switch-height) - calc(var(--switch-v-padding) * 2));
        --toggle-height: calc(var(--switch-height) - calc(var(--switch-v-padding) * 2));
    }

    html {
        width: 100%;
    }

    body {
        font-family: Arial, sans-serif;
        font-size: 14px;
        color: #141414;
        margin: 20px 20px 10px 20px;
    }

    .content {
        /* 
        Calculations: VH(100%) - BM(30px) - FH(50px) - FP(20px)
        - View height: 100vh
        - body margins (top + bottom): 30px (20px + 10px) 
        - footer height: 50px
        - footer top-padding: 20px
        */ 
        min-height: calc(100vh - 100px);
    }

    .footer {
        padding-top: 20px;
        height: 50px;
    }

    a {
        color: #337ab7;
        text-decoration: none;
    }

    /* Style tables */
    table {
        border-collapse: collapse;
        width: 100%;
    }

    thead tr {
        background-color: #f2f2f2;;
    }

    tbody tr:nth-child(even) {
        background-color: #f2f2f2;
    }

    th, td {
        text-align: left;
        padding: 6px;
        font-size: 14px;
    }

    /* Style line seperator */
    #seperator {
        height: 2px;
        border-width: 0; 
        color: gray; 
        background-color: gray;
    }

    /* Style the buttons that are used to open and close the accordion panel */
    .accordion {
        background-color: #222;
        color: white;
        cursor: pointer;
        padding: 18px;
        width: 100%;
        text-align: left;
        border: none;
        outline: none;
        transition: 0.4s;
        margin-bottom: 2px;
    }

    .accordion:first-child {
        margin-top: 2px !important;
    }

    /* Add styling to accordian button if clicked, and when hover */
    .active, .accordion:hover {
        background-color: #ccc;
        background-color: #616161;
    }

    /* Style the accordion panel. Note: hidden by default */
    .panel {
        /*padding: 0 18px;*/
        margin: 0 10px;
        background-color: white;
        display: none;
        overflow: hidden;
    }

    .table_header_sort:hover {
        background-color: #E0E0E0;
        cursor: pointer; 
    }

    .download_link:hover {
        color: #85afd4;
    }

    /* Style toggle switches to open main chat log analysis data sections */

    /* Style switch total container */
    .switch {
        position: relative;
        display: inline-block;
        width: var(--switch-width);
        height: var(--switch-height);
    }

    /* Remove default checkbox look */
    .switch input { 
        opacity: 0;
        width: 0;
        height: 0;
    }

    /* Style switch background slider */
    .slider {
        position: absolute;
        cursor: pointer;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background-color: #ccc;
        background-color: #C1C6C8;
        -webkit-transition: .4s;
        transition: .4s;
    }

    .slider:before {
        position: absolute;
        content: "";
        height: var(--toggle-height);
        width: var(--toggle-width);
        left: var(--switch-h-padding);
        bottom: var(--switch-v-padding);
        background-color: white;
        -webkit-transition: .4s;
        transition: .4s;
    }

    input:checked + .slider {
        background-color: #ffb81c;
    }

    input:focus + .slider {
        box-shadow: 0 0 1px #2196F3;
    }

    /* Move the slider when toggled */
    input:checked + .slider:before {
        /*-webkit-transform: translateX(20px);*/
        /*-ms-transform: translateX(20px);*/
        /*transform: translateX(20px);*/

        -webkit-transform: translateX(calc(var(--switch-width) - calc(var(--toggle-width) + var(--switch-h-padding) * 2)));
        -ms-transform: translateX(calc(var(--switch-width) - calc(var(--toggle-width) + var(--switch-h-padding) * 2)));
        transform: translateX(calc(var(--switch-width) - calc(var(--toggle-width) + var(--switch-h-padding) * 2)));
    }

    /* Style a rounded slider */
    .slider.round {
        border-radius: 34px;
    }

    .slider.round:before {
        border-radius: 50%;
    }

    /* Class to toggle display of the element */
    .hide {
        display: none;
    }

    /* Stlye chat log data containers and elements */

    .chat-log-main-container {
        margin-bottom: 3px;
    }

    .chat-log-header-container {
        background-color: #003dA5; 
        height: 40px;
    }

    .chat-log-header {
        display: flex; 
        align-items: center; 
        height: 100%; 
        margin-bottom: 1px;
    }

    .chat-log-header-title {
        margin-left: 10px;
        color: white;
    }

    .chat-log-data-container {
        margin-left: 10px; 
    }

    .sort-icon {
        float: left;
    }

    </style>
    ''')

def print_html_footer():

    """ Print the HTML to render the footer on the page.
    
        Parameters
        ----------
        none
    
        Returns
        -------
        none
    """

    print('''
        <footer class="footer" id="footer">
            <span>Questions: analysis-support@cs.ucr.edu</span><br>
            <span>&copy; 2021 
            <a href="https://stanleyjzhao.github.io/" target="_blank">Stanley Zhao</a> and 
            <a href="https://www.cs.ucr.edu/~vahid/" target="_blank">Frank Vahid</a>. ALL RIGHTS RESERVED.</span><br>
            <span><a href="https://www.ucr.edu/" target="_blank">University of California, Riverside.</a></span>
        </footer>
    ''')

def print_html_scripts(unique_id):

    """ Print the javascript to render on the page.
    
        Parameters
        ----------
        unique_id : `str`
            Unique ID to represent the current user session.
    
        Returns
        -------
        none
    """

    print('<script>')

    
    print('''
    var acc = document.getElementsByClassName("accordion");

    for (var i = 0; i < acc.length; ++i) {
        acc[i].addEventListener("click", function() {
            this.classList.toggle("active");

            var acc_icon = document.getElementById(this.id + '_icon');
            acc_icon.classList.toggle("fa-caret-up");
            acc_icon.classList.toggle("fa-caret-down");

            var panel = this.nextElementSibling;
            if (panel.style.display === "block") {
                panel.style.display = "none";
            } else {
                panel.style.display = "block";
            }
        });
    }

    /* Set first accordian to active */
    /* 
    var accordian_1 = acc[0];
    var accordian_icon_1 = document.getElementById(accordian_1.id + '_icon');
    var panel_1 = accordian_1.nextElementSibling;

    accordian_1.classList.add("active");
    panel_1.style.display = "block";
    accordian_icon_1.classList.toggle("fa-caret-up");
    accordian_icon_1.classList.toggle("fa-caret-down");
    */
    ''')

    print('</script>')

    print('<script>')

    print('''
    function expand_chat_log_div(chat_log_toggle_id, chat_log_data_container_id) {

        if (document.getElementById(chat_log_toggle_id).checked) {
            /*document.getElementById(chat_log_data_container_id).style.display = "block";*/
            document.getElementById(chat_log_data_container_id).classList.remove("hide");
        }
        else {
            /*document.getElementById(chat_log_data_container_id).style.display = "none";*/
            document.getElementById(chat_log_data_container_id).classList.add("hide");
        }
    }
    ''')

    print('''
    function get_html_table_keys(table_id) {
        var html_table = document.getElementById(table_id);
        let table_keys = []
        
        // Get table header row data
        var table_first_row = html_table.rows.item(0).cells;
        for (var i = 0; i < table_first_row.length; ++i) {
            table_keys.push(table_first_row.item(i).id);
        }

        return table_keys;
    }
    ''')

    print('''
    function get_html_table_data(table_id) {
        var html_table = document.getElementById(table_id);
        var table_keys = get_html_table_keys(table_id);

        let table_data = []

        // Loop through all table rows, skipping header rows   
        for (var i = 1; i < html_table.rows.length; ++i) {

            // Get cells of current row
            var table_row = html_table.rows.item(i).cells;

            table_row_dict = {}
            // Loop through each cell in current row
             for (var j = 0; j < table_row.length; ++j) {
                // key: column header, val: column cell data
                table_row_dict[table_keys[j]] = table_row.item(j).innerHTML;
            }
            table_data.push(table_row_dict)
        }

        return table_data
    }
    ''')

    print('''
    function sort_table_by_column(table_id, col_name) {

        // Get table
        var html_table = document.getElementById(table_id);

        // Get table info
        var table_keys = get_html_table_keys(table_id)
        var table_data = get_html_table_data(table_id)
        var table_col_num = table_keys.indexOf(col_name);

        let sort_column_data_ascending = true;

        if (html_table.rows[0].getElementsByTagName("TH")[table_col_num].classList.contains("ascending") ) {
            sort_column_data_ascending = false;
        }
        else {
            sort_column_data_ascending = true;
        }

        // Set sort arrows
        for (i = 0; i <  html_table.rows[0].getElementsByTagName("TH").length; ++i) {
            html_table.rows[0].getElementsByTagName("TH")[i].classList.remove("ascending")
            html_table.rows[0].getElementsByTagName("TH")[i].classList.remove("descending")

            html_table.rows[0].getElementsByTagName("TH")[i].getElementsByTagName("I")[0].classList.remove("fas", "fa-long-arrow-alt-up")
            html_table.rows[0].getElementsByTagName("TH")[i].getElementsByTagName("I")[0].classList.remove("fas", "fa-long-arrow-alt-down")

        }
        if (sort_column_data_ascending) {
            html_table.rows[0].getElementsByTagName("TH")[table_col_num].classList.add("ascending")
            html_table.rows[0].getElementsByTagName("TH")[table_col_num].getElementsByTagName("I")[0].classList.add("fas", "fa-long-arrow-alt-up")
        }
        else {
            html_table.rows[0].getElementsByTagName("TH")[table_col_num].classList.add("descending")
            html_table.rows[0].getElementsByTagName("TH")[table_col_num].getElementsByTagName("I")[0].classList.add("fas", "fa-long-arrow-alt-down")
        }

        sort_column_data_ascending = !sort_column_data_ascending;
        column_sort(table_data, sort_column_data_ascending, col_name);
        load_table(table_id, table_data);
    }
    ''')

    print('''
    function column_sort(table_data, sort_ascending, col_name) {
        table_data = table_data.sort((val_1, val_2) => {
            // return sort_ascending ? val_1[col_name] - val_2[col_name] : val_2[col_name] - val_1[col_name]
            // return sort_ascending ? val_1[col_name].localeCompare(val_2[col_name], undefined, {numeric: true}) : val_2[col_name].localeCompare(val_1[col_name], undefined, {numeric: true})
            return sort_ascending ? val_2[col_name].localeCompare(val_1[col_name], undefined, {numeric: true}) : val_1[col_name].localeCompare(val_2[col_name], undefined, {numeric: true})
        });
        return table_data;
    }
    ''')

    print('''
    function load_table(table_id, table_data) {
        const table_body = document.getElementById(table_id + '_body');
        let table_data_html = '';

        for (let data_row of table_data) {
            table_data_html += '<tr>';
            for (var data_col in data_row) {
                table_data_html += '<td>' + data_row[data_col] + '</td>';
            }
            table_data_html += '</tr>'
        }

        table_body.innerHTML = table_data_html;
    }
    ''')

    print('''
    function download_table(data_table_id, unique_id) {
        
        var html_table = document.getElementById(data_table_id);

        // Get table info
        var table_keys = get_html_table_keys(data_table_id);
        var table_data = get_html_table_data(data_table_id);

        var data_rows = [];
        var curr_row;

        var output_data_table = [];

        curr_row = [];
        for (var i = 0; i < table_keys.length; ++i) {
            curr_row.push(table_keys[i]);
        }
        output_data_table.push(curr_row);

        for (var i = 0; i < table_data.length; ++i) {
            curr_row = [];
            for(var key in table_data[i]) {
                curr_row.push(table_data[i][key]);
            }
            output_data_table.push(curr_row);
        }

        $.ajax({
            url: "download_results.py",
            type: "POST",
            data: {
                unique_id : unique_id,
                table_name : data_table_id,
                table_data : JSON.stringify(output_data_table),
            }
        }).done(function() {
            var download_file = "/tmp/" + unique_id + "/" + data_table_id + ".csv"
            var download_file_name = data_table_id + ".csv"
            serve_results_for_download(download_file, download_file_name);
            delete_temp_results_file(unique_id);
        });
    }
    ''')

    print('''
    function download_all_tables(unique_id) {

        var html_tables = document.getElementsByClassName('data_results_table');
        var html_table_ids = []
        for (var i = 0; i < html_tables.length; ++i) {
            html_table_ids.push(html_tables[i].id);
        }

        var output_data_tables_arr = []
        for (var i = 0; i < html_table_ids.length; ++i) {

            // Get table info
            var table_keys = get_html_table_keys(html_table_ids[i]);
            var table_data = get_html_table_data(html_table_ids[i]);

            var data_rows = [];
            var curr_row;

            var output_data_table = [];
            curr_row = [];
            for (var j = 0; j < table_keys.length; ++j) {
                curr_row.push(table_keys[j]);
            }
            output_data_table.push(curr_row);

            for (var j = 0; j < table_data.length; ++j) {
                curr_row = [];
                for(var key in table_data[j]) {
                    curr_row.push(table_data[j][key]);
                }
                output_data_table.push(curr_row);
            }

            output_data_tables_arr.push(output_data_table);
        }

        $.ajax({
            url: "download_results.py",
            type: "POST",
            data: {
                unique_id : unique_id,
                table_name_arr : JSON.stringify(html_table_ids),
                table_data_arr : JSON.stringify(output_data_tables_arr),
            }
        }).done(function() {
            var download_file = "/tmp/" + unique_id + "/zoom_chat_log_analysis_results.zip";
            var download_file_name = "zoom_chat_log_analysis_results.zip";
            serve_results_for_download(download_file, download_file_name);
            delete_temp_results_file(unique_id);
        });
    }
    ''')

    print('''
    function serve_results_for_download(download_file, download_file_name) {
        var download_link = document.createElement("a");
        download_link.setAttribute("href", download_file);
        download_link.setAttribute("download", download_file_name);
        document.body.appendChild(download_link); // Required for FF
        download_link.click();
        download_link.remove();
    }
    ''')

    print('''
    function delete_temp_results_file(unique_id) {
        $.ajax({
            url: "delete_temp_results.py",
            type: "POST",
            data: {
                unique_id : unique_id,
            }
        });
    }
    ''')

    print('''
    </script>
    ''')

def print_html_download_scripts(unique_id, chat_log_ids, data_table_ids):

    """ Print the javascript to control downloading result data.
    
        Parameters
        ----------
        data_table_ids : `list` [`str`]
            List of all data table ids rendered on the page
        unique_id : `str`
            Unique ID to represent the current user session.
    
        Returns
        -------
        none
    """

    print('<script>')
    for chat_log_id in chat_log_ids:
        for table_id in data_table_ids:

            # Prefix used to differentiate chat log result tables
            id_prefix = f'{chat_log_id}-{table_id}'

            print(f'$("#{id_prefix}_download").click(function(e) {{')
            print('e.stopPropagation();')
            print(f'download_table("{id_prefix}_table", "{unique_id}");')
            print('return false')
            print('});')
    
    # Add download handler for Summary Table (no chat_log_id prefix)
    summary_table_id = name_to_id('Summary Table of Number of Messages per Unique User')
    print(f'$("#{summary_table_id}_download").click(function(e) {{')
    print('e.stopPropagation();')
    print(f'download_table("{summary_table_id}_table", "{unique_id}");')
    print('return false')
    print('});')
    
    print('</script>')

def print_html_chat_log_data_container(chat_log_id, curr_chat_log_file_name):

    """ Print the HTML to render container for each chat log data results.
    
        Parameters
        ----------
        chat_log_id : `str`
            Chat log id to seperate elements : chat_log_id + table_id
        curr_chat_log_file_name : `str`
            Name of the current chat log being analyzed
    
        Returns
        -------
        none
    """

    print(f'''
        <div id="{chat_log_id}-container" class="chat-log-main-container">
            <div id="{chat_log_id}-header-container" class="chat-log-header-container">
                <div id="{chat_log_id}-header" class="chat-log-header">
                    <span id="{chat_log_id}-header-title" class="chat-log-header-title"> {curr_chat_log_file_name} </span>
                    <label id="{chat_log_id}-switch" class="switch" style="margin-left: 10px">
                        <input type="checkbox" id="{chat_log_id}-toggle" onclick="expand_chat_log_div('{chat_log_id}-toggle', '{chat_log_id}-data-container')">
                        <span id="{chat_log_id}-slider" class="slider round"></span>
                    </label>
                </div>
            </div>
            <div id="{chat_log_id}-data-container" class="chat-log-data-container hide">

        ''')

def print_html_table_number_of_messages_per_user (
    chat_log_id, table_name, table_id, table_header, num_messages_by_user, 
    are_users_anonymous, users_map_by_id):

    """ Print table of results for number of messages per user analysis.
    
        Parameters
        ----------
        chat_log_id : `str`
            Unique ID assigned to the chat log being displayed
        table_name : `str`
            Unique name assigned to the table being displayed
        table_id : `str`
            Unique ID assigned to the table being displayed
        table_header : `list` [`str`]
            Header row content to be displayed
        num_messages_by_user : `dict` [`str`]
            Dict of data used to populate the table
        are_users_anonymous : `bool`
            Decide what to output based on whether user data is anonymous
        users_map_by_id : `dict` [`str`]
            Dict mapping of user info to anonymous user info
    
        Returns
        -------
        none
    """

    # Generate table - table layout information
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(100*col_width, 2))

    # Prefix used to differentiate chat log result tables
    id_prefix = f'{chat_log_id}-{table_id}'
    
    # Table title button to open accordian of data
    print(
        f'<button id="{id_prefix}_button" class="accordion"> {table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>' 
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    # Table head content (labels and sorting)
    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table" class="data_results_table">')
    print(f'<thead id="{id_prefix}_table_header">')
    print('<tr>')

    for index, col_title in enumerate(table_header): 

        header_html = '<th class="table_header_sort '
        if index == 0:
            header_html += 'ascending'

        curr_col_id = name_to_id(col_title)
        header_html += (
            f' " id="{curr_col_id}"'
            f' onclick="sort_table_by_column(\'{id_prefix}_table\', \'{curr_col_id}\')"'
            f' style="width: {col_width_html}%">'
        )

        # Output sort arrow icon on first column
        if index == 0:
            header_html += '<i class="fas fa-long-arrow-alt-up sort-icon"></i>&nbsp;'
        else:
            header_html += '<i class="sort-icon"></i>&nbsp;'

        header_html += f'{col_title}</th>'

        print(header_html)

    print('</tr>')
    print('</thead>')

    # Table body content (results data)
    print(f'<tbody id="{id_prefix}_table_body">')
    for curr_user in num_messages_by_user.keys():
        print('<tr>')

        if are_users_anonymous:
            print(f'<td>{users_map_by_id[curr_user]["chat_author_anon"]}</td>')
        else:
            print(f'<td>{num_messages_by_user[curr_user]["chat_author"]}</td>')

        print(f'<td>{num_messages_by_user[curr_user]["num_messages"]}</td>')
        print(f'<td>{num_messages_by_user[curr_user]["first_msg_timestamp"]}</td>')
        print(f'<td>{num_messages_by_user[curr_user]["last_msg_timestamp"]}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_number_of_messages_per_minute (
    chat_log_id, table_name, table_id, table_header, num_messages_by_minute):

    """ Print table of results for number of messages per user analysis.
    
        Parameters
        ----------
        chat_log_id : `str`
            Unique ID assigned to the chat log being displayed
        table_name : `str`
            Unique name assigned to the table being displayed
        table_id : `str`
            Unique ID assigned to the table being displayed
        table_header : `list` [`str`]
            Header row content to be displayed
        num_messages_by_minute : `dict` [`str`]
            Dict of data used to populate the table
    
        Returns
        -------
        none
    """

    # Generate table - table layout information
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(100*col_width, 2))

    # Prefix used to differentiate chat log result tables
    id_prefix = f'{chat_log_id}-{table_id}'
    
    # Table title button to open accordian of data
    print(
        f'<button id="{id_prefix}_button" class="accordion">{table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>' 
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    # Table head content (labels and sorting)
    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table" class="data_results_table">')
    print(f'<thead id="{id_prefix}_table_header">')
    print('<tr>')

    for index, col_title in enumerate(table_header): 

        header_html = '<th class="table_header_sort '
        if index == 0:
            header_html += 'ascending'

        curr_col_id = name_to_id(col_title)
        header_html += (
            f'" id="{curr_col_id}"'
            f' onclick="sort_table_by_column(\'{id_prefix}_table\', \'{curr_col_id}\')"' 
            f'style="width: {col_width_html}%">'
        )

        # Output sort arrow icon on first column
        if index == 0:
            header_html += '<i class="fas fa-long-arrow-alt-up sort-icon"></i>&nbsp;'
        else:
            header_html += '<i class="sort-icon"></i>&nbsp;'

        header_html += f'{col_title}</th>'

        print(header_html)

    print('</tr>')
    print('</thead>')

    # Table body content (results data)
    print(f'<tbody id="{id_prefix}_table_body">')
    for curr_minute in num_messages_by_minute.keys():
        print('<tr>')

        print(f'<td>{num_messages_by_minute[curr_minute]["curr_minute"]}</td>')
        print(f'<td>{num_messages_by_minute[curr_minute]["num_messages"]}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_number_of_messages_and_unique_users (
    chat_log_id, table_name, table_id, table_header, total_messages_authors):

    """ Print table of results for number of messages and unique users analysis.
    
        Parameters
        ----------
        chat_log_id : `str`
            Unique ID assigned to the chat log being displayed
        table_name : `str`
            Unique name assigned to the table being displayed
        table_id : `str`
            Unique ID assigned to the table being displayed
        table_header : `list` [`str`]
            Header row content to be displayed
        total_messages_authors : `dict` [`str`]
            Dict of data used to populate the table
    
        Returns
        -------
        none
    """
    
    # Generate table of all row activity for the selected user
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(100*col_width, 2))

    # Prefix used to differentiate chat log result tables
    id_prefix = f'{chat_log_id}-{table_id}'

    # Table title button to open accordian of data
    print (
        f'<button id="{id_prefix}_button" class="accordion"> {table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>'
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    # Table head content (labels and sorting)
    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table" class="data_results_table">')
    print(f'<thead id="{id_prefix}_table_header">')
    print('<tr>')

    for index, col_title in enumerate(table_header): 

        curr_col_id = name_to_id(col_title)
        header_html = (
            f'<th id="{curr_col_id}" '
            f'style="width: {col_width_html}%"> {col_title}</th>'
        )
        print(header_html)

    print('</tr>')
    print('</thead>')

    # Table body content (results data)
    print(f'<tbody id="{id_prefix}_table_body">')
    print('<tr>')

    print(f'<td>{total_messages_authors["total_messages"]}</td>')
    print(f'<td>{total_messages_authors["total_authors"]}</td>')
    print(f'<td>{total_messages_authors["total_par_plus_three"]}</td>')

    print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_chat_entries_by_user (
    chat_log_id, table_name, table_id, table_header, chat_entries_by_user, are_users_anonymous):

    """ Print table of chat log entries grouped by unique users.
    
        Parameters
        ----------
        chat_log_id : `str`
            Unique ID assigned to the chat log being displayed
        table_name : `str`
            Unique name assigned to the table being displayed
        table_id : `str`
            Unique ID assigned to the table being displayed
        table_header : `list` [`str`]
            Header row content to be displayed
        chat_entries_by_user : `dict` [`str`]
            Dict of data used to populate the table
        are_users_anonymous : `bool`
            Decide what to output based on whether user data is anonymous
    
        Returns
        -------
        none
    """

    # Generate table of all row activity for the selected user
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(100*col_width, 2))

    # Prefix used to differentiate chat log result tables
    id_prefix = f'{chat_log_id}-{table_id}'

    # Table title button to open accordian of data
    print(
        f'<button id="{id_prefix}_button" class="accordion"> {table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>'
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    # Table head content (labels and sorting)
    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table" class="data_results_table">')
    print(f'<thead id="{id_prefix}_table_header">')
    print('<tr>')

    for index, col_title in enumerate(table_header): 
        curr_col_id = name_to_id(col_title)
        header_html = f'<th id="{curr_col_id}" style="width: {col_width_html}%"> {col_title}</th>'
        print(header_html)
    print('</tr>')
    print('</thead>')

    # Table body content (results data)
    print(f'<tbody id="{id_prefix}_table_body">')

    # Generate table of all row activity for the selected user
    for curr_user in chat_entries_by_user.keys():
        for curr_chat_entry in chat_entries_by_user[curr_user]['chat_entries']:
            print('<tr>')
            if are_users_anonymous:
                print(f'<td>{curr_chat_entry.anon_author_id}</td>')
            else:
                print(f'<td>{curr_chat_entry.author}</td>')
            print(f'<td>{curr_chat_entry.message}</td>')
            print(f'<td>{curr_chat_entry.timestamp}</td>')
            print('</tr>')

    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_original_chat_log (
    chat_log_id, table_name, table_id, chat_log_data, are_users_anonymous):

    """ Print table of the original chat log.
    
        Parameters
        ----------
        chat_log_id : `str`
            Unique ID assigned to the chat log being displayed
        table_name : `str`
            Unique name assigned to the table being displayed (original chat log)
        table_id : `str`
            Unique ID assigned to the table being displayed
        chat_log_data : `dict` [`str`]
            Dict of data used to populate the table
        are_users_anonymous : `bool`
            Decide what to output based on whether user data is anonymous
    
        Returns
        -------
        none
    """

    # Prefix used to differentiate chat log result tables
    id_prefix = f'{chat_log_id}-{table_id}'

    # Table title button to open accordian of data
    print(
        f'<button id="{id_prefix}_button" class="accordion"> {table_name} '
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    # Table head content (labels and sorting)
    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table">')

    # Table body content (results data)
    print(f'<tbody id="{id_prefix}_table_body">')

    for chat_log_line in chat_log_data:
        print('<tr>')

        # chat_log_string = chat_log_line.raw_chat_line
        chat_log_string = f'[{chat_log_line.timestamp}] '
        if are_users_anonymous:
            chat_log_string += str(chat_log_line.anon_author_id) + ': '
        else:
            chat_log_string += str(chat_log_line.author) + ': '
        chat_log_string += str(chat_log_line.message)
        print(f'<td>{chat_log_string}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_poll_statistics_per_minute(
    chat_log_id, table_name, table_id, table_header, num_pollmessage_by_min):

    # Generate table - table layout information
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(100*col_width, 2))

    # Prefix used to differentiate chat log result tables
    id_prefix = f'{chat_log_id}-{table_id}'
    
    # Table title button to open accordian of data
    print(
        f'<button id="{id_prefix}_button" class="accordion">{table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>' 
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    # Table head content (labels and sorting)
    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table" class="data_results_table">')
    print(f'<thead id="{id_prefix}_table_header">')
    print('<tr>')

    for index, col_title in enumerate(table_header): 

        header_html = '<th class="table_header_sort '
        if index == 0:
            header_html += 'ascending'

        curr_col_id = name_to_id(col_title)
        header_html += (
            f'" id="{curr_col_id}"'
            f' onclick="sort_table_by_column(\'{id_prefix}_table\', \'{curr_col_id}\')"' 
            f'style="width: {col_width_html}%">'
        )

        # Output sort arrow icon on first column
        if index == 0:
            header_html += '<i class="fas fa-long-arrow-alt-up sort-icon"></i>&nbsp;'
        else:
            header_html += '<i class="sort-icon"></i>&nbsp;'

        header_html += f'{col_title}</th>'

        print(header_html)

    print('</tr>')
    print('</thead>')

    # Table body content (results data)
    print(f'<tbody id="{id_prefix}_table_body">')
    for curr_minute in num_pollmessage_by_min.keys():
        print('<tr>')

        print(f'<td>{num_pollmessage_by_min[curr_minute]["curr_minute"]}</td>')
        print(f'<td>{num_pollmessage_by_min[curr_minute]["num_poll"]}</td>')
        print(f'<td>{num_pollmessage_by_min[curr_minute]["num_non_poll"]}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_messages_per_poll(
            chat_log_id, table_name, table_id, table_header, num_messages_per_poll):
    # Generate table - table layout information
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(100*col_width, 2))

    # Prefix used to differentiate chat log result tables
    id_prefix = f'{chat_log_id}-{table_id}'
    
    # Table title button to open accordian of data
    print(
        f'<button id="{id_prefix}_button" class="accordion">{table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>' 
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    # Table head content (labels and sorting)
    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table" class="data_results_table">')
    print(f'<thead id="{id_prefix}_table_header">')
    print('<tr>')

    for index, col_title in enumerate(table_header): 

        header_html = '<th class="table_header_sort '
        if index == 0:
            header_html += 'ascending'

        curr_col_id = name_to_id(col_title)
        header_html += (
            f'" id="{curr_col_id}"'
            f' onclick="sort_table_by_column(\'{id_prefix}_table\', \'{curr_col_id}\')"' 
            f'style="width: {col_width_html}%">'
        )

        # Output sort arrow icon on first column
        if index == 0:
            header_html += '<i class="fas fa-long-arrow-alt-up sort-icon"></i>&nbsp;'
        else:
            header_html += '<i class="sort-icon"></i>&nbsp;'

        header_html += f'{col_title}</th>'

        print(header_html)

    print('</tr>')
    print('</thead>')

    # Table body content (results data)
    print(f'<tbody id="{id_prefix}_table_body">')
    for curr_poll in num_messages_per_poll.keys():
        print('<tr>')

        print(f'<td>{num_messages_per_poll[curr_poll]["poll_num"]}</td>')
        print(f'<td>{num_messages_per_poll[curr_poll]["num_msg"]}</td>')
        print(f'<td>{num_messages_per_poll[curr_poll]["firsttimestamp"]}</td>')
        print(f'<td>{num_messages_per_poll[curr_poll]["lasttimestamp"]}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_summary_of_messages_per_user(table_name, table_header, tableDict, participation_scores, table_id):
    # Generate table - table layout information
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(100*col_width, 2))

    id_prefix = f'{table_id}'

    print(
        f'<button id="{id_prefix}_button" class="accordion"> {table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>' 
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table" class="data_results_table">')
    print(f'<thead id="{id_prefix}_table_header">')
    print('<tr>')

    for index, col_title in enumerate(table_header): 

        header_html = '<th class="table_header_sort '

        if index == 0:
            header_html += 'ascending'

        curr_col_id = name_to_id(col_title)
        header_html += (
            f' " id="{curr_col_id}"'
            f' onclick="sort_table_by_column(\'{id_prefix}_table\', \'{curr_col_id}\')"'
            f' style="width: {col_width_html}%">'
        )

        if index == 0:
            header_html += '<i class="fas fa-long-arrow-alt-up sort-icon"></i>&nbsp;'
        else:
            header_html += '<i class="sort-icon"></i>&nbsp;'

        header_html += f'{col_title}</th>'

        print(header_html)

    print('</tr>')
    print('</thead>')
    
    print(f'<tbody id="{id_prefix}_table_body">')
    for curr_user in tableDict.keys():
        print('<tr>')

        print(f'<td>{curr_user}</td>')
        # Have to print in a loop because there can be X number of columns based on # of uploaded chatlogs
        position = 0
        for value in tableDict[curr_user]:
            print(f'<td>{tableDict[curr_user][position]}</td>')
            position +=1

        # Add participation score column
        participation_score = participation_scores.get(curr_user, 0.0)
        print(f'<td>{participation_score}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def validate_uploaded_file(file_upload):
    """Validate an uploaded file for security and format requirements.
    
    Parameters
    ----------
    file_upload : cgi.FieldStorage
        Uploaded file to validate
        
    Returns
    -------
    bool
        True if file is valid, False otherwise
    """
    if not file_upload.filename:
        print('<p>Error: No filename provided</p>')
        return False
    
    # Check file extension
    if not file_upload.filename.lower().endswith('.txt'):
        print(f'<p>Error: Expected .txt file, got {file_upload.filename}</p>')
        return False
    
    # Read file content to check size
    file_content = file_upload.file.read()
    file_upload.file.seek(0)  # Reset file pointer
    
    if len(file_content) > MAX_FILE_SIZE:
        print(f'<p>Error: File {file_upload.filename} exceeds {MAX_FILE_SIZE // (1024*1024)}MB limit</p>')
        return False
    
    if len(file_content) == 0:
        print(f'<p>Error: File {file_upload.filename} is empty</p>')
        return False
    
    return True

def get_uploaded_chat_log_files(form):
    """ Get uploaded chat log file names and file paths.
    
        Parameters
        ----------
        form : `cgi.FieldStorage`
            User uploaded chat log form.
    
        Returns
        -------
        chat_log_file : `zip(`list` [`str`], `list` [`pathlib.Path`])`
    """
    chat_log_file_names = []
    chat_log_files = []

    chat_log_input_type = form['chat_log']

    if chat_log_input_type.value == 'sample_1':
        # Get sample file data
        chat_log_file_path = Path('./sample_files/sample_1.txt')
        chat_log_file_name = chat_log_file_path.name
        full_chat_log = read_chat_log_file(chat_log_file_path)

        # Add file data to collection
        chat_log_file_names.append(chat_log_file_name)
        chat_log_files.append(full_chat_log)

    elif chat_log_input_type.value == 'sample_2':
        # Get sample file data
        chat_log_file_path = Path('./sample_files/sample_2.txt')
        chat_log_file_name = chat_log_file_path.name
        full_chat_log = read_chat_log_file(chat_log_file_path)

        # Add file data to collection
        chat_log_file_names.append(chat_log_file_name)
        chat_log_files.append(full_chat_log)

    elif chat_log_input_type.value == 'user_input':
        chat_log_upload = form["chat_log_file"]

        # Handle single file upload
        if isinstance(chat_log_upload, cgi.FieldStorage):
            if validate_uploaded_file(chat_log_upload):
                try:
                    full_chat_log = read_chat_log_file_tmp(chat_log_upload.file)
                    chat_log_file_names.append(chat_log_upload.filename)
                    chat_log_files.append(full_chat_log)
                except Exception as e:
                    print(f'<p>Error processing file {chat_log_upload.filename}: {str(e)}</p>')
                    return zip([], [])

        # Handle multiple file uploads
        elif isinstance(chat_log_upload, list):
            for curr_chat_log in chat_log_upload:
                if validate_uploaded_file(curr_chat_log):
                    try:
                        full_chat_log = read_chat_log_file_tmp(curr_chat_log.file)
                        chat_log_file_names.append(curr_chat_log.filename)
                        chat_log_files.append(full_chat_log)
                    except Exception as e:
                        print(f'<p>Error processing file {curr_chat_log.filename}: {str(e)}</p>')
                        continue
        else:
            print('<p>Error: No valid files uploaded</p>')
            return zip([], [])

    return zip(chat_log_file_names, chat_log_files)


def get_len(sub):
    return len(sub)

def run():

    """ Generate analysis on zoom chat logs and generate a webpage to showcase results.
    
        Parameters
        ----------
        none
    
        Returns
        -------
        none
    """


    # Initialize collections to track data across all chat logs
    total_users = []
    total_anon_users = []
    full_chat_logs = []
    chat_logs = ['Users']
    
    # Randomized user ID
    unique_id = str(uuid.uuid4())

    # CGI form used to pass data between the front end and the back end
    form = cgi.FieldStorage()

    # Option to anonymize users or not
    are_users_anonymous = False
    if 'option-anonymize_users' in form:
        are_users_anonymous = True
    
    # Extract participation parameters from form
    try:
        full_points_threshold = int(form.getvalue('full_points_threshold', 5))
    except (ValueError, TypeError):
        full_points_threshold = 5
    
    try:
        spread_penalty_threshold = float(form.getvalue('spread_penalty_threshold', 0.30))
    except (ValueError, TypeError):
        spread_penalty_threshold = 0.30
        
    try:
        drop_lowest_count = int(form.getvalue('drop_lowest_score', 0))
    except (ValueError, TypeError):
        drop_lowest_count = 0 

    # Input file provided by the user
    saved_chat_logs = list(get_uploaded_chat_log_files(form))
    
    # Check if any valid files were uploaded
    if not saved_chat_logs:
        print('<!DOCTYPE html>')
        print('<html lang="en">')
        print_html_head()
        print('<body>')
        print('<div class="content" id="content-wrap">')
        print('<h2>UCR - Zoom Chat Log Analysis - Error</h2>')
        print('<p>No valid chat log files were uploaded or processed. Please try again.</p>')
        print('<a href="javascript:history.back()">Go Back</a>')
        print('</div>')
        print_html_footer()
        print('</body>')
        print('</html>')
        return

    # Begin html page output
    print('<!DOCTYPE html>')
    print('<html lang="en">')
    print_html_head()
    print('<body>')
    print('<div class="content" id="content-wrap">')
    print_html_introduction(unique_id)
    print()

    chat_log_ids = []

    # Loop through all uploaded chat logs
    for index, curr_chat_log in enumerate(saved_chat_logs):

        # chat log abriviated to cl
        chat_log_id = f'cl-{index}'
        chat_log_ids.append(chat_log_id)

        # Array to hold the full chat log, formatted without html)
        curr_chat_log_file_name = curr_chat_log[0]
        chat_logs.append(curr_chat_log_file_name)
        full_chat_log = curr_chat_log[1]
        full_chat_logs.append(full_chat_log)

        # Create mapping for user to be anonymous
        users_map_by_id = get_user_mapping_dict(full_chat_log)
        total_anon_users.append(users_map_by_id)

        data_table_ids = []

        # Print the container to hold individual chat log analysis data
        print_html_chat_log_data_container(chat_log_id, curr_chat_log_file_name)

        # Calculate number of messages by user
        num_messages_by_user = calc_num_messages_by_user(full_chat_log)
        num_messages_by_user = sort_dict_by_key(num_messages_by_user, 'chat_author')
        table_name = 'Number of Messages Per User'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        table_header = ['Name', 'Number of messages', 'First message timestamp', 'Last message timestamp']
        total_users.append(num_messages_by_user)  
        print_html_table_number_of_messages_per_user(
            chat_log_id, table_name, table_id, table_header, 
            num_messages_by_user, are_users_anonymous, users_map_by_id)

        # Calculate number of messages by minute
        num_messages_by_minute = calc_num_messages_by_minute(full_chat_log)
        num_messages_by_minute = sort_dict_by_key(num_messages_by_minute, 'curr_minute')
        table_name = 'Number of Messages Per Minute'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        table_header = ['Minute', 'Number of messages']
        print_html_table_number_of_messages_per_minute(
            chat_log_id, table_name, table_id, table_header, num_messages_by_minute)

        # Calculate number of unique authors and messages
        total_messages_authors = calc_num_messages_authors(full_chat_log)
        table_name = 'Number of Messages and Unique Users'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        table_header = ['Number of messages', 'Unique users', 'Users who participated at least 3 times']
        print_html_table_number_of_messages_and_unique_users(
            chat_log_id, table_name, table_id, table_header, total_messages_authors)

        # Display message entries by author by timestamp
        chat_entries_by_user = generate_chat_entries_by_user(full_chat_log)
        chat_entries_by_user = sort_dict_by_key(chat_entries_by_user, 'chat_author')
        table_name = 'Messages by User by Timestamp'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        table_header = ['User', 'Message', 'Timestamp']
        print_html_table_chat_entries_by_user(
            chat_log_id, table_name, table_id, table_header, 
            chat_entries_by_user, are_users_anonymous)

        # Output the original uploaded chat log
        table_name = 'Original Chat Log'
        table_id = name_to_id(table_name)
        print_html_original_chat_log(
            chat_log_id, table_name, table_id, full_chat_log, are_users_anonymous)

        # Calculate and display poll messages statistics 
        num_pollmessage_by_min = calc_poll_timestamps_per_minute(full_chat_log)
        num_pollmessage_by_min = sort_dict_by_key(num_pollmessage_by_min, 'curr_minute')

        # Sum of poll and non-poll messages https://www.geeksforgeeks.org/python-sum-values-for-each-key-in-nested-dictionary/
        sumPoll = sum(d['num_poll'] for d in num_pollmessage_by_min.values() if d)
        sumNonPoll = sum(d['num_non_poll'] for d in num_pollmessage_by_min.values() if d)
        updict = {'dictA' : {"curr_minute" : "Grand Total", "num_poll" : sumPoll, "num_non_poll" : sumNonPoll}}
        num_pollmessage_by_min.update(updict)
        table_name = 'Poll Message Statistics'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        table_header = ['Minute', 'Poll', 'Non-Poll']
        print_html_table_poll_statistics_per_minute(
            chat_log_id, table_name, table_id, table_header, num_pollmessage_by_min)

        # Display messages per poll, along with location
        num_messages_per_poll = calc_num_messages_per_poll(full_chat_log)
        num_messages_per_poll = sort_dict_by_key(num_messages_per_poll, 'poll_num')
        table_name = 'Number of Messages Per Poll'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        table_header = ['Poll', 'Messages', 'First Timestamp', 'Last Timestamp']
        print_html_table_messages_per_poll(
            chat_log_id, table_name, table_id, table_header, num_messages_per_poll)

        print('''

            </div>
        </div>
        ''')

    tableDict = calc_summary_table_num_messages_per_user(total_users, total_anon_users, are_users_anonymous)
    
    # Calculate participation scores
    participation_scores = calculate_participation_scores(
        total_users, full_chat_logs, full_points_threshold, spread_penalty_threshold, drop_lowest_count
    )
    
    # Add participation column to table headers
    participation_headers = chat_logs + ['Participation']
    
    table_name = 'Summary Table of Number of Messages per Unique User'
    table_id = name_to_id(table_name)
    data_table_ids.append(table_id)
    print_html_table_summary_of_messages_per_user(table_name, participation_headers, tableDict, participation_scores, table_id)

    print('</div>')
    print_html_footer()
    print('</body>')
    print('</html>')

    print_html_scripts(unique_id)
    print_html_download_scripts(unique_id, chat_log_ids, data_table_ids)

if __name__ == '__main__':
    run()
