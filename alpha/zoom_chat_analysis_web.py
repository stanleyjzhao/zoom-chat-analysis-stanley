#!/usr/bin/env python3
from itertools import dropwhile
import os,sys
import cgi
import csv
import uuid
import re
import html
import datetime as dt
from datetime import date, datetime, time, timedelta
from pathlib import Path
from collections import Counter, defaultdict

import cgitb
cgitb.enable()

# import matplotlib

# matplotlib.use('Agg')

# os.environ['HOME'] = '/tmp'

# import matplotlib.pyplot as plt

# plt.plot([1,2,3])

# print("Content-type: image/png")
# print()

# plt.savefig(sys.stdout, format='png')

# This script generates a tiny webpage based on the CGI standard
print("Content-Type: text/html")     # HTML is following
print()                              # blank line, end of headers

# This script generates a tiny webpage based on the CGI standard
# print("Content-Type: text/html")     # HTML is following
# print()                              # blank line, end of headers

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

    """ Create a list of the sample uploaded chat log in local memory.
    
        Parameters
        ----------
        chat_log_file : `pathlib.Path`: 
            Path to the upload file
    
        Returns
        -------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    """

    full_chat_log = []

    with open(chat_log_file, encoding='utf-8', errors='ignore') as reader:

        # Read the first line of the file -- continue until non-empty line
        chat_log_first_line = reader.readline().strip()
        while chat_log_first_line == '':
            chat_log_first_line = reader.readline().strip()

        # SANITIZE - Remove all non-ascii characters; escape html
        chat_log_first_line = chat_log_first_line.encode('ascii', 'ignore').decode()
        chat_log_first_line = html.escape(chat_log_first_line)

        # Init variables to begin data algorithm
        chat_timestamp = get_timestamp(chat_log_first_line)
        user_name = get_user_name(chat_log_first_line)
        anon_user_id = hash_user_id(user_name)
        chat_message = get_chat_message(chat_log_first_line)
        chat_text_line_raw = get_chat_message(chat_log_first_line, True)

        for text_line in reader:

            # If empty line, nothing to read
            if text_line.strip() == '':
                continue

            # SANITIZE - Remove all non-ascii characters; escape html
            text_line = text_line.strip().encode('ascii', 'ignore').decode().replace('"', '').replace(",", '')
            text_line = html.escape(text_line)

            curr_chat_timestamp = get_timestamp(text_line)

            # If valid message
            if curr_chat_timestamp != None:
                full_chat_log.append(ChatEntry(user_name, anon_user_id, chat_message, chat_timestamp, chat_text_line_raw))
        
                user_name = get_user_name(text_line)
                anon_user_id = hash_user_id(user_name)
                chat_timestamp = get_timestamp(text_line)
                chat_message = get_chat_message(text_line)
                chat_text_line_raw = get_chat_message(text_line, True)

            # Message continued onto multiple lines
            else:
                chat_message += get_chat_message(text_line, True)
                chat_text_line_raw = get_chat_message(text_line, True)
    
    # Append the final object to the list
    full_chat_log.append(ChatEntry(user_name, anon_user_id, chat_message, chat_timestamp, chat_text_line_raw))

    return full_chat_log

def read_chat_log_file_tmp(chat_log_file):

    """ Create a list of the user uploaded chat log in local memory.
    
        Parameters
        ----------
        chat_log_file : `pathlib.Path`: 
            Path to the upload file
    
        Returns
        -------
        full_chat_log : `list` [`ChatEntry`]
            List of all zoom chat log entries stored as ChatEntry objects.
    """

    # Store all ChatEntry messages in this list
    full_chat_log = []

    first_line = chat_log_file.readline()
    curr_line = html.escape(first_line.strip().decode(errors="ignore").encode('ascii', 'ignore').decode())

    # Read until find a valid line
    while curr_line == '':
        first_line = chat_log_file.readline()
        curr_line = html.escape(first_line.strip().decode(errors="ignore").encode('ascii', 'ignore').decode())

    # Variables to capture necessary data
    author_name = get_user_name(curr_line) # person who wrote the message
    anon_author_id = hash_user_id(author_name) # anonymous generated id (hashed)
    chat_timestamp = get_timestamp(curr_line) # timestamp of the current message
    total_chat_message = get_chat_message(curr_line, raw_text=False) # total messages recorded (can span multiple lines)
    chat_text_line_raw = get_chat_message(curr_line, raw_text=True) # raw message line

    for text_line in chat_log_file:

        # SANITIZE - Remove all non-ascii characters; escape html
        curr_line = html.escape(text_line.strip().decode(errors="ignore").encode('ascii', 'ignore').decode())

        # If empty line, nothing to read
        if curr_line == '':
            continue

        curr_chat_timestamp = get_timestamp(curr_line)

        # If valid message
        if curr_chat_timestamp != None:
            full_chat_log.append(ChatEntry(author_name, anon_author_id, total_chat_message, chat_timestamp, chat_text_line_raw))
    
            author_name = get_user_name(curr_line)
            anon_author_id = hash_user_id(author_name)
            chat_timestamp = get_timestamp(curr_line)
            total_chat_message = get_chat_message(curr_line, raw_text=False)
            chat_text_line_raw = get_chat_message(curr_line, raw_text=True)

        # Message continued onto multiple lines
        else:
            total_chat_message += get_chat_message(curr_line, raw_text=True)
            chat_text_line_raw = get_chat_message(curr_line, raw_text=True)

    # Append the final object to the list
    full_chat_log.append(ChatEntry(author_name, anon_author_id, total_chat_message, chat_timestamp, chat_text_line_raw))
    return full_chat_log

##################################################
# OTHER FUNCTIONS #
##################################################

def hash_user_id(user_id):

    """ Convert input val (user id) into a hashed value.

        Hash method: 
            1) Convert user_id int into string
            2) Hash the string
            3) Get positive value
            4) Convert value into an int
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

    return int(abs(hash(str(user_id))) / (10**10))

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
        if (int(chat_log_hour) >= 0 and int(chat_log_hour) <= 23 and 
           int(chat_log_minute) >= 0 and int(chat_log_minute) <= 59 and
           int(chat_log_second) >= 0 and int(chat_log_second) <= 59):
            return time(int(chat_log_hour), int(chat_log_minute), int(chat_log_second))
        # else:
        #     print('<p>Error. timestamp incorrect format</p>')
        #     exit()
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

    # Instance where private message
    if user_name.find("(Direct Message)") != -1:
        to_index = user_name.find(" to ")
        user_name = user_name[:to_index-1].strip()

    # Instance where private message
    if user_name.find("Everyone") != -1:
        to_index = user_name.find(" to ")
        user_name = user_name[:to_index-1].strip()

    if user_name.find("; ") != -1: 
        to_index = user_name.find("; ") 
        user_name = user_name[to_index+1:].strip()

    if user_name.find(";") != -1: 
        to_index = user_name.find(";") 
        user_name = user_name[to_index+1:].strip()

    user_name = user_name.upper()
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

def addSecs(tm, secs):
    fulldate = dt.datetime(100, 1, 1, tm.hour, tm.minute, tm.second)
    fulldate = fulldate + dt.timedelta(seconds=secs)
    return fulldate.time()


##################################################
# CALCULATION/ANALYSIS FUNCTIONS #
##################################################

def calc_num_messages_by_user(full_chat_log, are_users_anonymous, users_map_by_id):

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

    if are_users_anonymous:
    # Count number of messages from the current user
        for curr_chat_entry in full_chat_log:
            chat_author = curr_chat_entry.author

            # Initialize dict key:val for key author
            if chat_author not in messages_by_user:
                messages_by_user[chat_author] = {
                    'chat_author' : users_map_by_id[chat_author]["chat_author_anon"],
                    'num_messages' : 0,
                    'first_msg_timestamp' : curr_chat_entry.timestamp,
                    'last_msg_timestamp' : curr_chat_entry.timestamp,
                }
            messages_by_user[chat_author]['num_messages'] += 1

            if curr_chat_entry.timestamp < messages_by_user[chat_author]['first_msg_timestamp']:
                messages_by_user[chat_author]['first_msg_timestamp'] = curr_chat_entry.timestamp
            if curr_chat_entry.timestamp > messages_by_user[chat_author]['last_msg_timestamp']: 
                messages_by_user[chat_author]['last_msg_timestamp'] = curr_chat_entry.timestamp
    else:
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
    n = 3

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
        if(v >= 1.25 * mean):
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
        if difference >= timedelta(seconds=15) and pollmsg > 5:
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
    
    if pollmsg > 5:
        num_messages_per_poll[pollcounter] = {
                    'poll_num' : pollcounter,
                    'num_msg' : pollmsg,
                    'firsttimestamp' : first_timestamp,
                    'lasttimestamp' : last_timestamp
                }

    return num_messages_per_poll  

def calc_poll_author_count(full_chat_log, are_users_anonymous, users_map_by_id): 
    polltimestamps = calc_polls(full_chat_log)

    pollauthors = []
    for curr_chat_entry in full_chat_log: 
        if(curr_chat_entry.timestamp) in polltimestamps: 
            pollauthors.append(curr_chat_entry.author)

    counts = dict()
    for i in pollauthors:
        counts[i] = counts.get(i, 0) + 1

    for curr_chat_entry in full_chat_log:
        if curr_chat_entry.author not in counts.keys():
            counts[curr_chat_entry.author] = 0

    # counts_items = counts.items()
    # sorted_counts = sorted(counts_items)

    num_poll_msg_per_student = {}

    if are_users_anonymous:
        for k, v in counts.items():
            num_poll_msg_per_student[k] = {
                'chat_author' : users_map_by_id[k]["chat_author_anon"],
                'num_poll_msg' : v
            }
    else:
        for k, v in counts.items():
            num_poll_msg_per_student[k] = {
                'chat_author' : k,
                'num_poll_msg' : v
            }

    return num_poll_msg_per_student

def calc_summary_table_num_messages_per_user(total_users, total_anon_users, are_users_anonymous):
    # Generating a table of unique users and number of messages across all chat logs    
    uniqueUsers = []
    dictionaryList = []
    tableDict = {}

    #track # of names in each
    totalUserList = []
    totalMessageList = []
    counter = 0

    for dict in total_users:
        # split num_messages_by_user dictionary into key and value lists
        if are_users_anonymous:
            userList = []
            tempList = list(total_anon_users[counter].values())
            for anon_dict in tempList:
                num_userList = list(anon_dict.values())
                userList.append(num_userList[1])
        else: 
            userList = list(dict.keys())

        valueList = list(dict.values())
        messageList = []

        # pull only num_messages from the value list
        for val_dict in valueList:
            num_messageList = list(val_dict.values())
            messageList.append(num_messageList[1])

        totalMessageList.append(messageList)
        totalUserList.append(userList)

        # add users to master uniqueUsers array 
        for name in userList:
            if name not in uniqueUsers:
                uniqueUsers.append(name)        
        
        counter += 1
    
    # seeds each list of users in each individual .txt with users from uniqueUsers that it does not already have, seeding each 
    # userlist's coressponding messageList and with a 0
    for userlist in totalUserList:
        for uniqueName in uniqueUsers:
            if uniqueName not in userlist: 
                userlist.append(uniqueName)
                totalMessageList[totalUserList.index(userlist)].append(0)
    
    # generate multiple dictionaries, one for each userlist and messageList captured, and store all resulting dictionaries in a master list dictList
    position = 0
    for userlist in totalUserList:
        userDict = {}
        for name in userlist:
            userDict[name] = [totalMessageList[position][userlist.index(name)]]
        dictionaryList.append(userDict)
        position += 1

    # use the setdefault() function and .extend to merge the dictionaries in dictList
    for d in dictionaryList:
        for k, v in iter(d.items()):
            tableDict.setdefault(k, []).extend(v)
    
    return tableDict

def calc_summary_table_participation_per_user(part_dicts, total_anon_users, are_users_anonymous, total_users):
    summaryPart = defaultdict(list)

    if are_users_anonymous:
        all_names = []
        all_anon_names = []
        for dict in total_users: 
            for key, value in dict.items():
                if key not in all_names:
                    all_names.append(value['chat_author'])

        for d in part_dicts: # you can list as many input dicts as you want here
            for key, value in d.items():
                summaryPart[value['chat_author']].append(value['num_messages'])
                summaryPart[value['chat_author']].append(value['finalscore'])
                all_anon_names.append(value['chat_author'])
            for name in all_names:
                if name not in all_anon_names:
                    summaryPart[name].append(0)
                    summaryPart[name].append(0)  
    else:
        all_names = []
        for dict in total_users: 
            for name in dict.keys():
                if name not in all_names:
                    all_names.append(name)

        for d in part_dicts: # you can list as many input dicts as you want here
            for key, value in d.items():
                summaryPart[key].append(value['num_messages'])
                summaryPart[key].append(value['finalscore'])
            for name in all_names:
                if name not in d.keys():
                    summaryPart[name].append(0)
                    summaryPart[name].append(0)  
            
    
    return summaryPart

def calc_num_participation_by_user(full_chat_log, messages_by_user, full_points_val, spread_penalty_val, are_users_anonymous, users_map_by_id):

    """ Calculate participation points and penalties for all users in all chatlogs
    
        Returns
        -------
        participation_by_user: `dict` [`str`, `int`, `int`, `datetime`,`datetime``timedelta`, `int`, ‘int]
    """

    participation_by_user = {}

    start_stamp = list(full_chat_log)[0].timestamp
    end_stamp = list(full_chat_log)[-1].timestamp
    full_session_time = get_timestamp_diff(start_stamp, end_stamp)

    full_credit_num_msgs = int(full_points_val)
    spread_threshold = float(spread_penalty_val)

    for chat_author in messages_by_user.keys():
        first_stamp = messages_by_user[chat_author]['first_msg_timestamp']
        last_stamp = messages_by_user[chat_author]['last_msg_timestamp']

        if first_stamp == last_stamp:
            last_stamp = addSecs(last_stamp, 60)

        timedelta = get_timestamp_diff(first_stamp, last_stamp)
        
        points = messages_by_user[chat_author]['num_messages'] / full_credit_num_msgs
            
        if points >= 1:
            points = 1

        user_session_ratio = timedelta / full_session_time
        spread_penalty = user_session_ratio / spread_threshold

        if user_session_ratio >= spread_threshold: 
            final_score = points
            spread_penalty = 1
        elif user_session_ratio == 0:
            final_score = 0
            spread_penalty = 0
        else: 
            final_score = spread_penalty * points

        if are_users_anonymous:
            participation_by_user[chat_author] = {
                'chat_author' : users_map_by_id[chat_author]["chat_author_anon"],
                'num_messages' : messages_by_user[chat_author]['num_messages'],
                'num_points' : round(points, 1),
                'first_msg_timestamp' : messages_by_user[chat_author]['first_msg_timestamp'],
                'last_msg_timestamp' : messages_by_user[chat_author]['last_msg_timestamp'],
                'timedelta' : timedelta,
                'penalty' : round(spread_penalty, 1),
                'finalscore' : round(final_score, 1)
            }
        else: 
            participation_by_user[chat_author] = {
                'chat_author' : chat_author,
                'num_messages' : messages_by_user[chat_author]['num_messages'],
                'num_points' : round(points, 1),
                'first_msg_timestamp' : messages_by_user[chat_author]['first_msg_timestamp'],
                'last_msg_timestamp' : messages_by_user[chat_author]['last_msg_timestamp'],
                'timedelta' : timedelta,
                'penalty' : round(spread_penalty, 1),
                'finalscore' : round(final_score, 1)
            }
        
    return participation_by_user 

def calc_summary_poll_msgs_per_user(poll_dicts, total_anon_users, are_users_anonymous, total_users):
    summaryPoll = defaultdict(list)

    # In the anonymous version, the chat_author is already the anonymous ID number, 
    # so we replace key with value['chat_author'] and use a second list to store the anonymous names to compare against 
    if are_users_anonymous:
        all_names = []
        all_anon_names = []
        for dict in total_users: 
            for key, value in dict.items():
                if key not in all_names:
                    all_names.append(value['chat_author'])

        for d in poll_dicts: # you can list as many input dicts as you want here
            for key, value in d.items():
                summaryPoll[value['chat_author']].append(value['num_poll_msg'])
                all_anon_names.append(value['chat_author'])
            for name in all_names:
                if name not in all_anon_names:
                    summaryPoll[name].append(0)
                    summaryPoll[name].append(0)  
    else:
        all_names = []
        for dict in total_users: 
            for name in dict.keys():
                if name not in all_names:
                    all_names.append(name)

        for d in poll_dicts: # you can list as many input dicts as you want here
            for key, value in d.items():
                summaryPoll[key].append(value['num_poll_msg'])
            for name in all_names:
                if name not in d.keys():
                    summaryPoll[name].append(0) 
    
    return summaryPoll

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

    error {
        font-size: 25px;
        color: red;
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
        table-layout: fixed;
        width: 100%;
        display: block;
        # max-width: -moz-fit-content; 
        # max-width: fit-content;
        overflow-wrap: break-word;
        margin: 0 auto;
        overflow-x: scroll;
    }

    thead tr {
        background-color: #f2f2f2;
    }

    tbody tr:nth-child(even) {
        background-color: #f2f2f2;
    }

    th, td {
        text-align: left;
        padding: 6px;
        font-size: 14px;
        overflow-wrap: break-word;
        width: 1%;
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

    #table_header_sort .text {
        position: relative;
        visibility: hidden;
    }

    #table_header_sort:hover .text {
        visibility: visible;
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
            <a href="https://www.ucr.edu/" target="_blank">University of California, Riverside</a>. ALL RIGHTS RESERVED.</span><br>
            <span></span>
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
            var download_file = "tmp/" + unique_id + "/" + data_table_id + ".csv"
            var download_file_name = data_table_id + ".csv"
            serve_results_for_download(download_file, download_file_name);
            delete_temp_results_file(unique_id);
        });
    }
    ''')

    print('''
    function download_table_txt(data_table_id, unique_id) {
        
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
            url: "download_results_txt.py",
            type: "POST",
            data: {
                unique_id : unique_id,
                table_name : data_table_id,
                table_data : JSON.stringify(output_data_table),
            }
        }).done(function() {
            var download_file = "tmp/" + unique_id + "/" + data_table_id + ".txt"
            var download_file_name = data_table_id + ".txt"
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
            var download_file = "tmp/" + unique_id + "/zoom_chat_log_analysis_results.zip";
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
        data_table_ids : `list` [`str`]print_html_download_scripts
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
            
            # ID used to find other Original Chat Logs
            table_name = 'Original Chat Log'
            og_log_id = name_to_id(table_name)

            # Prefix used to differentiate chat log result tables
            id_prefix = f'{chat_log_id}-{table_id}'

            print(f'$("#{id_prefix}_download").click(function(e) {{')
            print('e.stopPropagation();')
            if table_id == og_log_id:
                print(f'download_table_txt("{id_prefix}_table", "{unique_id}");')
            else:
                print(f'download_table("{id_prefix}_table", "{unique_id}");')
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
    # print(
    #     f'<button id="{id_prefix}_button" class="accordion"> {table_name} '
    #     f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
    #     f'</button>'
    # )

    print(
        f'<button id="{id_prefix}_button" class="accordion"> {table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>' 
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
        chat_log_string = f'{chat_log_line.timestamp} '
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

def print_html_table_poll_msgs_per_user(
            chat_log_id, table_name, table_id, table_header, num_poll_msg_per_student):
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
    for curr_poll in num_poll_msg_per_student.keys():
        print('<tr>')

        print(f'<td>{num_poll_msg_per_student[curr_poll]["chat_author"]}</td>')
        print(f'<td>{num_poll_msg_per_student[curr_poll]["num_poll_msg"]}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_number_of_participation_per_user (
    chat_log_id, table_name, table_id, table_header, num_participation_by_user, 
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
    for curr_user in num_participation_by_user.keys():
        print('<tr>')

        if are_users_anonymous:
            print(f'<td>{users_map_by_id[curr_user]["chat_author_anon"]}</td>')
        else:
            print(f'<td>{num_participation_by_user[curr_user]["chat_author"]}</td>')

        print(f'<td>{num_participation_by_user[curr_user]["num_messages"]}</td>')
        print(f'<td><b>{num_participation_by_user[curr_user]["num_points"]}</b></td>')
        print(f'<td>{num_participation_by_user[curr_user]["first_msg_timestamp"]}</td>')
        print(f'<td>{num_participation_by_user[curr_user]["last_msg_timestamp"]}</td>')
        print(f'<td>{num_participation_by_user[curr_user]["timedelta"]}</td>')
        print(f'<td><b>{num_participation_by_user[curr_user]["penalty"]}</b></td>')
        print(f'<td><b>{num_participation_by_user[curr_user]["finalscore"]}</b></td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_summary_of_messages_per_user(table_name, table_header, tableDict, table_id, chat_log_id):
    # Generate table - table layout information
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(25*col_width, 2))

    id_prefix = f'{chat_log_id}-{table_id}'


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
            # f' style="width: {col_width_html}%">'
            f' style="word-break: break-all">'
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

        total = 0
        print(f'<td>{curr_user}</td>')
        # Have to print in a loop because there can be X number of columns based on # of uploaded chatlogs
        position = 0
        for value in tableDict[curr_user]:
            print(f'<td>{tableDict[curr_user][position]}</td>')
            total += tableDict[curr_user][position]
            position +=1

        print(f'<td>{total}</td>')
        print(f'<td>{round(total/(position), 2)}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_html_table_summary_participation_per_user(table_name, table_header, tableDict, table_id, chat_log_id, drop_points_val):
    # Generate table - table layout information
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(25*col_width, 2))

    id_prefix = f'{chat_log_id}-{table_id}'


    print(
        f'<button id="{id_prefix}_button" class="accordion"> {table_name} ' 
        f'<a href="#" class="download_link" id="{id_prefix}_download">(Download)</a>' 
        f'<i id="{id_prefix}_button_icon" class="fas fa-caret-down" style="float: right"></i>' 
        f'</button>'
    )

    print(f'<div id="{id_prefix}_panel" class="panel">')
    print(f'<table id="{id_prefix}_table" class="data_results_table">')
    print('''
        <script src="http://code.jquery.com/jquery-latest.js"></script>
        <script type="text/javascript">
        $(document).ready(function() {
            $('input[type="checkbox"]').click(function() {
                var index = $(this).attr('name').substr(3);
                index--;
                var index2 = $(this).attr('name').substr(3);
                $('table tr').each(function() { 
                    $('td:eq(' + index + ')',this).toggle();
                    $('th:eq(' + index + ')',this).toggle();
                });
                $('th.' + $(this).attr('name')).toggle();
                $('table tr').each(function() { 
                    $('td:eq(' + index2 + ')',this).toggle();
                    $('th:eq(' + index2 + ')',this).toggle();
                });
                $('th.' + $(this).attr('name')).toggle();
            });
        });
        </script>
        '''
    )

    print(f'<thead id="{id_prefix}_table_header">')
    print('<tr>')

    defaultColumnTitles = ['Users', 'Total Msgs', 'Avg Msgs', 'Total Partc', 'Partc %']
    for index, col_title in enumerate(table_header): 

        header_html = '<th class="table_header_sort '
        if index == 0:
            header_html += 'ascending'

        curr_col_id = name_to_id(col_title)
        header_html += (
            f' " id="{curr_col_id}"'
            # f' onclick="sort_table_by_column(\'{id_prefix}_table\', \'{curr_col_id}\')"'
        )

        if col_title not in defaultColumnTitles:
            header_html += f' style="word-break: break-all">'
        else:
            header_html += f' style="width: {col_width_html}%">'

        # if index == 0:
        #     header_html += '<i class="fas fa-long-arrow-alt-up sort-icon"></i>&nbsp;'
        # else:
        #     header_html += '<i class="sort-icon"></i>&nbsp;'

        header_html += f'{col_title}</th>'

        print(header_html)

    print('</tr>')
    # # Checkbox options for hiding table
    # print('''
    #     <form>
    #     <input type="checkbox" name="col4" checked="checked" /> Hide/Show Msg <br />
    #     <input type="checkbox" name="col6" checked="checked" /> Hide/Show Partc <br />
    #     </form>
    # '''
    # )
    print('</thead>')
    
    print(f'<tbody id="{id_prefix}_table_body">')

    for curr_user in tableDict.keys():
        print('<tr>')

        total_part = 0
        total_msg = 0 
        print(f'<td>{curr_user}</td>')
        # Have to print in a loop because there can be X number of columns based on # of uploaded chatlogs
        position = 0
        partPoints = []
        for value in tableDict[curr_user]:
            print(f'<td>{tableDict[curr_user][position]}</td>')
            if position % 2 == 0:
                total_msg += tableDict[curr_user][position]
            else:
                total_part += tableDict[curr_user][position]
                partPoints.append(tableDict[curr_user][position])

            position += 1
        
        dropPoints = []
        deletions = 0
        while deletions < int(drop_points_val):
            deletions +=1
            lowest_val = min(partPoints)
            dropPoints.append(lowest_val)
            partPoints.remove(lowest_val)

        newTotal = total_part - sum(dropPoints)
        pointMax = ((len(table_header) - 5) / 2) - int(drop_points_val)
        print(f'<td>{total_msg}</td>')
        print(f'<td>{round(total_msg/(position * 0.5), 2)}</td>')
        print(f'<td>{round(newTotal, 2)}</td>')
        print(f'<td>{round((newTotal/pointMax) * 100, 2)}%</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

def print_calc_summary_poll_msgs_per_user(table_name, table_header, tableDict, table_id, chat_log_id):
    # Generate table - table layout information
    num_cols = len(table_header)
    col_width = 1/num_cols
    col_width_html = str(round(25*col_width, 2))

    id_prefix = f'{chat_log_id}-{table_id}'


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
            #f' style="width: {col_width_html}%">'
            f' style="word-break: break-all">'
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

        total_msg = 0 
        print(f'<td>{curr_user}</td>')
        # Have to print in a loop because there can be X number of columns based on # of uploaded chatlogs
        position = 0
        for value in tableDict[curr_user]:
            print(f'<td>{tableDict[curr_user][position]}</td>')
            total_msg += tableDict[curr_user][position]

            position += 1
        
        print(f'<td>{total_msg}</td>')
        print(f'<td>{round(total_msg/position, 2)}</td>')

        print('</tr>')
    print('</tbody>')
    print('</table>')
    print('</div>')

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

        chat_log_upload = form["chat_log_file"]

        # Get individual file data
        chat_log_file_path = Path('./sample_files/sample_1.txt')
        chat_log_file_name = chat_log_file_path.name
        full_chat_log = read_chat_log_file(chat_log_file_path)

        # Add file data to collection
        chat_log_file_names.append(chat_log_file_name)
        chat_log_files.append(full_chat_log)

    elif chat_log_input_type.value == 'sample_2':

        # Get individual file data
        chat_log_file_path = Path('./sample_files/sample_2.txt')
        chat_log_file_name = chat_log_file_path.name
        full_chat_log = read_chat_log_file(chat_log_file_path)

        # Add file data to collection
        chat_log_file_names.append(chat_log_file_name)
        chat_log_files.append(full_chat_log)

    elif chat_log_input_type.value == 'user_input':

        chat_log_upload = form["chat_log_file"]

        # If a single file was uploaded to analyze
        if type(chat_log_upload) == cgi.FieldStorage:

            # Get individual file data
            chat_log_file_name = chat_log_upload.filename
            # chat_log_file_path = form["chat_log_file"]
            full_chat_log = read_chat_log_file_tmp(chat_log_upload.file)

            chat_log_file_names.append(chat_log_file_name)
            chat_log_files.append(full_chat_log)

        # If multiple files are uploaded to analyze 
        elif type(chat_log_upload) == list:

            for curr_chat_log in chat_log_upload:

                # Get individual file data
                chat_log_file_name = curr_chat_log.filename
                # chat_log_file_path = curr_chat_log
                full_chat_log = read_chat_log_file_tmp(curr_chat_log.file)

                chat_log_file_names.append(chat_log_file_name)
                chat_log_files.append(full_chat_log)

        else:
            print(f'<p>Error</p>')

    return zip(chat_log_file_names, chat_log_files)

    # # SANITIZE - exit if file size is too large
    # if chat_log_upload.stat().st_size > 10**6: #1000000:
    #     print('<p>Error. File size larger than 1mb</p>')
    #     exit()

    # # SANITIZE - exit if filetype is not .txt
    # if chat_log_upload.filename.suffix != '.txt':
    #     print('<p>Error. Expected .txt filetype</p>')
    #     exit()

total_users = []
total_anon_users = []
full_chat_logs = []

# Summary table lists
chat_logs = ['Users']
chat_logs_part = ['Users']
chat_logs_poll = ['Users']
part_dicts = []
poll_dicts = []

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


    # Randomized user ID
    unique_id = str(uuid.uuid4())

    # CGI form used to pass data between the front end and the back end
    form = cgi.FieldStorage()

    # Option to anonymize users or not
    are_users_anonymous = False
    if 'option-anonymize_users' in form:
        are_users_anonymous = True 
    
    # Customizable participation points values
    full_points_val = form.getvalue('full_points_threshold')
    spread_penalty_val = form.getvalue('spread_penalty_threshold')
    drop_points_val = form.getvalue('drop_lowest_score')
    converted_spread = float(spread_penalty_val) * 100
    spread_penalty_percent = "{:.1f}".format(converted_spread)

    # Input file provided by the user
    saved_chat_logs = get_uploaded_chat_log_files(form)

    # Begin html page output
    print('<!DOCTYPE html>')
    print('<html lang="en">')
    print_html_head()
    print('<body>')
    print('<div class="content" id="content-wrap">')
    print_html_introduction(unique_id)
    print()

    chat_log_ids = []
    indexc = 0
    numLog = 0
    try:
        # Loop through all uploaded chat logs
        for index, curr_chat_log in enumerate(saved_chat_logs):
            # chat log abriviated to cl
            chat_log_id = f'cl-{index}'
            chat_log_ids.append(chat_log_id)
            indexc += 1

            # Array to hold the full chat log, formatted without html)
            curr_chat_log_file_name = curr_chat_log[0]
            chat_logs.append(curr_chat_log[0])
            chat_logs_poll.append(curr_chat_log[0])
            chat_logs_part.append(curr_chat_log[0])
            chat_logs_part.append('Partc')
            full_chat_log = curr_chat_log[1]
            full_chat_logs.append(full_chat_log)
            # Create mapping for user to be anonymous
            users_map_by_id = get_user_mapping_dict(full_chat_log)
            total_anon_users.append(users_map_by_id)
            data_table_ids = []
            # Print the container to hold individual chat log analysis data
            print_html_chat_log_data_container(chat_log_id, curr_chat_log_file_name)
            # print('<p>test.</p>')
            # Calculate number of messages by user
            num_messages_by_user = calc_num_messages_by_user(full_chat_log, are_users_anonymous, users_map_by_id)
            num_messages_by_user = sort_dict_by_key(num_messages_by_user, 'chat_author')
            table_name = 'Number of Messages Per User'
            table_id = name_to_id(table_name)
            data_table_ids.append(table_id)
            table_header = ['Name', 'Number of messages', 'First message timestamp', 'Last message timestamp']
            total_users.append(num_messages_by_user)  
            print_html_table_number_of_messages_per_user(
                chat_log_id, table_name, table_id, table_header, 
                num_messages_by_user, are_users_anonymous, users_map_by_id)

            num_graph_data = {}
            for curr_user in num_messages_by_user.keys():
                num_graph_data[curr_user] = num_messages_by_user[curr_user]["num_messages"]; 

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
            data_table_ids.append(table_id)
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

            # Calculate number of poll msgs per user 
            num_poll_msg_per_student = calc_poll_author_count(full_chat_log, are_users_anonymous, users_map_by_id)
            sort_dict_by_key(num_poll_msg_per_student, 'chat_author')
            poll_dicts.append(num_poll_msg_per_student)
            table_name = 'Poll Messages per User'
            table_id = name_to_id(table_name)
            data_table_ids.append(table_id)
            table_header = ['Name', 'Poll Messages']
            print_html_table_poll_msgs_per_user(
                chat_log_id, table_name, table_id, table_header, num_poll_msg_per_student)

            # Calculate number of participation points by user
            num_participation_by_user = calc_num_participation_by_user(full_chat_log, num_messages_by_user, full_points_val, spread_penalty_val, are_users_anonymous, users_map_by_id)
            num_participation_by_user = sort_dict_by_key(num_participation_by_user, 'chat_author')
            part_dicts.append(num_participation_by_user)
            table_name = 'Participation Points per User'
            table_id = name_to_id(table_name)
            data_table_ids.append(table_id)
            table_header = ['Name', '# of Msgs', 'Message Score<br>(Full Credit = 1.0 when # Messages >= ' + full_points_val +')', 'First Timestamp', 'Last Timestamp', 'Time Spread<br>(Must be over ' + spread_penalty_percent + ' percent of total class time)', 'Penalty Multiplier based on Time Spread<br>([Time Spread / Total Class Time] / [' + spread_penalty_val + ']<br>1.0 = No Penalty)', 'Final Score<br>(Message Score * Penalty Multiplier)']
            print_html_table_number_of_participation_per_user(
                chat_log_id, table_name, table_id, table_header, 
                num_participation_by_user, are_users_anonymous, users_map_by_id)

            # Close chat log data container
            print('''

                </div>
            </div>
            ''')
        
        chat_logs.append('Total')
        chat_logs.append('Average')
        tableDict = calc_summary_table_num_messages_per_user(total_users, total_anon_users, are_users_anonymous)
        table_name = 'Summary table of number of messages per user'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        chat_log_id = f'cl-{indexc}'
        chat_log_ids.append(chat_log_id)
        print_html_table_summary_of_messages_per_user(table_name, chat_logs, tableDict, table_id, chat_log_id)

        chat_logs_part.append('Total Msgs')
        chat_logs_part.append('Avg Msgs')
        chat_logs_part.append('Total Partc')
        chat_logs_part.append('Partc %')
        summaryPart = calc_summary_table_participation_per_user(part_dicts, total_anon_users, are_users_anonymous, total_users)
        table_name = 'Summary table of participation points per user'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        chat_log_id = f'cl-{indexc}'
        chat_log_ids.append(chat_log_id)
        print_html_table_summary_participation_per_user(table_name, chat_logs_part, summaryPart, table_id, chat_log_id, drop_points_val)

        chat_logs_poll.append('Total')
        chat_logs_poll.append('Avg')
        summaryPoll = calc_summary_poll_msgs_per_user(poll_dicts, total_anon_users, are_users_anonymous, total_users)
        table_name = 'Summary table of poll message per user'
        table_id = name_to_id(table_name)
        data_table_ids.append(table_id)
        chat_log_id = f'cl-{indexc}'
        chat_log_ids.append(chat_log_id)
        print_calc_summary_poll_msgs_per_user(table_name, chat_logs_poll, summaryPoll, table_id, chat_log_id)
    except:
        print(''' 

        <error class="error" id="error">
            <p>Unexpected error, please submit chatlogs downloaded from a Zoom recording.</p>
            <a href='https://docs.google.com/document/d/1evng_9msIRJYIVh0Sli9ElFd5Bi0zhAKxQkICcEb8hU' target='_blank'>Need help downloading your zoom chat logs?</a>
        </error>
        
        ''')

    print('</div>')
    print_html_footer()
    print('</body>')
    print('</html>')

    print_html_scripts(unique_id)
    print_html_download_scripts(unique_id, chat_log_ids, data_table_ids)

if __name__ == '__main__':
    run()
